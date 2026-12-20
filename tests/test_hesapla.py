"""gecim81.hesapla ve gecim81.karsilastir testleri.

Fiyat notu: gıda ve su fiyatı data/gida_fiyat.csv'den gelir (gecim81.market üretir). Dosya yoksa yapısal testler SAHTE
fiyatlarla çalışır (yalnızca kuralları ölçer, hiçbir sonuca girmez); sonucun DÜZEYİNE dair testler (İstanbul > Ağrı, kira
payı aralığı, Türk-İş oranı) yalnızca gerçek fiyat dosyası varsa çalışır, yoksa nedeniyle birlikte atlanır.

Kira notu: cikti/kira_81_il.csv varsa o kullanılır; yoksa hesapla.kira_oku AutoGluon'suz taban çizgisi yedeğini kurar.
"""
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

KOK = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KOK))

from gecim81 import hesapla, karsilastir, sepet, vergi  # noqa: E402

GERCEK_FIYAT_YOLU = sepet.EK_FIYAT_YOLU
GERCEK_FIYAT_VAR = GERCEK_FIYAT_YOLU.exists()
gercek_fiyat = pytest.mark.skipif(
    not GERCEK_FIYAT_VAR,
    reason=f"{GERCEK_FIYAT_YOLU} yok: sonuç düzeyi testleri gerçek gıda/su fiyatı ister (sahte fiyatla anlamsız)")


@pytest.fixture(scope="module")
def kira():
    t, _ = hesapla.kira_oku()
    return t


@pytest.fixture(scope="module")
def fiyatlar():
    """Gerçek fiyat dosyası varsa None (sepet dosyayı okur); yoksa SAHTE fiyatlar (yalnızca kural testleri)."""
    if GERCEK_FIYAT_VAR:
        return None
    cfg = sepet.yukle_config()
    f = {k["id"]: 10.0 + 7.0 * i for i, k in enumerate(cfg["gida"]["kalemler"])}
    f["su"] = 50.0
    return f


@pytest.fixture(scope="module")
def hesap(kira, fiyatlar):
    return hesapla.hesapla(kira, fiyatlar=fiyatlar)


@pytest.fixture(scope="module")
def sonuc(hesap):
    return hesap[0]


@pytest.fixture(scope="module")
def dokum(hesap):
    return hesap[1]


KALEMLER = ["kira", "gida", "enerji_su", "ulasim", "giyim", "ev_esyasi_bakim", "saglik", "iletisim", "sosyal_kultur",
            "kisisel_bakim_cesitli", "egitim", "aidat"]


# ---------------------------------------------------------------------------------------------
# Şekil ve tutarlılık
# ---------------------------------------------------------------------------------------------
def test_81_satir_tekil_plaka(sonuc):
    assert len(sonuc) == 81
    assert sonuc["plaka"].tolist() == list(range(1, 82))
    assert sonuc["il"].is_unique
    assert list(sonuc.columns) == hesapla.SONUC_SUTUNLARI


def test_hucre_bos_degil_negatif_degil(sonuc):
    sayisal = sonuc.select_dtypes("number")
    assert np.isfinite(sayisal.to_numpy()).all()
    assert (sayisal.drop(columns=["plaka"]) >= 0).all().all()
    assert (sonuc[["net_aylik", "brut_aylik", "kira", "gida"]] > 0).all().all()


def test_net_kalemler_toplamindan_kucuk_degil(sonuc):
    kalemler = sonuc[KALEMLER].sum(axis=1)
    assert (sonuc["net_aylik"] >= kalemler - 1e-9).all()
    # kalem toplamı ara toplamı verir, net = ara toplam x 1,05 (config'ten)
    np.testing.assert_allclose(kalemler, sonuc["ara_toplam"], rtol=1e-12)
    carpan = sepet.yukle_config()["parametreler"]["beklenmedik_gider_carpani"]
    np.testing.assert_allclose(sonuc["net_aylik"], sonuc["ara_toplam"] * carpan, rtol=1e-12)
    np.testing.assert_allclose(sonuc["beklenmedik"], sonuc["net_aylik"] - sonuc["ara_toplam"], rtol=1e-9)


