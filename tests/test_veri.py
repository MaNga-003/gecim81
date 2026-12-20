"""gecim81.anahtar ve gecim81.veri testleri.

Her kontrol ölçülebilir bir sayıya bağlıdır: satır sayısı, plaka kümesi, bilinen ham değer, toplamların 100'e
ya da hane sayısına yakınlığı, iki bağımsız kaynağın birbirini doğrulaması.
Bilinen değerler ham dosyadan bu testi yazarken okunmuştur (kaynak notu her testin yanında).
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from gecim81 import anahtar as ak  # noqa: E402
from gecim81 import veri  # noqa: E402

PLAKALAR = set(range(1, 82))


@pytest.fixture(scope="module")
def anh():
    return ak.anahtar()


# =========================================================================================
# Anahtar tablosu
# =========================================================================================
class TestAnahtar:
    def test_81_benzersiz_plaka(self, anh):
        assert len(anh) == 81
        assert set(anh["plaka"]) == PLAKALAR
        assert anh["plaka"].is_unique

    def test_sutunlar_benzersiz_ve_dolu(self, anh):
        for sutun in ("il", "ascii_ad", "ibbs3_kodu", "tcmb_kira_seri", "tcmb_satis_seri"):
            assert anh[sutun].is_unique, sutun
        assert not anh.isna().any().any()
        assert not (anh == "").any().any()

    def test_bolge_sayilari(self, anh):
        # TÜİK İBBS: 12 Düzey-1, 26 Düzey-2, 81 Düzey-3
        assert anh["ibbs1_kodu"].nunique() == 12
        assert anh["ibbs2_kodu"].nunique() == 26
        assert anh["ibbs3_kodu"].nunique() == 81

    def test_ibbs_kodlari_tutarli(self, anh):
        assert (anh["ibbs3_kodu"].str[:4] == anh["ibbs2_kodu"]).all()
        assert (anh["ibbs2_kodu"].str[:3] == anh["ibbs1_kodu"]).all()

    def test_bilinen_iller(self, anh):
        a = anh.set_index("plaka")
        assert a.loc[34, "il"] == "İstanbul" and a.loc[34, "ibbs2_kodu"] == "TR10"
        assert a.loc[34, "ibbs3_kodu"] == "TR100"
        assert a.loc[6, "il"] == "Ankara" and a.loc[6, "ibbs2_kodu"] == "TR51"
        assert a.loc[35, "ibbs2_kodu"] == "TR31"
        assert a.loc[47, "il"] == "Mardin" and a.loc[47, "ibbs2_kodu"] == "TRC3"
        assert a.loc[63, "ascii_ad"] == "Sanliurfa"
        assert a.loc[46, "ibbs2_kodu"] == "TR63"

    def test_tcmb_seri_adi_kisaltmalari_cozulur(self, anh):
        a = anh.set_index("plaka")
        assert a.loc[27, "tcmb_kira_seri"] == "TP_BK_GAZIANTEP"
        assert a.loc[27, "tcmb_satis_seri"] == "TP_BIRIMFIYAT_ANTEP"
        assert a.loc[63, "tcmb_satis_seri"] == "TP_BIRIMFIYAT_URFA"
        assert a.loc[46, "tcmb_satis_seri"] == "TP_BIRIMFIYAT_MARAS"
        assert a.loc[3, "tcmb_satis_seri"] == "TP_BIRIMFIYAT_AFYON"
        assert a.loc[3, "tcmb_kira_seri"] == "TP_BK_AFYONKARAHISAR"
        assert a.loc[34, "tcmb_satis_seri"] == "TP_BIRIMFIYAT_IST"
        assert a.loc[6, "tcmb_satis_seri"] == "TP_BIRIMFIYAT_ANK"
        assert a.loc[35, "tcmb_satis_seri"] == "TP_BIRIMFIYAT_IZM"

    def test_tcmb_serileri_ham_json_ile_ayni_kume(self, anh):
        """Anahtardaki seri adları, ham JSON'daki il serilerinin tam kümesidir (artan/eksik yok)."""
        for dosya, sutun, onek in ((ak.TCMB_KIRA_DOSYASI, "tcmb_kira_seri", "TP_BK_"),
                                   (ak.TCMB_SATIS_DOSYASI, "tcmb_satis_seri", "TP_BIRIMFIYAT_")):
            with open(dosya, encoding="utf-8") as f:
                seriler = {k for k in json.load(f)["seriesNames"] if k != onek + "TR"}
            assert seriler == set(anh[sutun])

    def test_bsgp_parantezi_ibbs2_ile_celismez(self, anh):
        """İkinci bağımsız kaynak: BSGP bölge adlarındaki iller anahtarla aynı bölgede."""
        bsgp = ak.bsgp_bolge_il_adlari()
        assert len(bsgp) == 26
        sozluk = {ak.ad_anahtari(il): k2 for il, k2 in zip(anh["il"], anh["ibbs2_kodu"])}
        n = 0
        for kod, adlar in bsgp.items():
            for ad in adlar:
                assert sozluk[ad] == kod, (ad, kod)
                n += 1
        assert n == 81

    def test_ibbs2_bolgeleri_plaka_listesi(self):
        b = ak.ibbs2_il_plakalari()
        assert sorted(b["TR63"]) == [31, 46, 80]  # Hatay, K.Maraş, Osmaniye
        assert b["TR10"] == [34]
        assert sum(len(v) for v in b.values()) == 81

    def test_plaka_bul_turkce_ascii_buyuk_kucuk(self):
        assert ak.plaka_bul("Şanlıurfa") == 63
        assert ak.plaka_bul("SANLIURFA") == 63
        assert ak.plaka_bul("Iğdır") == 76
        assert ak.plaka_bul("igdir") == 76
        assert ak.plaka_bul("İstanbul") == 34
        assert ak.il_adi(34) == "İstanbul"

    def test_eslesmeyen_ad_acik_hata(self):
        with pytest.raises(ak.AnahtarHatasi):
            ak.plaka_bul("Atlantis")
        with pytest.raises(ak.AnahtarHatasi):
            ak.plakaya_esle(["Adana", "Atlantis", "Mars"])
        with pytest.raises(ak.AnahtarHatasi):
            ak.il_adi(82)

    def test_bilinmeyen_tcmb_serisi_acik_hata(self, tmp_path):
        """TCMB JSON'unda anahtar tablosunda eşleşmeyen il adı varsa hata verilir."""
        sahte = tmp_path / "sahte.json"
        sahte.write_text(json.dumps({"seriesNames": {
            "TP_BK_TR": "Türkiye Konut Birim Kiraları",
            "TP_BK_ATLANTIS": "Atlantis Konut Birim Kiraları",
        }}), encoding="utf-8")
        # önce kendi başına eşleştirme: bilinmeyen ad sözlükte kalır, kurulum aşamasında il bulunamaz
        sonuc = ak._tcmb_seri_il(sahte, "TP_BK_")
        assert ak.ad_anahtari("Atlantis") in sonuc
        assert ak.ad_anahtari("Atlantis") not in {ak.ad_anahtari(i) for i in ak.anahtar()["il"]}
        with pytest.raises(ak.AnahtarHatasi):
            ak._tcmb_seri_il(sahte, "TP_BIRIMFIYAT_")  # yanlış önek

    def test_anahtar_kopya_doner(self):
        a = ak.anahtar()
        a.loc[0, "il"] = "BOZULDU"
        assert ak.anahtar().loc[0, "il"] == "Adana"


