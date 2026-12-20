"""Ham dosya okuyucuları. Hepsi plaka (ya da İBBS) anahtarlı pandas DataFrame döndürür.

Ortak kurallar:
    - Hiçbir değer elle yazılmaz; yalnızca sütun ADLARI ve dosya düzeni burada tanımlıdır.
    - Dosya düzeni beklenenden farklıysa (satır/sütun/başlık) sessizce yanlış okumak yerine VeriHatasi fırlar.
    - Okunan ham tablolar önbelleğe alınır; public fonksiyonlar her çağrıda kopya döndürür.
    - Okunamayan hücre ('-' vb.) NaN olur.
Ayrıntı: docs/VERI_SOZLUGU.md
"""
from __future__ import annotations

import functools
import json
import re

import numpy as np
import pandas as pd

from . import HAM_DIZINI, VERI_DIZINI
from .anahtar import (
    GOSTERGE_DOSYASI,
    SGK_DOSYASI,
    TCMB_KIRA_DOSYASI,
    TCMB_SATIS_DOSYASI,
    IL_SAYISI,
    ad_anahtari,
    anahtar,
    plakaya_esle,
)


class VeriHatasi(ValueError):
    """Ham dosyanın düzeni beklenenle uyuşmadığında fırlar."""


# --------------------------------------------------------------------------------------
# Dosya yolları
# --------------------------------------------------------------------------------------
BSGP_GENEL = HAM_DIZINI / "tuik_bsgp_genel.xls"
BSGP_GRUP = HAM_DIZINI / "tuik_bsgp_grup.xls"
HBS_BOLGE = HAM_DIZINI / "tuik_hbs_bolge.xls"
HBS_GELIR_DILIMI = HAM_DIZINI / "tuik_hbs_gelir_dilimi.xls"
TUFE_ORTALAMA_FIYAT = HAM_DIZINI / "tuik_tufe_ortalama_fiyat.xlsx"
KONUT_MULKIYETI = HAM_DIZINI / "tuik_konut_mulkiyeti_2021.xls"
ODA_SAYISI = HAM_DIZINI / "tuik_oda_sayisi_2021.xls"
ISINMA_YAKITI = HAM_DIZINI / "tuik_isinma_yakiti_2021.xls"

# --------------------------------------------------------------------------------------
# Harcama grubu adları. Dosyadaki başlığın BAŞLANGICI ile doğrulanır, böylece sütun kayması yakalanır.
# --------------------------------------------------------------------------------------
# BSGP (COICOP 1999, 12 grup). Sütun sırası dosyadaki sıradır.
BSGP_GRUPLARI = [
    ("gida", "Gıda ve alkolsüz içecekler"),
    ("alkol_tutun", "Alkollü içecekler ve tütün"),
    ("giyim", "Giyim ve ayakkabı"),
    ("konut", "Konut"),
    ("ev_esyasi", "Ev eşyası"),
    ("saglik", "Sağlık"),
    ("ulastirma", "Ulaştırma"),
    ("haberlesme", "Haberleşme"),
    ("eglence_kultur", "Eğlence ve kültür"),
    ("egitim", "Eğitim"),
    ("lokanta_otel", "Lokanta ve oteller"),
    ("cesitli", "Çeşitli mal ve hizmetler"),
]
BSGP_YILLARI = (2008, 2012, 2017, 2024)

# HBS (COICOP 2018, 13 grup). 'Toplam' satırı/sütunu 100 olduğundan çıktıya alınmaz.
HBS_GRUPLARI = [
    ("gida", "Gıda ve alkolsüz içecekler"),
    ("alkol_tutun", "Alkollü içecekler, tütün"),
    ("giyim", "Giyim ve ayakkabı"),
    ("konut_kira", "Konut ve kira"),
    ("mobilya", "Mobilya, ev aletleri"),
    ("saglik", "Sağlık"),
    ("ulastirma", "Ulaştırma"),
    ("bilgi_iletisim", "Bilgi ve iletişim"),
    ("eglence_spor_kultur", "Eğlence, spor ve kültür"),
    ("egitim", "Eğitim hizmetleri"),
    ("lokanta_konaklama", "Lokantalar ve konaklama"),
    ("sigorta_finans", "Sigorta ve finansal hizmetler"),
    ("kisisel_bakim_cesitli", "Kişisel bakım, sosyal koruma"),
]


