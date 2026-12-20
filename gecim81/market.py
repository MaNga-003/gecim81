"""marketfiyati.org.tr (TCMB + TÜBİTAK BİLGEM Market Fiyatı platformu) gıda fiyatı çekici.

Kullanım (proje kökünden):
    .venv/Scripts/python.exe -m gecim81.market                    # çek (önbellek varsa ağa gitmez) + topla + yaz
    .venv/Scripts/python.exe -m gecim81.market --iller 34,6 --kalem sut,ekmek   # küçük deneme
    .venv/Scripts/python.exe -m gecim81.market --sadece-onbellek --tarih 2026-12-20   # ağsız yeniden hesap

Akış
    1. Örneklem illerinin merkez koordinatı data/il_merkez.csv'den okunur (kaynak: Wikidata, bkz. il_merkez_olustur).
    2. Her il için /api/v2/nearest ile merkeze en yakın şubeler (zincir başına en çok 10, toplam 60) bulunur.
    3. Her gıda kalemi için config/market_esleme.yaml'daki arama kelimeleriyle /api/v2/search sayfalanarak çağrılır.
       Ham yanıtlar data/ham/market/<tarih>/<plaka>/ altına yazılır; aynı gün yeniden çalıştırma ağa gitmez.
    4. Ürün satırları (ürün x şube) kurallarla süzülür; paket boyutu ürün alanından/adından ayrıştırılır; birim fiyat
       (TL/kg, TL/L, TL/adet: config/sepet.yaml'daki kalem birimi) hesaplanır. Atılan satırlar nedeniyle sayılır.
    5. Gözlem birimi = (il, ürün, zincir): aynı zincirin şubeleri arasında ortanca. Ulusal fiyat bu gözlemlerin
       ORTANCASIDIR (P25, P75, gözlem sayısı, il sayısı yanında). Ayrıca il bazında ortanca tablosu yazılır.
    6. data/gida_fiyat.csv (sepet.py'nin beklediği biçim), data/gida_fiyat_detay.csv, data/gida_fiyat_il.csv,
       data/gida_fiyat_atilan.csv yazılır. 'su' satırı config/su_tarifeleri.yaml'dan gelir (belediye tarifeleri).

Nezaket: genel tarayıcı kimliği, ardışık ağ istekleri arası >= bekleme_sn (varsayılan 1,2 sn), sınırlı yeniden deneme,
önbellek. Bir alan adına (API ana makinesi ve Wikidata SPARQL ana makinesi) İLK istekten önce robots.txt okunur
(RobotsDenetcisi; ayrıştırma ve "kural yok" politikası indir.robots_ayristir ile ortaktır); yasaklı yola istek atılmaz
(RobotsYasagiHatasi). 429 ya da HTML (captcha/engel sayfası) yanıtı AŞILMAZ: EngellendiHatasi ile durulur.
Ticari olmayan proje. Belge: docs/GIDA_FIYATI.md.
"""
from __future__ import annotations

import argparse
import copy
import datetime as dt
import json
import math
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from collections import Counter
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from . import CONFIG_DIZINI, HAM_DIZINI, VERI_DIZINI
from .indir import robots_ayristir

ESLEME_YOLU = CONFIG_DIZINI / "market_esleme.yaml"
SEPET_YOLU = CONFIG_DIZINI / "sepet.yaml"
SU_YOLU = CONFIG_DIZINI / "su_tarifeleri.yaml"
MARKET_HAM_DIZINI = HAM_DIZINI / "market"
IL_MERKEZ_YOLU = VERI_DIZINI / "il_merkez.csv"
WIKIDATA_HAM_YOLU = MARKET_HAM_DIZINI / "wikidata_il_merkez.json"

GIDA_FIYAT_YOLU = VERI_DIZINI / "gida_fiyat.csv"
GIDA_DETAY_YOLU = VERI_DIZINI / "gida_fiyat_detay.csv"
GIDA_IL_YOLU = VERI_DIZINI / "gida_fiyat_il.csv"
GIDA_ATILAN_YOLU = VERI_DIZINI / "gida_fiyat_atilan.csv"

KAYNAK_ADI = "marketfiyati.org.tr API"
FIYAT_SUTUNLARI = ["id", "fiyat_tl", "birim", "kaynak", "tarih"]
IL_MERKEZ_SUTUNLARI = ["plaka", "il", "enlem", "boylam", "kaynak"]

# Satır durumları (gozlem tablosundaki 'durum' sütunu). 'ok' dışındakilerin hepsi atılır ve sayılır.
DURUM_OK = "ok"
DURUMLAR = ["ilgisiz", "gramaj_ayristirilamadi", "birim_uyusmaz", "gramaj_celiski", "paket_disi",
            "api_uyusmaz", "makul_disi", "eski", "tarih_yok", "fiyat_gecersiz"]


class MarketHatasi(RuntimeError):
    """Market fiyatı çekme ya da toplulaştırma hatası."""


class ApiHatasi(MarketHatasi):
    """API isteği kalıcı olarak başarısız oldu (4xx ya da deneme hakkı bitti)."""


class EngellendiHatasi(MarketHatasi):
    """Art arda çok sayıda istek başarısız oldu: sunucu bizi engelliyor olabilir; devam edilmez."""


class RobotsYasagiHatasi(MarketHatasi):
    """robots.txt bu adrese istek atılmasını yasaklıyor: istek atılmaz."""


# ------------------------------------------------------------------------------------------------
# robots.txt denetimi (ağ isteğinden önce)
# ------------------------------------------------------------------------------------------------
def _robots_getir(url: str, ua: str, zaman_asimi: float) -> tuple[int, str | None, str]:
    """robots.txt'yi GET eder: (durum, icerik_tipi, metin). HTTP hata durumları (4xx/5xx) istisna değil, durum olarak döner.
    Bağlantı hatası URLError/OSError olarak yükselir (çağıran 'kural yok' sayar: indir.Istemci ile aynı politika)."""
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "text/plain,*/*"})
    try:
        with urllib.request.urlopen(req, timeout=zaman_asimi) as r:
            return r.status if hasattr(r, "status") else 200, r.headers.get("Content-Type"), \
                r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.headers.get("Content-Type") if e.headers else None, ""


class RobotsDenetcisi:
    """Alan adı başına robots.txt'yi bir kez okur; sonraki isteklerde önbellekten karar verir.

    Politika indir.Istemci ile aynıdır (indir.robots_ayristir): 200 ve gerçek robots içeriği -> kurallara uyulur;
    200 dışı durum (404, diğer 4xx, 5xx), boş ya da HTML yanıt, bağlantı hatası -> kısıt yok sayılır.
    Tek fark: robots.txt isteği 429 verirse sunucu bizi sınırlıyor demektir, EngellendiHatasi ile durulur (aşılmaz).
    robots.txt isteği de ağ isteğidir: 'bekle' çağrılarak istekler arası bekleme uygulanır."""

    def __init__(self, ua: str, zaman_asimi: float, bekle=None, getir=None):
        self.ua = ua
        self.zaman_asimi = float(zaman_asimi)
        self._bekle = bekle or (lambda: None)
        self._getir = getir or _robots_getir
        self._kurallar: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        self.sayac = Counter()

    def izinli_mi(self, url: str) -> bool:
        p = urllib.parse.urlsplit(url)
        kok = f"{p.scheme}://{p.netloc}"
        if kok not in self._kurallar:
            self._bekle()
            try:
                durum, tip, metin = self._getir(kok + "/robots.txt", self.ua, self.zaman_asimi)
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError):
                durum, tip, metin = 0, None, ""
            self.sayac["robots_istegi"] += 1
            if durum == 429:
                raise EngellendiHatasi(f"{kok}/robots.txt 429 döndü: sunucu istekleri sınırlıyor; devam edilmez.")
            self._kurallar[kok] = robots_ayristir(durum, tip, metin)
        rp = self._kurallar[kok]
        return True if rp is None else rp.can_fetch(self.ua, url)

    def denetle(self, url: str) -> None:
        if not self.izinli_mi(url):
            raise RobotsYasagiHatasi(f"robots.txt bu adrese izin vermiyor: {url}")


