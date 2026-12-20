"""Isınma verisi: il bazında ısıtma gün-derece (HDD) ve GAZBİR/EPDK doğalgaz hane tüketimi çekimi + temizliği.

Bu modül MODELE DOKUNMAZ; yalnızca ham veriyi indirir, ayrıştırır ve temiz tabloları yazar.

Kullanım (proje kökünden):
    PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.isinma_veri --liste       # ne indirilecek
    PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.isinma_veri               # indir (varsa atla) + temizle + yaz
    PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.isinma_veri --sadece-ham  # ağsız: yalnızca data/ham/isinma/ dosyalarından yeniden üret
    PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.isinma_veri --yenile      # var olan ham dosyaları da yeniden indir

Kaynaklar (config/kaynaklar.yaml, 'isinma' bölümü):
    1. MGM "Isıtma ve Soğutma Gün Dereceleri" yıllık değerlendirme sayfası (https://www.mgm.gov.tr/veridegerlendirme/gun-derece.aspx).
       Her yıl için tüm istasyonların 12 aylık HDD'si. HDD tanımı (MGM sayfasındaki Eurostat yöntemi, günlük hesap):
       Tm <= 15 C ise (18 C - Tm), değilse 0; aylık ve yıllık değerler günlerin toplamıdır (taban 18 C, ısıtma eşiği 15 C).
       İl değeri = il merkezi istasyonunun, son N tam yılın ortalaması.
    2. Çapraz kontrol (hesaba GİRMEZ): MGM "İllerimize Ait Genel İstatistik Verileri" sayfasındaki aylık ortalama sıcaklıktan
       yaklaşık HDD. (MGM 81 ilin hepsini verdiği için ikinci kaynakla il il karıştırma gerekmedi. ERA5/Open-Meteo, NASA POWER ve
       NOAA GSOD, robots.txt dosyaları bu yolları yasakladığı için kullanılmadı.)
    3. GAZBİR aylık sektör raporları (PDF): coğrafi bölge bazında ortalama hane başı konut doğalgaz tüketimi (m3/ay) ve ulusal değer.
    4. EPDK yıllık rapor: il bazında konut tüketimi ve abone sayısı (varsa).
    5. Muğla ilçe nüfusu (data/ham/isinma/ilce_nufus/): yalnızca Muğla ilçe HDD'lerini ağırlıklamak için (istasyon temsil sınaması,
       docs/ISINMA_YONTEMI.md bölüm 10); hesaba girmez.

Çıktılar:
    data/ham/isinma/...                 ham dosyalar (güvenilmeyen veri sayılır; yalnızca ayrıştırılır)
    data/isinma_hdd_il.csv              plaka, il, hdd, kaynak, donem (+ istasyon, yil_sayisi, hdd_1991_2020 vb. ek sütunlar)
    data/isinma_hdd_capraz.csv          gün-derece ile MGM il istatistik (aylık ort. sıcaklık) karşılaştırması (hesaba girmez)
    data/isinma_hdd_il_aylik.csv        il x ay ortalama HDD (mevsim profili)
    data/isinma_gaz_bolge_ozet.csv      bölge: son 12 ay / takvim 2025 toplamı, yaz tabanı, kış ortalaması
    data/isinma_gaz_bolge.csv           bölge x ay hane başı konut tüketimi (m3), ulusal değer ayrı satır
    data/isinma_gaz_bolge_iller.csv     bölge tanımı: hangi iller
    data/isinma_gaz_il.csv              (varsa) il bazında yıllık konut tüketimi, abone sayısı, hane başı m3

Nezaket: genel tarayıcı kimliği, ardışık istekler arası >= bekleme_sn, robots.txt yasaklarına uyum, kişisel veri yok.
Engelle karşılaşılırsa aşılmaya çalışılmaz; hata verilir.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import io
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from . import CONFIG_DIZINI, HAM_DIZINI, KOK, VERI_DIZINI
from .anahtar import ad_anahtari, anahtar, ascii_yap

CONFIG_YOLU = CONFIG_DIZINI / "kaynaklar.yaml"
ISINMA_HAM = HAM_DIZINI / "isinma"
MGM_DIZINI = ISINMA_HAM / "mgm"
GAZBIR_DIZINI = ISINMA_HAM / "gazbir"
EPDK_DIZINI = ISINMA_HAM / "epdk"
MGM_IL_DIZINI = ISINMA_HAM / "mgm_il_istatistik"
BOLGE_DIZINI = ISINMA_HAM / "bolge"
ILCE_NUFUS_DIZINI = ISINMA_HAM / "ilce_nufus"

HDD_IL_CSV = VERI_DIZINI / "isinma_hdd_il.csv"
HDD_CAPRAZ_CSV = VERI_DIZINI / "isinma_hdd_capraz.csv"
GAZ_BOLGE_CSV = VERI_DIZINI / "isinma_gaz_bolge.csv"
GAZ_BOLGE_IL_CSV = VERI_DIZINI / "isinma_gaz_bolge_iller.csv"
GAZ_IL_CSV = VERI_DIZINI / "isinma_gaz_il.csv"
IL_MERKEZ_CSV = VERI_DIZINI / "il_merkez.csv"

AYLAR = ["Oca", "Şub", "Mar", "Nis", "May", "Haz", "Tem", "Ağu", "Eyl", "Eki", "Kas", "Ara"]


class IsinmaVeriHatasi(RuntimeError):
    """Ham veri beklenen biçimde değilse ya da ağ engeli varsa fırlar; sessizce geçilmez."""


# ---------------------------------------------------------------------------------------------
# Config ve ağ
# ---------------------------------------------------------------------------------------------
def config_yukle(yol: Path = CONFIG_YOLU) -> dict:
    with open(yol, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    if "isinma" not in cfg:
        raise IsinmaVeriHatasi("config/kaynaklar.yaml içinde 'isinma' bölümü yok")
    return cfg


class Indirici:
    """Nezaketli GET istemcisi: genel UA, istekler arası bekleme, robots.txt, sınırlı yeniden deneme."""

    def __init__(self, genel: dict, bekleme_sn: float | None = None):
        self.ua = genel["kullanici_araci"]
        self.bekleme = max(1.0, float(bekleme_sn if bekleme_sn is not None else genel.get("bekleme_sn", 2.0)))
        self.zaman_asimi = float(genel.get("zaman_asimi_sn", 90))
        self.deneme = int(genel.get("deneme_sayisi", 3))
        self.geri_cekilme = float(genel.get("geri_cekilme_sn", 5.0))
        self.robots_uy = bool(genel.get("robots_uy", True))
        self._son = 0.0
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        self.sayac = {"ag_istegi": 0, "atlanan_var": 0}

    def _bekle(self):
        gecen = time.monotonic() - self._son
        if gecen < self.bekleme:
            time.sleep(self.bekleme - gecen)

    def _ham_get(self, url: str, kabul: str = "*/*") -> bytes:
        self._bekle()
        self._son = time.monotonic()
        req = urllib.request.Request(url, headers={"User-Agent": self.ua, "Accept": kabul})
        with urllib.request.urlopen(req, timeout=self.zaman_asimi) as r:
            return r.read()

    def robots_izin(self, url: str) -> bool:
        if not self.robots_uy:
            return True
        p = urllib.parse.urlparse(url)
        kok = f"{p.scheme}://{p.netloc}"
        if kok not in self._robots:
            rp = urllib.robotparser.RobotFileParser()
            try:
                veri = self._ham_get(kok + "/robots.txt")
                rp.parse(veri.decode("utf-8", errors="replace").splitlines())
                self._robots[kok] = rp
            except urllib.error.HTTPError as e:
                # robots.txt yoksa (404) kısıt yok sayılır; diğer hatalarda temkinli davranılır
                self._robots[kok] = None if e.code in (404, 410) else rp
                if e.code not in (404, 410):
                    rp.disallow_all = True
            except (urllib.error.URLError, TimeoutError, OSError):
                self._robots[kok] = None
        rp = self._robots[kok]
        return True if rp is None else rp.can_fetch(self.ua, url)

    def al(self, url: str, hedef: Path, yenile: bool = False, kabul: str = "*/*", dogrula=None) -> Path:
        """url'yi hedefe kaydeder; hedef varsa (ve yenile yoksa) indirmez. doğrula(bayt) -> hata metni ya da None."""
        if hedef.exists() and hedef.stat().st_size > 0 and not yenile:
            self.sayac["atlanan_var"] += 1
            return hedef
        if not self.robots_izin(url):
            raise IsinmaVeriHatasi(f"robots.txt bu adrese izin vermiyor: {url}")
        son_hata = None
        for i in range(self.deneme):
            try:
                veri = self._ham_get(url, kabul)
                self.sayac["ag_istegi"] += 1
                if dogrula:
                    hata = dogrula(veri)
                    if hata:
                        raise IsinmaVeriHatasi(f"{url}: {hata}")
                hedef.parent.mkdir(parents=True, exist_ok=True)
                gecici = hedef.with_suffix(hedef.suffix + ".tmp")
                gecici.write_bytes(veri)
                gecici.replace(hedef)
                return hedef
            except urllib.error.HTTPError as e:
                son_hata = f"HTTP {e.code}"
                if not (e.code == 429 or e.code >= 500):
                    break              # 403/404 yeniden denenmez, aşılmaya çalışılmaz
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as e:
                son_hata = f"{type(e).__name__}: {e}"
            if i + 1 < self.deneme:
                time.sleep(self.geri_cekilme * (2 ** i))
        raise IsinmaVeriHatasi(f"indirilemedi: {url} ({son_hata})")


