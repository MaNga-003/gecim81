"""Küçük daire kira primi: karar kuralının makineyle değerlendirilmesi, duyarlılık ve etki tabloları.

Kural ve gerekçe: docs/KUCUK_DAIRE_KIRA.md bölüm 3 (maaş sonuçları hesaplanmadan önce, kanıt toplandıktan sonra yazıldı). Bu modül o kuralı veri
dosyalarından (data/kucuk_daire_prim.csv, data/kucuk_daire_taban_kontrol.csv) birebir uygular:

    Ö1 yön ve güven aralığı : kaynağın 50 m2 eşdeğeri satırlarında oran_alt > 1,0
    Ö2 güncellik            : son ölçüm dönemi ile hedef dönem (2026-3Ç) arası <= 36 ay
    Ö3 TCMB tabanı ölçülmüş : tüm konutlar tabanı TCMB ile >= 10 ilde karşılaştırılmış, her ilde 0,75-1,25, ortanca 1 +- 0,15
    Ö4 iki bağımsız kaynak  : Ö1-Ö3'ü sağlayan en az 2 bağımsız kaynak
    Ö5 veri türü            : kullanılabilir kaynaklardan biri sözleşme/değerleme ya da n >= 500 yayımlanmış

Hepsi sağlanırsa prim uygulanır, değilse uygulanmaz (yalnızca duyarlılık). Hiçbir dış maaş rakamı (Türk-İş, asgari
ücret, SGK) bu karara girmez.

Çalıştırma (proje kökünden; önce `hesapla`):
    PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.kucuk_daire          # karar, duyarlılık ve etki CSV'leri
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import CIKTI_DIZINI
from . import kucuk_daire_veri as _veri

KARAR_CSV = CIKTI_DIZINI / "kucuk_daire_karar.csv"
DUYARLILIK_CSV = CIKTI_DIZINI / "kucuk_daire_duyarlilik.csv"
ETKI_CSV = CIKTI_DIZINI / "kucuk_daire_etkisi.csv"
ONCEKI_CSV = CIKTI_DIZINI / "kucuk_daire_oncesi_maas.csv"
MAAS_CSV = CIKTI_DIZINI / "maas_81_il.csv"

# Kural sabitleri (docs/KUCUK_DAIRE_KIRA.md bölüm 3; maaş sonuçlarından önce, kanıt toplandıktan sonra yazıldı; ayar için değiştirilmez)
HEDEF_DONEM = (2026, 9)          # 2026-3Ç, çeyreğin son ayı
EN_COK_AY = 36                   # Ö2
MIN_KONTROL_IL = 10              # Ö3
KONTROL_ARALIK = (0.75, 1.25)    # Ö3 her il
KONTROL_ORTANCA_SAPMA = 0.15     # Ö3 il ortancası 1 +- 0,15
MIN_KAYNAK = 2                   # Ö4
MIN_N = 500                      # Ö5
DUYARLILIK_PRIMLERI = (1.10, 1.20, 1.30)
ANKARA = 6
ISTANBUL, IZMIR, AGRI = 34, 35, 4

_DONEM_CEYREK = re.compile(r"^(\d{4})-([1-4])Ç$")
_DONEM_YIL = re.compile(r"^(\d{4})$")
_SOZLESME_DEGERLEME = re.compile(r"sözleşme|degerleme|değerleme", re.I)


class KucukDaireHatasi(ValueError):
    pass


# --------------------------------------------------------------------------------------------
# Kural
# --------------------------------------------------------------------------------------------
def kaynak_grubu(kaynak: str) -> str:
    """Satırın bağımsız veri üretim süreci: aynı kaynağın dönemleri ve türetilmiş satırları tek grup."""
    k = kaynak.strip().lower()
    if k.startswith("endeksa"):
        return "endeksa_ilan"
    if k.startswith("yayar"):
        return "hbs_anket"
    return "diger: " + kaynak.strip()


def donem_ayi(donem) -> int | None:
    """'2019-4Ç' -> 2019*12+12 (çeyreğin son ayı); '2017' -> yılın son ayı; çözülemeyen -> None."""
    d = str(donem).strip()
    m = _DONEM_CEYREK.match(d)
    if m:
        return int(m.group(1)) * 12 + int(m.group(2)) * 3
    m = _DONEM_YIL.match(d)
    if m:
        return int(m.group(1)) * 12 + 12
    return None


def _taban_ozet(kontrol: pd.DataFrame) -> dict:
    o = kontrol["endeksa_tcmb_orani"].dropna().astype(float)
    return {"n_il": int(len(o)),
            "min": float(o.min()) if len(o) else float("nan"),
            "max": float(o.max()) if len(o) else float("nan"),
            "ortanca": float(o.median()) if len(o) else float("nan")}


# Taban kontrol dosyasının ait olduğu kaynak grubu (dosya Endeksa/TCMB oranıdır)
KONTROL_KAYNAGI = "endeksa_ilan"


def kaynak_degerlendir(prim: pd.DataFrame, kontrol: pd.DataFrame | dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Kaynak grubu başına Ö1-Ö3 ve kullanılabilirlik. Doğrulanamayan satırlar kaynak sayılmaz.

    kontrol: tek DataFrame (data/kucuk_daire_taban_kontrol.csv; KONTROL_KAYNAGI'na aittir) ya da {kaynak_grubu: DataFrame}.
    Taban kontrolü olmayan kaynak Ö3'ü sağlayamaz.
    """
    kontroller = kontrol if isinstance(kontrol, dict) else {KONTROL_KAYNAGI: kontrol}
    p = prim.copy()
    p["grup"] = p["kaynak"].map(kaynak_grubu)
    sayilan = p[p["guvenilirlik"].isin(["orta", "dusuk"])]
    hedef = HEDEF_DONEM[0] * 12 + HEDEF_DONEM[1]
    satir = []
    for g, d in sayilan.groupby("grup", sort=False):
        e50 = d[d["kapsam"].str.contains("50 m2 eşdeğeri", regex=False)]
        if e50.empty:
            raise KucukDaireHatasi(f"{g}: 50 m2 eşdeğeri satır yok (kural bu satırlara bakar)")
        alt = float(e50["oran_alt"].min())
        ust = float(e50["oran_ust"].max())
        nokta = float(e50.sort_values("donem")["oran"].iloc[-1])
        aylar = [donem_ayi(x) for x in e50["donem"]]
        son = max(a for a in aylar if a is not None) if any(a is not None for a in aylar) else None
        yas = None if son is None else hedef - son
        if g in kontroller:
            t = _taban_ozet(kontroller[g])
        else:
            t = {"n_il": 0, "min": float("nan"), "max": float("nan"), "ortanca": float("nan")}
        n = d["n"].dropna()
        n_max = float(n.max()) if len(n) else float("nan")
        sozlesme = bool(d["yontem"].astype(str).str.contains(_SOZLESME_DEGERLEME).any())
        o1 = alt > 1.0
        o2 = yas is not None and yas <= EN_COK_AY
        o3 = (t["n_il"] >= MIN_KONTROL_IL and t["min"] >= KONTROL_ARALIK[0] and t["max"] <= KONTROL_ARALIK[1]
              and abs(t["ortanca"] - 1.0) <= KONTROL_ORTANCA_SAPMA)
        satir.append({
            "kaynak_grubu": g, "oran": nokta, "oran_alt": alt, "oran_ust": ust, "yas_ay": yas,
            "n_il_taban_kontrol": t["n_il"], "taban_min": t["min"], "taban_max": t["max"], "taban_ortanca": t["ortanca"],
            "n": n_max, "sozlesme_ya_da_degerleme": sozlesme,
            "O1_alt_uc_1_ustu": bool(o1), "O2_guncel": bool(o2), "O3_taban_olculmus": bool(o3),
            "kullanilabilir": bool(o1 and o2 and o3),
            "veri_turu_yeterli": bool(sozlesme or (n_max >= MIN_N)),
        })
    return pd.DataFrame(satir)