def test_enerji_su_uc_parcanin_toplami(sonuc):
    np.testing.assert_allclose(sonuc["enerji_su"], sonuc["elektrik"] + sonuc["dogalgaz"] + sonuc["su"], rtol=1e-12)


def test_dokum_sonuc_ile_tutarli(sonuc, dokum):
    assert len(dokum) == 81 * 43
    toplam = dokum.groupby("plaka")["tutar_tl"].sum().reindex(sonuc["plaka"])
    np.testing.assert_allclose(toplam.to_numpy(), sonuc["ara_toplam"].to_numpy(), rtol=1e-9)
    kira = dokum[dokum["kalem"] == "kira"].set_index("plaka")["tutar_tl"].reindex(sonuc["plaka"])
    np.testing.assert_allclose(kira.to_numpy(), sonuc["kira"].to_numpy(), rtol=1e-12)


def test_kira_alan_ve_birim_kirayla_tutarli(sonuc):
    c = sepet.yukle_config()
    alan, duz = c["konut"]["alan_m2"], c["konut"]["kira"]["kucuk_konut_duzeltmesi"]
    prim = sepet.kucuk_daire_primi_il(c, sonuc["ibbs2"])          # kullanıcı kararı 2026-12-20: ulusal 1,10
    np.testing.assert_allclose(sonuc["kira"], alan * sonuc["kira_m2"] * duz * prim, rtol=1e-9)


# ---------------------------------------------------------------------------------------------
# Brütleştirme
# ---------------------------------------------------------------------------------------------
def test_brutlestirme_gidis_donus(sonuc):
    """brüt -> yıllık ortalama net, hedef net'e 0,01 TL içinde dönmeli (81 il x 3 hedef)."""
    for ad_net, ad_brut in (("net_aylik", "brut_aylik"), ("net_alt90", "brut_alt90"), ("net_ust90", "brut_ust90")):
        geri = np.array([vergi.yillik_ortalama_net(b) for b in sonuc[ad_brut]])
        fark = np.abs(geri - sonuc[ad_net].to_numpy())
        assert fark.max() <= 0.01, f"{ad_brut}: en büyük sapma {fark.max():.4f} TL"


def test_brut_net_iliskisi(sonuc):
    assert (sonuc["brut_aylik"] >= sonuc["net_aylik"]).all()
    assert (sonuc["isveren_maliyeti"] > sonuc["brut_aylik"]).all()
    # brüt, nette monoton: daha çok net daha çok brüt
    s = sonuc.sort_values("net_aylik")
    assert (np.diff(s["brut_aylik"].to_numpy()) >= -0.01).all()


def test_kira_araligi_sirali(sonuc):
    assert (sonuc["net_alt90"] <= sonuc["net_aylik"] + 1e-9).all()
    assert (sonuc["net_aylik"] <= sonuc["net_ust90"] + 1e-9).all()
    gozlenen = sonuc["kira_kaynagi"] == "TCMB"
    assert gozlenen.sum() == 74, f"gözlenen il sayısı {gozlenen.sum()}"
    g = sonuc[gozlenen]
    # Gözlenen illerde kira aralığı sıfırdır; aralık yalnızca küçük daire priminin uçlarından gelir
    pr = sepet.yukle_config()["konut"]["kucuk_daire_primi"]
    if pr["yontem"] == "yok" or pr["ulusal"]["alt"] == pr["ulusal"]["ust"]:
        np.testing.assert_allclose(g["net_alt90"], g["net_aylik"], rtol=1e-12)
        np.testing.assert_allclose(g["net_ust90"], g["net_aylik"], rtol=1e-12)
    else:
        assert (g["net_ust90"] > g["net_alt90"]).all()
    m = sonuc[~gozlenen]
    assert len(m) == 7
    assert (m["net_ust90"] > m["net_alt90"]).all(), "model tahmini illerde aralık genişlemeli"


