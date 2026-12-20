"""Hane hesabı (yetişkin 1 ya da 2, çocuk 0-4) ve site veri sözleşmesi testleri.

Kabul testleri T1-T16: docs/HANE_YONTEMI.md bölüm 9. Gerçek fiyat dosyası (data/gida_fiyat.csv) yoksa yapısal testler SAHTE
fiyatlarla çalışır (hiçbir sonuca girmez); sayı düzeyi ve bayt karşılaştırması testleri gerçek fiyat ister, yoksa atlanır.
Karşılaştırma eşikleri (C1-C4) belgede ölçümden ÖNCE yazıldı; burada gevşetilmez.
"""
import builtins
import dataclasses
import inspect
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml
from scipy import stats

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from gecim81 import hane, hesapla, karsilastir, sepet, vergi, veri, web_veri  # noqa: E402
from gecim81 import isinma as _isinma  # noqa: E402

GERCEK_FIYAT_VAR = sepet.EK_FIYAT_YOLU.exists()
gercek_fiyat = pytest.mark.skipif(
    not GERCEK_FIYAT_VAR, reason=f"{sepet.EK_FIYAT_YOLU} yok: sayı düzeyi testleri gerçek gıda/su fiyatı ister")

ONCEKI_MAAS = KOK / "cikti" / "hane_oncesi_maas.csv"
ONCEKI_DOKUM = KOK / "cikti" / "hane_oncesi_kalem_dokumu.csv"
TIPLER = list(hane.yukle_config()["hane_tipleri"])
KALEMLER = ["kira", "gida", "enerji_su", "ulasim", "giyim", "ev_esyasi_bakim", "saglik", "iletisim", "sosyal_kultur",
            "kisisel_bakim_cesitli", "egitim", "aidat", "elektrik", "dogalgaz", "su"]


# ---------------------------------------------------------------------------------------------
# Ortak girdiler
# ---------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def kira():
    return hesapla.kira_oku()[0]


@pytest.fixture(scope="module")
def fiyatlar():
    if GERCEK_FIYAT_VAR:
        return None
    cfg = sepet.yukle_config()
    f = {k["id"]: 10.0 + 7.0 * i for i, k in enumerate(cfg["gida"]["kalemler"])}
    f["su"] = 50.0
    return f


@pytest.fixture(scope="module")
def scfg():
    return sepet.yukle_config()


@pytest.fixture(scope="module")
def hcfg():
    return hane.yukle_config()


@pytest.fixture(scope="module")
def tablo(kira, fiyatlar):
    """10 hane tipi x 81 il (hane.hane_tablosu); ~30 sn, modül boyunca bir kez."""
    return hane.hane_tablosu(kira, fiyatlar=fiyatlar)


@pytest.fixture(scope="module")
def net(tablo):
    return tablo.pivot(index="plaka", columns="hane_tipi", values="net")[TIPLER]


@pytest.fixture(scope="module")
def maas(kira, fiyatlar):
    return hesapla.hesapla(kira, fiyatlar=fiyatlar)


def _sepet(kira, fiyatlar, tip="y1c0", **kw):
    kt = pd.DataFrame({"plaka": kira["plaka"].to_numpy(), "kira_m2": kira["kira_m2"].to_numpy(float)})
    return sepet.il_sepeti(kt, fiyatlar=fiyatlar, hane_tipi=tip, **kw)


# ---------------------------------------------------------------------------------------------
# T1: y1c0 bayt bayt eski
# ---------------------------------------------------------------------------------------------
@gercek_fiyat
@pytest.mark.skipif(not (ONCEKI_MAAS.exists() and ONCEKI_DOKUM.exists()), reason="hane öncesi anlık görüntü yok")
@pytest.mark.parametrize("tip_arg", [{}, {"hane_tipi": "y1c0"}], ids=["parametresiz", "hane_tipi=y1c0"])
def test_t1_y1c0_bayt_bayt_ayni(kira, tip_arg, tmp_path):
    sonuc, dokum = hesapla.hesapla(kira, **tip_arg)
    yol = hesapla.yaz(sonuc, dokum, tmp_path)
    assert yol["csv"].read_bytes() == ONCEKI_MAAS.read_bytes()
    assert yol["dokum"].read_bytes() == ONCEKI_DOKUM.read_bytes()


def test_t1_hane_tablosu_y1c0_satirlari_hesapla_ile_ayni(tablo, maas):
    sonuc, _ = maas
    y = tablo[tablo["hane_tipi"] == "y1c0"].reset_index(drop=True)
    for h_s, m_s in web_veri.Y1C0_ESLEME + [("kira", "kira"), ("gida", "gida"), ("ara_toplam", "ara_toplam")]:
        assert (y[h_s].to_numpy() == sonuc[m_s].to_numpy()).all(), (h_s, m_s)


def test_t1_hane_formulleri_y1c0_de_ayni_sonucu_verir(kira, fiyatlar):
    """Tek kişi çarpanları tam 1,0: y1c0 hane formülleriyle çalıştırılınca eski hesapla ulp düzeyinde aynıdır."""
    u0, _ = _sepet(kira, fiyatlar)
    u1, _ = _sepet(kira, fiyatlar, hane_yolu=True)
    assert list(zip(u0["plaka"], u0["kalem"])) == list(zip(u1["plaka"], u1["kalem"]))
    assert np.allclose(u0["tutar_tl"], u1["tutar_tl"], rtol=1e-12, atol=1e-9)