def karar_ver(prim: pd.DataFrame | None = None, kontrol: pd.DataFrame | dict[str, pd.DataFrame] | None = None) -> dict:
    """Kuralı uygular. Döner: {'kaynaklar': DataFrame, 'kosullar': {Ö1..Ö5 + ...}, 'uygula': bool, 'oran': ...}."""
    prim = pd.read_csv(_veri.PRIM_CSV, encoding="utf-8-sig") if prim is None else prim
    kontrol = pd.read_csv(_veri.KONTROL_CSV, encoding="utf-8-sig") if kontrol is None else kontrol
    k = kaynak_degerlendir(prim, kontrol)
    kul = k[k["kullanilabilir"]]
    kosullar = {
        "O1_kaynak_alt_uc_1_ustu": bool(len(k) > 0 and k["O1_alt_uc_1_ustu"].all()),
        "O2_kaynak_guncel": bool(len(k) > 0 and k["O2_guncel"].all()),
        "O3_kaynak_taban_olculmus": bool(len(k) > 0 and k["O3_taban_olculmus"].all()),
        "O4_iki_bagimsiz_kullanilabilir_kaynak": bool(len(kul) >= MIN_KAYNAK and (kul["oran"] > 1.0).all()),
        "O5_veri_turu": bool(len(kul) > 0 and kul["veri_turu_yeterli"].any()),
    }
    # Ö1-Ö3 küme düzeyinde bilgi amaçlıdır; kural kaynak düzeyinde işler (Ö4: yeterince kullanılabilir kaynak)
    uygula = bool(kosullar["O4_iki_bagimsiz_kullanilabilir_kaynak"] and kosullar["O5_veri_turu"])
    sonuc = {"kaynaklar": k, "kosullar": kosullar, "uygula": uygula, "oran": None}
    if uygula:
        sonuc["oran"] = {"oran": float(kul["oran"].min()), "alt": float(kul["oran_alt"].min()),
                         "ust": float(kul["oran_ust"].max())}
    return sonuc