# ---------------------------------------------------------------------------------------------
# 1) MGM gün-derece
# ---------------------------------------------------------------------------------------------
def mgm_yil_ayristir(metin: str) -> pd.DataFrame:
    """MGM 'yıllık değerlendirme' HTML'sinden istasyon x ay tablosu.

    Dönen sütunlar: istasyon, ay (1-12), hdd, t15, cdd, t22 (boş hücre = NaN), yillik_hdd.
    Bir istasyon 4 satırdır: HDD, T<=15 gün sayısı, CDD, T>22 gün sayısı; her satır 12 ay + yıllık.
    """
    tablolar = re.findall(r"<table.*?</table>", metin, flags=re.S)
    if not tablolar:
        raise IsinmaVeriHatasi("MGM sayfasında tablo yok")
    tb = tablolar[0]
    baslik = re.findall(r"<th[^>]*>(.*?)</th>", tb.split("</thead>")[0], flags=re.S)
    baslik = [html.unescape(re.sub(r"<[^>]+>", "", b)).strip() for b in baslik]
    if baslik[:2] != ["Merkez", "G/D"] or baslik[2:14] != AYLAR or baslik[14] != "Yıllık":
        raise IsinmaVeriHatasi(f"MGM tablo başlığı beklenenden farklı: {baslik}")
    govde = tb.split("</thead>", 1)[1]
    satirlar = re.findall(r"<tr>(.*?)</tr>", govde, flags=re.S)
    kayit: list[dict] = []
    ad = None
    sira = 0
    anahtarlar = ["hdd", "t15", "cdd", "t22"]
    gecici: dict[str, list] = {}
    for s in satirlar:
        ilk_td = re.match(r"\s*<td rowspan=\"4\"[^>]*>(.*?)</td>", s, flags=re.S)
        if ilk_td:
            if ad is not None and sira != 4:
                raise IsinmaVeriHatasi(f"MGM istasyonu {ad!r} 4 satır değil")
            ad = html.unescape(re.sub(r"<[^>]+>", "", ilk_td.group(1))).strip()
            sira = 0
            gecici = {}
        if ad is None:
            raise IsinmaVeriHatasi("MGM tablosunda istasyon adı olmadan veri satırı")
        hucreler = re.findall(r"<td class=\"c(?:Hdd|Cdd|Tttt)\"[^>]*>(.*?)</td>", s, flags=re.S)
        if len(hucreler) != 13:
            raise IsinmaVeriHatasi(f"MGM satırı 13 hücre değil ({ad}): {len(hucreler)}")
        degerler = []
        for h in hucreler:
            h = h.strip().replace(",", ".")
            degerler.append(float(h) if h else np.nan)
        gecici[anahtarlar[sira]] = degerler
        sira += 1
        if sira == 4:
            for ay in range(12):
                kayit.append({"istasyon": ad, "ay": ay + 1, "hdd": gecici["hdd"][ay], "t15": gecici["t15"][ay],
                              "cdd": gecici["cdd"][ay], "t22": gecici["t22"][ay], "yillik_hdd": gecici["hdd"][12]})
    if ad is not None and sira != 4:
        raise IsinmaVeriHatasi(f"MGM istasyonu {ad!r} 4 satır değil")
    df = pd.DataFrame(kayit)
    if df.empty:
        raise IsinmaVeriHatasi("MGM tablosundan satır çıkmadı")
    return df


def mgm_indir(cfg: dict, ind: Indirici, yenile: bool = False) -> list[Path]:
    m = cfg["isinma"]["mgm"]
    # Önce robots ve ana sayfa denetimi (örneğin MGM sayfası kalktıysa erken ve açık hata)
    yollar = []
    for yil in range(int(m["ilk_yil"]), int(m["son_yil"]) + 1):
        url = m["yil_url"].format(yil=yil)
        hedef = MGM_DIZINI / f"gunderece_yillik_{yil}.html"

        def dogrula(veri: bytes) -> str | None:
            t = veri.decode("utf-8", errors="replace")
            if "Isıtma ve Soğutma Gün Dereceleri" not in t or "<table" not in t:
                return "MGM gün-derece tablosu içermiyor"
            return None

        yollar.append(ind.al(url, hedef, yenile=yenile, kabul="text/html", dogrula=dogrula))
    return yollar


def mgm_oku(yillar: list[int] | None = None) -> pd.DataFrame:
    """data/ham/isinma/mgm/ içindeki yıllık sayfaları okur: yil, istasyon, ay, hdd, t15, cdd, t22, yillik_hdd."""
    parcalar = []
    for yol in sorted(MGM_DIZINI.glob("gunderece_yillik_*.html")):
        yil = int(re.search(r"(\d{4})", yol.name).group(1))
        if yillar is not None and yil not in yillar:
            continue
        df = mgm_yil_ayristir(yol.read_text(encoding="utf-8", errors="replace"))
        df.insert(0, "yil", yil)
        parcalar.append(df)
    if not parcalar:
        raise IsinmaVeriHatasi(f"{MGM_DIZINI} içinde MGM yıllık sayfası yok; önce indirin")
    return pd.concat(parcalar, ignore_index=True)