# ---------------------------------------------------------------------------------------------
# T2-T4: monotonluk, ölçek ekonomisi, kalem geçerliliği
# ---------------------------------------------------------------------------------------------
def test_t2_kisi_eklenince_net_artar(net):
    for y in (1, 2):
        sira = [f"y{y}c{c}" for c in range(5)]
        for a, b in zip(sira, sira[1:]):
            assert (net[a] < net[b]).all(), (a, b)
    for c in range(5):
        assert (net[f"y1c{c}"] < net[f"y2c{c}"]).all(), c


def test_t3_olcek_ekonomisi_kisi_basi_net_azalir(tablo, net):
    n = {t: int(tablo.loc[tablo["hane_tipi"] == t, "yetiskin"].iloc[0] + tablo.loc[tablo["hane_tipi"] == t, "cocuk"].iloc[0])
         for t in TIPLER}
    for t in TIPLER:
        if n[t] >= 2:
            assert (net[t] / n[t] < net["y1c0"]).all(), t
    for y in (1, 2):
        kb = [net[f"y{y}c{c}"] / n[f"y{y}c{c}"] for c in range(5)]
        for a, b in zip(kb, kb[1:]):
            assert (b < a).all(), y


def test_t4_kalemler_negatif_degil_ve_sonlu(tablo):
    assert len(tablo) == 810
    for k in KALEMLER + ["ara_toplam", "beklenmedik", "net", "net_alt90", "net_ust90"]:
        v = tablo[k].to_numpy(float)
        assert np.isfinite(v).all() and (v >= 0).all(), k
    assert (tablo["egitim"] == 0).all() and (tablo["aidat"] == 0).all()                # kullanıcı kararı
    assert np.allclose(tablo[["elektrik", "dogalgaz", "su"]].sum(axis=1), tablo["enerji_su"], rtol=1e-12)
    assert np.allclose(tablo["net"], tablo["ara_toplam"] * 1.05, rtol=1e-12)


def test_t4_lokanta_sepette_yok(kira, fiyatlar):
    uzun, _ = _sepet(kira, fiyatlar, "y2c2")
    assert "lokanta" not in set(uzun["kalem"])
    assert (uzun.loc[uzun["kalem"] == "egitim", "tutar_tl"] == 0).all()


# ---------------------------------------------------------------------------------------------
# T5, T10, T13: ev
# ---------------------------------------------------------------------------------------------
def eurostat_asgari_oda(yetiskin, cocuk12_alti):
    """Test içinde bağımsız yazılmış Eurostat aşırı kalabalık kuralı (yetişkinler çift): hane 1 + çift/kişi 1 + iki çocuğa bir oda."""
    return 1 + 1 + (cocuk12_alti + 1) // 2


def test_t10_oda_kurali_eurostat_formulu_ve_config_tablosu(hcfg):
    for tip, t in hcfg["hane_tipleri"].items():
        oda = hane.oda_sayisi(t["yetiskin"], t["cocuk"], hcfg)
        assert oda == eurostat_asgari_oda(t["yetiskin"], t["cocuk"]) == t["oda"], tip
        assert hane.oda_tipi(oda) == t["oda_tipi"], tip
    assert hane.oda_sayisi(1, 0, hcfg) == 2 and hane.oda_tipi(2) == "1+1"           # kural y1c0'ı doğrular, değiştirmez
    assert hane.oda_sayisi(2, 0, hcfg, ikinci_yetiskin="ayri_yetiskin") == 3          # ilişkisiz iki yetişkin 2+1


def test_t10_m2_zinciri_yeniden_hesaplanan_degerle_esit(hcfg, scfg):
    ref = hcfg["konut"]["m2"]["referans_m2"]
    m2 = hane.m2_tablosu(hcfg, scfg["konut"]["alan_m2"])
    assert m2[2] == 50.0
    for oda, v in ref.items():
        assert m2[oda] == pytest.approx(v, abs=1e-3), oda
    o2, o3 = hane.toki_ortancalari(hcfg)
    assert (o2, o3) == (68.85, 84.46)
    assert o3 / o2 == pytest.approx(hcfg["konut"]["m2"]["toki_satis_duyurulari"]["referans_oran_3arti1_2arti1"], abs=1e-6)
    assert len(hcfg["konut"]["m2"]["toki_satis_duyurulari"]["duyurular"]) == 9
    tipler = hcfg["konut"]["m2"]["ev_sahibi_turkiye"]["m2_tipler"]
    assert tipler["2+1_en_kucuk"] / tipler["1+1"] == pytest.approx(
        hcfg["konut"]["m2"]["ev_sahibi_turkiye"]["referans_oran_2arti1_1arti1"], abs=1e-6)
    assert m2[3] == pytest.approx(50 * 65 / 55) and m2[4] == pytest.approx(50 * 65 / 55 * o3 / o2)
    # tek kişi 50 m2: hane.yaml sepet.yaml ile çelişirse hata
    with pytest.raises(hane.HaneHatasi):
        hane.m2_tablosu(hcfg, 45.0)


