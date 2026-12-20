"""Normatif aylık tüketim sepeti: 81 il için tek kişilik kalem tutarları.

Varsayımlar (miktarlar, kalem-madde eşlemeleri, oranlar) config/sepet.yaml içindedir; bu modül
yalnızca onları ham verilerle (TÜİK fiyat tablosu, BSGP, HBS, TCMB kira) birleştirir. Belge:
docs/SEPET_YONTEMI.md.

Kalem türleri ve il düzeyine çıkarma kuralı (her kalemde fiyat farkı TEK kez sayılır):

1. KİRA          = alan_m2 x TCMB birim kira (TL/m2) x küçük daire primi (config konut.kucuk_daire_primi;
                   'yok' iken 1,0, karar kuralı docs/KUCUK_DAIRE_KIRA.md). Kira zaten il verisidir; BSGP ile
                   ÇARPILMAZ (BSGP 'Konut' grubu kirayı içerir; çarparsak çifte sayım olur).
2. ENERJİ        = miktar x TÜİK ortalama fiyat (en son ay, ulusal). Elektrik ve doğalgaz tarifesi
                   ülke geneli tektir, BSGP ile ölçeklenmez (config: bsgp_grubu null). Doğalgaz MİKTARI
                   config iklim_olcekleme.yontem'e göre ilin ısınma gün-derecesiyle (HDD) ölçeklenir
                   (gecim81.isinma, docs/ISINMA_YONTEMI.md); sabit_ulusal seçilirse her ilde aynıdır.
3. SU            = miktar x dış kaynak su fiyatı (ulusal). TÜİK tablosunda su yoktur.
4. GIDA          = miktar x ulusal fiyat x PLI_gida(bölge)/100. Fiyatlar ULUSAL olduğu için bölgesel
                   fark yalnızca BSGP endeksinden gelir (normatif kalem kuralı).
5. GÖRELİ KALEMLER (giyim, ev eşyası, sağlık, ulaşım, iletişim, sosyal, kişisel bakım):
                   tutar_il = gida_TL_ULUSAL x oran_g x PLI_g(bölge)/100.
                   oran_g = pay_g / pay_gida, paylar HBS İBBS-1 tablosunun 12 bölgesinin eşit
                   ağırlıklı ortalamasıdır, yani ULUSAL düzeyde bir paydır; bölgesel fiyat farkı
                   içermez. Bu yüzden BSGP grup endeksiyle ölçeklenir. (Paylar bölgesel olsaydı
                   ölçekleme yapılmazdı; çünkü bölgesel pay fiyat farkını zaten taşırdı. Bu projede
                   KARAR: ulusal pay + PLI ölçeklemesi, config gorece_yontem.formul.) Çapa
                   gida_TL_ulusal PLI'sız toplamdır; PLI'lı toplam alınsaydı gıda fiyat düzeyi
                   iki kez sayılırdı.

Zaman: BSGP 2024 saha ölçümüdür; yalnızca bölgeler arası DESENİ taşır (TR=100). Düzey, en son ay
ulusal fiyatlarından gelir; desen zaman içinde sabit varsayılır.

Fiyat açığı: TÜİK ortalama fiyat tablosunda gıda ve su YOKTUR (config fiyat_acigi). Bu fiyatlar dış
kaynaktan, kaynak ve tarihli bir tabloyla (data/gida_fiyat.csv) ya da `fiyatlar` parametresiyle
verilmelidir. Eksikse hesap FiyatKaynagiYok ile durur; sessizce tahmin yazılmaz.

Hane: `hane_tipi` parametresi (y1c0 ... y2c4; varsayılan y1c0 = tek kişi, eski hesap aynen). Hane ölçekleri
gecim81/hane.py ve config/hane.yaml içindedir (docs/HANE_YONTEMI.md); burada yalnızca mevcut hesaba çarpan olarak
uygulanır. Tek kişide hiçbir çarpan uygulanmaz: çıktı bayt bayt eskidir. `kisi_sayisi` eski parametredir, yalnızca 1.
"""
from __future__ import annotations

import copy
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from . import CONFIG_DIZINI, KISI_SAYISI_V1, VERI_DIZINI
from . import hane as _hane
from . import isinma as _isinma
from .anahtar import anahtar
from .veri import BSGP_GRUPLARI, HBS_GRUPLARI, oku_bsgp_grup, oku_hbs_gelir_dilimi, oku_tufe_ortalama_fiyat

