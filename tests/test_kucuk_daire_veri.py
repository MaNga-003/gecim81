"""gecim81.kucuk_daire_veri için AĞSIZ testler.

İki katman:
  1. Ayrıştırıcı ve hesap birim testleri (yapay girdiler).
  2. data/ altındaki temiz tabloların ve ham dosyaların ölçülebilir denetimleri (şema, sıra, sha256, aralık, yeniden üretilebilirlik).
Eşikler fiziksel/ekonomik gerekçelidir; testler geçsin diye gevşetilmez.
"""
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import yaml

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from gecim81 import indir  # noqa: E402
from gecim81 import kucuk_daire_veri as kd  # noqa: E402

PRIM = KOK / "data" / "kucuk_daire_prim.csv"
KONTROL = KOK / "data" / "kucuk_daire_taban_kontrol.csv"
ILK_SEKIZ = ["kaynak", "kapsam", "il", "donem", "oran", "n", "yontem", "url"]


@pytest.fixture(scope="module")
def cfg():
    return kd.config_yukle()


@pytest.fixture(scope="module")
def prim():
    assert PRIM.exists(), f"{PRIM} yok; önce `python -m gecim81.kucuk_daire_veri --sadece-ham` çalıştırın"
    return pd.read_csv(PRIM, encoding="utf-8")


# ------------------------------------------------------------------ sayı ve oran
def test_sayi_tr_bicimleri():
    assert kd.sayi_tr("11,79") == (11.79, 0.005)
    assert kd.sayi_tr("1.286") == (1286.0, 0.5)
    assert kd.sayi_tr("12") == (12.0, 0.5)


def test_oran_araligi_yuvarlama_kaplar():
    oran, alt, ust = kd.oran_araligi(16, 0.5, 12, 0.5)
    assert oran == pytest.approx(16 / 12)
    assert alt == pytest.approx(15.5 / 12.5)
    assert ust == pytest.approx(16.5 / 11.5)
    assert alt < oran < ust


# ------------------------------------------------------------------ Endeksa ayrıştırıcı
ENDEKSA_PDF_METNI = """
2019 Yılı 4. Çeyrek Kira Endeksi*
Türkiye genelinde ortalama metrekare kira bedeli 12
TL, ortalama kira 1.286 TL, geri dönüş süresi 17 yıl.
Türkiye genelinde konut tipine göre kiralar incelendiğinde, birim kiranın en yüksek olduğu konut tipinin 1+1 olduğu görülüyor.
4. Çeyrek sonu itibarı ile
1+1 konutların ortalama büyüklüğü 65 m2, ortalama birim kira 16 TL/m2, geri dönüş süresi ise
=====PAGE 2=====
16 yıl. 2+1 konutlar ortalama 96m2, ortalama birim kira 12 TL/m2, geri dönüş süresi 18 yıl;
3+1 konutlar ortalama 135m2, ortalama birim kira 9 TL/m2, geri dönüş süresi 20 yıl; 4+1
konutlar ortalama 194m2, ortalama birim kira 11 TL/m2, geri dönüş süresi 20 yıl.
"""


def test_endeksa_ayristir_pdf_kalibi_sayfa_kirilimiyla():
    e = kd.endeksa_ayristir(ENDEKSA_PDF_METNI)
    assert e["genel"] == {"birim_kira": 12.0, "birim_yari": 0.5, "ort_kira": 1286.0}
    assert e["tipler"]["1+1"] == {"alan": 65.0, "birim_kira": 16.0}
    assert set(e["tipler"]) == {"1+1", "2+1", "3+1", "4+1"}
    assert e["tipler"]["4+1"]["alan"] == 194.0


def test_endeksa_ayristir_haber_kalibi_ondalikli():
    metin = ("Türkiye genelinde ortalama metrekare kira bedeli 11,79 TL olurken, ortalama kira 1.320 TL, geri dönüş süresi 17 yıl oldu. "
             "1+1 konutların ortalama büyüklüğü 65 m2, ortalama birim kira 17 TL/m2, geri dönüş süresi ise 16 yıl.")
    e = kd.endeksa_ayristir(metin)
    assert e["genel"]["birim_kira"] == 11.79 and e["genel"]["birim_yari"] == 0.005
    assert e["tipler"]["1+1"]["birim_kira"] == 17.0


