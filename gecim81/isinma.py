"""Doğalgazda il bazında ısınma ölçeklemesi (docs/ISINMA_YONTEMI.md).

Kural:   gaz_il = taban + isinma_ulusal x f(HDD_il)
         taban = t x 48,1 (yaz tüketiminden sıcak su + pişirme; ölçeklenmez), isinma_ulusal = (1 - t) x 48,1

Adaylar: A0 sabit_ulusal (f = 1), A1 orantili_hdd (f = HDD/HDD_ref), A2 us_hdd (f = (HDD/HDD_ref)^b).
HDD_ref her aday için TÜİK 2021 doğalgazlı hane sayısı ağırlığıyla, ağırlıklı ortalama f = 1 olacak biçimde kurulur;
böylece ağırlıklı ortalama gaz miktarı ulusal 48,1 m3'ü korur.

Seçim ölçütü (belgede sonuçlardan ÖNCE yazıldı, burada `secim` olarak koddur): gözlenen hane başı tüketime göre
dışarıda-bırakmalı ortalama mutlak yüzde hata. Ölçekleme A0'ı geçemezse kullanılmaz; A2 ancak A1'i geçerse kullanılır.

Bu modül ağ kullanmaz; yalnızca data/ içindeki temiz tabloları (gecim81.isinma_veri üretir) ve
data/ham/tuik_isinma_yakiti_2021.xls dosyasını okur.

Çalıştırma:
    PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.isinma           # aday hata tablosu + cikti/isinma_aday_hatalari.csv
    PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.isinma --etki    # cikti/isinma_etkisi.csv (önce/sonra)
"""
from __future__ import annotations

import argparse
import re
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

from . import CIKTI_DIZINI, HAM_DIZINI, VERI_DIZINI
from .anahtar import ad_anahtari, anahtar
from .veri import oku_isinma_yakiti

YONTEMLER = ("sabit_ulusal", "orantili_hdd", "us_hdd")
ADAY_ADI = {"sabit_ulusal": "A0", "orantili_hdd": "A1", "us_hdd": "A2"}

# Üs ızgarası (belgede önceden yazıldı; sonuç görüldükten sonra değiştirilmez)
B_IZGARA = np.round(np.arange(0.0, 2.0 + 1e-9, 0.01), 2)

HDD_CSV = VERI_DIZINI / "isinma_hdd_il.csv"
GAZ_IL_CSV = VERI_DIZINI / "isinma_gaz_il.csv"
BOLGE_OZET_CSV = VERI_DIZINI / "isinma_gaz_bolge_ozet.csv"
BOLGE_IL_CSV = VERI_DIZINI / "isinma_gaz_bolge_iller.csv"
ADAY_HATA_CSV = CIKTI_DIZINI / "isinma_aday_hatalari.csv"
ETKI_CSV = CIKTI_DIZINI / "isinma_etkisi.csv"
ONCEKI_CSV = CIKTI_DIZINI / "isinma_oncesi_maas.csv"
MAAS_CSV = CIKTI_DIZINI / "maas_81_il.csv"

BOTAS_PDF = HAM_DIZINI / "isinma" / "botas_limit" / "aylik-tuketim-limitleri1.pdf"
BOTAS_CSV = VERI_DIZINI / "isinma_botas_limit.csv"
KADEME_CSV = CIKTI_DIZINI / "isinma_kademe_kontrol.csv"
GAZ_BOLGE_CSV = VERI_DIZINI / "isinma_gaz_bolge.csv"
BOTAS_URL = "https://www.botas.gov.tr/uploads/dosyaYoneticisi/188939-aylik-tuketim-limitleri1.pdf"

SON12 = "son12ay_2025-10_2026-09"
TAKVIM = "takvim_2025"
YAZ_TABAN_SUTUNU = "yaz_taban_tem_agu_m3_ay"


class IsinmaHatasi(ValueError):
    """Isınma ölçeklemesi için girdi ya da config tutarsızlığı."""


