"""Hane hesabı: yetişkin 1 ya da 2, çocuk 0-4 (10 hane tipi: y1c0 ... y2c4).

Yöntem ve gerekçeler: docs/HANE_YONTEMI.md. Girdiler: config/hane.yaml (dış rakam taşımaz). Bu modül hane tipinden
şu ölçekleri üretir; sepet.il_sepeti bunları mevcut tek kişi hesabına en küçük bağlamayla uygular:

    ev        : oda = 1 (hane) + 1 (yetişkin ya da çift odası) + ceil(çocuk/2)  [Eurostat aşırı kalabalık ölçütü];
                m2 = 50 x resmi tip büyüklüğü oranları zinciri (Ev Sahibi Türkiye 65/55, TOKİ duyuruları ortanca 3+1/2+1);
                küçük daire primi m2'ye göre doğrusal sönümlenir.
    enerji    : elektrik 132 kWh x n^epsilon, su n ile doğrusal, doğalgaz = taban x n^epsilon + ısınma x m2/50.
    gıda      : TÜBER grup porsiyon oranları (çocuk 1800 kcal; ikinci yetişkin 2200 kcal).
    göreli    : çapa TEK kişilik ulusal gıda; ölçek bir kez uygulanır (gıda katsayısı | yetişkin sayısı | n^epsilon).

Tek kişi (y1c0) için hiçbir ölçek uygulanmaz: sepet.il_sepeti o durumda eski hesabı aynen çalıştırır, y1c0 çıktısı
bayt bayt eskidir (tests/test_hane.py T1).

Çalıştırma:
    PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.hane              # cikti/hane_81_il.csv
    PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.hane --duyarlilik # cikti/hane_duyarlilik.csv (hesaba girmez)
"""
from __future__ import annotations

import argparse
import copy
import math
import sys
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from . import CIKTI_DIZINI, CONFIG_DIZINI
from . import veri as _veri

CONFIG_YOLU = CONFIG_DIZINI / "hane.yaml"
HANE_CSV = CIKTI_DIZINI / "hane_81_il.csv"
DUYARLILIK_CSV = CIKTI_DIZINI / "hane_duyarlilik.csv"
VARSAYILAN = "y1c0"

SUTUNLAR = (
    ["plaka", "il", "hane_tipi", "yetiskin", "cocuk", "oda_tipi", "m2"]
    + ["kira", "gida", "enerji_su", "ulasim", "giyim", "ev_esyasi_bakim", "saglik", "iletisim", "sosyal_kultur",
       "kisisel_bakim_cesitli", "egitim", "aidat", "elektrik", "dogalgaz", "su"]
    + ["ara_toplam", "beklenmedik", "net", "net_alt90", "net_ust90",
       "brut_tek_gelir", "brut_iki_gelir_kisi_basi", "isveren_maliyeti_tek",
       "kira_m2", "kira_kaynagi", "kira_modeli"]
)
KALEM_SUTUNLARI = ["kira", "gida", "enerji_su", "ulasim", "giyim", "ev_esyasi_bakim", "saglik", "iletisim",
                   "sosyal_kultur", "kisisel_bakim_cesitli"]
OLCEK_TURLERI = ("gida_katsayisi", "yetiskin_sayisi", "kisi_ussu")


class HaneHatasi(ValueError):
    """Hane hesabı için girdi ya da config tutarsızlığı."""


# --------------------------------------------------------------------------------------------
# Config
# --------------------------------------------------------------------------------------------
@lru_cache(maxsize=2)
def _oku(yol: str) -> dict:
    with open(yol, encoding="utf-8") as f:
        return yaml.safe_load(f)


def yukle_config(yol: Path | str | None = None) -> dict:
    """config/hane.yaml içeriği (her çağrıda derin kopya)."""
    return copy.deepcopy(_oku(str(yol or CONFIG_YOLU)))


def hane_tipleri(cfg: dict | None = None) -> dict[str, dict]:
    """id -> {yetiskin, cocuk, ad, oda, oda_tipi}; config sırasıyla."""
    cfg = cfg or yukle_config()
    return dict(cfg["hane_tipleri"])


def hane_kimligi(yetiskin: int, cocuk: int) -> str:
    return f"y{int(yetiskin)}c{int(cocuk)}"


