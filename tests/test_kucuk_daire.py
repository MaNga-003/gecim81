"""Küçük daire kira primi: karar kuralı, config bağlaması ve 'yok' iken eski çıktının bayt bayt korunması.

Kural belgesi: docs/KUCUK_DAIRE_KIRA.md. Gerçek fiyat dosyası (data/gida_fiyat.csv) yoksa yapısal testler SAHTE
fiyatlarla çalışır (hiçbir sonuca girmez); eski çıktıyla bayt karşılaştırması gerçek fiyat ister ve yoksa atlanır.
"""
import copy
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from gecim81 import hesapla, kucuk_daire as kd, sepet  # noqa: E402

ONCEKI = KOK / "cikti" / "kucuk_daire_oncesi_maas.csv"
GERCEK_FIYAT_VAR = sepet.EK_FIYAT_YOLU.exists()

# prim ile değişmesi gereken sütunlar: kira ve ondan türeyenler
TUREYEN = {"kira", "ara_toplam", "beklenmedik", "net_aylik", "net_alt90", "net_ust90", "brut_aylik", "brut_alt90",
           "brut_ust90", "isveren_maliyeti", "kira_payi"}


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


def _cfg(yontem="yok", **blok):
    c = sepet.yukle_config()
    c["konut"]["kucuk_daire_primi"] = {"yontem": yontem, **blok}
    return c


def _ulusal(oran, alt=None, ust=None):
    return _cfg("ulusal", ulusal={"oran": oran, "alt": oran if alt is None else alt, "ust": oran if ust is None else ust})


@pytest.fixture(scope="module")
def taban(kira, fiyatlar):
    return hesapla.hesapla(kira, fiyatlar=fiyatlar, cfg=_cfg("yok"))


# --------------------------------------------------------------------------------------------
# 'yok' eski çıktıyı birebir verir
# --------------------------------------------------------------------------------------------
def test_repo_config_kullanici_karari_temkinli_prim(kira, fiyatlar, taban):
    """Kullanıcı kararı 2026-12-20: B seçeneği, ulusal prim 1,10 (alt 1,0, üst 1,456)."""
    b = sepet.yukle_config()["konut"]["kucuk_daire_primi"]
    assert b["yontem"] == "ulusal" and b.get("kullanici_karari")
    assert (b["ulusal"]["oran"], b["ulusal"]["alt"], b["ulusal"]["ust"]) == (1.10, 1.0, 1.456)
    varsayilan, _ = hesapla.hesapla(kira, fiyatlar=fiyatlar)
    beklenen, _ = hesapla.hesapla(kira, fiyatlar=fiyatlar, cfg=_ulusal(1.10, 1.0, 1.456))
    pd.testing.assert_frame_equal(varsayilan, beklenen, check_exact=True)


def test_anahtar_hic_yoksa_da_yok_sayilir(kira, fiyatlar, taban):
    c = sepet.yukle_config()
    del c["konut"]["kucuk_daire_primi"]
    sonuc, _ = hesapla.hesapla(kira, fiyatlar=fiyatlar, cfg=c)
    pd.testing.assert_frame_equal(sonuc, taban[0], check_exact=True)


@pytest.mark.skipif(not (ONCEKI.exists() and GERCEK_FIYAT_VAR), reason="kucuk_daire_oncesi_maas.csv ya da gerçek fiyat yok")
def test_yok_eski_ciktiyi_bayt_bayt_verir():
    """cikti/kucuk_daire_oncesi_maas.csv küçük daire priminden ÖNCEKİ anlık görüntüdür.

    Girdi verileri (fiyat, kira, TÜFE) güncellenirse bu anlık görüntü bilinçli olarak yenilenmelidir.
    """
    kira, _ = hesapla.kira_oku()
    sonuc, _ = hesapla.hesapla(kira, cfg=_cfg("yok"))
    yeni = hesapla.csv_tablosu(sonuc).to_csv(index=False, encoding="utf-8", lineterminator="\n")
    assert yeni == ONCEKI.read_bytes().decode("utf-8").replace("\r\n", "\n")