# --------------------------------------------------------------------------------------------
# Veri
# --------------------------------------------------------------------------------------------
@lru_cache(maxsize=1)
def _veri_onbellek() -> dict:
    hdd = pd.read_csv(HDD_CSV, encoding="utf-8-sig")[["plaka", "il", "hdd"]]
    yak = oku_isinma_yakiti()[["plaka", "dogalgaz"]].rename(columns={"dogalgaz": "w"})
    gaz = pd.read_csv(GAZ_IL_CSV, encoding="utf-8-sig")[["plaka", "konut_sm3", "abone_sayisi", "hane_basi_m3_yil"]]
    il = hdd.merge(yak, on="plaka", validate="1:1").merge(gaz, on="plaka", validate="1:1")
    il = il.sort_values("plaka").reset_index(drop=True)
    if il["plaka"].tolist() != list(range(1, 82)):
        raise IsinmaHatasi("Isınma tabloları 81 ilin hepsini (plaka 1..81) içermeli")
    if not (np.isfinite(il["hdd"]).all() and (il["hdd"] > 0).all() and (il["w"] > 0).all()):
        raise IsinmaHatasi("HDD ve doğalgazlı hane sayısı pozitif ve sonlu olmalı")
    bol = pd.read_csv(BOLGE_IL_CSV, encoding="utf-8-sig")[["plaka", "bolge"]]
    il = il.merge(bol, on="plaka", validate="1:1")
    ozet = pd.read_csv(BOLGE_OZET_CSV, encoding="utf-8-sig")
    return {"il": il, "ozet": ozet}


def il_tablosu() -> pd.DataFrame:
    """81 satır: plaka, il, hdd, w (doğalgazlı hane, 2021), konut_sm3, abone_sayisi, hane_basi_m3_yil, bolge."""
    return _veri_onbellek()["il"].copy()


def bolge_ozeti() -> pd.DataFrame:
    return _veri_onbellek()["ozet"].copy()


def taban_payi(donem: str = SON12) -> float:
    """t = ULUSAL yaz tabanı (Tem-Ağu, m3/ay) x 12 / yıllık hane başı m3 (GAZBİR, dosyadan)."""
    o = bolge_ozeti()
    s = o[(o["bolge"] == "ULUSAL") & (o["donem"] == donem)]
    if len(s) != 1:
        raise IsinmaHatasi(f"GAZBİR ULUSAL satırı yok ya da yinelenen: {donem}")
    r = s.iloc[0]
    t = float(r[YAZ_TABAN_SUTUNU]) * 12.0 / float(r["yillik_m3"])
    if not 0.0 < t < 1.0:
        raise IsinmaHatasi(f"Taban payı (0,1) dışında: {t}")
    return t


# --------------------------------------------------------------------------------------------
# Çarpan
# --------------------------------------------------------------------------------------------
def hdd_ref(hdd: np.ndarray, w: np.ndarray, b: float = 1.0) -> float:
    """sum(w x f)/sum(w) = 1 koşulunu sağlayan HDD_ref: (sum w HDD^b / sum w)^(1/b); b=0'da tanımsız (f=1)."""
    if b <= 0:
        raise IsinmaHatasi("hdd_ref yalnızca b > 0 için tanımlıdır")
    return float((np.sum(w * hdd ** b) / np.sum(w)) ** (1.0 / b))


def carpan(hdd: np.ndarray, w: np.ndarray, yontem: str, b: float | None = None) -> np.ndarray:
    """f(HDD_il): ağırlıklı (w) ortalaması 1 olan çarpan. yontem: sabit_ulusal | orantili_hdd | us_hdd."""
    hdd = np.asarray(hdd, float)
    w = np.asarray(w, float)
    if yontem == "sabit_ulusal":
        return np.ones_like(hdd)
    if yontem == "orantili_hdd":
        return hdd / hdd_ref(hdd, w, 1.0)
    if yontem == "us_hdd":
        if b is None or not np.isfinite(b) or b < 0:
            raise IsinmaHatasi(f"us_hdd için b >= 0 gerekli: {b!r}")
        if b == 0:
            return np.ones_like(hdd)
        return (hdd / hdd_ref(hdd, w, b)) ** b
    raise IsinmaHatasi(f"Bilinmeyen ısınma yöntemi: {yontem!r} ({YONTEMLER})")


def goreli_tahmin(hdd, w, t: float, yontem: str, b: float | None = None) -> np.ndarray:
    """gaz_il / ulusal ortalama = t + (1 - t) x f."""
    return t + (1.0 - t) * carpan(hdd, w, yontem, b)


# --------------------------------------------------------------------------------------------
# Üs (b) uydurma ve ölçüt
# --------------------------------------------------------------------------------------------
def mape(tahmin, gozlem, agirlik=None) -> float:
    """Ortalama mutlak yüzde hata (yüzde); agirlik verilirse ağırlıklı ortalama."""
    h = np.abs(np.asarray(tahmin, float) - np.asarray(gozlem, float)) / np.asarray(gozlem, float) * 100.0
    return float(np.average(h, weights=agirlik)) if agirlik is not None else float(np.mean(h))


