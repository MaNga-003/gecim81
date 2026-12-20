"""81 il için tek doğru anahtar tablosu.

Kaynaklar (hiçbir değer elle yazılmaz, hepsi ham dosyadan okunur):
    plaka + Türkçe il adı : data/ham/sgk_yillik_2025_bolum1.xlsx (TABLO-1.17, "İl kodu" sütunu)
    plaka + ASCII ad      : data/ham/hdx_il_ilce.xlsx (tur_admin1, adm1_pcode TUR.NNN)
    İBBS-3 kodu           : data/Il_Gostergeleri_81_Il.xlsx ('81 İl Veri')
    İBBS-2 kodu           : İBBS-3 kodunun ilk 4 karakteri; ayrıca
                            data/ham/tuik_bsgp_grup.xls bölge adlarındaki parantezden çapraz doğrulanır
    TCMB seri adları      : data/ham/tcmb_birim_kira.json ve tcmb_birim_satis_fiyati.json
                            'seriesNames' sözlüğündeki Türkçe il adından eşlenir
                            (ANTEP, URFA, MARAS, IST, ANK, IZM, AFYON gibi kısaltmalar adla çözülür).

Çapraz doğrulamalardan biri tutmazsa ya da bir ad eşleşmezse AnahtarHatasi fırlatılır;
sessizce atlanmaz.
"""
from __future__ import annotations

import functools
import json
import re
import unicodedata

import pandas as pd

from . import HAM_DIZINI, VERI_DIZINI

SGK_DOSYASI = HAM_DIZINI / "sgk_yillik_2025_bolum1.xlsx"
HDX_DOSYASI = HAM_DIZINI / "hdx_il_ilce.xlsx"
GOSTERGE_DOSYASI = VERI_DIZINI / "Il_Gostergeleri_81_Il.xlsx"
BSGP_GRUP_DOSYASI = HAM_DIZINI / "tuik_bsgp_grup.xls"
TCMB_KIRA_DOSYASI = HAM_DIZINI / "tcmb_birim_kira.json"
TCMB_SATIS_DOSYASI = HAM_DIZINI / "tcmb_birim_satis_fiyati.json"

IL_SAYISI = 81

# BSGP bölge adlarındaki parantez içi kısaltmalar -> il adı. Bunlar yalnızca YAZIM farkıdır
# (sayı değil): "K.Maraş" ve "Afyon" tuik_bsgp_grup.xls içinde böyle yazılmıştır.
BSGP_AD_TAKMA_ADLARI = {
    "KMARAS": "KAHRAMANMARAS",
    "AFYON": "AFYONKARAHISAR",
}

_TR_ASCII = str.maketrans({
    "İ": "I", "ı": "i", "Ş": "S", "ş": "s", "Ğ": "G", "ğ": "g",
    "Ü": "U", "ü": "u", "Ö": "O", "ö": "o", "Ç": "C", "ç": "c",
    "Â": "A", "â": "a", "Î": "I", "î": "i", "Û": "U", "û": "u",
})


class AnahtarHatasi(ValueError):
    """Anahtar tablosu kurulurken bir eşleşme ya da çapraz doğrulama tutmadığında fırlar."""


def ascii_yap(metin: str) -> str:
    """Türkçe karakterleri ASCII'ye çevirir, büyük/küçük harfi korur ('Şanlıurfa' -> 'Sanliurfa')."""
    s = str(metin).translate(_TR_ASCII)
    s = unicodedata.normalize("NFKD", s)
    return "".join(c for c in s if not unicodedata.combining(c))


def ad_anahtari(metin: str) -> str:
    """Karşılaştırma anahtarı: ASCII, büyük harf, yalnızca harf/rakam ('K.Maraş' -> 'KMARAS')."""
    return re.sub(r"[^A-Z0-9]", "", ascii_yap(metin).upper())


