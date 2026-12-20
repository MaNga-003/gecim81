"""gecim81.market testleri: AĞ GEREKTİRMEZ.

Kaydedilmiş gerçek API yanıtları (tests/fixtures/market_*.json, Ankara, 2026-12-20; ürün sayısı ve şube sayısı kırpılmış)
ve elle kurulmuş küçük girdilerle ölçer: gramaj ayrıştırma, birim dönüşümü, filtreler, toplulaştırma, CSV şeması,
30 kalem + su eksiksizliği, il merkez tablosu. İnternet yoktur; ağ istemcisi yalnızca önbellekten okur.
"""
import copy
import datetime as dt
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from gecim81 import market, sepet  # noqa: E402

FIXTURE = KOK / "tests" / "fixtures"
CEKIM = dt.date(2026, 12, 20)


def _yukle(ad):
    with open(FIXTURE / ad, encoding="utf-8") as f:
        return json.load(f)


@pytest.fixture(scope="module")
def esleme():
    return market.esleme_yukle()


@pytest.fixture(scope="module")
def sepet_cfg():
    return sepet.yukle_config()


@pytest.fixture(scope="module")
def kurallar(esleme, sepet_cfg):
    return market.kurallari_derle(esleme, market.gida_birimleri(sepet_cfg))


@pytest.fixture(scope="module")
def kalite(esleme):
    return esleme["kalite"]


def _satirlar(ad, kural, kalite, cekim=CEKIM):
    s = []
    for u in _yukle(ad)["content"]:
        s.extend(market.urun_satirlari(u, kural, kalite, cekim))
    return pd.DataFrame(s)


# ------------------------------------------------------------------------------------------------
# Katlama
# ------------------------------------------------------------------------------------------------
def test_katla_turkce():
    assert market.katla("İçim Süt 1 Lt") == "icim sut 1 lt"
    assert market.katla("ISPANAK Çiğ") == "ispanak cig"
    assert market.katla("Mi̇las Pi̇ri̇nç") == "milas pirinc"      # birleşik nokta (kategorilerde var)
    assert market.katla(None) == ""


# ------------------------------------------------------------------------------------------------
# Gramaj ayrıştırma
# ------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("metin,beklenen", [
    ("Torku Uht Süt 1 Lt", ("l", 1.0)),
    ("Sek Süt 200 Ml", ("l", 0.2)),
    ("İçim Süt 6x200 Ml", ("l", 1.2)),
    ("Torku UHT Süt 4x1 Lt", ("l", 4.0)),
    ("Zeytinyağı 1.5 Lt", ("l", 1.5)),
    ("Zeytinyağı 1,5 lt", ("l", 1.5)),
    ("Ekici Beyaz Peynir 800 Gr", ("kg", 0.8)),
    ("Saban Nohut 2.5 Kg", ("kg", 2.5)),
    ("Bulgur 500 g", ("kg", 0.5)),
    ("Danone Activia Ananaslı Yoğurt 4x100 Gr", ("kg", 0.4)),
    ("Yumurta M Boy 53-62 Gr 30 Adet", ("kg", 0.062)),     # SON ağırlık ifadesi; adet kalemlerinde kullanılmaz
])
def test_boyut_ayristir(metin, beklenen):
    b = market.boyut_ayristir(metin)
    assert b is not None and b[0] == beklenen[0] and b[1] == pytest.approx(beklenen[1])


@pytest.mark.parametrize("metin", ["Ekmek 1 Adet", "Marul", "Kinder Yumurta", "", None, "Süt 0 Lt"])
def test_boyut_ayristirilamayan(metin):
    assert market.boyut_ayristir(metin) is None


@pytest.mark.parametrize("refined,beklenen", [
    ("1 LT", ("l", 1.0)), ("1.2 LT", ("l", 1.2)), ("200 ML", ("l", 0.2)),
    ("500 GR", ("kg", 0.5)), ("1.5 KG", ("kg", 1.5)), ("17.5 GR", ("kg", 0.0175)),
])
def test_refined_ayristir(refined, beklenen):
    r = market.refined_ayristir(refined)
    assert r is not None and r[0] == beklenen[0] and r[1] == pytest.approx(beklenen[1])


@pytest.mark.parametrize("refined", [None, "", "1 ADET", "abc", "0 KG"])
def test_refined_bozuk(refined):
    assert market.refined_ayristir(refined) is None


@pytest.mark.parametrize("baslik,beklenen", [
    ("Yumurta M Boy 53-62 Gr 30 Adet", 30), ("Bili Bili Yumurta 15 Adet", 15), ("Yumurta 15'li", 15),
    ("Yumurta 30'lu Koli", 30), ("Yumurta 2x6 Adet", 12), ("Kinder Yumurta 20 Gr", None), ("Yumurta", None),
])
def test_adet_ayristir(baslik, beklenen):
    assert market.adet_ayristir(baslik) == beklenen


def test_paket_boyutu_birim_ve_celiski(kalite):
    # kg kalemi: refined kg
    assert market.paket_boyutu({"title": "Saban Nohut 2.5 Kg", "refinedVolumeOrWeight": "2.5 KG"}, "kg", kalite) == (2.5, "ok")
    # L kalemi: refined yoksa başlık
    m, d = market.paket_boyutu({"title": "Yudum Ayçiçek Yağı 750 Ml"}, "L", kalite)
    assert d == "ok" and m == pytest.approx(0.75)
    # yanlış boyut türü (kg kalemine litre)
    assert market.paket_boyutu({"title": "Fanta Portakal 1 Lt", "refinedVolumeOrWeight": "1 LT"}, "kg", kalite) == (None, "birim_uyusmaz")
    # hiç gramaj yok
    assert market.paket_boyutu({"title": "Ekmek 1 Adet"}, "kg", kalite) == (None, "gramaj_ayristirilamadi")
    # refined ile başlık %2'den fazla ayrışıyor
    assert market.paket_boyutu({"title": "Makarna 400 Gr", "refinedVolumeOrWeight": "500 GR"}, "kg", kalite) == (None, "gramaj_celiski")
    # adet kalemi başlıktan okur, refined'a bakmaz
    assert market.paket_boyutu({"title": "Yumurta 10 Adet", "refinedVolumeOrWeight": "20 GR"}, "adet", kalite) == (10.0, "ok")
    assert market.paket_boyutu({"title": "Yumurta"}, "adet", kalite) == (None, "gramaj_ayristirilamadi")


def test_api_birim_fiyat():
    assert market.api_birim_fiyat({"unitPrice": "129,75 ₺/Lt", "unitPriceValue": 129.75}) == ("l", 129.75)
    assert market.api_birim_fiyat({"unitPrice": "4,30 ₺/Adet", "unitPriceValue": 4.3}) == ("adet", 4.3)
    assert market.api_birim_fiyat({"unitPrice": "1.099,75 ₺/Kg", "unitPriceValue": 1099.75}) == ("kg", 1099.75)
    assert market.api_birim_fiyat({"unitPrice": "?", "unitPriceValue": 1}) is None
    assert market.api_birim_fiyat({}) is None


def test_indeks_zamani():
    assert market.indeks_zamani("19.12.2026 10:46") == dt.datetime(2026, 12, 19, 10, 46)
    assert market.indeks_zamani("bozuk") is None and market.indeks_zamani(None) is None


# ------------------------------------------------------------------------------------------------
# Birim dönüşümü ve filtreler (kaydedilmiş gerçek yanıtlarla)
# ------------------------------------------------------------------------------------------------
def test_sut_birim_fiyat_api_ile_ayni_ve_filtreler(kurallar, kalite):
    t = _satirlar("market_sut.json", kurallar["sut"], kalite)
    ok = t[t["durum"] == "ok"]
    # sepet 'yarım yağlı UHT/pastörize süt' der: yağsız ve %0,1-0,5 yağlılar kural gereği ilgisizdir (docs/GIDA_FIYATI.md)
    assert set(ok["baslik"]) == {"Torku Uht Süt 1 Lt", "Teksüt Yarım Yağlı UHT Süt 1 Lt", "Yörsan %3 Yağlı Uht Süt 1 Lt",
                                 "Mis Yarım Yağlı Uht Süt 1 Lt", "Mis %3.1 Yağlı UHT Süt 1 Lt", "Yörsan Yarım Yağlı UHT Süt 1 Lt"}
    assert len(ok) >= 8
    # birim fiyat = fiyat / litre, ve API'nin kendi unitPriceValue'suyla %0,5 içinde aynı (1 L paket: fiyatın kendisi)
    assert np.allclose(ok["birim_fiyat"], ok["fiyat"] / ok["miktar"])
    assert np.allclose(ok["miktar"], 1.0)
    assert (np.abs(ok["birim_fiyat"] - ok["api_birim_fiyat"]) <= 0.005 * ok["birim_fiyat"]).all()
    # 4x1 Lt, 500 Ml, 200 Ml paketleri atılır; laktozsuz/proteinli ürün ilgisiz sayılır
    d = t.drop_duplicates("urun_id").set_index("baslik")["durum"]
    assert d["Torku UHT Süt 4x1 Lt"] == "paket_disi"
    assert d["Torku Uht Süt 500 Ml"] == "paket_disi"
    assert d["Migros %3 Yağlı UHT Süt 200 Ml"] == "paket_disi"
    assert d["Pınar Yüksek Proteinli Laktozsuz Uht Süt 1 Lt"] == "ilgisiz"
    assert d["Mis Uht Süt Laktozsuz 1 Lt"] == "ilgisiz"
    for yagsiz in ["Carrefour 0.1 Yağlı UHT Süt 1 Lt", "Yörsan %0.5 Yağlı UHT Süt 1 Lt", "Mis Uht Süt Yağsız 1 Lt"]:
        assert d[yagsiz] == "ilgisiz", yagsiz
    assert d["Torku Uht Süt 1 Lt"] == "ok"
    assert d["Teksüt Yarım Yağlı UHT Süt 1 Lt"] == "ok"