def b_uydur(hdd, w, t: float, gozlem, egitim=None, izgara=B_IZGARA) -> float:
    """A2'nin b'si: egitim kümesindeki MAPE'yi en küçük yapan ızgara değeri (eşitlikte küçük b).

    HDD_ref her b için TÜM illerin (hdd, w) değerinden kurulur (gözlem içermez); gözlem yalnızca egitim satırlarında
    hata hesabına girer.
    """
    hdd = np.asarray(hdd, float)
    w = np.asarray(w, float)
    gozlem = np.asarray(gozlem, float)
    egitim = np.arange(len(hdd)) if egitim is None else np.asarray(egitim)
    hatalar = [mape(goreli_tahmin(hdd, w, t, "us_hdd", float(b))[egitim], gozlem[egitim]) for b in izgara]
    return float(izgara[int(np.argmin(hatalar))])


def _tahmin_loo(yontem, hdd, w, t, gozlem):
    """İl düzeyinde dışarıda-bırakmalı tahmin vektörü ve her katın b'si."""
    n = len(hdd)
    if yontem != "us_hdd":
        return goreli_tahmin(hdd, w, t, yontem), np.full(n, np.nan)
    tah = np.empty(n)
    bler = np.empty(n)
    for i in range(n):
        egitim = np.delete(np.arange(n), i)
        b = b_uydur(hdd, w, t, gozlem, egitim)
        bler[i] = b
        tah[i] = goreli_tahmin(hdd, w, t, "us_hdd", b)[i]
    return tah, bler


def _bolge_gozlem(donem: str) -> pd.Series:
    o = bolge_ozeti()
    o = o[o["donem"] == donem].set_index("bolge")["yillik_m3"]
    return (o.drop("ULUSAL") / o["ULUSAL"]).sort_index()


def _bolge_tahmin(yontem, il: pd.DataFrame, t: float, b: float | None) -> pd.Series:
    """Bölge tahmini: bölgedeki illerin göreli tahminlerinin w ağırlıklı ortalaması."""
    f = goreli_tahmin(il["hdd"].to_numpy(float), il["w"].to_numpy(float), t, yontem, b)
    d = pd.DataFrame({"bolge": il["bolge"], "w": il["w"].to_numpy(float), "wf": il["w"].to_numpy(float) * f})
    g = d.groupby("bolge").sum()
    return (g["wf"] / g["w"]).sort_index()


def _bolge_b_uydur(il, t, gozlem: pd.Series, egitim_bolgeleri, izgara=B_IZGARA) -> float:
    hatalar = []
    for b in izgara:
        tah = _bolge_tahmin("us_hdd", il, t, float(b))
        hatalar.append(mape(tah.loc[egitim_bolgeleri].to_numpy(), gozlem.loc[egitim_bolgeleri].to_numpy()))
    return float(izgara[int(np.argmin(hatalar))])


def _bolge_loo(yontem, il, t, gozlem: pd.Series) -> tuple[float, dict]:
    """Bölge düzeyinde dışarıda-bırakmalı MAPE ve her bölgenin tahmini."""
    tah = {}
    for bol in gozlem.index:
        egitim = [x for x in gozlem.index if x != bol]
        b = _bolge_b_uydur(il, t, gozlem, egitim) if yontem == "us_hdd" else None
        tah[bol] = float(_bolge_tahmin(yontem, il, t, b).loc[bol])
    return mape(np.array(list(tah.values())), gozlem.to_numpy()), tah


# --------------------------------------------------------------------------------------------
# Değerlendirme ve seçim
# --------------------------------------------------------------------------------------------
@lru_cache(maxsize=1)
def degerlendir(bootstrap: int = 2000, tohum: int = 0) -> dict:
    """Üç adayın hata tablosu. Döner: {'tablo': DataFrame, 'b_tum': float, 'loo': {...}, 'bootstrap': {...}}."""
    return _degerlendir_il(il_tablosu(), bootstrap, tohum)