# =========================================================================================
# TCMB kira ve satış
# =========================================================================================
class TestTcmb:
    def test_kira_2026_3c_74_il(self):
        k = veri.oku_tcmb_kira("2026-3Ç")
        assert len(k) == 74
        assert k["plaka"].is_unique
        assert set(k["plaka"]) <= PLAKALAR

    def test_kira_istanbul_475_23(self):
        k = veri.oku_tcmb_kira("2026-3Ç").set_index("plaka")
        assert k.loc[34, "kira_m2"] == pytest.approx(475.23)
        assert k.loc[6, "kira_m2"] == pytest.approx(254.07)   # Ankara
        assert k.loc[35, "kira_m2"] == pytest.approx(295.58)  # İzmir
        assert k.loc[1, "kira_m2"] == pytest.approx(215.15)   # Adana

    def test_kira_panel_35_ceyrek(self):
        k = veri.oku_tcmb_kira()
        assert k["ceyrek"].nunique() == 35  # 2018-1Ç ... 2026-3Ç
        assert k["ceyrek"].min() == "2018-1Ç" and k["ceyrek"].max() == "2026-3Ç"
        assert not k.duplicated(["plaka", "ceyrek"]).any()
        assert k["kira_m2"].notna().all() and (k["kira_m2"] > 0).all()
        # çeyrek başına il sayısı kaynak dosyadan: 2018'de 67, 2024 sonrası 74
        sayilar = k.groupby("ceyrek").size()
        assert sayilar["2018-1Ç"] == 67
        assert sayilar["2024-1Ç"] == 74

    def test_kira_ceyrek_biçimleri(self):
        a = veri.oku_tcmb_kira("2026-3Ç")
        b = veri.oku_tcmb_kira("2026-3")
        c = veri.oku_tcmb_kira(["2026-2Ç", "2026-3Ç"])
        assert a.equals(b)
        assert len(c) == 148
        with pytest.raises(veri.VeriHatasi):
            veri.oku_tcmb_kira("2026-9Ç")
        with pytest.raises(veri.VeriHatasi):
            veri.oku_tcmb_kira("2030-1Ç")  # veride yok

    def test_satis_2026_3c(self):
        s = veri.oku_tcmb_satis("2026-3Ç")
        assert len(s) == 76
        assert s.set_index("plaka").loc[34, "satis_m2"] == pytest.approx(90739.7)
        assert s.set_index("plaka").loc[27, "satis_m2"] == pytest.approx(34586.3)  # Gaziantep (seri adı ANTEP)
        assert s.set_index("plaka").loc[63, "satis_m2"] == pytest.approx(27010.4)  # Şanlıurfa (URFA)
        assert s.set_index("plaka").loc[46, "satis_m2"] == pytest.approx(30000.0)  # K.Maraş (MARAS)

    def test_binlik_ayirac_dogru_okunur(self):
        s = veri.oku_tcmb_satis("2018-1Ç").set_index("plaka")
        assert s.loc[34, "satis_m2"] == pytest.approx(5187.1)  # '5,187.10'

    def test_turkiye_serisi_ilden_ayri(self):
        t = veri.oku_tcmb_kira_turkiye().set_index("ceyrek")
        assert t.loc["2026-3Ç", "kira_m2"] == pytest.approx(275.23)
        assert len(t) == 35
        assert len(veri.oku_tcmb_satis_turkiye()) == 35

    def test_birlesik_hicbir_il_dusmez(self):
        b = veri.oku_tcmb_birlesik("2026-3Ç")
        assert len(b) == 81
        assert set(b["plaka"]) == PLAKALAR
        assert b["kira_m2"].notna().sum() == 74
        assert b["satis_m2"].notna().sum() == 76

    def test_birlesik_eksikler_beklenen_iller(self, anh):
        b = veri.oku_tcmb_birlesik("2026-3Ç").merge(anh[["plaka", "il"]], on="plaka")
        kira_yok = set(b.loc[b["kira_m2"].isna(), "il"])
        satis_yok = set(b.loc[b["satis_m2"].isna(), "il"])
        assert kira_yok == {"Bingöl", "Gümüşhane", "Hakkari", "Tunceli", "Bayburt", "Şırnak", "Ardahan"}
        assert satis_yok == {"Gümüşhane", "Hakkari", "Tunceli", "Bayburt", "Ardahan"}
        assert satis_yok <= kira_yok
        # hem kira hem satış verisi olmayan il sayısı
        assert (b["kira_m2"].isna() & b["satis_m2"].isna()).sum() == 5

    def test_birlesik_tum_ceyrekler_izgara(self):
        b = veri.oku_tcmb_birlesik(None)
        assert len(b) == 81 * 35
        assert b.groupby("ceyrek")["plaka"].nunique().eq(81).all()
        # birleştirme sonrası dolu hücre sayısı panellerle aynı (kayıp/çoğalma yok)
        assert b["kira_m2"].notna().sum() == len(veri.oku_tcmb_kira())
        assert b["satis_m2"].notna().sum() == len(veri.oku_tcmb_satis())

    def test_kira_satis_orani_makul(self):
        """Aylık kira / m² satış fiyatı: yıllık brüt getiri %2-12 bandında olmalı (okuma hatası yakalar)."""
        b = veri.oku_tcmb_birlesik("2026-3Ç").dropna()
        getiri = b["kira_m2"] * 12 / b["satis_m2"]
        assert 0.02 < getiri.min() and getiri.max() < 0.12, (getiri.min(), getiri.max())


