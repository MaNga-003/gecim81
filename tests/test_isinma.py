"""gecim81.isinma testleri: doğalgazda il bazında ısınma ölçeklemesi (docs/ISINMA_YONTEMI.md).

Ağ gerektirmez. Yapısal testler SAHTE kira ve gıda/su fiyatıyla (yalnızca kuralları ölçer, hiçbir sonuca girmez) çalışır;
`sabit_ulusal`'ın eski çıktıyı birebir verdiği testi gerçek çıktı anlık görüntüsüyle (cikti/isinma_oncesi_maas.csv) yapılır.
"""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from gecim81 import hesapla, isinma, sepet  # noqa: E402

PLAKALAR = list(range(1, 82))
GERCEK_FIYAT_VAR = sepet.EK_FIYAT_YOLU.exists()
ONCEKI = KOK / "cikti" / "isinma_oncesi_maas.csv"
ONCEKI_DOKUM = KOK / "cikti" / "isinma_oncesi_kalem_dokumu.csv"


# -----------------------------------------------------------------------------------------
# Ortak girdiler
# -----------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def cfg():
    return sepet.yukle_config()


def _cfg_yontem(yontem):
    c = sepet.yukle_config()
    c["enerji_su"]["dogalgaz"]["iklim_olcekleme"]["yontem"] = yontem
    return c


@pytest.fixture(scope="module")
def il():
    return isinma.il_tablosu()


@pytest.fixture(scope="module")
def sahte_fiyat(cfg):
    f = {k["id"]: 10.0 + 7.0 * i for i, k in enumerate(cfg["gida"]["kalemler"])}
    f["su"] = 50.0
    return f


@pytest.fixture(scope="module")
def sahte_kira():
    return pd.DataFrame({"plaka": PLAKALAR, "kira_m2": [100.0 + 5.0 * p for p in PLAKALAR]})


@pytest.fixture(scope="module")
def tufe():
    return sepet.tufe_son_fiyatlar()


def _sepet(yontem, sahte_kira, sahte_fiyat, tufe):
    return sepet.il_sepeti(sahte_kira, fiyatlar=sahte_fiyat, tufe=tufe, cfg=_cfg_yontem(yontem))


@pytest.fixture(scope="module")
def sepetler(sahte_kira, sahte_fiyat, tufe):
    return {y: _sepet(y, sahte_kira, sahte_fiyat, tufe) for y in isinma.YONTEMLER}


def _ag_ort(deger, w):
    return float(np.sum(np.asarray(deger) * np.asarray(w)) / np.sum(w))


# -----------------------------------------------------------------------------------------
# Ulusal ortalama
# -----------------------------------------------------------------------------------------
@pytest.mark.parametrize("yontem", isinma.YONTEMLER)
def test_ulusal_ortalama_korunuyor(yontem, il):
    c = _cfg_yontem(yontem)
    ulusal = c["enerji_su"]["dogalgaz"]["miktar_aylik_yillik_ortalama"]
    m3 = isinma.il_gaz_m3(c)
    assert len(m3) == 81
    assert abs(_ag_ort(m3, il["w"]) - ulusal) <= 0.1       # doğalgazlı hane ağırlıklı ortalama 48,1 m3'ü 0,1 içinde korur
    assert ulusal == 48.1


def test_yapilandirilan_yontemde_de_ulusal_ortalama_korunuyor(cfg, il):
    assert abs(_ag_ort(isinma.il_gaz_m3(cfg), il["w"]) - 48.1) <= 0.1


@pytest.mark.parametrize("b", [0.2, 0.35, 0.7, 1.0, 1.6])
def test_carpanin_agirlikli_ortalamasi_bir(b, il):
    f = isinma.carpan(il["hdd"].to_numpy(), il["w"].to_numpy(), "us_hdd", b)
    assert _ag_ort(f, il["w"]) == pytest.approx(1.0, abs=1e-12)


def test_orantili_hdd_ref_agirlikli_hdd_ortalamasi(il):
    ref = isinma.hdd_ref(il["hdd"].to_numpy(), il["w"].to_numpy(), 1.0)
    assert ref == pytest.approx(_ag_ort(il["hdd"], il["w"]), rel=1e-12)


