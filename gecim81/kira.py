"""Kira katmanı: 81 ilin son çeyrek kira TL/m² değeri ve AutoGluon karşılaştırma deneyi.

Hedef: TCMB'nin il bazında yayımladığı birim kira (TL/m², aylık) 74 ilde gözlenir; 7 ilde
(Ardahan, Bayburt, Bingöl, Gümüşhane, Hakkari, Şırnak, Tunceli) yoktur. Gözlenen illerde
değer doğrudan kullanılır (kaynak='TCMB'); eksik illerde model tahmini ve %90 aralığı verilir
(kaynak='model').

SEÇİM KURALI (deney sonuçları görülmeden yazıldı, sonra uygulandı):
    Her senaryoda (satış fiyatı var / yok) ayrı ayrı: AutoGluon (AG1 ya da AG2 içinden il-dışarıda
    ortanca hatası en düşük olan), il-dışarıda doğrulamada EN İYİ TABAN ÇİZGİSİNDEN (taban çizgisi
    = B0, B1, B2, B3; en iyisi il-dışarı ortanca hatası en küçük olan) hem ORTANCA hata hem p90 hata
    bakımından kesin olarak daha iyiyse kullanılır. Değilse en iyi taban çizgisi kullanılır.

Hata ölçüsü: |tahmin/gerçek - 1|. Tüm modeller log(kira) üzerinde eğitilir, aynı katlarla
doğrulanır. Aynı ilin hiçbir çeyreği hem eğitimde hem testte bulunmaz (il gruplu katlar).

Dışa açık işlev: il_kira_tablosu(ceyrek='son').
Deneyi yeniden üretmek için: .venv/Scripts/python.exe -m gecim81.kira
"""
from __future__ import annotations

import json
import shutil
import sys
import tempfile
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

from . import CIKTI_DIZINI, KOK
from . import anahtar as _anahtar
from . import veri as _veri

MODEL_DIZINI = KOK / "modeller"
SONUC_CSV = CIKTI_DIZINI / "kira_deney_sonuclari.csv"
OOF_CSV = CIKTI_DIZINI / "kira_deney_oof.csv"
SECIM_JSON = CIKTI_DIZINI / "kira_secim.json"
KIRA_CSV = CIKTI_DIZINI / "kira_81_il.csv"
IC_ICE_CSV = CIKTI_DIZINI / "kira_ic_ice_kapsama.csv"
KOMSU_CSV = CIKTI_DIZINI / "kira_komsu_kiyas.csv"
IC_ICE_KAT_CSV = CIKTI_DIZINI / "kira_ic_ice_kat_kapsama.csv"
IC_KAT_SAYISI = 5   # iç içe ölçümde iç döngü kat sayısı
AG_ONBELLEK = MODEL_DIZINI / "_oof_onbellek"

FOLD_SAYISI = 10
ARALIK_DUZEYI = 0.90
TOHUM = 81
AG_ONAYARI = "good_quality"      # küçük veri için torbalı (bagged) ön ayar; deney öncesi seçildi
AG_SURE_SN = 45                  # kat başına sınır (sn)

# Gerekçeli göstergeler (gelir değişkenleri bilerek yok: endojenlik).
G_YOGUNLUK = "Nüfus yoğunluğu (kişi/km²)"
G_SEHIR = "Şehirleşme oranı (il/ilçe merkezi nüfusu %)"
G_YUKSEKOGRETIM = "Yükseköğretim mezunu oranı % (6+, bilinmeyen hariç)"
G_TURIZM_PAY = "Turizm işletme belgeli yatak kapasitesinin TR payı %"
G_NUFUS = "Nüfus (yardımcı)"
OZELLIKLER = ["log_nufus_yogunlugu", "sehirlesme", "yuksekogretim", "log_turizm_yatak_kisi_basi"]

TABAN_MODELLER = ["B0", "B1", "B2", "B3"]
AG_MODELLER = ["AG1", "AG2"]
DOGRULAMALAR = ["il", "bolge"]
SENARYOLAR = ["satis_yok", "satis_var"]


class KiraHatasi(RuntimeError):
    """Kira katmanında veri ya da model tutarsızlığı."""


# ---------------------------------------------------------------------------
# Veri
# ---------------------------------------------------------------------------
def ozellik_tablosu() -> pd.DataFrame:
    """81 il için gerekçeli 4 gösterge (plaka + OZELLIKLER)."""
    g = _veri.oku_gostergeler()
    o = pd.DataFrame({"plaka": g["plaka"].astype(int)})
    o["log_nufus_yogunlugu"] = np.log(g[G_YOGUNLUK].astype(float))
    o["sehirlesme"] = g[G_SEHIR].astype(float)
    o["yuksekogretim"] = g[G_YUKSEKOGRETIM].astype(float)
    # Turizm yatağı: TR payı / nüfus (kişi başı göreli yatak), log ölçekte.
    o["log_turizm_yatak_kisi_basi"] = np.log(g[G_TURIZM_PAY].astype(float) / g[G_NUFUS].astype(float))
    if o[OZELLIKLER].isna().any().any() or not np.isfinite(o[OZELLIKLER].to_numpy()).all():
        raise KiraHatasi("Gösterge tablosunda eksik ya da sonsuz değer var")
    return o