def test_aralik_tamamen_kiradan_gelir(sonuc, kira):
    """Net kirada doğrusaldır: ust90 - alt90 farkı = 1,05 x alan x (ust90_kira_m2 - alt90_kira_m2); kira dışı etkisiz."""
    cfg = sepet.yukle_config()
    alan, carpan = cfg["konut"]["alan_m2"], cfg["parametreler"]["beklenmedik_gider_carpani"]
    duz = cfg["konut"]["kira"]["kucuk_konut_duzeltmesi"]
    p_alt = sepet.kucuk_daire_primi_il(cfg, sonuc["ibbs2"], "alt")
    p_ust = sepet.kucuk_daire_primi_il(cfg, sonuc["ibbs2"], "ust")
    beklenen = carpan * alan * duz * (kira["ust90"].to_numpy() * p_ust - kira["alt90"].to_numpy() * p_alt)
    np.testing.assert_allclose((sonuc["net_ust90"] - sonuc["net_alt90"]).to_numpy(), beklenen, atol=1e-6)


# ---------------------------------------------------------------------------------------------
# Yuvarlama ve yazım
# ---------------------------------------------------------------------------------------------
def test_yuvarlama_10_tl():
    x = np.array([0.0, 4.99, 5.0, 14.9, 15.0, 12345.678, 28075.5])
    y = hesapla.yuvarla(x)
    assert (np.mod(y, 10) == 0).all()
    assert np.abs(y - x).max() <= 5 + 1e-9
    assert y.tolist() == [0.0, 0.0, 10.0, 10.0, 20.0, 12350.0, 28080.0]


def test_sunum_tablosu_10_tl_ve_ham_degismez(sonuc):
    ham_kopya = sonuc.copy()
    s = hesapla.sunum_tablosu(sonuc)
    for c in hesapla.YUVARLANACAK:
        assert (np.mod(s[c], 10) == 0).all(), c
        assert np.abs(s[c] - sonuc[c]).max() <= 5 + 1e-9, c
    pd.testing.assert_frame_equal(sonuc, ham_kopya)          # sunum, ham tabloyu değiştirmez
    assert (s["kira_payi"] == sonuc["kira_payi"]).all()       # oranlar yuvarlanmaz


def test_dosyalar_yazilir_ve_ham_saklanir(sonuc, dokum, tmp_path):
    yol = hesapla.yaz(sonuc, dokum, tmp_path)
    csv = pd.read_csv(yol["csv"])
    assert len(csv) == 81
    for c in hesapla.SONUC_SUTUNLARI:
        assert c in csv.columns
    np.testing.assert_allclose(csv["net_aylik"], sonuc["net_aylik"], rtol=1e-12)       # ham değer korunur
    assert (np.mod(csv["net_aylik_10"], 10) == 0).all()
    x = pd.ExcelFile(yol["xlsx"])
    assert {"Sunum (10 TL)", "Ham", "Notlar"} <= set(x.sheet_names)
    sunum, ham = x.parse("Sunum (10 TL)"), x.parse("Ham")
    assert len(sunum) == len(ham) == 81
    assert (np.mod(sunum["net_aylik"], 10) == 0).all()
    np.testing.assert_allclose(ham["net_aylik"], sonuc["net_aylik"], rtol=1e-9)
    d = pd.read_csv(yol["dokum"])
    assert len(d) == 81 * 43 and "tutar_tl_10" in d.columns


# ---------------------------------------------------------------------------------------------
# Belirlilik, v1 sınırı
# ---------------------------------------------------------------------------------------------
def test_deterministik(kira, fiyatlar, sonuc, dokum):
    s2, d2 = hesapla.hesapla(kira, fiyatlar=fiyatlar)
    pd.testing.assert_frame_equal(sonuc, s2, check_exact=True)
    pd.testing.assert_frame_equal(dokum, d2, check_exact=True)