# ------------------------------------------------------------------------------------------------
# Config
# ------------------------------------------------------------------------------------------------
@lru_cache(maxsize=4)
def _yaml_oku(yol: str) -> dict:
    with open(yol, encoding="utf-8") as f:
        return yaml.safe_load(f)


def esleme_yukle(yol: Path | str | None = None) -> dict:
    """config/market_esleme.yaml (her çağrıda yeni sözlük)."""
    import copy
    return copy.deepcopy(_yaml_oku(str(yol or ESLEME_YOLU)))


def gida_birimleri(sepet_cfg: dict | None = None) -> dict[str, str]:
    """Gıda kalemi kimliği -> birim ('kg', 'L', 'adet'), config/sepet.yaml sırasıyla."""
    if sepet_cfg is None:
        from .sepet import yukle_config
        sepet_cfg = yukle_config()
    return {k["id"]: k["birim"] for k in sepet_cfg["gida"]["kalemler"]}


# ------------------------------------------------------------------------------------------------
# Metin katlama ve desenler
# ------------------------------------------------------------------------------------------------
_TR_KATLA = str.maketrans({"ı": "i", "İ": "i", "I": "i", "ş": "s", "Ş": "s", "ğ": "g", "Ğ": "g",
                           "ü": "u", "Ü": "u", "ö": "o", "Ö": "o", "ç": "c", "Ç": "c"})


def katla(metin) -> str:
    """Türkçe küçük harf + harf işaretsiz ASCII: 'İçim Süt 1 Lt' -> 'icim sut 1 lt'. None -> ''."""
    if metin is None:
        return ""
    s = str(metin).translate(_TR_KATLA)
    s = unicodedata.normalize("NFKD", s)
    s = "".join(c for c in s if not unicodedata.combining(c))
    return s.lower()


def _desen_katla(desen: str) -> str:
    """Desendeki Türkçe harfleri katlar; regex kaçışlarına (\\b, \\d) dokunmaz (küçük harfe çevirmez)."""
    s = desen.translate(_TR_KATLA)
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c))


def _derle(liste) -> list[re.Pattern]:
    return [re.compile(_desen_katla(d)) for d in (liste or [])]


class KalemKurali:
    """Bir kalemin derlenmiş eşleme kuralı (config/market_esleme.yaml -> kalemler.<id>)."""

    def __init__(self, kimlik: str, birim: str, kural: dict):
        self.kimlik = kimlik
        self.birim = birim
        self.aramalar = list(kural["aramalar"])
        self.max_sayfa = kural.get("max_sayfa")
        self.dahil = _derle(kural.get("dahil"))
        self.haric = _derle(kural.get("haric"))
        self.kategori_dahil = _derle(kural.get("kategori_dahil"))
        self.kategori_haric = _derle(kural.get("kategori_haric"))
        self.paket = tuple(float(x) for x in kural["paket"])
        self.makul = tuple(float(x) for x in kural["makul"])
        # Yalnızca adetle satılan taze ürünler (marul başı) için: tek adetin kg karşılığı (config'te kaynağıyla yazılı varsayım)
        self.adet_kg = float(kural["adet_kg"]) if kural.get("adet_kg") is not None else None
        if self.adet_kg is not None and not self.adet_kg > 0:
            raise MarketHatasi(f"{kimlik}: adet_kg pozitif olmalı")
        if not self.dahil:
            raise MarketHatasi(f"{kimlik}: 'dahil' listesi boş olamaz")
        if not self.aramalar:
            raise MarketHatasi(f"{kimlik}: 'aramalar' listesi boş olamaz")
        if self.paket[0] > self.paket[1] or self.makul[0] > self.makul[1]:
            raise MarketHatasi(f"{kimlik}: paket/makul aralığı ters")

    def ilgili_mi(self, baslik: str, kategoriler: list[str]) -> bool:
        """Başlık ve kategori kurallarına göre ürün bu kalemin temsilcisi mi? (girdiler KATLANMIŞ olmalı)"""
        if not any(d.search(baslik) for d in self.dahil):
            return False
        if any(h.search(baslik) for h in self.haric):
            return False
        kat = " | ".join(kategoriler)
        if self.kategori_dahil and not any(d.search(kat) for d in self.kategori_dahil):
            return False
        if any(h.search(kat) for h in self.kategori_haric):
            return False
        return True


def kurallari_derle(esleme: dict | None = None, birimler: dict[str, str] | None = None) -> dict[str, KalemKurali]:
    """Her gıda kalemi için KalemKurali. config/sepet.yaml'da olup eşlemede olmayan (ya da tersi) kalem hata verir."""
    esleme = esleme or esleme_yukle()
    birimler = birimler or gida_birimleri()
    k_es, k_se = set(esleme["kalemler"]), set(birimler)
    if k_es != k_se:
        raise MarketHatasi(f"market_esleme.yaml ile sepet.yaml kalemleri farklı: yalnız eşlemede {sorted(k_es - k_se)}, "
                           f"yalnız sepette {sorted(k_se - k_es)}")
    return {i: KalemKurali(i, birimler[i], esleme["kalemler"][i]) for i in birimler}


# ------------------------------------------------------------------------------------------------
# Paket boyutu ve birim fiyat
# ------------------------------------------------------------------------------------------------
_BIRIM_CARPAN = {"kg": ("kg", 1.0), "gr": ("kg", 0.001), "g": ("kg", 0.001),
                 "lt": ("l", 1.0), "l": ("l", 1.0), "ml": ("l", 0.001), "cl": ("l", 0.01)}
_SAYI = r"\d+(?:[.,]\d+)?"
_BOYUT_DESENI = re.compile(rf"(?<![\w.,])(?:(\d+)\s*[x*]\s*)?({_SAYI})\s*(kg|gr|g|lt|l|ml|cl)(?![a-z0-9])")
_ADET_DESENI = re.compile(r"(?<![\w.,])(?:(\d+)\s*[x*]\s*)?(\d+)\s*(?:adet|'?l[iu]\b)")
_REFINED_DESENI = re.compile(rf"^\s*({_SAYI})\s*(kg|gr|g|lt|l|ml|cl)\s*$")


def _sayi(s: str) -> float:
    return float(s.replace(",", "."))


def boyut_ayristir(metin: str) -> tuple[str, float] | None:
    """Metindeki SON ağırlık/hacim ifadesi -> ('kg'|'l', miktar). Çoklu paket '6x200 ml' toplanır. Yoksa None.

    Girdi katlanmış ya da katlanmamış olabilir (küçük harfe çevrilir).
    """
    m = None
    for m in _BOYUT_DESENI.finditer(katla(metin)):
        pass
    if m is None:
        return None
    adet = int(m.group(1)) if m.group(1) else 1
    boyut, carpan = _BIRIM_CARPAN[m.group(3)]
    deger = adet * _sayi(m.group(2)) * carpan
    return (boyut, deger) if deger > 0 else None