# --------------------------------------------------------------------------------------------
# Prim uygulanınca: yalnızca kira ve türevleri değişir; prim >= 1 ise kira artar
# --------------------------------------------------------------------------------------------
def test_yalniz_kira_ve_turevleri_degisir(kira, fiyatlar, taban):
    s0, d0 = taban
    s1, d1 = hesapla.hesapla(kira, fiyatlar=fiyatlar, cfg=_ulusal(1.2))
    degisen = {c for c in s0.columns if not s0[c].equals(s1[c])}
    assert "kira" in degisen
    assert degisen <= TUREYEN, degisen - TUREYEN
    # uzun döküm: kira dışındaki her satır bire bir aynı
    pd.testing.assert_frame_equal(d0[d0["kalem"] != "kira"].reset_index(drop=True),
                                  d1[d1["kalem"] != "kira"].reset_index(drop=True), check_exact=True)


@pytest.mark.parametrize("p", [1.0, 1.1, 1.3, 1.9])
def test_prim_1_ve_ustu_kirayi_artirir(kira, fiyatlar, taban, p):
    s0 = taban[0]
    s1, _ = hesapla.hesapla(kira, fiyatlar=fiyatlar, cfg=_ulusal(p))
    assert (s1["kira"] >= s0["kira"]).all()
    if p > 1.0:
        assert (s1["kira"] > s0["kira"]).all()
        assert (s1["net_aylik"] > s0["net_aylik"]).all() and (s1["brut_aylik"] > s0["brut_aylik"]).all()
    np.testing.assert_allclose(s1["kira"] / s0["kira"], p, rtol=1e-12)
    # net farkı = kira farkı x beklenmedik gider çarpanı (1,05)
    np.testing.assert_allclose(s1["net_aylik"] - s0["net_aylik"], (s1["kira"] - s0["kira"]) * 1.05, rtol=1e-9, atol=1e-6)


def test_kira_araligi_prim_belirsizligiyle_genisler(kira, fiyatlar, taban):
    """Gözlenen 74 ilde kira aralığı sıfır genişliktedir: aralık yalnızca primin uçlarından gelir."""
    s0 = taban[0]
    s1, _ = hesapla.hesapla(kira, fiyatlar=fiyatlar, cfg=_ulusal(1.2, 1.1, 1.3))
    gozlenen = s1["kira_kaynagi"] == "TCMB"
    assert gozlenen.sum() == 74
    ust_ref, _ = hesapla.hesapla(kira, fiyatlar=fiyatlar, cfg=_ulusal(1.3))
    alt_ref, _ = hesapla.hesapla(kira, fiyatlar=fiyatlar, cfg=_ulusal(1.1))
    np.testing.assert_allclose(s1.loc[gozlenen, "net_ust90"], ust_ref.loc[gozlenen, "net_aylik"], rtol=1e-12)
    np.testing.assert_allclose(s1.loc[gozlenen, "net_alt90"], alt_ref.loc[gozlenen, "net_aylik"], rtol=1e-12)
    assert (s1["net_alt90"] <= s1["net_aylik"]).all() and (s1["net_aylik"] <= s1["net_ust90"]).all()
    assert (s1["brut_alt90"] <= s1["brut_aylik"]).all() and (s1["brut_aylik"] <= s1["brut_ust90"]).all()
    # model tahminli 7 ilde aralık hem kira hem prim belirsizliğini taşır: primsiz aralıktan geniştir
    model = s1["kira_kaynagi"] != "TCMB"
    assert ((s1.loc[model, "net_ust90"] - s1.loc[model, "net_alt90"])
            > (s0.loc[model, "net_ust90"] - s0.loc[model, "net_alt90"])).all()


def test_bolge_yontemi_bolge_basina_ve_eksik_bolgede_hata(kira, fiyatlar, taban):
    s0 = taban[0]
    bolgeler = sorted(s0["ibbs2"].unique())
    oranlar = {b: {"oran": 1.0 + 0.01 * i, "alt": 1.0, "ust": 1.5} for i, b in enumerate(bolgeler)}
    s1, _ = hesapla.hesapla(kira, fiyatlar=fiyatlar, cfg=_cfg("bolge", bolge={"oranlar": oranlar}))
    beklenen = s1["ibbs2"].map(lambda b: oranlar[b]["oran"])
    np.testing.assert_allclose(s1["kira"] / s0["kira"], beklenen, rtol=1e-12)
    eksik = {b: v for b, v in oranlar.items() if b != bolgeler[0]}
    with pytest.raises(sepet.SepetHatasi, match="bölgesi yok"):
        hesapla.hesapla(kira, fiyatlar=fiyatlar, cfg=_cfg("bolge", bolge={"oranlar": eksik}))