def test_yumurta_adet_birim_fiyat(kurallar, kalite):
    t = _satirlar("market_yumurta.json", kurallar["yumurta"], kalite)
    d = t.drop_duplicates("urun_id").set_index("baslik")
    # 30'luk koli: adet başına = fiyat / 30
    r = t[(t["baslik"] == "Yumurta M Boy 53-62 Gr 30 Adet") & (t["durum"] == "ok")]
    assert len(r) >= 1 and (r["miktar"] == 30).all()
    assert np.allclose(r["birim_fiyat"], r["fiyat"] / 30)
    assert (np.abs(r["birim_fiyat"] - r["api_birim_fiyat"]) <= 0.005 * r["birim_fiyat"]).all()
    # organik, bıldırcın, 6'lı paket dışarıda
    assert d.loc["Organik Yumurta 6 Adet", "durum"] == "ilgisiz"
    assert d.loc["Güres Bıldırcın Yumurta 12 Adet", "durum"] == "ilgisiz"
    assert d.loc["Doğalım Yumurta 6 Adet", "durum"] == "paket_disi"
    assert d.loc["Bidaha Yumurta 15 Adet", "durum"] == "ok"


def test_ekmek_filtre(kurallar, kalite):
    t = _satirlar("market_ekmek.json", kurallar["ekmek"], kalite)
    d = t.drop_duplicates("urun_id").set_index("baslik")["durum"]
    assert d["Nimet Tost Ekmeği 670 Gr"] == "ok"
    assert d["Uno Anadolu Tost Ekmeği 550 Gr"] == "ok"
    for kotu in ["Untad Light Hafif Ekmek 500 Gr", "Untad Kepek Ekmeği 500 Gr", "Uno Süper Tost Çavdar Ekmeği 500 Gr",
                 "Uno Süper Tost %100 Tam Buğdaylı 500 Gr"]:
        assert d[kotu] == "ilgisiz", kotu
    assert d["Untad Premium Dev Tost Ekmeği 1.3 Kg"] == "paket_disi"
    ok = t[t["durum"] == "ok"]
    assert np.allclose(ok["birim_fiyat"], ok["fiyat"] / ok["miktar"])


def test_gramaj_ayristirilamayan_atilir_ve_sayilir(kurallar, kalite):
    urun = {"id": "X1", "title": "Ekmek 1 Adet", "refinedVolumeOrWeight": None, "categories": ["Ekmek"],
            "productDepotInfoList": [{"depotId": "a-1", "price": 17.5, "unitPrice": "17,50 ₺/Adet", "unitPriceValue": 17.5,
                                      "marketAdi": "migros", "indexTime": "19.12.2026 10:46"}]}
    s = market.urun_satirlari(urun, kurallar["ekmek"], kalite, CEKIM)
    assert len(s) == 1 and s[0]["durum"] == "gramaj_ayristirilamadi" and s[0]["birim_fiyat"] is None


def _tek_urun(fiyat, unit_value, zaman="19.12.2026 10:46", baslik="Torku Uht Süt 1 Lt"):
    return {"id": "T1", "title": baslik, "refinedVolumeOrWeight": "1 LT", "categories": ["Uzun Ömürlü Süt", "Süt"],
            "productDepotInfoList": [{"depotId": "a-1", "price": fiyat, "unitPrice": f"{unit_value:.2f} ₺/Lt".replace(".", ","),
                                      "unitPriceValue": unit_value, "marketAdi": "migros", "indexTime": zaman}]}


def test_yas_api_uyusmazligi_ve_makul_siniri(kurallar, kalite):
    k = kurallar["sut"]
    assert market.urun_satirlari(_tek_urun(50.0, 50.0), k, kalite, CEKIM)[0]["durum"] == "ok"
    # 8 günlük fiyat atılır, 7 günlük kalır
    assert market.urun_satirlari(_tek_urun(50.0, 50.0, "13.12.2026 10:00"), k, kalite, CEKIM)[0]["durum"] == "ok"
    assert market.urun_satirlari(_tek_urun(50.0, 50.0, "12.12.2026 10:00"), k, kalite, CEKIM)[0]["durum"] == "eski"
    # bozuk tarih
    assert market.urun_satirlari(_tek_urun(50.0, 50.0, "yok"), k, kalite, CEKIM)[0]["durum"] == "tarih_yok"
    # API birim fiyatı kendi hesabımızdan %2'den fazla saparsa atılır
    assert market.urun_satirlari(_tek_urun(50.0, 60.0), k, kalite, CEKIM)[0]["durum"] == "api_uyusmaz"
    # makul aralık dışı (ayrıştırma hatası sigortası)
    assert market.urun_satirlari(_tek_urun(5.0, 5.0), k, kalite, CEKIM)[0]["durum"] == "makul_disi"
    assert market.urun_satirlari(_tek_urun(900.0, 900.0), k, kalite, CEKIM)[0]["durum"] == "makul_disi"
    # geçersiz fiyat
    u = _tek_urun(50.0, 50.0)
    u["productDepotInfoList"][0]["price"] = None
    assert market.urun_satirlari(u, k, kalite, CEKIM)[0]["durum"] == "fiyat_gecersiz"


# ------------------------------------------------------------------------------------------------
# Config tutarlılığı
# ------------------------------------------------------------------------------------------------
def test_esleme_30_kalem_ve_birimler(esleme, sepet_cfg, kurallar):
    sepet_ids = [k["id"] for k in sepet_cfg["gida"]["kalemler"]]
    assert len(sepet_ids) == 30
    assert set(esleme["kalemler"]) == set(sepet_ids)
    assert list(kurallar) == sepet_ids
    for k in sepet_cfg["gida"]["kalemler"]:
        assert kurallar[k["id"]].birim == k["birim"]
        assert kurallar[k["id"]].aramalar and kurallar[k["id"]].dahil


def test_esleme_kalem_eksikse_hata(esleme, sepet_cfg):
    e = copy.deepcopy(esleme)
    e["kalemler"].pop("sut")
    with pytest.raises(market.MarketHatasi):
        market.kurallari_derle(e, market.gida_birimleri(sepet_cfg))


def test_esleme_sayisal_makullugu(kurallar):
    for k in kurallar.values():
        assert 0 < k.paket[0] <= k.paket[1] and 0 < k.makul[0] < k.makul[1], k.kimlik
        if k.birim == "adet":
            assert k.paket[0] >= 6
        else:
            assert k.paket[1] <= 10.0     # 10 kg/L üstü paket tüketici alımı değildir


def test_nezaket_ayarlari(esleme):
    a = esleme["api"]
    assert a["bekleme_sn"] >= 1.0
    assert a["deneme_sayisi"] <= 3
    assert a["sayfa_boyutu"] == 24
    ua = a["kullanici_araci"]
    assert "@" not in ua and "gecim81" not in ua.lower()          # genel tarayıcı kimliği, kişisel bilgi yok


def test_ornekleme_en_az_12_il_ve_gerekce(esleme):
    iller = esleme["ornekleme"]["iller"]
    assert len(iller) >= 12
    assert all(1 <= int(p) <= 81 for p in iller) and all(str(g).strip() for g in iller.values())
    assert {34, 6, 4} <= {int(p) for p in iller}                  # İstanbul, Ankara, Ağrı