CONFIG_YOLU = CONFIG_DIZINI / "sepet.yaml"
EK_FIYAT_YOLU = VERI_DIZINI / "gida_fiyat.csv"   # config fiyat_acigi.adaylar: kaynak ve tarihli ulusal fiyat tablosu
EK_FIYAT_SUTUNLARI = ["id", "fiyat_tl", "birim", "kaynak", "tarih"]

UZUN_SUTUNLAR = ["plaka", "il", "kalem", "grup", "tutar_tl", "yontem"]

# BSGP Türkçe grup adı -> oku_bsgp_grup sütunu (veri.BSGP_GRUPLARI'ndan türetilir, elle yazılmaz)
_BSGP_AD_SUTUN = {ad: anahtar_ for anahtar_, ad in BSGP_GRUPLARI}


class SepetHatasi(ValueError):
    """Sepet hesabı için girdi ya da config tutarsızlığı."""


class FiyatKaynagiYok(SepetHatasi):
    """Gıda/su gibi TÜİK tablosunda olmayan bir fiyat verilmedi."""


# --------------------------------------------------------------------------------------------
# Config
# --------------------------------------------------------------------------------------------
@lru_cache(maxsize=4)
def _config_oku(yol: str) -> dict:
    with open(yol, encoding="utf-8") as f:
        return yaml.safe_load(f)


def yukle_config(yol: Path | str | None = None) -> dict:
    """config/sepet.yaml içeriği (her çağrıda derin kopya)."""
    return copy.deepcopy(_config_oku(str(yol or CONFIG_YOLU)))


def _birim_norm(b: str) -> str:
    return str(b).strip().lower().replace("tl/", "").replace("³", "3")


# --------------------------------------------------------------------------------------------
# Fiyatlar
# --------------------------------------------------------------------------------------------
def tufe_son_fiyatlar(cfg: dict | None = None) -> dict[str, float]:
    """config.fiyat_tablosu.maddeler içindeki maddelerin en son ay ULUSAL fiyatı (madde adı -> TL).

    En son ay, her maddenin dolu olan son ayıdır; config.fiyat_ayi ile aynı olmalıdır
    (değilse SepetHatasi: fiyat tablosu güncellendi, config gözden geçirilmeli).
    """
    cfg = cfg or yukle_config()
    t = oku_tufe_ortalama_fiyat().dropna(subset=["fiyat"])
    fa = cfg["fiyat_tablosu"]["fiyat_ayi"]
    sonuc: dict[str, float] = {}
    for m in cfg["fiyat_tablosu"]["maddeler"]:
        ad = m["ad"]
        s = t[t["madde"].str.strip() == ad]
        if s.empty:
            raise SepetHatasi(f"TÜİK fiyat tablosunda madde yok: {ad!r}")
        son = s.sort_values("ay").iloc[-1]
        if (int(son["yil"]), int(son["ay_no"])) != (int(fa["yil"]), int(fa["ay_no"])):
            raise SepetHatasi(
                f"{ad!r} için en son ay {son['yil']}-{son['ay_no']}, config {fa['yil']}-{fa['ay_no']} diyor")
        sonuc[ad] = float(son["fiyat"])
    return sonuc


def ek_fiyatlari_oku(yol: Path | str | None = None) -> pd.DataFrame:
    """TÜİK tablosunda olmayan fiyatlar (gıda, su): sütunlar id, fiyat_tl, birim, kaynak, tarih.

    Her satırda kaynak ve tarih zorunludur (config fiyat_acigi). Dosya yoksa FiyatKaynagiYok.
    """
    yol = Path(yol or EK_FIYAT_YOLU)
    if not yol.exists():
        raise FiyatKaynagiYok(
            f"Gıda ve su fiyat tablosu yok: {yol}. TÜİK tablosunda bu maddeler bulunmaz; "
            f"sütunlar {EK_FIYAT_SUTUNLARI} olan, kaynaklı ve tarihli bir CSV verin "
            f"(ya da il_sepeti(fiyatlar=...) kullanın). Tahmini fiyat yazılmaz.")
    df = pd.read_csv(yol, encoding="utf-8-sig")
    eksik = [c for c in EK_FIYAT_SUTUNLARI if c not in df.columns]
    if eksik:
        raise SepetHatasi(f"{yol.name}: eksik sütunlar {eksik}")
    for c in ("kaynak", "tarih"):
        bos = df[c].isna() | (df[c].astype(str).str.strip() == "")
        if bos.any():
            raise SepetHatasi(f"{yol.name}: {c} boş satırlar: {df.loc[bos, 'id'].tolist()}")
    return df[EK_FIYAT_SUTUNLARI].copy()


