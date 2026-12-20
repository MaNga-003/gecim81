"""gecim81.isinma_veri için AĞSIZ testler.

İki katman:
  1. Ayrıştırıcı ve mantık birim testleri (küçük, yapay girdiler).
  2. data/ altındaki temiz tabloların ölçülebilir denetimleri: 81 il, boş yok, fiziksel sıra, birim aralıkları,
     kaynaklar arası tutarlılık. Tablolar yoksa (henüz çekilmemişse) bu testler atlanmaz, FAIL olur:
     önce `python -m gecim81.isinma_veri` çalıştırılmalıdır.
Eşikler fiziksel gerekçelidir; testler geçsin diye gevşetilmez.
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from gecim81 import indir  # noqa: E402
from gecim81 import isinma_veri as iv  # noqa: E402

DATA = KOK / "data"
PLAKALAR = set(range(1, 82))
BOLGELER = {"Marmara", "Ege", "Akdeniz", "İç Anadolu", "Karadeniz", "Doğu Anadolu", "Güneydoğu Anadolu"}


def _oku(ad: str) -> pd.DataFrame:
    yol = DATA / ad
    assert yol.exists(), f"{yol} yok; önce `python -m gecim81.isinma_veri` çalıştırın"
    return pd.read_csv(yol, encoding="utf-8")


@pytest.fixture(scope="module")
def hdd():
    return _oku("isinma_hdd_il.csv").set_index("plaka")


@pytest.fixture(scope="module")
def gaz():
    return _oku("isinma_gaz_bolge.csv")


@pytest.fixture(scope="module")
def gaz_il():
    return _oku("isinma_gaz_il.csv").set_index("plaka")


@pytest.fixture(scope="module")
def bolge_il():
    return _oku("isinma_gaz_bolge_iller.csv").set_index("plaka")


# =========================================================================================
# Config
# =========================================================================================
class TestConfig:
    def test_isinma_bolumu_var_ve_indir_etkilenmez(self):
        cfg = iv.config_yukle()
        assert {"mgm", "mgm_il_istatistik", "gazbir", "bolge_tanimi", "epdk"} <= set(cfg["isinma"])
        # gecim81.indir yalnızca 'genel' ve 'kaynaklar' bölümünü doğrular; yeni bölüm onu bozmamalı
        assert indir.config_dogrula(indir.config_yukle()) == []

    def test_nezaket_ayarlari(self):
        g = iv.config_yukle()["genel"]
        assert g["bekleme_sn"] >= 1.0
        assert g["robots_uy"] is True
        ua = g["kullanici_araci"].lower()
        assert "gecim81" not in ua and "@" not in ua      # proje adı ve e-posta yok

    def test_mgm_penceresi_makul(self):
        m = iv.config_yukle()["isinma"]["mgm"]
        assert m["hdd_taban_c"] == 18 and m["hdd_gun_esigi_c"] == 15      # Eurostat yöntemi (MGM sayfasında yazılı)
        assert m["ortalama_yil_sayisi"] >= 10
        assert m["min_tam_yil"] >= 5
        assert m["son_yil"] < 2026            # bitmemiş yıl ortalamaya girmez


# =========================================================================================
# Birim testleri: ayrıştırıcılar
# =========================================================================================
def _mgm_html(satirlar):
    """satirlar: [(ad, hdd12, t15_12, cdd12, t22_12)] -> MGM biçiminde minik HTML."""
    ust = "".join(f"<th>{a}</th>" for a in ["Merkez", "G/D"] + iv.AYLAR + ["Yıllık"])
    govde = ""
    for ad, h, t15, c, t22 in satirlar:
        for i, (etiket, sinif, vals) in enumerate([("HDD", "cHdd", h), ("T≤15 °C", "cTttt", t15),
                                                    ("CDD", "cCdd", c), ("T>22 °C", "cTttt", t22)]):
            ilk = f'<td rowspan="4" style="x">{ad}</td>' if i == 0 else ""
            yil = "" if all(v is None for v in vals) else sum(v or 0 for v in vals)
            hucre = "".join(f'<td class="{sinif}">{"" if v is None else v}</td>' for v in list(vals) + [yil])
            govde += f"<tr>{ilk}<th class=\"b\">{etiket}</th>{hucre}</tr>"
    return f"<table><thead><tr>{ust}</tr></thead><tbody>{govde}</tbody></table>"


class TestMgmAyristirici:
    def test_istasyon_ay_tablosu(self):
        h = [300, 250, 200, 100, 20, None, None, None, None, 80, 190, 280]
        t = [31, 28, 25, 15, 3, None, None, None, None, 12, 25, 30]
        c = [None] * 5 + [10, 90, 80, 5] + [None] * 3
        u = [None] * 5 + [2, 20, 18, 1] + [None] * 3
        df = iv.mgm_yil_ayristir(_mgm_html([("ANKARA", h, t, c, u)]))
        assert len(df) == 12
        assert df["istasyon"].unique().tolist() == ["ANKARA"]
        assert df.loc[df.ay == 1, "hdd"].iloc[0] == 300
        assert np.isnan(df.loc[df.ay == 6, "hdd"].iloc[0])
        assert df["yillik_hdd"].iloc[0] == sum(x for x in h if x)

    def test_bozuk_baslik_hata_verir(self):
        with pytest.raises(iv.IsinmaVeriHatasi):
            iv.mgm_yil_ayristir("<table><thead><tr><th>Merkez</th><th>X</th></tr></thead><tbody></tbody></table>")

    def test_tablo_yoksa_hata(self):
        with pytest.raises(iv.IsinmaVeriHatasi):
            iv.mgm_yil_ayristir("<html>hata sayfası</html>")


class TestTamYillar:
    def _df(self, bos_ay=None):
        satir = []
        for ay in range(1, 13):
            if ay == bos_ay:
                satir.append({"yil": 2020, "istasyon": "X", "ay": ay, "hdd": np.nan, "t15": np.nan, "cdd": np.nan,
                              "t22": np.nan, "yillik_hdd": 120.0})
            else:
                satir.append({"yil": 2020, "istasyon": "X", "ay": ay, "hdd": 10.0 if ay <= 12 else np.nan, "t15": 2.0,
                              "cdd": np.nan, "t22": np.nan, "yillik_hdd": 120.0})
        return pd.DataFrame(satir)

    def test_eksiksiz_yil_alinir(self):
        t = iv.mgm_tam_yillar(self._df())
        assert t["hdd"].iloc[0] == 120.0

    def test_eksik_ay_olan_yil_atilir(self):
        d = self._df(bos_ay=3)
        d["yillik_hdd"] = 110.0
        assert iv.mgm_tam_yillar(d).empty

    def test_sicak_istasyonda_bos_hdd_eksik_sayilmaz(self):
        # yaz ayında HDD ve T<=15 boş ama CDD dolu: gözlenmiş ay
        d = self._df()
        d.loc[d.ay == 7, ["hdd", "t15"]] = np.nan
        d.loc[d.ay == 7, "cdd"] = 150.0
        d["yillik_hdd"] = 110.0
        assert len(iv.mgm_tam_yillar(d)) == 1

    def test_aylik_toplam_yilliga_uymazsa_hata(self):
        d = self._df()
        d["yillik_hdd"] = 999.0
        with pytest.raises(iv.IsinmaVeriHatasi):
            iv.mgm_tam_yillar(d)


class TestIstasyonSecimi:
    def test_il_adiyla_ve_istisnayla_eslesir(self):
        cfg = iv.config_yukle()
        # tüm 81 ilin istasyon adı (ham veriden) bulunur
        mgm = iv.mgm_oku([2025])
        sec = iv.istasyon_sec(mgm["istasyon"].unique(), cfg)
        assert len(sec) == 81 and sec["plaka"].is_unique
        assert sec.set_index("il").loc["Afyonkarahisar", "istasyon"] == "AFYON"
        assert sec.set_index("il").loc["Ankara", "istasyon"] == "ANKARA"      # Esenboğa değil, il merkezi

    def test_olmayan_istasyonda_hata(self):
        with pytest.raises(iv.IsinmaVeriHatasi):
            iv.istasyon_sec(["ADANA", "ANKARA"], iv.config_yukle())


class TestGazbirAyristirici:
    def test_liste_ayristirma(self):
        metin = ("<a href='../../../uploads/file/Ocak-2026-Sektor-Raporu.pdf'></a>"
                 "<a href='../../../uploads/file/Mayis-2026-Sektor-Raporu.pdf'></a>"
                 "<a href='../../../uploads/file/Nisan-2026-Sektor.Raporu.pdf'></a>"
                 "<a href='../../../uploads/file/Aralık-2025-Sektor-Raporu.pdf'></a>"
                 "<a href='../../../uploads/file/Gazbir KVKK.pdf'></a>")
        d = iv.gazbir_liste_ayristir(metin)
        assert set(d) == {(2026, 1), (2026, 5), (2026, 4), (2025, 12)}
        assert d[(2026, 4)].endswith("Nisan-2026-Sektor.Raporu.pdf")

    def test_turkce_sayi(self):
        assert iv._tr_sayi("192,7") == 192.7
        assert iv._tr_sayi("1.234,5") == 1234.5
        assert iv._tr_sayi("22.006.320") == 22006320
        assert iv._tr_sayi("-5,2") == -5.2

    def test_ay_araligi(self):
        assert iv._ay_aralik("2025-11", "2026-02") == [(2025, 11), (2025, 12), (2026, 1), (2026, 2)]

    def test_ozet_eksik_ay_hata(self):
        satir = [{"yil": 2025, "ay": a, "bolge": "ULUSAL", "hane_m3": 10.0} for a in range(1, 12)]
        satir.append({"yil": 2026, "ay": 1, "bolge": "ULUSAL", "hane_m3": 10.0})
        with pytest.raises(iv.IsinmaVeriHatasi):
            iv.gaz_ozet_tablosu(pd.DataFrame(satir))     # son 12 ay = 2025-02..2026-01; 2025-12 yok

    def test_ozet_hesabi(self):
        satir = []
        for y, a in iv._ay_aralik("2025-01", "2025-12"):
            satir.append({"yil": y, "ay": a, "bolge": "B", "hane_m3": float(a)})
        o = iv.gaz_ozet_tablosu(pd.DataFrame(satir)).set_index("donem")
        r = o.loc["takvim_2025"]
        assert r["yillik_m3"] == 78.0
        assert r["yaz_taban_tem_agu_m3_ay"] == 7.5
        assert r["kis_ara_sub_m3_ay"] == pytest.approx((12 + 1 + 2) / 3)


class TestIndirici:
    def test_var_olan_dosya_indirilmez(self, tmp_path):
        ind = iv.Indirici({"kullanici_araci": "x", "bekleme_sn": 1.0})
        f = tmp_path / "a.bin"
        f.write_bytes(b"veri")
        # ağa gitseydi geçersiz adreste hata verirdi
        assert ind.al("https://gecersiz.invalid/x", f) == f
        assert ind.sayac["atlanan_var"] == 1 and ind.sayac["ag_istegi"] == 0

    def test_bekleme_en_az_bir_saniye(self):
        assert iv.Indirici({"kullanici_araci": "x", "bekleme_sn": 0.0}).bekleme >= 1.0


# =========================================================================================
# Temiz tablolar: HDD
# =========================================================================================
class TestHddTablosu:
    def test_81_il_bos_yok(self, hdd):
        assert set(hdd.index) == PLAKALAR and hdd.index.is_unique
        for s in ("il", "hdd", "kaynak", "donem", "istasyon"):
            assert hdd[s].notna().all(), s
        assert (hdd["kaynak"].str.len() > 10).all() and (hdd["donem"].str.len() > 5).all()

    def test_sutunlar(self):
        t = _oku("isinma_hdd_il.csv")
        assert list(t.columns[:5]) == ["plaka", "il", "hdd", "kaynak", "donem"]

    def test_birim_araligi(self, hdd):
        # 15 C eşikli yıllık HDD (C x gün): Türkiye'de en ılık il ~500-600, en soğuğu ~5000'in altında
        assert hdd["hdd"].between(300, 6000).all()
        assert hdd["hdd"].min() > 400 and hdd["hdd"].max() < 5500

    def test_fiziksel_sira(self, hdd):
        h = hdd["hdd"]
        ank, ant, erz, ard, kar = h[6], h[7], h[25], h[75], h[36]
        assert erz > ank > ant and ard > ank > ant and kar > ank
        assert erz > 1.5 * ank          # Erzurum Ankara'dan en az 1,5 kat soğuk
        assert ank > 1.8 * ant          # Ankara Antalya'dan en az 1,8 kat
        assert h[34] < ank and h[35] < ank          # İstanbul, İzmir Ankara'dan ılık
        assert h[33] < h[6] and h[1] < h[6]          # Mersin, Adana

    def test_en_soguk_ve_en_ilik_iller(self, hdd):
        en_soguk = set(hdd["hdd"].nlargest(5).index)
        en_ilik = set(hdd["hdd"].nsmallest(5).index)
        assert {75, 25, 36, 4} <= en_soguk                # Ardahan, Erzurum, Kars, Ağrı
        assert {33, 1, 7} <= en_ilik                        # Mersin, Adana, Antalya

    def test_bolge_sirasi(self, hdd, bolge_il):
        m = hdd["hdd"].groupby(bolge_il["bolge"]).mean()
        assert m["Doğu Anadolu"] > m["İç Anadolu"] > m["Marmara"] > m["Akdeniz"]
        assert m["Doğu Anadolu"] > m["Karadeniz"] > m["Ege"]
        assert m.idxmin() == "Akdeniz" and m.idxmax() == "Doğu Anadolu"

    def test_yeterli_yil(self, hdd):
        assert (hdd["yil_sayisi"] >= iv.config_yukle()["isinma"]["mgm"]["min_tam_yil"]).all()
        assert (hdd["yil_sayisi"] <= iv.config_yukle()["isinma"]["mgm"]["ortalama_yil_sayisi"]).all()

    def test_son_pencere_ile_normal_uyumlu(self, hdd):
        n = hdd["hdd_1991_2020"].dropna()
        assert len(n) >= 78
        ortak = hdd.loc[n.index]
        assert np.corrcoef(ortak["hdd"], n)[0, 1] > 0.99
        # son 15 yıl 1991-2020 normalinden ılıktır (ısınma); il sayısının çoğunda
        assert (ortak["hdd"] < n).mean() > 0.9
        assert (0.8 < ortak["hdd"] / n).all() and (ortak["hdd"] / n < 1.1).all()

    def test_aylik_profil_yillik_toplama_esit(self, hdd):
        a = _oku("isinma_hdd_il_aylik.csv")
        assert len(a) == 81 * 12 and set(a["plaka"]) == PLAKALAR
        assert (a["hdd_ort"] >= 0).all() and a["hdd_ort"].notna().all()
        toplam = a.groupby("plaka")["hdd_ort"].sum()
        # aylık ortalamalar tam yıllar üzerinden; toplamı yıllık ortalamaya (1 birim yuvarlama payı) eşit
        assert np.allclose(toplam.reindex(hdd.index), hdd["hdd"], atol=3.0)
        ocak = a[a.ay == 1].set_index("plaka")["hdd_ort"]
        temmuz = a[a.ay == 7].set_index("plaka")["hdd_ort"]
        assert (ocak > temmuz).all()

    def test_capraz_kontrol_mgm_il_istatistigi(self, hdd):
        c = _oku("isinma_hdd_capraz.csv").set_index("plaka")
        assert set(c.index) == PLAKALAR and c["hdd_aylik_ortalamadan"].notna().all()
        # Muğla (48): MGM il istatistik sayfası Ocak ortalamasını 10,8 C verir (kıyı istasyonu gibi); gün-derece tablosundaki
        # MUĞLA istasyonunun Ocak HDD'si ise ~5,5 C ortalamaya karşılık gelir (Muğla şehri). İki ürün farklı istasyon
        # kullanıyor; bu bilinen uyumsuzluk açıkça dışarıda tutulur, başka il tutulmaz.
        bilinen_uyumsuz = {48}
        geri = c.drop(index=list(bilinen_uyumsuz))
        # yaklaşık HDD (aylık ortalamadan, uzun dönem) ile son 15 yıl gün-derece: aynı büyüklük, oran ~1,09
        # (uzun dönem daha soğuk; aylık ortalama ısıtma günlerini biraz fazla sayar)
        assert geri["oran_yaklasik_gunderece"].between(0.85, 1.4).all()
        assert 1.0 < geri["oran_yaklasik_gunderece"].median() < 1.2
        sp = geri["hdd_gun_derece"].rank().corr(geri["hdd_aylik_ortalamadan"].rank())
        assert sp > 0.98, sp
        # bilinen uyumsuz ilin gerçekten uyumsuz olduğu da denetlenir (açıklama güncelliğini yitirirse test düşer)
        assert c.loc[48, "oran_yaklasik_gunderece"] < 0.6

    def test_hdd_tanimi_ham_veride(self):
        # (1) MGM sayfası tanımı yazıyor
        import html as _html
        ham = _html.unescape((iv.MGM_DIZINI / "gunderece_yillik_2025.html").read_text(encoding="utf-8"))
        ham = re.sub(r"<[^>]+>", "", ham)
        assert "HDD = (18 °C - Tm)" in ham and "≤ 15 °C (ısıtma eşiği)" in ham
        # (2) her ısıtma günü en az 18-15=3 derece-gün katkı yapar: HDD >= 3 x (T<=15 gün sayısı)
        d = iv.mgm_oku([2024, 2025])
        d = d[d["t15"] > 0]
        assert len(d) > 3000
        assert (d["hdd"] >= 3 * d["t15"] - 1.0).mean() > 0.995
        # (3) günde en fazla 18-(-30) = 48 derece-gün
        assert (d["hdd"] <= 48 * d["t15"]).all()


# =========================================================================================
# Temiz tablolar: GAZBİR bölge
# =========================================================================================
class TestGazbirBolge:
    def test_bolgeler_ve_aylar(self, gaz):
        assert set(gaz["bolge"]) == BOLGELER | {"ULUSAL"}
        aylar = gaz[["yil", "ay"]].drop_duplicates()
        assert len(aylar) >= 12
        # ardışık aylar (boşluk yok)
        sira = aylar["yil"] * 12 + aylar["ay"]
        assert (sira.sort_values().diff().dropna() == 1).all()
        assert gaz.groupby(["yil", "ay"]).size().eq(8).all()
        for s in ("hane_m3", "sicaklik_c", "kaynak"):
            assert gaz[s].notna().all(), s

    def test_birim_araligi(self, gaz):
        # konut abonesi başına m3/ay: yaz tabanı 5-60, kış tepesi 150-300
        assert gaz["hane_m3"].between(5, 300).all()
        assert gaz["sicaklik_c"].between(-15, 40).all()

    def test_kis_yaz_orani(self, gaz):
        p = gaz.pivot_table(index=["yil", "ay"], columns="bolge", values="hane_m3")
        ocak = p.xs(1, level="ay").iloc[0]
        agustos = p.xs(8, level="ay").iloc[0]
        assert (ocak / agustos > 8).all()

    def test_ocak_soguk_bolge_sicak_bolgeden_fazla(self, gaz):
        p = gaz.pivot_table(index=["yil", "ay"], columns="bolge", values="hane_m3")
        for yil in sorted({y for y, a in p.index if a == 1}):
            o = p.loc[(yil, 1)]
            assert o["Doğu Anadolu"] > o["Marmara"] and o["Doğu Anadolu"] > o["Akdeniz"]
            assert o["Doğu Anadolu"] / o["ULUSAL"] >= 1.0          # sepet.yaml iklim testi: doğu çarpanı >= 1,0

    def test_ulusal_hesap_yayinlananla_uyumlu(self, gaz):
        u = gaz[gaz["bolge"] == "ULUSAL"]
        # yayınlanan değer tam sayıya yuvarlanmıştır: |fark| <= 0,6
        assert ((u["hane_m3"] - u["ulusal_m3_yayinlanan"]).abs() <= 0.6).all()

    def test_ulusal_bolge_araliginda(self, gaz):
        p = gaz.pivot_table(index=["yil", "ay"], columns="bolge", values="hane_m3")
        bol = p[sorted(BOLGELER)]
        assert (p["ULUSAL"] >= bol.min(axis=1) - 0.5).all() and (p["ULUSAL"] <= bol.max(axis=1) + 0.5).all()

    def test_tuketim_sicaklikla_ters_iliskili(self, gaz):
        # bölge-ay bazında hane tüketimi ile ortalama sıcaklık güçlü negatif ilişkili (yalnızca ölçülebilir fizik)
        d = gaz[gaz["bolge"] != "ULUSAL"]
        r = np.corrcoef(d["hane_m3"], d["sicaklik_c"])[0, 1]
        assert r < -0.85, r

    def test_ozet(self):
        o = _oku("isinma_gaz_bolge_ozet.csv")
        assert set(o["bolge"]) == BOLGELER | {"ULUSAL"}
        son12 = o[o["donem"].str.startswith("son12ay")]
        assert son12["ay_sayisi"].eq(12).all()
        u = son12.set_index("bolge").loc["ULUSAL"]
        assert 700 < u["yillik_m3"] < 1300               # hane başı yıllık m3 (config'te 1.031 kullanılmıştı)
        assert 5 < u["yaz_taban_tem_agu_m3_ay"] < 40
        assert (son12["yaz_taban_tem_agu_m3_ay"] < 0.2 * son12["kis_ara_sub_m3_ay"]).all()
        b = son12.set_index("bolge")["yillik_m3"]
        assert b["Doğu Anadolu"] > b["Marmara"] and b["Doğu Anadolu"] > b["Akdeniz"]


# =========================================================================================
# Bölge tanımı (hangi il hangi bölge)
# =========================================================================================
class TestBolgeTanimi:
    def test_81_il_7_bolge(self, bolge_il):
        assert set(bolge_il.index) == PLAKALAR
        assert set(bolge_il["bolge"]) == BOLGELER
        assert bolge_il["bolge"].notna().all()

    def test_bilinen_iller(self, bolge_il):
        b = bolge_il["bolge"]
        assert b[75] == "Doğu Anadolu" and b[25] == "Doğu Anadolu" and b[36] == "Doğu Anadolu"
        assert b[6] == "İç Anadolu" and b[34] == "Marmara" and b[35] == "Ege" and b[7] == "Akdeniz"
        assert b[61] == "Karadeniz" and b[27] == "Güneydoğu Anadolu" and b[63] == "Güneydoğu Anadolu"

    def test_bolge_il_sayilari(self, bolge_il):
        n = bolge_il["bolge"].value_counts()
        assert n.sum() == 81
        assert all(4 <= v <= 20 for v in n)
        assert n["Karadeniz"] > n["Marmara"] > n["Güneydoğu Anadolu"]


# =========================================================================================
# EPDK il bazında
# =========================================================================================
class TestEpdkIl:
    def test_81_il_bos_yok(self, gaz_il):
        assert set(gaz_il.index) == PLAKALAR
        for s in ("konut_sm3", "abone_sayisi", "hane_basi_m3_yil", "hane_basi_m3_ay", "kaynak"):
            assert gaz_il[s].notna().all(), s
        assert (gaz_il["abone_sayisi"] > 0).all() and (gaz_il["konut_sm3"] > 0).all()

    def test_birim_araligi(self, gaz_il):
        # konut abonesi (aslında toplam abone) başına yıllık Sm3
        assert gaz_il["hane_basi_m3_yil"].between(300, 2000).all()
        assert np.allclose(gaz_il["hane_basi_m3_ay"] * 12, gaz_il["hane_basi_m3_yil"])

    def test_sirket_toplami_ile_tutarli(self, gaz_il):
        assert np.allclose(gaz_il["konut_sm3"], gaz_il["konut_sm3_sirket_toplami"], rtol=1e-6)

    def test_ulusal_toplam_gazbir_ile_uyumlu(self, gaz_il, gaz):
        yil = int(gaz_il["yil"].iloc[0])
        u = gaz[(gaz["bolge"] == "ULUSAL") & (gaz["yil"] == yil)]
        if len(u) == 12:
            gazbir_konut = u["konut_milyon_m3"].sum()
            epdk_konut = gaz_il["konut_sm3"].sum() / 1e6
            assert abs(epdk_konut / gazbir_konut - 1) < 0.01, (epdk_konut, gazbir_konut)
        # yıl sonu abone toplamı, GAZBİR'in Aralık abone sayısıyla %1 içinde
        a = gaz[(gaz["bolge"] == "ULUSAL") & (gaz["yil"] == yil) & (gaz["ay"] == 12)]
        if len(a):
            assert abs(gaz_il["abone_sayisi"].sum() / a["abone_sayisi"].iloc[0] - 1) < 0.01

    def test_fiziksel_sira(self, gaz_il):
        h = gaz_il["hane_basi_m3_yil"]
        assert h[25] > h[6] > h[7] and h[75] > h[6] and h[36] > h[6]          # Erzurum, Ardahan, Kars > Ankara > Antalya
        assert h[25] > 1.3 * h[7]
        assert h[34] < h[25] and h[35] < h[25]

    def test_hdd_ile_il_hane_tuketimi_iliskili(self, gaz_il, hdd):
        r = np.corrcoef(hdd["hdd"], gaz_il["hane_basi_m3_yil"].reindex(hdd.index))[0, 1]
        assert r > 0.7, r          # ölçülen: Pearson ~0,79 (Spearman ~0,64: il tüketimi abone karması vb. nedeniyle gürültülü)
        # eğim pozitif: soğuk il daha çok gaz yakar (m3 / HDD)
        egim = np.polyfit(hdd["hdd"], gaz_il["hane_basi_m3_yil"].reindex(hdd.index), 1)[0]
        assert egim > 0.05, egim

    def test_bolge_ortalamalari_gazbir_bolgesiyle_ayni_yonde(self, gaz_il, bolge_il, gaz):
        yil = int(gaz_il["yil"].iloc[0])
        u = gaz[(gaz["yil"] == yil) & (gaz["bolge"] != "ULUSAL")]
        if u["ay"].nunique() == 12:
            gb = u.groupby("bolge")["hane_m3"].sum()
            ep = (gaz_il["konut_sm3"].groupby(bolge_il["bolge"]).sum() /
                  gaz_il["abone_sayisi"].groupby(bolge_il["bolge"]).sum())
            ortak = sorted(set(gb.index) & set(ep.index))
            assert np.corrcoef(gb[ortak], ep[ortak])[0, 1] > 0.9
            assert (ep[ortak] / gb[ortak]).between(0.9, 1.1).all()