def test_t5_ev_buyuklugu_monoton(tablo, hcfg, scfg):
    assert tablo.loc[tablo["hane_tipi"] == "y1c0", "m2"].eq(50.0).all()                    # TAM 50
    m2 = tablo.drop_duplicates("hane_tipi").set_index("hane_tipi")["m2"]
    oda = {t: hane.oda_sayisi(hcfg["hane_tipleri"][t]["yetiskin"], hcfg["hane_tipleri"][t]["cocuk"], hcfg) for t in TIPLER}
    for y in (1, 2):
        for c in range(4):
            a, b = f"y{y}c{c}", f"y{y}c{c + 1}"
            assert m2[b] >= m2[a] and oda[b] >= oda[a]
    for c in range(5):
        assert m2[f"y2c{c}"] >= m2[f"y1c{c}"]
    kira = tablo.pivot(index="plaka", columns="hane_tipi", values="kira")
    for y in (1, 2):
        for c in range(4):
            assert (kira[f"y{y}c{c + 1}"] >= kira[f"y{y}c{c}"] - 1e-9).all()
    # m2 x prim(m2) m2 ile artar (sönümlü prim, m2 < A_ref)
    p = hane.plan("y2c2", scfg, hcfg)
    ref = np.array([1.1])
    ucretler = []
    for tip in ("y1c0", "y1c1", "y1c3"):
        pl = hane.plan(tip, scfg, hcfg)
        ucretler.append((pl.m2, float(pl.m2 * pl.prim_carpani(ref)[0])))
    assert ucretler == sorted(ucretler) and all(b[1] > a[1] for a, b in zip(ucretler, ucretler[1:]))
    assert p.m2 < p.a_ref


def test_t13_kucuk_daire_primi(kira, fiyatlar, scfg, hcfg):
    prim50 = np.array([1.10, 1.0, 1.456])
    seri = []
    for tip in ("y1c0", "y2c2", "y2c4"):
        pr = hane.plan(tip, scfg, hcfg).prim_carpani(prim50)
        assert (pr >= 1.0).all() and (pr <= prim50 + 1e-15).all()
        seri.append(pr)
    for j in (0, 2):                                           # 1,10 ve 1,456: m2 arttıkça azalır; 1,0 (prim yok) sönümsüz kalır
        assert seri[0][j] > seri[1][j] > seri[2][j] > 1.0
    assert all(pr[1] == 1.0 for pr in seri)
    p50 = hane.plan("y1c0", scfg, hcfg)
    assert (p50.prim_carpani(prim50) == prim50).all()                                       # prim(50) = prim_50
    kp = hcfg["konut"]["kucuk_daire_primi_hane"]
    assert hane.plan("y2c2", scfg, hcfg).prim_carpani(np.array([1.10]))[0] == pytest.approx(kp["referans_prim_3oda"], abs=1e-4)
    assert hane.plan("y2c4", scfg, hcfg).prim_carpani(np.array([1.10]))[0] == pytest.approx(kp["referans_prim_4oda"], abs=1e-4)
    # m2 >= A_ref iken prim 1,0
    assert dataclasses.replace(hane.plan("y2c2", scfg, hcfg), m2=120.0).prim_carpani(np.array([1.10]))[0] == 1.0
    # sabit: her evde sepet.yaml primi
    sabit = hane.plan("y2c4", scfg, hcfg, prim_yontemi="sabit")
    assert sabit.prim_carpani(prim50).tolist() == prim50.tolist()
    # 'yok': kira priminsiz (sepet.yaml yontem yok) hane evinde de 1,0
    cfg_yok = sepet.yukle_config()
    cfg_yok["konut"]["kucuk_daire_primi"] = {"yontem": "yok"}
    uzun, _ = _sepet(kira, fiyatlar, "y2c4", cfg=cfg_yok)
    k = uzun[uzun["kalem"] == "kira"].set_index("plaka")["tutar_tl"]
    assert np.allclose(k.to_numpy(), (kira["kira_m2"].to_numpy(float) * hane.plan("y2c4", scfg, hcfg).m2), rtol=1e-12)


def test_t13_net_aralik_sirali(tablo):
    assert (tablo["net_alt90"] <= tablo["net"] + 1e-9).all() and (tablo["net"] <= tablo["net_ust90"] + 1e-9).all()
    gozlenen = tablo[tablo["kira_kaynagi"] == "TCMB"]       # gözlenen ilde aralık yalnızca prim aralığındandır (alt 1,0, üst 1,456)
    assert (gozlenen["net_alt90"] < gozlenen["net"]).all() and (gozlenen["net_ust90"] > gozlenen["net"]).all()
    model = tablo[tablo["kira_kaynagi"] == "model"]          # model illerde kira aralığı da girer
    assert (model["net_alt90"] < model["net"]).all() and (model["net_ust90"] > model["net"]).all()
    gen = tablo.assign(g=(tablo["net_ust90"] - tablo["net_alt90"]) / tablo["net"]).pivot(index="plaka", columns="hane_tipi", values="g")
    assert (gen.loc[gozlenen["plaka"].unique(), "y2c4"] < gen.loc[gozlenen["plaka"].unique(), "y1c0"]).all()   # prim büyük evde sönümlenir


# ---------------------------------------------------------------------------------------------
# T6: çift sayım yok
# ---------------------------------------------------------------------------------------------
def _tek_gida_ulusal(kira, fiyatlar, cfg):
    f = sepet._fiyatlari_coz(fiyatlar, cfg)
    return f, sum(k["aylik_miktar"] * f[k["id"]] for k in cfg["gida"]["kalemler"])