def _gerekli_ek_fiyatlar(cfg: dict) -> dict[str, str]:
    """Dış kaynaktan gelmesi gereken kalem kimliği -> beklenen birim (config'ten)."""
    gerekli = {k["id"]: k["birim"] for k in cfg["gida"]["kalemler"] if k.get("tufe_maddesi") is None}
    su = cfg["enerji_su"]["su"]
    if su.get("tufe_maddesi") is None:
        gerekli["su"] = su["birim"]
    for k in cfg["gorece_yontem"]["kalemler"]:
        alt = k.get("normatif_alternatif")
        if alt and alt.get("etkin"):
            gerekli["toplu_tasima_binis"] = "binis"
    return gerekli


def _fiyatlari_coz(fiyatlar, cfg: dict) -> dict[str, float]:
    """fiyatlar (None | dict | DataFrame) -> {id: TL/birim}; eksik ya da bozuk fiyatta hata."""
    gerekli = _gerekli_ek_fiyatlar(cfg)
    if fiyatlar is None:
        fiyatlar = ek_fiyatlari_oku()
    if isinstance(fiyatlar, pd.DataFrame):
        if not {"id", "fiyat_tl"} <= set(fiyatlar.columns):
            raise SepetHatasi("fiyatlar DataFrame'i 'id' ve 'fiyat_tl' sütunlarını içermeli")
        if fiyatlar["id"].duplicated().any():
            raise SepetHatasi(f"fiyatlarda yinelenen id: {fiyatlar.loc[fiyatlar['id'].duplicated(), 'id'].tolist()}")
        if "birim" in fiyatlar.columns:
            for _, r in fiyatlar.iterrows():
                bek = gerekli.get(r["id"])
                if bek is not None and _birim_norm(r["birim"]) != _birim_norm(bek):
                    raise SepetHatasi(f"{r['id']}: fiyat birimi {r['birim']!r}, config {bek!r} bekliyor")
        sozluk = dict(zip(fiyatlar["id"], fiyatlar["fiyat_tl"]))
    else:
        sozluk = dict(fiyatlar)
    eksik = [i for i in gerekli if i not in sozluk]
    if eksik:
        raise FiyatKaynagiYok(f"Fiyatı verilmeyen kalemler: {eksik}")
    sonuc = {}
    for i in gerekli:
        v = float(sozluk[i])
        if not math.isfinite(v) or v <= 0:
            raise SepetHatasi(f"{i}: fiyat pozitif ve sonlu olmalı, gelen {sozluk[i]!r}")
        sonuc[i] = v
    return sonuc


# --------------------------------------------------------------------------------------------
# Oranlar ve endeksler
# --------------------------------------------------------------------------------------------
def _hbs_anahtari(hbs_satiri: str) -> str:
    """Config'teki HBS satır adı -> veri.HBS_GRUPLARI anahtarı (kısa ad, satır adının öneki)."""
    adaylar = [k for k, kisa in HBS_GRUPLARI if hbs_satiri.startswith(kisa)]
    if len(adaylar) != 1:
        raise SepetHatasi(f"HBS satırı {hbs_satiri!r} için eşleşen grup: {adaylar}")
    return adaylar[0]


def gorece_oranlar(cfg: dict | None = None) -> dict[str, float]:
    """Göreli kalem kimliği -> oran_g = pay_g / pay_gida (HBS dosyasından hesaplanır).

    Pay_g, config'teki dilim ve dönemde 12 İBBS-1 bölgesinin eşit ağırlıklı ortalamasıdır
    (oranların ortalaması değil, ortalamaların oranı).
    """
    cfg = cfg or yukle_config()
    g = cfg["gorece_yontem"]
    dilim = int(str(g["dilim"]).split(".")[0])      # "2.%20 - 2nd20%" -> 2
    h = oku_hbs_gelir_dilimi()
    h = h[(h["dilim"] == dilim) & (h["donem"] == g["donem"])]
    if h["ibbs1_kodu"].nunique() != 12:
        raise SepetHatasi(f"HBS dilim {dilim} {g['donem']}: bölge sayısı {h['ibbs1_kodu'].nunique()} (12 bekleniyor)")
    pay = h.groupby("grup")["pay_yuzde"].mean()
    gida = pay["gida"]
    return {k["id"]: float(pay[_hbs_anahtari(k["hbs_satiri"])] / gida) for k in g["kalemler"]}