# ------------------------------------------------------------------------------------------------
# İstemci: önbellek, bekleme (ağsız)
# ------------------------------------------------------------------------------------------------
def test_istemci_onbellekten_okur_agsiz(tmp_path, esleme):
    api = copy.deepcopy(esleme["api"])
    ist = market.Istemci(api, tmp_path, sadece_onbellek=True)
    with pytest.raises(market.ApiHatasi):
        ist.post("search", {}, "06/yok.json")
    (tmp_path / "06").mkdir()
    (tmp_path / "06" / "var.json").write_text(json.dumps({"content": []}), encoding="utf-8")
    assert ist.post("search", {}, "06/var.json") == {"content": []}
    assert ist.sayac["onbellekten"] == 1 and ist.sayac["ag_istegi"] == 0


def test_kalem_urunleri_cek_sayfalar_ve_tekilleştirir(tmp_path, esleme, kurallar):
    """Önbellekteki iki sayfa (24 + 3 ürün) birleştirilir, aynı kimlikli ürün tek kez gelir."""
    api = copy.deepcopy(esleme["api"])
    ist = market.Istemci(api, tmp_path, sadece_onbellek=True)
    kural = kurallar["domates"]
    (tmp_path / "06").mkdir()

    def urun(i):
        return {"id": f"D{i}", "title": f"Domates {i}", "productDepotInfoList": []}
    tam = {"content": [urun(i) for i in range(24)]}
    son = {"content": [urun(23), urun(24), urun(25)]}
    for arama in kural.aramalar:
        slug = market._slug(arama)
        (tmp_path / "06" / f"domates__{slug}__s0.json").write_text(json.dumps(tam), encoding="utf-8")
        (tmp_path / "06" / f"domates__{slug}__s1.json").write_text(json.dumps(son), encoding="utf-8")
    hatalar = []
    sonuc = market.kalem_urunleri_cek(ist, 6, 39.9, 32.8, ["x-1"], kural, api, hatalar)
    assert sorted(u["id"] for u in sonuc) == sorted({f"D{i}" for i in range(26)})
    assert not hatalar


# ------------------------------------------------------------------------------------------------
# Toplulaştırma
# ------------------------------------------------------------------------------------------------
def _sahte_satirlar():
    satir = []
    # kalem 'sut': iki ilde; il 1'de zincir A iki şube (10 ve 12), zincir B bir şube (20)
    for plaka, il, urun, market_, depo, bf in [
        (1, "A", "u1", "migros", "m1", 10.0), (1, "A", "u1", "migros", "m2", 12.0),
        (1, "A", "u1", "bim", "b1", 20.0), (1, "A", "u2", "bim", "b1", 30.0),
        (2, "B", "u1", "migros", "m3", 40.0), (2, "B", "u3", "sok", "s1", 50.0),
        (2, "B", "u9", "sok", "s2", 999.0),
    ]:
        satir.append({"plaka": plaka, "il": il, "kalem": "sut", "urun_id": urun, "baslik": urun, "marka": "m", "market": market_,
                      "depo_id": depo, "fiyat": bf, "miktar": 1.0, "birim_fiyat": bf, "api_birim_fiyat": bf,
                      "indeks_zamani": "2026-12-19 10:00", "indirimli": False,
                      "durum": "ok" if urun != "u9" else "eski"})
    return pd.DataFrame(satir)


def test_gozlem_birimi_zincir_ortancasi_ve_atilan_dislanir():
    s = _sahte_satirlar()
    g = market.gozlemler(s)
    # (il1,u1,migros)=11 (iki şubenin ortancası), (il1,u1,bim)=20, (il1,u2,bim)=30, (il2,u1,migros)=40, (il2,u3,sok)=50
    assert len(g) == 5
    assert g.set_index(["plaka", "urun_id", "market"]).loc[(1, "u1", "migros"), "birim_fiyat"] == 11.0
    assert 999.0 not in set(g["birim_fiyat"])


def test_ulusal_ve_il_tablosu():
    g = market.gozlemler(_sahte_satirlar())
    u = market.ulusal_tablo(g, {"sut": "L"}, zayif_gozlem=10).iloc[0]
    assert u["ortanca"] == 30.0 and u["n"] == 5 and u["il_sayisi"] == 2
    assert u["p25"] == 20.0 and u["p75"] == 40.0
    assert u["il_ortanca_ortancasi"] == pytest.approx((20.0 + 45.0) / 2)      # il1 ortancası 20, il2 ortancası 45
    assert bool(u["zayif"]) is True
    il = market.il_tablosu(g, min_gozlem_il=3).set_index("plaka")
    assert il.loc[1, "ortanca"] == 20.0 and il.loc[1, "n"] == 3 and bool(il.loc[1, "yeterli"]) is True
    assert il.loc[2, "ortanca"] == 45.0 and il.loc[2, "n"] == 2 and bool(il.loc[2, "yeterli"]) is False


def test_atilan_tablosu_sayilari():
    s = _sahte_satirlar()
    g = market.gozlemler(s)
    a = market.atilan_tablosu(s, g).iloc[0]
    assert a["satir"] == 7 and a["eski"] == 1 and a["kalan_satir"] == 6 and a["gozlem"] == 5


def test_kontrol_yetersiz_gozlem_ve_eksik_kalem(esleme):
    g = market.gozlemler(_sahte_satirlar())
    u = market.ulusal_tablo(g, {"sut": "L"})
    sorun = market.kontrol(u, 2, esleme, {"sut": "L", "ekmek": "kg"})
    assert any("ekmek" in x and "hiç gözlem" in x for x in sorun)
    assert any("sut" in x and "gözlem 5" in x for x in sorun)


# ------------------------------------------------------------------------------------------------
# CSV şeması: sepet.py'nin beklediği biçim, 30 id + su
# ------------------------------------------------------------------------------------------------
def _sentetik_ulusal(birimler):
    rows = [{"id": k, "birim": b, "ortanca": 10.0 + i, "p25": 9.0, "p75": 12.0, "n": 50, "il_sayisi": 14, "urun_sayisi": 20,
             "zincir_sayisi": 4, "min": 5.0, "max": 20.0, "il_ortanca_ortancasi": 10.0, "il_ortanca_min": 8.0,
             "il_ortanca_max": 12.0, "zayif": False} for i, (k, b) in enumerate(birimler.items())]
    return pd.DataFrame(rows)


def test_gida_fiyat_tablosu_semasi_sepet_okur(tmp_path, sepet_cfg):
    birimler = market.gida_birimleri(sepet_cfg)
    ulusal = _sentetik_ulusal(birimler)
    su = market.su_tarifeleri_oku()
    t = market.gida_fiyat_tablosu(ulusal, su, CEKIM, birimler)
    assert list(t.columns) == ["id", "fiyat_tl", "birim", "kaynak", "tarih"]
    assert list(t["id"]) == [*birimler, "su"] and len(t) == 31
    assert t["fiyat_tl"].between(0.01, 1e5).all() and np.isfinite(t["fiyat_tl"]).all()
    assert t["kaynak"].str.strip().ne("").all() and t["tarih"].str.strip().ne("").all()
    assert t.loc[t["id"] == "sut", "kaynak"].iloc[0] == "marketfiyati.org.tr API, ortanca, 14 ilden"
    # sepet.py bu dosyayı kabul etmeli (birim, kaynak, tarih denetimleri)
    yol = tmp_path / "gida_fiyat.csv"
    t.to_csv(yol, index=False, encoding="utf-8")
    okunan = sepet.ek_fiyatlari_oku(yol)
    assert len(okunan) == 31
    cozulen = sepet._fiyatlari_coz(okunan, sepet_cfg)
    assert set(cozulen) == {*birimler, "su"}


def test_yaz_dort_dosya(tmp_path, sepet_cfg):
    birimler = market.gida_birimleri(sepet_cfg)
    ulusal = _sentetik_ulusal(birimler)
    il = market.il_tablosu(market.gozlemler(_sahte_satirlar()), 3)
    atilan = market.atilan_tablosu(_sahte_satirlar(), market.gozlemler(_sahte_satirlar()))
    yollar = market.yaz(ulusal, il, atilan, market.su_tarifeleri_oku(), CEKIM, birimler, veri_dizini=tmp_path)
    assert {p.name for p in yollar.values()} == {"gida_fiyat.csv", "gida_fiyat_detay.csv", "gida_fiyat_il.csv", "gida_fiyat_atilan.csv"}
    detay = pd.read_csv(yollar["detay"])
    for c in ["id", "ortanca", "p25", "p75", "n", "il_sayisi"]:
        assert c in detay.columns