def test_endeksa_ayristir_kalip_yoksa_hata_verir():
    with pytest.raises(kd.KucukDaireHatasi):
        kd.endeksa_ayristir("Bu metinde kira endeksi cümlesi yok")
    with pytest.raises(kd.KucukDaireHatasi):
        kd.endeksa_ayristir("ortalama metrekare kira bedeli 12 TL, ortalama kira 1.286 TL")  # 1+1 yok


def test_ekstrapolasyon_kusursuz_kuvvet_yasasini_geri_verir():
    # birim kira = 100 * alan^-0.5 ise 50 m2'deki oran kesin hesaplanabilir
    tipler = {t: {"alan": a, "birim_kira": 100 * a ** -0.5} for t, a in
              {"1+1": 64.0, "2+1": 100.0, "3+1": 144.0, "4+1": 196.0}.items()}
    genel = 100 * 100.0 ** -0.5
    oran, alt, ust, egim = kd.ekstrapolasyon({"genel": {"birim_kira": genel}, "tipler": tipler}, 50.0)
    assert egim == pytest.approx(-0.5)
    assert oran == pytest.approx((50 / 100.0) ** -0.5)
    assert alt == pytest.approx(oran) and ust == pytest.approx(oran)


def test_ekstrapolasyon_kucuk_alan_daha_yuksek_birim_kira():
    e = kd.endeksa_ayristir(ENDEKSA_PDF_METNI)
    oran50, _, _, egim = kd.ekstrapolasyon(e, 50.0)
    oran65, _, _, _ = kd.ekstrapolasyon(e, 65.0)
    assert egim < 0
    assert oran50 > oran65


# ------------------------------------------------------------------ Yayar-Bursal ayrıştırıcı
YB_METNI = """
Oda Sayısı (adet olarak) 3,48 9 1 ,697
Konut-Alan (m2) 104,77 500 14 29,990
Oda Sayısı -15,18 11,49 ,187 ,003 ,017 ,856 -,006 ,016 ,709
Konut Alan 1,49 ,275 ,000 ,002 ,000 ,000 ,002*** ,000 ,000
Gözlem Sayısı 2796 2796 2796
"""


def test_yayar_ayristir():
    y = kd.yayar_ayristir(YB_METNI)
    assert y["b"] == 0.002 and y["b_yari"] == pytest.approx(0.0005)
    assert y["alan_ort"] == 104.77 and y["alan_min"] == 14 and y["alan_max"] == 500 and y["n"] == 2796


def test_yayar_ayristir_eksik_metinde_hata():
    with pytest.raises(kd.KucukDaireHatasi):
        kd.yayar_ayristir("Gözlem Sayısı 2796")


def test_yari_logaritmik_prim_ozellikleri():
    assert kd.yari_logaritmik_prim(0.002, 100.0, 100.0) == pytest.approx(1.0)
    assert kd.yari_logaritmik_prim(0.0, 100.0, 50.0) == pytest.approx(2.0)      # kira alanla değişmezse m2 kirası ters orantılı
    assert kd.yari_logaritmik_prim(0.002, 100.0, 50.0) < 2.0                    # alan katsayısı pozitif: toplam kira düşer
    assert kd.yari_logaritmik_prim(0.01, 100.0, 50.0) < kd.yari_logaritmik_prim(0.002, 100.0, 50.0)


# ------------------------------------------------------------------ config ve ham dosyalar
def test_config_ve_indir_semasi_bozulmadi():
    cfg_tam = indir.config_yukle()
    assert indir.config_dogrula(cfg_tam) == []
    assert "kucuk_daire" in cfg_tam and "isinma" in cfg_tam


def test_hedef_alan_sepetle_ayni(cfg):
    sepet = yaml.safe_load(open(KOK / "config" / "sepet.yaml", encoding="utf-8"))
    assert float(cfg["kucuk_daire"]["varsayilan_hedef_alan_m2"]) == float(sepet["konut"]["alan_m2"])