def _sayi(seri) -> pd.Series:
    """Metin/karışık seriyi sayıya çevirir; '-' gibi değerler NaN olur."""
    return pd.to_numeric(seri, errors="coerce")


def _ilk_satir(hucre) -> str:
    """Hücredeki ilk satır (Türkçe metin ile İngilizce metin '\\n' ile ayrılmıştır)."""
    return str(hucre).split("\n")[0].strip()


def _baslik_dogrula(hucre, beklenen_baslangic: str, baglam: str) -> None:
    if not _ilk_satir(hucre).startswith(beklenen_baslangic):
        raise VeriHatasi(f"{baglam}: başlık {beklenen_baslangic!r} ile başlamalıydı, bulundu {hucre!r}")


# --------------------------------------------------------------------------------------
# TCMB konut birim kira ve satış fiyatı
# --------------------------------------------------------------------------------------
def _ceyrek_ayir(ceyrek: str) -> tuple[int, int]:
    m = re.fullmatch(r"\s*(\d{4})-(\d)Ç?\s*", str(ceyrek))
    if not m or not 1 <= int(m.group(2)) <= 4:
        raise VeriHatasi(f"Çeyrek biçimi '2026-3Ç' ya da '2026-3' olmalı: {ceyrek!r}")
    return int(m.group(1)), int(m.group(2))