def il_endeksleri(bsgp: pd.DataFrame | None = None) -> pd.DataFrame:
    """81 il için BSGP grup fiyat düzeyi endeksi (TR=100): plaka + 12 grup sütunu.

    Bir il, İBBS-2 bölgesinin endeksini alır. `bsgp` verilmezse oku_bsgp_grup(2024) kullanılır;
    verilirse 'ibbs2_kodu' ve BSGP sütunlarını içermeli (test için sahte bölge).
    """
    bsgp = oku_bsgp_grup(2024) if bsgp is None else bsgp
    sutunlar = [s for s, _ in BSGP_GRUPLARI]
    eksik = [c for c in ["ibbs2_kodu", *sutunlar] if c not in bsgp.columns]
    if eksik:
        raise SepetHatasi(f"BSGP tablosunda eksik sütunlar: {eksik}")
    a = anahtar()[["plaka", "il", "ibbs2_kodu"]]
    m = a.merge(bsgp[["ibbs2_kodu", *sutunlar]], on="ibbs2_kodu", how="left", validate="m:1")
    if m[sutunlar].isna().any().any():
        yok = m.loc[m[sutunlar].isna().any(axis=1), "plaka"].tolist()
        raise SepetHatasi(f"BSGP endeksi olmayan iller (plaka): {yok}")
    return m.sort_values("plaka").reset_index(drop=True)


PRIM_UCLARI = ("oran", "alt", "ust")
PRIM_YONTEMLERI = ("yok", "ulusal", "bolge")


def _prim_uclari_oku(b: dict, ad: str) -> dict[str, float]:
    """{oran, alt, ust} bloğunu doğrular: 0 < alt <= oran <= ust, hepsi sonlu."""
    try:
        v = {u: float(b[u]) for u in PRIM_UCLARI}
    except (KeyError, TypeError, ValueError) as e:
        raise SepetHatasi(f"{ad}: oran, alt ve ust sayı olarak verilmeli ({e!r})") from e
    if not all(math.isfinite(x) and x > 0 for x in v.values()) or not (v["alt"] <= v["oran"] <= v["ust"]):
        raise SepetHatasi(f"{ad}: 0 < alt <= oran <= ust olmalı, gelen {v}")
    return v


def kucuk_daire_primi_il(cfg: dict, ibbs2_kodlari, ucu: str = "oran") -> np.ndarray:
    """Her il için kira çarpanı (küçük daire primi). config konut.kucuk_daire_primi.yontem:

        yok    : her ilde 1,0 (eski çıktı bayt bayt aynı kalır; karar kuralı docs/KUCUK_DAIRE_KIRA.md)
        ulusal : ulusal.oran / alt / ust her ilde aynı
        bolge  : bolge.oranlar[<İBBS-2 kodu>] = {oran, alt, ust}; eksik bölgede hata (sessiz 1,0 yok)

    ucu: 'oran' (nokta), 'alt' ya da 'ust' (prim belirsizliğinin uçları; kira aralığı için).
    """
    if ucu not in PRIM_UCLARI:
        raise SepetHatasi(f"prim ucu {PRIM_UCLARI} içinden olmalı, gelen {ucu!r}")
    n = len(ibbs2_kodlari)
    b = cfg["konut"].get("kucuk_daire_primi") or {"yontem": "yok"}
    yontem = b.get("yontem", "yok")
    if yontem not in PRIM_YONTEMLERI:
        raise SepetHatasi(f"kucuk_daire_primi.yontem {PRIM_YONTEMLERI} içinden olmalı, gelen {yontem!r}")
    if yontem == "yok":
        return np.ones(n)
    if yontem == "ulusal":
        return np.full(n, _prim_uclari_oku(b.get("ulusal") or {}, "kucuk_daire_primi.ulusal")[ucu])
    oranlar = (b.get("bolge") or {}).get("oranlar") or {}
    cikis = np.empty(n)
    for i, kod in enumerate(ibbs2_kodlari):
        if kod not in oranlar:
            raise SepetHatasi(f"kucuk_daire_primi.bolge.oranlar içinde {kod!r} bölgesi yok")
        cikis[i] = _prim_uclari_oku(oranlar[kod], f"kucuk_daire_primi.bolge.oranlar[{kod}]")[ucu]
    return cikis