def test_config_urlleri_https_ve_sha256_biciminde(cfg):
    for ad, d in cfg["kucuk_daire"]["dosyalar"].items():
        assert d["url"].startswith("https://"), ad
        assert len(d["sha256"]) == 64 and set(d["sha256"]) <= set("0123456789abcdef"), ad
        assert "/" not in d["hedef"] and "\\" not in d["hedef"], ad


def test_ham_dosyalar_sha256_tutuyor(cfg):
    for ad in cfg["kucuk_daire"]["dosyalar"]:
        yol = kd.ham_dogrula(cfg, ad)          # yoksa ya da sha256 farklıysa KucukDaireHatasi
        assert yol.stat().st_size > 10_000, ad


def test_ham_dogrula_degismis_dosyayi_reddeder(tmp_path, monkeypatch):
    sahte = {"kucuk_daire": {"ham_dizin": "d", "dosyalar": {"x": {"hedef": "x.bin", "sha256": "0" * 64}}}}
    monkeypatch.setattr(kd, "KOK", tmp_path)
    (tmp_path / "d").mkdir()
    with pytest.raises(kd.KucukDaireHatasi, match="ham dosya yok"):
        kd.ham_dogrula(sahte, "x")
    (tmp_path / "d" / "x.bin").write_bytes(b"degismis")
    with pytest.raises(kd.KucukDaireHatasi, match="sha256"):
        kd.ham_dogrula(sahte, "x")


def test_indir_eksikler_mevcut_dosyalar_icin_ag_istegi_atmaz(cfg, monkeypatch):
    cagrilar = []

    class SahteIndirici:
        sayac = {"ag_istegi": 0, "atlanan_var": 0}

        def __init__(self, genel):
            pass

        def al(self, url, hedef, **kw):
            cagrilar.append(url)

    monkeypatch.setattr(kd, "Indirici", SahteIndirici)
    assert kd.indir_eksikler(cfg, cfg["genel"]) == 0
    assert cagrilar == []


def test_indirici_robots_403_ise_reddeder():
    """Erişim kuralı: robots.txt 403 ise (engel) indirici isteği aşmaz, reddeder."""
    import urllib.error
    from gecim81.isinma_veri import Indirici

    ind = Indirici({"kullanici_araci": "Mozilla/5.0 test", "bekleme_sn": 0})

    def _403(url, kabul="*/*"):
        raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)

    ind._ham_get = _403
    assert ind.robots_izin("https://ornek.test/dosya.pdf") is False


# ------------------------------------------------------------------ temiz tablo
def test_prim_sema_ve_sira(prim):
    assert list(prim.columns[:8]) == ILK_SEKIZ
    assert list(prim.columns) == kd.SUTUNLAR
    assert len(prim) >= 4


def test_prim_hucreleri_bos_degil_ve_url_https(prim):
    for kol in ["kaynak", "kapsam", "il", "donem", "yontem", "url", "erisim_tarihi", "guvenilirlik", "aciklama"]:
        assert prim[kol].notna().all() and (prim[kol].astype(str).str.strip() != "").all(), kol
    assert prim["url"].str.startswith("https://").all()
    assert set(prim["guvenilirlik"]) <= set(kd.GUVENILIRLIK)
    assert pd.to_datetime(prim["erisim_tarihi"], format="%Y-%m-%d").notna().all()


def test_prim_oran_aralik_siralamasi(prim):
    sayili = prim.dropna(subset=["oran_alt", "oran_ust"])
    assert len(sayili) >= 4
    assert (sayili["oran_alt"] <= sayili["oran_ust"]).all()
    # nokta tahmin aralığın içinde ya da (ekstrapolasyon satırlarında) alt ucundadır
    assert ((sayili["oran"] >= sayili["oran_alt"] - 1e-6) & (sayili["oran"] <= sayili["oran_ust"] + 1e-6)).all()


