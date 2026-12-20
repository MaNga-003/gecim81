"""Ham verileri dışarıdan yeniden çeken indirici.

Kullanım (proje kökünden):
    .venv/Scripts/python.exe -m gecim81.indir --liste
    .venv/Scripts/python.exe -m gecim81.indir                 # indir + karşılaştır, dosyalara DOKUNMA
    .venv/Scripts/python.exe -m gecim81.indir --kaynak tcmb_birim_kira
    .venv/Scripts/python.exe -m gecim81.indir --uygula        # farklı olanları data/ham/ içine al

Akış:
  1. config/kaynaklar.yaml okunur ve şeması doğrulanır.
  2. Her kaynak data/ham/_yeni/<hedef> altına indirilir (içerik doğrulaması: dosya türü, boyut,
     TCMB için il sayısı). Mevcut dosyanın üzerine hiçbir zaman doğrudan yazılmaz.
  3. Eski dosyayla karşılaştırılır (boyut, sha256, tablo içeriği; TCMB için son çeyrek ve il sayısı).
  4. --uygula verilirse değişen dosyalar data/ham/ içine alınır, eski dosya
     data/ham/_onceki/<tarih>/ altına taşınır ve data/ham/manifest.json güncellenir.
     --uygula verilmezse yalnızca data/ham/_yeni/manifest_yeni.json yazılır.

Güvenlik ve nezaket: genel tarayıcı User-Agent, istekler arası bekleme, robots.txt yasaklarına uyum,
kişisel veri gönderilmez. EVDS_API_KEY yalnızca TCMB'nin resmi API'sine 'key' başlığı olarak gider.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import io
import json
import os
import re
import shutil
import sys
import time
import urllib.parse
import urllib.robotparser
import zipfile
from pathlib import Path
from typing import Any

import yaml

KOK = Path(__file__).resolve().parents[1]
CONFIG_YOLU = KOK / "config" / "kaynaklar.yaml"
HAM_DIZIN = KOK / "data" / "ham"

YONTEMLER = ("dogrudan", "zip_icinden", "hdx_ckan", "tcmb_evds")
TURLER = ("xls", "xlsx", "json")
# Durumlar: yeni_dosya, ayni, ayni_icerik, degismis, gerileme, hata
TARIH_BICIMI = re.compile(r"^\d{2}-\d{2}-\d{4}$")
CEYREK_DESENI = re.compile(r"^(\d{4})-(?:Q)?(\d)")


# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------
def config_yukle(yol: Path = CONFIG_YOLU) -> dict:
    with open(yol, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _bos_mu(v: Any) -> bool:
    return v is None or (isinstance(v, str) and not v.strip())


def config_dogrula(cfg: dict) -> list[str]:
    """Şema hatalarının listesini döndürür; boş liste = geçerli. Ağ gerektirmez."""
    hata: list[str] = []
    if not isinstance(cfg, dict):
        return ["config bir sözlük değil"]

    g = cfg.get("genel")
    if not isinstance(g, dict):
        hata.append("'genel' bölümü yok")
    else:
        if _bos_mu(g.get("kullanici_araci")):
            hata.append("genel.kullanici_araci boş")
        for alan, tip in (("bekleme_sn", (int, float)), ("zaman_asimi_sn", (int, float)),
                          ("geri_cekilme_sn", (int, float)), ("deneme_sayisi", int)):
            v = g.get(alan)
            if isinstance(v, bool) or not isinstance(v, tip):
                hata.append(f"genel.{alan} sayı olmalı")
        if isinstance(g.get("bekleme_sn"), (int, float)) and g["bekleme_sn"] < 0:
            hata.append("genel.bekleme_sn negatif olamaz")
        if isinstance(g.get("zaman_asimi_sn"), (int, float)) and g["zaman_asimi_sn"] <= 0:
            hata.append("genel.zaman_asimi_sn pozitif olmalı")
        if isinstance(g.get("deneme_sayisi"), int) and g["deneme_sayisi"] < 1:
            hata.append("genel.deneme_sayisi en az 1 olmalı")

    ks = cfg.get("kaynaklar")
    if not isinstance(ks, list) or not ks:
        hata.append("'kaynaklar' boş ya da liste değil")
        return hata

    adlar: set[str] = set()
    hedefler: set[str] = set()
    for i, k in enumerate(ks):
        on = f"kaynaklar[{i}]"
        if not isinstance(k, dict):
            hata.append(f"{on} sözlük değil")
            continue
        ad = k.get("ad")
        if _bos_mu(ad) or not re.fullmatch(r"[a-z0-9_]+", str(ad)):
            hata.append(f"{on}.ad boş ya da geçersiz (küçük harf, rakam, alt çizgi)")
        else:
            on = f"kaynak '{ad}'"
            if ad in adlar:
                hata.append(f"{on}: ad tekrar ediyor")
            adlar.add(ad)
        yontem = k.get("yontem")
        if yontem not in YONTEMLER:
            hata.append(f"{on}: yontem {YONTEMLER} içinden olmalı (bulunan: {yontem!r})")
        url = k.get("url")
        if _bos_mu(url) or not str(url).startswith("https://"):
            hata.append(f"{on}: url https:// ile başlamalı")
        hedef = k.get("hedef")
        tur = k.get("tur")
        if tur not in TURLER:
            hata.append(f"{on}: tur {TURLER} içinden olmalı")
        if _bos_mu(hedef) or "/" in str(hedef) or "\\" in str(hedef) or str(hedef).startswith("."):
            hata.append(f"{on}: hedef yolsuz bir dosya adı olmalı")
        else:
            if tur in TURLER and not str(hedef).lower().endswith("." + tur):
                hata.append(f"{on}: hedef uzantısı tur ({tur}) ile uyuşmuyor")
            if hedef in hedefler:
                hata.append(f"{on}: hedef dosya adı tekrar ediyor")
            if hedef == "manifest.json":
                hata.append(f"{on}: hedef 'manifest.json' olamaz")
            hedefler.add(hedef)
        mb = k.get("min_boyut_bayt")
        if mb is not None and (isinstance(mb, bool) or not isinstance(mb, int) or mb < 0):
            hata.append(f"{on}: min_boyut_bayt negatif olmayan tamsayı olmalı")

        if yontem == "zip_icinden":
            desen = k.get("zip_uye_deseni")
            if _bos_mu(desen):
                hata.append(f"{on}: zip_uye_deseni gerekli")
            else:
                try:
                    re.compile(desen)
                except re.error as e:
                    hata.append(f"{on}: zip_uye_deseni geçersiz regex ({e})")
        elif yontem == "hdx_ckan":
            if _bos_mu(k.get("kaynak_adi")):
                hata.append(f"{on}: kaynak_adi gerekli")
            y = k.get("yedek_url")
            if y is not None and not str(y).startswith("https://"):
                hata.append(f"{on}: yedek_url https:// ile başlamalı")
        elif yontem == "tcmb_evds":
            if tur != "json":
                hata.append(f"{on}: tcmb_evds için tur json olmalı")
            for alan in ("veri_url", "api_url", "portlet_id", "baslangic", "sayfa_url"):
                if _bos_mu(k.get(alan)):
                    hata.append(f"{on}: {alan} gerekli")
            b = k.get("baslangic")
            if not _bos_mu(b) and not TARIH_BICIMI.match(str(b)):
                hata.append(f"{on}: baslangic gg-aa-yyyy biçiminde olmalı")
            if not isinstance(k.get("siklik"), int) or isinstance(k.get("siklik"), bool):
                hata.append(f"{on}: siklik tamsayı olmalı")
            ms = k.get("min_il_sayisi")
            if ms is not None and (isinstance(ms, bool) or not isinstance(ms, int) or ms < 0):
                hata.append(f"{on}: min_il_sayisi negatif olmayan tamsayı olmalı")
    return hata


# ---------------------------------------------------------------------------
# Dosya özeti ve karşılaştırma (ağ gerektirmeyen saf mantık)
# ---------------------------------------------------------------------------
def sha256_bayt(veri: bytes) -> str:
    return hashlib.sha256(veri).hexdigest()


def sha256_dosya(yol: Path) -> str:
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def ceyrek_anahtari(etiket: str) -> tuple[int, int] | None:
    """'2026-3Ç' (ya da '2026-Q3', '2026-3') -> (2026, 3); çözülemezse None."""
    m = CEYREK_DESENI.match(str(etiket).strip())
    return (int(m.group(1)), int(m.group(2))) if m else None


def tcmb_ozet(veri: dict | bytes | Path) -> dict:
    """TCMB JSON'unun özeti: satır sayısı, son çeyrek, il sayısı (TR hariç, en az bir dolu değerli
    seri) ve son çeyrekte dolu il sayısı."""
    if isinstance(veri, Path):
        veri = veri.read_bytes()
    if isinstance(veri, (bytes, bytearray)):
        veri = json.loads(bytes(veri).decode("utf-8"))
    items = veri.get("items") or []
    seriler: set[str] = set()
    for satir in items:
        seriler.update(k for k in satir if k != "Tarih")
    il_serileri = {s for s in seriler if not s.endswith("_TR")}
    dolu = {s for s in il_serileri if any(sat.get(s) not in (None, "") for sat in items)}
    etiketler = [sat.get("Tarih") for sat in items if sat.get("Tarih")]
    sirali = sorted((e for e in etiketler if ceyrek_anahtari(e)), key=ceyrek_anahtari)
    son = sirali[-1] if sirali else None
    son_dolu = 0
    if son is not None:
        satir = next(s for s in items if s.get("Tarih") == son)
        son_dolu = sum(1 for s in il_serileri if satir.get(s) not in (None, ""))
    return {
        "satir_sayisi": len(items),
        "seri_sayisi": len(seriler),
        "il_sayisi": len(dolu),
        "son_ceyrek": son,
        "son_ceyrekte_dolu_il": son_dolu,
    }


def tcmb_karsilastir(eski: dict, yeni: dict) -> list[str]:
    """Yeni özet eskisinden kötüyse uyarı listesi döndürür (boş = sorun yok).
    Çeyrek geriye gitmesi, il sayısı ya da satır sayısı azalması 'gerileme' sayılır."""
    uyari: list[str] = []
    ek, yk = ceyrek_anahtari(eski.get("son_ceyrek") or ""), ceyrek_anahtari(yeni.get("son_ceyrek") or "")
    if ek and yk and yk < ek:
        uyari.append(f"son çeyrek geriledi: {eski['son_ceyrek']} -> {yeni['son_ceyrek']}")
    if yeni["il_sayisi"] < eski["il_sayisi"]:
        uyari.append(f"il sayısı azaldı: {eski['il_sayisi']} -> {yeni['il_sayisi']}")
    if yeni["satir_sayisi"] < eski["satir_sayisi"]:
        uyari.append(f"çeyrek (satır) sayısı azaldı: {eski['satir_sayisi']} -> {yeni['satir_sayisi']}")
    if yeni["son_ceyrekte_dolu_il"] < eski["son_ceyrekte_dolu_il"] and ek == yk:
        uyari.append(f"aynı çeyrekte dolu il sayısı azaldı: "
                     f"{eski['son_ceyrekte_dolu_il']} -> {yeni['son_ceyrekte_dolu_il']}")
    return uyari


def _sayi_ya_da_metin(v: Any) -> Any:
    if isinstance(v, str):
        try:
            return float(v.replace(",", ""))
        except ValueError:
            return v
    return v


def tcmb_icerik_esit(a: dict, b: dict) -> bool:
    """İki TCMB yanıtı aynı veriyi mi taşıyor? ('items' karşılaştırılır; UNIXTIME gibi yardımcı alanlar
    ve sayıların metin biçimi önemsenmez.) Resmi API ile portlet çıktısını denkleştirmek içindir."""
    ia, ib = a.get("items") or [], b.get("items") or []
    if len(ia) != len(ib):
        return False
    for sa, sb in zip(ia, ib):
        ka = {k for k in sa if k != "UNIXTIME"}
        kb = {k for k in sb if k != "UNIXTIME"}
        if ka != kb:
            return False
        for k in ka:
            va, vb = _sayi_ya_da_metin(sa[k]), _sayi_ya_da_metin(sb[k])
            if va in (None, "") and vb in (None, ""):
                continue
            if isinstance(va, float) and isinstance(vb, float):
                if abs(va - vb) > 1e-9 * max(1.0, abs(va)):
                    return False
            elif va != vb:
                return False
    return True


def tablo_icerik_esit(eski: Path, yeni: Path) -> bool | None:
    """xls/xlsx dosyalarının hücre içeriği aynı mı (bayt farkı yalnızca üstveri olabilir)?
    Okunamazsa None."""
    try:
        import pandas as pd
        a = pd.read_excel(eski, sheet_name=None, header=None)
        b = pd.read_excel(yeni, sheet_name=None, header=None)
    except Exception:
        return None
    if list(a) != list(b):
        return False
    return all(a[s].equals(b[s]) for s in a)


def karsilastir(tur: str, eski: Path | None, yeni: Path) -> dict:
    """Eski ve yeni dosyayı karşılaştırır. Dönen sözlük:
    durum (yeni_dosya | ayni | ayni_icerik | degismis | gerileme), eski/yeni boyut ve sha256,
    TCMB için eski_ozet / yeni_ozet ve uyarilar."""
    s = {
        "yeni_boyut": yeni.stat().st_size,
        "yeni_sha256": sha256_dosya(yeni),
        "eski_boyut": None,
        "eski_sha256": None,
        "uyarilar": [],
    }
    if tur == "json":
        s["yeni_ozet"] = tcmb_ozet(yeni)
    if eski is None or not eski.exists():
        s["durum"] = "yeni_dosya"
        return s
    s["eski_boyut"] = eski.stat().st_size
    s["eski_sha256"] = sha256_dosya(eski)
    if tur == "json":
        s["eski_ozet"] = tcmb_ozet(eski)
        s["uyarilar"] = tcmb_karsilastir(s["eski_ozet"], s["yeni_ozet"])
    if s["eski_sha256"] == s["yeni_sha256"]:
        s["durum"] = "ayni"
    elif s["uyarilar"]:
        s["durum"] = "gerileme"
    elif tur == "json":
        esit = tcmb_icerik_esit(json.loads(eski.read_text(encoding="utf-8")),
                                json.loads(yeni.read_text(encoding="utf-8")))
        s["durum"] = "ayni_icerik" if esit else "degismis"
    else:
        esit = tablo_icerik_esit(eski, yeni)
        s["durum"] = "ayni_icerik" if esit else "degismis"
    return s


# ---------------------------------------------------------------------------
# İçerik doğrulaması (indirilen şey gerçekten beklenen türde mi?)
# ---------------------------------------------------------------------------
def icerik_dogrula(kaynak: dict, veri: bytes) -> list[str]:
    """İndirilen baytların beklenen türde olup olmadığını denetler (HTML hata sayfası vb. yakalanır).
    Hata listesi döndürür; boş = tamam."""
    hata: list[str] = []
    tur = kaynak["tur"]
    asgari = kaynak.get("min_boyut_bayt") or 0
    if len(veri) < max(asgari, 1):
        hata.append(f"boyut çok küçük: {len(veri)} bayt (en az {max(asgari, 1)})")
        return hata
    if tur == "xls":
        if not veri.startswith(bytes.fromhex("D0CF11E0A1B11AE1")):
            hata.append("xls (OLE2) imzası yok; muhtemelen HTML hata sayfası")
    elif tur == "xlsx":
        if not veri.startswith(b"PK"):
            hata.append("xlsx (zip) imzası yok")
        else:
            try:
                with zipfile.ZipFile(io.BytesIO(veri)) as z:
                    if "[Content_Types].xml" not in z.namelist():
                        hata.append("xlsx içinde [Content_Types].xml yok")
            except zipfile.BadZipFile:
                hata.append("xlsx zip olarak açılamadı")
    elif tur == "json":
        try:
            d = json.loads(veri.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            hata.append(f"geçerli JSON değil ({e})")
            return hata
        if not isinstance(d, dict) or not d.get("items"):
            hata.append("JSON'da 'items' yok ya da boş")
        elif kaynak.get("yontem") == "tcmb_evds":
            oz = tcmb_ozet(d)
            esik = kaynak.get("min_il_sayisi") or 0
            if oz["il_sayisi"] < esik:
                hata.append(f"il sayısı {oz['il_sayisi']} < eşik {esik}")
            if oz["son_ceyrek"] is None:
                hata.append("Tarih alanından çeyrek çözülemedi")
    return hata


# ---------------------------------------------------------------------------
# HTTP istemcisi (kibar)
# ---------------------------------------------------------------------------
class IndirmeHatasi(Exception):
    pass


def robots_ayristir(durum: int, icerik_tipi: str | None, metin: str) -> urllib.robotparser.RobotFileParser | None:
    """robots.txt yanıtını kurala çevirir (indir.Istemci ve market.py ortak kullanır). Kural yoksa None (kısıt yok):
    200 dışı durum (404, 4xx, 5xx), boş gövde ya da robots yerine HTML (SPA) dönen siteler. Aksi halde ayrıştırılmış kural."""
    tip = (icerik_tipi or "").lower()
    if durum == 200 and "html" not in tip and (metin or "").strip() and not metin.lstrip().startswith("<"):
        rp = urllib.robotparser.RobotFileParser()
        rp.parse(metin.splitlines())
        return rp
    return None


class Istemci:
    """requests.Session sarmalayıcısı: genel User-Agent, istekler arası bekleme, yeniden deneme,
    robots.txt uyumu. Testlerde 'oturum' sahte nesneyle değiştirilebilir."""

    def __init__(self, genel: dict, oturum=None, uyku=time.sleep, saat=time.monotonic):
        import requests
        self.genel = genel
        self.oturum = oturum or requests.Session()
        self.oturum.headers.update({
            "User-Agent": genel["kullanici_araci"],
            "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.5",
        })
        self._uyku, self._saat = uyku, saat
        self._son_istek = None
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}

    def _bekle(self) -> None:
        if self._son_istek is not None:
            gecen = self._saat() - self._son_istek
            kalan = self.genel["bekleme_sn"] - gecen
            if kalan > 0:
                self._uyku(kalan)
        self._son_istek = self._saat()

    def robots_izin(self, url: str) -> bool:
        if not self.genel.get("robots_uy", True):
            return True
        p = urllib.parse.urlsplit(url)
        kok = f"{p.scheme}://{p.netloc}"
        if kok not in self._robots:
            self._robots[kok] = None
            try:
                self._bekle()
                r = self.oturum.get(kok + "/robots.txt", timeout=self.genel["zaman_asimi_sn"])
                self._robots[kok] = robots_ayristir(
                    r.status_code, r.headers.get("Content-Type"), r.text if r.status_code == 200 else "")
            except Exception:
                self._robots[kok] = None
        rp = self._robots[kok]
        if rp is None:
            return True
        return rp.can_fetch(self.genel["kullanici_araci"], url)

    def istek(self, yontem: str, url: str, **kw):
        """İzinli ise isteği yapar; bağlantı hatası ve 5xx için geri çekilmeli yeniden dener.
        4xx hataları (403, 404 vb.) yeniden denenmez ve aşılmaya çalışılmaz."""
        if not self.robots_izin(url):
            raise IndirmeHatasi(f"robots.txt bu adrese izin vermiyor: {url}")
        son_hata = None
        for deneme in range(1, self.genel["deneme_sayisi"] + 1):
            self._bekle()
            try:
                r = self.oturum.request(yontem, url, timeout=self.genel["zaman_asimi_sn"], **kw)
            except Exception as e:  # bağlantı/zaman aşımı
                son_hata = f"{type(e).__name__}: {e}"
            else:
                if r.status_code < 400:
                    return r
                if r.status_code < 500:
                    raise IndirmeHatasi(f"HTTP {r.status_code} ({url})")
                son_hata = f"HTTP {r.status_code}"
            if deneme < self.genel["deneme_sayisi"]:
                self._uyku(self.genel["geri_cekilme_sn"] * deneme)
        raise IndirmeHatasi(f"{son_hata} ({url}) [{self.genel['deneme_sayisi']} deneme]")


# ---------------------------------------------------------------------------
# İndirme yöntemleri: her biri (hedef baytları, ek üstveri) döndürür
# ---------------------------------------------------------------------------
def _dogrudan(k: dict, ist: Istemci, **_) -> tuple[bytes, dict]:
    r = ist.istek("GET", k["url"])
    return r.content, {"indirilen_url": k["url"]}


def zip_uyesi_sec(adlar: list[str], desen: str) -> str:
    """Zip içinden deseni sağlayan TEK üyeyi seçer (yoksa ya da birden çoksa hata)."""
    rx = re.compile(desen, re.IGNORECASE)
    uygun = [a for a in adlar if rx.search(a) and not a.endswith("/")]
    if len(uygun) != 1:
        raise IndirmeHatasi(f"zip içinde '{desen}' için {len(uygun)} eşleşme var (1 olmalı): {uygun}")
    return uygun[0]


def _zip_icinden(k: dict, ist: Istemci, **_) -> tuple[bytes, dict]:
    r = ist.istek("GET", k["url"])
    try:
        z = zipfile.ZipFile(io.BytesIO(r.content))
    except zipfile.BadZipFile as e:
        raise IndirmeHatasi(f"zip açılamadı: {e}")
    uye = zip_uyesi_sec(z.namelist(), k["zip_uye_deseni"])
    return z.read(uye), {"indirilen_url": k["url"], "arsiv_sha256": sha256_bayt(r.content),
                         "arsiv_boyut": len(r.content), "zip_uyesi": uye}


def hdx_kaynak_url(paket: dict, kaynak_adi: str) -> str:
    """CKAN package_show yanıtından adı kaynak_adi olan kaynağın indirme adresi."""
    for r in (paket.get("result") or {}).get("resources", []):
        if r.get("name") == kaynak_adi and r.get("download_url"):
            return r["download_url"]
    raise IndirmeHatasi(f"HDX paketinde '{kaynak_adi}' kaynağı bulunamadı")


def _hdx(k: dict, ist: Istemci, **_) -> tuple[bytes, dict]:
    adres, not_ = None, {}
    try:
        paket = ist.istek("GET", k["url"]).json()
        adres = hdx_kaynak_url(paket, k["kaynak_adi"])
    except (IndirmeHatasi, ValueError) as e:
        if not k.get("yedek_url"):
            raise
        not_["uyari"] = f"CKAN API kullanılamadı ({e}); yedek_url denendi"
        adres = k["yedek_url"]
    r = ist.istek("GET", adres)
    not_["indirilen_url"] = adres
    return r.content, not_


def evds_seri_kodlari(portlet: dict) -> list[str]:
    """Portlet meta yanıtından EVDS seri kodları (TP_BK_TR -> TP.BK.TR)."""
    ayar = json.loads(portlet["chartSettings"])[0]
    kodlar = [c for c in ayar["codes"].split("#") if c]
    if not kodlar:
        raise IndirmeHatasi("portlet meta yanıtında seri kodu yok")
    return [c.replace("_", ".") for c in kodlar]


def evds_istek_govdesi(seriler: list[str], baslangic: str, bitis: str, siklik: int) -> dict:
    """EVDS 'fe' ucuna gönderilen gövde (rent_req.json/price_req.json ile aynı alanlar)."""
    n = len(seriler)
    return {
        "type": "json",
        "series": "-".join(seriler),
        "aggregationTypes": "-".join(["avg"] * n),
        "formulas": "-".join(["0"] * n),
        "startDate": baslangic,
        "endDate": bitis,
        "frequency": str(siklik),
        "decimalSeperator": ".",
        "decimal": "2",
        "dateFormat": "0",
        "lang": "tr",
        "yon": None,
        "sira": None,
        "ozelFormuller": [],
        "groupSeperator": True,
        "isRaporSayfasi": False,
    }


def ay_basi(bugun: dt.date | None = None) -> str:
    """İçinde bulunulan ayın ilk günü, gg-aa-yyyy (EVDS bitiş tarihi)."""
    b = bugun or dt.date.today()
    return f"01-{b.month:02d}-{b.year}"


def evds_api_normallestir(yanit: dict) -> dict:
    """Resmi EVDS API yanıtını portlet çıktısı biçimine getirir: {'totalCount', 'items'};
    Tarih '2018-1' / '2018-Q1' -> '2018-1Ç', yardımcı alanlar (UNIXTIME) atılır."""
    items = []
    for s in yanit.get("items") or []:
        yeni = {}
        for k, v in s.items():
            if k == "UNIXTIME":
                continue
            if k == "Tarih":
                m = CEYREK_DESENI.match(str(v))
                if m and not str(v).endswith("Ç"):
                    v = f"{m.group(1)}-{m.group(2)}Ç"
            yeni[k] = v
        items.append(yeni)
    return {"totalCount": len(items), "items": items}


def _evds_resmi_api(k: dict, ist: Istemci, seriler: list[str], bitis: str, anahtar: str) -> bytes:
    sorgu = {
        "series": "-".join(seriler), "startDate": k["baslangic"], "endDate": bitis,
        "type": "json", "frequency": str(k["siklik"]),
    }
    # EVDS API sorgusu 'series=A-B&startDate=...' biçimindedir; '-' ve '.' kodlanmaz.
    adres = k["api_url"] + "&".join(f"{a}={b}" for a, b in sorgu.items())
    r = ist.istek("GET", adres, headers={"key": anahtar})
    return json.dumps(evds_api_normallestir(r.json()), ensure_ascii=False).encode("utf-8")


def _tcmb(k: dict, ist: Istemci, ortam: dict | None = None, bugun: dt.date | None = None,
          **_) -> tuple[bytes, dict]:
    ortam = os.environ if ortam is None else ortam
    anahtar = (ortam.get("EVDS_API_KEY") or "").strip()
    bitis = ay_basi(bugun)
    portlet = ist.istek("GET", k["url"], headers={"Accept": "application/json"}).json()
    seriler = evds_seri_kodlari(portlet)
    ek: dict = {"seri_sayisi": len(seriler), "bitis_tarihi": bitis}

    if anahtar:
        try:
            veri = _evds_resmi_api(k, ist, seriler, bitis, anahtar)
            sorun = icerik_dogrula(k, veri)
            if sorun:
                raise IndirmeHatasi("; ".join(sorun))
            ek.update(yol="resmi_api", indirilen_url=k["api_url"])
            return veri, ek
        except Exception as e:  # anahtar geçersiz, ağ vb.: anahtarsız yola düş
            ek["uyari"] = f"resmi API başarısız ({e}); anahtarsız portlet yoluna düşüldü"

    govde = evds_istek_govdesi(seriler, k["baslangic"], bitis, k["siklik"])
    r = ist.istek("POST", k["veri_url"], json=govde, headers={
        "Accept": "application/json",
        "Origin": "https://evds3.tcmb.gov.tr",
        "Referer": k["sayfa_url"],
    })
    ek.update(yol="portlet", indirilen_url=k["veri_url"])
    return r.content, ek


YONTEM_FONKSIYONLARI = {
    "dogrudan": _dogrudan,
    "zip_icinden": _zip_icinden,
    "hdx_ckan": _hdx,
    "tcmb_evds": _tcmb,
}


# ---------------------------------------------------------------------------
# Akış: indir -> karşılaştır -> (isteğe bağlı) uygula
# ---------------------------------------------------------------------------
def simdi() -> dt.datetime:
    return dt.datetime.now().astimezone().replace(microsecond=0)


def manifest_oku(ham: Path) -> dict:
    yol = ham / "manifest.json"
    if yol.exists():
        return json.loads(yol.read_text(encoding="utf-8"))
    return {"kaynaklar": {}}


def uygula_dosya(ham: Path, hedef: str, zaman: dt.datetime) -> Path | None:
    """_yeni/<hedef> dosyasını ham/<hedef> yerine alır; eskiyi _onceki/<tarih>/ altına taşır.
    Taşınan eski dosyanın yeni yolunu döndürür (eski yoksa None)."""
    yeni = ham / "_yeni" / hedef
    eski = ham / hedef
    tasinan = None
    if eski.exists():
        klasor = ham / "_onceki" / zaman.strftime("%Y-%m-%d_%H%M%S")
        klasor.mkdir(parents=True, exist_ok=True)
        tasinan = klasor / hedef
        shutil.move(str(eski), str(tasinan))
    shutil.move(str(yeni), str(eski))
    return tasinan


def kaynak_indir(k: dict, ist: Istemci, ham: Path, **kw) -> dict:
    """Tek kaynağı _yeni/ altına indirir ve doğrular. Sonuç sözlüğü: ad, hedef, url, durum, ..."""
    s: dict = {"ad": k["ad"], "hedef": k["hedef"], "url": k["url"], "tur": k["tur"]}
    try:
        veri, ek = YONTEM_FONKSIYONLARI[k["yontem"]](k, ist, **kw)
        s.update(ek)
        sorun = icerik_dogrula(k, veri)
        if sorun:
            raise IndirmeHatasi("içerik doğrulaması başarısız: " + "; ".join(sorun))
    except IndirmeHatasi as e:
        s.update(durum="hata", hata=str(e))
        return s
    except Exception as e:  # beklenmeyen: tek kaynak diğerlerini durdurmasın
        s.update(durum="hata", hata=f"{type(e).__name__}: {e}")
        return s
    yeni_dizin = ham / "_yeni"
    yeni_dizin.mkdir(parents=True, exist_ok=True)
    yeni = yeni_dizin / k["hedef"]
    yeni.write_bytes(veri)
    s["indirme_zamani"] = simdi().isoformat()
    s.update(karsilastir(k["tur"], ham / k["hedef"], yeni))
    return s


def manifest_girdisi(s: dict, ham: Path) -> dict:
    """Manifest girdisi: sha256 ve boyut data/ham içinde o anda duran dosyaya aittir."""
    yol = ham / s["hedef"]
    g = {
        "hedef": s["hedef"],
        "url": s.get("indirilen_url") or s["url"],
        "kaynak_url": s["url"],
        "indirme_zamani": s.get("indirme_zamani"),
        "sha256": sha256_dosya(yol) if yol.exists() else None,
        "boyut": yol.stat().st_size if yol.exists() else None,
        "durum": s["durum"],
    }
    for alan in ("yol", "arsiv_sha256", "zip_uyesi", "uyari"):
        if s.get(alan):
            g[alan] = s[alan]
    if s["durum"] == "ayni_icerik":
        g["indirilen_sha256"] = s["yeni_sha256"]  # bayt farkı var ama hücre içeriği aynı; eski dosya korundu
    if s["tur"] == "json" and yol.exists():
        g["ozet"] = tcmb_ozet(yol)
    return g


def calistir(cfg: dict, secim: list[str] | None = None, uygula: bool = False, zorla: bool = False,
             ham: Path = HAM_DIZIN, ist: Istemci | None = None, **kw) -> list[dict]:
    hata = config_dogrula(cfg)
    if hata:
        raise ValueError("config geçersiz:\n  " + "\n  ".join(hata))
    kaynaklar = cfg["kaynaklar"]
    if secim:
        bilinmeyen = set(secim) - {k["ad"] for k in kaynaklar}
        if bilinmeyen:
            raise ValueError(f"bilinmeyen kaynak: {sorted(bilinmeyen)}")
        kaynaklar = [k for k in kaynaklar if k["ad"] in secim]
    ist = ist or Istemci(cfg["genel"])
    zaman = simdi()
    sonuclar = [kaynak_indir(k, ist, ham, **kw) for k in kaynaklar]

    for s in sonuclar:
        s["uygulandi"] = False
        if not uygula or s["durum"] in ("hata", "ayni", "ayni_icerik"):
            continue
        if s["durum"] == "gerileme" and not zorla:
            continue
        tasinan = uygula_dosya(ham, s["hedef"], zaman)
        s["uygulandi"] = True
        if tasinan:
            s["onceki_yol"] = str(tasinan)

    manifest_yaz(cfg, sonuclar, ham, uygula, zaman)
    return sonuclar


def manifest_yaz(cfg: dict, sonuclar: list[dict], ham: Path, uygula: bool, zaman: dt.datetime) -> Path:
    if not uygula:
        yol = ham / "_yeni" / "manifest_yeni.json"
        icerik = {"uretim_zamani": zaman.isoformat(), "uygulandi": False,
                  "kaynaklar": {s["ad"]: manifest_girdisi(s, ham / "_yeni") for s in sonuclar
                                if s["durum"] != "hata"}}
    else:
        yol = ham / "manifest.json"
        icerik = manifest_oku(ham)
        icerik.setdefault("kaynaklar", {})
        icerik["uretim_zamani"] = zaman.isoformat()
        for s in sonuclar:
            if s["durum"] == "hata":
                continue
            g = manifest_girdisi(s, ham)
            if s["durum"] == "gerileme" and not s["uygulandi"]:
                g["not"] = "yeni indirme gerileme uyarısı nedeniyle uygulanmadı"
            icerik["kaynaklar"][s["ad"]] = g
        # Hiç manifest girdisi olmayan ama diskte duran kaynaklar: bilinen değerleri yaz
        for k in cfg["kaynaklar"]:
            if k["ad"] not in icerik["kaynaklar"] and (ham / k["hedef"]).exists():
                icerik["kaynaklar"][k["ad"]] = {
                    "hedef": k["hedef"], "url": k["url"], "kaynak_url": k["url"],
                    "indirme_zamani": None, "sha256": sha256_dosya(ham / k["hedef"]),
                    "boyut": (ham / k["hedef"]).stat().st_size, "durum": "indirme_zamani_bilinmiyor",
                }
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(json.dumps(icerik, ensure_ascii=False, indent=2), encoding="utf-8")
    return yol


# ---------------------------------------------------------------------------
# Rapor ve komut satırı
# ---------------------------------------------------------------------------
DURUM_ETIKET = {
    "yeni_dosya": "YENİ DOSYA (eskisi yoktu)",
    "ayni": "AYNI (bayt bayt)",
    "ayni_icerik": "AYNI İÇERİK (bayt farklı, hücreler/veri aynı)",
    "degismis": "DEĞİŞMİŞ (güncel veri farklı)",
    "gerileme": "GERİLEME UYARISI (uygulanmaz; --zorla ile uygulanır)",
    "hata": "HATA",
}


def rapor_metni(sonuclar: list[dict], uygula: bool) -> str:
    sat = []
    for s in sonuclar:
        sat.append(f"- {s['ad']} -> {s['hedef']}: {DURUM_ETIKET.get(s['durum'], s['durum'])}")
        if s["durum"] == "hata":
            sat.append(f"    hata: {s['hata']}")
            continue
        if s.get("yol"):
            sat.append(f"    yol: {s['yol']}")
        if s.get("uyari"):
            sat.append(f"    uyarı: {s['uyari']}")
        sat.append(f"    boyut: eski={s['eski_boyut']} yeni={s['yeni_boyut']}; "
                   f"sha256 eski={(s['eski_sha256'] or '-')[:12]} yeni={s['yeni_sha256'][:12]}")
        if s.get("yeni_ozet"):
            e, y = s.get("eski_ozet"), s["yeni_ozet"]
            if e:
                sat.append(f"    son çeyrek: {e['son_ceyrek']} -> {y['son_ceyrek']}; "
                           f"il sayısı: {e['il_sayisi']} -> {y['il_sayisi']}; "
                           f"çeyrek sayısı: {e['satir_sayisi']} -> {y['satir_sayisi']}")
            else:
                sat.append(f"    son çeyrek: {y['son_ceyrek']}; il sayısı: {y['il_sayisi']}; "
                           f"çeyrek sayısı: {y['satir_sayisi']}")
        for u in s.get("uyarilar", []):
            sat.append(f"    UYARI: {u}")
        if uygula and s.get("uygulandi"):
            sat.append(f"    uygulandı; eski dosya: {s.get('onceki_yol', '(yoktu)')}")
    n = len(sonuclar)
    hata = sum(1 for s in sonuclar if s["durum"] == "hata")
    sat.append("")
    sat.append(f"Özet: {n - hata}/{n} kaynak indi, {hata} hata. "
               + ("Değişenler data/ham içine alındı." if uygula else
                  "--uygula verilmedi: data/ham dosyalarına dokunulmadı (indirilenler data/ham/_yeni/ altında)."))
    return "\n".join(sat)


def ana(argv: list[str] | None = None) -> int:
    for akim in (sys.stdout, sys.stderr):
        if hasattr(akim, "reconfigure"):
            akim.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Ham verileri dışarıdan yeniden çeker (data/ham/_yeni/ altına).")
    ap.add_argument("--config", type=Path, default=CONFIG_YOLU)
    ap.add_argument("--ham", type=Path, default=HAM_DIZIN, help="ham veri dizini")
    ap.add_argument("--kaynak", action="append", help="yalnızca bu kaynak(lar); birden çok kez verilebilir")
    ap.add_argument("--liste", action="store_true", help="kaynakları listele ve çık (ağ yok)")
    ap.add_argument("--uygula", action="store_true",
                    help="farklı olanları data/ham içine al, eskiyi _onceki/<tarih>/ altına taşı, manifest.json yaz")
    ap.add_argument("--zorla", action="store_true", help="gerileme uyarısı olan TCMB dosyalarını da uygula")
    ap.add_argument("--bekleme", type=float, help="istekler arası bekleme (sn); config'i geçersiz kılar")
    a = ap.parse_args(argv)

    cfg = config_yukle(a.config)
    hata = config_dogrula(cfg)
    if hata:
        print("config geçersiz:\n  " + "\n  ".join(hata), file=sys.stderr)
        return 2
    if a.bekleme is not None:
        cfg["genel"]["bekleme_sn"] = a.bekleme
    if a.liste:
        for k in cfg["kaynaklar"]:
            print(f"{k['ad']:28s} {k['yontem']:12s} {k['hedef']:34s} {k['url']}")
        return 0
    try:
        sonuclar = calistir(cfg, a.kaynak, a.uygula, a.zorla, ham=a.ham)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    print(rapor_metni(sonuclar, a.uygula))
    return 1 if any(s["durum"] == "hata" for s in sonuclar) else 0


if __name__ == "__main__":
    sys.exit(ana())