# --------------------------------------------------------------------------------------
# Ham dosyalardan ara tablolar
# --------------------------------------------------------------------------------------
def _sgk_plaka_ad() -> dict[int, str]:
    """SGK TABLO-1.17: plaka -> Türkçe il adı."""
    xl = pd.ExcelFile(SGK_DOSYASI)
    sayfa = [s for s in xl.sheet_names if s.strip() == "TABLO-1.17"]
    if len(sayfa) != 1:
        raise AnahtarHatasi(f"SGK dosyasında TABLO-1.17 sayfası bulunamadı: {xl.sheet_names}")
    df = xl.parse(sayfa[0], header=None)
    sonuc: dict[int, str] = {}
    for kod, ad in zip(df.iloc[:, 0], df.iloc[:, 1]):
        if isinstance(kod, str) and re.fullmatch(r"\d{2}", kod.strip()):
            plaka = int(kod)
            if plaka in sonuc:
                raise AnahtarHatasi(f"SGK tablosunda plaka {plaka} iki kez geçiyor")
            sonuc[plaka] = str(ad).strip()
    return sonuc


def _hdx_plaka_ascii() -> dict[int, str]:
    """HDX tur_admin1: plaka (adm1_pcode son 3 hane) -> ASCII il adı."""
    df = pd.read_excel(HDX_DOSYASI, sheet_name="tur_admin1")
    sonuc: dict[int, str] = {}
    for kod, ad in zip(df["adm1_pcode"], df["adm1_name"]):
        m = re.fullmatch(r"TUR\.(\d{3})", str(kod))
        if not m:
            raise AnahtarHatasi(f"HDX adm1_pcode biçimi beklenmiyor: {kod!r}")
        sonuc[int(m.group(1))] = str(ad).strip()
    return sonuc


def _gosterge_ad_ibbs3() -> dict[str, str]:
    """Kullanıcı Excel'i: ad anahtarı -> İBBS-3 kodu."""
    df = pd.read_excel(GOSTERGE_DOSYASI, sheet_name="81 İl Veri", usecols=["İBBS-3 kodu", "İl"])
    sonuc: dict[str, str] = {}
    for kod, ad in zip(df["İBBS-3 kodu"], df["İl"]):
        k = ad_anahtari(ad)
        if k in sonuc:
            raise AnahtarHatasi(f"Kullanıcı Excel'inde il adı iki kez geçiyor: {ad}")
        sonuc[k] = str(kod).strip()
    return sonuc


def bsgp_bolge_il_adlari() -> dict[str, list[str]]:
    """tuik_bsgp_grup.xls (2024 bloğu) bölge adlarının parantezinden: İBBS-2 kodu -> il ad anahtarları.

    'TR63 (Hatay, K.Maraş, Osmaniye)' -> {'TR63': ['HATAY', 'KAHRAMANMARAS', 'OSMANIYE']}
    Tek illi bölgelerde (TR10 İstanbul gibi) parantez içi tek addır.
    """
    df = pd.read_excel(BSGP_GRUP_DOSYASI, header=None)
    # 2024 bloğu: sütun 0'da 2024 yazan satırdan sonraki ilk 'Türkiye' + 26 bölge
    baslangic = df.index[df.iloc[:, 0] == 2024]
    if len(baslangic) != 1:
        raise AnahtarHatasi("tuik_bsgp_grup.xls içinde 2024 bloğu tek değil")
    sonuc: dict[str, list[str]] = {}
    for deger in df.iloc[baslangic[0] + 1:, 1]:
        if not isinstance(deger, str):
            break
        m = re.fullmatch(r"\s*(TR[0-9A-C]{2})\s*\((.+)\)\s*", deger)
        if not m:
            break  # bir sonraki yıl bloğu 'Türkiye' ile başlar
        ad_listesi = []
        for parca in m.group(2).split(","):
            k = ad_anahtari(parca)
            ad_listesi.append(BSGP_AD_TAKMA_ADLARI.get(k, k))
        sonuc[m.group(1)] = ad_listesi
    if len(sonuc) != 26:
        raise AnahtarHatasi(f"BSGP 2024 bloğunda 26 bölge beklenirdi, {len(sonuc)} bulundu")
    return sonuc