# =========================================================================================
# BSGP
# =========================================================================================
class TestBsgp:
    GRUPLAR = [g for g, _ in veri.BSGP_GRUPLARI]

    def test_grup_2024_26_bolge_14_sutun(self):
        g = veri.oku_bsgp_grup(2024)
        assert g.shape == (26, 14)
        assert g["ibbs2_kodu"].is_unique
        assert list(g.columns[:2]) == ["ibbs2_kodu", "genel"]
        assert len(self.GRUPLAR) == 12
        assert g.isna().sum().sum() == 0

    def test_grup_2024_bilinen_degerler(self):
        g = veri.oku_bsgp_grup(2024).set_index("ibbs2_kodu")
        assert g.loc["TR10", "genel"] == pytest.approx(112.61, abs=1e-6)
        assert g.loc["TR10", "konut"] == pytest.approx(147.285, abs=1e-6)
        assert g.loc["TR10", "gida"] == pytest.approx(105.492, abs=1e-6)
        assert g.loc["TRA2", "konut"] == pytest.approx(73.794, abs=1e-6)
        assert g.loc["TRC3", "genel"] == pytest.approx(91.511, abs=1e-6)

    def test_grup_diger_yillar(self):
        for yil in (2008, 2012, 2017):
            assert veri.oku_bsgp_grup(yil).shape == (26, 14)
        with pytest.raises(veri.VeriHatasi):
            veri.oku_bsgp_grup(2020)

    def test_grup_genel_ile_genel_dosyasi_tutarli(self):
        """Aynı büyüklük iki ayrı dosyada: grup dosyasının 2024 'genel' sütunu = genel dosyasının 2024 sütunu."""
        g = veri.oku_bsgp_grup(2024).set_index("ibbs2_kodu")["genel"]
        n = veri.oku_bsgp_genel()
        n = n[n["yil"] == 2024].set_index("ibbs2_kodu")["genel"]
        assert set(g.index) == set(n.index)
        assert (g - n.reindex(g.index)).abs().max() < 1e-3

    def test_endeks_aralik_makul(self):
        g = veri.oku_bsgp_grup(2024)
        deger = g[["genel"] + self.GRUPLAR].to_numpy()
        assert deger.min() > 50 and deger.max() < 200

    def test_bolgeler_anahtarla_ayni(self, anh):
        assert set(veri.oku_bsgp_grup()["ibbs2_kodu"]) == set(anh["ibbs2_kodu"])

    def test_genel_uzun(self):
        n = veri.oku_bsgp_genel()
        assert len(n) == 26 * 18  # 2008-2025
        assert n["yil"].min() == 2008 and n["yil"].max() == 2025
        assert not n.duplicated(["ibbs2_kodu", "yil"]).any()
        a = n.set_index(["ibbs2_kodu", "yil"])["genel"]
        assert a[("TR10", 2024)] == pytest.approx(112.61, abs=1e-6)
        assert a[("TR10", 2025)] == pytest.approx(111.846349, abs=1e-5)
        assert a[("TRC3", 2025)] == pytest.approx(90.749461, abs=1e-5)
        assert a[("TR10", 2008)] == pytest.approx(114.183983, abs=1e-5)