@pytest.mark.parametrize("blok", [
    {"oran": 1.2, "alt": 1.3, "ust": 1.4},          # alt > oran
    {"oran": 1.2, "alt": 1.1, "ust": 1.1},          # ust < oran
    {"oran": 0.0, "alt": 0.0, "ust": 0.0},          # sıfır
    {"oran": float("nan"), "alt": 1.0, "ust": 1.0},
    {"oran": 1.2},                                   # eksik uç
])
def test_gecersiz_prim_blogu_hata(kira, fiyatlar, blok):
    with pytest.raises(sepet.SepetHatasi):
        hesapla.hesapla(kira, fiyatlar=fiyatlar, cfg=_cfg("ulusal", ulusal=blok))


def test_gecersiz_yontem_hata(kira, fiyatlar):
    with pytest.raises(sepet.SepetHatasi, match="yontem"):
        hesapla.hesapla(kira, fiyatlar=fiyatlar, cfg=_cfg("rastgele"))


def test_eski_kucuk_konut_duzeltmesi_1_kaldi_cift_uygulama_yok():
    """Prim yalnızca yeni anahtardan girer; eski düzeltme çarpanı 1,0 kalmalı (çifte sayım olmasın)."""
    assert sepet.yukle_config()["konut"]["kira"]["kucuk_konut_duzeltmesi"] == 1.0


# --------------------------------------------------------------------------------------------
# Karar kuralı
# --------------------------------------------------------------------------------------------
def _prim_satiri(kaynak, donem, oran, alt, ust, n=np.nan, yontem="ilan", guven="dusuk", kapsam="50 m2 eşdeğeri / tüm konutlar"):
    return {"kaynak": kaynak, "kapsam": kapsam, "il": "Türkiye", "donem": donem, "oran": oran, "n": n, "yontem": yontem,
            "url": "x", "erisim_tarihi": "2026-12-20", "oran_alt": alt, "oran_ust": ust, "guvenilirlik": guven, "aciklama": ""}


def _kontrol(n_il, oran=1.05):
    return pd.DataFrame({"il": [f"il{i}" for i in range(n_il)], "endeksa_tcmb_orani": [oran] * n_il})


def _iki_kaynak(donem_a="2025-4Ç", donem_b="2025-2Ç", n_b=3000, yontem_b="anket (sözleşme kirası)"):
    return pd.DataFrame([
        _prim_satiri("Endeksa + X (rapor)", donem_a, 1.30, 1.20, 1.40),
        _prim_satiri("Yayar ve Bursal (2019)", donem_b, 1.50, 1.40, 1.60, n=n_b, yontem=yontem_b),
    ])


def _iki_kontrol(n=12, oran=1.05):
    return {"endeksa_ilan": _kontrol(n, oran), "hbs_anket": _kontrol(n, oran)}


def test_kural_kosullar_saglaninca_uygulanir_ve_oran_en_kucuk_nokta():
    """İki bağımsız kaynak da Ö1-Ö3'ü sağlar, biri n >= 500: karar 'uygula'; nokta oran en küçük, aralık en geniş zarf."""
    k = kd.karar_ver(_iki_kaynak(), _iki_kontrol())
    assert k["kaynaklar"]["kullanilabilir"].all()
    assert all(k["kosullar"].values())
    assert k["uygula"]
    assert k["oran"] == {"oran": 1.30, "alt": 1.20, "ust": 1.60}


def test_kural_taban_kontrolu_yalniz_bir_kaynakta_varsa_uygulanmaz():
    """İkinci kaynakta TCMB taban kontrolü yok: yalnız bir kullanılabilir kaynak kalır (Ö4)."""
    k = kd.karar_ver(_iki_kaynak(), {"endeksa_ilan": _kontrol(12)})
    kay = k["kaynaklar"].set_index("kaynak_grubu")
    assert kay.loc["endeksa_ilan", "kullanilabilir"] and not kay.loc["hbs_anket", "kullanilabilir"]
    assert not k["uygula"] and k["oran"] is None


def test_kural_veri_turu_yoksa_uygulanmaz():
    """İki kullanılabilir kaynak ama ikisinde de örneklem büyüklüğü ve sözleşme/değerleme yok (Ö5)."""
    prim = _iki_kaynak(n_b=np.nan, yontem_b="ilan")
    k = kd.karar_ver(prim, _iki_kontrol())
    assert k["kaynaklar"]["kullanilabilir"].all()
    assert k["kosullar"]["O4_iki_bagimsiz_kullanilabilir_kaynak"] and not k["kosullar"]["O5_veri_turu"]
    assert not k["uygula"]