# -----------------------------------------------------------------------------------------
# Yön ve taban
# -----------------------------------------------------------------------------------------
@pytest.mark.parametrize("yontem", isinma.YONTEMLER)
def test_hdd_ile_monoton(yontem, il):
    m3 = pd.Series(isinma.il_gaz_m3(_cfg_yontem(yontem)), index=il["plaka"])
    s = m3.loc[il.sort_values("hdd")["plaka"]].to_numpy()
    assert (np.diff(s) >= -1e-9).all()
    if yontem != "sabit_ulusal":
        assert s[-1] > s[0]          # ve gerçekten değişiyor


@pytest.mark.parametrize("yontem", ["orantili_hdd", "us_hdd"])
def test_dogu_carpani_en_az_bir(yontem, il):
    m3 = pd.Series(isinma.il_gaz_m3(_cfg_yontem(yontem)), index=il["plaka"]).to_frame("m3").join(il.set_index("plaka"))
    dogu = m3[m3["bolge"] == "Doğu Anadolu"]
    carpan = _ag_ort(dogu["m3"], dogu["w"]) / 48.1
    assert carpan >= 1.0
    for ad in ("Erzurum", "Kars", "Ardahan", "Ağrı"):
        assert m3.loc[m3["il"] == ad, "m3"].iloc[0] / 48.1 >= 1.0, ad


@pytest.mark.parametrize("yontem", ["orantili_hdd", "us_hdd"])
def test_sicak_iller_ulusalin_altinda(yontem, il):
    m3 = pd.Series(isinma.il_gaz_m3(_cfg_yontem(yontem)), index=il["plaka"]).to_frame("m3").join(il.set_index("plaka"))
    for ad in ("Antalya", "Mersin", "Adana"):
        assert m3.loc[m3["il"] == ad, "m3"].iloc[0] < 48.1, ad


@pytest.mark.parametrize("yontem", ["orantili_hdd", "us_hdd"])
def test_taban_altina_inmez_ve_pozitif(yontem):
    t = isinma.taban_payi()
    m3 = isinma.il_gaz_m3(_cfg_yontem(yontem))
    assert (m3 >= 48.1 * t - 1e-9).all()
    assert np.isfinite(m3).all() and (m3 > 0).all()


def test_taban_payi_dosyadan_ve_makul():
    o = isinma.bolge_ozeti()
    r = o[(o["bolge"] == "ULUSAL") & (o["donem"] == isinma.SON12)].iloc[0]
    assert isinma.taban_payi() == pytest.approx(r[isinma.YAZ_TABAN_SUTUNU] * 12 / r["yillik_m3"], rel=1e-12)
    assert 0.1 < isinma.taban_payi() < 0.3


def test_gaz_kullanmayan_iller_de_ayni_formulu_alir(il):
    """Doğalgaz payı < %20 olan illerde de değer var; gaz-eşdeğeri basitleştirmesi (belge bölüm 6)."""
    from gecim81 import veri
    y = veri.oku_isinma_yakiti().set_index("plaka")["dogalgaz_pay"]
    dusuk = y[y < 20].index.tolist()
    assert len(dusuk) >= 3
    m3 = pd.Series(isinma.il_gaz_m3(_cfg_yontem("us_hdd")), index=il["plaka"])
    assert np.isfinite(m3.loc[dusuk]).all() and (m3.loc[dusuk] > 0).all()


# -----------------------------------------------------------------------------------------
# sabit_ulusal geri dönüşü ve etki alanı
# -----------------------------------------------------------------------------------------
def test_sabit_ulusal_her_ilde_48_1(sepetler, tufe):
    _, g = sepetler["sabit_ulusal"]
    assert np.allclose(g["dogalgaz"], 48.1 * tufe["Doğalgaz"], rtol=1e-12)


def test_yontem_anahtari_yoksa_sabit_ulusal(tufe, sahte_kira, sahte_fiyat):
    c = sepet.yukle_config()
    del c["enerji_su"]["dogalgaz"]["iklim_olcekleme"]["yontem"]
    assert isinma.yontem_ayari(c) == "sabit_ulusal"
    _, g = sepet.il_sepeti(sahte_kira, fiyatlar=sahte_fiyat, tufe=tufe, cfg=c)
    assert np.allclose(g["dogalgaz"], 48.1 * tufe["Doğalgaz"], rtol=1e-12)