# --------------------------------------------------------------------------------------------
# Ev: oda sayısı, m2, küçük daire primi
# --------------------------------------------------------------------------------------------
def oda_sayisi(yetiskin: int, cocuk: int, cfg: dict | None = None, *, ikinci_yetiskin: str | None = None,
               cocuk_12_17: bool = False) -> int:
    """Eurostat aşırı kalabalık ölçütünün asgari oda sayısı (TÜİK tanımıyla salon dahil, mutfak hariç).

    oda = hane odası + (tek yetişkin odası | çift odası) + ceil(çocuk / 2)   (çocuklar 12 yaş altı)
    ikinci_yetiskin 'ayri_yetiskin' ise her yetişkine ayrı oda. cocuk_12_17: her çocuğa bir oda (duyarlılık).
    """
    cfg = cfg or yukle_config()
    k = cfg["konut"]["oda_kurali"]
    ikinci = ikinci_yetiskin or cfg["yetiskin"]["ikinci_yetiskin"]
    if yetiskin not in (1, 2) or cocuk < 0:
        raise HaneHatasi(f"yetişkin 1 ya da 2, çocuk >= 0 olmalı: ({yetiskin}, {cocuk})")
    if yetiskin == 1:
        yo = int(k["tek_yetiskin_odasi"])
    elif ikinci == "es_partner":
        yo = int(k["cift_odasi"])
    elif ikinci == "ayri_yetiskin":
        yo = 2 * int(k["tek_yetiskin_odasi"])
    else:
        raise HaneHatasi(f"ikinci_yetiskin 'es_partner' ya da 'ayri_yetiskin' olmalı: {ikinci!r}")
    if cocuk_12_17:
        co = int(cocuk)
    else:
        c = k["cocuk_odasi_12_alti"]
        co = math.ceil(cocuk / int(c["cocuk_sayisi_basina"])) * int(c["oda"])
    return int(k["hane_odasi"]) + yo + co


def oda_tipi(oda: int) -> str:
    """TÜİK oda sayısı (salon dahil) -> '1+1', '2+1', '3+1'."""
    if oda < 2:
        raise HaneHatasi(f"oda sayısı en az 2 olmalı: {oda}")
    return f"{oda - 1}+1"


def toki_ortancalari(cfg: dict | None = None) -> tuple[float, float]:
    """TOKİ satış duyurularının en küçük 2+1 ve 3+1 net alanlarının ortancası (m2)."""
    cfg = cfg or yukle_config()
    d = cfg["konut"]["m2"]["toki_satis_duyurulari"]["duyurular"]
    return (float(np.median([x["net_2arti1"] for x in d])), float(np.median([x["net_3arti1"] for x in d])))


def _zincir_orani(blok: dict, cfg: dict) -> float:
    m2 = cfg["konut"]["m2"]
    if blok["kaynak"] == "ev_sahibi_turkiye":
        t = m2["ev_sahibi_turkiye"]["m2_tipler"]
        pay = t.get(f"{blok['pay_tip']}_en_kucuk", t.get(blok["pay_tip"]))
        payda = t.get(f"{blok['payda_tip']}_en_kucuk", t.get(blok["payda_tip"]))
        return float(pay) / float(payda)
    if blok["kaynak"] == "toki_satis_duyurulari":
        o2, o3 = toki_ortancalari(cfg)
        tablo = {"2+1": o2, "3+1": o3}
        return tablo[blok["pay_tip"]] / tablo[blok["payda_tip"]]
    raise HaneHatasi(f"bilinmeyen m2 kaynağı: {blok['kaynak']!r}")