def refined_ayristir(refined) -> tuple[str, float] | None:
    """API'nin refinedVolumeOrWeight alanı ('1.2 LT', '500 GR') -> ('kg'|'l', miktar). Yoksa/bozuksa None."""
    if not refined:
        return None
    m = _REFINED_DESENI.match(katla(refined))
    if not m:
        return None
    boyut, carpan = _BIRIM_CARPAN[m.group(2)]
    deger = _sayi(m.group(1)) * carpan
    return (boyut, deger) if deger > 0 else None


def adet_ayristir(metin: str) -> float | None:
    """Başlıktaki adet sayısı: 'Yumurta 30 Adet' -> 30, "Yumurta 15'li" -> 15, '2x6 adet' -> 12. Yoksa None."""
    m = None
    for m in _ADET_DESENI.finditer(katla(metin)):
        pass
    if m is None:
        return None
    n = (int(m.group(1)) if m.group(1) else 1) * int(m.group(2))
    return float(n) if n > 0 else None


_API_BIRIM = {"kg": "kg", "lt": "l", "adet": "adet"}


def api_birim_fiyat(depo: dict) -> tuple[str, float] | None:
    """API'nin kendi birim fiyatı: unitPrice '129,75 ₺/Lt' + unitPriceValue -> ('l', 129.75). Yoksa None."""
    v = depo.get("unitPriceValue")
    m = re.search(r"/\s*([A-Za-zÇĞİÖŞÜçğıöşü]+)\s*$", str(depo.get("unitPrice") or ""))
    if v is None or not m:
        return None
    ad = _API_BIRIM.get(katla(m.group(1)))
    if ad is None:
        return None
    try:
        v = float(v)
    except (TypeError, ValueError):
        return None
    return (ad, v) if math.isfinite(v) and v > 0 else None


def paket_boyutu(urun: dict, birim: str, kalite: dict, adet_kg: float | None = None) -> tuple[float | None, str]:
    """Ürünün paket boyutu, KALEMİN biriminde ('kg' | 'L' | 'adet'). Döner: (miktar | None, durum).

    durum: 'ok' | 'gramaj_ayristirilamadi' | 'birim_uyusmaz' | 'gramaj_celiski'.
    kg ve L kalemlerinde önce refinedVolumeOrWeight, sonra başlık okunur; ikisi de varsa ve ayrışıyorsa 'gramaj_celiski'.
    adet kalemlerinde (yumurta) adet sayısı başlıktan okunur.
    adet_kg verilmişse (yalnız kg kalemlerinde) ve ürün gramajsız, 'N adet' ile satılıyorsa paket boyutu N x adet_kg olur
    (marul başı gibi; adet ağırlığı config'te yazılı bir VARSAYIMDIR, gözlem değildir).
    """
    baslik = urun.get("title") or ""
    if birim == "adet":
        n = adet_ayristir(baslik)
        return (n, DURUM_OK) if n else (None, "gramaj_ayristirilamadi")
    gerekli = "kg" if birim == "kg" else "l"
    r = refined_ayristir(urun.get("refinedVolumeOrWeight"))
    b = boyut_ayristir(baslik)
    if r is None and b is None:
        if adet_kg is not None and birim == "kg":
            n = adet_ayristir(baslik)
            if n:
                return n * adet_kg, DURUM_OK
        return None, "gramaj_ayristirilamadi"
    bulunan = [x for x in (r, b) if x is not None]
    dogru = [x for x in bulunan if x[0] == gerekli]
    if not dogru:
        return None, "birim_uyusmaz"
    if r is not None and b is not None and r[0] == b[0]:
        tol = float(kalite["gramaj_celiski_toleransi"])
        if abs(r[1] - b[1]) > tol * max(r[1], b[1]):
            return None, "gramaj_celiski"
    sec = r if (r is not None and r[0] == gerekli) else b
    return sec[1], DURUM_OK


def indeks_zamani(metin) -> dt.datetime | None:
    """'19.12.2026 10:46' -> datetime. Bozuksa None."""
    try:
        return dt.datetime.strptime(str(metin).strip(), "%d.%m.%Y %H:%M")
    except (TypeError, ValueError):
        return None


# ------------------------------------------------------------------------------------------------
# Yanıt ayrıştırma: ürün -> (ürün x şube) satırları
# ------------------------------------------------------------------------------------------------
def urun_satirlari(urun: dict, kural: KalemKurali, kalite: dict, cekim_tarihi: dt.date) -> list[dict]:
    """Bir API ürünü (search yanıtındaki content öğesi) -> şube başına bir satır (durum alanlı).

    Satır: urun_id, baslik, marka, market, depo_id, fiyat, miktar, birim_fiyat, api_birim_fiyat, indeks_zamani, indirimli, durum.
    fiyat = rafta ödenen güncel fiyat (price); indirimli ise indirimli fiyattır (discountlessPrice kullanılmaz).
    Süzme sırası: ilgisiz -> paket boyutu -> paket aralığı -> API ile birim fiyat uyumu -> makul aralık -> yaş.
    """
    baslik_k = katla(urun.get("title"))
    kategoriler_k = [katla(c) for c in (urun.get("categories") or [])]
    ilgili = kural.ilgili_mi(baslik_k, kategoriler_k)
    miktar, pd_durum = (None, DURUM_OK)
    if ilgili:
        miktar, pd_durum = paket_boyutu(urun, kural.birim, kalite, kural.adet_kg)
    satirlar = []
    for d in urun.get("productDepotInfoList") or []:
        fiyat = d.get("price")
        durum = DURUM_OK
        birim_fiyat = None
        api_bf = api_birim_fiyat(d)
        zaman = indeks_zamani(d.get("indexTime"))
        try:
            fiyat = float(fiyat)
        except (TypeError, ValueError):
            fiyat = float("nan")
        if not ilgili:
            durum = "ilgisiz"
        elif pd_durum != DURUM_OK:
            durum = pd_durum
        elif not (kural.paket[0] <= miktar <= kural.paket[1]):
            durum = "paket_disi"
        elif not (math.isfinite(fiyat) and fiyat > 0):
            durum = "fiyat_gecersiz"
        else:
            birim_fiyat = fiyat / miktar
            ad = {"kg": "kg", "L": "l", "adet": "adet"}[kural.birim]
            if api_bf is not None and api_bf[0] == ad:
                if abs(api_bf[1] - birim_fiyat) > float(kalite["api_birim_fiyat_toleransi"]) * birim_fiyat:
                    durum = "api_uyusmaz"
            if durum == DURUM_OK and not (kural.makul[0] <= birim_fiyat <= kural.makul[1]):
                durum = "makul_disi"
            if durum == DURUM_OK:
                if zaman is None:
                    durum = "tarih_yok"
                elif (cekim_tarihi - zaman.date()).days > int(kalite["max_yas_gun"]):
                    durum = "eski"
        satirlar.append({
            "urun_id": urun.get("id"), "baslik": urun.get("title"), "marka": urun.get("brand"),
            "market": d.get("marketAdi"), "depo_id": d.get("depotId"), "fiyat": fiyat,
            "miktar": miktar, "birim_fiyat": birim_fiyat,
            "api_birim_fiyat": api_bf[1] if api_bf else None,
            "indeks_zamani": zaman.isoformat(sep=" ") if zaman else None, "indirimli": bool(d.get("discount")),
            "durum": durum,
        })
    return satirlar