def test_t6_ulasim_yetiskin_sayisiyla_cocukla_degil(tablo):
    u = tablo.pivot(index="plaka", columns="hane_tipi", values="ulasim")
    for c in range(5):
        assert np.allclose(u[f"y1c{c}"], u["y1c0"], rtol=1e-12), c
        assert np.allclose(u[f"y2c{c}"], 2 * u["y1c0"], rtol=1e-12), c


def test_t6_gida_katsayisi_bir_kez_ve_pli_bir_kez(kira, fiyatlar, scfg, hcfg, tablo):
    f, tek = _tek_gida_ulusal(kira, fiyatlar, scfg)
    for tip in ("y1c2", "y2c2", "y2c4"):
        p = hane.plan(tip, scfg, hcfg)
        hane_gida = sum(k["aylik_miktar"] * f[k["id"]] * p.gida_carpani(k["tuber_grubu"]) for k in scfg["gida"]["kalemler"])
        kat = hane_gida / tek
        d = tablo[tablo["hane_tipi"] == tip].set_index("plaka")
        d0 = tablo[tablo["hane_tipi"] == "y1c0"].set_index("plaka")
        for k in ("giyim", "saglik", "sosyal_kultur", "kisisel_bakim_cesitli"):
            assert np.allclose(d[k] / d0[k], kat, rtol=1e-9), (tip, k)
        for k in ("ev_esyasi_bakim", "iletisim"):
            assert np.allclose(d[k] / d0[k], p.kisi_olcegi, rtol=1e-9), (tip, k)


def test_t6_pli_iki_kat_goreli_tutari_bir_kez_degistirir(kira, fiyatlar):
    b = veri.oku_bsgp_grup(2024)
    b2 = b.copy()
    b2["giyim"] = b2["giyim"] * 2
    for tip in ("y1c0", "y2c2"):
        _, g1 = _sepet(kira, fiyatlar, tip, bsgp=b)
        _, g2 = _sepet(kira, fiyatlar, tip, bsgp=b2)
        assert np.allclose(g2["giyim"], 2 * g1["giyim"], rtol=1e-12)
        for k in ("gida", "ulasim", "kira"):
            assert np.allclose(g2[k], g1[k], rtol=1e-12)


# ---------------------------------------------------------------------------------------------
# T7, T12: enerji ve su
# ---------------------------------------------------------------------------------------------
def test_t12_epsilon_ve_hane_buyuklugu(scfg, hcfg):
    n = hane.n_ortalama_hane()
    eps = hane.epsilon(scfg, hcfg)
    assert n == pytest.approx(hcfg["enerji_su"]["kisi_ustu"]["referans_n_ortalama_hane"], abs=1e-3)
    assert eps == pytest.approx(hcfg["enerji_su"]["kisi_ustu"]["referans_epsilon"], abs=1e-3)
    assert 0.0 < eps < 1.0
    e1 = scfg["enerji_su"]["elektrik"]["miktar_aylik"]
    assert e1 * n ** eps == pytest.approx(2824 / 12, rel=1e-12)          # iki uç noktadan geçer
    # basit il ortalaması ağırlıklı olandan farklıdır (3,1070)
    g = veri.oku_gostergeler()
    assert float(g[[c for c in g.columns if c.startswith("Ortalama hanehalkı")][0]].mean()) == pytest.approx(3.1070, abs=1e-3)


def test_t7_enerji_su_formulleri(kira, fiyatlar, scfg, hcfg, tablo):
    tufe = sepet.tufe_son_fiyatlar(scfg)
    d0 = tablo[tablo["hane_tipi"] == "y1c0"].set_index("plaka")
    eps = hane.epsilon(scfg, hcfg)
    gaz_il = _isinma.il_gaz_m3(scfg, d0.index.to_numpy())
    taban = _isinma.taban_payi() * scfg["enerji_su"]["dogalgaz"]["miktar_aylik_yillik_ortalama"]
    for tip in TIPLER:
        d = tablo[tablo["hane_tipi"] == tip].set_index("plaka")
        p = hane.plan(tip, scfg, hcfg)
        assert np.allclose(d["elektrik"], 132 * p.n ** eps * tufe["Elektrik"], rtol=1e-12), tip
        assert np.allclose(d["su"], p.n * d0["su"], rtol=1e-12), tip
        gaz = taban * p.n ** eps + (gaz_il - taban) * p.m2 / 50
        assert np.allclose(d["dogalgaz"], gaz * tufe["Doğalgaz"], rtol=1e-12), tip
        # ısınma payı m2/50 ile, taban n^epsilon ile
        if p.m2 > 50 and p.n > 1:
            assert (d["dogalgaz"] > d0["dogalgaz"]).all()
        assert stats.spearmanr(d["dogalgaz"], d0["dogalgaz"]).statistic == pytest.approx(1.0)      # il HDD sırası aynı


# ---------------------------------------------------------------------------------------------
# T8: gıda
# ---------------------------------------------------------------------------------------------
def test_t8_gida_grup_carpanlari(hcfg):
    g = hcfg["gida"]
    for grup in g["desenler"][2200]:
        assert hane.gida_grup_carpani(grup, 2200, hcfg) == 1.0
    assert hane.gida_grup_carpani("tuber_disi", 2200, hcfg) == 1.0
    for grup, ref in g["referans_carpanlar_1800"].items():
        assert hane.gida_grup_carpani(grup, 1800, hcfg) == pytest.approx(ref, abs=1e-4), grup
    # süt ve et çocukta azalmaz
    assert hane.gida_grup_carpani("sut_grubu", 1800, hcfg) == 1.0 and hane.gida_grup_carpani("et_grubu", 1800, hcfg) == 1.0