def test_gercek_gida_fiyat_csv_eksiksiz(sepet_cfg):
    """data/gida_fiyat.csv (market.py çıktısı): 30 gıda id'si + su, birimler config ile aynı, kaynak/tarih dolu."""
    yol = market.GIDA_FIYAT_YOLU
    assert yol.exists(), "data/gida_fiyat.csv yok: python -m gecim81.market çalıştırılmalı"
    t = sepet.ek_fiyatlari_oku(yol)
    beklenen = [k["id"] for k in sepet_cfg["gida"]["kalemler"]] + ["su"]
    assert sorted(t["id"]) == sorted(beklenen) and len(t) == 31
    assert not t["id"].duplicated().any()
    fiyatlar = sepet._fiyatlari_coz(t, sepet_cfg)                  # birim ve pozitiflik denetimi
    assert len(fiyatlar) == 31
    assert t["kaynak"].str.contains("marketfiyati.org.tr|belediye", regex=True).all()
    # fiyat düzeyi sağlığı (büyüklük sigortası, hesap değil): süt TL/L, yumurta TL/adet, su TL/m3
    f = dict(zip(t["id"], t["fiyat_tl"]))
    assert 20 < f["sut"] < 200 and 1 < f["yumurta"] < 30 and 10 < f["su"] < 200


def test_gercek_detay_ve_il_dosyalari():
    d = pd.read_csv(market.GIDA_DETAY_YOLU)
    assert len(d) == 30 and {"p25", "p75", "n", "il_sayisi", "ortanca"} <= set(d.columns)
    assert (d["p25"] <= d["ortanca"]).all() and (d["ortanca"] <= d["p75"]).all()
    assert (d["il_sayisi"] >= 1).all() and (d["n"] >= 10).all()
    il = pd.read_csv(market.GIDA_IL_YOLU)
    assert {"plaka", "il", "kalem", "ortanca", "n"} <= set(il.columns)
    assert il["plaka"].nunique() >= 12                                 # en az 12 il


# ------------------------------------------------------------------------------------------------
# İl merkezleri ve su tarifeleri
# ------------------------------------------------------------------------------------------------
def test_il_merkezleri_81_il_ve_sinirlar():
    t = market.il_merkezleri()
    assert list(t["plaka"]) == list(range(1, 82))
    assert t["enlem"].between(35.8, 42.2).all() and t["boylam"].between(26.0, 44.9).all()
    assert t["kaynak"].str.contains("Wikidata").all()
    s = t.set_index("plaka")
    # bilinen yerler (şehir merkezi, +-0,15 derece)
    for plaka, (enlem, boylam) in {34: (41.01, 28.97), 6: (39.93, 32.85), 35: (38.42, 27.13), 4: (39.72, 43.05), 61: (41.00, 39.72)}.items():
        assert abs(s.loc[plaka, "enlem"] - enlem) < 0.15 and abs(s.loc[plaka, "boylam"] - boylam) < 0.15, plaka
    # en yakın iki il merkezi arası 20 km'den uzak (çift kayıt/kayma sigortası)
    xy = np.c_[t["enlem"] * 111.0, t["boylam"] * 111.0 * np.cos(np.radians(39.0))]
    dm = np.sqrt(((xy[:, None] - xy[None]) ** 2).sum(-1)) + np.eye(81) * 1e9
    assert dm.min() > 20.0


def test_il_merkez_tablosu_eksik_il_hata():
    with pytest.raises(market.MarketHatasi):
        market.il_merkez_tablosu([{"ilLabel": {"value": "Ankara"}, "mcoord": {"value": "Point(32.8 39.9)"}}])


def test_su_tarifeleri():
    su = market.su_tarifeleri_oku()
    assert su["n"] >= 8
    ad = " ".join(b["ad"] for b in su["belediyeler"])
    for gerekli in ("İSKİ", "ASKİ", "İZSU"):
        assert gerekli in ad
    for b in su["belediyeler"]:
        assert b["kaynak_url"].startswith("http") and str(b["tarife_tarihi"]).strip()
        assert 10 < b["su_tl_m3"] + b["atiksu_tl_m3"] < 150
    # ortanca KDV dahil tutarların ortancasıdır (elle yeniden hesap)
    cfg = market._yaml_oku(str(market.SU_YOLU))
    tutar = sorted(b["su_tl_m3"] * (1 + cfg["kdv_su"]) + b["atiksu_tl_m3"] * (1 + cfg["kdv_atiksu"]) for b in cfg["belediyeler"])
    assert su["ortanca"] == pytest.approx(float(np.median(tutar)))
    assert 10 < su["ortanca"] < 150


def test_su_tarifesi_eksik_alan_hata(tmp_path):
    yol = tmp_path / "su.yaml"
    yol.write_text("derleme_tarihi: '2026-12-20'\nkdv_su: 0.01\nkdv_atiksu: 0.1\nbelediyeler: []\n", encoding="utf-8")
    with pytest.raises(market.MarketHatasi):
        market.su_tarifeleri_oku(yol)


# ------------------------------------------------------------------------------------------------
# Uçtan uca (önbellekten, ağsız): sepet çalışıyor mu?
# ------------------------------------------------------------------------------------------------
def test_sepet_il_sepeti_gercek_gida_csv_ile_calisir(sepet_cfg):
    """Gerçek data/gida_fiyat.csv ile il_sepeti 81 il için çalışır; gıda TL'si ve kcal tutarlılığı makul."""
    t = sepet.ek_fiyatlari_oku(market.GIDA_FIYAT_YOLU)
    kira = pd.DataFrame({"plaka": range(1, 82), "kira_m2": 100.0})      # SAHTE sabit kira: yalnızca fonksiyonun çalıştığını ölçer
    uzun, genis = sepet.il_sepeti(kira, fiyatlar=t, tufe={"Elektrik": 3.8838, "Doğalgaz": 19.5571})
    assert len(genis) == 81 and np.isfinite(genis["gida"]).all()
    gida = genis["gida"]
    # aylık gıda TL'si (tek kişi, ~2.200 kcal) makul aralıkta: 3.000-15.000 TL
    assert 3000 < gida.median() < 15000
    # fiyat farkı yalnızca BSGP'den gelir: en pahalı/ucuz il oranı 2'den küçük
    assert gida.max() / gida.min() < 2.0


# ------------------------------------------------------------------------------------------------
# Eşleşme gözden geçirmesi: yanlış eşleşmeler kurala bağlı (gerçek ham yanıttan seçilmiş ürünler)
# ------------------------------------------------------------------------------------------------
def _durumlar(ad, kalem, kurallar, kalite):
    t = _satirlar(ad, kurallar[kalem], kalite)
    return t.drop_duplicates("urun_id").set_index("baslik")["durum"], t


def test_marul_adet_varsayimi_ve_premium_paket(kurallar, kalite, esleme):
    """Marul platformda 'N Adet' satılır: adet_kg varsayımıyla kg'a çevrilir; yıkanmış 150 g poşet paket dışıdır."""
    d, t = _durumlar("market_marul_secim.json", "marul", kurallar, kalite)
    kg = esleme["kalemler"]["marul"]["adet_kg"]
    assert kg == pytest.approx(0.30)
    assert d["Marul 1 Adet"] == "ok" and d["Göbek Marul 1 Adet"] == "ok" and d["Ispanak 1 Kg"] == "ok"
    assert d["Eurofresh Yıkanmış Kıvırcık Marul 150 Gr"] == "paket_disi"
    assert d["Çokça Dondurulmuş Ispanak 450 Gr"] == "ilgisiz" and d["Ispanaklı Peynirli Rulo Börek 75 Gr"] == "ilgisiz"
    r = t[(t["baslik"] == "Marul 1 Adet") & (t["durum"] == "ok")]
    assert len(r) >= 1 and np.allclose(r["miktar"], kg) and np.allclose(r["birim_fiyat"], r["fiyat"] / kg)
    ispanak = t[(t["baslik"] == "Ispanak 1 Kg") & (t["durum"] == "ok")]
    assert np.allclose(ispanak["birim_fiyat"], ispanak["fiyat"])           # kg'lı üründe varsayım devreye girmez


def test_adet_kg_yalniz_gramajsiz_adetli_urunde_ve_yalniz_istenen_kalemde(kurallar, kalite):
    marul = {"id": "M", "title": "Marul 1 Adet", "categories": ["Sebze"], "productDepotInfoList": []}
    assert market.paket_boyutu(marul, "kg", kalite) == (None, "gramaj_ayristirilamadi")        # varsayım kapalıyken atılır
    assert market.paket_boyutu(marul, "kg", kalite, 0.30) == (pytest.approx(0.30), "ok")
    iki = dict(marul, title="Marul 2 Adet")
    assert market.paket_boyutu(iki, "kg", kalite, 0.30)[0] == pytest.approx(0.60)
    assert [k for k, v in kurallar.items() if v.adet_kg is not None] == ["marul"]              # varsayım yalnız marulda