def test_gecersiz_yontem_hata(sahte_kira, sahte_fiyat, tufe):
    with pytest.raises(isinma.IsinmaHatasi):
        sepet.il_sepeti(sahte_kira, fiyatlar=sahte_fiyat, tufe=tufe, cfg=_cfg_yontem("rastgele"))


@pytest.mark.skipif(not (ONCEKI.exists() and GERCEK_FIYAT_VAR), reason="isinma_oncesi_maas.csv ya da gerçek fiyat yok")
def test_sabit_ulusal_eski_ciktiyi_birebir_verir():
    """cikti/isinma_oncesi_maas.csv ısınma ölçeklemesinden ÖNCEKİ anlık görüntüdür (bayt bayt).

    Girdi verileri (fiyat, kira, TÜFE) güncellenirse bu anlık görüntü de bilinçli olarak yenilenmelidir.
    """
    kira, _ = hesapla.kira_oku()
    c = _cfg_yontem("sabit_ulusal")
    c["konut"]["kucuk_daire_primi"]["yontem"] = "yok"      # anlık görüntü küçük daire priminden de önce
    sonuc, dokum = hesapla.hesapla(kira, cfg=c)
    yeni = hesapla.csv_tablosu(sonuc).to_csv(index=False, encoding="utf-8", lineterminator="\n")
    eski = ONCEKI.read_bytes().decode("utf-8").replace("\r\n", "\n")
    assert yeni == eski
    if ONCEKI_DOKUM.exists():
        d = dokum.copy()
        d["tutar_tl_10"] = hesapla.yuvarla(d["tutar_tl"])
        assert d.to_csv(index=False, encoding="utf-8", lineterminator="\n") == \
            ONCEKI_DOKUM.read_bytes().decode("utf-8").replace("\r\n", "\n")


TUREYEN_SUTUNLAR = {"dogalgaz", "enerji_su", "ara_toplam", "beklenmedik", "net_aylik", "net_alt90", "net_ust90",
                    "brut_aylik", "brut_alt90", "brut_ust90", "isveren_maliyeti", "kira_payi"}


def test_yalnizca_dogalgaz_ve_turevleri_degisir_sepet(sepetler):
    u0, g0 = sepetler["sabit_ulusal"]
    for y in ("orantili_hdd", "us_hdd"):
        u1, g1 = sepetler[y]
        assert (g0["plaka"] == g1["plaka"]).all()
        degisen = {c for c in g0.columns if c not in ("plaka", "il") and not np.array_equal(g0[c], g1[c])}
        assert "dogalgaz" in degisen
        assert degisen <= {"dogalgaz", "ara_toplam_tl", "net_ihtiyac_tl"}, degisen
        # uzun tablo: dogalgaz dışındaki bütün satırlar bire bir aynı
        m0, m1 = u0[u0["kalem"] != "dogalgaz"].reset_index(drop=True), u1[u1["kalem"] != "dogalgaz"].reset_index(drop=True)
        pd.testing.assert_frame_equal(m0, m1, check_exact=True)
        # fark tutarlılığı: ara toplam farkı = doğalgaz farkı, net farkı = 1,05 x doğalgaz farkı
        fark = g1["dogalgaz"] - g0["dogalgaz"]
        np.testing.assert_allclose(g1["ara_toplam_tl"] - g0["ara_toplam_tl"], fark, atol=1e-9)
        np.testing.assert_allclose(g1["net_ihtiyac_tl"] - g0["net_ihtiyac_tl"], 1.05 * fark, atol=1e-9)


def test_kira_ve_gida_ayni(sepetler):
    _, g0 = sepetler["sabit_ulusal"]
    for y in ("orantili_hdd", "us_hdd"):
        _, g1 = sepetler[y]
        for c in ("kira", "gida", "elektrik", "su", "aidat", "ulasim", "giyim", "ev_esyasi_bakim", "saglik", "iletisim",
                  "sosyal_kultur", "kisisel_bakim_cesitli", "egitim"):
            assert np.array_equal(g0[c], g1[c]), (y, c)