def test_t8_cocuk_ve_ikinci_yetiskin_gidasi(tablo):
    g = tablo.pivot(index="plaka", columns="hane_tipi", values="gida")
    cocuk = (g["y1c1"] - g["y1c0"]) / g["y1c0"]
    assert (cocuk >= 1800 / 2200 - 1e-12).all() and (cocuk < 1).all()
    assert np.allclose(cocuk, cocuk.iloc[0], rtol=1e-12)                       # tüm gıda aynı BSGP grubu: il sabit
    assert np.allclose(g["y2c0"], 2 * g["y1c0"], rtol=1e-12)                    # ikinci yetişkin birinciyle tam aynı
    assert np.allclose(g["y1c2"] - g["y1c0"], 2 * (g["y1c1"] - g["y1c0"]), rtol=1e-12)


# ---------------------------------------------------------------------------------------------
# T9, T15: brüt
# ---------------------------------------------------------------------------------------------
def test_t9_brut_tek_gelir_ve_iki_gelir(tablo):
    t = tablo
    assert (t["brut_tek_gelir"] >= t["net"]).all()
    bnet = np.array([vergi.yillik_ortalama_net(b) for b in t["brut_tek_gelir"].iloc[::17]])
    assert np.allclose(bnet, t["net"].iloc[::17], atol=0.01)
    y2 = t[t["yetiskin"] == 2]
    assert len(y2) == 405
    for i in range(0, len(y2), 23):
        r = y2.iloc[i]
        assert abs(vergi.yillik_ortalama_net(r["brut_iki_gelir_kisi_basi"]) - r["net"] / 2) <= 0.01
    assert (2 * y2["brut_iki_gelir_kisi_basi"] < y2["brut_tek_gelir"]).all()
    assert (y2["brut_iki_gelir_kisi_basi"] >= y2["net"] / 2).all()


def test_t9_t15_vergide_es_ve_cocuk_indirimi_yok():
    """Medeni durum ve çocuk sayısı brüt hesabına girmez: vergi API'sinde ve config'inde böyle bir girdi yok."""
    for f in (vergi.bordro_yil, vergi.brutlestir, vergi.yillik_ortalama_net, vergi.isveren_maliyeti):
        ad = " ".join(inspect.signature(f).parameters)
        assert not re.search(r"cocuk|es_|yetiskin|aile|medeni|hane", ad), f.__name__
    cfg_metin = (KOK / "config" / "vergi_2026.yaml").read_text(encoding="utf-8").lower()
    assert not re.search(r"cocuk|çocuk|asgari_gecim|medeni", cfg_metin)
    assert yaml.safe_load(open(KOK / "config" / "hane.yaml", encoding="utf-8"))["brut"]["vergi_indirimi"]["aile_cocuk_indirimi"] is False
    a, b = vergi.bordro_yil(60000.0), vergi.bordro_yil(60000.0)
    pd.testing.assert_frame_equal(a, b)                                          # aynı brüt: aynı bordro (hane tipinden bağımsız)


# ---------------------------------------------------------------------------------------------
# T11: dış değer hesaba girmez
# ---------------------------------------------------------------------------------------------
YASAK_ANAHTAR = ("turkis", "oecd", "yoksulluk", "esdeger")


def _anahtarlar(x):
    if isinstance(x, dict):
        for k, v in x.items():
            yield str(k)
            yield from _anahtarlar(v)
    elif isinstance(x, list):
        for v in x:
            yield from _anahtarlar(v)


def test_t11_hane_yaml_dis_rakam_tasimaz():
    cfg = yaml.safe_load(open(KOK / "config" / "hane.yaml", encoding="utf-8"))
    kotu = [k for k in _anahtarlar(cfg) if any(y in k.lower() for y in YASAK_ANAHTAR)]
    assert not kotu, kotu
    metin = (KOK / "config" / "hane.yaml").read_text(encoding="utf-8")
    govde = "\n".join(s for s in metin.splitlines() if not s.lstrip().startswith("#"))
    for d in ("50998", "128690", "39507"):
        assert d not in govde


def test_t11_hane_modulu_dis_degere_dokunmaz():
    for m in ("hane", "sepet", "hesapla"):
        kaynak = (KOK / "gecim81" / f"{m}.py").read_text(encoding="utf-8")
        govde = [s for s in kaynak.splitlines() if not s.lstrip().startswith(("#", '"""'))]
        for d in ("50998", "128690", "39507", "karsilastirma", "karsilastir"):
            kod = [s for s in govde if d in s and ("import" in s or "yaml" in s or "open(" in s or d.isdigit())]
            assert not kod, (m, d, kod)


def test_t11_hane_hesabi_karsilastirma_dosyasini_acmaz(kira, fiyatlar, tablo, monkeypatch):
    acilan = []
    gercek_open = builtins.open

    def izle(dosya, *a, **k):
        acilan.append(str(dosya))
        return gercek_open(dosya, *a, **k)

    monkeypatch.setattr(builtins, "open", izle)
    yeni, _ = hesapla.hesapla(kira, hane_tipi="y2c2", fiyatlar=fiyatlar)
    monkeypatch.undo()
    assert not [a for a in acilan if "karsilastirma" in a]
    ref = tablo[tablo["hane_tipi"] == "y2c2"].reset_index(drop=True)
    assert (yeni["net_aylik"].to_numpy() == ref["net"].to_numpy()).all()          # hane çıktısı dış değerden bağımsız (bayt aynı)