def m2_tablosu(cfg: dict | None = None, alan_tek: float | None = None, *, mutlak: bool = False) -> dict[int, float]:
    """oda sayısı -> m2. Tek kişi 1+1 = 50 m2 (config/sepet.yaml konut.alan_m2) sabittir; diğer odalar resmi tip
    büyüklüklerinin oranlarıyla 50'ye bağlanır. mutlak=True yalnızca duyarlılıktır (resmi tip büyüklükleri aynen)."""
    cfg = cfg or yukle_config()
    if mutlak:
        return {int(o): float(v) for o, v in cfg["konut"]["m2"]["mutlak_ust_senaryo"].items()}
    sonuc: dict[int, float] = {}
    onceki: int | None = None
    for blok in cfg["konut"]["m2"]["zincir"]:
        oda = int(blok["oda"])
        if blok["m2_yontemi"] == "sabit":
            sonuc[oda] = float(blok["m2"])
            if alan_tek is not None and float(blok["m2"]) != float(alan_tek):
                raise HaneHatasi(f"hane.yaml tek kişi m2 {blok['m2']} ile sepet.yaml alan_m2 {alan_tek} aynı olmalı")
        else:
            if onceki is None:
                raise HaneHatasi("m2 zincirinin ilk halkası 'sabit' olmalı")
            sonuc[oda] = sonuc[onceki] * _zincir_orani(blok, cfg)
        onceki = oda
    return sonuc


# --------------------------------------------------------------------------------------------
# Enerji ve su: kişi ölçek üssü
# --------------------------------------------------------------------------------------------
@lru_cache(maxsize=1)
def _n_ortalama_onbellek() -> float:
    g = _veri.oku_gostergeler()
    sutun = [c for c in g.columns if c.startswith("Ortalama hanehalkı büyüklüğü")]
    if len(sutun) != 1:
        raise HaneHatasi(f"'Ortalama hanehalkı büyüklüğü' sütunu bulunamadı: {sutun}")
    o = _veri.oku_oda_sayisi().set_index("plaka")["hane_sayisi"].astype(float)
    w = o.reindex(g["plaka"]).to_numpy(float)
    v = g[sutun[0]].to_numpy(float)
    if not (np.isfinite(w).all() and np.isfinite(v).all() and (w > 0).all() and (v > 0).all()):
        raise HaneHatasi("hane büyüklüğü ya da hane sayısı eksik / pozitif değil")
    return float(np.average(v, weights=w))


def n_ortalama_hane() -> float:
    """Ulusal ortalama hane büyüklüğü: 81 il TÜİK ADNKS ortalaması, il hane sayılarıyla (BKNA 2021) ağırlıklı."""
    return _n_ortalama_onbellek()


def epsilon(sepet_cfg: dict, cfg: dict | None = None) -> float:
    """epsilon = ln(E_hane / E_1) / ln(n_ortalama_hane); E_1 = tek kişi aylık kWh (sepet.yaml), E_hane = ulusal hane ortalaması."""
    cfg = cfg or yukle_config()
    e1 = float(sepet_cfg["enerji_su"]["elektrik"]["miktar_aylik"])
    e_hane = float(cfg["enerji_su"]["kisi_ustu"]["sayisal_girdiler"]["E_hane_kwh_yil"]) / 12.0
    n = n_ortalama_hane()
    eps = math.log(e_hane / e1) / math.log(n)
    if not (0.0 < eps < 1.0):
        raise HaneHatasi(f"epsilon 0 ile 1 arasında olmalı: {eps}")
    return eps


# --------------------------------------------------------------------------------------------
# Gıda: TÜBER grup çarpanları
# --------------------------------------------------------------------------------------------
def gida_grup_carpani(grup: str, kcal: int, cfg: dict | None = None) -> float:
    """carpan(grup, kcal) = desen[kcal][grup] / desen[2200][grup]; TÜBER dışı kalemde kcal / 2200."""
    cfg = cfg or yukle_config()
    taban = int(cfg["gida"]["birinci_yetiskin"]["enerji_kcal"])
    if grup == "tuber_disi":
        return float(kcal) / float(taban)
    d = cfg["gida"]["desenler"]
    if kcal not in d or taban not in d:
        raise HaneHatasi(f"TÜBER deseni yok: {kcal} kcal")
    if grup not in d[taban]:
        raise HaneHatasi(f"bilinmeyen TÜBER grubu: {grup!r}")
    return float(d[kcal][grup]) / float(d[taban][grup])