def son_ceyrek() -> str:
    """TCMB kira verisindeki en son çeyrek (ör. '2026-3Ç')."""
    k = _veri.oku_tcmb_kira()
    son = k.sort_values(["yil", "ceyrek_no"]).iloc[-1]
    return str(son["ceyrek"])


def _coz_ceyrek(ceyrek: str) -> str:
    return son_ceyrek() if ceyrek == "son" else ceyrek


def il_tablosu(ceyrek: str = "son") -> pd.DataFrame:
    """81 il: plaka, il, ibbs1/ibbs2, kira_m2 (NaN olabilir), satis_m2 (NaN olabilir) + göstergeler."""
    ceyrek = _coz_ceyrek(ceyrek)
    a = _anahtar.anahtar()[["plaka", "il", "ibbs1_kodu", "ibbs2_kodu"]]
    b = _veri.oku_tcmb_birlesik(ceyrek)[["plaka", "kira_m2", "satis_m2"]]
    t = a.merge(b, on="plaka", how="left", validate="one_to_one").merge(
        ozellik_tablosu(), on="plaka", how="left", validate="one_to_one")
    if len(t) != 81:
        raise KiraHatasi(f"81 il bekleniyordu, {len(t)} geldi")
    return t.sort_values("plaka").reset_index(drop=True)


def panel_tablosu() -> pd.DataFrame:
    """Tüm çeyrekler için il x çeyrek paneli (yalnız kira gözlenen satırlar)."""
    b = _veri.oku_tcmb_birlesik(None)
    k = _veri.oku_tcmb_kira()[["plaka", "ceyrek", "yil", "ceyrek_no"]]
    p = b.merge(k, on=["plaka", "ceyrek"], how="inner", validate="one_to_one")
    p = p[p["kira_m2"].notna()].copy()
    p["t"] = p["yil"] + (p["ceyrek_no"] - 1) / 4.0
    a = _anahtar.anahtar()[["plaka", "ibbs2_kodu"]]
    p = p.merge(a, on="plaka").merge(ozellik_tablosu(), on="plaka")
    return p.reset_index(drop=True)


# ---------------------------------------------------------------------------
# Katlar
# ---------------------------------------------------------------------------
def kat_atamasi(gozlenen: pd.DataFrame, dogrulama: str, kat_sayisi: int = FOLD_SAYISI) -> dict[int, int]:
    """plaka -> kat numarası. 'il': il grubu; 'bolge': İBBS-2 grubu. Tüm modellerde aynıdır.

    Gruplar sabit tohumla karıştırılıp en dengeli kata (ilin sayısına göre) dağıtılır.
    """
    if dogrulama not in DOGRULAMALAR:
        raise ValueError(dogrulama)
    anahtar_kol = "plaka" if dogrulama == "il" else "ibbs2_kodu"
    boyut = gozlenen.groupby(anahtar_kol).size()
    rng = np.random.default_rng(TOHUM)
    gruplar = list(boyut.index)
    rng.shuffle(gruplar)
    gruplar.sort(key=lambda g: -boyut[g])  # kararlı: büyük gruplar önce
    kat_yuk = [0] * kat_sayisi
    atama: dict = {}
    for g in gruplar:
        k = int(np.argmin(kat_yuk))
        atama[g] = k
        kat_yuk[k] += int(boyut[g])
    return {int(r.plaka): int(atama[r.plaka if dogrulama == "il" else r.ibbs2_kodu])
            for r in gozlenen.itertuples()}


# ---------------------------------------------------------------------------
# Taban çizgileri (hepsi log(kira) tahmin eder)
# ---------------------------------------------------------------------------
def b0_tahmin(egitim: pd.DataFrame, test: pd.DataFrame, **_) -> np.ndarray:
    """B0: eğitim illerinin ulusal ortanca kirası."""
    return np.full(len(test), np.median(np.log(egitim["kira_m2"])))


def b1_tahmin(egitim: pd.DataFrame, test: pd.DataFrame, **_) -> np.ndarray:
    """B1: aynı İBBS-2 bölgesindeki diğer (eğitim) illerin log-ortalaması (geometrik ortalama).

    Bölgede eğitim ili yoksa aynı İBBS-1 bölgesindeki eğitim illeri, o da yoksa ulusal ortanca.
    (Bölge-dışarıda doğrulamada bölgenin tüm illeri testte olduğundan İBBS-1 komşuları kullanılır.)
    """
    yl = np.log(egitim["kira_m2"].to_numpy())
    ulusal = float(np.median(yl))
    out = []
    for r in test.itertuples():
        m2 = (egitim["ibbs2_kodu"] == r.ibbs2_kodu).to_numpy()
        m1 = (egitim["ibbs1_kodu"] == r.ibbs1_kodu).to_numpy()
        out.append(yl[m2].mean() if m2.any() else yl[m1].mean() if m1.any() else ulusal)
    return np.asarray(out)