# ---------------------------------------------------------------------------------------------
# T16: çıktı şeması
# ---------------------------------------------------------------------------------------------
def test_t16_hane_tablosu_semasi(tablo):
    assert list(tablo.columns) == hane.SUTUNLAR
    assert len(tablo) == 810 and tablo.groupby("hane_tipi").size().eq(81).all() and tablo["plaka"].nunique() == 81
    assert tablo[["plaka", "hane_tipi"]].duplicated().sum() == 0
    bos = tablo.isna().any()
    assert list(bos[bos].index) == ["brut_iki_gelir_kisi_basi"]
    assert tablo.loc[tablo["yetiskin"] == 1, "brut_iki_gelir_kisi_basi"].isna().all()
    assert tablo.loc[tablo["yetiskin"] == 2, "brut_iki_gelir_kisi_basi"].notna().all()
    assert set(tablo["oda_tipi"]) == {"1+1", "2+1", "3+1"}


@pytest.mark.skipif(not hane.HANE_CSV.exists(), reason="cikti/hane_81_il.csv yok")
def test_t16_cikti_dosyasi(tablo):
    d = pd.read_csv(hane.HANE_CSV)
    assert list(d.columns) == hane.SUTUNLAR and len(d) == 810
    assert d.drop(columns="brut_iki_gelir_kisi_basi").notna().all().all()
    assert d.loc[d["yetiskin"] == 1, "brut_iki_gelir_kisi_basi"].isna().all()
    if GERCEK_FIYAT_VAR:      # dosya güncel hesapla aynı mı (CSV yuvarlaması için tam duyarlıklı yazım)
        assert np.allclose(d["net"], tablo["net"], rtol=1e-12)


# ---------------------------------------------------------------------------------------------
# T14: karşılaştırma eşikleri (C1-C4; ölçümden önce yazıldı, gevşetilmez)
# ---------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def kcfg():
    return karsilastir.config_oku()


@pytest.fixture(scope="module")
def hk(tablo, kcfg):
    return karsilastir.hane_karsilastirma(tablo, kcfg)


def test_t14_esik_gevsetilmedi(kcfg):
    assert kcfg["esik_oran"] == 0.25
    assert kcfg["hane"]["tuik_esdeger"]["olcek"] == {"ilk_yetiskin": 1.0, "diger_14_yas_ustu": 0.5, "cocuk_14_alti": 0.3}
    assert karsilastir.esdeger_olcek(2, 2, kcfg) == pytest.approx(2.1) and karsilastir.esdeger_olcek(1, 1, kcfg) == pytest.approx(1.3)


@gercek_fiyat
@pytest.mark.parametrize("tip", [t for t in TIPLER if t != "y1c0"])
def test_c1_hane_tek_orani_esdeger_olcege_gore(hk, tip):
    r = next(x for x in hk["c1"] if x["hane_tipi"] == tip)
    assert abs(r["oran_olcek"] - 1) <= 0.25, r


@gercek_fiyat
def test_c2_turkis_dort_kisi_bekar_orani(hk):
    c2 = hk["c2"]
    assert c2["dis_oran"] == pytest.approx(128690.42 / 50998.76)
    assert abs(c2["oran"] - 1) <= 0.25, c2


@gercek_fiyat
@pytest.mark.xfail(strict=True, reason="Önceden konan +-%25 seviye ölçütü (Ankara y2c2 neti / Türk-İş 4 kişi yoksulluk sınırı) "
                                       "sağlanmıyor (oran ~0,59); tek kişi testiyle aynı yönde; eşik gevşetilmedi")
def test_c3_seviye_turkis_dort_kisi(hk):
    """Tek kişi testiyle (test_turkis_esik_yuzde25_disaridan_dogrulanmadi) aynı mantık: strict xfail, eşik/model eşiğe ayarlanmaz."""
    assert abs(hk["c3"]["oran"] - 1) <= hk["esik"] == 0.25


@gercek_fiyat
def test_c4_gida_yalniz_rapor(hk, tablo):
    c4 = hk["c4"]
    a = tablo[(tablo["plaka"] == 6) & (tablo["hane_tipi"] == "y2c2")].iloc[0]
    assert c4["bizim_gida"] == pytest.approx(a["gida"]) and c4["oran"] == pytest.approx(a["gida"] / 39507.96)
    assert 0.2 < c4["oran"] < 5                    # rapor: aşılırsa kalem kalem açıklanır, test değil; yalnızca büyüklük mertebesi


def test_c3_ve_c4_belgede_gorunur(tablo, kcfg, hk):
    md = karsilastir.md_uret(karsilastir.maas_oku(), {**karsilastir.karsilastir(hane=tablo, cfg=kcfg)}, kcfg)
    assert "## 7. Hane" in md and "C1" in md and "C3" in md and "C4" in md and not re.search(r"\bnan\b", md.lower())
    if not hk["c3"]["esik_icinde"]:
        assert "SAĞLANMIYOR" in md