def _degerlendir_il(il: pd.DataFrame, bootstrap: int = 2000, tohum: int = 0) -> dict:
    """degerlendir'in il tablosu parametreli gövdesi (Muğla istasyon sınaması farklı HDD ile aynı ölçütü çalıştırır)."""
    hdd = il["hdd"].to_numpy(float)
    w = il["w"].to_numpy(float)
    t = taban_payi()
    G = float(il["konut_sm3"].sum() / il["abone_sayisi"].sum())
    goz = il["hane_basi_m3_yil"].to_numpy(float) / G
    abone = il["abone_sayisi"].to_numpy(float)
    bg = _bolge_gozlem(SON12)
    bg_takvim = _bolge_gozlem(TAKVIM)
    b_tum = b_uydur(hdd, w, t, goz)

    satir, loo, bler = [], {}, {}
    for y in YONTEMLER:
        tah, b_katlar = _tahmin_loo(y, hdd, w, t, goz)
        loo[y] = np.abs(tah - goz) / goz * 100.0
        bler[y] = b_katlar
        b_u = b_tum if y == "us_hdd" else (1.0 if y == "orantili_hdd" else 0.0)
        egitim_tahmin = goreli_tahmin(hdd, w, t, y, b_u if y == "us_hdd" else None)
        ikinci, _ = _bolge_loo(y, il, t, bg)
        ikinci_tk, _ = _bolge_loo(y, il, t, bg_takvim)
        satir.append({
            "aday": ADAY_ADI[y], "yontem": y,
            "birincil_loo_mape": mape(tah, goz),
            "ikincil_loo_mape_bolge": ikinci,
            "abone_agirlikli_loo_mape": mape(tah, goz, abone),
            "ikincil_takvim2025_mape_bolge": ikinci_tk,
            "egitim_ici_mape": mape(egitim_tahmin, goz),
            "b_tum_veri": b_tum if y == "us_hdd" else np.nan,
            "b_loo_min": float(np.nanmin(b_katlar)) if y == "us_hdd" else np.nan,
            "b_loo_maks": float(np.nanmax(b_katlar)) if y == "us_hdd" else np.nan,
        })
    tablo = pd.DataFrame(satir)

    rng = np.random.default_rng(tohum)
    n = len(goz)
    bs = {}
    for y in ("orantili_hdd", "us_hdd") if bootstrap > 0 else ():
        fark = loo[y] - loo["sabit_ulusal"]          # negatif: A0'dan iyi
        ort = np.array([fark[rng.integers(0, n, n)].mean() for _ in range(bootstrap)])
        bs[y] = (float(fark.mean()), float(np.percentile(ort, 2.5)), float(np.percentile(ort, 97.5)))
    return {"tablo": tablo, "b_tum": b_tum, "loo": loo, "b_katlar": bler, "bootstrap": bs, "t": t, "G": G}


def secim(sonuc: dict | None = None) -> str:
    """Belgede önceden yazılan kural (docs/ISINMA_YONTEMI.md 3.3) -> yöntem adı."""
    d = sonuc or degerlendir()
    t = d["tablo"].set_index("yontem")
    a0_b, a0_i = t.loc["sabit_ulusal", "birincil_loo_mape"], t.loc["sabit_ulusal", "ikincil_loo_mape_bolge"]
    a1_b, a1_i = t.loc["orantili_hdd", "birincil_loo_mape"], t.loc["orantili_hdd", "ikincil_loo_mape_bolge"]
    a2_b, a2_i = t.loc["us_hdd", "birincil_loo_mape"], t.loc["us_hdd", "ikincil_loo_mape_bolge"]
    a1_ok = a1_b < a0_b and a1_i <= a0_i
    a2_ok = a2_b < a0_b and a2_b < a1_b and a2_i <= a0_i and a2_i <= a1_i
    if a2_ok:
        return "us_hdd"
    if a1_ok:
        return "orantili_hdd"
    return "sabit_ulusal"


# --------------------------------------------------------------------------------------------
# Üretim: il başına gaz miktarı
# --------------------------------------------------------------------------------------------
def _uretim_b() -> float:
    il = il_tablosu()
    G = float(il["konut_sm3"].sum() / il["abone_sayisi"].sum())
    return b_uydur(il["hdd"].to_numpy(float), il["w"].to_numpy(float), taban_payi(),
                   il["hane_basi_m3_yil"].to_numpy(float) / G)


def yontem_ayari(cfg: dict) -> str:
    """config'ten ısınma yöntemi; anahtar yoksa sabit_ulusal (geri dönüş)."""
    ik = cfg["enerji_su"]["dogalgaz"].get("iklim_olcekleme", {})
    y = ik.get("yontem", "sabit_ulusal")
    if y not in YONTEMLER:
        raise IsinmaHatasi(f"config iklim_olcekleme.yontem {y!r} geçersiz; {YONTEMLER}")
    return y