def _hane_plani(hane_tipi, cfg: dict, hane_yolu: bool = False):
    """hane_tipi -> hane.HanePlani; tek kişide (y1c0) None (eski hesap aynen çalışır)."""
    if not isinstance(hane_tipi, str):      # HanePlani (duck typing: `python -m gecim81.hane` modülü iki kez yükler)
        return hane_tipi
    if hane_tipi == _hane.VARSAYILAN and not hane_yolu:
        return None
    return _hane.plan(hane_tipi, cfg)


def _kira_dogrula(kira_tablosu: pd.DataFrame, plakalar: pd.Series) -> pd.Series:
    if not {"plaka", "kira_m2"} <= set(kira_tablosu.columns):
        raise SepetHatasi("kira_tablosu 'plaka' ve 'kira_m2' sütunlarını içermeli")
    k = kira_tablosu[["plaka", "kira_m2"]]
    if k["plaka"].duplicated().any():
        raise SepetHatasi(f"kira_tablosunda yinelenen plaka: {k.loc[k['plaka'].duplicated(), 'plaka'].tolist()}")
    s = k.set_index("plaka")["kira_m2"].astype(float).reindex(plakalar.values)
    kotu = s[s.isna() | (s <= 0) | ~np.isfinite(s)]
    if len(kotu):
        raise SepetHatasi(f"kira_m2 eksik ya da pozitif değil, plaka: {kotu.index.tolist()}")
    return s