def test_kira_oku_dosyasi_olmayan_yol_hata(tmp_path):
    with pytest.raises(hesapla.HesapHatasi):
        hesapla.kira_oku(tmp_path / "yok" / "kira.csv")


def test_kisi_sayisi_v1_sinirli(kira, fiyatlar):
    for n in (0, 2, 4):
        with pytest.raises(NotImplementedError):
            hesapla.hesapla(kira, kisi_sayisi=n, fiyatlar=fiyatlar)


def test_fiyatsiz_hesap_sessizce_tahmin_yazmaz(kira, tmp_path):
    """Fiyat dosyası/parametresi yoksa hesap durmalı (FiyatKaynagiYok), uydurma değerle devam etmemeli."""
    bos = tmp_path / "yok.csv"
    with pytest.raises(sepet.FiyatKaynagiYok):
        hesapla.hesapla(kira, fiyatlar=sepet.ek_fiyatlari_oku(bos))


# ---------------------------------------------------------------------------------------------
# Sonuç düzeyi (gerçek fiyat gerekir)
# ---------------------------------------------------------------------------------------------
@gercek_fiyat
def test_istanbul_agriden_pahali(sonuc):
    s = sonuc.set_index("il")
    assert s.loc["İstanbul", "net_aylik"] > s.loc["Ağrı", "net_aylik"]
    assert s.loc["İstanbul", "brut_aylik"] > s.loc["Ağrı", "brut_aylik"]


@gercek_fiyat
def test_kira_payi_yuzde_10_70(sonuc):
    """Her ilde kira payı (kira / net) %10-%70. Dışındaysa başarısız olur; neden raporlanır (aşağıdaki mesaj)."""
    dis = sonuc[(sonuc["kira_payi"] < 0.10) | (sonuc["kira_payi"] > 0.70)]
    mesaj = "; ".join(f"{r.il} %{r.kira_payi * 100:.1f} (kira {r.kira:,.0f} TL, net {r.net_aylik:,.0f} TL, kaynak {r.kira_kaynagi})"
                      for r in dis.itertuples())
    assert dis.empty, (f"Kira payı %10-%70 dışında {len(dis)} il: {mesaj}. Olası neden: TCMB birim kira aykırı değeri, "
                       f"model kira tahmini ya da gıda/diğer kalemlerin eksik/fazla hesabı.")


@gercek_fiyat
def test_gercek_fiyat_dosyasindan_calisiyor(sonuc):
    assert 15_000 < sonuc["net_aylik"].median() < 150_000, "net medyanı beklenen büyüklük mertebesinde değil"


# ---------------------------------------------------------------------------------------------
# karsilastir
# ---------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def maas_csv(sonuc, dokum, tmp_path_factory):
    d = tmp_path_factory.mktemp("maas")
    yol = hesapla.yaz(sonuc, dokum, d)
    return karsilastir.maas_oku(yol["csv"])


@pytest.fixture(scope="module")
def kars(maas_csv):
    return karsilastir.karsilastir(maas_csv)


def test_korelasyon_bilinen_degerler():
    a = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
    r = karsilastir.korelasyon(a, a * 3)
    assert r["spearman_rho"] == pytest.approx(1.0)
    assert r["pearson_r_log"] == pytest.approx(1.0)
    r2 = karsilastir.korelasyon(a, 1.0 / a)
    assert r2["spearman_rho"] == pytest.approx(-1.0)
    assert r2["pearson_r_log"] == pytest.approx(-1.0)


def test_bolge_endeksi_nufus_agirlikli():
    maas = pd.DataFrame({"plaka": [1, 2, 3], "ibbs2": ["A", "A", "B"], "x": [10.0, 30.0, 20.0]})
    ag = pd.Series({1: 1.0, 2: 3.0, 3: 4.0})
    e = karsilastir.bolge_endeksi(maas, "x", ag)
    tr = (10 * 1 + 30 * 3 + 20 * 4) / 8                 # 25
    assert e["A"] == pytest.approx((10 * 1 + 30 * 3) / 4 / tr * 100)   # 25 -> 100
    assert e["B"] == pytest.approx(20 / tr * 100)
    assert np.average([e["A"], e["B"]], weights=[4, 4]) == pytest.approx(100.0)