def test_balik_taze_ve_temizlenmemis(kurallar, kalite):
    d, _ = _durumlar("market_balik_secim.json", "balik", kurallar, kalite)
    assert d["İstavrit Kıraca 1 Kg"] == "ok" and d["Sardalya 1 Kg"] == "ok"
    for kotu in ["Fish Fish Donuk Temizlenmiş Hamsi 500 Gr", "Balık Dünyası Dondurulmuş Alabalık 750 Gr",
                 "Balık Dünyası Temizlenmiş Sardalya 500 Gr"]:
        assert d[kotu] == "ilgisiz", kotu


def test_tavuk_taze(kurallar, kalite):
    d, _ = _durumlar("market_tavuk_secim.json", "tavuk", kurallar, kalite)
    assert d["Beypiliç Poşetli Bütün Piliç 1 Kg"] == "ok" and d["Taze Piliç But İncik 1 Kg"] == "ok"
    for kotu in ["Donuk Bütün Piliç 1 Kg", "Erpiliç Donuk Bütün Piliç 1 Kg", "Gedik Piliç Donuk Poşetli Piliç Baget IQF 1 Kg"]:
        assert d[kotu] == "ilgisiz", kotu


def test_yogurt_bebek_ve_aromali_disarida(kurallar, kalite):
    d, _ = _durumlar("market_yogurt_secim.json", "yogurt", kurallar, kalite)
    assert d["Dost Homojenize Yoğurt 500 Gr"] == "ok" and d["İçim Tam Yağlı Yoğurt 3 Kg"] == "ok"
    assert d["Sütaş Babymix Sade Yoğurt 4x100 Gr"] == "ilgisiz" and d["Sütaş Sarımsaklı Yoğurt 500 Gr"] == "ilgisiz"


def test_ekmek_peksimet_ve_tatli_ekmek_disarida(kurallar, kalite):
    d, _ = _durumlar("market_ekmek_secim.json", "ekmek", kurallar, kalite)
    assert d["Uno Süper Tost Ekmeği 470 Gr"] == "ok" and d["Tazepan Tost Ekmeği 670 Gr"] == "ok"
    for kotu in ["Nimet Peksimet Ekmek 200 Gr", "Umut Sütlü Ekmek 200 Gr", "Umut Puf Ekmek 250 Gr"]:
        assert d[kotu] == "ilgisiz", kotu


def test_findik_cig_olmayan_disarida(kurallar, kalite):
    d, _ = _durumlar("market_kuruyemis_secim.json", "kuruyemis", kurallar, kalite)
    assert d["List Çiğ Fındık İçi 300 Gr"] == "ok" and d["Amigo Fındık İçi 150 Gr"] == "ok"
    assert d["Tadım Kavrulmuş Fındık İçi 180 Gr"] == "ilgisiz" and d["Çıtçıt Kıyılmış Fındık İçi 90 Gr"] == "ilgisiz"


def test_sut_icme_sutu_dahil_yagsiz_haric(kurallar, kalite):
    d, _ = _durumlar("market_sut_secim.json", "sut", kurallar, kalite)
    assert d["Migros %3 Yağlı UHT İçme Sütü 1 Lt"] == "ok" and d["Pınar %1 Yağlı Süt 1 Lt"] == "ok"
    assert d["Migros Yağsız UHT İçme Sütü 1 Lt"] == "ilgisiz" and d["Dost %0.1 Yağlı Süt 1 Lt"] == "ilgisiz"


# ------------------------------------------------------------------------------------------------
# Gerçek çıktı üzerinde ölçümler (data/ içindeki dosyalar; ağsız)
# ------------------------------------------------------------------------------------------------
SATIRLAR_YOLU = market.MARKET_HAM_DIZINI / "2026-12-20" / "satirlar.csv"
YASAK_KELIMELER = {      # kalem -> 'ok' satırların başlığında HİÇ geçmemesi gereken (katlanmış) ifadeler
    "balik": ["temizlenmis", "dondur", "donuk"], "tavuk": ["donuk", "dondur", "iqf"],
    "yogurt": ["babymix", "sarimsak", "cocuk", "meyveli"], "ekmek": ["peksimet", "sutlu", "puf", "cavdar"],
    "kuruyemis": ["kavrulmus", "kiyilmis", "tuzlu"], "sut": ["yagsiz", "laktoz", "cocuk", "barista", "organik"],
}


@pytest.mark.skipif(not SATIRLAR_YOLU.exists(), reason="denetim kaydı (satirlar.csv) yok")
def test_gercek_ok_satirlarda_yasak_urun_yok():
    s = pd.read_csv(SATIRLAR_YOLU)
    ok = s[s["durum"] == "ok"]
    assert len(ok) > 10000 and ok["il"].nunique() >= 12
    for kalem, yasak in YASAK_KELIMELER.items():
        basliklar = ok.loc[ok["kalem"] == kalem, "baslik"].map(market.katla)
        assert len(basliklar) > 0, kalem
        for y in yasak:
            assert not basliklar.str.contains(y).any(), (kalem, y, basliklar[basliklar.str.contains(y)].unique()[:3])


@pytest.mark.skipif(not SATIRLAR_YOLU.exists(), reason="denetim kaydı (satirlar.csv) yok")
def test_gercek_ok_satirlar_birim_fiyat_tutarli():
    """Her 'ok' satırda birim_fiyat = fiyat / miktar ve API kg/L/adet fiyatıyla (varsa) %2 içinde aynı; marul hariç (adet varsayımı)."""
    s = pd.read_csv(SATIRLAR_YOLU)
    ok = s[(s["durum"] == "ok")]
    assert np.allclose(ok["birim_fiyat"], ok["fiyat"] / ok["miktar"])
    varsa = ok[ok["api_birim_fiyat"].notna() & (ok["kalem"] != "marul")]
    assert len(varsa) > 10000
    assert ((varsa["birim_fiyat"] - varsa["api_birim_fiyat"]).abs() <= 0.02 * varsa["birim_fiyat"]).all()


def test_gercek_detay_esikleri_ve_csv_ile_tutarlilik(esleme):
    d = pd.read_csv(market.GIDA_DETAY_YOLU).set_index("id")
    f = pd.read_csv(market.GIDA_FIYAT_YOLU).set_index("id")
    assert (d["n"] >= esleme["kalite"]["min_gozlem_ulusal"]).all()
    assert (d["il_sayisi"] >= esleme["ornekleme"]["min_il"]).all()
    assert d.loc["marul", "n"] >= 10 and d.loc["balik", "il_sayisi"] >= 10        # taze/adet kalemleri en zayıf halka
    assert f.loc[d.index, "fiyat_tl"].to_numpy() == pytest.approx(d["ortanca"].to_numpy(), abs=1e-3)
    assert f.drop(index="su")["tarih"].eq("2026-12-20").all()
    assert f.drop(index="su")["kaynak"].str.contains("ortanca").all()


@pytest.mark.skipif(not (market.MARKET_HAM_DIZINI / "2026-12-20" / "34").exists(), reason="ham önbellek yok")
def test_onbellekten_yeniden_hesap_csv_ile_ayni(sepet_cfg):
    """Ağsız yeniden hesap (ham önbellek -> kurallar -> ortanca) data/gida_fiyat.csv ile birebir aynı: kural/CSV kaymasına karşı."""
    s = market.calistir(CEKIM, sadece_onbellek=True, yaz_dosya=False, ilerleme=lambda *a: None)
    assert s["sorunlar"] == [] and s["rapor"]["hatalar"] == [] and s["il_sayisi"] == 16
    beklenen = market.gida_fiyat_tablosu(s["ulusal"], market.su_tarifeleri_oku(), CEKIM, market.gida_birimleri(sepet_cfg))
    mevcut = pd.read_csv(market.GIDA_FIYAT_YOLU)
    assert list(beklenen["id"]) == list(mevcut["id"])
    assert beklenen["fiyat_tl"].to_numpy() == pytest.approx(mevcut["fiyat_tl"].to_numpy(), abs=1e-3)