@pytest.mark.skipif(not GERCEK_FIYAT_VAR, reason="gerçek gıda/su fiyatı yok")
def test_hesapla_duzeyinde_yalniz_dogalgaz_ve_turevleri_degisir():
    kira, _ = hesapla.kira_oku()
    s0, _ = hesapla.hesapla(kira, cfg=_cfg_yontem("sabit_ulusal"))
    s1, _ = hesapla.hesapla(kira, cfg=_cfg_yontem("us_hdd"))
    degisen = {c for c in s0.columns if not s0[c].equals(s1[c])}
    assert degisen <= TUREYEN_SUTUNLAR, degisen - TUREYEN_SUTUNLAR
    assert {"dogalgaz", "net_aylik", "brut_aylik"} <= degisen
    for c in ("kira", "gida", "elektrik", "su", "ulasim", "giyim", "kira_m2"):
        assert s0[c].equals(s1[c]), c


# -----------------------------------------------------------------------------------------
# Seçim kuralı ve ölçüt
# -----------------------------------------------------------------------------------------
def test_config_yontemi_onceden_yazilan_kuralin_cikti(cfg):
    assert isinma.yontem_ayari(cfg) == isinma.secim()


def test_secilen_aday_a0i_geciyor_yoksa_ayar_sabit(cfg):
    d = isinma.degerlendir()
    t = d["tablo"].set_index("yontem")
    secilen = isinma.yontem_ayari(cfg)
    if secilen != "sabit_ulusal":
        assert t.loc[secilen, "birincil_loo_mape"] < t.loc["sabit_ulusal", "birincil_loo_mape"]
        assert t.loc[secilen, "ikincil_loo_mape_bolge"] <= t.loc["sabit_ulusal", "ikincil_loo_mape_bolge"]
    if secilen == "us_hdd":
        assert t.loc["us_hdd", "birincil_loo_mape"] < t.loc["orantili_hdd", "birincil_loo_mape"]
        assert t.loc["us_hdd", "ikincil_loo_mape_bolge"] <= t.loc["orantili_hdd", "ikincil_loo_mape_bolge"]
        b = float(t.loc["us_hdd", "b_tum_veri"])
        assert 0.0 < b < 2.0          # ızgara sınırına dayanmadı


def _sahte_degerlendirme(a0, a1, a2, i0=1.0, i1=1.0, i2=1.0):
    tablo = pd.DataFrame({"yontem": list(isinma.YONTEMLER), "birincil_loo_mape": [a0, a1, a2],
                          "ikincil_loo_mape_bolge": [i0, i1, i2]})
    return {"tablo": tablo}


@pytest.mark.parametrize("a, beklenen", [
    ((10, 12, 14), "sabit_ulusal"),          # hiçbiri A0'ı geçemez
    ((10, 9, 9.5), "orantili_hdd"),          # A1 geçer, A2 A1'i geçemez
    ((10, 9, 8), "us_hdd"),                  # A2 hem A0'ı hem A1'i geçer
    ((10, 12, 8), "us_hdd"),                 # A1 geçemese de A2 A0'ı ve A1'i geçer
    ((10, 9, 9), "orantili_hdd"),            # eşitlikte sadelik
    ((10, 10, 10), "sabit_ulusal"),          # eşitlikte sadelik
])
def test_secim_kurali_birincil(a, beklenen):
    assert isinma.secim(_sahte_degerlendirme(*a)) == beklenen


def test_secim_kurali_ikincil_a0dan_kotuyse_kullanilmaz():
    # birincilde A1 iyi, ikincilde A0'dan kötü: kullanılmaz
    assert isinma.secim(_sahte_degerlendirme(10, 8, 9, i0=1.0, i1=2.0, i2=2.0)) == "sabit_ulusal"
    # A2 birincilde en iyi ama ikincilde A1'den kötü: A1'e düşer
    assert isinma.secim(_sahte_degerlendirme(10, 9, 8, i0=1.0, i1=0.8, i2=0.9)) == "orantili_hdd"


# -----------------------------------------------------------------------------------------
# b uydurma ve sızıntı
# -----------------------------------------------------------------------------------------
def test_b_uydur_bilinen_ussu_geri_bulur(il):
    hdd, w, t = il["hdd"].to_numpy(), il["w"].to_numpy(), 0.2
    for b_gercek in (0.3, 0.8, 1.2):
        goz = isinma.goreli_tahmin(hdd, w, t, "us_hdd", b_gercek)
        assert isinma.b_uydur(hdd, w, t, goz) == pytest.approx(b_gercek, abs=0.0051)