# ---------------------------------------------------------------------------------------------
# 2) GAZBİR aylık sektör raporları
# ---------------------------------------------------------------------------------------------
AY_ADLARI = {"OCAK": 1, "SUBAT": 2, "MART": 3, "NISAN": 4, "MAYIS": 5, "HAZIRAN": 6, "TEMMUZ": 7, "AGUSTOS": 8,
             "EYLUL": 9, "EKIM": 10, "KASIM": 11, "ARALIK": 12}


def gazbir_liste_ayristir(metin: str) -> dict[tuple[int, int], str]:
    """GAZBİR 'aylık raporlar' sayfasından (yıl, ay) -> PDF yolu (sayfadaki göreli yol). Aynı ay iki kez varsa ilki."""
    bulunan: dict[tuple[int, int], str] = {}
    for m in re.finditer(r"href=['\"]([^'\"]*uploads/file/([^'\"/]*Sektor[^'\"/]*\.pdf))['\"]", metin, flags=re.I):
        yol, ad = m.group(1), m.group(2)
        a = re.match(r"([^-]+)-(\d{4})-", urllib.parse.unquote(ad))
        if not a:
            continue
        ay = AY_ADLARI.get(ad_anahtari(a.group(1)))
        if ay is None:
            continue
        bulunan.setdefault((int(a.group(2)), ay), "uploads/file/" + ad)
    return bulunan


def _ay_aralik(ilk: str, son: str) -> list[tuple[int, int]]:
    y, a = (int(x) for x in ilk.split("-"))
    y2, a2 = (int(x) for x in son.split("-"))
    sonuc = []
    while (y, a) <= (y2, a2):
        sonuc.append((y, a))
        y, a = (y + 1, 1) if a == 12 else (y, a + 1)
    return sonuc


def gazbir_indir(cfg: dict, ind: Indirici, yenile: bool = False) -> list[Path]:
    g = cfg["isinma"]["gazbir"]
    liste_yolu = GAZBIR_DIZINI / "aylik_raporlar_listesi.html"
    ind.al(g["liste_url"], liste_yolu, yenile=yenile, kabul="text/html")
    liste = gazbir_liste_ayristir(liste_yolu.read_text(encoding="utf-8", errors="replace"))
    yollar = []
    eksik = []
    for (y, a) in _ay_aralik(g["ilk_ay"], g["son_ay"]):
        if (y, a) not in liste:
            eksik.append(f"{y}-{a:02d}")
            continue
        url = g["taban_url"].rstrip("/") + "/" + urllib.parse.quote(liste[(y, a)])
        yollar.append(ind.al(url, GAZBIR_DIZINI / f"{y}-{a:02d}.pdf", yenile=yenile, kabul="application/pdf",
                             dogrula=lambda v: None if v[:5] == b"%PDF-" else "PDF imzası yok"))
    if eksik:
        print(f"UYARI: GAZBİR listesinde olmayan aylar: {eksik}", file=sys.stderr)
    return yollar


BOLGE_ETIKETLERI = {        # PDF'teki ad -> kısa ad
    "Marmara": "Marmara", "Ege": "Ege", "Akdeniz": "Akdeniz", "İç Anadolu": "İç Anadolu", "Karadeniz": "Karadeniz",
    "Doğu Anadolu": "Doğu Anadolu", "Güneydoğu Anadolu": "Güneydoğu Anadolu",
}
_SAYI_TR = r"-?\d{1,3}(?:\.\d{3})*(?:,\d+)?|-?\d+(?:,\d+)?"


def _tr_sayi(s: str) -> float:
    """'1.234,5' -> 1234.5 ; '192,7' -> 192.7 (Türkçe sayı biçimi)."""
    return float(s.replace("−", "-").replace(".", "").replace(",", "."))


def gazbir_rapor_ayristir(yol: Path, yil: int, ay: int) -> dict:
    """Tek bir GAZBİR aylık raporunu ayrıştırır. Dönen sözlük:
    bolge: {bölge: (m3_hane, sicaklik_c)}, ulusal_m3_yayinlanan (tam sayı, metinden), ulusal_sicaklik_c,
    konut_milyon_m3, abone_sayisi, ulusal_m3_hesap (= konut / abone)."""
    import pdfplumber
    with pdfplumber.open(yol) as pdf:
        if len(pdf.pages) < 11:
            raise IsinmaVeriHatasi(f"{yol.name}: beklenenden az sayfa ({len(pdf.pages)})")
        s9, s5, s11 = pdf.pages[8], pdf.pages[4], pdf.pages[10]
        baslik = s9.extract_text() or ""
        if "Ortalama Hane Başı Konut" not in baslik:
            raise IsinmaVeriHatasi(f"{yol.name}: 9. sayfada bölge hane başı tüketim başlığı yok")
        sozcukler = s9.extract_words()
        sag_metin = " ".join((s9.crop((560, 0, s9.width, 420)).extract_text() or "").split())
        t5 = s5.extract_text() or ""
        t11 = s11.extract_text() or ""

    # --- bölge etiketleri: "<Ad> Bölgesi" aynı satırda; altındaki ilk °C ve m³ sözcükleri
    satirlar: dict[int, list[dict]] = {}
    for w in sozcukler:
        satirlar.setdefault(round(w["top"] / 3), []).append(w)
    bolge: dict[str, tuple[float, float]] = {}
    for _, ws in satirlar.items():
        ws = sorted(ws, key=lambda w: w["x0"])
        for i, w in enumerate(ws):
            if w["text"] != "Bölgesi":
                continue
            # soldaki sözcükler bölge adını oluşturur (en uzun eşleşme)
            ad = None
            for n in (3, 2, 1):
                aday = " ".join(x["text"] for x in ws[max(0, i - n):i])
                if aday in BOLGE_ETIKETLERI:
                    ad = BOLGE_ETIKETLERI[aday]
                    break
            if ad is None:
                continue
            x_orta = (ws[i]["x0"] + ws[i]["x1"]) / 2
            top = ws[i]["top"]
            altta = [x for x in sozcukler if x["top"] > top + 1 and abs((x["x0"] + x["x1"]) / 2 - x_orta) < 70]
            sic = sorted((x for x in altta if re.fullmatch(r"-?\d+,\d°C", x["text"])), key=lambda x: x["top"])
            if not sic:
                raise IsinmaVeriHatasi(f"{yol.name}: {ad} için sıcaklık bulunamadı")
            # tüketim: sıcaklığın altındaki ilk "NNN,N" (bazı raporlarda "142,6m³" bitişik yazılmıştır)
            sayi_w = sorted((x for x in altta if re.fullmatch(r"\d+,\d(?:m³)?", x["text"]) and x["top"] > sic[0]["top"]),
                            key=lambda x: x["top"])
            if not sayi_w:
                raise IsinmaVeriHatasi(f"{yol.name}: {ad} tüketim sayısı bulunamadı")
            sayi_w[0] = dict(sayi_w[0], text=sayi_w[0]["text"].replace("m³", ""))
            bolge[ad] = (_tr_sayi(sayi_w[0]["text"]), _tr_sayi(sic[0]["text"].replace("°C", "")))
    if set(bolge) != set(BOLGE_ETIKETLERI.values()):
        raise IsinmaVeriHatasi(f"{yol.name}: 7 bölge okunamadı, bulunan: {sorted(bolge)}")

    # --- ulusal değer (metinden): "...ise ortalama hane başı tüketim 16 m3 olmuştur"
    m = re.search(r"ortalama hane başı tüketim (\d+) m3 olmuştur", sag_metin)
    ulusal = float(m.group(1)) if m else np.nan
    m = re.search(r"gerçekleşerek (-?\d+(?:,\d)?)°C olmuştur", sag_metin)
    ulusal_sic = _tr_sayi(m.group(1)) if m else np.nan
    # Çapraz doğrulama: metin üç bölgenin değerini ayrıca yazar (harita okumasıyla aynı olmalı)
    m = re.search(r"Marmara Bölgesi.nde ortalama hane başı tüketim (\d+(?:,\d)?) m3, Doğu Anadolu Bölgesi.nde "
                  r"(\d+(?:,\d)?) m3, İç Anadolu Bölgesi.nde (\d+(?:,\d)?) m3", sag_metin)
    if m:
        for ad, g in zip(("Marmara", "Doğu Anadolu", "İç Anadolu"), m.groups()):
            if abs(_tr_sayi(g) - bolge[ad][0]) > 0.051:
                raise IsinmaVeriHatasi(f"{yol.name}: {ad} haritadan {bolge[ad][0]} ama metinde {g}")

    # --- konut tüketimi (milyon m3) ve abone sayısı (sayfa 5 ve 11)
    m = re.search(rf"(\d[\d.]*) milyon m3 {yil}\s+(\d[\d.]*) milyon m3 {yil}", t5)
    konut = _tr_sayi(m.group(1)) if m else np.nan
    m = re.search(r"\b(\d{2}\.\d{3}\.\d{3})\b", t11)
    abone = _tr_sayi(m.group(1)) if m else np.nan
    return {"yil": yil, "ay": ay, "bolge": bolge, "ulusal_m3_yayinlanan": ulusal, "ulusal_sicaklik_c": ulusal_sic,
            "konut_milyon_m3": konut, "abone_sayisi": abone,
            "ulusal_m3_hesap": (konut * 1e6 / abone) if (konut == konut and abone == abone) else np.nan}