# ---------------------------------------------------------------------------------------------
# Duyarlılık (docs/HANE_YONTEMI.md bölüm 11; hesaba girmez) ve sayı düzeyi
# ---------------------------------------------------------------------------------------------
@gercek_fiyat
def test_olcum_ankara_net_belgedeki_sayilarla(net):
    ank = net.loc[6]
    beklenen = {"y1c0": 34323, "y2c0": 51143, "y2c1": 65048, "y2c2": 76212, "y2c4": 101882, "y1c2": 59891}
    for k, v in beklenen.items():
        assert ank[k] == pytest.approx(v, abs=1.0), k


@gercek_fiyat
@pytest.mark.parametrize("ayar,beklenen", [
    ({"epsilon": 1.0}, 6621), ({"epsilon": 0.35}, -1410), ({"cocuk_kcal": 1600}, -1286),
    ({"cocuk_12_17_oda": True}, 3640), ({"mutlak_m2": True}, 2669), ({"prim_yontemi": "sabit"}, 262)])
def test_duyarlilik_y2c2_ankara_farki_belgedeki_sayiyla(kira, scfg, hcfg, net, ayar, beklenen):
    p = hane.plan("y2c2", scfg, hcfg, **ayar)
    _, g = _sepet(kira, None, p)
    fark = float(g.set_index("plaka").loc[6, "net_ihtiyac_tl"]) - float(net.loc[6, "y2c2"])
    assert fark == pytest.approx(beklenen, abs=1.0)


def test_duyarlilik_bilinmeyen_ayar_hata(scfg, hcfg):
    with pytest.raises(hane.HaneHatasi):
        hane.plan("y2c2", scfg, hcfg, bilinmeyen=1)
    with pytest.raises(hane.HaneHatasi):
        hane.plan("y9c9", scfg, hcfg)
    with pytest.raises(hane.HaneHatasi):
        hane.plan("y2c4", scfg, hcfg, cocuk_12_17_oda=True)        # 6 odalı ev için m2 zinciri yok


def test_kisi_sayisi_eski_parametre_hata_verir(kira, fiyatlar):
    for n in (0, 2, 4):
        with pytest.raises(NotImplementedError):
            hesapla.hesapla(kira, kisi_sayisi=n, fiyatlar=fiyatlar)
    with pytest.raises(hane.HaneHatasi):
        hesapla.hesapla(kira, hane_tipi="y3c0", fiyatlar=fiyatlar)


# ---------------------------------------------------------------------------------------------
# Site veri sözleşmesi (tasarim/veri/gecim81.js)
# ---------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def sozlesme(tablo, kira, maas):
    sonuc, _ = maas
    return web_veri.uret(hane=tablo, maas=sonuc, kira=kira, tarih="2026-12-20")


def test_web_veri_meta_alanlari(sozlesme):
    m = sozlesme["meta"]
    for k in ("surum", "uretim_tarihi", "veri_donemi", "asgari_net", "asgari_brut", "ulusal_ortanca_tek_net", "hane_tipleri",
              "kalem_adlari", "kaynaklar", "sinirlar"):
        assert k in m, k
    assert [t["id"] for t in m["hane_tipleri"]] == TIPLER and len(m["hane_tipleri"]) == 10
    assert all(set(t) == {"id", "yetiskin", "cocuk", "ad"} for t in m["hane_tipleri"])
    assert list(m["kalem_adlari"]) == list(web_veri.KALEM_ADLARI) and len(m["kalem_adlari"]) == 10
    assert m["kalem_adlari"]["enerji_su"] == "Enerji ve su"
    assert m["asgari_brut"] == 33030 and m["asgari_net"] == 28076
    assert all(set(k) == {"ad", "url"} and k["url"].startswith("http") for k in m["kaynaklar"]) and len(m["kaynaklar"]) >= 5
    assert len({k["url"] for k in m["kaynaklar"]}) == len(m["kaynaklar"])
    assert len(m["sinirlar"]) >= 5 and all(isinstance(s, str) and 20 < len(s) < 460 for s in m["sinirlar"])
    assert not any(re.search(r"docs/|cikti/|tests/|::|`|\*\*", s) for s in m["sinirlar"])
    assert any("hane" in s.lower() for s in m["sinirlar"])


def test_web_veri_iller_10_tip_x_81_il(sozlesme):
    iller = sozlesme["iller"]
    assert len(iller) == 81
    assert [i["plaka"] for i in iller] == [f"{p:02d}" for p in range(1, 82)]
    ad = {i["plaka"]: i["ad"] for i in iller}
    assert ad["06"] == "Ankara" and ad["34"] == "İstanbul" and ad["47"] == "Mardin"
    for i in iller:
        assert re.fullmatch(r"TR[0-9A-C]{2}", i["ibbs2"]) and i["bolge_adi"] and i["kira_kaynagi"] in ("TCMB", "model")
        assert i["kira_modeli"]
        assert list(i["hane"]) == TIPLER
        for tip, h in i["hane"].items():
            assert set(h) == {"net", "net_alt90", "net_ust90", "brut_tek_gelir", "brut_iki_gelir_kisi_basi",
                              "isveren_maliyeti_tek", "ev", "kalemler"}, (i["ad"], tip)
            assert list(h["kalemler"]) == list(web_veri.KALEM_ADLARI)
            tamsayi = [h["net"], h["net_alt90"], h["net_ust90"], h["brut_tek_gelir"], h["isveren_maliyeti_tek"], *h["kalemler"].values()]
            assert all(isinstance(v, int) and not isinstance(v, bool) and v >= 0 for v in tamsayi)
            assert h["net_alt90"] <= h["net"] <= h["net_ust90"] and h["brut_tek_gelir"] >= h["net"]
            assert set(h["ev"]) == {"oda_tipi", "m2"} and h["ev"]["oda_tipi"] in ("1+1", "2+1", "3+1")
            if tip.startswith("y1"):
                assert h["brut_iki_gelir_kisi_basi"] is None
            else:
                assert isinstance(h["brut_iki_gelir_kisi_basi"], int) and 2 * h["brut_iki_gelir_kisi_basi"] < h["brut_tek_gelir"]
            # kalemler ara toplamdır: x1,05 net'e yuvarlama payıyla eşit
            assert abs(sum(h["kalemler"].values()) * 1.05 - h["net"]) <= 8, (i["ad"], tip)