def test_loo_disarida_birakilan_ilin_gozlemi_tahmini_etkilemez(il):
    hdd, w, t = il["hdd"].to_numpy(), il["w"].to_numpy(), isinma.taban_payi()
    G = il["konut_sm3"].sum() / il["abone_sayisi"].sum()
    goz = il["hane_basi_m3_yil"].to_numpy() / G
    tah, _ = isinma._tahmin_loo("us_hdd", hdd, w, t, goz)
    i = 24                                  # Erzurum
    goz2 = goz.copy()
    goz2[i] *= 3.0
    tah2, _ = isinma._tahmin_loo("us_hdd", hdd, w, t, goz2)
    assert tah2[i] == tah[i]


def test_mape_elle_hesap():
    assert isinma.mape([1.1, 0.9], [1.0, 1.0]) == pytest.approx(10.0)
    assert isinma.mape([2.0, 1.0], [1.0, 1.0], agirlik=[1, 3]) == pytest.approx(25.0)


# -----------------------------------------------------------------------------------------
# Etki tablosu
# -----------------------------------------------------------------------------------------
ETKI = KOK / "cikti" / "isinma_etkisi.csv"


@pytest.mark.skipif(not (ETKI.exists() and ONCEKI.exists()), reason="etki tablosu henüz üretilmedi")
def test_etki_tablosu_tutarli():
    e = pd.read_csv(ETKI)
    assert len(e) == 81 and e["plaka"].tolist() == PLAKALAR
    # net farkı = 1,05 x doğalgaz TL farkı
    np.testing.assert_allclose(e["net_fark"], 1.05 * (e["gaz_tl_yeni"] - e["gaz_tl_eski"]), atol=1e-6)
    # sıra değişimleri toplamı sıfır (bağ yoksa); eski ve yeni sıra 1..81 permütasyonu
    assert e["sira_degisimi"].sum() == 0
    assert sorted(e["sira_yeni"]) == PLAKALAR and sorted(e["sira_eski"]) == PLAKALAR
    # yeni değerler ısınma adımının çıktısıyla aynı: küçük daire priminden önceki anlık görüntü
    # (cikti/kucuk_daire_oncesi_maas.csv); bu tablo yalnızca ısınma adımının etkisidir
    yeni = pd.read_csv(KOK / "cikti" / "kucuk_daire_oncesi_maas.csv").set_index("plaka")
    np.testing.assert_allclose(e.set_index("plaka")["net_yeni"], yeni["net_aylik"], rtol=1e-12)
    np.testing.assert_allclose(e.set_index("plaka")["brut_yeni"], yeni["brut_aylik"], rtol=1e-12)
    # eski gaz her ilde 48,1 m3
    assert np.allclose(e["gaz_m3_eski"], 48.1)


@pytest.mark.skipif(not (ETKI.exists() and ONCEKI.exists()), reason="etki tablosu henüz üretilmedi")
def test_etki_yonu_soguk_artar_sicak_azalir():
    e = pd.read_csv(ETKI).set_index("il")
    for ad in ("Erzurum", "Kars", "Ardahan", "Ağrı"):
        assert e.loc[ad, "net_fark"] > 0, ad
    for ad in ("Antalya", "Mersin", "Adana"):
        assert e.loc[ad, "net_fark"] < 0, ad


# -----------------------------------------------------------------------------------------
# Kademeli tarife kontrolü (yalnızca rapor; hesaba girmez)
# -----------------------------------------------------------------------------------------
def test_botas_limit_tablosu_81_il_ve_bilinen_degerler():
    t = isinma.botas_limit_oku()
    assert t["plaka"].tolist() == PLAKALAR
    assert (t[["kasim_2026", "aralik_2026"]] > 0).all().all()
    assert (t["aralik_2026"] > t["kasim_2026"]).all()          # Aralık limiti Kasım'dan yüksek (kış)
    s = t.set_index("il")
    assert s.loc["Mersin", "kasim_2026"] == 24.71 and s.loc["Ardahan", "kasim_2026"] == 520.45
    assert s.loc["Ankara", "aralik_2026"] == 420.00


@pytest.mark.skipif(not isinma.BOTAS_PDF.exists(), reason="BOTAŞ PDF'i yok")
def test_botas_pdf_ayristirma_csv_ile_ayni():
    pytest.importorskip("pdfplumber")
    pd.testing.assert_frame_equal(isinma.botas_limit_uret(yaz=False).drop(columns="kaynak"),
                                  isinma.botas_limit_oku().drop(columns="kaynak"), check_exact=True)


