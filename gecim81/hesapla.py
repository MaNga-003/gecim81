"""Uçtan uca hesap: kira tablosu -> sepet -> x1,05 -> yıllık ortalama net hedefi -> brütleştirme.

Çalıştırma (proje kökünden):
    PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.hesapla [--kira-csv YOL] [--fiyat YOL] [--cikti DIZIN]

Akış (her adım ilgili modülde, bu dosya yalnızca bağlar):
    1. kira.py       : 81 ilin TL/m2 kirası (74 il TCMB gözlemi, 7 il model tahmini, %90 aralıkla).
    2. sepet.py      : 43 kalemli aylık sepet; ara_toplam x 1,05 = net_ihtiyac_tl (beklenmedik gider payı).
    3. vergi.py      : net_ihtiyac_tl yıllık ortalama net hedefi sayılır; 2026 vergi-SGK kurallarıyla brüt maaş.
    4. Kira aralığı  : kira alt90 ve ust90 değerleriyle sepet ve brütleştirme yeniden çalışır (net_alt90, net_ust90,
                       brut_alt90, brut_ust90). Gözlenen 74 ilde aralık sıfır genişliktedir; küçük daire primi
                       uygulanıyorsa (config konut.kucuk_daire_primi) uçlar prim aralığının uçlarıyla da çarpılır.

Çıktılar (cikti/):
    maas_81_il.csv       HAM değerler (tam duyarlık) + *_10 sütunları (10 TL'ye yuvarlı sunum)
    maas_81_il.xlsx      'Sunum' sayfası (10 TL'ye yuvarlı), 'Ham' sayfası (tam duyarlık), 'Notlar' sayfası
    kalem_dokumu.csv     uzun biçim: il x kalem (43 kalem) tutarları; gıda 30 kalemi ayrı ayrı

Hane: hesapla(hane_tipi='y2c2') 10 hane tipinden birini hesaplar (varsayılan 'y1c0' = tek kişi, çıktı bayt bayt eskidir;
gecim81/hane.py, docs/HANE_YONTEMI.md). `kisi_sayisi` eski parametredir, yalnızca 1 (başkası NotImplementedError).

Kira dosyası yoksa (cikti/kira_81_il.csv; üretimi: python -m gecim81.kira) AutoGluon'suz taban çizgisi tablosu
YEDEK olarak hesaplanır ve kira_kaynagi sütununda açıkça işaretlenir; sessizce kullanılmaz.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import CIKTI_DIZINI, KISI_SAYISI_V1
from . import anahtar as _anahtar
from . import sepet as _sepet
from . import vergi as _vergi

MAAS_CSV = CIKTI_DIZINI / "maas_81_il.csv"
MAAS_XLSX = CIKTI_DIZINI / "maas_81_il.xlsx"
DOKUM_CSV = CIKTI_DIZINI / "kalem_dokumu.csv"

YUVARLAMA_TL = 10   # sunum yuvarlaması (kullanıcı kararı); ham değerler ayrıca saklanır

SONUC_SUTUNLARI = (
    ["plaka", "il", "ibbs2"]
    + ["kira", "gida", "enerji_su", "ulasim", "giyim", "ev_esyasi_bakim", "saglik", "iletisim", "sosyal_kultur",
       "kisisel_bakim_cesitli", "egitim", "aidat", "elektrik", "dogalgaz", "su"]
    + ["ara_toplam", "beklenmedik", "net_aylik", "brut_aylik", "isveren_maliyeti",
       "kira_m2", "kira_kaynagi", "kira_modeli", "kira_payi",
       "net_alt90", "net_ust90", "brut_alt90", "brut_ust90"]
)
# 10 TL'ye yuvarlanıp sunulan sütunlar (tutarlar)
YUVARLANACAK = ["kira", "gida", "enerji_su", "ulasim", "giyim", "ev_esyasi_bakim", "saglik", "iletisim",
                "sosyal_kultur", "kisisel_bakim_cesitli", "egitim", "aidat", "elektrik", "dogalgaz", "su",
                "ara_toplam", "beklenmedik", "net_aylik", "brut_aylik", "isveren_maliyeti",
                "net_alt90", "net_ust90", "brut_alt90", "brut_ust90"]


class HesapHatasi(RuntimeError):
    pass


def yuvarla(x, adim: float = YUVARLAMA_TL):
    """En yakın `adim` TL'ye yuvarlar; tam yarımlar yukarı gider (floor(x/adim + 0,5) x adim)."""
    return np.floor(np.asarray(x, dtype=float) / adim + 0.5) * adim


