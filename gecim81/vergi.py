"""2026 ücretli çalışan brütleştirme: net maaştan brüt maaşa ve geri.

Kurallar config/vergi_2026.yaml dosyasından okunur (kodda sabit sayı yok). Hesap ay ay yapılır:
  SGK işçi payı  = %14 x min(brüt, tavan)
  İşsizlik       = %1  x min(brüt, tavan)
  GV matrahı     = brüt - SGK - işsizlik
  Gelir vergisi  = kümülatif matrah üzerinden dilimli tarife; ayın vergisi = V(kümülatif) - V(önceki kümülatif)
  Damga vergisi  = binde 7,59 x brüt
  İstisna        = asgari ücretin aynı yöntemle hesaplanan kendi gelir ve damga vergisi
  Net            = brüt - SGK - işsizlik - (GV - GV istisnası) - (damga - damga istisnası)

İstisna çalışanın o ayki vergisini aşamaz (asgari ücretin altında vergi negatif olmaz).
Net, yıl içinde değişir (kümülatif matrah dilim atlar); hedef yıllık ORTALAMA nettir.

v1 tek kişi içindir. Hane sürümünde her çalışan için ayrı bordro_yil çağrılır; bu modülde kişi sayısı yoktur.
"""
from __future__ import annotations

import functools
from pathlib import Path

import pandas as pd
import yaml

from . import CONFIG_DIZINI

CONFIG_YOLU: Path = CONFIG_DIZINI / "vergi_2026.yaml"
AY_SAYISI = 12
BORDRO_SUTUNLARI = [
    "ay", "brut", "sgk", "issizlik", "matrah", "kumulatif_matrah",
    "gv", "gv_istisnasi", "damga", "damga_istisnasi", "net",
]


class VergiHatasi(ValueError):
    """Vergi parametresi ya da girdi geçersiz."""