def il_gaz_m3(cfg: dict, plakalar=None) -> np.ndarray:
    """81 il için aylık doğalgaz m3 (plaka sırasıyla; plakalar verilirse o sırada).

    sabit_ulusal: her ilde miktar_aylik_yillik_ortalama. Diğerleri: taban + isinma_ulusal x f(HDD_il).
    """
    dg = cfg["enerji_su"]["dogalgaz"]
    ulusal = float(dg["miktar_aylik_yillik_ortalama"])
    y = yontem_ayari(cfg)
    il = il_tablosu()
    if y == "sabit_ulusal":
        m3 = np.full(len(il), ulusal)
    else:
        b = _uretim_b() if y == "us_hdd" else None
        m3 = ulusal * goreli_tahmin(il["hdd"].to_numpy(float), il["w"].to_numpy(float), taban_payi(), y, b)
    s = pd.Series(m3, index=il["plaka"].to_numpy())
    return s.loc[list(plakalar)].to_numpy(float) if plakalar is not None else s.to_numpy(float)



# --------------------------------------------------------------------------------------------
# Kademeli tarife kontrolü (YALNIZCA RAPOR; hesaba girmez)
# --------------------------------------------------------------------------------------------
def botas_limit_ayristir(metin: str) -> pd.DataFrame:
    """BOTAŞ 'il bazında aylık doğal gaz tüketim limitleri (Sm3)' PDF metni -> plaka, il, kasim_2026, aralik_2026.

    Başlıkta 'KASIM 2026 ARALIK 2026' iki sütun adı beklenir (yoksa hata); her il satırı 'AD sayı sayı'. Ondalık virgüldür.
    """
    if not re.search(r"KASIM\s+2026\s+ARALIK\s+2026", metin):
        raise IsinmaHatasi("BOTAŞ limit tablosu başlığı 'KASIM 2026 ARALIK 2026' bulunamadı; sütun anlamı belirsiz")
    satirlar = re.findall(r"^([A-ZÇĞİIÖŞÜ]+)\s+(\d+,\d{2})\s+(\d+,\d{2})\s*$", metin, flags=re.M)
    ak = anahtar()[["plaka", "il"]]
    harita = {ad_anahtari(r.il): (int(r.plaka), r.il) for r in ak.itertuples()}
    kayit = []
    for ad, k, a in satirlar:
        if ad_anahtari(ad) not in harita:
            raise IsinmaHatasi(f"BOTAŞ tablosunda tanınmayan il: {ad!r}")
        plaka, il = harita[ad_anahtari(ad)]
        kayit.append({"plaka": plaka, "il": il, "kasim_2026": float(k.replace(",", ".")),
                      "aralik_2026": float(a.replace(",", "."))})
    df = pd.DataFrame(kayit).sort_values("plaka").reset_index(drop=True)
    if df["plaka"].tolist() != PLAKALAR_81:
        raise IsinmaHatasi(f"BOTAŞ tablosu 81 ilin hepsini içermeli (bulunan {len(df)})")
    return df


PLAKALAR_81 = list(range(1, 82))


def botas_limit_uret(pdf: Path | str = BOTAS_PDF, yaz: bool = True) -> pd.DataFrame:
    """İndirilmiş BOTAŞ PDF'ini okuyup data/isinma_botas_limit.csv yazar (pdfplumber gerekir; ağ kullanmaz)."""
    import pdfplumber
    with pdfplumber.open(str(pdf)) as p:
        metin = "\n".join(pg.extract_text() or "" for pg in p.pages)
    df = botas_limit_ayristir(metin)
    df["kaynak"] = f"BOTAŞ konut kademeli fiyat il bazında aylık tüketim limitleri (Sm3), {BOTAS_URL}"
    if yaz:
        df.to_csv(BOTAS_CSV, index=False, encoding="utf-8")
    return df


def botas_limit_oku() -> pd.DataFrame:
    return pd.read_csv(BOTAS_CSV, encoding="utf-8-sig").sort_values("plaka").reset_index(drop=True)


def _ulusal_aylik_m3(yil: int, ay: int) -> float:
    g = pd.read_csv(GAZ_BOLGE_CSV, encoding="utf-8-sig")
    s = g[(g["bolge"] == "ULUSAL") & (g["yil"] == yil) & (g["ay"] == ay)]
    if len(s) != 1:
        raise IsinmaHatasi(f"GAZBİR ULUSAL satırı yok: {yil}-{ay}")
    return float(s["ulusal_m3_hesap"].iloc[0])