def test_web_veri_y1c0_maas_csv_ile_birebir(sozlesme, maas):
    sonuc, _ = maas
    for i, (_, r) in zip(sozlesme["iller"], sonuc.iterrows()):
        assert int(i["plaka"]) == int(r["plaka"])
        y = i["hane"]["y1c0"]
        for s_alan, c_alan in (("net", "net_aylik"), ("brut_tek_gelir", "brut_aylik"), ("isveren_maliyeti_tek", "isveren_maliyeti"),
                               ("net_alt90", "net_alt90"), ("net_ust90", "net_ust90")):
            assert abs(y[s_alan] - r[c_alan]) <= 0.5, (i["ad"], s_alan)
        assert y["ev"] == {"oda_tipi": "1+1", "m2": 50}
        assert i["kira_kaynagi"] == r["kira_kaynagi"]
        for k in web_veri.KALEM_ADLARI:
            assert abs(y["kalemler"][k] - r[k]) <= 0.5, (i["ad"], k)


def test_web_veri_endeks_ve_ortanca(sozlesme, maas):
    sonuc, _ = maas
    orta = float(sonuc["net_aylik"].median())
    assert sozlesme["meta"]["ulusal_ortanca_tek_net"] == int(math.floor(orta + 0.5))
    for i, (_, r) in zip(sozlesme["iller"], sonuc.iterrows()):
        assert i["endeks"] == pytest.approx(r["net_aylik"] / orta * 100, abs=0.051)
    assert sorted(i["endeks"] for i in sozlesme["iller"])[40] == pytest.approx(100.0, abs=0.1)         # ortanca il


def test_web_veri_ev_ve_hane_degerleri_tablodan(sozlesme, tablo):
    i = {x["plaka"]: x for x in sozlesme["iller"]}
    r = tablo[(tablo["plaka"] == 6) & (tablo["hane_tipi"] == "y2c2")].iloc[0]
    h = i["06"]["hane"]["y2c2"]
    assert h["ev"]["oda_tipi"] == "2+1" and h["ev"]["m2"] == 59.1
    assert h["net"] == int(math.floor(r["net"] + 0.5)) and h["brut_iki_gelir_kisi_basi"] == int(math.floor(r["brut_iki_gelir_kisi_basi"] + 0.5))
    assert i["06"]["hane"]["y2c4"]["ev"] == {"oda_tipi": "3+1", "m2": 72.5}


def test_web_veri_serilestirme_tek_satir_js(sozlesme, tmp_path):
    yol = web_veri.yaz(sozlesme, tmp_path / "gecim81.js")
    metin = yol.read_text(encoding="utf-8")
    assert metin.startswith("window.GECIM81 = {") and metin.rstrip("\n").endswith("};") and metin.count("\n") == 1
    assert web_veri.ayristir(metin) == json.loads(json.dumps(sozlesme, ensure_ascii=False))
    assert "NaN" not in metin and "Infinity" not in metin and "İstanbul" in metin       # UTF-8, ASCII kaçışı yok
    with pytest.raises(web_veri.WebVeriHatasi):
        web_veri.ayristir("window.GECIM81 = {};\nfoo\n")


def test_web_veri_y1c0_uyusmazsa_hata(tablo, maas, kira):
    sonuc, _ = maas
    bozuk = tablo.copy()
    bozuk.loc[(bozuk["hane_tipi"] == "y1c0") & (bozuk["plaka"] == 6), "net"] += 5.0
    with pytest.raises(web_veri.WebVeriHatasi, match="y1c0"):
        web_veri.uret(hane=bozuk, maas=sonuc, kira=kira, tarih="2026-12-20")


@pytest.mark.skipif(not web_veri.HEDEF.exists(), reason="tasarim/veri/gecim81.js yok (python -m gecim81.web_veri)")
def test_web_veri_uretilmis_dosya_sozlesmeye_uyar():
    v = web_veri.ayristir(web_veri.HEDEF.read_text(encoding="utf-8"))
    assert len(v["iller"]) == 81 and len(v["meta"]["hane_tipleri"]) == 10
    assert all(len(i["hane"]) == 10 and all(h is not None for h in i["hane"].values()) for i in v["iller"])
    maas = pd.read_csv(KOK / "cikti" / "maas_81_il.csv").sort_values("plaka")
    for i, (_, r) in zip(v["iller"], maas.iterrows()):
        assert abs(i["hane"]["y1c0"]["net"] - r["net_aylik"]) <= 0.5
        assert abs(i["hane"]["y1c0"]["brut_tek_gelir"] - r["brut_aylik"]) <= 0.5
