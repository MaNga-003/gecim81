"""gecim81.sepet testleri.

ÖNEMLİ: TÜİK ortalama fiyat tablosunda gıda ve su yoktur (config fiyat_acigi). Bu testlerdeki gıda ve su
fiyatları SAHTE, yalnızca test içindir ve hiçbir sonuca girmez. Testler fiyat DÜZEYİNİ değil, kuralları
ölçer: ölçekleme, çifte sayım yokluğu, monotonluk, eşitlikler, config-veri tutarlılığı.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from gecim81 import anahtar as ak  # noqa: E402
from gecim81 import isinma, sepet, veri  # noqa: E402

PLAKALAR = list(range(1, 82))


# -----------------------------------------------------------------------------------------
# Ortak girdiler
# -----------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def cfg():
    return sepet.yukle_config()


@pytest.fixture(scope="module")
def sahte_fiyat(cfg):
    """SAHTE ulusal fiyatlar (yalnızca test): her gıda kalemi için farklı, pozitif sayı; su için bir sayı."""
    f = {k["id"]: 10.0 + 7.0 * i for i, k in enumerate(cfg["gida"]["kalemler"])}
    f["su"] = 50.0
    return f


@pytest.fixture(scope="module")
def sahte_kira():
    """SAHTE kira tablosu: plakaya göre artan TL/m2."""
    return pd.DataFrame({"plaka": PLAKALAR, "kira_m2": [100.0 + 5.0 * p for p in PLAKALAR]})


@pytest.fixture(scope="module")
def tufe():
    return sepet.tufe_son_fiyatlar()


@pytest.fixture(scope="module")
def sonuc(sahte_kira, sahte_fiyat, tufe):
    return sepet.il_sepeti(sahte_kira, fiyatlar=sahte_fiyat, tufe=tufe)


@pytest.fixture(scope="module")
def bsgp_100():
    """Her bölgede her grup endeksi tam 100 olan sahte BSGP tablosu."""
    b = veri.oku_bsgp_grup(2024).copy()
    for s, _ in veri.BSGP_GRUPLARI:
        b[s] = 100.0
    return b


# -----------------------------------------------------------------------------------------
# Biçim ve doluluk
# -----------------------------------------------------------------------------------------
def test_uzun_tablo_sutunlari_ve_doluluk(sonuc, cfg):
    uzun, _ = sonuc
    assert list(uzun.columns) == ["plaka", "il", "kalem", "grup", "tutar_tl", "yontem"]
    assert uzun["plaka"].nunique() == 81
    assert uzun.notna().all().all()
    assert np.isfinite(uzun["tutar_tl"]).all()
    assert (uzun["tutar_tl"] >= 0).all()
    # Her ilde aynı kalem kümesi ve beklenen sayı: 2 konut + 3 enerji-su + 30 gıda + 8 göreli (lokanta dahil değil)
    gorece_dahil = [k for k in cfg["gorece_yontem"]["kalemler"] if k.get("dahil", True)]
    beklenen = 2 + 3 + len(cfg["gida"]["kalemler"]) + len(gorece_dahil)
    sayim = uzun.groupby("plaka").size()
    assert (sayim == beklenen).all()
    assert uzun.groupby("plaka")["kalem"].apply(tuple).nunique() == 1


def test_kalem_gruplari_ve_yontemler(sonuc):
    uzun, _ = sonuc
    assert set(uzun["grup"]) == {"konut", "enerji_su", "gida", "diger"}
    assert set(uzun["yontem"]) <= {"tcmb_birim_kira", "sabit", "normatif_tufe", "normatif_dis_fiyat",
                                   "gorece_hbs_bsgp", "sabit_sifir"}
    assert (uzun.loc[uzun["kalem"] == "kira", "yontem"] == "tcmb_birim_kira").all()


def test_genis_ozet(sonuc, cfg):
    uzun, g = sonuc
    assert len(g) == 81 and g["plaka"].tolist() == PLAKALAR
    assert g.notna().all().all()
    kalemler = ["kira", "aidat", "elektrik", "dogalgaz", "su", "gida", "giyim", "ev_esyasi_bakim", "saglik",
                "ulasim", "iletisim", "sosyal_kultur", "kisisel_bakim_cesitli", "egitim"]
    assert all(c in g.columns for c in kalemler)
    assert "lokanta" not in g.columns       # config: dahil false
    # Geniş ozet toplamı uzun tablonun toplamına eşit
    ara = uzun.groupby("plaka")["tutar_tl"].sum().reindex(PLAKALAR).to_numpy()
    assert np.allclose(g["ara_toplam_tl"], ara, rtol=1e-12)
    assert np.allclose(g[kalemler].sum(axis=1), g["ara_toplam_tl"], rtol=1e-12)
    # Net = ara toplam x 1,05 (config beklenmedik_gider_carpani)
    assert cfg["parametreler"]["beklenmedik_gider_carpani"] == 1.05
    assert np.allclose(g["net_ihtiyac_tl"], g["ara_toplam_tl"] * 1.05, rtol=1e-12)
    assert (g["net_ihtiyac_tl"] > g["ara_toplam_tl"]).all()
    assert (g["egitim"] == 0).all()


# -----------------------------------------------------------------------------------------
# Kira
# -----------------------------------------------------------------------------------------
def test_kira_alan_carpi_birim_kira_ve_bsgp_olceklenmez(sahte_kira, sahte_fiyat, tufe, cfg):
    """Gerçek BSGP'de bile (Konut endeksi İstanbul'da 147) kira = m2 x kira_m2: çifte sayım yok."""
    _, g = sepet.il_sepeti(sahte_kira, fiyatlar=sahte_fiyat, tufe=tufe)   # gerçek BSGP
    alan = cfg["konut"]["alan_m2"]
    prim = sepet.kucuk_daire_primi_il(sepet.yukle_config(), g["ibbs2"] if "ibbs2" in g else ["TR10"] * len(g))
    beklenen = alan * sahte_kira.set_index("plaka")["kira_m2"].reindex(PLAKALAR).to_numpy() * prim
    assert np.allclose(g["kira"], beklenen, rtol=1e-12)
    assert alan == 50 and cfg["konut"]["kira"]["bsgp_olcekleme"] is False


def test_kira_arttikca_toplam_artar(sahte_kira, sahte_fiyat, tufe, sonuc):
    _, g0 = sonuc
    k = sahte_kira.copy()
    k.loc[k["plaka"] == 34, "kira_m2"] += 100.0
    _, g1 = sepet.il_sepeti(k, fiyatlar=sahte_fiyat, tufe=tufe)
    fark = (g1["ara_toplam_tl"] - g0["ara_toplam_tl"]).to_numpy()
    prim = float(sepet.kucuk_daire_primi_il(sepet.yukle_config(), ["TR10"])[0])
    assert fark[33] == pytest.approx(100.0 * 50 * prim)               # yalnızca kira kadar artar
    assert np.allclose(np.delete(fark, 33), 0.0)                      # diğer iller değişmez
    assert (g1["net_ihtiyac_tl"] - g0["net_ihtiyac_tl"]).iloc[33] == pytest.approx(100.0 * 50 * prim * 1.05)
    # Kira dışı kalemler kiradan bağımsız
    diger = [c for c in g0.columns if c not in ("kira", "ara_toplam_tl", "net_ihtiyac_tl")]
    pd.testing.assert_frame_equal(g0[diger], g1[diger])


def test_kira_tablosu_dogrulama(sahte_kira, sahte_fiyat, tufe):
    with pytest.raises(sepet.SepetHatasi, match="kira_m2"):
        sepet.il_sepeti(sahte_kira[sahte_kira["plaka"] != 13], fiyatlar=sahte_fiyat, tufe=tufe)   # eksik il
    nan = sahte_kira.copy()
    nan.loc[0, "kira_m2"] = np.nan
    with pytest.raises(sepet.SepetHatasi):
        sepet.il_sepeti(nan, fiyatlar=sahte_fiyat, tufe=tufe)
    neg = sahte_kira.copy()
    neg.loc[5, "kira_m2"] = -1
    with pytest.raises(sepet.SepetHatasi):
        sepet.il_sepeti(neg, fiyatlar=sahte_fiyat, tufe=tufe)
    cift = pd.concat([sahte_kira, sahte_kira.iloc[[0]]])
    with pytest.raises(sepet.SepetHatasi, match="yinelenen"):
        sepet.il_sepeti(cift, fiyatlar=sahte_fiyat, tufe=tufe)
    with pytest.raises(sepet.SepetHatasi):
        sepet.il_sepeti(sahte_kira.rename(columns={"kira_m2": "x"}), fiyatlar=sahte_fiyat, tufe=tufe)


# -----------------------------------------------------------------------------------------
# Normatif ve göreli kalemler: BSGP = 100 ise ulusal fiyat
# -----------------------------------------------------------------------------------------
def test_bsgp_100_ise_normatif_kalem_miktar_carpi_ulusal_fiyat(sahte_kira, sahte_fiyat, tufe, cfg, bsgp_100):
    uzun, g = sepet.il_sepeti(sahte_kira, fiyatlar=sahte_fiyat, tufe=tufe, bsgp=bsgp_100)
    es = cfg["enerji_su"]
    assert np.allclose(g["elektrik"], es["elektrik"]["miktar_aylik"] * tufe["Elektrik"])
    # Doğalgaz miktarı ilin ısınma gün-derecesine bağlıdır (config iklim_olcekleme.yontem); BSGP'den bağımsızdır.
    assert np.allclose(g["dogalgaz"], isinma.il_gaz_m3(cfg, g["plaka"].to_numpy()) * tufe["Doğalgaz"])
    assert np.allclose(g["su"], es["su"]["miktar_aylik"] * sahte_fiyat["su"])
    for k in cfg["gida"]["kalemler"]:
        t = uzun.loc[uzun["kalem"] == k["id"], "tutar_tl"]
        assert len(t) == 81
        assert np.allclose(t, k["aylik_miktar"] * sahte_fiyat[k["id"]]), k["id"]
    gida_ulusal = sum(k["aylik_miktar"] * sahte_fiyat[k["id"]] for k in cfg["gida"]["kalemler"])
    assert np.allclose(g["gida"], gida_ulusal)
    # Göreli kalemler: gida_TL_ulusal x oran
    oran = sepet.gorece_oranlar(cfg)
    for kid in ("giyim", "ev_esyasi_bakim", "saglik", "ulasim", "iletisim", "sosyal_kultur", "kisisel_bakim_cesitli"):
        assert np.allclose(g[kid], gida_ulusal * oran[kid]), kid


def test_bsgp_gercek_oldugunda_olcekleme_tam_pli_kadar(sahte_kira, sahte_fiyat, tufe, cfg, sonuc, bsgp_100):
    """Gerçek BSGP sonucu / BSGP=100 sonucu = tam olarak o ilin grup endeksi/100 (fiyat farkı bir kez sayılır)."""
    _, g100 = sepet.il_sepeti(sahte_kira, fiyatlar=sahte_fiyat, tufe=tufe, bsgp=bsgp_100)
    _, g = sonuc
    e = sepet.il_endeksleri().set_index("plaka")
    beklenen_pli = {"gida": "gida", "giyim": "giyim", "ev_esyasi_bakim": "ev_esyasi", "saglik": "saglik",
                    "ulasim": "ulastirma", "iletisim": "haberlesme", "sosyal_kultur": "eglence_kultur",
                    "kisisel_bakim_cesitli": "cesitli"}
    for kalem, sutun in beklenen_pli.items():
        oran = (g[kalem] / g100[kalem]).to_numpy()
        assert np.allclose(oran, e[sutun].reindex(PLAKALAR).to_numpy() / 100.0, rtol=1e-12), kalem
    # Ölçeklenmeyen kalemler: gerçek BSGP'de de aynı
    for kalem in ("kira", "aidat", "elektrik", "dogalgaz", "su", "egitim"):
        assert np.allclose(g[kalem], g100[kalem]), kalem
    # Bölgeler arası gerçek fark var (test sahte endeksle karışmasın)
    assert g["gida"].nunique() > 1


def test_ayni_bolgedeki_illerde_kira_disi_kalemler_esit(sonuc):
    uzun, _ = sonuc
    a = ak.anahtar()
    bolge_grup = a.groupby("ibbs2_kodu")["plaka"].apply(list)
    ciftler = [p for p in bolge_grup if len(p) >= 2]
    assert len(ciftler) >= 10      # 26 bölgenin çoğu birden çok il içerir
    # Doğalgaz hariç: miktarı il HDD'sine bağlıdır, aynı BSGP bölgesindeki iller farklı gün-dereceye sahip olabilir.
    kira_disi = uzun[~uzun["kalem"].isin(["kira", "dogalgaz"])].pivot(index="plaka", columns="kalem", values="tutar_tl")
    for plakalar in ciftler:
        ref = kira_disi.loc[plakalar[0]]
        for p in plakalar[1:]:
            assert np.allclose(kira_disi.loc[p], ref, rtol=1e-12), (plakalar[0], p)


def test_ulasim_oraninda_arac_yakiti_degil_gorece_yontem(cfg):
    ulasim = [k for k in cfg["gorece_yontem"]["kalemler"] if k["id"] == "ulasim"][0]
    assert ulasim["normatif_alternatif"]["etkin"] is False     # tarife yok: v1 üst sınır (göreli)


def test_lokanta_dahil_degil_egitim_sifir(sonuc, cfg):
    uzun, _ = sonuc
    assert "lokanta" not in set(uzun["kalem"])
    assert (uzun.loc[uzun["kalem"] == "egitim", "tutar_tl"] == 0).all()
    assert (uzun.loc[uzun["kalem"] == "egitim", "yontem"] == "sabit_sifir").all()


# -----------------------------------------------------------------------------------------
# Hata yolları
# -----------------------------------------------------------------------------------------
def test_kisi_sayisi_1_disinda_v2(sahte_kira, sahte_fiyat, tufe):
    for n in (0, 2, 4):
        with pytest.raises(NotImplementedError):
            sepet.il_sepeti(sahte_kira, kisi_sayisi=n, fiyatlar=sahte_fiyat, tufe=tufe)


def test_eksik_fiyatta_hata_sessiz_tahmin_yok(sahte_kira, sahte_fiyat, tufe):
    eksik = dict(sahte_fiyat)
    eksik.pop("domates")
    with pytest.raises(sepet.FiyatKaynagiYok, match="domates"):
        sepet.il_sepeti(sahte_kira, fiyatlar=eksik, tufe=tufe)
    sifir = dict(sahte_fiyat, su=0.0)
    with pytest.raises(sepet.SepetHatasi):
        sepet.il_sepeti(sahte_kira, fiyatlar=sifir, tufe=tufe)
    nan = dict(sahte_fiyat, ekmek=float("nan"))
    with pytest.raises(sepet.SepetHatasi):
        sepet.il_sepeti(sahte_kira, fiyatlar=nan, tufe=tufe)


def test_fiyat_dosyasi_yoksa_hata(tmp_path):
    with pytest.raises(sepet.FiyatKaynagiYok):
        sepet.ek_fiyatlari_oku(tmp_path / "yok.csv")


def test_fiyat_dosyasi_kaynak_ve_tarih_zorunlu(tmp_path):
    p = tmp_path / "f.csv"
    p.write_text("id,fiyat_tl,birim,kaynak,tarih\nsut,30,L,,2026-11-01\n", encoding="utf-8")
    with pytest.raises(sepet.SepetHatasi, match="kaynak"):
        sepet.ek_fiyatlari_oku(p)
    p.write_text("id,fiyat_tl,birim,kaynak,tarih\nsut,30,L,https://ornek,2026-11-01\n", encoding="utf-8")
    assert len(sepet.ek_fiyatlari_oku(p)) == 1


def test_fiyat_dataframe_birim_uyumsuzlugu(sahte_kira, sahte_fiyat, tufe, cfg):
    df = pd.DataFrame({"id": list(sahte_fiyat), "fiyat_tl": list(sahte_fiyat.values())})
    df["birim"] = [next((k["birim"] for k in cfg["gida"]["kalemler"] if k["id"] == i), "m3") for i in df["id"]]
    _, g = sepet.il_sepeti(sahte_kira, fiyatlar=df, tufe=tufe)           # doğru birim: geçer
    assert len(g) == 81
    df.loc[df["id"] == "sut", "birim"] = "kg"                            # süt L olmalı
    with pytest.raises(sepet.SepetHatasi, match="sut"):
        sepet.il_sepeti(sahte_kira, fiyatlar=df, tufe=tufe)


def test_ek_fiyat_dosyasi_varsa_biçimi_gecerli(cfg):
    """data/gida_fiyat.csv bağlandığında gerçek tabloyu doğrular; yoksa atlanır."""
    if not sepet.EK_FIYAT_YOLU.exists():
        pytest.skip("data/gida_fiyat.csv henüz yok (fiyat açığı açık)")
    df = sepet.ek_fiyatlari_oku()
    gerekli = set(sepet._gerekli_ek_fiyatlar(cfg))
    assert gerekli <= set(df["id"]), sorted(gerekli - set(df["id"]))
    assert (df["fiyat_tl"] > 0).all()
    sepet._fiyatlari_coz(df, cfg)    # birim uyumu dahil


# -----------------------------------------------------------------------------------------
# Config-veri tutarlılığı (ham dosyalardan bağımsız yeniden hesap)
# -----------------------------------------------------------------------------------------
def test_tufe_son_fiyatlar_config_ile_ayni(tufe, cfg):
    maddeler = cfg["fiyat_tablosu"]["maddeler"]
    assert len(maddeler) == 6 and set(tufe) == {m["ad"] for m in maddeler}
    for m in maddeler:
        assert tufe[m["ad"]] == pytest.approx(m["kasim_2026"], abs=1e-4), m["ad"]
    # Büyüklük aralığı: birimler çıkarım, yanlış birim 10 kat sapmaya yol açardı
    assert 1 < tufe["Elektrik"] < 20          # TL/kWh
    assert 5 < tufe["Doğalgaz"] < 100         # TL/m3
    assert veri.TUFE_BIRIMLERI["0451001"] == "TL/kWh" and veri.TUFE_BIRIMLERI["0452101"] == "TL/m3"


def test_enerji_kalemleri_tufe_maddesine_bagli(cfg):
    es = cfg["enerji_su"]
    assert es["elektrik"]["tufe_maddesi"] == "Elektrik" and es["elektrik"]["birim"] == "kWh"
    assert es["dogalgaz"]["tufe_maddesi"] == "Doğalgaz" and es["dogalgaz"]["birim"] == "m3"
    # Aylık profilin yıllık ortalaması config'teki ortalamayla uyumlu (hane 1.031 m3 x oda oranı / 12)
    profil = list(es["dogalgaz"]["hane_aylik_m3_profil"].values())
    assert sum(profil) == es["dogalgaz"]["hane_yillik_toplam_m3"]
    assert es["dogalgaz"]["miktar_aylik_yillik_ortalama"] == pytest.approx(
        sum(profil) / 12 * es["olcek_orani"]["deger"], abs=0.1)


def test_oda_orani_dosyadan_dogrulanir(cfg):
    o = veri.oku_oda_sayisi()
    ort = float((o["ortalama_oda"] * o["hane_sayisi"]).sum() / o["hane_sayisi"].sum())
    assert ort == pytest.approx(cfg["konut"]["oda_tablosu"]["ortalama_oda_referans"], abs=1e-4)
    oran = cfg["konut"]["oda_sayisi"] / ort
    assert oran == pytest.approx(cfg["enerji_su"]["olcek_orani"]["deger"], abs=1e-4)
    es = cfg["enerji_su"]
    # 2.824 kWh/yıl x oran / 12 = 132 kWh/ay (config miktar_hesabi)
    assert es["elektrik"]["miktar_aylik"] == pytest.approx(2824 / 12 * oran, abs=0.6)


def test_gorece_oranlar_config_ve_hbs_referansi_ile_ayni(cfg):
    oran = sepet.gorece_oranlar(cfg)
    for k in cfg["gorece_yontem"]["kalemler"]:
        assert oran[k["id"]] == pytest.approx(k["oran"], abs=1e-3), k["id"]    # config 4 hane yuvarlar (egitim 0,0156)
    # Pay referansı: dosyadan yeniden hesap
    h = veri.oku_hbs_gelir_dilimi()
    h = h[(h["dilim"] == 2) & (h["donem"] == "2023-25")]
    pay = h.groupby("grup")["pay_yuzde"].mean()
    ref = cfg["gorece_yontem"]["referans_paylar_2_dilim_2023_25"]
    for ad, deger in ref.items():
        assert pay[sepet._hbs_anahtari(ad)] == pytest.approx(deger, abs=0.01), ad
    assert pay["gida"] == pytest.approx(27.418, abs=0.01)


def test_gorece_oranlar_makul(cfg):
    oran = sepet.gorece_oranlar(cfg)
    assert all(0 < v < 1 for v in oran.values())
    assert sum(v for k, v in oran.items() if k not in ("egitim", "lokanta")) == pytest.approx(1.2229, abs=0.005)


def test_bsgp_adlari_config_ile_eslesir(cfg):
    adlar = {ad for _, ad in veri.BSGP_GRUPLARI}
    assert set(cfg["bsgp_gruplari"]) == adlar
    kullanilan = {k["bsgp_grubu"] for k in cfg["gida"]["kalemler"]} | {
        k["bsgp_grubu"] for k in cfg["gorece_yontem"]["kalemler"]}
    assert kullanilan <= adlar, kullanilan - adlar
    assert "Konut" not in kullanilan       # konut grubu hiçbir kalemi ölçeklemez
    assert cfg["enerji_su"]["elektrik"]["bsgp_grubu"] is None
    assert cfg["enerji_su"]["dogalgaz"]["bsgp_grubu"] is None


def test_il_endeksleri_81_il_ve_bolge_eslesmesi():
    e = sepet.il_endeksleri()
    assert len(e) == 81 and e["plaka"].tolist() == PLAKALAR
    assert e.isna().sum().sum() == 0
    b = veri.oku_bsgp_grup(2024).set_index("ibbs2_kodu")
    # İstanbul (34) TR10; BSGP 2024 TR10 gıda 105,492 (VERI_SOZLUGU ölçümü)
    assert e.loc[e["plaka"] == 34, "gida"].iloc[0] == pytest.approx(b.loc["TR10", "gida"])
    assert e.loc[e["plaka"] == 34, "konut"].iloc[0] == pytest.approx(147.285, abs=1e-3)


def test_gida_porsiyon_toplamlari_tuber_desenine_uyar(cfg):
    """Config'teki aylık miktarlar kendi içinde tutarlı: porsiyon toplamları TÜBER 2.200 kcal desenine eşit."""
    gun = cfg["parametreler"]["gun_sayisi_ay"]
    hafta = cfg["parametreler"]["hafta_sayisi_ay"]
    por_gun: dict[str, float] = {}
    for k in cfg["gida"]["kalemler"]:
        if "porsiyon_gun" in k:
            p = k["porsiyon_gun"]
        elif "porsiyon_hafta" in k:
            p = k["porsiyon_hafta"] / 7
        elif "porsiyon_ay" in k:
            p = k["porsiyon_ay"] / gun
        else:
            continue
        por_gun[k["tuber_grubu"]] = por_gun.get(k["tuber_grubu"], 0.0) + p
    d = cfg["gida"]["tuber_2200_deseni"]
    assert por_gun["sut_grubu"] == pytest.approx(d["sut_yogurt_peynir_por_gun"], abs=0.01)
    assert por_gun["et_grubu"] == pytest.approx(d["et_tavuk_balik_yumurta_por_gun"], abs=0.01)
    assert por_gun["ekmek_tahil"] == pytest.approx(d["ekmek_tahil_por_gun"], abs=0.01)
    assert por_gun["sebze"] == pytest.approx(d["sebze_por_gun"], abs=0.01)
    assert por_gun["meyve"] == pytest.approx(d["meyve_por_gun"], abs=0.01)
    assert por_gun["kuruyemis"] == pytest.approx(d["kuruyemis_tohum_por_gun"], abs=0.01)
    assert por_gun["baklagil"] * 7 == pytest.approx(d["kuru_baklagil_por_hafta"], abs=0.01)
    # Haftalık dağılımlar
    k = {x["id"]: x for x in cfg["gida"]["kalemler"]}
    assert k["balik"]["porsiyon_hafta"] == d["balik_por_hafta"]
    assert k["yumurta"]["porsiyon_hafta"] == d["yumurta_por_hafta"]
    # Yağ ve şeker: günlük gram -> aylık miktar (yağ L, yoğunluk 0,915 kg/L)
    assert k["seker"]["aylik_miktar"] == pytest.approx(k["seker"]["gun_g"] * gun / 1000, rel=0.02)
    assert k["cay"]["aylik_miktar"] == pytest.approx(k["cay"]["gun_g"] * gun / 1000, rel=0.02)
    for yid in ("aycicek_yagi", "zeytinyagi"):
        assert k[yid]["aylik_miktar"] == pytest.approx(k[yid]["gun_g"] * gun / 915, rel=0.02), yid
    assert k["yumurta"]["aylik_miktar"] == pytest.approx(k["yumurta"]["porsiyon_hafta"] * 2 * hafta, rel=0.01)