# --------------------------------------------------------------------------------------------
# Ana işlev
# --------------------------------------------------------------------------------------------
def il_sepeti(kira_tablosu: pd.DataFrame, kisi_sayisi: int = KISI_SAYISI_V1, *,
              fiyatlar=None, bsgp: pd.DataFrame | None = None,
              tufe: dict[str, float] | None = None,
              cfg: dict | None = None,
              oran_ustune_yaz: dict[str, float] | None = None,
              prim_ucu: str = "oran",
              hane_tipi="y1c0", hane_yolu: bool = False) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Her il için aylık sepet (varsayılan tek kişi; hane_tipi ile 10 hane tipinden biri).

    Parametreler
        kira_tablosu : DataFrame [plaka, kira_m2] (TL/m2 aylık); 81 ilin hepsi dolu olmalı.
        kisi_sayisi  : eski parametre, yalnızca 1 (başkası NotImplementedError; hane için hane_tipi kullanın).
        fiyatlar     : gıda ve su ULUSAL fiyatları: None (data/gida_fiyat.csv) | {id: TL/birim} | DataFrame.
        bsgp         : BSGP grup tablosu (varsayılan oku_bsgp_grup(2024)).
        tufe         : {madde adı: TL} (varsayılan tufe_son_fiyatlar()).
        cfg          : config sözlüğü (varsayılan config/sepet.yaml).
        oran_ustune_yaz : {göreli kalem id: oran}; HBS'den hesaplanan oranın yerine geçer. Yalnızca duyarlılık
                       ölçümü içindir (gecim81.duyarlilik); varsayılan None: hesap değişmez.
        prim_ucu     : küçük daire priminin ucu ('oran' nokta, 'alt', 'ust'); yalnızca config
                       konut.kucuk_daire_primi.yontem 'yok' değilse etkilidir (hesapla kira aralığı için kullanır).
        hane_tipi    : 'y1c0' (varsayılan, tek kişi: eski hesap aynen) | 'y1c1' ... 'y2c4' | hane.HanePlani (duyarlılık).
        hane_yolu    : True ise y1c0 da hane formülleriyle çalışır (yalnızca test: çarpanlar tam 1,0 olduğundan
                       sonuç eskisiyle ulp düzeyinde aynıdır).

    Döner: (uzun, genis)
        uzun  : plaka, il, kalem, grup, tutar_tl, yontem. Her il için gıdanın 30 satırı ayrı ayrıdır.
                grup: konut | enerji_su | gida | diger.
        genis : plaka, il, kira, aidat, elektrik, dogalgaz, su, gida, <göreli kalemler>,
                ara_toplam_tl (beklenmedik gider payı öncesi), net_ihtiyac_tl (= ara_toplam x 1,05).
    """
    if kisi_sayisi != KISI_SAYISI_V1:
        raise NotImplementedError("kisi_sayisi yalnızca 1; hane (çok kişi) için hane_tipi kullanın (gecim81.hane).")
    cfg = cfg or yukle_config()
    if cfg["parametreler"]["kisi_sayisi"] != KISI_SAYISI_V1:
        raise NotImplementedError("config parametreler.kisi_sayisi 1 olmalı (hane tipi hane.yaml'dadır).")
    hp = _hane_plani(hane_tipi, cfg, hane_yolu)    # None: tek kişi, hiçbir ölçek uygulanmaz

    fiyat = _fiyatlari_coz(fiyatlar, cfg)
    tufe = tufe_son_fiyatlar(cfg) if tufe is None else tufe
    endeks = il_endeksleri(bsgp)
    n = len(endeks)
    plaka, il = endeks["plaka"], endeks["il"]
    pli = lambda ad: endeks[_BSGP_AD_SUTUN[ad]].to_numpy(float) / 100.0   # noqa: E731

    # (kalem, grup, yontem, tutar vektörü)
    satirlar: list[tuple[str, str, str, np.ndarray]] = []

    # 1) Kira: il verisi, BSGP ile ölçeklenmez.
    kc = cfg["konut"]
    if kc["kira"]["bsgp_olcekleme"]:
        raise SepetHatasi("config konut.kira.bsgp_olcekleme true olamaz (çifte sayım)")
    kira_m2 = _kira_dogrula(kira_tablosu, plaka).to_numpy(float)
    prim = kucuk_daire_primi_il(cfg, endeks["ibbs2_kodu"].to_numpy(), prim_ucu)   # 'yok': 1,0 (çıktı değişmez)
    alan_m2 = kc["alan_m2"]
    if hp is not None:      # hane: oda kuralından gelen m2 ve m2'ye göre sönümlenen prim
        alan_m2, prim = hp.m2, hp.prim_carpani(prim)
    satirlar.append(("kira", "konut", "tcmb_birim_kira",
                     alan_m2 * kira_m2 * kc["kira"]["kucuk_konut_duzeltmesi"] * prim))
    satirlar.append(("aidat", "konut", "sabit", np.full(n, float(kc["aidat"]["aylik_tl"]))))

    # 2) Enerji ve su: ulusal tarife, ölçekleme yok.
    es = cfg["enerji_su"]
    for kimlik, anahtar_ in (("elektrik", "miktar_aylik"), ("dogalgaz", "miktar_aylik_yillik_ortalama")):
        b = es[kimlik]
        if b["bsgp_grubu"] is not None:
            raise SepetHatasi(f"{kimlik}: bsgp_grubu null olmalı (ulusal tarife)")
        miktar = np.full(n, float(b[anahtar_]))
        if kimlik == "dogalgaz" and _isinma.yontem_ayari(cfg) != "sabit_ulusal":
            # il bazında ısınma ölçeklemesi (docs/ISINMA_YONTEMI.md); ulusal ortalama 48,1 m3 korunur
            miktar = _isinma.il_gaz_m3(cfg, plaka.to_numpy())
        if hp is not None and kimlik == "elektrik":
            miktar = miktar * hp.kisi_olcegi                       # 132 x n^epsilon
        elif hp is not None:
            taban = _isinma.taban_payi() * float(b[anahtar_])      # sıcak su ve pişirme (yaz tabanı)
            miktar = _hane.dogalgaz_m3(hp, miktar, taban)           # taban x n^epsilon + isinma x m2/50
        satirlar.append((kimlik, "enerji_su", "normatif_tufe", miktar * float(tufe[b["tufe_maddesi"]])))
    su_m3 = es["su"]["miktar_aylik"] * (1 if hp is None else hp.n)   # su kişi başı, doğrusal
    satirlar.append(("su", "enerji_su", "normatif_dis_fiyat", np.full(n, su_m3 * fiyat["su"])))

    # 3) Gıda: ulusal fiyat x PLI_gida. Ulusal toplam (PLI'sız) göreli kalemlerin çapasıdır.
    gida_ulusal = 0.0          # TEK kişilik ulusal gıda: göreli kalemlerin çapası (hanede de aynı)
    hane_gida_ulusal = 0.0     # hane gıdası (yalnızca hane; gıda katsayısının payı)
    gida_satirlari = []
    for k in cfg["gida"]["kalemler"]:
        ulusal = k["aylik_miktar"] * fiyat[k["id"]]
        gida_ulusal += ulusal
        if hp is not None:
            hulusal = ulusal * hp.gida_carpani(k["tuber_grubu"])
            hane_gida_ulusal += hulusal
            gida_satirlari.append((k["id"], "gida", "normatif_dis_fiyat", hulusal * pli(k["bsgp_grubu"])))
        else:
            gida_satirlari.append((k["id"], "gida", "normatif_dis_fiyat", ulusal * pli(k["bsgp_grubu"])))
    satirlar.extend(gida_satirlari)
    gida_katsayisi = hane_gida_ulusal / gida_ulusal if hp is not None else 1.0

    # 4) Göreli kalemler: gida_TL_ulusal x oran x PLI_g (ulusal pay + grup endeksi; modül başlığına bakın).
    oranlar = gorece_oranlar(cfg)
    if oran_ustune_yaz:
        bilinmeyen = set(oran_ustune_yaz) - set(oranlar)
        if bilinmeyen:
            raise SepetHatasi(f"oran_ustune_yaz: bilinmeyen göreli kalem {sorted(bilinmeyen)}")
        oranlar = {**oranlar, **{k: float(v) for k, v in oran_ustune_yaz.items()}}
    for k in cfg["gorece_yontem"]["kalemler"]:
        if k["yontem"] == "sabit_sifir":
            satirlar.append((k["id"], "diger", "sabit_sifir", np.full(n, float(k.get("uygulanan_tutar_tl", 0)))))
            continue
        if not k.get("dahil", True):
            continue
        alt = k.get("normatif_alternatif")
        if alt and alt.get("etkin"):
            tutar = alt["binis_sayisi_ay"] * fiyat["toplu_tasima_binis"] * pli(k["bsgp_grubu"])
            if hp is not None:
                tutar = tutar * hp.gorece_olcek(k["id"], gida_katsayisi)
            satirlar.append((k["id"], "diger", "normatif_dis_fiyat", tutar))
        else:
            tutar = gida_ulusal * oranlar[k["id"]] * pli(k["bsgp_grubu"])
            if hp is not None:      # çapa tek kişilik gıda; hane ölçeği bir kez girer (docs/HANE_YONTEMI.md 5.1)
                tutar = tutar * hp.gorece_olcek(k["id"], gida_katsayisi)
            satirlar.append((k["id"], "diger", "gorece_hbs_bsgp", tutar))

    uzun = pd.concat([
        pd.DataFrame({"plaka": plaka.to_numpy(), "il": il.to_numpy(), "kalem": kalem, "grup": grup,
                      "tutar_tl": np.asarray(v, float), "yontem": yontem})
        for kalem, grup, yontem, v in satirlar
    ], ignore_index=True)
    # Okunur sıra: önce il (plaka), her ilde kalem sırası config sırasıdır.
    uzun["_s"] = uzun.groupby("plaka").cumcount()
    uzun = uzun.sort_values(["plaka", "_s"], kind="stable").drop(columns="_s").reset_index(drop=True)
    if not np.isfinite(uzun["tutar_tl"]).all() or (uzun["tutar_tl"] < 0).any():
        raise SepetHatasi("Sepette negatif ya da sonlu olmayan tutar var")

    genis = _genis_ozet(uzun, cfg)
    return uzun[UZUN_SUTUNLAR], genis


def _genis_ozet(uzun: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """Uzun tablodan il başına tek satır; gıda kalemleri tek 'gida' sütununda toplanır."""
    u = uzun.copy()
    u["sutun"] = np.where(u["grup"] == "gida", "gida", u["kalem"])
    sira = list(dict.fromkeys(u["sutun"]))
    g = u.pivot_table(index=["plaka", "il"], columns="sutun", values="tutar_tl", aggfunc="sum")[sira]
    g = g.reset_index()
    g.columns.name = None
    g["ara_toplam_tl"] = g[sira].sum(axis=1)
    g["net_ihtiyac_tl"] = g["ara_toplam_tl"] * float(cfg["parametreler"]["beklenmedik_gider_carpani"])
    return g.sort_values("plaka").reset_index(drop=True)


__all__ = ["il_sepeti", "yukle_config", "tufe_son_fiyatlar", "ek_fiyatlari_oku", "gorece_oranlar",
           "il_endeksleri", "kucuk_daire_primi_il", "SepetHatasi", "FiyatKaynagiYok", "UZUN_SUTUNLAR", "EK_FIYAT_YOLU"]