def kademe_kontrol(cfg: dict | None = None) -> pd.DataFrame:
    """Kış ayı 1+1 tüketimi il limitini aşıyor mu (yalnızca rapor; maaş hesabına GİRMEZ).

    Aylık model: tuketim_ay = taban_ay + (ulusal_ay - taban_ay) x f(HDD_il); ulusal_ay = GAZBİR ULUSAL hane başı m3 x oda oranı
    (0,5603), taban_ay = t x 48,1. Aralık 2025 ve Ocak 2026 için hesaplanır. Limit: BOTAŞ güncel tablosunun Aralık 2026 sütunu
    (Ocak sütunu bu tabloda yoktur; Ocak tüketimi Aralık limitiyle karşılaştırılır, bu yüzden aşım sayısı üst sınırdır).
    Hem yapılandırılan yöntem hem sabit_ulusal için hesaplanır.
    """
    from .sepet import yukle_config
    cfg = cfg or yukle_config()
    oda = float(cfg["enerji_su"]["olcek_orani"]["deger"])
    ulusal = float(cfg["enerji_su"]["dogalgaz"]["miktar_aylik_yillik_ortalama"])
    il = il_tablosu()
    t = taban_payi()
    y = yontem_ayari(cfg)
    f = {"yapilandirilan": carpan(il["hdd"].to_numpy(float), il["w"].to_numpy(float), y, _uretim_b() if y == "us_hdd" else None),
         "sabit": np.ones(len(il))}
    lim = botas_limit_oku().set_index("plaka")
    out = pd.DataFrame({"plaka": il["plaka"], "il": il["il"], "limit_aralik_2026": lim.loc[il["plaka"], "aralik_2026"].to_numpy()})
    for ad, (yil, ay) in {"aralik_2025": (2025, 12), "ocak_2026": (2026, 1)}.items():
        nat = _ulusal_aylik_m3(yil, ay) * oda
        for tur, fv in f.items():
            m3 = ulusal * t + (nat - ulusal * t) * fv
            out[f"m3_{ad}_{tur}"] = m3
            out[f"oran_{ad}_{tur}"] = m3 / out["limit_aralik_2026"]
    out["asim_aralik_2025_yapilandirilan"] = out["oran_aralik_2025_yapilandirilan"] > 1.0
    out["asim_ocak_2026_yapilandirilan"] = out["oran_ocak_2026_yapilandirilan"] > 1.0
    out["asim_ocak_2026_sabit"] = out["oran_ocak_2026_sabit"] > 1.0
    return out

# --------------------------------------------------------------------------------------------
# Muğla istasyon temsil sınaması (docs/ISINMA_YONTEMI.md bölüm 10; kural sonuçlardan önce yazıldı)
# --------------------------------------------------------------------------------------------
MUGLA_PLAKA = 48
MUGLA_MADDI_ORAN = 0.80      # aday HDD / şehir istasyonu HDD <= 0,80 (en az %20 küçük) ise temsil sorunu maddidir
MUGLA_MIN_KAPSAM = 0.70      # istasyonu olan ilçelerin nüfus payı bunun altındaysa aday kullanılamaz
MUGLA_CSV = CIKTI_DIZINI / "isinma_mugla_duyarlilik.csv"


def mugla_istisna_ayari(cfg: dict) -> bool:
    """config iklim_olcekleme.istasyon_istisnasi.mugla_ilce_agirlikli (yoksa False: il merkezi kuralı)."""
    ik = cfg["enerji_su"]["dogalgaz"].get("iklim_olcekleme", {})
    return bool((ik.get("istasyon_istisnasi") or {}).get("mugla_ilce_agirlikli", False))


def _mugla_satir(il: pd.DataFrame, hdd_mugla: float, ulusal: float, t: float) -> dict:
    """Muğla HDD'si değiştirilmiş il tablosunda ölçütün aynısı (b yeniden uydurulur, HDD_ref yeniden kurulur)."""
    il2 = il.copy()
    il2.loc[il2["plaka"] == MUGLA_PLAKA, "hdd"] = hdd_mugla
    d = _degerlendir_il(il2, bootstrap=0)
    tb = d["tablo"].set_index("yontem").loc["us_hdd"]
    f = goreli_tahmin(il2["hdd"].to_numpy(float), il2["w"].to_numpy(float), t, "us_hdd", d["b_tum"])
    i = int(np.flatnonzero(il2["plaka"].to_numpy() == MUGLA_PLAKA)[0])
    gozlem = float(il2["hane_basi_m3_yil"].iloc[i]) / d["G"]
    return {"hdd": hdd_mugla, "b": d["b_tum"], "birincil_loo_mape": float(tb["birincil_loo_mape"]),
            "ikincil_loo_mape_bolge": float(tb["ikincil_loo_mape_bolge"]), "secim": secim(d),
            "mugla_gaz_m3": float(ulusal * f[i]), "mugla_tahmin_orani": float(f[i]), "mugla_gozlem_orani": gozlem,
            "mugla_mutlak_hata_yuzde": abs(float(f[i]) - gozlem) / gozlem * 100.0}