def test_gida_enerji_kcal_hedefi(cfg):
    """kcal/100g config'te varsa toplam enerji hedefin +-%10'u olmalı; yoksa atlanır (alan henüz yok)."""
    kalemler = cfg["gida"]["kalemler"]
    if not all("kcal_100g" in k for k in kalemler):
        pytest.skip("config gida kalemlerinde kcal_100g yok; enerji testi alan eklenince çalışır")
    gun = cfg["parametreler"]["gun_sayisi_ay"]
    toplam = 0.0
    for k in kalemler:
        gram = k["aylik_miktar"] * (k["adet_g"] if k["birim"] == "adet" else 1000.0)
        toplam += gram / 100.0 * k["kcal_100g"] / gun
    hedef = cfg["gida"]["enerji_hedefi"]["kcal_gun"]
    assert abs(toplam - hedef) <= 0.10 * hedef


def test_gida_kalemleri_tufede_yok_ve_fiyatlari_istenir(cfg):
    """Config dürüst: 30 gıda satırının hiçbirinin TÜFE maddesi yok; hepsi dış fiyat ister."""
    kalemler = cfg["gida"]["kalemler"]
    assert len(kalemler) == 30
    assert all(k["tufe_maddesi"] is None for k in kalemler)
    gerekli = sepet._gerekli_ek_fiyatlar(cfg)
    assert set(gerekli) == {k["id"] for k in kalemler} | {"su"}
    assert len({k["id"] for k in kalemler}) == 30


def test_ayni_girdi_ayni_sonuc_ve_girdi_degismez(sahte_kira, sahte_fiyat, tufe, sonuc):
    kopya = sahte_kira.copy()
    u2, g2 = sepet.il_sepeti(sahte_kira, fiyatlar=sahte_fiyat, tufe=tufe)
    pd.testing.assert_frame_equal(sahte_kira, kopya)
    pd.testing.assert_frame_equal(u2, sonuc[0])
    pd.testing.assert_frame_equal(g2, sonuc[1])