@functools.lru_cache(maxsize=4)
def _tcmb_uzun(dosya_adi: str, deger_adi: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """TCMB JSON -> (il paneli, Türkiye paneli). Panel: plaka/ceyrek/yil/ceyrek_no/<deger_adi>; boş hücre atılır."""
    dosya = {"kira": TCMB_KIRA_DOSYASI, "satis": TCMB_SATIS_DOSYASI}[dosya_adi]
    sutun = {"kira": "tcmb_kira_seri", "satis": "tcmb_satis_seri"}[dosya_adi]
    onek = {"kira": "TP_BK_", "satis": "TP_BIRIMFIYAT_"}[dosya_adi]
    with open(dosya, encoding="utf-8") as f:
        ham = json.load(f)
    anh = anahtar()
    seri_plaka = dict(zip(anh[sutun], anh["plaka"]))
    satirlar, turkiye = [], []
    for kayit in ham["items"]:
        ceyrek = kayit["Tarih"]
        yil, c_no = _ceyrek_ayir(ceyrek)
        for seri, deger in kayit.items():
            if seri in ("Tarih", "UNIXTIME"):
                continue
            if deger is None:
                continue
            if not seri.startswith(onek):
                raise VeriHatasi(f"{dosya.name}: beklenmeyen alan {seri!r}")
            v = float(str(deger).replace(",", ""))  # '53,847.60' -> 53847.60
            if seri == onek + "TR":
                turkiye.append({"ceyrek": ceyrek, "yil": yil, "ceyrek_no": c_no, deger_adi: v})
            elif seri in seri_plaka:
                satirlar.append({"plaka": seri_plaka[seri], "ceyrek": ceyrek, "yil": yil,
                                 "ceyrek_no": c_no, deger_adi: v})
            else:
                raise VeriHatasi(f"{dosya.name}: anahtar tablosunda olmayan seri {seri!r}")
    il_df = pd.DataFrame(satirlar).sort_values(["plaka", "yil", "ceyrek_no"]).reset_index(drop=True)
    tr_df = pd.DataFrame(turkiye).sort_values(["yil", "ceyrek_no"]).reset_index(drop=True)
    return il_df, tr_df


def _ceyrek_suz(df: pd.DataFrame, ceyrek) -> pd.DataFrame:
    if ceyrek is None:
        return df.copy()
    liste = [ceyrek] if isinstance(ceyrek, str) else list(ceyrek)
    yc = {_ceyrek_ayir(c) for c in liste}
    mask = [(y, c) in yc for y, c in zip(df["yil"], df["ceyrek_no"])]
    sonuc = df[mask].reset_index(drop=True)
    if sonuc.empty:
        raise VeriHatasi(f"İstenen çeyrek(ler) verilerde yok: {ceyrek!r}")
    return sonuc


def oku_tcmb_kira(ceyrek=None) -> pd.DataFrame:
    """TCMB il bazında konut birim kirası (TL/m², aylık). Uzun panel.

    Sütunlar: plaka, ceyrek ('2026-3Ç'), yil, ceyrek_no, kira_m2.
    Verisi olmayan il-çeyrek satırı yoktur (2026-3Ç'de 74 il). ceyrek: None | '2026-3Ç' | liste.
    """
    return _ceyrek_suz(_tcmb_uzun("kira", "kira_m2")[0], ceyrek)


def oku_tcmb_satis(ceyrek=None) -> pd.DataFrame:
    """TCMB il bazında konut birim satış fiyatı (TL/m²). Uzun panel.

    Sütunlar: plaka, ceyrek, yil, ceyrek_no, satis_m2. (2026-3Ç'de 76 il.)
    """
    return _ceyrek_suz(_tcmb_uzun("satis", "satis_m2")[0], ceyrek)


def oku_tcmb_kira_turkiye() -> pd.DataFrame:
    """Türkiye geneli birim kira (ceyrek, yil, ceyrek_no, kira_m2). Yalnızca karşılaştırma içindir."""
    return _tcmb_uzun("kira", "kira_m2")[1].copy()


def oku_tcmb_satis_turkiye() -> pd.DataFrame:
    """Türkiye geneli birim satış fiyatı (ceyrek, yil, ceyrek_no, satis_m2)."""
    return _tcmb_uzun("satis", "satis_m2")[1].copy()


def oku_tcmb_birlesik(ceyrek: str = "2026-3Ç") -> pd.DataFrame:
    """Kira ve satışı plaka üzerinden birleştirir; HER çeyrek için 81 ilin tamamı yer alır.

    Sütunlar: plaka, ceyrek, kira_m2, satis_m2 (veri yoksa NaN). Hiçbir il düşmez.
    ceyrek=None verilirse tüm çeyrekler (81 il x çeyrek sayısı).
    """
    kira = oku_tcmb_kira(ceyrek)
    satis = oku_tcmb_satis(ceyrek)
    ceyrekler = sorted(set(kira["ceyrek"]) | set(satis["ceyrek"]),
                       key=lambda c: _ceyrek_ayir(c))
    plakalar = anahtar()["plaka"]
    izgara = pd.MultiIndex.from_product([plakalar, ceyrekler], names=["plaka", "ceyrek"]).to_frame(index=False)
    sonuc = (izgara
             .merge(kira[["plaka", "ceyrek", "kira_m2"]], on=["plaka", "ceyrek"], how="left")
             .merge(satis[["plaka", "ceyrek", "satis_m2"]], on=["plaka", "ceyrek"], how="left"))
    return sonuc


# --------------------------------------------------------------------------------------
# TÜİK BSGP (bölgesel fiyat düzeyi endeksleri, Türkiye=100)
# --------------------------------------------------------------------------------------
def _bolge_kodu(hucre) -> str | None:
    """'TR63 (Hatay, K.Maraş, Osmaniye)' -> 'TR63'; İBBS-2 değilse None."""
    m = re.match(r"\s*(TR[0-9A-C]{2})\b", str(hucre))
    return m.group(1) if m else None


@functools.lru_cache(maxsize=1)
def _bsgp_grup_ham() -> pd.DataFrame:
    df = pd.read_excel(BSGP_GRUP, header=None)
    baslik = df.iloc[2]
    _baslik_dogrula(baslik[0], "Yıl", "BSGP grup")
    _baslik_dogrula(baslik[2], "Tüketim Harcamaları Genel", "BSGP grup")
    for i, (_, ad) in enumerate(BSGP_GRUPLARI):
        _baslik_dogrula(baslik[3 + i], ad, "BSGP grup")
    satirlar = []
    yil = None
    for i in range(3, len(df)):
        if pd.notna(df.iloc[i, 0]) and str(df.iloc[i, 0]).strip().isdigit():
            yil = int(df.iloc[i, 0])
        kod = _bolge_kodu(df.iloc[i, 1])
        if kod is None:
            continue
        kayit = {"yil": yil, "ibbs2_kodu": kod, "genel": df.iloc[i, 2]}
        for j, (anahtar_adi, _) in enumerate(BSGP_GRUPLARI):
            kayit[anahtar_adi] = df.iloc[i, 3 + j]
        satirlar.append(kayit)
    sonuc = pd.DataFrame(satirlar)
    for c in sonuc.columns[2:]:
        sonuc[c] = _sayi(sonuc[c])
    return sonuc


def oku_bsgp_grup(yil: int = 2024) -> pd.DataFrame:
    """BSGP 12 harcama grubu fiyat düzeyi endeksi (Türkiye=100), 26 İBBS-2 bölgesi.

    Sütunlar: ibbs2_kodu, genel, gida, alkol_tutun, giyim, konut, ev_esyasi, saglik, ulastirma,
    haberlesme, eglence_kultur, egitim, lokanta_otel, cesitli. Dosyadaki yıllar: 2008, 2012, 2017, 2024.
    """
    if yil not in BSGP_YILLARI:
        raise VeriHatasi(f"BSGP grup dosyasında yıl {yil} yok; olanlar: {BSGP_YILLARI}")
    ham = _bsgp_grup_ham()
    sonuc = ham[ham["yil"] == yil].drop(columns="yil").reset_index(drop=True)
    if len(sonuc) != 26:
        raise VeriHatasi(f"BSGP grup {yil}: 26 bölge beklenirdi, {len(sonuc)} bulundu")
    return sonuc


@functools.lru_cache(maxsize=1)
def _bsgp_genel_ham() -> pd.DataFrame:
    df = pd.read_excel(BSGP_GENEL, header=None)
    yillar = []
    for hucre in df.iloc[2, 1:]:
        m = re.match(r"\s*(\d{4})", str(hucre))  # 2008.0 | '2009(1)' | 2024.0
        if not m:
            raise VeriHatasi(f"BSGP genel: yıl başlığı okunamadı: {hucre!r}")
        yillar.append(int(m.group(1)))
    satirlar = []
    for i in range(3, len(df)):
        kod = _bolge_kodu(df.iloc[i, 0])
        if kod is None:
            continue
        for j, yil in enumerate(yillar):
            satirlar.append({"ibbs2_kodu": kod, "yil": yil, "genel": df.iloc[i, 1 + j]})
    sonuc = pd.DataFrame(satirlar)
    sonuc["genel"] = _sayi(sonuc["genel"])
    return sonuc


def oku_bsgp_genel() -> pd.DataFrame:
    """BSGP genel tüketim fiyat düzeyi endeksi, 26 İBBS-2 bölgesi x 2008-2025 (Türkiye=100). Uzun.

    Sütunlar: ibbs2_kodu, yil, genel. 2025 değerleri 2024 alan çalışmasının TÜFE ile ileri çekilmiş halidir.
    """
    return _bsgp_genel_ham().copy()


# --------------------------------------------------------------------------------------
# TÜİK Hanehalkı Tüketim Harcaması (HBS): harcama payları (%)
# --------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def _hbs_bolge_ham() -> pd.DataFrame:
    df = pd.read_excel(HBS_BOLGE, header=None)
    _baslik_dogrula(df.iloc[3, 2], "Toplam tüketim harcaması", "HBS bölge")
    for i, (_, ad) in enumerate(HBS_GRUPLARI):
        _baslik_dogrula(df.iloc[3, 4 + 2 * i], ad, "HBS bölge")
    donemler = [str(df.iloc[5, 4]).strip(), str(df.iloc[5, 5]).strip()]
    satirlar = []
    for i in range(6, len(df)):
        kod = str(df.iloc[i, 0]).strip()
        if not re.fullmatch(r"TR[0-9A-C]{2}", kod):
            continue
        for g, (grup, _) in enumerate(HBS_GRUPLARI):
            for k, donem in enumerate(donemler):
                satirlar.append({"ibbs2_kodu": kod, "donem": donem, "grup": grup,
                                 "pay_yuzde": df.iloc[i, 4 + 2 * g + k]})
    sonuc = pd.DataFrame(satirlar)
    sonuc["pay_yuzde"] = _sayi(sonuc["pay_yuzde"])
    return sonuc


def oku_hbs_bolge() -> pd.DataFrame:
    """HBS: 26 İBBS-2 bölgesinde harcama grubu payları (%). Uzun.

    Sütunlar: ibbs2_kodu, donem ('2022-24' | '2023-25'), grup (HBS_GRUPLARI anahtarı), pay_yuzde.
    Her bölge-dönem için 13 grubun payı yaklaşık 100'e toplanır.
    """
    return _hbs_bolge_ham().copy()


@functools.lru_cache(maxsize=1)
def _hbs_gelir_ham() -> pd.DataFrame:
    df = pd.read_excel(HBS_GELIR_DILIMI, header=None)
    donemler = [str(df.iloc[5, 1]).strip(), str(df.iloc[5, 2]).strip()]
    # dilim -> (ilk sütun); 0 = tüm haneler, 1..5 = gelire göre sıralı beşte birlik grup
    dilim_sutun = {0: 1, 1: 3, 2: 5, 3: 7, 4: 9, 5: 11}
    satirlar = []
    bolge = None
    sira = 0  # bölge bloğu içindeki satır sırası (0 = toplam, 1..13 = gruplar)
    for i in range(6, len(df)):
        ad0 = df.iloc[i, 0]
        ad1 = df.iloc[i, 1]
        ad0_bos = (not isinstance(ad0, str)) or ad0.strip() == ""
        if ad0_bos and isinstance(ad1, str):
            m = re.match(r"\s*(TR[0-9A-C])\s", ad1)
            if m:
                bolge, sira = m.group(1), 0
            continue
        if bolge is None or ad0_bos:
            continue
        if sira == 0:
            _baslik_dogrula(ad0, "Toplam tüketim harcaması", f"HBS gelir dilimi {bolge}")
        elif 1 <= sira <= len(HBS_GRUPLARI):
            grup, beklenen = HBS_GRUPLARI[sira - 1]
            _baslik_dogrula(ad0, beklenen, f"HBS gelir dilimi {bolge}")
            for dilim, s in dilim_sutun.items():
                for k, donem in enumerate(donemler):
                    satirlar.append({"ibbs1_kodu": bolge, "donem": donem, "dilim": dilim,
                                     "grup": grup, "pay_yuzde": df.iloc[i, s + k]})
        sira += 1
    sonuc = pd.DataFrame(satirlar)
    sonuc["pay_yuzde"] = _sayi(sonuc["pay_yuzde"])
    return sonuc


def oku_hbs_gelir_dilimi() -> pd.DataFrame:
    """HBS: 12 İBBS-1 bölgesi x gelir dilimi x harcama grubu payı (%). Uzun.

    Sütunlar: ibbs1_kodu (TR1..TRC), donem ('2022-24' | '2023-25'), dilim (0 = tüm haneler,
    1 = en düşük gelirli %20 ... 5 = en yüksek %20), grup (HBS_GRUPLARI anahtarı), pay_yuzde.
    Bazı küçük hücreler kaynakta '-' olabilir; bunlar NaN gelir.
    """
    return _hbs_gelir_ham().copy()


# --------------------------------------------------------------------------------------
# TÜİK TÜFE ortalama fiyatlar (Türkiye geneli, aylık)
# --------------------------------------------------------------------------------------
# Dosyada birim sütunu YOKTUR. Aşağıdaki birimler madde adından ve TÜİK uygulamasından çıkarımdır [B];
# fiyat büyüklüğü (elektrik ~3,9 TL, doğalgaz ~19,6 TL) bu çıkarımla uyumludur. Ayrıntı: docs/VERI_SOZLUGU.md
TUFE_BIRIMLERI = {
    "0451001": "TL/kWh",       # Elektrik
    "0452101": "TL/m3",        # Doğalgaz (şebeke)
    "0452102": "TL/adet",      # Doğalgaz abonelik ücreti (bağlantı bedeli; dönemsellik kaynakta belirtilmemiş)
    "0722201": "TL/litre",     # Benzin
    "0722301": "TL/litre",     # LPG (taşıtlar için)
    "0722101": "TL/litre",     # Motorin
}
_AY_NO = {"Ocak": 1, "Şubat": 2, "Mart": 3, "Nisan": 4, "Mayıs": 5, "Haziran": 6, "Temmuz": 7,
          "Ağustos": 8, "Eylül": 9, "Ekim": 10, "Kasım": 11, "Aralık": 12}


@functools.lru_cache(maxsize=1)
def _tufe_ham() -> pd.DataFrame:
    df = pd.read_excel(TUFE_ORTALAMA_FIYAT, header=None)
    yillar = df.iloc[4, 2:].astype(int).tolist()
    aylar = [_AY_NO[str(a).strip()] for a in df.iloc[5, 2:]]
    satirlar = []
    for i in range(7, len(df)):
        kod = str(df.iloc[i, 0]).strip()
        if not re.fullmatch(r"\d{7}", kod):
            continue
        if kod not in TUFE_BIRIMLERI:
            raise VeriHatasi(f"TÜFE ortalama fiyat: {kod} için birim tanımlı değil (TUFE_BIRIMLERI)")
        madde = _ilk_satir(df.iloc[i, 1])
        degerler = _sayi(df.iloc[i, 2:]).to_numpy()
        for yil, ay, fiyat in zip(yillar, aylar, degerler):
            if not np.isnan(fiyat):
                satirlar.append({"kod": kod, "madde": madde, "birim": TUFE_BIRIMLERI[kod],
                                 "yil": yil, "ay_no": ay, "fiyat": float(fiyat)})
    sonuc = pd.DataFrame(satirlar)
    sonuc["ay"] = pd.to_datetime(dict(year=sonuc["yil"], month=sonuc["ay_no"], day=1))
    return sonuc[["kod", "madde", "birim", "ay", "yil", "ay_no", "fiyat"]]


def oku_tufe_ortalama_fiyat() -> pd.DataFrame:
    """TÜİK TÜFE seçilmiş maddeler ortalama fiyatı (Türkiye geneli, il kırılımı YOK). Uzun.

    Sütunlar: kod, madde, birim (çıkarım, bkz. TUFE_BIRIMLERI), ay (ayın 1'i, Timestamp), yil, ay_no, fiyat (TL).
    Dosyada yalnızca 6 madde vardır (elektrik, doğalgaz, doğalgaz abonelik, benzin, LPG, motorin);
    GIDA MADDESİ YOKTUR. Dönem: 2005-01 ... 2026-11.
    """
    return _tufe_ham().copy()


# --------------------------------------------------------------------------------------
# SGK yıllık istatistik: prime esas ortalama günlük kazanç
# --------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def _sgk_ham() -> pd.DataFrame:
    xl = pd.ExcelFile(SGK_DOSYASI)
    sayfa = [s for s in xl.sheet_names if s.strip() == "TABLO-1.17"][0]
    df = xl.parse(sayfa, header=None)
    # sütun düzeni (satır 5-6 başlıkları): 2-6 işyeri; 7-13 zorunlu sigortalı; 14-20 ortalama günlük kazanç
    _baslik_dogrula(df.iloc[5, 2], "İş yeri", "SGK 1.17")
    _baslik_dogrula(df.iloc[5, 7], "Zorunlu sigortalı", "SGK 1.17")
    _baslik_dogrula(df.iloc[5, 14], "Ortalama günlük kazanç", "SGK 1.17")
    beklenen_alt = {14: "Daimi", 15: "Geçici", 16: "Kamu", 17: "Özel", 18: "Erkek", 19: "Kadın", 20: "Toplam"}
    for s, ad in beklenen_alt.items():
        _baslik_dogrula(df.iloc[6, s], ad, "SGK 1.17 alt başlık")
    _baslik_dogrula(df.iloc[6, 9], "Kamu", "SGK 1.17 sigortalı sayısı")
    _baslik_dogrula(df.iloc[6, 10], "Özel", "SGK 1.17 sigortalı sayısı")
    _baslik_dogrula(df.iloc[6, 13], "Toplam", "SGK 1.17 sigortalı sayısı")
    satirlar = []
    for i in range(len(df)):
        kod = df.iloc[i, 0]
        if isinstance(kod, str) and re.fullmatch(r"\d{2}", kod.strip()):
            satirlar.append({
                "plaka": int(kod),
                "toplam": df.iloc[i, 20], "ozel": df.iloc[i, 17], "kamu": df.iloc[i, 16],
                "erkek": df.iloc[i, 18], "kadin": df.iloc[i, 19],
                "daimi": df.iloc[i, 14], "gecici": df.iloc[i, 15],
                "sigortali_toplam": df.iloc[i, 13], "sigortali_ozel": df.iloc[i, 10],
                "sigortali_kamu": df.iloc[i, 9],
            })
    sonuc = pd.DataFrame(satirlar)
    for c in sonuc.columns[1:]:
        sonuc[c] = _sayi(sonuc[c])
    # il adı çapraz kontrolü: aynı satırların adı anahtar tablosundaki plaka adıyla uyuşmalı
    adlar = [df.iloc[i, 1] for i in range(len(df))
             if isinstance(df.iloc[i, 0], str) and re.fullmatch(r"\d{2}", df.iloc[i, 0].strip())]
    plaka_ad = plakaya_esle(adlar, "SGK il adı")
    if plaka_ad != sonuc["plaka"].tolist():
        raise VeriHatasi("SGK: il kodu ile il adı anahtar tablosuyla tutarsız")
    return sonuc.sort_values("plaka").reset_index(drop=True)


def oku_sgk_ortalama_kazanc(yil: int = 2025) -> pd.DataFrame:
    """SGK 4/a: prime esas ORTALAMA GÜNLÜK kazanç (TL/gün, brüt), il bazında.

    Sütunlar: plaka, toplam, ozel, kamu, erkek, kadin, daimi, gecici (günlük TL);
    sigortali_toplam, sigortali_ozel, sigortali_kamu (zorunlu sigortalı sayısı).
    Dosyada yalnızca 2025 var. Aylığa çevirmek için gün sayısı (30) çağıran tarafından uygulanır.
    """
    if yil != 2025:
        raise VeriHatasi(f"SGK dosyası yalnızca 2025 içerir, istenen: {yil}")
    return _sgk_ham().copy()


# --------------------------------------------------------------------------------------
# Kullanıcının 66 il göstergesi
# --------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def _gostergeler_ham() -> pd.DataFrame:
    df = pd.read_excel(GOSTERGE_DOSYASI, sheet_name="81 İl Veri")
    df.columns = [str(c).strip() for c in df.columns]
    anh = anahtar().set_index("ibbs3_kodu")
    kodlar = df["İBBS-3 kodu"].str.strip()
    if kodlar.nunique() != IL_SAYISI or set(kodlar) != set(anh.index):
        raise VeriHatasi("Gösterge dosyasındaki İBBS-3 kodları anahtar tablosuyla uyuşmuyor")
    plaka = kodlar.map(anh["plaka"]).astype(int)
    ad_ok = [ad_anahtari(a) == ad_anahtari(anh.loc[k, "il"]) for a, k in zip(df["İl"], kodlar)]
    if not all(ad_ok):
        raise VeriHatasi("Gösterge dosyasında İBBS-3 kodu ile il adı uyuşmuyor")
    sonuc = df.drop(columns=["İBBS-3 kodu", "İl"])
    if sonuc.shape[1] != 66:
        raise VeriHatasi(f"66 gösterge sütunu beklenirdi, {sonuc.shape[1]} bulundu")
    sonuc.insert(0, "plaka", plaka.to_numpy())
    return sonuc.sort_values("plaka").reset_index(drop=True)


def oku_gostergeler() -> pd.DataFrame:
    """Kullanıcının 66 il göstergesi: plaka + 66 sütun (adlar dosyadaki gibi, örn. 'Nüfus (yardımcı)').

    Her göstergenin yılı ve kaynağı data/Il_Gostergeleri_81_Il.xlsx 'Kaynak ve Yıl' sayfasındadır.
    """
    return _gostergeler_ham().copy()


# --------------------------------------------------------------------------------------
# TÜİK Bina ve Konut Nitelikleri 2021 (il bazında)
# --------------------------------------------------------------------------------------
def _il_satirlari(df: pd.DataFrame, baglam: str) -> pd.DataFrame:
    """İl adı sütunu (0) anahtar tablosundaki bir ile eşleşen satırlar; 81 olmalı."""
    kayit = []
    gorulen = set()
    for i in range(len(df)):
        ad = df.iloc[i, 0]
        if not isinstance(ad, str):
            continue
        k = ad_anahtari(ad)
        if not k or k.startswith("TOPLAM"):
            continue
        try:
            plaka = plakaya_esle([ad])[0]
        except ValueError:
            continue  # dipnot/başlık satırı
        if plaka in gorulen:
            raise VeriHatasi(f"{baglam}: {ad!r} iki kez geçiyor")
        gorulen.add(plaka)
        kayit.append((plaka, i))
    if len(kayit) != IL_SAYISI:
        raise VeriHatasi(f"{baglam}: {IL_SAYISI} il beklenirdi, {len(kayit)} bulundu")
    return pd.DataFrame(kayit, columns=["plaka", "satir"])


def _bnk_tablo(dosya, baglam: str, sutunlar: dict[str, int]) -> pd.DataFrame:
    df = pd.read_excel(dosya, header=None)
    il = _il_satirlari(df, baglam)
    sonuc = pd.DataFrame({"plaka": il["plaka"].to_numpy()})
    for ad, s in sutunlar.items():
        sonuc[ad] = _sayi(df.iloc[il["satir"], s]).to_numpy()
    return sonuc.sort_values("plaka").reset_index(drop=True)


@functools.lru_cache(maxsize=1)
def _konut_mulkiyeti_ham() -> pd.DataFrame:
    df = pd.read_excel(KONUT_MULKIYETI, header=None)
    for s, ad in {2: "Ev sahibi", 3: "Kiracı", 4: "Diğer", 5: "Bilinmeyen"}.items():
        _baslik_dogrula(df.iloc[3, s], ad, "Konut mülkiyeti")
    return _bnk_tablo(KONUT_MULKIYETI, "Konut mülkiyeti", {
        "hane_sayisi": 1, "ev_sahibi": 2, "kiraci": 3, "diger": 4, "bilinmeyen": 5,
        "ev_sahibi_pay": 8, "kiraci_pay": 9, "diger_pay": 10, "bilinmeyen_pay": 11,
    })


def oku_konut_mulkiyeti() -> pd.DataFrame:
    """TÜİK BKNA 2021: konutta ikamet eden hanehalkının mülkiyet durumu (il bazında).

    Sütunlar: plaka, hane_sayisi, ev_sahibi, kiraci, diger, bilinmeyen (hane sayısı); *_pay (yüzde).
    """
    return _konut_mulkiyeti_ham().copy()


@functools.lru_cache(maxsize=1)
def _isinma_ham() -> pd.DataFrame:
    df = pd.read_excel(ISINMA_YAKITI, header=None)
    _baslik_dogrula(df.iloc[3, 2], "Katı yakıt", "Isınma yakıtı")
    _baslik_dogrula(df.iloc[3, 3], "Doğalgaz", "Isınma yakıtı")
    return _bnk_tablo(ISINMA_YAKITI, "Isınma yakıtı", {
        "hane_sayisi": 1, "kati_yakit": 2, "dogalgaz": 3, "diger": 4, "bilinmeyen": 5,
        "kati_yakit_pay": 8, "dogalgaz_pay": 9, "diger_pay": 10, "bilinmeyen_pay": 11,
    })


def oku_isinma_yakiti() -> pd.DataFrame:
    """TÜİK BKNA 2021: ısınmada en çok kullanılan ana yakıt (il bazında).

    Sütunlar: plaka, hane_sayisi, kati_yakit, dogalgaz, diger, bilinmeyen (hane sayısı); *_pay (yüzde).
    """
    return _isinma_ham().copy()


@functools.lru_cache(maxsize=1)
def _oda_sayisi_ham() -> pd.DataFrame:
    df = pd.read_excel(ODA_SAYISI, header=None)
    _baslik_dogrula(df.iloc[3, 2], "Konutlardaki", "Oda sayısı")
    return _bnk_tablo(ODA_SAYISI, "Oda sayısı", {
        "hane_sayisi": 1, "ortalama_oda": 2, "oda_1_2": 3, "oda_3": 4, "oda_4": 5, "oda_5_ustu": 6,
        "oda_1_2_pay": 9, "oda_3_pay": 10, "oda_4_pay": 11, "oda_5_ustu_pay": 12,
    })


def oku_oda_sayisi() -> pd.DataFrame:
    """TÜİK BKNA 2021: konuttaki oda sayısı (salon dahil; mutfak, banyo, tuvalet hariç), il bazında.

    Sütunlar: plaka, hane_sayisi, ortalama_oda, oda_1_2, oda_3, oda_4, oda_5_ustu (hane sayısı); *_pay (yüzde).
    """
    return _oda_sayisi_ham().copy()