def test_kural_sozlesme_degerleme_ifadesi_n_olmadan_da_veri_turunu_saglar():
    prim = _iki_kaynak(n_b=np.nan, yontem_b="değerleme raporu ortancası")
    assert kd.karar_ver(prim, _iki_kontrol())["uygula"]


@pytest.mark.parametrize("ad,degisim", [
    ("Ö1 alt uç 1 altında", dict(alt=0.95)),
    ("Ö2 eski dönem", dict(donem="2019-4Ç")),
])
def test_kural_tek_kosul_bozulunca_kaynak_kullanilamaz(ad, degisim):
    satir = _prim_satiri("Endeksa + X", degisim.get("donem", "2025-4Ç"), 1.3, degisim.get("alt", 1.2), 1.4)
    kay = kd.kaynak_degerlendir(pd.DataFrame([satir]), _kontrol(12)).iloc[0]
    assert not kay["kullanilabilir"], ad


@pytest.mark.parametrize("kontrol", [_kontrol(9), _kontrol(12, 1.30), _kontrol(12, 0.70), _kontrol(12, 1.2)])
def test_kural_taban_kontrolu_yetersizse_kaynak_kullanilamaz(kontrol):
    """9 il (az), oran 1,30 ve 0,70 (aralık dışı), 1,2 (aralık içi ama ortanca 1 +- 0,15 dışı)."""
    kay = kd.kaynak_degerlendir(pd.DataFrame([_prim_satiri("Endeksa + X", "2025-4Ç", 1.3, 1.2, 1.4)]), kontrol).iloc[0]
    assert not kay["O3_taban_olculmus"] and not kay["kullanilabilir"]


def test_kural_dogrulanamayan_beyan_kaynak_sayilmaz():
    prim = pd.concat([_iki_kaynak(), pd.DataFrame([_prim_satiri(
        "Hürriyet (uzman beyanı)", "bilinmiyor", 1.8, np.nan, np.nan, guven="dogrulanamadi", kapsam="1+1 / tüm konutlar")])],
        ignore_index=True)
    kay = kd.kaynak_degerlendir(prim, _kontrol(12))
    assert set(kay["kaynak_grubu"]) == {"endeksa_ilan", "hbs_anket"}


def test_kural_ayni_kaynagin_donemleri_tek_kaynak_sayilir():
    prim = pd.DataFrame([_prim_satiri("Endeksa + X (rapor PDF)", "2025-3Ç", 1.30, 1.20, 1.40),
                         _prim_satiri("Endeksa + X (haber aktarımı)", "2025-4Ç", 1.35, 1.25, 1.45)])
    kay = kd.kaynak_degerlendir(prim, _kontrol(12))
    assert len(kay) == 1
    k = kd.karar_ver(prim, _kontrol(12))
    assert not k["uygula"]            # tek bağımsız kaynak yetmez (Ö4)


def test_kural_orneklem_bilinmeyen_ilan_tek_basina_veri_turu_saglamaz():
    kay = kd.kaynak_degerlendir(pd.DataFrame([_prim_satiri("Endeksa + X", "2025-4Ç", 1.3, 1.2, 1.4)]), _kontrol(12)).iloc[0]
    assert not kay["veri_turu_yeterli"]
    kay2 = kd.kaynak_degerlendir(pd.DataFrame([_prim_satiri("Endeksa + X", "2025-4Ç", 1.3, 1.2, 1.4, n=1200)]), _kontrol(12)).iloc[0]
    assert kay2["veri_turu_yeterli"]
    kay3 = kd.kaynak_degerlendir(pd.DataFrame([_prim_satiri("Endeksa + X", "2025-4Ç", 1.3, 1.2, 1.4, n=200)]), _kontrol(12)).iloc[0]
    assert not kay3["veri_turu_yeterli"]


@pytest.mark.parametrize("donem,ay", [("2019-4Ç", 2019 * 12 + 12), ("2026-3Ç", 2026 * 12 + 9), ("2017", 2017 * 12 + 12),
                                      ("bilinmiyor (haberde 'son bir yıl')", None)])
def test_donem_ayi(donem, ay):
    assert kd.donem_ayi(donem) == ay