# ---------------------------------------------------------------------------------------------
# Girdiler
# ---------------------------------------------------------------------------------------------
def kira_oku(yol: Path | str | None = None, yedek: bool = True) -> tuple[pd.DataFrame, str]:
    """81 ilin kira tablosu [plaka, il, kira_m2, alt90, ust90, kaynak, model] ve kaynağın kısa açıklaması.

    yol verilmezse cikti/kira_81_il.csv (python -m gecim81.kira üretir). Yoksa ve yedek=True ise AutoGluon'suz
    taban çizgisi tablosu hesaplanır (model sütununa '(yedek, AG yok)' eklenir).
    """
    from . import kira as _kira
    hedef = Path(yol) if yol else _kira.KIRA_CSV
    if hedef.exists():
        t = pd.read_csv(hedef)
        aciklama = f"dosya: {hedef.name}"
    elif yol is not None:
        raise HesapHatasi(f"Kira dosyası yok: {hedef}")
    elif yedek:
        print(f"UYARI: {hedef} yok; AutoGluon'suz taban çizgisi kira tablosu yedek olarak hesaplanıyor.",
              file=sys.stderr)
        sonuc, oof = _kira.deney_calistir(ag=False, yaz=False, ilerleme=lambda *a, **k: None)
        t = _kira.tablo_uret(sonuc=sonuc, oof=oof, yaz=False)
        t["model"] = np.where(t["kaynak"] == "model", t["model"].astype(str) + " (yedek, AG yok)", t["model"])
        aciklama = "yedek: AutoGluon'suz taban çizgisi (cikti/kira_81_il.csv yok)"
    else:
        raise HesapHatasi(f"Kira dosyası yok: {hedef}")
    gerekli = {"plaka", "kira_m2", "alt90", "ust90", "kaynak", "model"}
    if not gerekli <= set(t.columns):
        raise HesapHatasi(f"Kira tablosunda eksik sütunlar: {sorted(gerekli - set(t.columns))}")
    if "il" not in t.columns:
        t["il"] = t["plaka"].map(_anahtar.il_adi)
    t = t.sort_values("plaka").reset_index(drop=True)
    if len(t) != 81 or t["plaka"].tolist() != list(range(1, 82)):
        raise HesapHatasi("Kira tablosu 81 ilin hepsini (plaka 1..81, tekil) içermeli")
    return t, aciklama


# ---------------------------------------------------------------------------------------------
# Hesap
# ---------------------------------------------------------------------------------------------
def _sepet_uret(kira_m2: pd.Series, plaka: pd.Series, **kw) -> tuple[pd.DataFrame, pd.DataFrame]:
    return _sepet.il_sepeti(pd.DataFrame({"plaka": plaka.to_numpy(), "kira_m2": kira_m2.to_numpy(float)}),
                            KISI_SAYISI_V1, **kw)