# ------------------------------------------------------------------------------------------------
# Sepetin enerjisi (kcal) ve gıda TL'si
# ------------------------------------------------------------------------------------------------
# kcal/100 g (çiğ, yenilebilir kısım; USDA FoodData Central tipik değerlerinden yuvarlanmış YAKLAŞIK sabitler, fiyat değil).
# 'yenilebilir': satın alınan ağırlığın yenen payı (balık temizlenmemiş, tavuk kemikli). Süt/yağ için yoğunluk kg/L.
KCAL_100G = {
    "sut": (47, 1.0, 1.03), "yogurt": (61, 1.0, 1.0), "beyaz_peynir": (264, 1.0, 1.0), "yumurta": (143, 1.0, 1.0),
    "balik": (131, 0.55, 1.0), "kirmizi_et": (254, 1.0, 1.0), "tavuk": (200, 0.65, 1.0),
    "kuru_fasulye": (333, 1.0, 1.0), "nohut": (364, 1.0, 1.0), "mercimek": (353, 1.0, 1.0), "kuruyemis": (628, 1.0, 1.0),
    "ekmek": (265, 1.0, 1.0), "pirinc": (365, 1.0, 1.0), "bulgur": (342, 1.0, 1.0), "makarna": (371, 1.0, 1.0),
    "marul": (15, 1.0, 1.0), "salatalik": (15, 1.0, 1.0), "yesil_biber": (20, 1.0, 1.0), "domates": (18, 1.0, 1.0),
    "havuc": (41, 1.0, 1.0), "kuru_sogan": (40, 1.0, 1.0), "lahana": (25, 1.0, 1.0), "patates": (77, 1.0, 1.0),
    "elma": (52, 1.0, 1.0), "portakal": (47, 1.0, 1.0), "muz": (89, 1.0, 1.0),
    "aycicek_yagi": (884, 1.0, 0.915), "zeytinyagi": (884, 1.0, 0.915), "seker": (387, 1.0, 1.0), "cay": (0, 1.0, 1.0),
}
YUMURTA_GRAM = 50.0     # M boy (53-62 g) yumurtanın yenilebilir kısmı yaklaşık 50 g


def sepet_kcal_gun(sepet_cfg) -> float:
    toplam = 0.0
    for k in sepet_cfg["gida"]["kalemler"]:
        kcal, yenilebilir, yogunluk = KCAL_100G[k["id"]]
        if k["birim"] == "adet":
            gram = k["aylik_miktar"] * YUMURTA_GRAM
        else:
            gram = k["aylik_miktar"] * 1000.0 * yogunluk * yenilebilir
        toplam += gram / 100.0 * kcal
    return toplam / sepet_cfg["parametreler"]["gun_sayisi_ay"]


def test_sepet_gunluk_kcal_tuber_2200_civarinda(sepet_cfg):
    """Sepet (miktarlar) TÜBER 2.200 kcal desenine yakın mı? Alt/üst sınır: hedefin %85-%115'i. Fiyattan bağımsız ölçüm."""
    kcal = sepet_kcal_gun(sepet_cfg)
    hedef = sepet_cfg["gida"]["enerji_hedefi"]["kcal_gun"]
    assert 0.85 * hedef < kcal < 1.15 * hedef, kcal
    assert set(KCAL_100G) == {k["id"] for k in sepet_cfg["gida"]["kalemler"]}


def test_aylik_gida_tl_ulusal_makul_ve_kalem_payi(sepet_cfg):
    """Ulusal aylık gıda TL'si ve kalemlerin payı: tek kalem toplamın %20'sinden fazla olamaz (tek kalem baskınlığı sigortası)."""
    f = pd.read_csv(market.GIDA_FIYAT_YOLU).set_index("id")["fiyat_tl"]
    tutar = {k["id"]: k["aylik_miktar"] * float(f[k["id"]]) for k in sepet_cfg["gida"]["kalemler"]}
    toplam = sum(tutar.values())
    assert 4000 < toplam < 12000, toplam
    assert max(tutar.values()) / toplam < 0.20, max(tutar, key=tutar.get)


# ------------------------------------------------------------------------------------------------
# Kalem duyarlılığı (ekmek ve marul): ölçüm hesaba girmez; docs/GIDA_FIYATI.md tablosu bu sayılarla birebir tutarlı olmalı
# ------------------------------------------------------------------------------------------------
CEKIM_HAM_VAR = (market.MARKET_HAM_DIZINI / "2026-12-20" / "34").exists()


def _gida_taban(sepet_cfg):
    """(aylık miktar sözlüğü, taban fiyat sözlüğü, taban aylık gıda TL'si) gerçek CSV'den."""
    f = pd.read_csv(market.GIDA_FIYAT_YOLU).set_index("id")["fiyat_tl"]
    q = {k["id"]: float(k["aylik_miktar"]) for k in sepet_cfg["gida"]["kalemler"]}
    return q, f, sum(q[k] * float(f[k]) for k in q)


def test_senaryo_etkisi_aritmetik():
    r = market.senaryo_etkisi(aylik_miktar=2.0, taban_fiyat=100.0, yeni_fiyat=80.0, taban_toplam=1000.0)
    assert r["fark_tl"] == pytest.approx(-40.0) and r["yeni_toplam"] == pytest.approx(960.0)
    assert r["fark_yuzde"] == pytest.approx(-0.04)
    assert market.senaryo_etkisi(2.0, 100.0, 100.0, 1000.0)["fark_tl"] == 0.0


def test_ucuz_kume_ortancasi_sentetik():
    g = pd.DataFrame({"kalem": ["ekmek"] * 6 + ["sut"], "birim_fiyat": [90.0, 100.0, 105.0, 200.0, 220.0, 240.0, 5.0]})
    r = market.ucuz_kume_ortancasi(g, "ekmek", 110.0)
    assert r == {"ortanca": 100.0, "n": 3, "n_toplam": 6, "en_yuksek_alt": 105.0, "en_dusuk_ust": 200.0}
    with pytest.raises(market.MarketHatasi):
        market.ucuz_kume_ortancasi(g, "ekmek", 50.0)


def test_kaynak_notu_yalniz_ekmek_ve_marul_ve_varsayim_etiketli(esleme, kurallar, sepet_cfg):
    """Her adet_kg varsayımı olan kalem CSV 'kaynak' sütununda VARSAYIM etiketi taşımalı; ekmek paketli olduğunu söylemeli."""
    n = market.kaynak_notlari(esleme)
    assert set(n) == {"ekmek", "marul"}
    for kalem, kural in kurallar.items():
        if kural.adet_kg is not None:
            assert "VARSAYIM" in n[kalem], kalem
    assert "paketli" in n["ekmek"] and "halk ekmeği" in n["ekmek"] and "yukarı yanlı" in n["ekmek"]
    birimler = market.gida_birimleri(sepet_cfg)
    t = market.gida_fiyat_tablosu(_sentetik_ulusal(birimler), market.su_tarifeleri_oku(), CEKIM, birimler, n).set_index("id")
    assert t.loc["marul", "kaynak"].endswith(n["marul"]) and t.loc["ekmek", "kaynak"].endswith(n["ekmek"])
    assert t.loc["sut", "kaynak"] == "marketfiyati.org.tr API, ortanca, 14 ilden"      # notsuz kalem değişmez


def test_gercek_csv_kaynak_sutununda_marul_varsayim_ve_ekmek_paketli():
    t = pd.read_csv(market.GIDA_FIYAT_YOLU).set_index("id")
    assert "VARSAYIM" in t.loc["marul", "kaynak"] and "0,30 kg" in t.loc["marul", "kaynak"]
    assert "paketli" in t.loc["ekmek", "kaynak"] and "yukarı yanlı" in t.loc["ekmek", "kaynak"]
    assert not t.drop(index=["marul"])["kaynak"].str.contains("VARSAYIM").any()      # varsayım yalnız marulda
    assert t["kaynak"].str.contains("ortanca").drop(index="su").all()


@pytest.mark.skipif(not SATIRLAR_YOLU.exists(), reason="denetim kaydı (satirlar.csv) yok")
def test_gercek_ekmek_ucuz_kume_senaryosu(sepet_cfg):
    """Ekmek: yalnız ucuz tost markaları (<110 TL/kg) alınsaydı aylık gıda 7.573 -> ~7.101 (-472 TL, -%6,2).

    Eşik iki küme arasındaki boşlukta durur: eşik kayınca sonuç değişmez (eşik keyfi değil).
    """
    q, f, taban = _gida_taban(sepet_cfg)
    g = market.gozlemler(pd.read_csv(SATIRLAR_YOLU))
    u = market.ucuz_kume_ortancasi(g, "ekmek", market.EKMEK_UCUZ_ESIK)
    assert u["n_toplam"] == 259 and u["n"] == 77
    assert u["ortanca"] == pytest.approx(95.4545, abs=1e-3)
    assert u["en_yuksek_alt"] < market.EKMEK_UCUZ_ESIK < u["en_dusuk_ust"]
    assert u["en_dusuk_ust"] - u["en_yuksek_alt"] >= 2.0                              # 109,67 ile 112,50 arası boşluk
    for esik in (u["en_yuksek_alt"] + 0.01, u["en_dusuk_ust"]):                       # boşluğun iki ucunda da aynı
        assert market.ucuz_kume_ortancasi(g, "ekmek", esik)["ortanca"] == pytest.approx(u["ortanca"])
    s = market.senaryo_etkisi(q["ekmek"], f["ekmek"], u["ortanca"], taban)
    assert taban == pytest.approx(7573, abs=1)
    assert s["fark_tl"] == pytest.approx(-472, abs=1) and s["yeni_toplam"] == pytest.approx(7101, abs=1)
    assert round(100 * s["fark_yuzde"], 1) == -6.2
    assert f["ekmek"] == pytest.approx(g.loc[g["kalem"] == "ekmek", "birim_fiyat"].median(), abs=1e-3)   # taban ortanca bu veriden