# =========================================================================================
# HBS
# =========================================================================================
class TestHbs:
    def test_bolge_boyut_ve_toplam_100(self):
        h = veri.oku_hbs_bolge()
        assert len(h) == 26 * 2 * 13
        assert set(h["donem"]) == {"2022-24", "2023-25"}
        assert h["grup"].nunique() == 13
        toplam = h.groupby(["ibbs2_kodu", "donem"])["pay_yuzde"].sum()
        assert len(toplam) == 52
        assert (toplam - 100).abs().max() < 0.1  # yuvarlama sapması
        assert h["pay_yuzde"].notna().all()

    def test_bolge_bilinen_degerler(self):
        h = veri.oku_hbs_bolge().set_index(["ibbs2_kodu", "donem", "grup"])["pay_yuzde"]
        assert h[("TR10", "2023-25", "gida")] == pytest.approx(14.19)
        assert h[("TR10", "2023-25", "konut_kira")] == pytest.approx(29.64)
        assert h[("TRA2", "2023-25", "gida")] == pytest.approx(28.99)
        assert h[("TR63", "2022-24", "gida")] == pytest.approx(29.31)

    def test_bolge_anahtarla_ayni(self, anh):
        assert set(veri.oku_hbs_bolge()["ibbs2_kodu"]) == set(anh["ibbs2_kodu"])

    def test_gelir_dilimi_boyut(self):
        g = veri.oku_hbs_gelir_dilimi()
        assert len(g) == 12 * 2 * 6 * 13
        assert g["ibbs1_kodu"].nunique() == 12
        assert sorted(g["dilim"].unique()) == [0, 1, 2, 3, 4, 5]
        assert not g.duplicated(["ibbs1_kodu", "donem", "dilim", "grup"]).any()

    def test_gelir_dilimi_bolgeler_anahtarla_ayni(self, anh):
        assert set(veri.oku_hbs_gelir_dilimi()["ibbs1_kodu"]) == set(anh["ibbs1_kodu"])

    def test_gelir_dilimi_toplam_100(self):
        g = veri.oku_hbs_gelir_dilimi()
        toplam = g.groupby(["ibbs1_kodu", "donem", "dilim"])["pay_yuzde"].sum()
        assert (toplam - 100).abs().max() < 0.1

    def test_gelir_dilimi_bilinen_degerler(self):
        g = veri.oku_hbs_gelir_dilimi().set_index(["ibbs1_kodu", "donem", "dilim", "grup"])["pay_yuzde"]
        assert g[("TR1", "2023-25", 0, "gida")] == pytest.approx(14.19)
        assert g[("TR1", "2023-25", 1, "gida")] == pytest.approx(21.19)
        assert g[("TR1", "2023-25", 1, "konut_kira")] == pytest.approx(39.54)

    def test_gelir_dilimi_bos_hucreler_yalniz_sigorta_finans(self):
        """Kaynakta '-' olan 6 hücre NaN olur; hepsi sigorta_finans grubundadır (küçük örneklem)."""
        g = veri.oku_hbs_gelir_dilimi()
        bos = g[g["pay_yuzde"].isna()]
        assert len(bos) == 6
        assert set(bos["grup"]) == {"sigorta_finans"}

    def test_gelir_dilimi_ortalama_haneyle_bolge_dosyasi_tutarli(self):
        """İstanbul tek illi: İBBS-1 TR1 'tüm haneler' payı = İBBS-2 TR10 payı (iki ayrı dosya)."""
        a = veri.oku_hbs_gelir_dilimi()
        a = a[(a["ibbs1_kodu"] == "TR1") & (a["dilim"] == 0)].set_index(["donem", "grup"])["pay_yuzde"]
        b = veri.oku_hbs_bolge()
        b = b[b["ibbs2_kodu"] == "TR10"].set_index(["donem", "grup"])["pay_yuzde"]
        assert (a - b.reindex(a.index)).abs().max() < 1e-9

    def test_gelir_dilimi_gida_payi_gelirle_azalir(self):
        """Engel yasası: İBBS-1 bölgelerinin çoğunda gıda payı 1. dilimde 5. dilimden büyük."""
        g = veri.oku_hbs_gelir_dilimi()
        g = g[(g["grup"] == "gida") & (g["donem"] == "2023-25")].pivot(index="ibbs1_kodu", columns="dilim",
                                                                         values="pay_yuzde")
        assert (g[1] > g[5]).all()