def b2_tahmin(egitim: pd.DataFrame, test: pd.DataFrame, **_) -> np.ndarray:
    """B2: log(kira) ~ a + b log(satış). Satışı olmayan test satırında NaN verir."""
    x = np.log(egitim["satis_m2"].to_numpy())
    y = np.log(egitim["kira_m2"].to_numpy())
    b, a = np.polyfit(x, y, 1)
    xt = np.log(test["satis_m2"].to_numpy(dtype=float))
    return a + b * xt


def _ridge_matris(df: pd.DataFrame, satis: bool) -> np.ndarray:
    m = df[OZELLIKLER].to_numpy(dtype=float)
    if satis:
        m = np.column_stack([m, np.log(df["satis_m2"].to_numpy(dtype=float))])
    return m


def b3_tahmin(egitim: pd.DataFrame, test: pd.DataFrame, satis: bool = False, **_) -> np.ndarray:
    """B3: standartlaştırılmış 4 gerekçeli gösterge (+ satış varsa log satış) ile RidgeCV (alpha iç LOO)."""
    from sklearn.linear_model import RidgeCV
    from sklearn.preprocessing import StandardScaler

    xe, xt = _ridge_matris(egitim, satis), _ridge_matris(test, satis)
    sc = StandardScaler().fit(xe)
    r = RidgeCV(alphas=np.logspace(-3, 3, 25)).fit(sc.transform(xe), np.log(egitim["kira_m2"].to_numpy()))
    return r.predict(sc.transform(xt))


def taban_fonksiyonu(ad: str, senaryo: str):
    """Model adı ve senaryo için (egitim, test) -> log tahmin fonksiyonu. Uygun değilse None."""
    satis_var = senaryo == "satis_var"
    if ad == "B0":
        return b0_tahmin
    if ad == "B1":
        return b1_tahmin
    if ad == "B2":
        return b2_tahmin if satis_var else None
    if ad == "B3":
        return (lambda e, t: b3_tahmin(e, t, satis=satis_var))
    return None


# ---------------------------------------------------------------------------
# AutoGluon
# ---------------------------------------------------------------------------
def _ag_ozellik_kolonlari(satis: bool, panel: bool) -> list[str]:
    k = list(OZELLIKLER)
    if satis:
        k.append("log_satis")
    if panel:
        k.append("t")
    return k


def _ag_matris(df: pd.DataFrame, satis: bool, panel: bool) -> pd.DataFrame:
    d = df.copy()
    if satis:
        d["log_satis"] = np.log(d["satis_m2"].astype(float))
    return d[_ag_ozellik_kolonlari(satis, panel)].reset_index(drop=True)


def ag_egit(egitim: pd.DataFrame, satis: bool, panel: bool, yol: Path | str,
            sure_sn: int = AG_SURE_SN, onayar: str = AG_ONAYARI):
    """AutoGluon TabularPredictor eğitir (log kira hedefi). egitim'de kira_m2 olmalı."""
    from autogluon.tabular import TabularPredictor

    if satis:
        egitim = egitim[egitim["satis_m2"].notna()]
    x = _ag_matris(egitim, satis, panel)
    x["y"] = np.log(egitim["kira_m2"].to_numpy(dtype=float))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        p = TabularPredictor(label="y", problem_type="regression", eval_metric="root_mean_squared_error",
                             path=str(yol), verbosity=0)
        p.fit(x, presets=onayar, time_limit=sure_sn)
    return p


def ag_tahmin(predictor, test: pd.DataFrame, satis: bool, panel: bool) -> np.ndarray:
    x = _ag_matris(test, satis, panel)
    return predictor.predict(x).to_numpy(dtype=float)


def _hedef_ceyrek_t(ceyrek: str) -> float:
    yil, kalan = ceyrek.split("-")
    return int(yil) + (int(kalan[0]) - 1) / 4.0


# ---------------------------------------------------------------------------
# Metrikler ve aralık
# ---------------------------------------------------------------------------
def hata_olcutleri(log_tahmin: np.ndarray, gercek: np.ndarray) -> dict:
    """Hata = |tahmin/gerçek - 1|. ortanca, ortalama, p90."""
    h = np.abs(np.exp(np.asarray(log_tahmin)) / np.asarray(gercek) - 1.0)
    return {"ortanca": float(np.median(h)), "ortalama": float(np.mean(h)), "p90": float(np.quantile(h, 0.9))}