def gazbir_oku() -> pd.DataFrame:
    """data/ham/isinma/gazbir/YYYY-MM.pdf dosyalarını okur; uzun biçimli tablo (bölge x ay + ULUSAL satırı) döndürür.
    Sütunlar: yil, ay, bolge, hane_m3, sicaklik_c, ulusal_m3_yayinlanan, ulusal_m3_hesap, konut_milyon_m3, abone_sayisi, kaynak."""
    satirlar = []
    dosyalar = sorted(GAZBIR_DIZINI.glob("20??-??.pdf"))
    if not dosyalar:
        raise IsinmaVeriHatasi(f"{GAZBIR_DIZINI} içinde GAZBİR raporu yok; önce indirin")
    for d in dosyalar:
        yil, ay = int(d.stem[:4]), int(d.stem[5:7])
        r = gazbir_rapor_ayristir(d, yil, ay)
        for ad, (m3, sic) in r["bolge"].items():
            satirlar.append({"yil": yil, "ay": ay, "bolge": ad, "hane_m3": m3, "sicaklik_c": sic})
        satirlar.append({"yil": yil, "ay": ay, "bolge": "ULUSAL", "hane_m3": r["ulusal_m3_hesap"],
                         "sicaklik_c": r["ulusal_sicaklik_c"]})
        for s in satirlar[-8:]:
            s.update({"ulusal_m3_yayinlanan": r["ulusal_m3_yayinlanan"], "ulusal_m3_hesap": r["ulusal_m3_hesap"],
                      "konut_milyon_m3": r["konut_milyon_m3"], "abone_sayisi": r["abone_sayisi"],
                      "kaynak": f"GAZBİR {yil}-{ay:02d} Sektör Raporu s.9 (bölge), s.5 (konut), s.11 (abone)"})
    return pd.DataFrame(satirlar)


# ---------------------------------------------------------------------------------------------
# 2b) Coğrafi bölge tanımı (hangi il hangi bölge): statoids.com (TÜİK sayım bölgeleri), açık ve statik sayfa
# ---------------------------------------------------------------------------------------------
BOLGE_INGILIZCE = {
    "Aegean Region": "Ege", "Black Sea Region": "Karadeniz", "Central Anatolian Region": "İç Anadolu",
    "Eastern Anatolian Region": "Doğu Anadolu", "Mediterranean Region": "Akdeniz", "Marmara Region": "Marmara",
    "Southeastern Anatolian Region": "Güneydoğu Anadolu",
}


def bolge_il_ayristir(metin: str) -> pd.DataFrame:
    """statoids.com/utr.html -> plaka, bolge. (Sayfadaki 'Reg' sütunu: sayım bölgesi kodu; anahtar tablo sayfa içindedir.)
    Sayfa ISO-8859-1 gibi okunur; yalnızca ASCII alanlar (plaka, bölge kodu, İngilizce bölge adı) kullanılır."""
    kod_ad = {}
    for m in re.finditer(r"<tr[^>]*>\s*<td>(?:<code>)?([A-Z]{2})(?:</code>)?</td>\s*<td>[^<]*</td>\s*<td>([^<]*Region)</td>", metin):
        kod_ad[m.group(1)] = BOLGE_INGILIZCE.get(m.group(2).strip())
    if len(kod_ad) != 7 or None in kod_ad.values():
        raise IsinmaVeriHatasi(f"statoids bölge anahtarı okunamadı: {kod_ad}")
    satirlar = []
    for m in re.finditer(r"<tr class=\"[eo]\">(.*?)</tr>", metin, flags=re.S):
        td = re.findall(r"<td[^>]*>(.*?)</td>", m.group(1), flags=re.S)
        if len(td) != 10:
            continue
        plaka = re.sub(r"<[^>]+>", "", td[2]).strip()
        kod = re.sub(r"<[^>]+>", "", td[9]).strip()
        if plaka.isdigit() and kod in kod_ad:
            satirlar.append({"plaka": int(plaka), "bolge": kod_ad[kod]})
    df = pd.DataFrame(satirlar).drop_duplicates("plaka")
    if sorted(df["plaka"]) != list(range(1, 82)):
        raise IsinmaVeriHatasi(f"statoids: 81 il okunamadı (bulunan {len(df)})")
    return df.sort_values("plaka").reset_index(drop=True)


def bolge_indir(cfg: dict, ind: Indirici, yenile: bool = False) -> Path:
    b = cfg["isinma"]["bolge_tanimi"]
    return ind.al(b["url"], BOLGE_DIZINI / "statoids_utr.html", yenile=yenile, kabul="text/html",
                  dogrula=lambda v: None if b"Provinces of Turkey" in v else "beklenen sayfa değil")