def _tcmb_seri_il(dosya, onek: str) -> dict[str, str]:
    """TCMB JSON 'seriesNames' içinden: il ad anahtarı -> seri adı (örn. TP_BK_ISTANBUL)."""
    with open(dosya, encoding="utf-8") as f:
        veri = json.load(f)
    sonuc: dict[str, str] = {}
    for seri, tanim in veri["seriesNames"].items():
        if not seri.startswith(onek):
            raise AnahtarHatasi(f"Beklenmeyen seri öneki: {seri} (beklenen {onek}*)")
        if seri == onek + "TR":
            continue  # Türkiye geneli; il değil
        ad = re.sub(r"\s+Konut Birim (Kiraları|Fiyatları)\s*$", "", tanim)
        k = ad_anahtari(ad)
        if k in sonuc:
            raise AnahtarHatasi(f"{dosya.name}: aynı il iki seride: {ad}")
        sonuc[k] = seri
    return sonuc


# --------------------------------------------------------------------------------------
# Anahtar tablosu
# --------------------------------------------------------------------------------------
@functools.lru_cache(maxsize=1)
def _anahtar_kur() -> pd.DataFrame:
    sgk = _sgk_plaka_ad()
    if sorted(sgk) != list(range(1, IL_SAYISI + 1)):
        raise AnahtarHatasi(f"SGK plakaları 1..81 değil: {sorted(sgk)}")
    hdx = _hdx_plaka_ascii()
    if sorted(hdx) != list(range(1, IL_SAYISI + 1)):
        raise AnahtarHatasi(f"HDX plakaları 1..81 değil: {sorted(hdx)}")

    # 1) SGK (Türkçe ad) ile HDX (ASCII ad) aynı plakada aynı ili göstermeli
    uyusmayan = [
        (p, sgk[p], hdx[p]) for p in sgk if ad_anahtari(sgk[p]) != ad_anahtari(hdx[p])
    ]
    if uyusmayan:
        raise AnahtarHatasi(f"SGK ile HDX plaka-ad eşleşmiyor: {uyusmayan}")

    # 2) kullanıcı Excel'inden İBBS-3
    ibbs3_ad = _gosterge_ad_ibbs3()
    eksik = [sgk[p] for p in sgk if ad_anahtari(sgk[p]) not in ibbs3_ad]
    fazla = set(ibbs3_ad) - {ad_anahtari(a) for a in sgk.values()}
    if eksik or fazla:
        raise AnahtarHatasi(f"Kullanıcı Excel'i il adları eşleşmiyor: eksik={eksik}, fazla={sorted(fazla)}")

    # 3) BSGP parantezinden İBBS-2 (ikinci, bağımsız kaynak)
    bsgp = bsgp_bolge_il_adlari()
    bsgp_il_ibbs2: dict[str, str] = {}
    for kod2, adlar in bsgp.items():
        for a in adlar:
            if a in bsgp_il_ibbs2:
                raise AnahtarHatasi(f"BSGP: {a} iki bölgede ({bsgp_il_ibbs2[a]}, {kod2})")
            bsgp_il_ibbs2[a] = kod2
    bilinmeyen = set(bsgp_il_ibbs2) - {ad_anahtari(a) for a in sgk.values()}
    if bilinmeyen:
        raise AnahtarHatasi(f"BSGP parantezinde il olarak eşleşmeyen adlar: {sorted(bilinmeyen)}")

    # 4) TCMB serileri
    kira_seri = _tcmb_seri_il(TCMB_KIRA_DOSYASI, "TP_BK_")
    satis_seri = _tcmb_seri_il(TCMB_SATIS_DOSYASI, "TP_BIRIMFIYAT_")

    satirlar = []
    for plaka in range(1, IL_SAYISI + 1):
        il = sgk[plaka]
        k = ad_anahtari(il)
        ibbs3 = ibbs3_ad[k]
        ibbs2 = ibbs3[:4]
        if k not in bsgp_il_ibbs2:
            raise AnahtarHatasi(f"{il}: BSGP bölge adlarında geçmiyor")
        if bsgp_il_ibbs2[k] != ibbs2:
            raise AnahtarHatasi(
                f"{il}: İBBS-2 çelişkisi: kullanıcı İBBS-3={ibbs3} -> {ibbs2}, BSGP parantezi -> {bsgp_il_ibbs2[k]}"
            )
        if k not in kira_seri:
            raise AnahtarHatasi(f"{il}: TCMB kira serisi bulunamadı")
        if k not in satis_seri:
            raise AnahtarHatasi(f"{il}: TCMB satış serisi bulunamadı")
        satirlar.append({
            "plaka": plaka,
            "il": il,
            "ascii_ad": ascii_yap(il),
            "ibbs1_kodu": ibbs3[:3],
            "ibbs2_kodu": ibbs2,
            "ibbs3_kodu": ibbs3,
            "tcmb_kira_seri": kira_seri[k],
            "tcmb_satis_seri": satis_seri[k],
        })

    # 5) her TCMB serisi tam bir ile gitmeli (artan seri kalmamalı)
    for ad, sozluk in (("kira", kira_seri), ("satış", satis_seri)):
        kullanilan = {s["tcmb_kira_seri" if ad == "kira" else "tcmb_satis_seri"] for s in satirlar}
        artan = set(sozluk.values()) - kullanilan
        if artan:
            raise AnahtarHatasi(f"TCMB {ad} serilerinde ile eşlenmeyen seri: {sorted(artan)}")

    df = pd.DataFrame(satirlar)
    if df["ibbs3_kodu"].nunique() != IL_SAYISI or df["ascii_ad"].nunique() != IL_SAYISI:
        raise AnahtarHatasi("İBBS-3 kodları ya da ASCII adlar benzersiz değil")
    return df