def test_prim_fiziksel_aralik_ve_yon(prim):
    """Küçük dairenin m2 kirası daha yüksektir (oran > 1) ve makul bir üst sınırın altındadır (<= 3)."""
    guvenilir = prim[prim["guvenilirlik"].isin(["orta", "dusuk"])]
    assert (guvenilir["oran"] > 1.0).all()
    assert (guvenilir["oran"] <= 3.0).all()
    orta = prim[prim["guvenilirlik"] == "orta"]
    assert len(orta) >= 2, "iki bağımsız dönem ('orta' güven) beklenir"
    assert set(orta["donem"]) == {"2019-4Ç", "2020-1Ç"}
    # 1+1'in kendi ölçülen oranının alt ucu bile 1'in üstünde: yuvarlama belirsizliği yönü değiştirmez
    assert (orta["oran_alt"] > 1.0).all()


def test_prim_dogrulanamayan_beyan_isaretli(prim):
    b = prim[prim["yontem"].str.contains("uzman beyanı")]
    assert len(b) == 1 and (b["guvenilirlik"] == "dogrulanamadi").all()
    assert b["oran_alt"].isna().all()


def test_prim_kisisel_veri_sutunu_yok(prim):
    yasak = {"ad", "telefon", "adres", "ilan_no", "satici", "eposta"}
    assert not (set(prim.columns) & yasak)


def test_prim_csv_ham_dosyalardan_yeniden_uretilir(prim, cfg):
    yeni = kd.prim_tablosu(cfg)
    assert list(yeni.columns) == list(prim.columns)
    assert len(yeni) == len(prim)
    for kol in ["oran", "oran_alt", "oran_ust"]:
        np.testing.assert_allclose(yeni[kol].to_numpy(float), prim[kol].to_numpy(float), atol=1e-4, equal_nan=True)
    assert yeni["donem"].tolist() == prim["donem"].tolist()


def test_prim_endeksa_degerleri_kaynak_sayilariyla_uyumlu(prim):
    """Yayımlanmış sayılar: 2019-4Ç 1+1 16 TL/m2 ve tüm konutlar 12 TL/m2; 2020-1Ç 17 ve 11,79 (elle okunup sabitlendi)."""
    o = prim[(prim["guvenilirlik"] == "orta")].set_index("donem")["oran"]
    assert o["2019-4Ç"] == pytest.approx(16 / 12, abs=1e-3)
    assert o["2020-1Ç"] == pytest.approx(17 / 11.79, abs=1e-3)


# ------------------------------------------------------------------ TCMB tabanıyla dönüştürülebilirlik
def test_taban_kontrol_csv_makul(cfg):
    assert KONTROL.exists()
    k = pd.read_csv(KONTROL, encoding="utf-8")
    assert len(k) >= 4
    np.testing.assert_allclose(k["endeksa_tcmb_orani"], k["endeksa_birim_kira"] / k["tcmb_birim_kira"], atol=1e-3)
    # İlan ortalaması ile değerleme ortancası aynı düzeyde: her ilde +-%25 içinde, ortanca +-%15 içinde
    assert k["endeksa_tcmb_orani"].between(0.75, 1.25).all()
    assert abs(k["endeksa_tcmb_orani"].median() - 1.0) <= 0.15
    # Endeksa tüm konutlar ortalama büyüklüğü TCMB'nin 100 m2 standardına yakın (100-120 m2)
    assert k["endeksa_ort_buyukluk_m2"].between(95, 125).all()


def test_taban_kontrol_yeniden_uretilir(cfg):
    k = pd.read_csv(KONTROL, encoding="utf-8")
    yeni = kd.taban_kontrol_tablosu(cfg)
    np.testing.assert_allclose(yeni["tcmb_birim_kira"].to_numpy(), k["tcmb_birim_kira"].to_numpy(), atol=1e-3)
    assert yeni["il"].tolist() == k["il"].tolist()


def test_sepet_duzeltmesi_dokunulmadi():
    """Bu görev modele dokunmaz: küçük konut düzeltmesi hâlâ 1,0."""
    sepet = yaml.safe_load(open(KOK / "config" / "sepet.yaml", encoding="utf-8"))
    assert sepet["konut"]["kira"]["kucuk_konut_duzeltmesi"] == 1.0