@functools.lru_cache(maxsize=None)
def _config(yol: str = str(CONFIG_YOLU)) -> dict:
    with open(yol, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def parametreler() -> dict:
    """Vergi parametrelerinin (config/vergi_2026.yaml) kopyası."""
    import copy
    return copy.deepcopy(_config())


def _dilimler() -> list[tuple[float, float]]:
    """[(üst sınır, oran), ...]; son dilimin üst sınırı sonsuz."""
    sonuc = []
    for d in _config()["gelir_vergisi"]["dilimler"]:
        ust = float("inf") if d["ust_sinir"] is None else float(d["ust_sinir"])
        sonuc.append((ust, float(d["oran"])))
    return sonuc


def gelir_vergisi_kumulatif(matrah: float) -> float:
    """Yıllık kümülatif matrah için dilimli gelir vergisi (TL)."""
    vergi, alt = 0.0, 0.0
    for ust, oran in _dilimler():
        if matrah <= alt:
            break
        vergi += (min(matrah, ust) - alt) * oran
        alt = ust
    return vergi


def _asgari_istisna_dizisi() -> tuple[list[float], float]:
    """Asgari ücretin 12 aylık gelir vergisi (ay ay) ve aylık damga vergisi.

    Asgari ücretin kendi kümülatif matrahı yılın ikinci yarısında dilim atladığı için aylık GV istisnası
    sabit değildir.
    """
    c = _config()
    isci = c["sgk_isci"]
    brut = float(c["asgari_ucret"]["brut_aylik"])
    prim = min(brut, float(isci["tavan_aylik"]))
    matrah = brut - prim * (float(isci["sgk_orani"]) + float(isci["issizlik_orani"]))
    gv_ay, kum, onceki = [], 0.0, 0.0
    for _ in range(AY_SAYISI):
        kum += matrah
        v = gelir_vergisi_kumulatif(kum)
        gv_ay.append(v - onceki)
        onceki = v
    damga = brut * float(c["damga_vergisi"]["oran"])
    return gv_ay, damga


def bordro_yil(brut_aylik: float) -> pd.DataFrame:
    """Her ay aynı brüt maaşla 12 aylık bordro. Sütunlar BORDRO_SUTUNLARI.

    Brüt ay boyunca sabittir (zam yok). Birimler TL, tüm değerler yuvarlanmamış (kuruşa yuvarlama yok).
    """
    brut = float(brut_aylik)
    if not brut >= 0:  # NaN'ı da yakalar
        raise VergiHatasi(f"Brüt maaş negatif ya da geçersiz: {brut_aylik!r}")
    c = _config()
    isci = c["sgk_isci"]
    prim_matrahi = min(brut, float(isci["tavan_aylik"]))
    sgk = prim_matrahi * float(isci["sgk_orani"])
    issizlik = prim_matrahi * float(isci["issizlik_orani"])
    matrah = brut - sgk - issizlik
    damga = brut * float(c["damga_vergisi"]["oran"])
    istisna_gv_ay, istisna_damga = _asgari_istisna_dizisi()

    satirlar, kum, onceki_vergi = [], 0.0, 0.0
    for ay in range(1, AY_SAYISI + 1):
        kum += matrah
        v = gelir_vergisi_kumulatif(kum)
        gv = v - onceki_vergi
        onceki_vergi = v
        gv_ist = min(gv, istisna_gv_ay[ay - 1])
        damga_ist = min(damga, istisna_damga)
        net = brut - sgk - issizlik - (gv - gv_ist) - (damga - damga_ist)
        satirlar.append({
            "ay": ay, "brut": brut, "sgk": sgk, "issizlik": issizlik, "matrah": matrah,
            "kumulatif_matrah": kum, "gv": gv, "gv_istisnasi": gv_ist,
            "damga": damga, "damga_istisnasi": damga_ist, "net": net,
        })
    return pd.DataFrame(satirlar, columns=BORDRO_SUTUNLARI)


def yillik_ortalama_net(brut: float) -> float:
    """12 aylık netin aritmetik ortalaması (TL/ay)."""
    return float(bordro_yil(brut)["net"].mean())


def brutlestir(hedef_yillik_ortalama_net: float, hassasiyet: float = 0.01) -> float:
    """Yıllık ortalama neti hedefe eşitleyen aylık brüt maaş (ikiye bölme).

    Dönen brüt kuruşa yuvarlanır; yuvarlama neti en çok ~0,005 TL oynatır (net-brüt eğimi <= 1).
    hassasiyet: ikiye bölmenin brüt cinsinden duracağı aralık genişliği (TL).
    """
    hedef = float(hedef_yillik_ortalama_net)
    if not hedef >= 0:
        raise VergiHatasi(f"Hedef net negatif ya da geçersiz: {hedef_yillik_ortalama_net!r}")
    if hedef == 0:
        return 0.0
    # Net <= brüt olduğundan brüt >= hedef: alt sınır hedefin kendisi. Üst sınırı net hedefi aşana kadar büyüt.
    alt, ust = hedef, max(hedef, 1.0) * 2
    for _ in range(200):
        if yillik_ortalama_net(ust) >= hedef:
            break
        ust *= 2
    else:  # pragma: no cover
        raise VergiHatasi("Üst sınır bulunamadı")
    # Aralığı hassasiyetin onda birine indir; sonra kuruşa yuvarla.
    while ust - alt > hassasiyet / 10:
        orta = (alt + ust) / 2
        if yillik_ortalama_net(orta) < hedef:
            alt = orta
        else:
            ust = orta
    return round((alt + ust) / 2, 2)


def isveren_maliyeti(brut: float, oran: float = 0.2175) -> float:
    """İşverenin aylık toplam maliyeti = brüt x (1 + işveren SGK payı).

    Varsayılan oran 0,2175 imalat dışı teşvikli orandır (config/vergi_2026.yaml sgk_isveren.varsayilan_oran).
    Yaklaşım: prim tavanı üstü kazançta işveren payı da tavanla sınırlıdır.
    """
    brut = float(brut)
    tavan = float(_config()["sgk_isci"]["tavan_aylik"])
    return brut + min(brut, tavan) * float(oran)