def bolge_il_oku() -> pd.DataFrame:
    yol = BOLGE_DIZINI / "statoids_utr.html"
    if not yol.exists():
        raise IsinmaVeriHatasi(f"{yol} yok; önce indirin")
    df = bolge_il_ayristir(yol.read_bytes().decode("latin-1"))
    a = anahtar()[["plaka", "il"]]
    df = a.merge(df, on="plaka", how="left")
    df["kaynak"] = "statoids.com/utr.html (TÜİK sayım coğrafi bölgeleri)"
    return df


# ---------------------------------------------------------------------------------------------
# 3) EPDK yıllık rapor eki: il bazında konut tüketimi ve abone sayısı
# ---------------------------------------------------------------------------------------------
def epdk_indir(cfg: dict, ind: Indirici, yenile: bool = False) -> Path:
    e = cfg["isinma"]["epdk"]
    liste = EPDK_DIZINI / "yillik_sektor_raporlari_listesi.html"
    ind.al(e["liste_url"], liste, yenile=yenile, kabul="text/html")
    t = liste.read_text(encoding="utf-8", errors="replace")
    adaylar = []
    for m in re.finditer(r'href="(/Detay/DownloadDocument\?id=[^"]*)"[^>]*title="([^"]*)"', t):
        b = html.unescape(m.group(2)).strip()
        mm = re.fullmatch(r"(\d{4}) Yılı Doğal Gaz Piyasası Gelişim Raporu Ek", b)
        if mm:
            adaylar.append((int(mm.group(1)), m.group(1)))
    if not adaylar:
        raise IsinmaVeriHatasi("EPDK listesinde 'Doğal Gaz Piyasası Gelişim Raporu Ek' (Excel) bulunamadı")
    yil, yol = max(adaylar)
    kimlik = urllib.parse.parse_qs(urllib.parse.urlparse(yol).query.replace("+", "%2B"))["id"][0]
    url = "https://www.epdk.gov.tr/Detay/DownloadDocument?id=" + urllib.parse.quote(kimlik, safe="")
    return ind.al(url, EPDK_DIZINI / f"gelisim_raporu_ek_{yil}.xlsx", yenile=yenile,
                  dogrula=lambda v: None if v[:2] == b"PK" else "xlsx imzası yok")


def epdk_il_oku(yol: Path | None = None) -> pd.DataFrame:
    """EPDK Gelişim Raporu Eki: Tablo 8 (il abone sayısı, yıl sonu) + Tablo 13 (il bazında konut satışı, Sm3).
    Dönen sütunlar: plaka, il, yil, konut_sm3, abone_sayisi, hane_basi_m3_yil, hane_basi_m3_ay, konut_sm3_sirket_toplami."""
    import openpyxl
    if yol is None:
        adaylar = sorted(EPDK_DIZINI.glob("gelisim_raporu_ek_*.xlsx"))
        if not adaylar:
            raise IsinmaVeriHatasi(f"{EPDK_DIZINI} içinde EPDK eki yok; önce indirin")
        yol = adaylar[-1]
    yil = int(re.search(r"(\d{4})", yol.name).group(1))
    wb = openpyxl.load_workbook(yol, read_only=True, data_only=True)
    a = anahtar()
    sozluk = {ad_anahtari(x): int(p) for x, p in zip(a["il"], a["plaka"])}

    # Tablo 8: il satırı = il adı; ardından şirket satırları
    abone: dict[int, int] = {}
    for r in wb["Tablo 8"].iter_rows(values_only=True):
        if r and isinstance(r[0], str) and ad_anahtari(r[0]) in sozluk and isinstance(r[1], (int, float)):
            abone[sozluk[ad_anahtari(r[0])]] = int(r[1])
    # Tablo 13: blok başlığı = il adı + 'Lisans Tipi'; 'TOPLAM' satırı yoksa şirket satırları toplanır
    satirlar = list(wb["Tablo 13"].iter_rows(values_only=True))
    konut: dict[int, float] = {}
    konut_sirket: dict[int, float] = {}
    mevcut = None
    kol = None
    for r in satirlar:
        if r and r[1] == "Lisans Tipi":
            mevcut = sozluk.get(ad_anahtari(r[0] or ""))
            kol = list(r).index("Konutlar")
            if mevcut is not None:
                konut_sirket[mevcut] = 0.0
            continue
        if mevcut is None or r is None or len(r) <= kol:
            continue
        v = r[kol]
        if r[1] == "TOPLAM":
            konut[mevcut] = float(v or 0.0)
        elif isinstance(v, (int, float)):
            konut_sirket[mevcut] += float(v)
    for p, v in konut_sirket.items():
        konut.setdefault(p, v)
    eksik = sorted(set(range(1, 82)) - set(abone)) + sorted(set(range(1, 82)) - set(konut))
    if eksik:
        raise IsinmaVeriHatasi(f"EPDK ekinde eksik il (plaka): {sorted(set(eksik))}")
    satir = []
    for p in range(1, 82):
        ab = abone[p]
        k = konut[p]
        satir.append({"plaka": p, "il": a.loc[a["plaka"] == p, "il"].iloc[0], "yil": yil, "konut_sm3": k,
                      "abone_sayisi": ab, "hane_basi_m3_yil": k / ab if ab else np.nan,
                      "hane_basi_m3_ay": k / ab / 12 if ab else np.nan,
                      "konut_sm3_sirket_toplami": konut_sirket[p],
                      "kaynak": f"EPDK {yil} Doğal Gaz Piyasası Gelişim Raporu Eki, Tablo 13 (konut) ve Tablo 8 (yıl sonu abone)"})
    return pd.DataFrame(satir)


# ---------------------------------------------------------------------------------------------
# 1b) Çapraz kontrol: MGM "İllerimize Ait Genel İstatistik Verileri" (il merkezi, aylık ortalama sıcaklık)
#     Bu, gün-derece tablosundan AYRI bir MGM ürünüdür (uzun dönem aylık ortalama sıcaklık). Aylık ortalamadan
#     yaklaşık HDD: toplam(gün_ay x (18 - T_ay)), yalnızca T_ay <= 15 olan aylar. Aylık ortalama, günlük dalgalanmayı görmediği için HDD'yi
#     olduğundan DÜŞÜK verir; bu yüzden yalnızca sıralama ve oran kontrolü içindir, hesaba girmez.
#     (Open-Meteo/ERA5, NASA POWER ve NOAA GSOD alan adlarının robots.txt dosyaları bu yolları yasakladığı için kullanılmadı.)
# ---------------------------------------------------------------------------------------------
GUN_SAYISI_AY = [31, 28.25, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]


def il_istatistik_sorgu_adi(il: str, ascii_ad: str, cfg: dict) -> str:
    """MGM il istatistik sayfasının 'm' parametresi: ASCII büyük harf il adı; istisnalar config'te (Mersin -> ICEL)."""
    return (cfg["isinma"]["mgm_il_istatistik"].get("sorgu_adi_istisnalari") or {}).get(il) or ascii_ad.upper()