# --------------------------------------------------------------------------------------------
# Hane planı
# --------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class HanePlani:
    """Bir hane tipinin hesap ölçekleri. sepet.il_sepeti bunu tek kişi hesabına çarpan olarak uygular."""
    hane_tipi: str
    yetiskin: int
    cocuk: int
    oda: int
    oda_tipi: str
    m2: float
    alan_tek: float
    epsilon: float
    prim_yontemi: str
    a_ref: float
    cocuk_kcal: int
    ikinci_kcal: int
    birinci_kcal: int
    olcek_haritasi: dict
    cfg: dict

    @property
    def n(self) -> int:
        return self.yetiskin + self.cocuk

    @property
    def kisi_olcegi(self) -> float:
        """n ^ epsilon (elektrik, doğalgaz tabanı, ev eşyası, iletişim)."""
        return float(self.n) ** self.epsilon

    @property
    def isinma_olcegi(self) -> float:
        """ısıtılan alan oranı m2 / 50."""
        return self.m2 / self.alan_tek

    def prim_carpani(self, prim_50) -> np.ndarray:
        """50 m2'lik 1+1 için verilen küçük daire primi (il vektörü) -> bu hanenin evi için prim.

        sonumlu: prim(m2) = 1 + (prim_50 - 1) x (A_ref - m2) / (A_ref - 50), m2 >= A_ref ise 1; sabit: aynen.
        """
        p = np.asarray(prim_50, float)
        if self.prim_yontemi == "sabit" or self.m2 == self.alan_tek:
            return p
        if self.prim_yontemi != "sonumlu":
            raise HaneHatasi(f"prim yöntemi 'sonumlu' ya da 'sabit' olmalı: {self.prim_yontemi!r}")
        if self.m2 >= self.a_ref:
            return np.ones_like(p)
        sonum = (self.a_ref - self.m2) / (self.a_ref - self.alan_tek)
        return 1.0 + (p - 1.0) * sonum

    def gida_carpani(self, grup: str) -> float:
        """Hane gıdasının tek kişilik (2200 kcal) gıdaya oranı, bir TÜBER grubu için."""
        c = gida_grup_carpani(grup, self.birinci_kcal, self.cfg)
        if self.yetiskin == 2:
            c += gida_grup_carpani(grup, self.ikinci_kcal, self.cfg)
        if self.cocuk:
            c += self.cocuk * gida_grup_carpani(grup, self.cocuk_kcal, self.cfg)
        return c

    def gorece_olcek(self, kalem_id: str, gida_katsayisi: float) -> float:
        """Göreli kalemin hane ölçeği (çapa tek kişilik ulusal gıdadır; ölçek bir kez girer)."""
        tur = self.olcek_haritasi.get(kalem_id)
        if tur == "gida_katsayisi":
            return gida_katsayisi
        if tur == "yetiskin_sayisi":
            return float(self.yetiskin)
        if tur == "kisi_ussu":
            return self.kisi_olcegi
        raise HaneHatasi(f"göreli kalem {kalem_id!r} için hane ölçeği tanımsız (hane.yaml > gorece.olcekler)")


def _olcek_haritasi(cfg: dict) -> dict:
    h = {}
    for tur, b in cfg["gorece"]["olcekler"].items():
        if tur not in OLCEK_TURLERI:
            raise HaneHatasi(f"bilinmeyen ölçek türü {tur!r}")
        for k in b["kalemler"]:
            if k in h:
                raise HaneHatasi(f"{k!r} iki ölçek türünde")
            h[k] = tur
    return h


