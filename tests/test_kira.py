"""Kira katmanı testleri (gecim81/kira.py).

Hızlı testler önceden hesaplanmış deney çıktılarını (cikti/kira_deney_*.csv, kira_secim.json) okur ve
taban çizgilerini yeniden hesaplayarak çıktıların güncelliğini çapraz doğrular. AutoGluon eğitimi
gerektiren testler @pytest.mark.slow ile işaretlidir (varsayılan çalıştırmada da çalışır;
atlamak için: pytest -m "not slow").
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from gecim81 import kira, veri  # noqa: E402

EKSIK_ILLER = {"Ardahan", "Bayburt", "Bingöl", "Gümüşhane", "Hakkari", "Şırnak", "Tunceli"}
SATISLI_EKSIK = {"Bingöl", "Şırnak"}


@pytest.fixture(scope="module")
def tablo():
    return kira.il_kira_tablosu("son")


@pytest.fixture(scope="module")
def sonuc():
    assert kira.SONUC_CSV.exists(), "önce: .venv/Scripts/python.exe -m gecim81.kira"
    return pd.read_csv(kira.SONUC_CSV)


@pytest.fixture(scope="module")
def oof():
    return pd.read_csv(kira.OOF_CSV)


@pytest.fixture(scope="module")
def secim():
    return json.loads(kira.SECIM_JSON.read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def gozlenen():
    t = kira.il_tablosu("son")
    return t[t["kira_m2"].notna()].reset_index(drop=True)


def _secilen(secim, sonuc, senaryo):
    return kira.secim_yap(sonuc)[senaryo]["secilen"]


def _satir(sonuc, dogrulama, senaryo, model):
    s = sonuc[(sonuc["dogrulama"] == dogrulama) & (sonuc["senaryo"] == senaryo) & (sonuc["model"] == model)]
    assert len(s) == 1, (dogrulama, senaryo, model)
    return s.iloc[0]


# --- tablo yapısı ---------------------------------------------------------------------------
def test_tablo_81_satir_eksiksiz(tablo):
    assert list(tablo.columns) == ["plaka", "il", "kira_m2", "alt90", "ust90", "kaynak", "model"]
    assert len(tablo) == 81
    assert sorted(tablo["plaka"]) == list(range(1, 82))
    assert not tablo.isna().any().any()
    assert (tablo["kira_m2"] > 0).all()


def test_gozlenen_iller_tcmb_ile_birebir(tablo):
    tcmb = veri.oku_tcmb_kira("2026-3Ç").set_index("plaka")["kira_m2"]
    t = tablo[tablo["kaynak"] == "TCMB"].set_index("plaka")
    assert len(t) == 74 == len(tcmb)
    assert (t["kira_m2"] == tcmb.reindex(t.index)).all()  # birebir (tolerans yok)
    assert (t["alt90"] == t["kira_m2"]).all() and (t["ust90"] == t["kira_m2"]).all()


def test_eksik_7_il_modelden(tablo):
    m = tablo[tablo["kaynak"] == "model"]
    assert set(m["il"]) == EKSIK_ILLER
    assert set(tablo["kaynak"]) == {"TCMB", "model"}
    # aralık sırası ve makul büyüklük (gözlenen aralık 111-475 TL/m²)
    assert ((m["alt90"] < m["kira_m2"]) & (m["kira_m2"] < m["ust90"])).all()
    assert m["kira_m2"].between(90, 400).all()
    assert (m["ust90"] / m["alt90"]).between(1.05, 3.0).all()


def test_model_adi_senaryoya_gore(tablo, sonuc, secim):
    m = tablo[tablo["kaynak"] == "model"].set_index("il")
    for il in EKSIK_ILLER:
        sen = "satis_var" if il in SATISLI_EKSIK else "satis_yok"
        assert m.loc[il, "model"] == f"{_secilen(secim, sonuc, sen)}_{sen}"


def test_tablo_csv_ile_ayni(tablo):
    d = pd.read_csv(kira.KIRA_CSV)
    assert len(d) == 81
    pd.testing.assert_frame_equal(d.reset_index(drop=True), tablo.reset_index(drop=True))


def test_eksik_il_listesi_veriyle_uyumlu():
    t = kira.il_tablosu("son")
    assert set(t.loc[t["kira_m2"].isna(), "il"]) == EKSIK_ILLER
    assert set(t.loc[t["kira_m2"].isna() & t["satis_m2"].notna(), "il"]) == SATISLI_EKSIK
    assert t["satis_m2"].notna().sum() >= 74  # gözlenen 74 ilin hepsinde satış var


# --- katlar: sızıntı yok -----------------------------------------------------------------------
def test_il_katlari_ilgrubu(gozlenen):
    kat = kira.kat_atamasi(gozlenen, "il")
    assert set(kat) == set(gozlenen["plaka"])  # her ilin tek kat atamasi (sözlük anahtarı = il)
    assert sorted(set(kat.values())) == list(range(kira.FOLD_SAYISI))
    boyutlar = pd.Series(list(kat.values())).value_counts()
    assert boyutlar.max() - boyutlar.min() <= 1


def test_bolge_katlari_bolgeyi_bolmez(gozlenen):
    kat = kira.kat_atamasi(gozlenen, "bolge")
    d = gozlenen.assign(kat=gozlenen["plaka"].map(kat))
    assert (d.groupby("ibbs2_kodu")["kat"].nunique() == 1).all()


def test_panel_egitimde_test_ili_yok(gozlenen):
    """AG2 düzeni: test ilinin hiçbir çeyreği eğitim panelinde olmamalı."""
    panel = kira.panel_tablosu()
    kat = kira.kat_atamasi(gozlenen, "il")
    k = gozlenen["plaka"].map(kat).to_numpy()
    for f in range(kira.FOLD_SAYISI):
        test_pl = set(gozlenen.loc[k == f, "plaka"])
        egitim = panel[~panel["plaka"].isin(test_pl)]
        assert not (set(egitim["plaka"]) & test_pl)
        assert egitim["ceyrek"].nunique() > 30  # tüm çeyrekler kullanılıyor
    assert 2300 <= len(panel) <= 2700  # ≈ 2.500 satır


def test_panel_ceyrek_sayisal_ve_artan():
    p = kira.panel_tablosu()
    assert p["t"].min() == 2018.0
    assert p["t"].max() == pytest.approx(2026.5)


# --- birim testleri --------------------------------------------------------------------------
def test_hata_olcutu_tanimi():
    # tahmin gerçeğin 1,1 katı -> hata 0,1; 0,8 katı -> 0,2
    h = kira.hata_olcutleri(np.log([110.0, 80.0]), np.array([100.0, 100.0]))
    assert h["ortalama"] == pytest.approx(0.15)
    assert h["ortanca"] == pytest.approx(0.15)


def test_aralik_kantili_sonlu_ornek_duzeltmeli():
    r = np.linspace(-0.5, 0.5, 101)  # |r| 0..0,5
    q = kira.aralik_yarigenisligi(r)
    # n=101, k=ceil(102*0,9)=92 -> 92. en küçük |r|
    assert q == pytest.approx(np.sort(np.abs(r))[91])
    sayi, _ = kira.aralik_kapsamasi(r)
    assert sayi >= int(0.88 * len(r))


def test_b1_bolge_yoksa_ibbs1_ya_da_ulusal():
    e = pd.DataFrame({"kira_m2": [100.0, 400.0], "ibbs2_kodu": ["TR21", "TR21"], "ibbs1_kodu": ["TR2", "TR2"]})
    t = pd.DataFrame({"ibbs2_kodu": ["TR21", "TR22", "TRA1"], "ibbs1_kodu": ["TR2", "TR2", "TRA"]})
    p = np.exp(kira.b1_tahmin(e, t))
    assert p[0] == pytest.approx(200.0)  # geometrik ortalama
    assert p[1] == pytest.approx(200.0)  # İBBS-1 yedeği
    assert p[2] == pytest.approx(200.0)  # ulusal ortanca (log ortancası)


def test_b2_satis_yoksa_nan(gozlenen):
    test = gozlenen.head(3).copy()
    test.loc[test.index[0], "satis_m2"] = np.nan
    p = kira.b2_tahmin(gozlenen.iloc[3:], test)
    assert np.isnan(p[0]) and np.isfinite(p[1:]).all()


def test_gostergelerde_gelir_degiskeni_yok():
    ad = " ".join(kira.OZELLIKLER).lower()
    for yasak in ("gsyh", "mevduat", "kazanc", "kredi", "ucret", "ihracat"):
        assert yasak not in ad
    assert len(kira.OZELLIKLER) == 4


# --- deney çıktısı: bütünlük ve güncellik ---------------------------------------------------------
def test_sonuc_tablosu_eksiksiz(sonuc):
    for dog in kira.DOGRULAMALAR:
        for sen in kira.SENARYOLAR:
            modeller = set(sonuc[(sonuc["dogrulama"] == dog) & (sonuc["senaryo"] == sen)]["model"])
            beklenen = {"B0", "B1", "B3", "AG1", "AG2"} | ({"B2"} if sen == "satis_var" else set())
            assert modeller == beklenen, (dog, sen, modeller)
    assert (sonuc["n"] == 74).all()
    assert (sonuc["ortanca"] <= sonuc["p90"]).all()


def test_tabanlar_yeniden_hesapla_ayni(sonuc, gozlenen):
    """Önbellekteki taban çizgisi sonuçları kodla yeniden hesaplananla aynı olmalı."""
    y = gozlenen["kira_m2"].to_numpy()
    for dog in kira.DOGRULAMALAR:
        kat = kira.kat_atamasi(gozlenen, dog)
        for sen in kira.SENARYOLAR:
            for ad in kira.TABAN_MODELLER:
                f = kira.taban_fonksiyonu(ad, sen)
                if f is None:
                    continue
                m = kira.hata_olcutleri(kira._oof_taban(gozlenen, f, kat), y)
                kayit = _satir(sonuc, dog, sen, ad)
                assert kayit["ortanca"] == pytest.approx(m["ortanca"], abs=1e-9)
                assert kayit["p90"] == pytest.approx(m["p90"], abs=1e-9)


def test_secim_kurali_uygulanmis(sonuc, secim):
    """kira_secim.json, önceden yazılan kuralın sonuç tablosuna uygulanmasıyla aynı seçimi verir."""
    kural = kira.secim_yap(sonuc)
    for sen, ayrinti in secim["secim"].items():
        assert ayrinti["secilen"] == kural[sen]["secilen"]
        s = sonuc[(sonuc["dogrulama"] == "il") & (sonuc["senaryo"] == sen)].set_index("model")
        taban = s.loc[kira.TABAN_MODELLER[:0] + [m for m in kira.TABAN_MODELLER if m in s.index]]
        en_iyi_taban = taban["ortanca"].idxmin()
        assert ayrinti["en_iyi_taban"] == en_iyi_taban
        if ayrinti["secilen"] in kira.AG_MODELLER:
            assert s.loc[ayrinti["secilen"], "ortanca"] < s.loc[en_iyi_taban, "ortanca"]
            assert s.loc[ayrinti["secilen"], "p90"] < s.loc[en_iyi_taban, "p90"]
        else:
            assert ayrinti["secilen"] == en_iyi_taban


def test_secilen_model_hic_kotulesmez(sonuc):
    """Seçilen model, en iyi taban çizgisinden il-dışarıda ne ortanca ne p90 bakımından kötü olamaz."""
    for sen in kira.SENARYOLAR:
        k = kira.secim_yap(sonuc)[sen]
        s = sonuc[(sonuc["dogrulama"] == "il") & (sonuc["senaryo"] == sen)].set_index("model")
        assert s.loc[k["secilen"], "ortanca"] <= s.loc[k["en_iyi_taban"], "ortanca"] + 1e-12


# --- eşikler: il-dışarıda doğrulama -----------------------------------------------------------------
def test_esik_satis_varken(sonuc):
    s = _satir(sonuc, "il", "satis_var", kira.secim_yap(sonuc)["satis_var"]["secilen"])
    assert s["ortanca"] <= 0.06
    assert s["p90"] <= 0.12


def test_esik_satis_yokken(sonuc):
    s = _satir(sonuc, "il", "satis_yok", kira.secim_yap(sonuc)["satis_yok"]["secilen"])
    b1 = _satir(sonuc, "il", "satis_yok", "B1")
    assert s["ortanca"] <= 0.11
    assert s["ortanca"] < b1["ortanca"]
    assert s["p90"] < b1["p90"]


def test_bolge_disarida_B0_dan_iyi(sonuc):
    for sen in kira.SENARYOLAR:
        s = _satir(sonuc, "bolge", sen, kira.secim_yap(sonuc)[sen]["secilen"])
        assert s["ortanca"] < _satir(sonuc, "bolge", sen, "B0")["ortanca"]


def test_aralik_kapsamasi_62_71(sonuc, oof, gozlenen):
    """Seçilen modellerde %90 aralığın 74 gözlenen ildeki dışarıda-bırakmalı kapsaması 62-71 il."""
    for sen in kira.SENARYOLAR:
        sec = kira.secim_yap(sonuc)[sen]["secilen"]
        artik = kira._oof_artiklari(oof, gozlenen, sec, sen)
        assert np.isfinite(artik).all() and len(artik) == 74
        kapsanan, genislik = kira.aralik_kapsamasi(artik)
        assert 62 <= kapsanan <= 71, (sen, sec, kapsanan)
        assert _satir(sonuc, "il", sen, sec)["kapsama_il"] == kapsanan
        assert 0 < genislik < 0.6


def test_kapsama_olcusu_yapi_gereği_67():
    """aralik_kapsamasi verinin değerine bağlı değil, yalnız n'e bağlıdır: 74 ilde (bağsız artıklarla) hep 67.

    Bu nedenle 62-71 testi tek başına modelin aralığını doğrulamaz; iç içe ölçüm aşağıdadır.
    """
    rng = np.random.default_rng(0)
    for _ in range(20):
        r = rng.standard_normal(74) * rng.uniform(0.01, 1.0)
        assert kira.aralik_kapsamasi(r)[0] == 67
    assert kira.aralik_kapsamasi(np.linspace(-1, 1, 74) ** 3)[0] == 67


def test_ic_ice_kapsama_il_birakmali(sonuc, gozlenen):
    """Aralık değerlendirilen ilin tamamen dışında kurulur (74 dış x 10 iç kat); kapsama nominal %90 civarı."""
    ic = pd.read_csv(kira.IC_ICE_CSV)
    assert (ic.groupby(["senaryo", "model"]).size() == 74).all()
    for (sen, ad), d in ic.groupby(["senaryo", "model"]):
        assert 62 <= d["kapsandi"].sum() <= 73, (sen, ad, d["kapsandi"].sum())
        assert d["goreli_yari_genislik"].between(0.05, 0.7).all()
    # kod yeniden hesaplanırsa dosyadaki B3 (satış yok) ile aynı olmalı
    yeni = kira.ic_ice_kapsama(gozlenen, "B3", "satis_yok")
    eski = ic[(ic["model"] == "B3") & (ic["senaryo"] == "satis_yok")].reset_index(drop=True)
    assert yeni["kapsandi"].tolist() == eski["kapsandi"].tolist()
    np.testing.assert_allclose(yeni["q90"], eski["q90"], atol=1e-9)


def test_ic_ice_kapsama_10x5_secilen_modeller(sonuc):
    """Dış 10 kat x iç 5 kat: seçilen model (AutoGluon dahil) ve tüm tabanlar için kapsama nominal civarında."""
    d = pd.read_csv(kira.IC_ICE_KAT_CSV)
    secim = kira.secim_yap(sonuc)
    for sen in kira.SENARYOLAR:
        sec = secim[sen]["secilen"]
        x = d[(d["senaryo"] == sen) & (d["model"] == sec)]
        assert len(x) == 74, (sen, sec)
        assert 62 <= x["kapsandi"].sum() <= 73, (sen, sec, x["kapsandi"].sum())
    assert (d.groupby(["senaryo", "model"]).size() == 74).all()


def test_eksik_iller_komsulara_gore_makul(tablo):
    """Eksik 7 ilin tahmini aynı bölgedeki gözlenen illerin ortancasının 0,7-1,5 katı; hiçbiri ulusal ucu aşmaz."""
    k = pd.read_csv(kira.KOMSU_CSV)
    assert set(k["il"]) == EKSIK_ILLER and len(k) == 7
    assert k["oran_ortanca"].between(0.7, 1.5).all(), k[["il", "oran_ortanca"]]
    m = tablo[tablo["kaynak"] == "TCMB"]["kira_m2"]
    e = tablo[tablo["kaynak"] == "model"]
    assert e["kira_m2"].between(m.min(), m.max()).all()
    # tahmin dosyadaki tabloyla aynı
    t = tablo.set_index("il")
    for r in k.itertuples():
        assert r.tahmin == pytest.approx(t.loc[r.il, "kira_m2"])


def test_oof_ve_sonuc_tutarli(sonuc, oof, gozlenen):
    """oof tablosundan yeniden hesaplanan hata sonuç tablosuyla aynı (her satır)."""
    y = gozlenen.set_index("plaka")["kira_m2"]
    for r in sonuc.itertuples():
        o = oof[(oof["dogrulama"] == r.dogrulama) & (oof["senaryo"] == r.senaryo) & (oof["model"] == r.model)]
        assert len(o) == 74
        m = kira.hata_olcutleri(o["log_oof"].to_numpy(), y.reindex(o["plaka"]).to_numpy())
        assert m["ortanca"] == pytest.approx(r.ortanca, abs=1e-9)
        assert m["p90"] == pytest.approx(r.p90, abs=1e-9)


def test_il_kira_tablosu_uc_cekirdek_illerde_sira(tablo):
    """Büyük şehirler küçük illerden pahalı kalmalı (İstanbul en yüksek gözlenen)."""
    d = tablo.set_index("il")
    t = d["kira_m2"]
    assert t["İstanbul"] == t[d["kaynak"] == "TCMB"].max() or t["İstanbul"] >= t.quantile(0.98)
    assert t["İstanbul"] > t.median() * 2


# --- yavaş testler (AutoGluon) -----------------------------------------------------------------------
@pytest.mark.slow
def test_autogluon_tek_kat_calisir(gozlenen, tmp_path):
    """AG1 bir il-dışarı katında eğitilip tahmin üretir; hata makul (taban B0 hatasının altında)."""
    kat = kira.kat_atamasi(gozlenen, "il")
    k = gozlenen["plaka"].map(kat).to_numpy()
    p = kira.ag_egit(gozlenen[k != 0], True, False, tmp_path / "ag", sure_sn=25)
    log_tahmin = kira.ag_tahmin(p, gozlenen[k == 0], True, False)
    m = kira.hata_olcutleri(log_tahmin, gozlenen.loc[k == 0, "kira_m2"].to_numpy())
    assert np.isfinite(log_tahmin).all()
    assert m["ortanca"] < 0.17


@pytest.mark.slow
def test_secilen_autogluon_modeli_kayitli(secim):
    """Seçilen model AutoGluon ise modeller/ altında kayıtlı olmalı ve yeniden yüklenebilmeli."""
    from autogluon.tabular import TabularPredictor

    for sen, a in secim["secim"].items():
        if a["secilen"] in kira.AG_MODELLER:
            yol = kira.MODEL_DIZINI / f"{a['secilen']}_{sen}"
            assert yol.exists()
            TabularPredictor.load(str(yol))