def karar_tablosu(karar: dict) -> pd.DataFrame:
    """cikti/kucuk_daire_karar.csv: kaynak başına satırlar ve küme koşulları (okunur uzun biçim)."""
    satir = []
    for r in karar["kaynaklar"].to_dict("records"):
        for ad in ("oran", "oran_alt", "oran_ust", "yas_ay", "n_il_taban_kontrol", "taban_min", "taban_max",
                   "taban_ortanca", "n", "O1_alt_uc_1_ustu", "O2_guncel", "O3_taban_olculmus", "kullanilabilir",
                   "veri_turu_yeterli"):
            satir.append({"duzey": "kaynak", "ad": r["kaynak_grubu"], "olcut": ad, "deger": r[ad]})
    for ad, v in karar["kosullar"].items():
        satir.append({"duzey": "kume", "ad": "kural", "olcut": ad, "deger": v})
    satir.append({"duzey": "karar", "ad": "kural", "olcut": "prim_uygulanir", "deger": karar["uygula"]})
    return pd.DataFrame(satir)


# --------------------------------------------------------------------------------------------
# Duyarlılık ve etki
# --------------------------------------------------------------------------------------------
def prim_cfg(cfg: dict, oran: float, alt: float | None = None, ust: float | None = None) -> dict:
    """cfg'nin kopyası; ulusal tek oran (varsayılan alt = ust = oran)."""
    c = {**cfg, "konut": {**cfg["konut"]}}
    c["konut"]["kucuk_daire_primi"] = {"yontem": "ulusal",
                                       "ulusal": {"oran": oran, "alt": oran if alt is None else alt,
                                                  "ust": oran if ust is None else ust}}
    return c