# =========================================================================================
# TÜFE ortalama fiyat
# =========================================================================================
class TestTufe:
    def test_madde_ve_donem(self):
        t = veri.oku_tufe_ortalama_fiyat()
        assert t["madde"].nunique() == 6
        assert set(t["birim"]) <= {"TL/kWh", "TL/m3", "TL/adet", "TL/litre"}
        # 2005-01 ... 2026-11 = 21*12 + 11 = 263 ay
        assert t.groupby("kod").size().eq(263).all()
        assert t["ay"].min() == pd.Timestamp("2005-01-01") and t["ay"].max() == pd.Timestamp("2026-11-01")
        assert not t.duplicated(["kod", "ay"]).any()
        assert t["fiyat"].notna().all() and (t["fiyat"] >= 0).all()

    def test_bilinen_degerler(self):
        t = veri.oku_tufe_ortalama_fiyat().set_index(["madde", "ay"])["fiyat"]
        assert t[("Elektrik", pd.Timestamp("2026-11-01"))] == pytest.approx(3.8838)
        assert t[("Doğalgaz", pd.Timestamp("2026-11-01"))] == pytest.approx(19.5571)
        assert t[("Benzin", pd.Timestamp("2026-11-01"))] == pytest.approx(73.4716)
        assert t[("Elektrik", pd.Timestamp("2005-01-01"))] == pytest.approx(0.16)

    def test_ay_sutunlari_tutarli(self):
        t = veri.oku_tufe_ortalama_fiyat()
        assert (t["ay"].dt.year == t["yil"]).all()
        assert (t["ay"].dt.month == t["ay_no"]).all()

    def test_gida_maddesi_yok(self):
        """Dosya yalnızca enerji/akaryakıt içerir; gıda fiyatı başka kaynaktan gelmeli (veri sözlüğü uyarısı)."""
        adlar = " ".join(veri.oku_tufe_ortalama_fiyat()["madde"].unique()).lower()
        for gida in ("ekmek", "süt", "yumurta", "peynir", "domates"):
            assert gida not in adlar