@pytest.mark.skipif(not CEKIM_HAM_VAR, reason="ham önbellek yok")
def test_gercek_marul_adet_ve_ispanak_senaryolari(sepet_cfg):
    """Marul: taban 0,30 kg CSV ile aynı; 0,39 kg -> 7.477 (-96); 0,21 kg -> adetliler düşer, yalnız ıspanak (4 gözlem, 3 il) kalır
    ve kapsam kapısından geçemez; ıspanak fiyatıyla -299 TL (-%3,9). Doc'ta eskiden yazılan '16 ilde 4 gözlem' yanlıştı: 3 il."""
    q, f, taban = _gida_taban(sepet_cfg)
    t = market.marul_adet_senaryosu(0.30, CEKIM)
    assert t["ortanca"] == pytest.approx(f["marul"], abs=1e-3) and t["n"] == 29 and t["kapi_gecti"]
    assert t["ispanak_n"] == 4 and t["ispanak_il"] == 3                               # kg'lı gözlem: 4 gözlem, 3 il (16 değil)
    assert t["ispanak_ortanca"] == pytest.approx(89.925, abs=1e-3)
    ust = market.marul_adet_senaryosu(market.YESIL_YAPRAKLI_UST_ADET_KG, CEKIM)
    assert ust["kapi_gecti"] and ust["n"] == 29 and ust["ortanca"] == pytest.approx(245.897, abs=1e-2)
    su = market.senaryo_etkisi(q["marul"], f["marul"], ust["ortanca"], taban)
    assert su["fark_tl"] == pytest.approx(-96, abs=1) and su["yeni_toplam"] == pytest.approx(7477, abs=1)
    alt = market.marul_adet_senaryosu(market.YESIL_YAPRAKLI_ALT_ADET_KG, CEKIM)
    assert alt["n"] == 4 and alt["il_sayisi"] == 3 and not alt["kapi_gecti"]           # kapıyı geçemez: CSV yazılmazdı
    assert alt["ortanca"] == pytest.approx(t["ispanak_ortanca"])
    isp = market.senaryo_etkisi(q["marul"], f["marul"], t["ispanak_ortanca"], taban)
    assert isp["fark_tl"] == pytest.approx(-299, abs=1) and isp["yeni_toplam"] == pytest.approx(7274, abs=1)
    assert round(100 * isp["fark_yuzde"], 1) == -3.9


def _tr_tl(x):      # 7101.4 -> '7.101'
    return f"{round(x):,}".replace(",", ".")


def _tr_fark(x):    # -471.9 -> '-472'
    return f"{round(x):+d}"


def _tr_yuzde(y):   # -0.0623 -> '-%6,2'
    return ("-" if y < 0 else "+") + "%" + f"{abs(100 * y):.1f}".replace(".", ",")


@pytest.mark.skipif(not (SATIRLAR_YOLU.exists() and CEKIM_HAM_VAR), reason="denetim kaydı ya da ham önbellek yok")
def test_belge_duyarlilik_tablosu_olculen_sayilarla_tutarli(sepet_cfg):
    """docs/GIDA_FIYATI.md 'Kalem duyarlılığı' tablosundaki her sayı bu testte yeniden hesaplanır; belge eskirse test kırılır."""
    belge = (KOK / "docs" / "GIDA_FIYATI.md").read_text(encoding="utf-8")
    assert "### Kalem duyarlılığı" in belge
    bolum = belge.split("### Kalem duyarlılığı", 1)[1].split("\n## ", 1)[0]
    q, f, taban = _gida_taban(sepet_cfg)
    g = market.gozlemler(pd.read_csv(SATIRLAR_YOLU))
    ekmek = market.ucuz_kume_ortancasi(g, "ekmek", market.EKMEK_UCUZ_ESIK)["ortanca"]
    ust = market.marul_adet_senaryosu(market.YESIL_YAPRAKLI_UST_ADET_KG, CEKIM)["ortanca"]
    isp = market.marul_adet_senaryosu(0.30, CEKIM)["ispanak_ortanca"]
    e = market.senaryo_etkisi(q["ekmek"], f["ekmek"], ekmek, taban)
    u = market.senaryo_etkisi(q["marul"], f["marul"], ust, taban)
    i = market.senaryo_etkisi(q["marul"], f["marul"], isp, taban)
    ikisi = market.senaryo_etkisi(1.0, 0.0, e["fark_tl"] + i["fark_tl"], taban)
    beklenen = [_tr_tl(taban), f"{ekmek:.2f}".replace(".", ","), f"{isp:.2f}".replace(".", ","), f"{ust:.2f}".replace(".", ",")]
    for s in (e, u, i, ikisi):
        beklenen += [_tr_fark(s["fark_tl"]), _tr_tl(s["yeni_toplam"]), _tr_yuzde(s["fark_yuzde"])]
    eksik = [b for b in beklenen if b not in bolum]
    assert not eksik, f"belgede olmayan sayılar: {eksik}"
    assert "16 ilde 4 gözlem" not in belge                                              # yanlış il sayısı geri gelmesin
    duz = " ".join(bolum.split())                                                       # satır sonlarını yok say
    assert "ıspanak" in duz and "ekmek" in duz and "kapsam kapısından" in duz and "halk ekmeğinin fiyatı değildir" in duz


# ------------------------------------------------------------------------------------------------
# robots.txt denetimi: AĞSIZ (urllib.request.urlopen sahte yanıtlarla değiştirilir)
# ------------------------------------------------------------------------------------------------
import io  # noqa: E402
import urllib.error  # noqa: E402

from gecim81 import indir  # noqa: E402

API_URL = "https://api.example.test/api/v2"


class _SahteYanit:
    def __init__(self, govde, durum=200, tip="text/plain"):
        self._b = govde if isinstance(govde, bytes) else govde.encode("utf-8")
        self.status = durum
        self.headers = {"Content-Type": tip}

    def read(self):
        return self._b

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class _Ag:
    """urlopen yerine geçer; her isteği kaydeder. yanitlar: url -> _SahteYanit | int (HTTP hata kodu) | Exception."""

    def __init__(self, yanitlar):
        self.yanitlar = yanitlar
        self.istekler = []          # (yöntem, url)

    def __call__(self, req, timeout=None):
        url = req.full_url
        self.istekler.append((req.get_method(), url))
        y = self.yanitlar.get(url)
        if y is None:
            raise AssertionError(f"beklenmeyen ağ isteği: {url}")
        if isinstance(y, Exception):
            raise y
        if isinstance(y, int):
            raise urllib.error.HTTPError(url, y, "hata", {"Content-Type": "text/html"}, io.BytesIO(b""))
        return y


@pytest.fixture
def ag(monkeypatch):
    def kur(yanitlar):
        a = _Ag(yanitlar)
        monkeypatch.setattr(market.urllib.request, "urlopen", a)
        monkeypatch.setattr(market.time, "sleep", lambda s: None)
        return a
    return kur


def _api(esleme):
    api = copy.deepcopy(esleme["api"])
    api["taban_url"] = API_URL
    api["deneme_sayisi"] = 2
    return api


def _ist(esleme, tmp_path):
    return market.Istemci(_api(esleme), tmp_path)


ROBOTS_URL = "https://api.example.test/robots.txt"
SEARCH_URL = API_URL + "/search"


def test_robots_izinli_yol_istek_gider(esleme, tmp_path, ag):
    a = ag({ROBOTS_URL: _SahteYanit("User-agent: *\nDisallow: /gizli\n"), SEARCH_URL: _SahteYanit('{"content": []}')})
    assert _ist(esleme, tmp_path).post("search", {}, "06/a.json") == {"content": []}
    assert a.istekler == [("GET", ROBOTS_URL), ("POST", SEARCH_URL)]      # robots ÖNCE, sonra API