def il_istatistik_indir(cfg: dict, ind: Indirici, yenile: bool = False) -> list[Path]:
    k = cfg["isinma"]["mgm_il_istatistik"]
    yollar = []
    for _, r in anahtar().iterrows():
        q = urllib.parse.urlencode({"k": "A", "m": il_istatistik_sorgu_adi(r["il"], r["ascii_ad"], cfg)})
        yollar.append(ind.al(k["url"] + "?" + q, MGM_IL_DIZINI / f"il_istatistik_{int(r['plaka']):02d}.html", yenile=yenile,
                             kabul="text/html",
                             dogrula=lambda v: None if b'id="d01"' in v and b'id="d12"' in v else "aylık sıcaklık tablosu yok"))
    return yollar


def il_istatistik_ayristir(metin: str) -> dict:
    """Dönen: il_basligi, periyot (ör. '1927 - 2025'), sicaklik_c (12 aylık ortalama sıcaklık listesi)."""
    bas = re.search(r'<th style="width:22%">(.*?)</th>', metin)
    per = re.search(r"Ölçüm Periyodu \(\s*(\d{4})\s*-\s*(\d{4})\s*\)", metin)
    sic = [re.search(rf'id="d{ay:02d}">\s*(-?[\d,]+)\s*<', metin) for ay in range(1, 13)]
    if not bas or not per or not all(sic):
        raise IsinmaVeriHatasi("MGM il istatistik sayfası beklenen biçimde değil")
    return {"il_basligi": html.unescape(bas.group(1)).strip(), "periyot": f"{per.group(1)} - {per.group(2)}",
            "sicaklik_c": [_tr_sayi(x.group(1)) for x in sic]}


def yaklasik_hdd(sicaklik_c: list[float], taban: float = 18.0, esik: float = 15.0) -> float:
    """Aylık ortalama sıcaklıktan yaklaşık HDD: ay ortalaması esik ve altındaysa gün_sayısı x (taban - T_ay)."""
    return float(sum(g * (taban - t) for g, t in zip(GUN_SAYISI_AY, sicaklik_c) if t <= esik))


def hdd_capraz_tablosu(cfg: dict, hdd_il: pd.DataFrame) -> pd.DataFrame:
    """MGM gün-derece (il merkezi istasyonu, pencere ortalaması) ile aynı ilin uzun dönem aylık ortalama sıcaklığından
    yaklaşık HDD'nin karşılaştırması; hesaba girmez."""
    m = cfg["isinma"]["mgm"]
    taban, esik = float(m["hdd_taban_c"]), float(m["hdd_gun_esigi_c"])
    satir = []
    for _, r in hdd_il.iterrows():
        yol = MGM_IL_DIZINI / f"il_istatistik_{int(r['plaka']):02d}.html"
        if not yol.exists():
            raise IsinmaVeriHatasi(f"{yol} yok")
        d = il_istatistik_ayristir(yol.read_text(encoding="utf-8", errors="replace"))
        beklenen = il_istatistik_sorgu_adi(r["il"], ascii_yap(r["il"]), cfg)
        if ad_anahtari(d["il_basligi"]) != ad_anahtari(beklenen):
            raise IsinmaVeriHatasi(f"{yol.name}: sayfa başlığı {d['il_basligi']!r}, beklenen {beklenen!r}")
        satir.append({"plaka": r["plaka"], "il": r["il"], "hdd_gun_derece": r["hdd"],
                      "hdd_aylik_ortalamadan": round(yaklasik_hdd(d["sicaklik_c"], taban, esik), 1),
                      "yillik_ort_sicaklik_c": round(float(np.mean(d["sicaklik_c"])), 2), "periyot": d["periyot"]})
    t = pd.DataFrame(satir)
    t["oran_yaklasik_gunderece"] = (t["hdd_aylik_ortalamadan"] / t["hdd_gun_derece"]).round(3)
    t["kaynak"] = "MGM il istatistik (aylık ort. sıcaklık) ile gün-derece karşılaştırması; hesaba girmez"
    return t


# ---------------------------------------------------------------------------------------------
# Temiz tablolar
# ---------------------------------------------------------------------------------------------
def istasyon_sec(istasyonlar, cfg: dict) -> pd.DataFrame:
    """Her il için il merkezi istasyonunu seçer: ad eşit (ad_anahtari) ya da config istisnası. Bulunamazsa hata."""
    m = cfg["isinma"]["mgm"]
    ist = {ad_anahtari(s): s for s in istasyonlar}
    istisna = m.get("istasyon_istisnalari") or {}
    satir = []
    yok = []
    for _, r in anahtar().iterrows():
        s = istisna.get(r["il"]) or ist.get(ad_anahtari(r["il"]))
        if s is None or s not in set(istasyonlar):
            yok.append(r["il"])
            continue
        satir.append({"plaka": int(r["plaka"]), "il": r["il"], "istasyon": s})
    if yok:
        raise IsinmaVeriHatasi(f"MGM tablosunda il merkezi istasyonu bulunamayan iller: {yok}")
    return pd.DataFrame(satir)


def mgm_tam_yillar(df: pd.DataFrame) -> pd.DataFrame:
    """istasyon x yıl; yalnızca 12 ayı da gözlenmiş yıllar. 'Gözlenmiş' = o ayın HDD, T<=15, CDD, T>22 hücrelerinden
    en az biri dolu. (Dört hücrenin de boş olması eksik veri sayılır; sıcak istasyonlarda yaz HDD'si zaten boştur.)
    Sütunlar: istasyon, yil, hdd (12 ayın toplamı); yıllık sütunla toplamın eşit olduğu denetlenir."""
    d = df.copy()
    d["gozlem"] = d[["hdd", "t15", "cdd", "t22"]].notna().any(axis=1)
    g = d.groupby(["istasyon", "yil"]).agg(ay_sayisi=("gozlem", "sum"), hdd=("hdd", lambda s: s.fillna(0).sum()),
                                           yillik=("yillik_hdd", "first")).reset_index()
    g = g[g["ay_sayisi"] == 12].copy()
    sapma = (g["hdd"] - g["yillik"].fillna(0)).abs()
    if (sapma > 1.0).any():
        raise IsinmaVeriHatasi(f"MGM aylık toplam ile yıllık HDD uyuşmuyor: {g[sapma > 1.0].head().to_dict('records')}")
    return g[["istasyon", "yil", "hdd"]]