# =========================================================================================
# SGK ve kullanıcı göstergeleri
# =========================================================================================
class TestSgkGosterge:
    def test_sgk_81_il(self):
        s = veri.oku_sgk_ortalama_kazanc()
        assert len(s) == 81 and set(s["plaka"]) == PLAKALAR and s["plaka"].is_unique
        assert s[["toplam", "ozel", "kamu"]].notna().all().all()

    def test_sgk_mardin_ozel_x30(self):
        s = veri.oku_sgk_ortalama_kazanc().set_index("plaka")
        assert s.loc[47, "ozel"] * 30 == pytest.approx(30074, abs=30)

    def test_sgk_bilinen_degerler(self):
        s = veri.oku_sgk_ortalama_kazanc().set_index("plaka")
        assert s.loc[34, "daimi"] == pytest.approx(2133.1006, abs=1e-3)
        assert s.loc[34, "toplam"] == pytest.approx(2079.5357, abs=1e-3)
        assert s.loc[41, "ozel"] == pytest.approx(2199.4022, abs=1e-3)   # Kocaeli
        assert s.loc[1, "toplam"] == pytest.approx(1519.9292, abs=1e-3)  # Adana

    def test_sgk_toplam_ozel_kamu_arasinda(self):
        s = veri.oku_sgk_ortalama_kazanc()
        assert ((s["toplam"] >= s[["ozel", "kamu"]].min(axis=1) - 1e-9)
                & (s["toplam"] <= s[["ozel", "kamu"]].max(axis=1) + 1e-9)).all()

    def test_sgk_sigortali_toplami_ulusal_toplam(self):
        """81 ilin toplam zorunlu sigortalısı dosyanın 'Toplam' satırıyla (16.943.851) aynı."""
        s = veri.oku_sgk_ortalama_kazanc()
        assert s["sigortali_toplam"].sum() == 16943851

    def test_sgk_yil_hatasi(self):
        with pytest.raises(veri.VeriHatasi):
            veri.oku_sgk_ortalama_kazanc(2024)

    def test_gostergeler_boyut(self):
        g = veri.oku_gostergeler()
        assert g.shape == (81, 67)
        assert set(g["plaka"]) == PLAKALAR and g["plaka"].is_unique
        assert g.drop(columns="plaka").isna().sum().sum() == 0

    def test_gostergeler_bilinen_degerler(self):
        g = veri.oku_gostergeler().set_index("plaka")
        assert g.loc[1, "Nüfus (yardımcı)"] == 2283609        # Adana
        assert g.loc[1, "Nüfus yoğunluğu (kişi/km²)"] == pytest.approx(169.59)
        assert g.loc[34, "Nüfus (yardımcı)"] > 15_000_000     # İstanbul

    def test_gostergeler_sgk_kazanci_ile_sgk_tablosu_ayni(self):
        """Kullanıcının 'Prime esas ortalama günlük kazanç' göstergesi = SGK TABLO-1.17 toplamı (yuvarlama 0,005)."""
        g = veri.oku_gostergeler().set_index("plaka")["Prime esas ortalama günlük kazanç (TL)"]
        s = veri.oku_sgk_ortalama_kazanc().set_index("plaka")["toplam"]
        assert (g - s.reindex(g.index)).abs().max() < 0.006