def test_robots_bir_alan_adi_icin_bir_kez_okunur(esleme, tmp_path, ag):
    a = ag({ROBOTS_URL: _SahteYanit("User-agent: *\nDisallow: /gizli\n"), SEARCH_URL: _SahteYanit("{}")})
    ist = _ist(esleme, tmp_path)
    ist.post("search", {}, "a.json")
    ist.post("search", {}, "b.json")
    assert [u for _, u in a.istekler].count(ROBOTS_URL) == 1 and ist.robots.sayac["robots_istegi"] == 1


def test_robots_yasakli_yola_istek_gitmez(esleme, tmp_path, ag):
    a = ag({ROBOTS_URL: _SahteYanit("User-agent: *\nDisallow: /api/\n")})
    ist = _ist(esleme, tmp_path)
    with pytest.raises(market.RobotsYasagiHatasi, match="robots"):
        ist.post("search", {}, "06/a.json")
    assert a.istekler == [("GET", ROBOTS_URL)]                            # yalnızca robots; POST yok
    assert not (tmp_path / "06" / "a.json").exists()


def test_robots_ua_ozel_yasagi_uygulanir(esleme, tmp_path, ag):
    """Genel '*' kuralı kapsamasa bile kendi UA'mıza özel yasak uygulanır."""
    ua = esleme["api"]["kullanici_araci"].split("/")[0]                   # 'Mozilla'
    a = ag({ROBOTS_URL: _SahteYanit(f"User-agent: {ua}\nDisallow: /\n")})
    with pytest.raises(market.RobotsYasagiHatasi):
        _ist(esleme, tmp_path).post("search", {}, "x.json")
    assert len(a.istekler) == 1


@pytest.mark.parametrize("yanit", [404, 410, 403, 500, 503,
                                   _SahteYanit("<html>spa</html>", tip="text/html"),
                                   _SahteYanit(""), urllib.error.URLError("baglanti yok")])
def test_robots_hatasi_indir_politikasi_ile_ayni_kisit_yok(esleme, tmp_path, ag, yanit):
    """indir.Istemci: 200 dışı durum, HTML/boş gövde ve bağlantı hatasında 'kural yok' -> istek gider."""
    a = ag({ROBOTS_URL: yanit, SEARCH_URL: _SahteYanit('{"content": [1]}')})
    assert _ist(esleme, tmp_path).post("search", {}, "a.json") == {"content": [1]}
    assert a.istekler[-1] == ("POST", SEARCH_URL)


def test_politika_indir_ile_ortak_islevden_gelir():
    """Ortak işlev: indir.robots_ayristir. Durum/gövde eşlemesi indir.Istemci ile birebir."""
    assert market.robots_ayristir is indir.robots_ayristir
    assert indir.robots_ayristir(404, None, "") is None
    assert indir.robots_ayristir(500, "text/plain", "") is None
    assert indir.robots_ayristir(200, "text/html", "User-agent: *\nDisallow: /") is None
    assert indir.robots_ayristir(200, "text/plain", "<html>") is None
    rp = indir.robots_ayristir(200, "text/plain", "User-agent: *\nDisallow: /x")
    assert rp is not None and not rp.can_fetch("*", "https://a.test/x") and rp.can_fetch("*", "https://a.test/y")


def test_robots_429_durur(esleme, tmp_path, ag):
    a = ag({ROBOTS_URL: 429})
    with pytest.raises(market.EngellendiHatasi, match="429"):
        _ist(esleme, tmp_path).post("search", {}, "a.json")
    assert a.istekler == [("GET", ROBOTS_URL)]


def test_api_429_yeniden_denenmez_durur(esleme, tmp_path, ag):
    a = ag({ROBOTS_URL: 404, SEARCH_URL: 429})
    with pytest.raises(market.EngellendiHatasi, match="429"):
        _ist(esleme, tmp_path).post("search", {}, "a.json")
    assert [m for m, _ in a.istekler] == ["GET", "POST"]                  # tek POST: yeniden deneme yok


def test_api_html_captcha_durur(esleme, tmp_path, ag):
    a = ag({ROBOTS_URL: 404, SEARCH_URL: _SahteYanit("<html>captcha</html>", tip="text/html")})
    with pytest.raises(market.EngellendiHatasi, match="HTML"):
        _ist(esleme, tmp_path).post("search", {}, "a.json")
    assert [m for m, _ in a.istekler] == ["GET", "POST"]


def test_api_5xx_sinirli_yeniden_denenir(esleme, tmp_path, ag):
    a = ag({ROBOTS_URL: 404, SEARCH_URL: 503})
    with pytest.raises(market.ApiHatasi):
        _ist(esleme, tmp_path).post("search", {}, "a.json")
    assert [m for m, _ in a.istekler] == ["GET", "POST", "POST"]          # deneme_sayisi=2


def test_robots_istegi_de_bekleme_kuralina_uyar(esleme, tmp_path, monkeypatch):
    """robots.txt ile ilk API isteği arasında >= bekleme_sn: sahte saat ve uykuyla ölçülür."""
    saat = [1000.0]
    uykular = []
    monkeypatch.setattr(market.time, "monotonic", lambda: saat[0])

    def uyku(s):
        uykular.append(s)
        saat[0] += s
    monkeypatch.setattr(market.time, "sleep", uyku)
    zamanlar = []

    def urlopen(req, timeout=None):
        zamanlar.append(saat[0])
        return _SahteYanit("" if req.full_url.endswith("robots.txt") else "{}")
    monkeypatch.setattr(market.urllib.request, "urlopen", urlopen)
    api = _api(esleme)
    ist = market.Istemci(api, tmp_path)
    ist._son = saat[0] - 100                                              # önceki istek çok eskide
    ist.post("search", {}, "a.json")
    assert len(zamanlar) == 2 and zamanlar[1] - zamanlar[0] >= float(api["bekleme_sn"]) - 1e-9
    assert float(api["bekleme_sn"]) >= 1.0


def test_wikidata_yasakli_ise_istek_gitmez(esleme, tmp_path, ag, monkeypatch):
    monkeypatch.setattr(market, "WIKIDATA_HAM_YOLU", tmp_path / "ham.json")
    monkeypatch.setattr(market, "IL_MERKEZ_YOLU", tmp_path / "il.csv")
    a = ag({"https://query.wikidata.org/robots.txt": _SahteYanit("User-agent: *\nDisallow: /sparql\n")})
    with pytest.raises(market.RobotsYasagiHatasi):
        market.il_merkez_olustur(yenile=True)
    assert a.istekler == [("GET", "https://query.wikidata.org/robots.txt")]
    assert not (tmp_path / "ham.json").exists() and not (tmp_path / "il.csv").exists()


def test_wikidata_izinli_ise_genel_ua_ile_istek_gider(esleme, tmp_path, monkeypatch):
    monkeypatch.setattr(market, "WIKIDATA_HAM_YOLU", tmp_path / "ham.json")
    monkeypatch.setattr(market, "IL_MERKEZ_YOLU", tmp_path / "il.csv")
    monkeypatch.setattr(market.time, "sleep", lambda s: None)
    gorulen = []

    def urlopen(req, timeout=None):
        gorulen.append((req.full_url, req.get_header("User-agent")))
        if req.full_url.endswith("robots.txt"):
            return _SahteYanit("User-agent: *\nDisallow: /bigdata/ldf\n")
        return _SahteYanit('{"results": {"bindings": []}}')
    monkeypatch.setattr(market.urllib.request, "urlopen", urlopen)
    monkeypatch.setattr(market, "il_merkez_tablosu", lambda b: pd.DataFrame(columns=market.IL_MERKEZ_SUTUNLARI))
    market.il_merkez_olustur(yenile=True)
    assert [u for u, _ in gorulen][0].endswith("/robots.txt") and "/sparql?" in gorulen[1][0]
    assert all(ua == esleme["api"]["kullanici_araci"] for _, ua in gorulen)   # genel UA, proje adı yok


def test_wikidata_429_durur(tmp_path, ag, monkeypatch):
    monkeypatch.setattr(market, "WIKIDATA_HAM_YOLU", tmp_path / "ham.json")
    monkeypatch.setattr(market, "IL_MERKEZ_YOLU", tmp_path / "il.csv")
    ag({"https://query.wikidata.org/robots.txt": 404})
    # sparql adresi sahte ağda tanımsız -> AssertionError yerine 429 için ayrı yanıt:
    url = market.WIKIDATA_URL + "?" + market.urllib.parse.urlencode({"query": market.WIKIDATA_SORGU})
    a = ag({"https://query.wikidata.org/robots.txt": 404, url: 429})
    with pytest.raises(market.EngellendiHatasi, match="429"):
        market.il_merkez_olustur(yenile=True)
    assert [m for m, _ in a.istekler] == ["GET", "GET"]