def mugla_sinama(cfg: dict | None = None, mgm: pd.DataFrame | None = None, nufus: pd.DataFrame | None = None) -> dict:
    """Muğla için il merkezi istasyonu ile nüfus ağırlıklı ilçe HDD'sinin (ve tek tek ilçe istasyonlarının) karşılaştırması.

    Karar (önceden yazılan kural): istisna YALNIZCA (a) aday HDD <= MUGLA_MADDI_ORAN x şehir HDD'si, (b) aday birincil LOO MAPE'si
    mevcudundan kesin küçük, (c) aday ikincil LOO MAPE'si mevcudundan büyük değil, (d) kapsanan nüfus payı >= MUGLA_MIN_KAPSAM ise.
    Döner: {'tablo', 'karar', 'kosullar', 'kapsam', 'alt_hdd', 'ilceler'}.
    """
    from . import isinma_veri as iv
    from .sepet import yukle_config
    cfg = cfg or yukle_config()
    vcfg = iv.config_yukle()
    ilceler = iv.mugla_ilce_hdd_tablosu(vcfg, mgm=mgm, nufus=nufus)
    var = ilceler[ilceler["istasyon"].notna()]
    kapsam = float(var["nufus"].sum() / ilceler["nufus"].sum())
    alt = float(np.average(var["hdd"], weights=var["nufus"]))
    il = il_tablosu()
    sehir = float(il.loc[il["plaka"] == MUGLA_PLAKA, "hdd"].iloc[0])
    ulusal = float(cfg["enerji_su"]["dogalgaz"]["miktar_aylik_yillik_ortalama"])
    t = taban_payi()
    adaylar = [("il_merkezi_istasyonu (MUĞLA)", sehir), ("ilce_nufus_agirlikli", alt)]
    adaylar += [(f"ilce: {r.ilce} ({r.istasyon})", float(r.hdd)) for r in var.itertuples() if r.ilce != "Menteşe"]
    satir = []
    for ad, h in adaylar:
        r = _mugla_satir(il, h, ulusal, t)
        r["varyant"] = ad
        satir.append(r)
    tablo = pd.DataFrame(satir)[["varyant", "hdd", "b", "birincil_loo_mape", "ikincil_loo_mape_bolge", "secim", "mugla_gaz_m3",
                                 "mugla_tahmin_orani", "mugla_gozlem_orani", "mugla_mutlak_hata_yuzde"]]
    mevcut = tablo.iloc[0]
    # TL etkisi: fiyat ve çarpan mevcut maaş çıktısından (aynı yapılandırmada gaz TL / gaz m3)
    maas = pd.read_csv(MAAS_CSV).set_index("plaka")
    fiyat = float(maas.loc[MUGLA_PLAKA, "dogalgaz"]) / float(il_gaz_m3(cfg, [MUGLA_PLAKA])[0])
    carpan_gider = float(cfg["parametreler"]["beklenmedik_gider_carpani"])
    tablo["mugla_gaz_tl_fark"] = (tablo["mugla_gaz_m3"] - mevcut["mugla_gaz_m3"]) * fiyat
    tablo["mugla_net_fark_tl"] = tablo["mugla_gaz_tl_fark"] * carpan_gider
    a = tablo.iloc[1]
    kosullar = {
        "a_hdd_en_az_yuzde20_kucuk": bool(alt <= MUGLA_MADDI_ORAN * sehir),
        "b_birincil_kesin_kucuk": bool(a["birincil_loo_mape"] < mevcut["birincil_loo_mape"]),
        "c_ikincil_buyuk_degil": bool(a["ikincil_loo_mape_bolge"] <= mevcut["ikincil_loo_mape_bolge"]),
        "d_kapsam_yeterli": bool(kapsam >= MUGLA_MIN_KAPSAM),
    }
    return {"tablo": tablo, "karar": all(kosullar.values()), "kosullar": kosullar, "kapsam": kapsam, "alt_hdd": alt,
            "sehir_hdd": sehir, "ilceler": ilceler}