def plan(hane_tipi: str, sepet_cfg: dict, cfg: dict | None = None, **ayar) -> HanePlani:
    """Hane tipinin hesap planı.

    ayar (yalnızca duyarlılık; hepsi yoksa varsayılan model): epsilon, cocuk_kcal, ikinci_kcal, prim_yontemi,
    mutlak_m2 (resmi tip büyüklükleri aynen), cocuk_12_17_oda (her çocuğa ayrı oda), ikinci_yetiskin ('ayri_yetiskin').
    """
    cfg = cfg or yukle_config()
    bilinen = {"epsilon", "cocuk_kcal", "ikinci_kcal", "prim_yontemi", "mutlak_m2", "cocuk_12_17_oda", "ikinci_yetiskin"}
    if set(ayar) - bilinen:
        raise HaneHatasi(f"bilinmeyen ayar: {sorted(set(ayar) - bilinen)}")
    tipler = cfg["hane_tipleri"]
    if hane_tipi not in tipler:
        raise HaneHatasi(f"bilinmeyen hane tipi {hane_tipi!r}; geçerli: {list(tipler)}")
    t = tipler[hane_tipi]
    y, c = int(t["yetiskin"]), int(t["cocuk"])
    alan_tek = float(sepet_cfg["konut"]["alan_m2"])
    oda = oda_sayisi(y, c, cfg, ikinci_yetiskin=ayar.get("ikinci_yetiskin"), cocuk_12_17=bool(ayar.get("cocuk_12_17_oda")))
    tablo = m2_tablosu(cfg, alan_tek, mutlak=bool(ayar.get("mutlak_m2")))
    if oda not in tablo:
        raise HaneHatasi(f"{hane_tipi}: {oda} odalı ev için m2 yok (zincir {sorted(tablo)})")
    kp = cfg["konut"]["kucuk_daire_primi_hane"]
    gida = cfg["gida"]
    return HanePlani(
        hane_tipi=hane_tipi, yetiskin=y, cocuk=c, oda=oda, oda_tipi=oda_tipi(oda), m2=float(tablo[oda]),
        alan_tek=alan_tek, epsilon=float(ayar["epsilon"]) if "epsilon" in ayar else epsilon(sepet_cfg, cfg),
        prim_yontemi=str(ayar.get("prim_yontemi") or kp["yontem"]), a_ref=float(kp["A_ref_m2"]),
        cocuk_kcal=int(ayar.get("cocuk_kcal") or gida["cocuk"]["enerji_kcal"]),
        ikinci_kcal=int(ayar.get("ikinci_kcal") or gida["ikinci_yetiskin"]["enerji_kcal"]),
        birinci_kcal=int(gida["birinci_yetiskin"]["enerji_kcal"]),
        olcek_haritasi=_olcek_haritasi(cfg), cfg=cfg)


def dogalgaz_m3(p: HanePlani, gaz_il, taban_m3: float) -> np.ndarray:
    """m3(hane, il) = taban x n^epsilon + (gaz_il - taban) x m2 / 50 (taban: sıcak su ve pişirme; ısınma: ısıtılan alan)."""
    g = np.asarray(gaz_il, float)
    return taban_m3 * p.kisi_olcegi + (g - taban_m3) * p.isinma_olcegi


# --------------------------------------------------------------------------------------------
# Tablo: 10 hane tipi x 81 il
# --------------------------------------------------------------------------------------------
def hane_tablosu(kira: pd.DataFrame, *, fiyatlar=None, bsgp=None, tufe=None, cfg: dict | None = None,
                 tipler=None, brut_hassasiyet: float = 0.01) -> pd.DataFrame:
    """Her hane tipi ve il için net, kalemler, ev ve brüt (uzun biçim; SUTUNLAR). y1c0 satırları hesapla çıktısıyla aynıdır."""
    from . import hesapla as _hesapla
    from . import vergi as _vergi
    hcfg = yukle_config()
    parcalar = []
    for tip in (tipler or list(hcfg["hane_tipleri"])):
        sonuc, _ = _hesapla.hesapla(kira, hane_tipi=tip, fiyatlar=fiyatlar, bsgp=bsgp, tufe=tufe, cfg=cfg,
                                    brut_hassasiyet=brut_hassasiyet)
        t = hcfg["hane_tipleri"][tip]
        sepet_cfg = cfg
        if sepet_cfg is None:
            from . import sepet as _sepet
            sepet_cfg = _sepet.yukle_config()
        p = plan(tip, sepet_cfg, hcfg)
        d = sonuc.copy()
        d["hane_tipi"], d["yetiskin"], d["cocuk"] = tip, int(t["yetiskin"]), int(t["cocuk"])
        d["oda_tipi"], d["m2"] = p.oda_tipi, p.m2
        d["net"] = d["net_aylik"]
        d["brut_tek_gelir"] = d["brut_aylik"]
        d["isveren_maliyeti_tek"] = d["isveren_maliyeti"]
        if p.yetiskin == 2:
            d["brut_iki_gelir_kisi_basi"] = [_vergi.brutlestir(float(v) / 2.0, brut_hassasiyet) for v in d["net"]]
        else:
            d["brut_iki_gelir_kisi_basi"] = np.nan
        parcalar.append(d[SUTUNLAR])
    tablo = pd.concat(parcalar, ignore_index=True)
    sira = {tip: i for i, tip in enumerate(hcfg["hane_tipleri"])}
    tablo["_s"] = tablo["hane_tipi"].map(sira)
    tablo = tablo.sort_values(["plaka", "_s"], kind="stable").drop(columns="_s").reset_index(drop=True)
    return tablo