def test_botas_ayristirma_baslik_yoksa_hata():
    with pytest.raises(isinma.IsinmaHatasi):
        isinma.botas_limit_ayristir("ADANA 36,02 155,93\n")


def test_kademe_kontrol_rapor_ve_hesaba_girmez(cfg):
    k = isinma.kademe_kontrol(cfg)
    assert len(k) == 81 and (k["limit_aralik_2026"] > 0).all()
    assert np.isfinite(k.select_dtypes("number")).all().all()
    # tüketim hiçbir ilde taban altında kalmaz ve kış tüketimi yıllık ortalamadan büyüktür
    assert (k["m3_ocak_2026_yapilandirilan"] > 48.1).all()
    # rapor hesaba girmez: sepet kodu limit tablosuna dokunmaz
    kaynak = (KOK / "gecim81" / "sepet.py").read_text(encoding="utf-8")
    assert "botas" not in kaynak.lower() and "kademe_kontrol" not in kaynak


# -----------------------------------------------------------------------------------------
# Muğla istasyon temsil sınaması (docs/ISINMA_YONTEMI.md bölüm 10)
# -----------------------------------------------------------------------------------------
MUGLA_CSV = KOK / "cikti" / "isinma_mugla_duyarlilik.csv"
ILCE_NUFUS = KOK / "data" / "ham" / "isinma" / "ilce_nufus" / "districts-2007-2025.geojson"
# TÜİK ADNKS ulusal toplamları (yalnızca kaynak dosyayı doğrulamak için; hesaba girmez).
# 2024: 85.664.944 (alomaliye.com/2025/02/06/turkiye-nufusu-aciklandi), 2025: 86.092.168 (alomaliye.com/?p=179241).
ULUSAL_NUFUS = {2024: 85_664_944, 2025: 86_092_168}


@pytest.fixture(scope="module")
def mugla():
    return isinma.mugla_sinama()


@pytest.mark.skipif(not ILCE_NUFUS.exists(), reason="ilçe nüfus dosyası yok")
def test_ilce_nufus_ham_dosya_ulusal_toplamlari_tutuyor():
    import json
    f = [x["properties"] for x in json.loads(ILCE_NUFUS.read_text(encoding="utf-8"))["features"]]
    assert len(f) == 973
    for yil, beklenen in ULUSAL_NUFUS.items():
        assert sum(p["values"][yil - 2007] for p in f) == beklenen, yil


@pytest.mark.skipif(not ILCE_NUFUS.exists(), reason="ilçe nüfus dosyası yok")
def test_mugla_13_ilce_ve_istasyonlu_ilcelerin_kapsami(mugla):
    ilc = mugla["ilceler"]
    assert len(ilc) == 13 and (ilc["nufus"] > 0).all()
    assert ilc.sort_values("nufus").iloc[-1]["ilce"] == "Bodrum"
    assert mugla["kapsam"] >= isinma.MUGLA_MIN_KAPSAM
    assert ilc.loc[ilc["istasyon"].notna(), "hdd"].between(300, 1800).all()


def test_ilce_nufus_oku_deger_sayisi_uyusmazsa_hata(tmp_path, cfg):
    import json
    from gecim81 import isinma_veri
    k = isinma_veri.config_yukle()
    ozellik = {"provinceName": "Muğla", "name": "Bodrum", "values": [1, 2, 3]}
    yol = tmp_path / "x.geojson"
    yol.write_text(json.dumps({"features": [{"properties": ozellik}]}), encoding="utf-8")
    with pytest.raises(isinma_veri.IsinmaVeriHatasi):
        isinma_veri.ilce_nufus_oku(k, yol=yol)


@pytest.mark.skipif(not ILCE_NUFUS.exists(), reason="ilçe nüfus dosyası yok")
def test_mugla_sehir_istasyonu_kiyi_ilcelerinden_cok_soguk(mugla):
    """Bulgunun ölçümü: kıyı ilçe istasyonlarının HDD'si MUĞLA şehir istasyonunun yarısı civarında ya da altında."""
    t = mugla["tablo"].set_index("varyant")
    sehir = float(t.iloc[0]["hdd"])
    assert sehir == pytest.approx(1698.9, abs=0.05)
    for ad in ("Fethiye", "Marmaris", "Bodrum"):
        h = float(t[t.index.str.startswith(f"ilce: {ad}")]["hdd"].iloc[0])
        assert h < 0.55 * sehir, ad
    assert mugla["alt_hdd"] <= isinma.MUGLA_MADDI_ORAN * sehir