# --------------------------------------------------------------------------------------------
# Gerçek veriyle karar ve config tutarlılığı
# --------------------------------------------------------------------------------------------
def test_gercek_veride_karar_ve_config_tutarli():
    k = kd.karar_ver()
    yontem = sepet.yukle_config()["konut"]["kucuk_daire_primi"]["yontem"]
    blok = sepet.yukle_config()["konut"]["kucuk_daire_primi"]
    if k["uygula"]:
        assert yontem != "yok", "karar 'uygula' ama config 'yok'"
    else:
        # Kanıt kuralı 'uygulanmaz' iken prim yalnızca kayıtlı bir kullanıcı kararıyla uygulanabilir
        assert yontem == "yok" or blok.get("kullanici_karari"), "karar 'uygulanmaz' ama config prim uyguluyor"


def test_gercek_veride_kaynaklar_ve_taban_kontrolu():
    k = kd.karar_ver()
    kay = k["kaynaklar"].set_index("kaynak_grubu")
    assert set(kay.index) == {"endeksa_ilan", "hbs_anket"}      # Hürriyet beyanı doğrulanamadı: kaynak sayılmadı
    assert kay["O1_alt_uc_1_ustu"].all()                         # iki kaynak da aynı yönde (prim > 1)
    assert kay["oran"].min() > 1.0
    assert kay.loc["endeksa_ilan", "n_il_taban_kontrol"] == 4 < kd.MIN_KONTROL_IL
    assert kay.loc["hbs_anket", "n_il_taban_kontrol"] == 0
    assert not kay["O3_taban_olculmus"].any()
    assert not k["uygula"]


def test_gercek_veride_karar_guncellik_kosulu_olmadan_da_ayni(monkeypatch):
    """Ö2 (güncellik) kaldırılsa bile karar değişmez: iki kaynak da Ö3'te (TCMB tabanı ölçülmemiş) kalır."""
    monkeypatch.setattr(kd, "EN_COK_AY", 10 ** 6)
    k = kd.karar_ver()
    assert k["kaynaklar"]["O2_guncel"].all()
    assert not k["kaynaklar"]["O3_taban_olculmus"].any()
    assert not k["uygula"]


def test_gercek_veride_yalniz_yon_ve_veri_turu_olsaydi_prim_uygulanirdi():
    """Denetim bulgusu (docs/KUCUK_DAIRE_KIRA.md 5.6): karar Ö3'e bağlıdır; 'prim yok' = örtük 1,0 ve iki kaynağın
    aralığının dışındadır. Yalnız Ö1 ve Ö5 olsaydı iki kaynak da kullanılabilir olur, nokta oran 1,456 çıkardı."""
    k = kd.karar_ver()["kaynaklar"].set_index("kaynak_grubu")
    assert (k["O1_alt_uc_1_ustu"]).all() and k["veri_turu_yeterli"].any()
    assert k.loc["endeksa_ilan", "oran_alt"] == pytest.approx(1.3473, abs=1e-4)
    assert k.loc["hbs_anket", "oran_alt"] == pytest.approx(1.8273, abs=1e-4)
    assert (k["oran_alt"] > 1.0).all()                           # 1,0 (prim yok) iki aralığın da dışında
    assert k["oran"].min() == pytest.approx(1.4558, abs=1e-4)
    # karar Ö3'ten başka bir koşula bağlı değil: Ö2 ve Ö3 birlikte kalkınca (kaynak düzeyinde) iki kaynak kullanılabilir
    assert not k["O3_taban_olculmus"].any()
    assert (k["O1_alt_uc_1_ustu"] & ~k["O3_taban_olculmus"]).all()


def test_kural_zamanlamasi_dogru_ifade_edilir():
    """Kural kanıt toplandıktan sonra yazıldı: belge ve kod 'sonuçtan önce yazıldı' (ön-kayıt) iddiasında bulunmaz."""
    belge = (KOK / "docs" / "KUCUK_DAIRE_KIRA.md").read_text(encoding="utf-8")
    assert "KANIT TOPLANDIKTAN sonra" in belge
    assert "bağımsız bir ön-kayıt DEĞİLDİR" in belge
    assert "### 5.6" in belge
    for yol in ("docs/KUCUK_DAIRE_KIRA.md", "docs/SEPET_YONTEMI.md", "gecim81/kucuk_daire.py", "config/sepet.yaml"):
        s = (KOK / yol).read_text(encoding="utf-8")
        assert "sonuçtan önce yazıldı" not in s, yol
        assert "sonuçlar hesaplanmadan önce yazıldı" not in s, yol