def yaz(tablo: pd.DataFrame, yol: Path | str = HANE_CSV) -> Path:
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    tablo.to_csv(yol, index=False, encoding="utf-8")
    return yol


def oku(yol: Path | str | None = None) -> pd.DataFrame:
    """cikti/hane_81_il.csv (plaka, hane_tipi sırasıyla)."""
    yol = Path(yol or HANE_CSV)
    if not yol.exists():
        raise FileNotFoundError(f"{yol} yok; önce python -m gecim81.hane çalıştırın")
    return pd.read_csv(yol)


# --------------------------------------------------------------------------------------------
# Duyarlılık (hesaba girmez): docs/HANE_YONTEMI.md bölüm 11
# --------------------------------------------------------------------------------------------
SENARYOLAR = [
    ("taban", "Model (varsayılan)", {}),
    ("epsilon_1", "epsilon = 1,0 (doğrusal)", {"epsilon": 1.0}),
    ("epsilon_035", "epsilon = 0,35", {"epsilon": 0.35}),
    ("cocuk_1600", "çocuk 1600 kcal", {"cocuk_kcal": 1600}),
    ("ikinci_1800", "ikinci yetişkin 1800 kcal", {"ikinci_kcal": 1800}),
    ("prim_sabit", "prim sönümsüz (her evde sepet.yaml primi)", {"prim_yontemi": "sabit"}),
    ("mutlak_m2", "m2 mutlak resmi tip büyüklüğü (55; 68,85; 84,46)", {"mutlak_m2": True}),
    ("cocuk_12_17_oda", "çocuklar 12-17 yaş (her çocuğa ayrı oda; TÜBER düzeyi aynı)", {"cocuk_12_17_oda": True}),
    ("ikinci_ayri", "ikinci yetişkin ilişkisiz (ayrı oda)", {"ikinci_yetiskin": "ayri_yetiskin"}),
]
DUYARLILIK_HANELERI = ("y2c0", "y2c2", "y1c2")


def egitim_etkisi(kira: pd.DataFrame, hane_tipi: str, *, fiyatlar=None, bsgp=None, tufe=None,
                  cfg: dict | None = None) -> pd.Series:
    """Eğitim 0 kararının etkisi (YALNIZCA rapor; hesaba girmez): hane_gida_ulusal x 0,0156 x PLI_egitim x 1,05, plaka dizinli."""
    from . import sepet as _sepet
    cfg = cfg or _sepet.yukle_config()
    fiyat = _sepet._fiyatlari_coz(fiyatlar, cfg)
    p = plan(hane_tipi, cfg)
    tek = sum(k["aylik_miktar"] * fiyat[k["id"]] for k in cfg["gida"]["kalemler"])
    hane = sum(k["aylik_miktar"] * fiyat[k["id"]] * p.gida_carpani(k["tuber_grubu"]) for k in cfg["gida"]["kalemler"])
    kalem = [k for k in cfg["gorece_yontem"]["kalemler"] if k["id"] == "egitim"][0]
    endeks = _sepet.il_endeksleri(bsgp).set_index("plaka")
    pli = endeks[_sepet._BSGP_AD_SUTUN[kalem["bsgp_grubu"]]] / 100.0
    katsayi = float(cfg["parametreler"]["beklenmedik_gider_carpani"])
    return pli * (hane * float(kalem["oran"]) * katsayi)