def duyarlilik(kira: pd.DataFrame | None = None, fiyatlar=None, cfg: dict | None = None,
               kaynak_oranlari: pd.DataFrame | None = None) -> pd.DataFrame:
    """Ulusal prim 1,10 / 1,20 / 1,30 (ve kaynakların kendi oranları) için Ankara ve ulusal ortanca net/brüt.

    Taban, config yöntemi ne olursa olsun `yok` ile hesaplanır (karşılaştırma tabanı = primsiz hesap). Senaryolar
    HESABA GİRMEZ (karar 'uygulanmaz' ise); yalnızca primin ne kadar oynatacağını gösterir.
    """
    from . import hesapla as _h
    from . import sepet as _s
    kira = _h.kira_oku()[0] if kira is None else kira
    cfg = _s.yukle_config() if cfg is None else cfg
    taban_cfg = {**cfg, "konut": {**cfg["konut"], "kucuk_daire_primi": {"yontem": "yok"}}}
    taban, _ = _h.hesapla(kira, fiyatlar=fiyatlar, cfg=taban_cfg)
    satirlar = [("taban", "Prim yok (taban)", 1.0, taban)]
    for p in DUYARLILIK_PRIMLERI:
        s, _ = _h.hesapla(kira, fiyatlar=fiyatlar, cfg=prim_cfg(cfg, p))
        satirlar.append((f"prim_{str(p).replace('.', '_')}", f"Ulusal prim {str(p).replace('.', ',')}", p, s))
    if kaynak_oranlari is None:
        kaynak_oranlari = karar_ver()["kaynaklar"]
    for r in kaynak_oranlari.to_dict("records"):
        s, _ = _h.hesapla(kira, fiyatlar=fiyatlar, cfg=prim_cfg(cfg, r["oran"]))
        satirlar.append((f"kaynak_{r['kaynak_grubu']}", f"Kaynağın kendi oranı ({r['kaynak_grubu']}, {r['oran']:.3f})".replace(".", ",", 1),
                         float(r["oran"]), s))
    b = taban.set_index("plaka")
    out = []
    for kod, ac, p, s in satirlar:
        s = s.set_index("plaka")
        out.append({"kod": kod, "aciklama": ac, "prim": p,
                    "ankara_kira": float(s.loc[ANKARA, "kira"]), "ankara_net": float(s.loc[ANKARA, "net_aylik"]),
                    "ankara_brut": float(s.loc[ANKARA, "brut_aylik"]),
                    "ulusal_ortanca_net": float(s["net_aylik"].median()),
                    "ulusal_ortanca_brut": float(s["brut_aylik"].median()),
                    "ankara_net_fark_tl": float(s.loc[ANKARA, "net_aylik"] - b.loc[ANKARA, "net_aylik"]),
                    "ortanca_net_fark_tl": float(s["net_aylik"].median() - b["net_aylik"].median())})
    d = pd.DataFrame(out)
    d["ankara_net_fark_pct"] = d["ankara_net_fark_tl"] / float(b.loc[ANKARA, "net_aylik"]) * 100
    d["ortanca_net_fark_pct"] = d["ortanca_net_fark_tl"] / float(b["net_aylik"].median()) * 100
    return d


def etki_tablosu(onceki_csv: Path | str = ONCEKI_CSV, yeni_csv: Path | str = MAAS_CSV) -> pd.DataFrame:
    """İl başına eski/yeni kira, net, brüt ve fark (cikti/kucuk_daire_etkisi.csv)."""
    onc = pd.read_csv(onceki_csv).set_index("plaka")
    yen = pd.read_csv(yeni_csv).set_index("plaka")
    if not onc.index.equals(yen.index):
        raise KucukDaireHatasi("önceki ve yeni maaş tablosunun plakaları aynı değil")
    o = pd.DataFrame({"plaka": onc.index, "il": onc["il"].to_numpy()}).set_index("plaka")
    for ad, kol in (("kira", "kira"), ("net", "net_aylik"), ("brut", "brut_aylik")):
        o[f"{ad}_eski"] = onc[kol]
        o[f"{ad}_yeni"] = yen[kol]
        o[f"{ad}_fark"] = yen[kol] - onc[kol]
    o["kira_fark_pct"] = o["kira_fark"] / o["kira_eski"] * 100
    o["net_fark_pct"] = o["net_fark"] / o["net_eski"] * 100
    o["net_alt90_eski"] = onc["net_alt90"]
    o["net_alt90_yeni"] = yen["net_alt90"]
    o["net_ust90_eski"] = onc["net_ust90"]
    o["net_ust90_yeni"] = yen["net_ust90"]
    return o.reset_index()


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Küçük daire kira primi: karar, duyarlılık, etki")
    ap.add_argument("--karar-yaz", action="store_true", help="yalnızca kararı değerlendir ve yaz (cikti/kucuk_daire_karar.csv)")
    a = ap.parse_args(argv)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    k = karar_ver()
    karar_tablosu(k).to_csv(KARAR_CSV, index=False, encoding="utf-8")
    print(k["kaynaklar"].T.to_string())
    print("koşullar:", k["kosullar"])
    print("KARAR: prim", "UYGULANIR" if k["uygula"] else "UYGULANMAZ", k["oran"] or "")
    print("yazıldı:", KARAR_CSV)
    if a.karar_yaz:
        return 0
    d = duyarlilik(kaynak_oranlari=k["kaynaklar"])
    d.to_csv(DUYARLILIK_CSV, index=False, encoding="utf-8")
    print(d.round(1).to_string(index=False))
    print("yazıldı:", DUYARLILIK_CSV)
    if ONCEKI_CSV.exists() and MAAS_CSV.exists():
        e = etki_tablosu()
        e.to_csv(ETKI_CSV, index=False, encoding="utf-8")
        print("yazıldı:", ETKI_CSV)
    return 0


if __name__ == "__main__":
    sys.exit(main())