def test_karar_dis_maas_rakamina_bakmaz():
    """Karar modülü Türk-İş/asgari ücret/SGK dosyalarını ya da modülünü içe aktarmaz, açmaz."""
    kod = (KOK / "gecim81" / "kucuk_daire.py").read_text(encoding="utf-8")
    satirlar = [s for s in kod.splitlines() if s.strip().startswith(("import ", "from "))]
    assert not any("karsilastir" in s for s in satirlar), satirlar
    assert "karsilastirma.yaml" not in kod and "config/karsilastirma" not in kod


def test_karar_tablosu_yazilir_ve_tutarli(tmp_path):
    k = kd.karar_ver()
    t = kd.karar_tablosu(k)
    assert set(t["duzey"]) == {"kaynak", "kume", "karar"}
    assert t.loc[t["olcut"] == "prim_uygulanir", "deger"].iloc[0] == k["uygula"]
    yol = tmp_path / "karar.csv"
    t.to_csv(yol, index=False)
    assert len(pd.read_csv(yol)) == len(t)


# --------------------------------------------------------------------------------------------
# Duyarlılık ve etki
# --------------------------------------------------------------------------------------------
def test_duyarlilik_dogrusal_ve_taban_ayni(kira, fiyatlar, taban):
    d = kd.duyarlilik(kira, fiyatlar, kaynak_oranlari=kd.karar_ver()["kaynaklar"])
    s = taban[0].set_index("plaka")
    t = d.set_index("kod")
    assert t.loc["taban", "ankara_net"] == pytest.approx(s.loc[kd.ANKARA, "net_aylik"], rel=1e-12)
    assert t.loc["taban", "ulusal_ortanca_net"] == pytest.approx(s["net_aylik"].median(), rel=1e-12)
    for p, kod in ((1.10, "prim_1_1"), (1.20, "prim_1_2"), (1.30, "prim_1_3")):
        # Ankara'da net farkı = (p - 1) x taban kira x 1,05 (başka kalem değişmez)
        beklenen = (p - 1.0) * s.loc[kd.ANKARA, "kira"] * 1.05
        assert t.loc[kod, "ankara_net_fark_tl"] == pytest.approx(beklenen, rel=1e-9)
        assert t.loc[kod, "ankara_net"] > t.loc["taban", "ankara_net"]
    assert t["ankara_net_fark_tl"].loc[["prim_1_1", "prim_1_2", "prim_1_3"]].is_monotonic_increasing
    assert (d["ortanca_net_fark_tl"] >= 0).all()


def test_etki_tablosu_sifir_fark_yok_ve_pozitif_prim(kira, fiyatlar, taban, tmp_path):
    eski = tmp_path / "eski.csv"
    yeni_yok = tmp_path / "yeni_yok.csv"
    yeni_prim = tmp_path / "yeni_prim.csv"
    hesapla.csv_tablosu(taban[0]).to_csv(eski, index=False, encoding="utf-8")
    hesapla.csv_tablosu(taban[0]).to_csv(yeni_yok, index=False, encoding="utf-8")
    hesapla.csv_tablosu(hesapla.hesapla(kira, fiyatlar=fiyatlar, cfg=_ulusal(1.25))[0]).to_csv(yeni_prim, index=False, encoding="utf-8")
    e0 = kd.etki_tablosu(eski, yeni_yok)
    assert len(e0) == 81 and (e0[["kira_fark", "net_fark", "brut_fark"]] == 0).all().all()
    e1 = kd.etki_tablosu(eski, yeni_prim)
    assert (e1["kira_fark"] > 0).all() and (e1["net_fark"] > 0).all() and (e1["brut_fark"] > 0).all()
    np.testing.assert_allclose(e1["kira_fark_pct"], 25.0, rtol=1e-9)
    assert {"il", "kira_eski", "kira_yeni", "net_eski", "net_yeni", "brut_eski", "brut_yeni"} <= set(e1.columns)


@pytest.mark.skipif(not (ONCEKI.exists() and (KOK / "cikti" / "kucuk_daire_etkisi.csv").exists()), reason="etki çıktısı yok")
def test_etki_ciktisi_config_ile_tutarli():
    e = pd.read_csv(KOK / "cikti" / "kucuk_daire_etkisi.csv")
    assert len(e) == 81
    if sepet.yukle_config()["konut"]["kucuk_daire_primi"]["yontem"] == "yok":
        assert (e[["kira_fark", "net_fark", "brut_fark"]].abs().max() == 0).all()