def test_bolge_endeksi_26_bolge(kars):
    t = kars["bsgp"]["tablo"]
    assert len(t) == 26 and kars["bsgp"]["bolge_sayisi"] == 26
    assert t["bsgp_genel"].notna().all()
    toplam = np.average(t["net_endeksi"], weights=t["nufus"])
    assert toplam == pytest.approx(100.0, abs=1e-6)       # nüfus ağırlıklı ortalama TR=100


def test_korelasyonlar_gecerli_aralikta(kars):
    for ad, c in kars["bsgp"]["korelasyon"].items():
        assert c["n"] == 26, ad
        assert -1 <= c["spearman_rho"] <= 1 and -1 <= c["pearson_r_log"] <= 1, ad
    # ölçekleme BSGP'den geldiği için bu bileşen çok yüksek (kısmen döngüsel); alt sınır savunur
    assert kars["bsgp"]["korelasyon"]["bsgp_olcekli_kalemler"]["spearman_rho"] > 0.8


def test_asgari_ucret_sayimi(maas_csv, kars):
    a = kars["asgari"]
    assert a["net_asgari"] == pytest.approx(28075.5)
    assert a["ust_il_sayisi"] == int((maas_csv["net_aylik"] > 28075.5).sum())
    assert len(a["ust_iller"]) + len(a["alt_iller"]) == 81


def test_turkis_oran_ankara(maas_csv, kars):
    t = kars["turkis"]
    ankara = float(maas_csv.loc[maas_csv["plaka"] == 6, "net_aylik"].iloc[0])
    assert t["il"] == "Ankara"
    assert t["dis"] == pytest.approx(50998.76)
    assert t["oran"] == pytest.approx(ankara / 50998.76)
    assert t["esik_icinde"] == (abs(t["oran"] - 1) <= 0.25)
    assert sum(t["kalemler"].values()) == pytest.approx(t["bizim_ara_toplam"], rel=1e-9)


@gercek_fiyat
@pytest.mark.xfail(strict=True, reason="Önceden konan +-%25 Türk-İş ölçütü sağlanmıyor (Ankara oranı ~0,673, fark ~-%33); "
                                       "dışarıdan doğrulanmadı, eşik gevşetilmedi")
def test_turkis_esik_yuzde25_disaridan_dogrulanmadi(kars):
    """Önceden konan ölçüt: Ankara neti Türk-İş bekâr çalışan tutarının +-%25'i içinde olmalı (config esik_oran).

    Şu an SAĞLANMIYOR. Ölçüt gevşetilmedi: sonuç 'dışarıdan doğrulanmadı' diye sunulur ve bu test bunu görünür ve
    kalıcı kılar. strict=True: oran eşiğe girerse (hesap ya da veri değişince) XPASS(strict) ile kırılır; o zaman bu
    işaret ve docs/KARSILASTIRMA.md'deki 'doğrulanmadı' ifadesi kaldırılmalıdır.
    """
    esik = karsilastir.config_oku()["esik_oran"]
    assert esik == 0.25                                   # eşik gevşetilirse test de kırılır
    assert abs(kars["turkis"]["oran"] - 1) <= esik


@gercek_fiyat
def test_turkis_buyukluk_mertebesi(kars):
    """Dış değerle aynı mertebe: eşik dışı olsa bile 0,25-4 katı aralığında kalmalı (aksi hâlde hata göstergesi)."""
    assert 0.25 < kars["turkis"]["oran"] < 4.0


def test_sgk_tablosu(kars):
    s = kars["sgk"]
    assert s["n"] == 81 and s["yil"] == 2025
    assert s["tablo"]["oran"].between(0.05, 50).all()
    assert -1 <= s["spearman_rho"] <= 1