def aralik_yarigenisligi(log_artik: np.ndarray, duzey: float = ARALIK_DUZEYI) -> float:
    """CV artıklarından |log artık| için sonlu-örnek düzeltmeli kantil (split/CV-konformal).

    q = (ceil((n+1)*duzey))'inci en küçük |artık|. Aralık: [tahmin*exp(-q), tahmin*exp(q)].
    """
    a = np.sort(np.abs(np.asarray(log_artik)))
    n = len(a)
    k = int(np.ceil((n + 1) * duzey))
    return float(a[min(k, n) - 1])


def aralik_kapsamasi(log_artik: np.ndarray, duzey: float = ARALIK_DUZEYI) -> tuple[int, float]:
    """Dışarıda-bırakmalı kapsama: her il için aralığı diğer illerin artıklarından kur, ilin içinde
    kalıp kalmadığını say. Dönüş: (kapsanan il sayısı, aralığın ortalama göreli yarı genişliği)."""
    r = np.asarray(log_artik)
    sayi, genislik = 0, []
    for i in range(len(r)):
        q = aralik_yarigenisligi(np.delete(r, i), duzey)
        sayi += int(abs(r[i]) <= q)
        genislik.append(np.expm1(q))
    return sayi, float(np.mean(genislik))


# ---------------------------------------------------------------------------
# Çapraz doğrulama
# ---------------------------------------------------------------------------
def _oof_taban(gozlenen: pd.DataFrame, fonk, kat: dict[int, int]) -> np.ndarray:
    oof = np.full(len(gozlenen), np.nan)
    katlar = gozlenen["plaka"].map(kat).to_numpy()
    for k in sorted(set(katlar)):
        te = katlar == k
        oof[te] = fonk(gozlenen[~te], gozlenen[te])
    return oof


def _oof_ag(gozlenen: pd.DataFrame, panel_df: pd.DataFrame | None, kat: dict[int, int],
            satis: bool, ceyrek: str, sure_sn: int, onayar: str) -> tuple[np.ndarray, float]:
    """AG1 (panel_df=None: tek çeyrek) ya da AG2 (panel_df: tüm çeyrekler) için OOF log tahmin ve süre."""
    oof = np.full(len(gozlenen), np.nan)
    katlar = gozlenen["plaka"].map(kat).to_numpy()
    t0 = time.time()
    for k in sorted(set(katlar)):
        te = katlar == k
        test_plakalar = set(gozlenen.loc[te, "plaka"])
        test = gozlenen[te].copy()
        if panel_df is None:
            egitim, panel = gozlenen[~te], False
        else:
            egitim = panel_df[~panel_df["plaka"].isin(test_plakalar)]
            panel = True
            test["t"] = _hedef_ceyrek_t(ceyrek)
        yol = Path(tempfile.mkdtemp(prefix="ag_kira_"))
        try:
            p = ag_egit(egitim, satis, panel, yol, sure_sn, onayar)
            oof[te] = ag_tahmin(p, test, satis, panel)
        finally:
            shutil.rmtree(yol, ignore_errors=True)
    return oof, time.time() - t0