def duyarlilik(kira: pd.DataFrame, *, fiyatlar=None, bsgp=None, tufe=None, cfg: dict | None = None,
               tipler=DUYARLILIK_HANELERI, plaka: int = 6) -> pd.DataFrame:
    """Senaryo x hane tipi: Ankara (plaka 6) neti ve 81 il ortanca neti, taban modelle farkı. Sepet hattı gerçekten çalışır."""
    from . import sepet as _sepet
    sepet_cfg = cfg or _sepet.yukle_config()
    hcfg = yukle_config()
    kira_t = pd.DataFrame({"plaka": kira["plaka"].to_numpy(), "kira_m2": kira["kira_m2"].to_numpy(float)})
    satirlar = []
    taban: dict[str, tuple[float, float]] = {}
    for kod, ad, ayar in SENARYOLAR:
        for tip in tipler:
            if kod in ("cocuk_1600", "cocuk_12_17_oda") and hcfg["hane_tipleri"][tip]["cocuk"] == 0:
                continue
            if kod == "ikinci_1800" and hcfg["hane_tipleri"][tip]["yetiskin"] == 1:
                continue
            try:
                p = plan(tip, sepet_cfg, hcfg, **ayar)
            except HaneHatasi:
                continue
            _, g = _sepet.il_sepeti(kira_t, fiyatlar=fiyatlar, bsgp=bsgp, tufe=tufe, cfg=sepet_cfg, hane_tipi=p)
            net = g.set_index("plaka")["net_ihtiyac_tl"]
            a, o = float(net.loc[plaka]), float(net.median())
            if kod == "taban":
                taban[tip] = (a, o)
            ta, to = taban[tip]
            satirlar.append({"kod": kod, "aciklama": ad, "hane_tipi": tip, "oda_tipi": p.oda_tipi, "m2": p.m2,
                             "ankara_net": a, "ankara_fark_tl": a - ta, "ankara_fark_pct": (a / ta - 1) * 100,
                             "ulusal_ortanca_net": o, "ortanca_fark_tl": o - to, "ortanca_fark_pct": (o / to - 1) * 100})
    # eğitim: hesaba girmeyen ek (taban neti + HBS oranlı eğitim)
    for tip in tipler:
        if hcfg["hane_tipleri"][tip]["cocuk"] == 0:
            continue
        e = egitim_etkisi(kira, tip, fiyatlar=fiyatlar, bsgp=bsgp, tufe=tufe, cfg=sepet_cfg)
        ta, to = taban[tip]
        a, o = ta + float(e.loc[plaka]), to + float(e.median())
        satirlar.append({"kod": "egitim_hbs", "aciklama": "eğitim HBS oranıyla (0,0156 x gıda; hesaba girmez)", "hane_tipi": tip,
                         "oda_tipi": plan(tip, sepet_cfg, hcfg).oda_tipi, "m2": plan(tip, sepet_cfg, hcfg).m2,
                         "ankara_net": a, "ankara_fark_tl": a - ta, "ankara_fark_pct": (a / ta - 1) * 100,
                         "ulusal_ortanca_net": o, "ortanca_fark_tl": o - to, "ortanca_fark_pct": (o / to - 1) * 100})
    return pd.DataFrame(satirlar)


# --------------------------------------------------------------------------------------------
def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Hane hesabı (10 hane tipi x 81 il)")
    ap.add_argument("--kira-csv", help="kira tablosu (varsayılan cikti/kira_81_il.csv)")
    ap.add_argument("--fiyat", help="gıda/su fiyat CSV'si (varsayılan data/gida_fiyat.csv)")
    ap.add_argument("--cikti", default=str(HANE_CSV), help="hane_81_il.csv yolu")
    ap.add_argument("--duyarlilik", action="store_true", help="duyarlılık tablosunu da yaz (cikti/hane_duyarlilik.csv)")
    a = ap.parse_args(argv)
    from . import hesapla as _hesapla
    from . import sepet as _sepet
    kira, aciklama = _hesapla.kira_oku(a.kira_csv)
    fiyatlar = _sepet.ek_fiyatlari_oku(a.fiyat) if a.fiyat else None
    tablo = hane_tablosu(kira, fiyatlar=fiyatlar)
    yol = yaz(tablo, a.cikti)
    print(f"Kira kaynağı: {aciklama}")
    print(f"yazıldı: {yol} ({len(tablo)} satır)")
    if a.duyarlilik:
        d = duyarlilik(kira, fiyatlar=fiyatlar)
        d.to_csv(DUYARLILIK_CSV, index=False, encoding="utf-8")
        print(f"yazıldı: {DUYARLILIK_CSV} ({len(d)} satır)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