def hesapla(kira: pd.DataFrame, kisi_sayisi: int = KISI_SAYISI_V1, *, fiyatlar=None, bsgp=None, tufe=None,
            cfg: dict | None = None, brut_hassasiyet: float = 0.01,
            hane_tipi: str = "y1c0") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Kira tablosundan 81 il için net ve brüt maaş.

    Döner: (sonuc, dokum). sonuc: SONUC_SUTUNLARI sütunları (HAM, yuvarlanmamış), 81 satır, plakaya göre sıralı.
    dokum: uzun biçim (plaka, il, kalem, grup, tutar_tl, yontem).
    kisi_sayisi != 1: NotImplementedError (hane için hane_tipi). hane_tipi != 'y1c0': o hane tipinin sepeti; brut_aylik
    TEK gelirli brüttür (iki eşit gelir brütü gecim81.hane.hane_tablosu'ndadır).
    """
    if kisi_sayisi != KISI_SAYISI_V1:
        raise NotImplementedError("kisi_sayisi yalnızca 1; hane (çok kişi) için hane_tipi kullanın (gecim81.hane).")
    kw = dict(fiyatlar=fiyatlar, bsgp=bsgp, tufe=tufe, cfg=cfg, hane_tipi=hane_tipi)
    uzun, genis = _sepet_uret(kira["kira_m2"], kira["plaka"], **kw)
    # Kira aralığı: kira tahmininin uçları x küçük daire priminin uçları (prim 'yok' iken 1,0; en geniş zarf)
    _, genis_alt = _sepet_uret(kira["alt90"], kira["plaka"], prim_ucu="alt", **kw)
    _, genis_ust = _sepet_uret(kira["ust90"], kira["plaka"], prim_ucu="ust", **kw)

    k = kira.set_index("plaka")
    g = genis.set_index("plaka")
    ak = _anahtar.anahtar().set_index("plaka")
    cikis = pd.DataFrame(index=g.index)
    cikis["plaka"] = g.index
    cikis["il"] = g["il"]
    cikis["ibbs2"] = ak.loc[g.index, "ibbs2_kodu"]
    for s in ["kira", "gida", "ulasim", "giyim", "ev_esyasi_bakim", "saglik", "iletisim", "sosyal_kultur",
              "kisisel_bakim_cesitli", "egitim", "aidat", "elektrik", "dogalgaz", "su"]:
        cikis[s] = g[s]
    cikis["enerji_su"] = g["elektrik"] + g["dogalgaz"] + g["su"]
    cikis["ara_toplam"] = g["ara_toplam_tl"]
    cikis["net_aylik"] = g["net_ihtiyac_tl"]
    cikis["beklenmedik"] = g["net_ihtiyac_tl"] - g["ara_toplam_tl"]
    cikis["net_alt90"] = genis_alt.set_index("plaka")["net_ihtiyac_tl"]
    cikis["net_ust90"] = genis_ust.set_index("plaka")["net_ihtiyac_tl"]
    cikis["kira_m2"] = k.loc[g.index, "kira_m2"].to_numpy(float)
    cikis["kira_kaynagi"] = k.loc[g.index, "kaynak"].to_numpy()
    cikis["kira_modeli"] = k.loc[g.index, "model"].to_numpy()
    cikis["kira_payi"] = cikis["kira"] / cikis["net_aylik"]

    # Brütleştirme: net_aylik yıllık ortalama net hedefidir (12 ay aynı brüt maaş; vergi.py).
    br = lambda s: np.array([_vergi.brutlestir(float(v), brut_hassasiyet) for v in s])   # noqa: E731
    cikis["brut_aylik"] = br(cikis["net_aylik"])
    cikis["brut_alt90"] = br(cikis["net_alt90"])
    cikis["brut_ust90"] = br(cikis["net_ust90"])
    cikis["isveren_maliyeti"] = [_vergi.isveren_maliyeti(float(b)) for b in cikis["brut_aylik"]]
    cikis = cikis.reset_index(drop=True)[SONUC_SUTUNLARI]
    return cikis, uzun


def sunum_tablosu(sonuc: pd.DataFrame) -> pd.DataFrame:
    """Tutar sütunları 10 TL'ye yuvarlı kopya (kira_payi ve kira_m2 yuvarlanmaz)."""
    s = sonuc.copy()
    for c in YUVARLANACAK:
        s[c] = yuvarla(s[c])
    return s


def csv_tablosu(sonuc: pd.DataFrame) -> pd.DataFrame:
    """CSV: ham sütunlar aynen; yanlarına <ad>_10 (10 TL yuvarlı) sütunları eklenir."""
    s = sonuc.copy()
    for c in ["net_aylik", "brut_aylik", "isveren_maliyeti", "net_alt90", "net_ust90", "brut_alt90", "brut_ust90"]:
        s[c + "_10"] = yuvarla(s[c])
    return s


# ---------------------------------------------------------------------------------------------
# Yazım
# ---------------------------------------------------------------------------------------------
NOTLAR = [
    "Net = [kira + aidat + enerji/su + gıda + diğer kalemler] x 1,05 (beklenmedik gider payı).",
    "Brüt: net değer yıllık ortalama net hedefi sayılır; 2026 vergi-SGK kurallarıyla (config/vergi_2026.yaml) "
    "12 ay aynı brüt maaş için hesaplanır.",
    "Sunum sayfasındaki tutarlar 10 TL'ye yuvarlıdır; ham değerler 'Ham' sayfasında ve CSV dosyasındadır.",
    "net_alt90 / net_ust90: kira tahmininin %90 aralığının uçlarıyla yeniden hesaplanan net. "
    "Gözlenen 74 ilde (kira_kaynagi=TCMB) aralık sıfırdır.",
    "Kirası model tahmini olan 7 ilde (kira_kaynagi=model) tek net rakamı yerine net_alt90 / net_ust90 aralığı esas "
    "alınmalıdır; satış fiyatı olmayan 5 ilde kira modeli seçimi (AG2 / B3) neti en çok yaklaşık 1.100 TL oynatır "
    "(docs/KARSILASTIRMA.md 6.1).",
    "Tek kişi, 1+1 yaklaşık 50 m2 ev, yeni kiracı. Ayrıntı: docs/SEPET_YONTEMI.md, docs/KARSILASTIRMA.md.",
]


def yaz(sonuc: pd.DataFrame, dokum: pd.DataFrame, dizin: Path | str = CIKTI_DIZINI) -> dict[str, Path]:
    dizin = Path(dizin)
    dizin.mkdir(parents=True, exist_ok=True)
    yol = {"csv": dizin / "maas_81_il.csv", "xlsx": dizin / "maas_81_il.xlsx", "dokum": dizin / "kalem_dokumu.csv"}
    csv_tablosu(sonuc).to_csv(yol["csv"], index=False, encoding="utf-8")
    d = dokum.copy()
    d["tutar_tl_10"] = yuvarla(d["tutar_tl"])
    d.to_csv(yol["dokum"], index=False, encoding="utf-8")
    with pd.ExcelWriter(yol["xlsx"], engine="openpyxl") as w:
        sunum_tablosu(sonuc).to_excel(w, sheet_name="Sunum (10 TL)", index=False)
        sonuc.to_excel(w, sheet_name="Ham", index=False)
        pd.DataFrame({"not": NOTLAR}).to_excel(w, sheet_name="Notlar", index=False)
        for ad in ("Sunum (10 TL)", "Ham"):
            ws = w.sheets[ad]
            ws.freeze_panes = "C2"
            for i, c in enumerate(sonuc.columns, start=1):
                harf = ws.cell(row=1, column=i).column_letter
                ws.column_dimensions[harf].width = max(10, min(24, len(c) + 2))
    return yol


def calistir(kira_csv: Path | str | None = None, fiyat: Path | str | None = None,
             dizin: Path | str = CIKTI_DIZINI, yaz_dosya: bool = True) -> dict:
    kira, kira_aciklama = kira_oku(kira_csv)
    fiyatlar = _sepet.ek_fiyatlari_oku(fiyat) if fiyat else None
    sonuc, dokum = hesapla(kira, fiyatlar=fiyatlar)
    yollar = yaz(sonuc, dokum, dizin) if yaz_dosya else {}
    return {"sonuc": sonuc, "dokum": dokum, "kira": kira, "kira_kaynagi": kira_aciklama, "yollar": yollar}


def ozet_metni(sonuc: pd.DataFrame, plakalar=(34, 6, 35, 4, 30)) -> str:
    """Konsol özeti: seçilen illerin net/brüt ve kalem dökümü (10 TL yuvarlı)."""
    s = sunum_tablosu(sonuc).set_index("plaka")
    sat = []
    for p in plakalar:
        r = s.loc[p]
        sat.append(f"{r['il']:<10} net {r['net_aylik']:>8,.0f}  brüt {r['brut_aylik']:>8,.0f}  kira {r['kira']:>7,.0f}  "
                   f"gıda {r['gida']:>7,.0f}  enerji-su {r['enerji_su']:>6,.0f}  ulaşım {r['ulasim']:>6,.0f}  "
                   f"diğer {r['giyim'] + r['ev_esyasi_bakim'] + r['saglik'] + r['iletisim'] + r['sosyal_kultur'] + r['kisisel_bakim_cesitli'] + r['egitim'] + r['aidat']:>7,.0f}")
    return "\n".join(sat)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="81 il için minimum net ve brüt maaş hesabı")
    ap.add_argument("--kira-csv", help="kira tablosu (varsayılan cikti/kira_81_il.csv)")
    ap.add_argument("--fiyat", help="gıda/su fiyat CSV'si (varsayılan data/gida_fiyat.csv)")
    ap.add_argument("--cikti", default=str(CIKTI_DIZINI), help="çıktı dizini")
    a = ap.parse_args(argv)
    try:
        s = calistir(a.kira_csv, a.fiyat, a.cikti)
    except (HesapHatasi, _sepet.SepetHatasi) as e:
        print("HATA:", e, file=sys.stderr)
        return 1
    print(f"Kira kaynağı: {s['kira_kaynagi']}")
    print(ozet_metni(s["sonuc"]))
    for y in s["yollar"].values():
        print("yazıldı:", y)
    return 0


if __name__ == "__main__":
    sys.exit(main())