# --------------------------------------------------------------------------------------------
# Etki tablosu
# --------------------------------------------------------------------------------------------
def etki_tablosu(onceki_csv: Path | str = ONCEKI_CSV, yeni_csv: Path | str = MAAS_CSV,
                 cfg: dict | None = None) -> pd.DataFrame:
    """İl başına eski/yeni gaz (m3 ve TL), net, brüt, fark ve net sırası değişimi.

    sira: net aylık büyükten küçüğe, 1 = en yüksek. sira_degisimi = sira_eski - sira_yeni (pozitif: sırada yukarı çıktı).
    """
    from .sepet import yukle_config
    onc = pd.read_csv(onceki_csv).set_index("plaka")
    yen = pd.read_csv(yeni_csv).set_index("plaka")
    cfg = cfg or yukle_config()
    sabit = float(cfg["enerji_su"]["dogalgaz"]["miktar_aylik_yillik_ortalama"])
    fiyat = (onc["dogalgaz"] / sabit).iloc[0]
    out = pd.DataFrame({"plaka": onc.index, "il": onc["il"].to_numpy()}).set_index("plaka")
    out["gaz_m3_eski"] = onc["dogalgaz"] / fiyat
    out["gaz_m3_yeni"] = yen["dogalgaz"] / fiyat
    out["gaz_tl_eski"] = onc["dogalgaz"]
    out["gaz_tl_yeni"] = yen["dogalgaz"]
    out["net_eski"] = onc["net_aylik"]
    out["net_yeni"] = yen["net_aylik"]
    out["net_fark"] = out["net_yeni"] - out["net_eski"]
    out["brut_eski"] = onc["brut_aylik"]
    out["brut_yeni"] = yen["brut_aylik"]
    out["brut_fark"] = out["brut_yeni"] - out["brut_eski"]
    out["sira_eski"] = out["net_eski"].rank(ascending=False, method="min").astype(int)
    out["sira_yeni"] = out["net_yeni"].rank(ascending=False, method="min").astype(int)
    out["sira_degisimi"] = out["sira_eski"] - out["sira_yeni"]
    return out.reset_index()


# --------------------------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Doğalgaz ısınma ölçeklemesi: aday hata tablosu ve etki")
    ap.add_argument("--kademe", action="store_true", help="BOTAŞ PDF'ini ayrıştır (data/isinma_botas_limit.csv) ve cikti/isinma_kademe_kontrol.csv yaz")
    ap.add_argument("--mugla", action="store_true", help="Muğla istasyon temsil sınaması: cikti/isinma_mugla_duyarlilik.csv (bölüm 10)")
    ap.add_argument("--etki", action="store_true", help="cikti/isinma_etkisi.csv yaz (önce: isinma_oncesi_maas.csv)")
    a = ap.parse_args(argv)
    if a.kademe:
        botas_limit_uret()
        k = kademe_kontrol()
        k.to_csv(KADEME_CSV, index=False, encoding="utf-8")
        print("yazıldı:", BOTAS_CSV, "ve", KADEME_CSV)
        return 0
    if a.mugla:
        m = mugla_sinama()
        m["tablo"].to_csv(MUGLA_CSV, index=False, encoding="utf-8")
        pd.set_option("display.width", 220)
        print(m["tablo"].round(3).to_string(index=False))
        print(f"kapsanan nüfus payı {m['kapsam']:.3f}; ağırlıklı ilçe HDD {m['alt_hdd']:.1f} (şehir {m['sehir_hdd']:.1f})")
        print("koşullar:", m["kosullar"], "-> istisna:", m["karar"], "| config:", mugla_istisna_ayari(__import__("gecim81.sepet", fromlist=["x"]).yukle_config()))
        print("yazıldı:", MUGLA_CSV)
        return 0
    if a.etki:
        e = etki_tablosu()
        e.to_csv(ETKI_CSV, index=False, encoding="utf-8")
        print("yazıldı:", ETKI_CSV)
        return 0
    d = degerlendir()
    pd.set_option("display.width", 200)
    print(d["tablo"].round(3).to_string(index=False))
    print(f"taban payı t = {d['t']:.4f};  ulusal G = {d['G']:.1f} m3/yıl")
    print("bootstrap (LOO |hata| farkı, A0'a göre, yüzde puan: ort, %2,5, %97,5):")
    for y, v in d["bootstrap"].items():
        print(f"  {ADAY_ADI[y]}: {v[0]:+.2f} [{v[1]:+.2f}, {v[2]:+.2f}]")
    print("SEÇİM:", secim(d))
    d["tablo"].to_csv(ADAY_HATA_CSV, index=False, encoding="utf-8")
    print("yazıldı:", ADAY_HATA_CSV)
    return 0


if __name__ == "__main__":
    sys.exit(main())