def test_markdown_uretilir_ve_bolumler_var(maas_csv, kars):
    md = karsilastir.md_uret(maas_csv, kars, karsilastir.config_oku())
    for baslik in ("## 1. Türk-İş", "## 2. TÜİK BSGP", "kısmen bağımsız", "## 3. Net asgari ücret", "## 4. SGK 2025",
                   "Yıl farkı", "## 5. TÜİK GYKA"):
        assert baslik in md, baslik
    assert not re.search(r"\bnan\b", md.lower())


# ---------------------------------------------------------------------------------------------
# Dış değer hesaba girmiyor
# ---------------------------------------------------------------------------------------------
HESAP_MODULLERI = ["hesapla", "sepet", "vergi", "kira", "market", "veri", "anahtar", "hane"]
DIS_DEGERLER = ["50998", "128690", "39507", "karsilastirma", "karsilastir"]


def test_dis_deger_hesaba_girmiyor_kaynak_taramasi():
    """Hesap zincirindeki modüller karşılaştırma modülünü ya da dış değerleri (Türk-İş tutarları) hiç anmaz."""
    for m in HESAP_MODULLERI:
        kaynak = (KOK / "gecim81" / f"{m}.py").read_text(encoding="utf-8")
        govde = [s for s in kaynak.splitlines() if not s.lstrip().startswith(("#", '"""'))]
        for d in DIS_DEGERLER:
            # hesapla.py başlık yorumunda karsilastir.py'den söz edebilir; kodda import ya da dosya yolu olmamalı
            kod = [s for s in govde if d in s and ("import" in s or "yaml" in s or "open(" in s or d.isdigit())]
            assert not kod, f"{m}.py dış değere dokunuyor ({d}): {kod}"


def test_dis_deger_hesaba_girmiyor_yapilandirma_degisince(kira, fiyatlar, sonuc, tmp_path, monkeypatch):
    """Türk-İş tutarını 10 kat büyütüp hesabı yeniden çalıştırırım: net ve brüt aynı kalır, yalnızca oran değişir.
    Hesap boyunca config/karsilastirma.yaml dosyası açılmaz."""
    import builtins
    import yaml
    cfg = karsilastir.config_oku()
    cfg2 = yaml.safe_load(yaml.safe_dump(cfg))
    cfg2["turkis"]["bekar_calisan_yasama_maliyeti_tl"] = cfg["turkis"]["bekar_calisan_yasama_maliyeti_tl"] * 10
    cfg2["turkis"]["dort_kisi_gida_tl"] = 1.0
    yol = tmp_path / "karsilastirma_degisik.yaml"
    yol.write_text(yaml.safe_dump(cfg2, allow_unicode=True), encoding="utf-8")

    acilan = []
    gercek_open = builtins.open

    def izleyen_open(dosya, *a, **k):
        acilan.append(str(dosya))
        return gercek_open(dosya, *a, **k)

    monkeypatch.setattr(builtins, "open", izleyen_open)
    yeni, _ = hesapla.hesapla(kira, fiyatlar=fiyatlar)
    monkeypatch.undo()
    assert not [a for a in acilan if "karsilastirma" in a], "hesap karşılaştırma yapılandırmasını okudu"
    pd.testing.assert_frame_equal(yeni, sonuc)            # dış değer değişince sonuç bayt bayt aynı

    # karşılaştırma ise dış değerle birlikte değişir (karşılaştırma gerçekten dış değeri kullanıyor)
    a = karsilastir.turkis(yeni, cfg)
    b = karsilastir.turkis(yeni, cfg2)
    assert b["bizim_net"] == a["bizim_net"]
    assert b["oran"] == pytest.approx(a["oran"] / 10)
    assert yol.exists()


# ---------------------------------------------------------------------------------------------
# Duyarlılık
# ---------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def duy(kira, fiyatlar):
    from gecim81 import duyarlilik
    return duyarlilik, duyarlilik.senaryolar(kira, fiyatlar=fiyatlar)