# =========================================================================================
# TÜİK Bina ve Konut Nitelikleri 2021
# =========================================================================================
class TestKonut2021:
    ULKE_HANE = 25_329_833

    @pytest.mark.parametrize("okuyucu", ["oku_konut_mulkiyeti", "oku_isinma_yakiti", "oku_oda_sayisi"])
    def test_81_il_ve_ulusal_toplam(self, okuyucu):
        d = getattr(veri, okuyucu)()
        assert len(d) == 81 and set(d["plaka"]) == PLAKALAR and d["plaka"].is_unique
        assert d["hane_sayisi"].sum() == self.ULKE_HANE  # dosyadaki 'Toplam' satırıyla aynı (hane sayıları tam tutuyor)
        assert d.isna().sum().sum() == 0

    def test_mulkiyet_kirilim_toplam(self):
        m = veri.oku_konut_mulkiyeti()
        fark = m[["ev_sahibi", "kiraci", "diger", "bilinmeyen"]].sum(axis=1) - m["hane_sayisi"]
        assert fark.abs().max() <= 2  # yuvarlama
        pay = m[["ev_sahibi_pay", "kiraci_pay", "diger_pay", "bilinmeyen_pay"]].sum(axis=1)
        assert (pay - 100).abs().max() < 1e-6

    def test_mulkiyet_bilinen(self):
        m = veri.oku_konut_mulkiyeti().set_index("plaka")
        assert m.loc[6, "kiraci"] == 563059 and m.loc[6, "kiraci_pay"] == pytest.approx(30.0443567)
        assert abs(m["kiraci"].sum() - 6_991_720) <= 5  # il toplamı, kaynaktaki Toplam satırından yuvarlama kadar sapar

    def test_isinma_kirilim_toplam(self):
        i = veri.oku_isinma_yakiti()
        fark = i[["kati_yakit", "dogalgaz", "diger", "bilinmeyen"]].sum(axis=1) - i["hane_sayisi"]
        assert fark.abs().max() <= 2
        pay = i[["kati_yakit_pay", "dogalgaz_pay", "diger_pay", "bilinmeyen_pay"]].sum(axis=1)
        assert (pay - 100).abs().max() < 1e-6
        s = i.set_index("plaka")
        assert s.loc[6, "dogalgaz_pay"] == pytest.approx(92.3486, abs=1e-3)  # Ankara
        assert abs(i["dogalgaz"].sum() - 15_099_154) <= 5

    def test_oda_sayisi_kirilim_toplam(self):
        o = veri.oku_oda_sayisi()
        fark = o[["oda_1_2", "oda_3", "oda_4", "oda_5_ustu"]].sum(axis=1) - o["hane_sayisi"]
        assert fark.abs().max() <= 2
        pay = o[["oda_1_2_pay", "oda_3_pay", "oda_4_pay", "oda_5_ustu_pay"]].sum(axis=1)
        assert (pay - 100).abs().max() < 1e-6
        assert o.set_index("plaka").loc[6, "ortalama_oda"] == pytest.approx(3.97498, abs=1e-4)
        assert 2.5 < o["ortalama_oda"].min() and o["ortalama_oda"].max() < 5