def deney_calistir(ceyrek: str = "son", ag: bool = True, sure_sn: int = AG_SURE_SN,
                   onayar: str = AG_ONAYARI, yaz: bool = True, ilerleme=print) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Tüm model x senaryo x doğrulama deneyi. Dönüş: (sonuc, oof) tabloları."""
    ceyrek = _coz_ceyrek(ceyrek)
    t = il_tablosu(ceyrek)
    gozlenen = t[t["kira_m2"].notna()].reset_index(drop=True)
    panel_df = panel_tablosu()
    kiralar, sonuclar = [], []
    for dog in DOGRULAMALAR:
        kat = kat_atamasi(gozlenen, dog)
        for sen in SENARYOLAR:
            satis = sen == "satis_var"
            if satis and gozlenen["satis_m2"].isna().any():
                raise KiraHatasi("Gözlenen illerde satış eksik: satis_var senaryosu tutarsız")
            modeller: dict[str, tuple[np.ndarray, float]] = {}
            for ad in TABAN_MODELLER:
                f = taban_fonksiyonu(ad, sen)
                if f is None:
                    continue
                t0 = time.time()
                modeller[ad] = (_oof_taban(gozlenen, f, kat), time.time() - t0)
            if ag:
                for ad in AG_MODELLER:
                    dosya = AG_ONBELLEK / f"{ceyrek}_{ad}_{dog}_{sen}_{onayar}_{sure_sn}.json"
                    if dosya.exists():  # kesilen uzun çalışmayı sürdürmek için
                        d = json.loads(dosya.read_text(encoding="utf-8"))
                        modeller[ad] = (np.asarray(d["oof"]), d["sure"])
                        ilerleme(f"  {ad} {dog} {sen}: önbellekten")
                        continue
                    ilerleme(f"  {ad} {dog} {sen} ...")
                    modeller[ad] = _oof_ag(gozlenen, panel_df if ad == "AG2" else None, kat, satis,
                                           ceyrek, sure_sn, onayar)
                    dosya.parent.mkdir(parents=True, exist_ok=True)
                    dosya.write_text(json.dumps({"oof": list(modeller[ad][0]), "sure": modeller[ad][1]}),
                                     encoding="utf-8")
                    ilerleme(f"    süre {modeller[ad][1]:.0f} sn")
            y = gozlenen["kira_m2"].to_numpy()
            for ad, (oof, sure) in modeller.items():
                artik = oof - np.log(y)
                m = hata_olcutleri(oof, y)
                kapsanan, genislik = aralik_kapsamasi(artik)
                sonuclar.append({"dogrulama": dog, "senaryo": sen, "model": ad, **m,
                                 "kapsama_il": kapsanan, "aralik_genislik": genislik,
                                 "q90": aralik_yarigenisligi(artik), "sure_sn": sure, "n": len(y)})
                for pl, o in zip(gozlenen["plaka"], oof):
                    kiralar.append({"dogrulama": dog, "senaryo": sen, "model": ad, "plaka": int(pl),
                                    "log_oof": float(o)})
    sonuc, oof = pd.DataFrame(sonuclar), pd.DataFrame(kiralar)
    if yaz:
        CIKTI_DIZINI.mkdir(parents=True, exist_ok=True)
        sonuc.to_csv(SONUC_CSV, index=False, encoding="utf-8")
        oof.to_csv(OOF_CSV, index=False, encoding="utf-8")
    return sonuc, oof


# ---------------------------------------------------------------------------
# Seçim kuralı
# ---------------------------------------------------------------------------
def secim_yap(sonuc: pd.DataFrame) -> dict:
    """SEÇİM KURALINI il-dışarıda doğrulama sonuçlarına uygular. Dönüş: senaryo -> ayrıntı sözlüğü."""
    secim = {}
    for sen in SENARYOLAR:
        s = sonuc[(sonuc["dogrulama"] == "il") & (sonuc["senaryo"] == sen)].set_index("model")
        taban = s.loc[[m for m in TABAN_MODELLER if m in s.index]]
        en_iyi_taban = str(taban["ortanca"].idxmin())
        secilen, neden = en_iyi_taban, "AutoGluon çalıştırılmadı"
        ag_adaylari = [m for m in AG_MODELLER if m in s.index]
        en_iyi_ag = None
        if ag_adaylari:
            en_iyi_ag = str(s.loc[ag_adaylari, "ortanca"].idxmin())
            a, b = s.loc[en_iyi_ag], s.loc[en_iyi_taban]
            if a["ortanca"] < b["ortanca"] and a["p90"] < b["p90"]:
                secilen, neden = en_iyi_ag, "AutoGluon hem ortanca hem p90 hatada en iyi tabandan daha iyi"
            else:
                neden = ("AutoGluon ortanca ve p90 hatanın ikisinde birden en iyi tabandan daha iyi değil: "
                         f"AG {a['ortanca']:.4f}/{a['p90']:.4f} taban {b['ortanca']:.4f}/{b['p90']:.4f}")
        secim[sen] = {"secilen": secilen, "en_iyi_taban": en_iyi_taban, "en_iyi_ag": en_iyi_ag,
                      "neden": neden}
    return secim


def _oof_artiklari(oof: pd.DataFrame, gozlenen: pd.DataFrame, model: str, sen: str) -> np.ndarray:
    o = oof[(oof["dogrulama"] == "il") & (oof["senaryo"] == sen) & (oof["model"] == model)]
    o = o.set_index("plaka")["log_oof"].reindex(gozlenen["plaka"])
    return o.to_numpy() - np.log(gozlenen["kira_m2"].to_numpy())


def _nihai_tahmin(model: str, sen: str, gozlenen: pd.DataFrame, eksik: pd.DataFrame, ceyrek: str,
                  sure_sn: int = AG_SURE_SN, onayar: str = AG_ONAYARI) -> np.ndarray:
    """Seçilen modeli 74 gözlemle eğitip eksik illerin log kirasını tahmin eder."""
    satis = sen == "satis_var"
    if model in TABAN_MODELLER:
        return taban_fonksiyonu(model, sen)(gozlenen, eksik)
    yol = MODEL_DIZINI / f"{model}_{sen}"
    if yol.exists():
        shutil.rmtree(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    panel = model == "AG2"
    egitim = panel_tablosu() if panel else gozlenen
    test = eksik.copy()
    if panel:
        test["t"] = _hedef_ceyrek_t(ceyrek)
    p = ag_egit(egitim, satis, panel, yol, sure_sn, onayar)
    return ag_tahmin(p, test, satis, panel)


def tablo_uret(ceyrek: str = "son", sonuc: pd.DataFrame | None = None, oof: pd.DataFrame | None = None,
               yaz: bool = True) -> pd.DataFrame:
    """Deney sonuçlarından (varsa diskten) nihai 81 il kira tablosunu üretir."""
    ceyrek = _coz_ceyrek(ceyrek)
    if sonuc is None:
        sonuc = pd.read_csv(SONUC_CSV)
    if oof is None:
        oof = pd.read_csv(OOF_CSV)
    secim = secim_yap(sonuc)
    t = il_tablosu(ceyrek)
    gozlenen = t[t["kira_m2"].notna()].reset_index(drop=True)
    eksik = t[t["kira_m2"].isna()].reset_index(drop=True)
    cikis = []
    for r in gozlenen.itertuples():
        cikis.append({"plaka": r.plaka, "il": r.il, "kira_m2": float(r.kira_m2), "alt90": float(r.kira_m2),
                      "ust90": float(r.kira_m2), "kaynak": "TCMB", "model": "gözlem"})
    ayrinti = {}
    for sen in SENARYOLAR:
        sec = secim[sen]["secilen"]
        satir = eksik["satis_m2"].notna() if sen == "satis_var" else eksik["satis_m2"].isna()
        grup = eksik[satir].reset_index(drop=True)
        if grup.empty:
            continue
        q = aralik_yarigenisligi(_oof_artiklari(oof, gozlenen, sec, sen))
        lt = _nihai_tahmin(sec, sen, gozlenen, grup, ceyrek)
        for r, l in zip(grup.itertuples(), lt):
            cikis.append({"plaka": r.plaka, "il": r.il, "kira_m2": float(np.exp(l)),
                          "alt90": float(np.exp(l - q)), "ust90": float(np.exp(l + q)),
                          "kaynak": "model", "model": f"{sec}_{sen}"})
        ayrinti[sen] = {**secim[sen], "q90": q, "iller": [int(p) for p in grup["plaka"]]}
    tablo = pd.DataFrame(cikis).sort_values("plaka").reset_index(drop=True)
    if yaz:
        CIKTI_DIZINI.mkdir(parents=True, exist_ok=True)
        tablo.to_csv(KIRA_CSV, index=False, encoding="utf-8")
        SECIM_JSON.write_text(json.dumps({"ceyrek": ceyrek, "secim": ayrinti}, ensure_ascii=False, indent=2),
                              encoding="utf-8")
    return tablo


def il_kira_tablosu(ceyrek: str = "son") -> pd.DataFrame:
    """81 ilin kira TL/m² tablosu: [plaka, il, kira_m2, alt90, ust90, kaynak, model].

    Gözlenen 74 ilde kira_m2 TCMB değeridir (alt90 = ust90 = kira_m2, kaynak='TCMB').
    Eksik 7 ilde değer, deney sonucunda seçilen modelin tahminidir (kaynak='model') ve
    alt90/ust90 çapraz doğrulama artıklarından %90 aralıktır.

    Hazır tablo cikti/kira_81_il.csv dosyasındaysa ve aynı çeyreğe aitse oradan okunur
    (AutoGluon yeniden eğitilmez). Başka çeyrek istenirse seçilen model o çeyrekte yeniden
    kurulur; deney sonuçları (cikti/kira_deney_*.csv) o çeyrek için değil, son çeyrek içindir.
    """
    cz = _coz_ceyrek(ceyrek)
    if SECIM_JSON.exists() and KIRA_CSV.exists():
        meta = json.loads(SECIM_JSON.read_text(encoding="utf-8"))
        if meta.get("ceyrek") == cz:
            d = pd.read_csv(KIRA_CSV)
            return d.sort_values("plaka").reset_index(drop=True)
    return tablo_uret(cz, yaz=False)


# ---------------------------------------------------------------------------
# İç içe (nested) aralık değerlendirmesi ve eksik il komşu kıyası
# ---------------------------------------------------------------------------
def ic_ice_kapsama(gozlenen: pd.DataFrame, model: str, sen: str) -> pd.DataFrame:
    """Aralığın yarı genişliği, değerlendirilen ilin tamamen DIŞINDA hesaplanarak kapsama ölçülür.

    Dışarıda-bırakmalı kapsama (aralik_kapsamasi) yapı gereği sabit çıkar: 74 ilde q, diğer 73
    |artığın| 68. en küçüğü olduğundan, mutlak artığı sıralamada ilk 67'de olan il (74 ilin 67'si)
    kapsanır; sonuç verinin değerine bağlı değildir. Üstelik diğer illerin CV artıkları, o ilin
    eğitimde bulunduğu modellerden gelir.

    Burada her il i için: (1) i bütünüyle çıkarılır; (2) kalan 73 il üzerinde 10 katlı il-gruplu CV
    ile artıklar üretilir (i bu modellerde de yoktur); (3) q bu artıklardan, (4) tahmin 73 ille
    eğitilmiş modelden alınır; (5) |log tahmin - log gerçek| <= q ise kapsanmıştır.
    Yalnız taban çizgileri için (AutoGluon için 74x10 eğitim gerekir, yapılmadı).
    """
    f = taban_fonksiyonu(model, sen)
    if f is None or model not in TABAN_MODELLER:
        raise KiraHatasi(f"İç içe ölçüm yalnız taban çizgileri için: {model}")
    satirlar = []
    for i in range(len(gozlenen)):
        egitim = gozlenen.drop(index=i).reset_index(drop=True)
        test = gozlenen.iloc[[i]]
        kat = kat_atamasi(egitim, "il")
        artik = _oof_taban(egitim, f, kat) - np.log(egitim["kira_m2"].to_numpy())
        q = aralik_yarigenisligi(artik)
        lt = float(f(egitim, test)[0])
        hata = lt - float(np.log(test["kira_m2"].iloc[0]))
        satirlar.append({"model": model, "senaryo": sen, "plaka": int(test["plaka"].iloc[0]),
                         "log_hata": hata, "q90": q, "kapsandi": int(abs(hata) <= q),
                         "goreli_yari_genislik": float(np.expm1(q))})
    return pd.DataFrame(satirlar)


def ic_ice_kat_kapsama(gozlenen: pd.DataFrame, oof_log: np.ndarray, model: str, sen: str, ceyrek: str,
                       sure_sn: int = AG_SURE_SN, onayar: str = AG_ONAYARI, ilerleme=print) -> pd.DataFrame:
    """Kat düzeyinde iç içe kapsama (AutoGluon dahil her model için).

    Dış döngü: il-dışarı 10 kat (kat_atamasi('il'), deneyle aynı). Her dış kat için: test illeri çıkarılır;
    kalan ~66 il üzerinde IC_KAT_SAYISI katlı il-gruplu iç CV ile artıklar üretilir (test illeri bu
    modellerin hiçbirinde yoktur); q bu artıklardan hesaplanır; dış katın tahmini (oof_log, deneydeki
    aynı eğitim kümesiyle üretilmiş) bu q ile sınanır. Kapsama = |log tahmin - log gerçek| <= q.
    AG2 iç eğitimleri de panelde test illerinin hiçbir çeyreğini içermez. Sonuç AG için diske önbelleklenir.
    """
    panel_df = panel_tablosu() if model == "AG2" else None
    kat = kat_atamasi(gozlenen, "il")
    katlar = gozlenen["plaka"].map(kat).to_numpy()
    satis = sen == "satis_var"
    f = taban_fonksiyonu(model, sen) if model in TABAN_MODELLER else None
    satirlar = []
    for k in sorted(set(katlar)):
        te = katlar == k
        egitim_ill = gozlenen[~te].reset_index(drop=True)
        dosya = AG_ONBELLEK / f"{ceyrek}_ICICE_{model}_{sen}_k{k}_{IC_KAT_SAYISI}_{onayar}_{sure_sn}.json"
        if model in AG_MODELLER and dosya.exists():
            artik = np.asarray(json.loads(dosya.read_text(encoding="utf-8"))["artik"])
        else:
            ic_kat = kat_atamasi(egitim_ill, "il", IC_KAT_SAYISI)
            if f is not None:
                oof = _oof_taban(egitim_ill, f, ic_kat)
            else:
                test_pl = set(gozlenen.loc[te, "plaka"])
                pdf = None if panel_df is None else panel_df[~panel_df["plaka"].isin(test_pl)]
                ilerleme(f"  iç içe {model} {sen} dış kat {k} ...")
                oof, _ = _oof_ag(egitim_ill, pdf, ic_kat, satis, ceyrek, sure_sn, onayar)
            artik = oof - np.log(egitim_ill["kira_m2"].to_numpy())
            if model in AG_MODELLER:
                dosya.write_text(json.dumps({"artik": list(map(float, artik))}), encoding="utf-8")
        q = aralik_yarigenisligi(artik)
        hata = oof_log[te] - np.log(gozlenen.loc[te, "kira_m2"].to_numpy())
        for pl, h in zip(gozlenen.loc[te, "plaka"], hata):
            satirlar.append({"model": model, "senaryo": sen, "plaka": int(pl), "dis_kat": int(k),
                             "log_hata": float(h), "q90": q, "kapsandi": int(abs(h) <= q),
                             "goreli_yari_genislik": float(np.expm1(q))})
    return pd.DataFrame(satirlar)


def komsu_kiyasi(tablo: pd.DataFrame, ceyrek: str = "son") -> pd.DataFrame:
    """Eksik 7 ilin tahminini, TCMB'nin gözlediği komşu (aynı İBBS-2, yoksa İBBS-1) illerle kıyaslar.

    'komsu' = aynı İBBS-2 bölgesindeki gözlenen iller; yoksa aynı İBBS-1'deki gözlenen iller.
    'bolge_ici' = tahmin komşuların [en düşük, en yüksek] değerleri arasında mı.
    """
    t = il_tablosu(ceyrek)
    g = t[t["kira_m2"].notna()]
    cikis = []
    for r in tablo[tablo["kaynak"] == "model"].itertuples():
        a = t[t["plaka"] == r.plaka].iloc[0]
        kom = g[g["ibbs2_kodu"] == a["ibbs2_kodu"]]
        duzey = a["ibbs2_kodu"]
        if kom.empty:
            kom = g[g["ibbs1_kodu"] == a["ibbs1_kodu"]]
            duzey = a["ibbs1_kodu"]
        k = kom["kira_m2"].to_numpy(dtype=float)
        cikis.append({"il": r.il, "tahmin": r.kira_m2, "alt90": r.alt90, "ust90": r.ust90, "model": r.model,
                      "bolge": duzey, "komsu_iller": ", ".join(kom["il"]),
                      "komsu_kiralar": ", ".join(f"{v:.0f}" for v in k),
                      "komsu_min": float(k.min()), "komsu_ortanca": float(np.median(k)), "komsu_max": float(k.max()),
                      "oran_ortanca": float(r.kira_m2 / np.median(k)),
                      "bolge_ici": bool(k.min() <= r.kira_m2 <= k.max()),
                      "aralik_komsu_ortancayi_kapsar": bool(r.alt90 <= np.median(k) <= r.ust90)})
    return pd.DataFrame(cikis)


def ek_olcumler(sonuc: pd.DataFrame, tablo: pd.DataFrame, oof: pd.DataFrame | None = None) -> None:
    """İç içe kapsama ölçümleri ve komşu kıyasını diske yazar.

    (a) kira_ic_ice_kapsama.csv: B0-B3 için il-bırakmalı iç içe (74 dış, iç 10 kat).
    (b) kira_ic_ice_kat_kapsama.csv: B0-B3 ve SEÇİLEN model için 10 dış kat x 5 iç kat (AutoGluon dahil).
    """
    if oof is None:
        oof = pd.read_csv(OOF_CSV)
    cz = son_ceyrek()
    t = il_tablosu(cz)
    gozlenen = t[t["kira_m2"].notna()].reset_index(drop=True)
    secim = secim_yap(sonuc)
    parcalar, kat_parcalari = [], []
    for sen in SENARYOLAR:
        adlar = [a for a in TABAN_MODELLER if taban_fonksiyonu(a, sen) is not None]
        for ad in adlar:
            parcalar.append(ic_ice_kapsama(gozlenen, ad, sen))
        for ad in adlar + ([secim[sen]["secilen"]] if secim[sen]["secilen"] in AG_MODELLER else []):
            o = _oof_log(oof, gozlenen, ad, sen)
            kat_parcalari.append(ic_ice_kat_kapsama(gozlenen, o, ad, sen, cz))
    ic = pd.concat(parcalar, ignore_index=True)
    ic.to_csv(IC_ICE_CSV, index=False, encoding="utf-8")
    ick = pd.concat(kat_parcalari, ignore_index=True)
    ick.to_csv(IC_ICE_KAT_CSV, index=False, encoding="utf-8")
    for ad_, d in (("il-bırakmalı iç içe", ic), ("10x5 kat iç içe", ick)):
        print(ad_)
        print(d.groupby(["senaryo", "model"]).agg(kapsama=("kapsandi", "sum"), n=("kapsandi", "size"),
                                                  yari_genislik=("goreli_yari_genislik", "mean")).round(3).to_string())
    k = komsu_kiyasi(tablo)
    k.to_csv(KOMSU_CSV, index=False, encoding="utf-8")
    print(k.round(2).to_string(index=False))
    print("Seçilen:", {s: secim[s]["secilen"] for s in SENARYOLAR})


def _oof_log(oof: pd.DataFrame, gozlenen: pd.DataFrame, model: str, sen: str) -> np.ndarray:
    o = oof[(oof["dogrulama"] == "il") & (oof["senaryo"] == sen) & (oof["model"] == model)]
    return o.set_index("plaka")["log_oof"].reindex(gozlenen["plaka"]).to_numpy()


def _ozet_yazdir(sonuc: pd.DataFrame) -> None:
    pd.set_option("display.width", 200)
    print(sonuc.round(4).to_string(index=False))


def main() -> None:
    ag = "--agsiz" not in sys.argv
    sonuc, oof = deney_calistir(ag=ag)
    _ozet_yazdir(sonuc)
    print(json.dumps(secim_yap(sonuc), ensure_ascii=False, indent=2))
    tablo = tablo_uret(sonuc=sonuc, oof=oof)
    print(tablo[tablo["kaynak"] == "model"].round(2).to_string(index=False))
    ek_olcumler(sonuc, tablo, oof)


if __name__ == "__main__":
    main()