def _satir(d, kod):
    return d.set_index("kod").loc[kod]


def test_duyarlilik_taban_hesapla_ile_ayni(duy, sonuc):
    _, d = duy
    t = _satir(d, "taban")
    assert t["ankara_net"] == pytest.approx(float(sonuc.loc[sonuc["plaka"] == 6, "net_aylik"].iloc[0]), rel=1e-12)
    assert t["ulusal_ortanca_net"] == pytest.approx(float(sonuc["net_aylik"].median()), rel=1e-12)


def test_duyarlilik_kira_dogrusal(duy, sonuc):
    """Kira x1,1 -> net, kira TL'sinin %10'u x1,05 kadar artar (kira başka kaleme çapa değildir)."""
    _, d = duy
    kira_tl = float(sonuc.loc[sonuc["plaka"] == 6, "kira"].iloc[0])
    assert _satir(d, "kira+%10")["ankara_fark_tl"] == pytest.approx(0.10 * kira_tl * 1.05, rel=1e-9)
    assert _satir(d, "kira-%10")["ankara_fark_tl"] == pytest.approx(-0.10 * kira_tl * 1.05, rel=1e-9)


def test_duyarlilik_yalniz_gida_kalemi(duy, sonuc):
    _, d = duy
    gida = float(sonuc.loc[sonuc["plaka"] == 6, "gida"].iloc[0])
    assert _satir(d, "gida_yalniz+%10")["ankara_fark_tl"] == pytest.approx(0.10 * gida * 1.05, rel=1e-9)
    # göreli kalemler gıdaya çapalı: tam gıda senaryosu yalnız gıda kalemi senaryosundan büyük oynatır
    assert abs(_satir(d, "gida+%10")["ankara_fark_tl"]) > abs(_satir(d, "gida_yalniz+%10")["ankara_fark_tl"])
    assert _satir(d, "gida+%10")["ankara_fark_tl"] == pytest.approx(-_satir(d, "gida-%10")["ankara_fark_tl"], rel=1e-9)


def test_duyarlilik_ulasim_orani_formulu(duy, sonuc):
    """Ulaşım HBS oranıyla doğrusaldır: oran 0,494 -> 0,383 iken ulaşım x 0,383/0,494 olur."""
    dz, d = duy
    oran = sepet.gorece_oranlar()["ulasim"]
    ulasim = float(sonuc.loc[sonuc["plaka"] == 6, "ulasim"].iloc[0])
    beklenen = ulasim * (dz.ULASIM_ORANI_ALT / oran - 1.0) * 1.05
    assert _satir(d, "ulasim_0383")["ankara_fark_tl"] == pytest.approx(beklenen, rel=1e-9)
    assert _satir(d, "ulasim_0383")["ankara_fark_tl"] < 0


def test_oran_ustune_yaz_varsayilan_hesabi_degistirmez(kira, fiyatlar):
    kt = kira[["plaka", "kira_m2"]]
    _, a = sepet.il_sepeti(kt, fiyatlar=fiyatlar)
    _, b = sepet.il_sepeti(kt, fiyatlar=fiyatlar, oran_ustune_yaz=None)
    pd.testing.assert_frame_equal(a, b)
    with pytest.raises(sepet.SepetHatasi):
        sepet.il_sepeti(kt, fiyatlar=fiyatlar, oran_ustune_yaz={"yok_boyle_kalem": 1.0})


@gercek_fiyat
def test_duyarlilik_gida_ceyrekleri_sirali(duy):
    _, d = duy
    t, p25, p75 = (_satir(d, k)["ankara_net"] for k in ("taban", "gida_P25", "gida_P75"))
    assert p25 < t < p75
    assert _satir(d, "gida_P25")["ulusal_ortanca_net"] < _satir(d, "taban")["ulusal_ortanca_net"] \
        < _satir(d, "gida_P75")["ulusal_ortanca_net"]