# =========================================================================================
# Genel: tüm okuyucular aynı plaka anahtarını kullanır
# =========================================================================================
class TestOrtak:
    @pytest.mark.parametrize("okuyucu", [
        "oku_sgk_ortalama_kazanc", "oku_gostergeler", "oku_isinma_yakiti", "oku_konut_mulkiyeti", "oku_oda_sayisi",
    ])
    def test_81_plakali_okuyucular_satir_siralari_ayni(self, okuyucu):
        d = getattr(veri, okuyucu)()
        assert d["plaka"].tolist() == list(range(1, 82))

    def test_okuyucular_kopya_doner(self):
        a = veri.oku_sgk_ortalama_kazanc()
        a.loc[0, "toplam"] = -1
        assert veri.oku_sgk_ortalama_kazanc().loc[0, "toplam"] > 0
        b = veri.oku_bsgp_grup()
        b.loc[0, "genel"] = -1
        assert veri.oku_bsgp_grup().loc[0, "genel"] > 0

    def test_tcmb_panelleri_anahtardaki_plakalari_kullanir(self):
        assert set(veri.oku_tcmb_kira()["plaka"]) <= PLAKALAR
        assert set(veri.oku_tcmb_satis()["plaka"]) <= PLAKALAR
        # 5 il hiçbir çeyrekte ne kira ne satış verisi içerir (Gümüşhane, Hakkari, Tunceli, Bayburt, Ardahan);
        # kalan 76 ilin tamamı satış panelinde, 74'ü kira panelinde yer alır
        hepsi = set(veri.oku_tcmb_satis()["plaka"]) | set(veri.oku_tcmb_kira()["plaka"])
        assert PLAKALAR - hepsi == {29, 30, 62, 69, 75}
        assert len(set(veri.oku_tcmb_satis()["plaka"])) == 76
        assert len(set(veri.oku_tcmb_kira()["plaka"])) == 74

    def test_bozuk_baslik_acik_hata(self, monkeypatch, tmp_path):
        """Dosya düzeni değişirse sessiz yanlış okuma yerine VeriHatasi gelir."""
        with pytest.raises(veri.VeriHatasi):
            veri._baslik_dogrula("Başka bir başlık\nAnother", "Gıda ve alkolsüz", "deneme")