def anahtar() -> pd.DataFrame:
    """81 satırlık anahtar tablosu (her çağrıda kopya döner).

    Sütunlar: plaka (int 1-81), il (Türkçe), ascii_ad, ibbs1_kodu (TR1), ibbs2_kodu (TR10),
    ibbs3_kodu (TR100), tcmb_kira_seri (TP_BK_*), tcmb_satis_seri (TP_BIRIMFIYAT_*).
    """
    return _anahtar_kur().copy()


@functools.lru_cache(maxsize=1)
def _ad_plaka_sozlugu() -> dict[str, int]:
    df = _anahtar_kur()
    return {ad_anahtari(a): int(p) for a, p in zip(df["il"], df["plaka"])}


def plaka_bul(ad: str) -> int:
    """İl adından plaka. Eşleşmezse açık hata verir (Türkçe/ASCII, büyük/küçük harf fark etmez)."""
    k = ad_anahtari(ad)
    sozluk = _ad_plaka_sozlugu()
    if k not in sozluk:
        raise AnahtarHatasi(f"İl adı eşleşmedi: {ad!r}")
    return sozluk[k]


def il_adi(plaka: int) -> str:
    """Plakadan Türkçe il adı."""
    df = _anahtar_kur()
    s = df.loc[df["plaka"] == int(plaka), "il"]
    if s.empty:
        raise AnahtarHatasi(f"Geçersiz plaka: {plaka}")
    return s.iloc[0]


def ibbs2_il_plakalari() -> dict[str, list[int]]:
    """İBBS-2 kodu -> o bölgedeki plakalar (26 bölge)."""
    df = _anahtar_kur()
    return {k: g["plaka"].tolist() for k, g in df.groupby("ibbs2_kodu", sort=True)}


def ibbs1_il_plakalari() -> dict[str, list[int]]:
    """İBBS-1 kodu -> o bölgedeki plakalar (12 bölge)."""
    df = _anahtar_kur()
    return {k: g["plaka"].tolist() for k, g in df.groupby("ibbs1_kodu", sort=True)}


def plakaya_esle(adlar, hata_mesaji: str = "il adı") -> list[int]:
    """Ad serisini plakaya çevirir; eşleşmeyen varsa tümünü listeleyip hata verir."""
    sonuc, eslesmeyen = [], []
    sozluk = _ad_plaka_sozlugu()
    for a in adlar:
        k = ad_anahtari(a)
        if k in sozluk:
            sonuc.append(sozluk[k])
        else:
            eslesmeyen.append(a)
            sonuc.append(-1)
    if eslesmeyen:
        raise AnahtarHatasi(f"Eşleşmeyen {hata_mesaji}: {eslesmeyen}")
    return sonuc