def test_duyarlilik_bolumu_markdownda(maas_csv, kars, duy):
    _, d = duy
    sonuc_k = dict(kars, duyarlilik=d)
    md = karsilastir.md_uret(maas_csv, sonuc_k, karsilastir.config_oku())
    assert "## 6. Duyarlılık" in md and "P25" in md and "0,383" in md
    assert not re.search(r"\bnan\b", md.lower())


# ---------------------------------------------------------------------------------------------
# Kira modeli seçiminin net etkisi (satış fiyatı olmayan model-tahminli iller)
# ---------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def kira_etkisi(kira, fiyatlar):
    from gecim81 import duyarlilik, kira as kira_modulu
    if not kira_modulu.SECIM_JSON.exists():
        pytest.skip("cikti/kira_secim.json yok: kira deneyi çalıştırılmadı")
    return duyarlilik.kira_modeli_etkisi(kira, fiyatlar=fiyatlar)


def test_kira_modeli_etkisi_iller_ve_dogrusallik(kira_etkisi, sonuc):
    import json
    from gecim81 import kira as kira_modulu
    secim = json.loads(kira_modulu.SECIM_JSON.read_text(encoding="utf-8"))["secim"]["satis_yok"]
    assert sorted(kira_etkisi["plaka"]) == sorted(secim["iller"])            # tam o 5 il
    alan = float(sepet.yukle_config()["konut"]["alan_m2"])
    assert alan == 50.0
    fark_m2 = kira_etkisi["kira_m2_b3"] - kira_etkisi["kira_m2_secilen"]
    # kira doğrusal girer: net farkı = m2 farkı x alan x 1,05
    prim = float(sepet.kucuk_daire_primi_il(sepet.yukle_config(), ["TR10"])[0])   # ulusal prim (kullanıcı kararı 1,10)
    assert kira_etkisi["net_fark_tl"].to_numpy() == pytest.approx((fark_m2 * alan * 1.05 * prim).to_numpy(), rel=1e-9)
    # taban net, hesapla çıktısıyla aynı
    s = sonuc.set_index("plaka")
    for r in kira_etkisi.itertuples():
        assert r.net_secilen == pytest.approx(float(s.loc[r.plaka, "net_aylik"]), rel=1e-12)
        assert r.net_alt90 <= r.net_secilen <= r.net_ust90


def test_kira_modeli_etkisi_buyuklugu_belgedeki_sayiyla_tutarli(kira_etkisi):
    """Belgede 'model seçimi neti en çok yaklaşık 1.100 TL oynatır' yazar; gerçek en büyük fark bu bandın içinde olmalı,
    aralık (net_alt90-net_ust90) ise model seçiminden geniş kalmalı (aralığı öne çıkarma gerekçesi)."""
    mx = kira_etkisi["net_fark_tl"].abs().max()
    assert 800 < mx < 1200
    genislik = kira_etkisi["net_ust90"] - kira_etkisi["net_alt90"]
    sapma = kira_etkisi["net_fark_tl"].abs()
    assert (genislik[sapma > 100] > sapma[sapma > 100]).all()


def test_kira_modeli_bolumu_markdownda(maas_csv, kars, kira_etkisi):
    md = karsilastir.md_uret(maas_csv, dict(kars, kira_modeli=kira_etkisi), karsilastir.config_oku())
    assert "### 6.1 Kira modeli seçimi" in md and "Tunceli" in md and "net_alt90" in md
    assert not re.search(r"\bnan\b", md.lower())


def test_turkis_basarisizligi_markdownda_gorunur(maas_csv, kars):
    """Ölçüt sağlanmıyorsa belge bunu 'dışarıdan doğrulanmadı' diye açıkça yazar."""
    md = karsilastir.md_uret(maas_csv, kars, karsilastir.config_oku())
    if not kars["turkis"]["esik_icinde"]:
        assert "dışarıdan doğrulanmadı" in md