@pytest.mark.skipif(not ILCE_NUFUS.exists(), reason="ilçe nüfus dosyası yok")
def test_mugla_mevcut_satir_uretimle_ayni(mugla, cfg):
    t = mugla["tablo"].iloc[0]
    d = isinma.degerlendir()
    assert t["birincil_loo_mape"] == pytest.approx(float(d["tablo"].set_index("yontem").loc["us_hdd", "birincil_loo_mape"]), abs=1e-12)
    assert t["b"] == pytest.approx(d["b_tum"])
    assert t["mugla_gaz_m3"] == pytest.approx(float(isinma.il_gaz_m3(cfg, [48])[0]), abs=1e-9)
    assert t["mugla_net_fark_tl"] == 0.0


@pytest.mark.skipif(not ILCE_NUFUS.exists(), reason="ilçe nüfus dosyası yok")
def test_mugla_karar_kosullari_tablodan_tutarli(mugla):
    t = mugla["tablo"].iloc[[0, 1]].reset_index(drop=True)
    k = mugla["kosullar"]
    assert k["b_birincil_kesin_kucuk"] == bool(t.loc[1, "birincil_loo_mape"] < t.loc[0, "birincil_loo_mape"])
    assert k["c_ikincil_buyuk_degil"] == bool(t.loc[1, "ikincil_loo_mape_bolge"] <= t.loc[0, "ikincil_loo_mape_bolge"])
    assert mugla["karar"] == all(k.values())


@pytest.mark.skipif(not ILCE_NUFUS.exists(), reason="ilçe nüfus dosyası yok")
def test_mugla_config_onceden_yazilan_kuralin_ciktisi(mugla, cfg):
    """Ayar, kuralın çıktısıyla aynı olmalı; kural 'uygula' derse ayar da true olmalı (ve kod bu durumda HDD'yi değiştirmeli)."""
    assert isinma.mugla_istisna_ayari(cfg) == mugla["karar"]


@pytest.mark.skipif(not ILCE_NUFUS.exists(), reason="ilçe nüfus dosyası yok")
def test_mugla_istisna_uygulanmadi_gaz_il_merkezi_istasyonundan(mugla, cfg):
    """Karar 'uygulama' iken Muğla gazı bugünkü çıktıyla aynı kalır (48,3 m3)."""
    if mugla["karar"]:
        pytest.skip("kural istisnayı uygulamayı söylüyor; bu test yalnızca uygulanmayan durum içindir")
    assert float(isinma.il_gaz_m3(cfg, [48])[0]) == pytest.approx(48.32, abs=0.01)
    assert isinma.il_tablosu().set_index("plaka").loc[48, "hdd"] == pytest.approx(1698.9, abs=0.05)


@pytest.mark.skipif(not MUGLA_CSV.exists(), reason="Muğla duyarlılık tablosu henüz üretilmedi")
def test_mugla_duyarlilik_tablosu_aralik():
    """Belgelenen duyarlılık: kıyı ilçe istasyonu kullanılsaydı Muğla neti 100-300 TL/ay azalırdı (Fethiye, Marmaris, Bodrum)."""
    t = pd.read_csv(MUGLA_CSV).set_index("varyant")
    for ad, (alt, ust) in {"Fethiye": (-200, -140), "Marmaris": (-240, -180), "Bodrum": (-300, -230)}.items():
        v = float(t[t.index.str.startswith(f"ilce: {ad}")]["mugla_net_fark_tl"].iloc[0])
        assert alt <= v <= ust, (ad, v)
    agirlikli = float(t.loc["ilce_nufus_agirlikli", "mugla_net_fark_tl"])
    assert -200 <= agirlikli <= -120
    # gözlem: EPDK Muğla hane başı tüketimi ulusalın üstünde (1,015); aday bu gözleme şehir istasyonundan uzaktır
    assert t["mugla_gozlem_orani"].iloc[0] == pytest.approx(1.015, abs=0.001)
    assert (t["mugla_mutlak_hata_yuzde"].iloc[1:] > t["mugla_mutlak_hata_yuzde"].iloc[0]).all()