# ------------------------------------------------------------------------------------------------
# Ağ: nezaketli istemci + önbellek
# ------------------------------------------------------------------------------------------------
class Istemci:
    """Önbellekli, hız sınırlı, sınırlı yeniden denemeli JSON POST istemcisi."""

    def __init__(self, api_cfg: dict, onbellek_dizini: Path, sadece_onbellek: bool = False):
        self.cfg = api_cfg
        self.dizin = Path(onbellek_dizini)
        self.sadece_onbellek = sadece_onbellek
        self._son = 0.0
        self._art_arda_hata = 0
        self.sayac = Counter()
        self.robots = RobotsDenetcisi(api_cfg["kullanici_araci"], float(api_cfg["zaman_asimi_sn"]),
                                      bekle=self._bekle_ve_isaretle)

    def _bekle(self):
        gecen = time.monotonic() - self._son
        gerek = float(self.cfg["bekleme_sn"])
        if gecen < gerek:
            time.sleep(gerek - gecen)

    def _bekle_ve_isaretle(self):
        self._bekle()
        self._son = time.monotonic()

    def _istek(self, yol: str, govde: dict):
        url = self.cfg["taban_url"].rstrip("/") + "/" + yol.lstrip("/")
        veri = json.dumps(govde, ensure_ascii=False).encode("utf-8")
        basliklar = {"Content-Type": "application/json", "Accept": "application/json",
                     "User-Agent": self.cfg["kullanici_araci"]}
        self.robots.denetle(url)           # yasaklı yola istek atılmaz; alan adına ilk istekten önce robots.txt okunur
        deneme = int(self.cfg["deneme_sayisi"])
        son_hata = None
        for i in range(deneme):
            self._bekle()
            self._son = time.monotonic()
            try:
                req = urllib.request.Request(url, data=veri, headers=basliklar, method="POST")
                with urllib.request.urlopen(req, timeout=float(self.cfg["zaman_asimi_sn"])) as r:
                    govde_b = r.read()
                self.sayac["ag_istegi"] += 1
                if govde_b.lstrip()[:1] == b"<":
                    # JSON yerine HTML: captcha / engel sayfası. Aşılmaz.
                    raise EngellendiHatasi(f"{yol}: JSON yerine HTML döndü (captcha/engel sayfası olabilir); devam edilmez.")
                self._art_arda_hata = 0
                return json.loads(govde_b.decode("utf-8"))
            except urllib.error.HTTPError as e:
                self.sayac["ag_hatasi"] += 1
                if e.code == 429:
                    raise EngellendiHatasi(f"{yol}: HTTP 429 (istek sınırı); sunucuyu zorlamamak için devam edilmez.")
                son_hata = f"HTTP {e.code}"
                if e.code < 500:
                    break      # 4xx: yeniden deneme yok (429 ise yukarıda durduruldu)
            except (urllib.error.URLError, TimeoutError, ConnectionError, json.JSONDecodeError, OSError) as e:
                self.sayac["ag_hatasi"] += 1
                son_hata = f"{type(e).__name__}: {e}"
            if i + 1 < deneme:
                time.sleep(float(self.cfg["geri_cekilme_sn"]) * (2 ** i))
        self._art_arda_hata += 1
        if self._art_arda_hata >= 6:
            raise EngellendiHatasi(f"Art arda {self._art_arda_hata} istek başarısız (son: {son_hata}); sunucu engelliyor olabilir.")
        raise ApiHatasi(f"{yol}: {son_hata}")

    def post(self, yol: str, govde: dict, onbellek_dosyasi: str):
        """Önbellekte varsa onu, yoksa ağdan alıp önbelleğe yazarak döndürür."""
        f = self.dizin / onbellek_dosyasi
        if f.exists():
            self.sayac["onbellekten"] += 1
            with open(f, encoding="utf-8") as fh:
                return json.load(fh)
        if self.sadece_onbellek:
            raise ApiHatasi(f"Önbellekte yok ({f}) ve --sadece-onbellek açık")
        yanit = self._istek(yol, govde)
        f.parent.mkdir(parents=True, exist_ok=True)
        gecici = f.with_suffix(f.suffix + ".tmp")
        with open(gecici, "w", encoding="utf-8") as fh:
            json.dump(yanit, fh, ensure_ascii=False)
        gecici.replace(f)
        return yanit