def hdd_il_tablosu(cfg: dict, mgm: pd.DataFrame | None = None) -> pd.DataFrame:
    """data/isinma_hdd_il.csv: plaka, il, hdd, kaynak, donem + istasyon, yil_sayisi, hdd_1991_2020, yil_sayisi_1991_2020."""
    m = cfg["isinma"]["mgm"]
    mgm = mgm_oku() if mgm is None else mgm
    sec = istasyon_sec(mgm["istasyon"].unique(), cfg)
    tam = mgm_tam_yillar(mgm)
    son = int(m["son_yil"])
    ilk = son - int(m["ortalama_yil_sayisi"]) + 1
    min_yil = int(m["min_tam_yil"])
    satir = []
    for _, r in sec.iterrows():
        x = tam[tam["istasyon"] == r["istasyon"]]
        pen = x[(x["yil"] >= ilk) & (x["yil"] <= son)]
        nor = x[(x["yil"] >= 1991) & (x["yil"] <= 2020)]
        if len(pen) < min_yil:
            raise IsinmaVeriHatasi(f"{r['il']} ({r['istasyon']}): {ilk}-{son} arasında yalnızca {len(pen)} tam yıl (en az {min_yil})")
        satir.append({
            "plaka": r["plaka"], "il": r["il"], "hdd": round(float(pen["hdd"].mean()), 1),
            "kaynak": f"MGM gün-derece (HDD = {m['hdd_taban_c']} C - Tm, Tm <= {m['hdd_gun_esigi_c']} C günlerde), il merkezi istasyonu, yıllık değerlendirme",
            "donem": f"{ilk}-{son} ortalaması ({len(pen)} tam yıl)", "istasyon": r["istasyon"], "yil_sayisi": len(pen),
            "hdd_1991_2020": round(float(nor["hdd"].mean()), 1) if len(nor) >= 20 else np.nan,
            "yil_sayisi_1991_2020": len(nor)})
    return pd.DataFrame(satir).sort_values("plaka").reset_index(drop=True)


def gaz_ozet_tablosu(gaz: pd.DataFrame) -> pd.DataFrame:
    """Bölge (ve ULUSAL) için: son 12 tam ay ve takvim yılı 2025 toplamı, aylık ortalama, yaz tabanı (Tem-Ağu ortalaması),
    Haz-Eyl ortalaması, Ara-Şub ortalaması. Eksik ay varsa o dönem yazılmaz (hata verir)."""
    aylar = sorted({(int(y), int(a)) for y, a in zip(gaz["yil"], gaz["ay"])})
    son = aylar[-1]
    y, a = son
    son12 = []
    for _ in range(12):
        son12.append((y, a))
        y, a = (y - 1, 12) if a == 1 else (y, a - 1)
    son12 = sorted(son12)
    donemler = {f"son12ay_{son12[0][0]}-{son12[0][1]:02d}_{son12[-1][0]}-{son12[-1][1]:02d}": son12}
    if all((2025, k) in aylar for k in range(1, 13)):
        donemler["takvim_2025"] = [(2025, k) for k in range(1, 13)]
    satir = []
    for ad, liste in donemler.items():
        if not all(x in aylar for x in liste):
            raise IsinmaVeriHatasi(f"{ad}: GAZBİR raporlarında eksik ay var")
        for b, g in gaz.groupby("bolge"):
            s = g.set_index(["yil", "ay"])["hane_m3"]
            d = s.loc[liste]
            tem_agu = [s.loc[(yy, mm)] for (yy, mm) in liste if mm in (7, 8)]
            haz_eyl = [s.loc[(yy, mm)] for (yy, mm) in liste if mm in (6, 7, 8, 9)]
            ara_sub = [s.loc[(yy, mm)] for (yy, mm) in liste if mm in (12, 1, 2)]
            satir.append({"bolge": b, "donem": ad, "ay_sayisi": len(liste), "yillik_m3": round(float(d.sum()), 1),
                          "ay_ortalama_m3": round(float(d.mean()), 2),
                          "yaz_taban_tem_agu_m3_ay": round(float(np.mean(tem_agu)), 2),
                          "yaz_haz_eyl_m3_ay": round(float(np.mean(haz_eyl)), 2),
                          "kis_ara_sub_m3_ay": round(float(np.mean(ara_sub)), 2),
                          "kaynak": "GAZBİR aylık sektör raporları (EPDK verisi); ULUSAL = konut milyon m3 / abone sayısı"})
    return pd.DataFrame(satir)


def hdd_aylik_tablosu(cfg: dict, hdd_il: pd.DataFrame, mgm: pd.DataFrame | None = None) -> pd.DataFrame:
    """plaka, il, ay, hdd_ort: pencere yıllarının (tam yıllar) aylık HDD ortalaması; mevsim profili için."""
    m = cfg["isinma"]["mgm"]
    mgm = mgm_oku() if mgm is None else mgm
    tam = mgm_tam_yillar(mgm)
    son = int(m["son_yil"])
    ilk = son - int(m["ortalama_yil_sayisi"]) + 1
    satir = []
    for _, r in hdd_il.iterrows():
        yillar = tam[(tam["istasyon"] == r["istasyon"]) & (tam["yil"].between(ilk, son))]["yil"]
        x = mgm[(mgm["istasyon"] == r["istasyon"]) & (mgm["yil"].isin(yillar))]
        ort = x.groupby("ay")["hdd"].apply(lambda s: s.fillna(0).mean())
        for ay, v in ort.items():
            satir.append({"plaka": r["plaka"], "il": r["il"], "ay": int(ay), "hdd_ort": round(float(v), 1)})
    return pd.DataFrame(satir)


# ---------------------------------------------------------------------------------------------
# 6) Muğla istasyon temsil sınaması: ilçe nüfusu (yalnızca ağırlık) ve ilçe istasyonu HDD'si
# ---------------------------------------------------------------------------------------------
def ilce_nufus_indir(cfg: dict, ind: Indirici, yenile: bool = False) -> Path:
    k = cfg["isinma"]["ilce_nufus"]
    hedef = KOK / k["hedef"]

    def dogrula(veri: bytes) -> str | None:
        try:
            d = json.loads(veri.decode("utf-8"))
            return None if d.get("features") and "values" in d["features"][0]["properties"] else "ilçe nüfus özelliği yok"
        except (ValueError, UnicodeDecodeError, AttributeError):
            return "geçerli geojson değil"

    return ind.al(k["url"], hedef, yenile=yenile, kabul="application/json", dogrula=dogrula)


def ilce_nufus_oku(cfg: dict, il: str = "Muğla", yil: int | None = None, yol: Path | None = None) -> pd.DataFrame:
    """İlçe nüfusu (ADNKS, ikincil derleme): il, ilce, nufus, yil. `values` listesi ilk_yil..son_yil sırasındadır; uzunluğu
    bu aralıkla uyuşmuyorsa hata verilir (sütun anlamı belirsiz kalmasın)."""
    k = cfg["isinma"]["ilce_nufus"]
    yol = Path(yol) if yol else KOK / k["hedef"]
    if not yol.exists():
        raise IsinmaVeriHatasi(f"{yol} yok; önce `python -m gecim81.isinma_veri` ile indirin")
    ilk, son = int(k["ilk_yil"]), int(k["son_yil"])
    yil = son if yil is None else int(yil)
    if not ilk <= yil <= son:
        raise IsinmaVeriHatasi(f"yıl {yil}, {ilk}-{son} dışında")
    satir = []
    for f in json.loads(yol.read_text(encoding="utf-8"))["features"]:
        p = f["properties"]
        if len(p["values"]) != son - ilk + 1:
            raise IsinmaVeriHatasi(f"{p.get('name')}: {len(p['values'])} değer, beklenen {son - ilk + 1}")
        if ad_anahtari(p["provinceName"]) == ad_anahtari(il):
            satir.append({"il": il, "ilce": p["name"], "nufus": float(p["values"][yil - ilk]), "yil": yil})
    if not satir:
        raise IsinmaVeriHatasi(f"ilçe nüfus dosyasında {il} yok")
    return pd.DataFrame(satir)


def istasyon_hdd_ortalama(mgm: pd.DataFrame, cfg: dict) -> pd.DataFrame:
    """İstasyon başına HDD penceresi ortalaması (hdd_il_tablosu ile aynı kural: son N tam yıl, en az min_tam_yil tam yıl).
    Sütunlar: istasyon, hdd, yil_sayisi; tam yılı yetersiz istasyon yer almaz."""
    m = cfg["isinma"]["mgm"]
    son = int(m["son_yil"])
    ilk = son - int(m["ortalama_yil_sayisi"]) + 1
    tam = mgm_tam_yillar(mgm)
    x = tam[(tam["yil"] >= ilk) & (tam["yil"] <= son)]
    g = x.groupby("istasyon").agg(hdd=("hdd", "mean"), yil_sayisi=("yil", "count")).reset_index()
    return g[g["yil_sayisi"] >= int(m["min_tam_yil"])].reset_index(drop=True)


def mugla_ilce_hdd_tablosu(cfg: dict, mgm: pd.DataFrame | None = None, nufus: pd.DataFrame | None = None) -> pd.DataFrame:
    """Muğla ilçeleri: ilce, nufus, istasyon, hdd, yil_sayisi (istasyonu olmayan ilçe için istasyon/hdd NaN)."""
    mgm = mgm_oku() if mgm is None else mgm
    nufus = ilce_nufus_oku(cfg) if nufus is None else nufus
    harita = cfg["isinma"]["mugla_ilce_istasyon"]
    ist = istasyon_hdd_ortalama(mgm, cfg).set_index("istasyon")
    satir = []
    for r in nufus.itertuples():
        s = harita.get(r.ilce)
        if s is not None and s not in ist.index:
            raise IsinmaVeriHatasi(f"{r.ilce}: istasyon {s!r} MGM tablosunda yok ya da tam yılı yetersiz")
        satir.append({"ilce": r.ilce, "nufus": r.nufus, "istasyon": s,
                      "hdd": float(ist.loc[s, "hdd"]) if s else np.nan,
                      "yil_sayisi": int(ist.loc[s, "yil_sayisi"]) if s else 0})
    fazla = set(harita) - set(nufus["ilce"])
    if fazla:
        raise IsinmaVeriHatasi(f"config'teki ilçe nüfus dosyasında yok: {sorted(fazla)}")
    return pd.DataFrame(satir)


def tablolari_yaz(cfg: dict, capraz: bool = True) -> dict[str, pd.DataFrame]:
    """Ham dosyalardan (ağsız) bütün temiz tabloları üretip data/ altına yazar."""
    cikti: dict[str, pd.DataFrame] = {}
    mgm = mgm_oku()
    hdd = hdd_il_tablosu(cfg, mgm)
    hdd.to_csv(HDD_IL_CSV, index=False, encoding="utf-8")
    cikti["hdd_il"] = hdd
    ay = hdd_aylik_tablosu(cfg, hdd, mgm)
    ay.to_csv(VERI_DIZINI / "isinma_hdd_il_aylik.csv", index=False, encoding="utf-8")
    cikti["hdd_il_aylik"] = ay
    if capraz and any(MGM_IL_DIZINI.glob("il_istatistik_*.html")):
        c = hdd_capraz_tablosu(cfg, hdd)
        c.to_csv(HDD_CAPRAZ_CSV, index=False, encoding="utf-8")
        cikti["hdd_capraz"] = c
    gaz = gazbir_oku()
    gaz.to_csv(GAZ_BOLGE_CSV, index=False, encoding="utf-8")
    cikti["gaz_bolge"] = gaz
    ozet = gaz_ozet_tablosu(gaz)
    ozet.to_csv(VERI_DIZINI / "isinma_gaz_bolge_ozet.csv", index=False, encoding="utf-8")
    cikti["gaz_bolge_ozet"] = ozet
    if (BOLGE_DIZINI / "statoids_utr.html").exists():
        b = bolge_il_oku()
        b.to_csv(GAZ_BOLGE_IL_CSV, index=False, encoding="utf-8")
        cikti["gaz_bolge_iller"] = b
    if any(EPDK_DIZINI.glob("gelisim_raporu_ek_*.xlsx")):
        e = epdk_il_oku()
        e.to_csv(GAZ_IL_CSV, index=False, encoding="utf-8")
        cikti["gaz_il"] = e
    return cikti


# ---------------------------------------------------------------------------------------------
# Komut satırı
# ---------------------------------------------------------------------------------------------
def indir_hepsi(cfg: dict, yenile: bool = False, capraz: bool = True) -> Indirici:
    ind = Indirici(cfg["genel"])
    mgm_indir(cfg, ind, yenile)
    gazbir_indir(cfg, ind, yenile)
    bolge_indir(cfg, ind, yenile)
    epdk_indir(cfg, ind, yenile)
    ilce_nufus_indir(cfg, ind, yenile)
    if capraz:
        il_istatistik_indir(cfg, ind, yenile)
    return ind


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Isınma verisi: HDD (MGM; MGM il istatistik kontrolü) + GAZBİR/EPDK doğalgaz hane tüketimi")
    ap.add_argument("--liste", action="store_true", help="kaynakları ve indirilecek dosya sayılarını göster, çık")
    ap.add_argument("--sadece-ham", action="store_true", help="ağa gitme; data/ham/isinma/ dosyalarından tabloları üret")
    ap.add_argument("--yenile", action="store_true", help="var olan ham dosyaları da yeniden indir")
    ap.add_argument("--capraz-yok", action="store_true", help="MGM il istatistik çapraz kontrolünü indirme")
    a = ap.parse_args(argv)
    cfg = config_yukle()
    i = cfg["isinma"]
    if a.liste:
        m = i["mgm"]
        print(f"MGM: {m['ilk_yil']}-{m['son_yil']} yıllık sayfalar ({int(m['son_yil']) - int(m['ilk_yil']) + 1} istek), {m['sayfa']}")
        print(f"MGM il istatistik (çapraz kontrol): 81 il, {i['mgm_il_istatistik']['url']}")
        print(f"GAZBİR: {i['gazbir']['ilk_ay']}..{i['gazbir']['son_ay']} aylık PDF, {i['gazbir']['liste_url']}")
        print(f"EPDK: {i['epdk']['liste_url']} (en son 'Gelişim Raporu Ek' Excel)")
        print(f"Bölge tanımı: {i['bolge_tanimi']['url']}")
        print(f"Muğla ilçe nüfusu (yalnızca ağırlık): {i['ilce_nufus']['url']}")
        return 0
    if not a.sadece_ham:
        ind = indir_hepsi(cfg, a.yenile, capraz=not a.capraz_yok)
        print(f"ağ istekleri: {ind.sayac['ag_istegi']}, var olduğu için atlanan dosya: {ind.sayac['atlanan_var']}")
    cikti = tablolari_yaz(cfg)
    for ad, df in cikti.items():
        print(f"{ad}: {len(df)} satır")
    return 0


if __name__ == "__main__":
    sys.exit(main())