def _slug(metin: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", katla(metin)).strip("_")


# ------------------------------------------------------------------------------------------------
# İl merkezleri
# ------------------------------------------------------------------------------------------------
WIKIDATA_SORGU = """SELECT ?il ?ilLabel ?mrk ?mrkLabel ?mcoord WHERE {
  ?il wdt:P31 wd:Q48336 .
  OPTIONAL { ?il wdt:P36 ?mrk . ?mrk wdt:P625 ?mcoord . }
  SERVICE wikibase:label { bd:serviceParam wikibase:language "tr,en". }
}"""
WIKIDATA_URL = "https://query.wikidata.org/sparql"


def _wkt_nokta(wkt: str) -> tuple[float, float]:
    """'Point(boylam enlem)' -> (enlem, boylam)."""
    m = re.fullmatch(r"\s*Point\(\s*(-?[\d.]+)\s+(-?[\d.]+)\s*\)\s*", wkt)
    if not m:
        raise MarketHatasi(f"WKT noktası okunamadı: {wkt!r}")
    return float(m.group(2)), float(m.group(1))


def il_merkez_tablosu(wikidata_baglamalari: list[dict]) -> pd.DataFrame:
    """Wikidata sorgu sonucu (bindings) -> 81 il merkezi (plaka, il, enlem, boylam, kaynak).

    Merkez = ilin idari merkezi şehrinin (P36) koordinatı. Aynı il için birden çok merkez kaydı varsa (Amasya,
    Çankırı, Diyarbakır, Konya) ortalaması alınır (aralarındaki fark birkaç km). Wikidata'nın plaka kodu (P395)
    güvenilmezdir (Konya, Uşak, Rize yanlış); bu yüzden il ADI projenin anahtar tablosuyla plakaya çevrilir.
    Eksik il, Türkiye sınırı dışı koordinat ya da 81 dışı sayı hata verir.
    """
    from .anahtar import il_adi, plaka_bul
    topla: dict[int, list[tuple[float, float]]] = {}
    for b in wikidata_baglamalari:
        if "mcoord" not in b:
            continue
        plaka = plaka_bul(b["ilLabel"]["value"])
        topla.setdefault(plaka, []).append(_wkt_nokta(b["mcoord"]["value"]))
    eksik = sorted(set(range(1, 82)) - set(topla))
    if eksik:
        raise MarketHatasi(f"Wikidata'da merkez koordinatı olmayan iller (plaka): {eksik}")
    satirlar = []
    for plaka in range(1, 82):
        enlem = float(np.mean([p[0] for p in topla[plaka]]))
        boylam = float(np.mean([p[1] for p in topla[plaka]]))
        if not (35.5 <= enlem <= 42.5 and 25.5 <= boylam <= 45.0):
            raise MarketHatasi(f"{il_adi(plaka)} merkezi Türkiye sınırı dışında: {enlem}, {boylam}")
        satirlar.append({"plaka": plaka, "il": il_adi(plaka), "enlem": round(enlem, 5), "boylam": round(boylam, 5),
                         "kaynak": "Wikidata P36 (idari merkez) P625 (koordinat)"})
    return pd.DataFrame(satirlar, columns=IL_MERKEZ_SUTUNLARI)


def il_merkez_olustur(yenile: bool = False) -> pd.DataFrame:
    """Wikidata'dan (SPARQL, tek istek) il merkezlerini alır ve data/il_merkez.csv'ye yazar. Ham yanıt saklanır."""
    if yenile or not WIKIDATA_HAM_YOLU.exists():
        url = WIKIDATA_URL + "?" + urllib.parse.urlencode({"query": WIKIDATA_SORGU})
        api = esleme_yukle()["api"]            # genel User-Agent, bekleme ve zaman aşımı market API ile ortak
        son = [0.0]

        def bekle():
            kalan = float(api["bekleme_sn"]) - (time.monotonic() - son[0])
            if kalan > 0:
                time.sleep(kalan)
            son[0] = time.monotonic()
        RobotsDenetcisi(api["kullanici_araci"], 90.0, bekle=bekle).denetle(url)
        bekle()
        req = urllib.request.Request(url, headers={"Accept": "application/sparql-results+json",
                                                   "User-Agent": api["kullanici_araci"]})
        try:
            with urllib.request.urlopen(req, timeout=90) as r:
                govde = r.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code == 429:
                raise EngellendiHatasi("Wikidata SPARQL: HTTP 429 (istek sınırı); devam edilmez.")
            raise MarketHatasi(f"Wikidata SPARQL: HTTP {e.code}")
        if govde.lstrip()[:1] == "<":
            raise EngellendiHatasi("Wikidata SPARQL: JSON yerine HTML döndü (engel sayfası olabilir); devam edilmez.")
        ham = json.loads(govde)
        WIKIDATA_HAM_YOLU.parent.mkdir(parents=True, exist_ok=True)
        with open(WIKIDATA_HAM_YOLU, "w", encoding="utf-8") as f:
            json.dump(ham, f, ensure_ascii=False)
    with open(WIKIDATA_HAM_YOLU, encoding="utf-8") as f:
        ham = json.load(f)
    tablo = il_merkez_tablosu(ham["results"]["bindings"])
    tablo.to_csv(IL_MERKEZ_YOLU, index=False, encoding="utf-8")
    return tablo


def il_merkezleri(yol: Path | str | None = None) -> pd.DataFrame:
    """data/il_merkez.csv (plaka, il, enlem, boylam, kaynak); 81 satır ve geçerli koordinat denetlenir."""
    yol = Path(yol or IL_MERKEZ_YOLU)
    if not yol.exists():
        raise MarketHatasi(f"{yol} yok; önce il_merkez_olustur() çalıştırın (python -m gecim81.market --il-merkez-olustur)")
    t = pd.read_csv(yol, encoding="utf-8")
    if list(t.columns) != IL_MERKEZ_SUTUNLARI:
        raise MarketHatasi(f"{yol.name} sütunları {IL_MERKEZ_SUTUNLARI} olmalı, gelen {list(t.columns)}")
    if sorted(t["plaka"].tolist()) != list(range(1, 82)):
        raise MarketHatasi(f"{yol.name}: 81 ilin tamamı (plaka 1-81) olmalı")
    return t.sort_values("plaka").reset_index(drop=True)


# ------------------------------------------------------------------------------------------------
# Çekim
# ------------------------------------------------------------------------------------------------
def subeleri_bul(istemci: Istemci, plaka: int, enlem: float, boylam: float, api_cfg: dict) -> list[str]:
    """İl merkezine en yakın şubelerin kimlikleri (nearest uç noktası)."""
    yanit = istemci.post("nearest", {"latitude": enlem, "longitude": boylam, "distance": int(api_cfg["mesafe_km"])},
                         f"{plaka:02d}/nearest.json")
    if not isinstance(yanit, list):
        raise ApiHatasi(f"nearest beklenmeyen yanıt (il {plaka}): {str(yanit)[:200]}")
    return [s["id"] for s in yanit if isinstance(s, dict) and s.get("id")]


def kalem_urunleri_cek(istemci: Istemci, plaka: int, enlem: float, boylam: float, subeler: list[str],
                       kural: KalemKurali, api_cfg: dict, hatalar: list[str]) -> list[dict]:
    """Bir kalemin tüm aramaları, sayfalanarak. Aynı ürün kimliği tek kez döner (ilk görülen)."""
    boyut = int(api_cfg["sayfa_boyutu"])
    max_sayfa = int(kural.max_sayfa or api_cfg["max_sayfa"])
    gorulen: dict[str, dict] = {}
    for arama in kural.aramalar:
        for sayfa in range(max_sayfa):
            govde = {"keywords": arama, "pages": sayfa, "size": boyut, "latitude": enlem, "longitude": boylam,
                     "distance": int(api_cfg["mesafe_km"]), "depots": subeler}
            try:
                yanit = istemci.post("search", govde, f"{plaka:02d}/{kural.kimlik}__{_slug(arama)}__s{sayfa}.json")
            except ApiHatasi as e:
                hatalar.append(f"il {plaka} {kural.kimlik} '{arama}' sayfa {sayfa}: {e}")
                break
            icerik = yanit.get("content") if isinstance(yanit, dict) else None
            if not isinstance(icerik, list):
                hatalar.append(f"il {plaka} {kural.kimlik} '{arama}' sayfa {sayfa}: beklenmeyen yanıt")
                break
            for u in icerik:
                if isinstance(u, dict) and u.get("id") is not None:
                    gorulen.setdefault(u["id"], u)
            if len(icerik) < boyut:
                break
    return list(gorulen.values())


def iller_icin_gozlem(plakalar: list[int], kurallar: dict[str, KalemKurali], esleme: dict, cekim_tarihi: dt.date,
                      sadece_onbellek: bool = False, ilerleme=print) -> tuple[pd.DataFrame, dict]:
    """Seçili iller x kalemler için çek, ayrıştır. Döner: (tüm satırlar durum alanlıyla, rapor sözlüğü)."""
    api_cfg, kalite = esleme["api"], esleme["kalite"]
    merkez = il_merkezleri().set_index("plaka")
    dizin = MARKET_HAM_DIZINI / cekim_tarihi.isoformat()
    istemci = Istemci(api_cfg, dizin, sadece_onbellek=sadece_onbellek)
    satirlar: list[dict] = []
    hatalar: list[str] = []
    atlanan: dict[int, str] = {}
    for plaka in plakalar:
        enlem, boylam = float(merkez.loc[plaka, "enlem"]), float(merkez.loc[plaka, "boylam"])
        il = str(merkez.loc[plaka, "il"])
        try:
            subeler = subeleri_bul(istemci, plaka, enlem, boylam, api_cfg)
        except ApiHatasi as e:
            atlanan[plaka] = f"nearest başarısız: {e}"
            ilerleme(f"[{plaka:02d} {il}] ATLANDI: {atlanan[plaka]}")
            continue
        if len(subeler) < int(api_cfg["min_sube"]):
            atlanan[plaka] = f"yalnızca {len(subeler)} şube (en az {api_cfg['min_sube']})"
            ilerleme(f"[{plaka:02d} {il}] ATLANDI: {atlanan[plaka]}")
            continue
        n_once = len(satirlar)
        for kimlik, kural in kurallar.items():
            for urun in kalem_urunleri_cek(istemci, plaka, enlem, boylam, subeler, kural, api_cfg, hatalar):
                for s in urun_satirlari(urun, kural, kalite, cekim_tarihi):
                    s.update({"plaka": plaka, "il": il, "kalem": kimlik})
                    satirlar.append(s)
        ilerleme(f"[{plaka:02d} {il}] {len(subeler)} şube, {len(satirlar) - n_once} satır "
                 f"(ağ {istemci.sayac['ag_istegi']}, önbellek {istemci.sayac['onbellekten']}, hata {len(hatalar)})")
    sutunlar = ["plaka", "il", "kalem", "urun_id", "baslik", "marka", "market", "depo_id", "fiyat", "miktar",
                "birim_fiyat", "api_birim_fiyat", "indeks_zamani", "indirimli", "durum"]
    tablo = pd.DataFrame(satirlar, columns=sutunlar)
    rapor = {"atlanan_iller": atlanan, "hatalar": hatalar, "sayac": dict(istemci.sayac)}
    return tablo, rapor


# ------------------------------------------------------------------------------------------------
# Toplulaştırma
# ------------------------------------------------------------------------------------------------
def gozlemler(satirlar: pd.DataFrame) -> pd.DataFrame:
    """Durumu 'ok' olan satırlardan gözlem birimi (il, kalem, ürün, zincir): şubeler arası ORTANCA birim fiyat."""
    ok = satirlar[satirlar["durum"] == DURUM_OK]
    if ok.empty:
        return pd.DataFrame(columns=["plaka", "il", "kalem", "urun_id", "market", "birim_fiyat", "sube_sayisi"])
    g = (ok.groupby(["plaka", "il", "kalem", "urun_id", "market"], as_index=False)
           .agg(birim_fiyat=("birim_fiyat", "median"), sube_sayisi=("depo_id", "nunique")))
    return g


def _ozet(seri: pd.Series) -> dict:
    return {"ortanca": float(seri.median()), "p25": float(seri.quantile(0.25)), "p75": float(seri.quantile(0.75)),
            "n": int(seri.size)}


def il_tablosu(g: pd.DataFrame, min_gozlem_il: int) -> pd.DataFrame:
    """İl x kalem: ortanca, P25, P75, gözlem sayısı, ürün sayısı, zincir sayısı, 'yeterli' bayrağı."""
    satir = []
    for (plaka, il, kalem), a in g.groupby(["plaka", "il", "kalem"]):
        o = _ozet(a["birim_fiyat"])
        satir.append({"plaka": int(plaka), "il": il, "kalem": kalem, "ortanca": o["ortanca"], "p25": o["p25"],
                      "p75": o["p75"], "n": o["n"], "urun_sayisi": int(a["urun_id"].nunique()),
                      "zincir_sayisi": int(a["market"].nunique()), "yeterli": o["n"] >= min_gozlem_il})
    return pd.DataFrame(satir, columns=["plaka", "il", "kalem", "ortanca", "p25", "p75", "n", "urun_sayisi",
                                        "zincir_sayisi", "yeterli"])


def ulusal_tablo(g: pd.DataFrame, birimler: dict[str, str], zayif_gozlem: int = 20) -> pd.DataFrame:
    """Kalem başına ulusal özet: gözlemlerin ORTANCASI (havuz) + P25, P75, n, il sayısı + il ortancalarının ortancası.

    zayif: gözlem sayısı zayif_gozlem'den azsa True (hata değil, uyarı; fiyat daha az güvenilirdir).
    """
    satir = []
    for kalem, a in g.groupby("kalem"):
        o = _ozet(a["birim_fiyat"])
        il_ort = a.groupby("plaka")["birim_fiyat"].median()
        satir.append({"id": kalem, "birim": birimler[kalem], "ortanca": o["ortanca"], "p25": o["p25"], "p75": o["p75"],
                      "n": o["n"], "il_sayisi": int(a["plaka"].nunique()), "urun_sayisi": int(a["urun_id"].nunique()),
                      "zincir_sayisi": int(a["market"].nunique()), "min": float(a["birim_fiyat"].min()),
                      "max": float(a["birim_fiyat"].max()), "il_ortanca_ortancasi": float(il_ort.median()),
                      "il_ortanca_min": float(il_ort.min()), "il_ortanca_max": float(il_ort.max()),
                      "zayif": o["n"] < zayif_gozlem})
    t = pd.DataFrame(satir)
    sira = {k: i for i, k in enumerate(birimler)}
    return t.sort_values("id", key=lambda s: s.map(sira)).reset_index(drop=True)


def atilan_tablosu(satirlar: pd.DataFrame, g: pd.DataFrame) -> pd.DataFrame:
    """Kalem başına: toplam satır (ürün x şube), her atılma nedeninin sayısı, kalan satır, gözlem sayısı."""
    if satirlar.empty:
        return pd.DataFrame(columns=["kalem", "satir", *DURUMLAR, "kalan_satir", "gozlem"])
    p = satirlar.pivot_table(index="kalem", columns="durum", values="depo_id", aggfunc="size", fill_value=0)
    for d in [DURUM_OK, *DURUMLAR]:
        if d not in p.columns:
            p[d] = 0
    out = pd.DataFrame({"kalem": p.index})
    out["satir"] = p.sum(axis=1).to_numpy()
    for d in DURUMLAR:
        out[d] = p[d].to_numpy()
    out["kalan_satir"] = p[DURUM_OK].to_numpy()
    out["gozlem"] = out["kalem"].map(g.groupby("kalem").size()).fillna(0).astype(int).to_numpy()
    return out.reset_index(drop=True)


def kontrol(ulusal: pd.DataFrame, il_say: int, esleme: dict, birimler: dict[str, str]) -> list[str]:
    """Kapsam ve yeterlilik sorunları (boşsa sorun yok). 30 kalemin hepsi, en az min_gozlem_ulusal ve min_il şart."""
    sorun = []
    var = set(ulusal["id"])
    for k in birimler:
        if k not in var:
            sorun.append(f"{k}: hiç gözlem yok")
    min_g = int(esleme["kalite"]["min_gozlem_ulusal"])
    min_il = int(esleme["ornekleme"]["min_il"])
    for _, r in ulusal.iterrows():
        if r["n"] < min_g:
            sorun.append(f"{r['id']}: gözlem {int(r['n'])} < {min_g}")
        if r["il_sayisi"] < min(min_il, il_say):
            sorun.append(f"{r['id']}: il sayısı {int(r['il_sayisi'])} < {min(min_il, il_say)}")
    return sorun


# ------------------------------------------------------------------------------------------------
# Kalem duyarlılığı (yalnızca ölçüm: hesaba GİRMEZ; docs/GIDA_FIYATI.md "Kalem duyarlılığı" tablosunun kaynağı)
# ------------------------------------------------------------------------------------------------
# Ekmek: platformda yalnızca paketli dilimli ekmek vardır; ucuz tost markaları (Tazepan, İyilik, Uno Anadolu, Nimet) halk
# ekmeğine en yakın kümedir. Alt sınır senaryosu: birim fiyatı bu eşiğin altındaki gözlemlerin ortancası. Eşik, ucuz küme
# (93-101 TL/kg) ile pahalı küme (>=114 TL/kg) arasındaki boşluğa konur; testte boşluk ölçülür.
EKMEK_UCUZ_ESIK = 110.0
YESIL_YAPRAKLI_ALT_ADET_KG = 0.21      # önceki raporun alt baş ağırlığı (0,30 kg - %30)
YESIL_YAPRAKLI_UST_ADET_KG = 0.39      # önceki raporun üst baş ağırlığı (0,30 kg + %30)


def senaryo_etkisi(aylik_miktar: float, taban_fiyat: float, yeni_fiyat: float, taban_toplam: float) -> dict:
    """Tek kalemin fiyatı değişirse aylık gıda toplamı: {'fark_tl', 'yeni_toplam', 'fark_yuzde'} (yuzde: 0,062 = %6,2)."""
    fark = float(aylik_miktar) * (float(yeni_fiyat) - float(taban_fiyat))
    return {"fark_tl": fark, "yeni_toplam": float(taban_toplam) + fark, "fark_yuzde": fark / float(taban_toplam)}


def ucuz_kume_ortancasi(g: pd.DataFrame, kalem: str, esik: float) -> dict:
    """Kalemin birim fiyatı esik altındaki gözlemlerinin ortancası ve en yakın iki komşu değer (boşluk ölçümü için).

    Döner: ortanca, n (eşik altı gözlem), n_toplam, en_yuksek_alt (eşik altındaki en pahalı), en_dusuk_ust (eşik üstündeki en ucuz).
    """
    f = g.loc[g["kalem"] == kalem, "birim_fiyat"]
    alt, ust = f[f < esik], f[f >= esik]
    if alt.empty:
        raise MarketHatasi(f"{kalem}: birim fiyatı {esik} altında gözlem yok")
    return {"ortanca": float(alt.median()), "n": int(alt.size), "n_toplam": int(f.size),
            "en_yuksek_alt": float(alt.max()), "en_dusuk_ust": float(ust.min()) if not ust.empty else float("nan")}


def marul_adet_senaryosu(adet_kg: float, cekim_tarihi: dt.date, esleme: dict | None = None,
                         plakalar: list[int] | None = None) -> dict:
    """Marul başı ağırlığı adet_kg alınsaydı (ham önbellekten, ağsız, GERÇEK süzme hattı): marul kalemi ne olurdu?

    Döner: ortanca (TL/kg; gözlem yoksa NaN), n, il_sayisi, ispanak_n (kg'lı ürün olan ıspanak gözlemleri),
    kapi_gecti (n >= min_gozlem_ulusal ve il_sayisi >= min(min_il, il sayısı): CSV'ye yazılabilir mi).
    Gözlem sayısı paket alt sınırının (config: marul.paket) altına düşen adetli ürünler atılır; bu yüzden küçük baş
    ağırlığında yalnızca kg'lı ıspanak kalır.
    """
    esleme = copy.deepcopy(esleme or esleme_yukle())
    esleme["kalemler"]["marul"]["adet_kg"] = float(adet_kg)
    plakalar = plakalar or [int(p) for p in esleme["ornekleme"]["iller"]]
    kurallar = {"marul": kurallari_derle(esleme)["marul"]}
    satirlar, _ = iller_icin_gozlem(plakalar, kurallar, esleme, cekim_tarihi, sadece_onbellek=True,
                                    ilerleme=lambda *a: None)
    g = gozlemler(satirlar)
    ok = satirlar[satirlar["durum"] == DURUM_OK]
    n, il_say = int(len(g)), int(g["plaka"].nunique()) if len(g) else 0
    min_g = int(esleme["kalite"]["min_gozlem_ulusal"])
    min_il = int(esleme["ornekleme"]["min_il"])
    ispanak = g[g["urun_id"].isin(ok.loc[ok["baslik"].map(katla).str.contains(r"\bispanak\b"), "urun_id"])]
    return {"ortanca": float(g["birim_fiyat"].median()) if n else float("nan"), "n": n, "il_sayisi": il_say,
            "ispanak_n": int(len(ispanak)), "ispanak_il": int(ispanak["plaka"].nunique()) if len(ispanak) else 0,
            "ispanak_ortanca": float(ispanak["birim_fiyat"].median()) if len(ispanak) else float("nan"),
            "kapi_gecti": bool(n >= min_g and il_say >= min(min_il, len(plakalar)))}


# ------------------------------------------------------------------------------------------------
# Su (belediye tarifeleri)
# ------------------------------------------------------------------------------------------------
def su_tarifeleri_oku(yol: Path | str | None = None) -> dict:
    """config/su_tarifeleri.yaml'ı doğrular; ortanca TL/m3 (su + atıksu), belediye sayısı, tarih döndürür.

    Her belediye için su_tl_m3 (ilk kademe konut), atiksu_tl_m3 (yoksa 0), kaynak_url, tarife_tarihi zorunludur.
    Belediye başına tutar = su x (1 + kdv_su) + atıksu x (1 + kdv_atiksu) (KDV dahil, kasadan çıkan fiyat); ulusal su
    fiyatı bu tutarların ORTANCASIDIR. Tarifeler KDV HARİÇ yazılıdır (%1 su, %10 atıksu).
    """
    yol = Path(yol or SU_YOLU)
    if not yol.exists():
        raise MarketHatasi(f"{yol} yok: su fiyatı için belediye tarifeleri gerekli")
    with open(yol, encoding="utf-8") as f:
        d = yaml.safe_load(f)
    bel = d.get("belediyeler") or []
    kdv_su, kdv_atiksu = float(d["kdv_su"]), float(d["kdv_atiksu"])
    if len(bel) < 8:
        raise MarketHatasi(f"{yol.name}: en az 8 büyükşehir belediyesi gerekli (İSKİ, ASKİ, İZSU + 5), var {len(bel)}")
    tutarlar = []
    for b in bel:
        for alan in ("ad", "su_tl_m3", "atiksu_tl_m3", "kaynak_url", "tarife_tarihi"):
            if b.get(alan) in (None, ""):
                raise MarketHatasi(f"{yol.name}: {b.get('ad')!r} için {alan} boş")
        su, atik = float(b["su_tl_m3"]), float(b["atiksu_tl_m3"])
        if not (su > 0 and atik >= 0 and math.isfinite(su + atik)):
            raise MarketHatasi(f"{yol.name}: {b['ad']!r} tutarı geçersiz")
        tutarlar.append(su * (1 + kdv_su) + atik * (1 + kdv_atiksu))
    s = pd.Series(tutarlar)
    return {"ortanca": float(s.median()), "p25": float(s.quantile(0.25)), "p75": float(s.quantile(0.75)),
            "n": len(tutarlar), "tarih": str(d.get("derleme_tarihi")), "belediyeler": bel}


# ------------------------------------------------------------------------------------------------
# Yazım
# ------------------------------------------------------------------------------------------------
def kaynak_notlari(esleme: dict | None = None) -> dict[str, str]:
    """Kalem -> CSV 'kaynak' sütununa eklenecek not (config/market_esleme.yaml: kalemler.<id>.kaynak_notu).

    Fiyatın nasıl okunacağını (varsayım, yanlılık) satırın kendisine yazar; hesabı değiştirmez.
    """
    esleme = esleme or esleme_yukle()
    return {k: str(v["kaynak_notu"]).strip() for k, v in esleme["kalemler"].items() if v.get("kaynak_notu")}


def gida_fiyat_tablosu(ulusal: pd.DataFrame, su: dict, cekim_tarihi: dt.date, birimler: dict[str, str],
                       notlar: dict[str, str] | None = None) -> pd.DataFrame:
    """data/gida_fiyat.csv içeriği: id, fiyat_tl, birim, kaynak, tarih (30 gıda kalemi + 'su').

    notlar (kaynak_notlari): verilen kalemin 'kaynak' hücresinin sonuna '; <not>' eklenir.
    """
    notlar = notlar or {}
    satir = []
    for kimlik in birimler:
        r = ulusal.loc[ulusal["id"] == kimlik]
        if r.empty:
            raise MarketHatasi(f"{kimlik}: ulusal fiyat hesaplanamadı")
        r = r.iloc[0]
        satir.append({"id": kimlik, "fiyat_tl": round(float(r["ortanca"]), 4), "birim": birimler[kimlik],
                      "kaynak": f"{KAYNAK_ADI}, ortanca, {int(r['il_sayisi'])} ilden"
                                + (f"; {notlar[kimlik]}" if kimlik in notlar else ""),
                      "tarih": cekim_tarihi.isoformat()})
    satir.append({"id": "su", "fiyat_tl": round(su["ortanca"], 4), "birim": "m3",
                  "kaynak": f"büyükşehir belediyeleri resmi su tarifeleri (config/su_tarifeleri.yaml), ilk kademe konut su+atıksu KDV dahil, "
                            f"ortanca, {su['n']} belediyeden", "tarih": su["tarih"]})
    return pd.DataFrame(satir, columns=FIYAT_SUTUNLARI)


def yaz(ulusal: pd.DataFrame, il: pd.DataFrame, atilan: pd.DataFrame, su: dict, cekim_tarihi: dt.date,
        birimler: dict[str, str], veri_dizini: Path = VERI_DIZINI,
        notlar: dict[str, str] | None = None) -> dict[str, Path]:
    """Dört CSV'yi yazar (data/ altında). Döner: ad -> yol."""
    veri_dizini = Path(veri_dizini)
    yollar = {"gida_fiyat": veri_dizini / "gida_fiyat.csv", "detay": veri_dizini / "gida_fiyat_detay.csv",
              "il": veri_dizini / "gida_fiyat_il.csv", "atilan": veri_dizini / "gida_fiyat_atilan.csv"}
    gida_fiyat_tablosu(ulusal, su, cekim_tarihi, birimler, notlar).to_csv(yollar["gida_fiyat"], index=False, encoding="utf-8")
    d = ulusal.copy()
    d["tarih"] = cekim_tarihi.isoformat()
    d.round(4).to_csv(yollar["detay"], index=False, encoding="utf-8")
    il.round(4).to_csv(yollar["il"], index=False, encoding="utf-8")
    atilan.to_csv(yollar["atilan"], index=False, encoding="utf-8")
    return yollar


# ------------------------------------------------------------------------------------------------
# Uçtan uca
# ------------------------------------------------------------------------------------------------
def calistir(tarih: dt.date | None = None, plakalar: list[int] | None = None, kalemler: list[str] | None = None,
             sadece_onbellek: bool = False, max_sayfa: int | None = None, yaz_dosya: bool = True,
             ilerleme=print) -> dict:
    """Çek -> süz -> toplulaştır -> yaz. Döner: ulusal, il, atilan, satirlar, rapor, sorunlar sözlüğü."""
    cekim = tarih or dt.date.today()
    esleme = esleme_yukle()
    if max_sayfa is not None:
        esleme["api"]["max_sayfa"] = int(max_sayfa)
    birimler = gida_birimleri()
    tum_kurallar = kurallari_derle(esleme, birimler)
    kurallar = {k: v for k, v in tum_kurallar.items() if not kalemler or k in kalemler}
    if kalemler and set(kalemler) - set(tum_kurallar):
        raise MarketHatasi(f"Bilinmeyen kalem: {sorted(set(kalemler) - set(tum_kurallar))}")
    plakalar = plakalar or [int(p) for p in esleme["ornekleme"]["iller"]]
    satirlar, rapor = iller_icin_gozlem(plakalar, kurallar, esleme, cekim, sadece_onbellek, ilerleme)
    g = gozlemler(satirlar)
    ulusal = ulusal_tablo(g, birimler, int(esleme["kalite"]["zayif_gozlem"]))
    il = il_tablosu(g, int(esleme["kalite"]["min_gozlem_il"]))
    atilan = atilan_tablosu(satirlar, g)
    il_say = len(plakalar) - len(rapor["atlanan_iller"])
    sorunlar = kontrol(ulusal, il_say, esleme, {k: birimler[k] for k in kurallar})
    # Tüm satırların denetim kaydı (yeniden hesap için gerekmez, denetim içindir)
    dizin = MARKET_HAM_DIZINI / cekim.isoformat()
    dizin.mkdir(parents=True, exist_ok=True)
    satirlar.to_csv(dizin / "satirlar.csv", index=False, encoding="utf-8")
    yollar = {}
    if yaz_dosya:
        if kalemler or len(plakalar) < 2:
            raise MarketHatasi("Yazım için tüm kalemler ve en az 2 il gerekli; kısmi çalıştırmada yaz_dosya=False kullanın")
        if sorunlar:
            raise MarketHatasi("Kapsam sorunları nedeniyle CSV yazılmadı:\n  " + "\n  ".join(sorunlar))
        su = su_tarifeleri_oku()
        yollar = yaz(ulusal, il, atilan, su, cekim, birimler, notlar=kaynak_notlari(esleme))
    return {"ulusal": ulusal, "il": il, "atilan": atilan, "satirlar": satirlar, "rapor": rapor,
            "sorunlar": sorunlar, "yollar": yollar, "il_sayisi": il_say, "tarih": cekim}


def _rapor_yaz(s: dict) -> None:
    u, a = s["ulusal"], s["atilan"]
    print()
    print(f"Çekim tarihi {s['tarih']}, {s['il_sayisi']} il; ağ istekleri {s['rapor']['sayac'].get('ag_istegi', 0)}, "
          f"önbellekten {s['rapor']['sayac'].get('onbellekten', 0)}, hata {len(s['rapor']['hatalar'])}")
    if s["rapor"]["atlanan_iller"]:
        print("Atlanan iller:", s["rapor"]["atlanan_iller"])
    if not u.empty:
        pd.set_option("display.width", 200)
        print(u[["id", "birim", "ortanca", "p25", "p75", "n", "il_sayisi"]].round(2).to_string(index=False))
    if not a.empty:
        print("\nAtılan satırlar (toplam):", {d: int(a[d].sum()) for d in DURUMLAR if a[d].sum()}, "kalan", int(a["kalan_satir"].sum()))
    if s["sorunlar"]:
        print("\nSORUNLAR:\n  " + "\n  ".join(s["sorunlar"]))
    for yol in s["yollar"].values():
        print("yazıldı:", yol)
    for h in s["rapor"]["hatalar"][:20]:
        print("  istek hatası:", h)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="marketfiyati.org.tr gıda fiyatı çekici ve toplulaştırıcı")
    ap.add_argument("--tarih", help="çekim tarihi YYYY-AA-GG (varsayılan bugün; önbellek dizini bu tarihtir)")
    ap.add_argument("--iller", help="virgüllü plaka listesi (varsayılan config örneklemi)")
    ap.add_argument("--kalem", help="virgüllü kalem kimlikleri (kısmi çalıştırma, dosya yazmaz)")
    ap.add_argument("--max-sayfa", type=int, help="kalem-arama başına sayfa üst sınırı (config'i ezer)")
    ap.add_argument("--sadece-onbellek", action="store_true", help="ağa hiç gitme; önbellekte olmayan istek hata sayılır")
    ap.add_argument("--yazma", action="store_true", help="CSV dosyalarını yazma (yalnızca hesapla ve göster)")
    ap.add_argument("--il-merkez-olustur", action="store_true", help="Wikidata'dan data/il_merkez.csv üret ve çık")
    a = ap.parse_args(argv)
    if a.il_merkez_olustur:
        t = il_merkez_olustur(yenile=not WIKIDATA_HAM_YOLU.exists())
        print(f"{IL_MERKEZ_YOLU} yazıldı: {len(t)} il")
        return 0
    tarih = dt.date.fromisoformat(a.tarih) if a.tarih else None
    plakalar = [int(x) for x in a.iller.split(",")] if a.iller else None
    kalemler = a.kalem.split(",") if a.kalem else None
    try:
        s = calistir(tarih, plakalar, kalemler, a.sadece_onbellek, a.max_sayfa,
                     yaz_dosya=not (a.yazma or kalemler or (plakalar and len(plakalar) < 2)))
    except MarketHatasi as e:
        print("HATA:", e, file=sys.stderr)
        return 1
    _rapor_yaz(s)
    return 1 if s["sorunlar"] and not kalemler else 0


if __name__ == "__main__":
    sys.exit(main())
