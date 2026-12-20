"""Duyarlılık ölçümü: varsayımlar değişince Ankara ve ulusal ortanca net maaş ne kadar oynar?

Çalıştırma: karsilastir modülü docs/KARSILASTIRMA.md içine yazar; tek başına:
    PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.duyarlilik

Her senaryo gerçek sepet hattını (sepet.il_sepeti) yeniden çalıştırır; sonuç elle ölçekleme değildir. Yalnızca NET
(x1,05 dahil, brütleştirme öncesi) hesaplanır. Senaryolar HESABA GİRMEZ; sonucun ne kadar oynayabileceğini gösterir.

Senaryolar:
    kira -%10 / +%10         : kira_m2 x 0,9 / x 1,1 (aidat sabit)
    gıda -%10 / +%10         : 30 gıda kaleminin ulusal fiyatı x 0,9 / x 1,1. Göreli kalemler (giyim, ulaşım, ...)
                               gıda TL'sine çapalı olduğu için onlar da oynar (sepet.py başlığı); su fiyatı sabit.
    gıda -%10 / +%10 (yalnız gıda kalemi): göreli kalemler taban değerinde kalır.
    ulaşım oranı 0,383       : config 'alternatif_dilim_duyarlilik' (1. ve 2. %20 ortalaması) ulaşım/gıda oranı;
                               taban oran 0,494 (2. %20, 2023-25) HBS dosyasından hesaplanır.
    gıda P25 / P75           : 30 gıda kaleminin HER BİRİ aynı anda kendi P25 (P75) fiyatına çekilir
                               (data/gida_fiyat_detay.csv). Uç senaryodur: tüm kalemlerin aynı anda alt (üst) çeyrekte
                               olması nadirdir. Su sabit.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

from . import CIKTI_DIZINI, VERI_DIZINI
from . import sepet as _sepet

ANKARA = 6
DETAY_YOLU = VERI_DIZINI / "gida_fiyat_detay.csv"
ULASIM_ORANI_ALT = 0.383        # görev tanımı; config'teki 0,3828 değerinin 3 hane yuvarlısı
DUYARLILIK_CSV = CIKTI_DIZINI / "duyarlilik.csv"
KIRA_MODELI_CSV = CIKTI_DIZINI / "kira_modeli_etkisi.csv"


def _kira_oku(kira: pd.DataFrame | None) -> pd.DataFrame:
    if kira is not None:
        return kira
    from .hesapla import kira_oku
    return kira_oku()[0]


def _net(kira_m2: pd.Series, plaka: pd.Series, fiyatlar, oran_ustune_yaz=None, cfg=None) -> pd.DataFrame:
    """sepet.il_sepeti'nin geniş tablosu (plaka, gida, ulasim, ara_toplam_tl, net_ihtiyac_tl, ...)."""
    kt = pd.DataFrame({"plaka": plaka.to_numpy(), "kira_m2": kira_m2.to_numpy(float)})
    return _sepet.il_sepeti(kt, fiyatlar=fiyatlar, oran_ustune_yaz=oran_ustune_yaz, cfg=cfg)[1]


def fiyat_tablosu(fiyatlar=None) -> pd.DataFrame:
    """Taban ulusal fiyat tablosu (id, fiyat_tl, birim, ...). Verilmezse data/gida_fiyat.csv."""
    if fiyatlar is None:
        return _sepet.ek_fiyatlari_oku()
    if isinstance(fiyatlar, pd.DataFrame):
        return fiyatlar.copy()
    return pd.DataFrame({"id": list(fiyatlar), "fiyat_tl": list(fiyatlar.values())})


def gida_kimlikleri(cfg: dict | None = None) -> list[str]:
    cfg = cfg or _sepet.yukle_config()
    return [k["id"] for k in cfg["gida"]["kalemler"]]


def _gida_carp(f: pd.DataFrame, carpan: float, kimlikler: list[str]) -> pd.DataFrame:
    g = f.copy()
    m = g["id"].isin(kimlikler)
    g.loc[m, "fiyat_tl"] = g.loc[m, "fiyat_tl"] * carpan
    return g


def _gida_ceyrek(f: pd.DataFrame, sutun: str, kimlikler: list[str], detay: pd.DataFrame) -> pd.DataFrame:
    d = detay.set_index("id")[sutun]
    eksik = [i for i in kimlikler if i not in d.index or not np.isfinite(d[i])]
    if eksik:
        raise ValueError(f"{DETAY_YOLU.name}: {sutun} değeri olmayan gıda kalemleri: {eksik}")
    g = f.copy()
    m = g["id"].isin(kimlikler)
    g.loc[m, "fiyat_tl"] = g.loc[m, "id"].map(d).to_numpy(float)
    return g


def senaryolar(kira: pd.DataFrame | None = None, fiyatlar=None, detay: pd.DataFrame | None = None,
               cfg: dict | None = None) -> pd.DataFrame:
    """Taban ve duyarlılık senaryoları. Sütunlar: kod, aciklama, ankara_net, ulusal_ortanca_net, ankara_fark_pct,
    ulusal_fark_pct, ankara_fark_tl, ulusal_fark_tl. 'ulusal ortanca' 81 ilin net maaşlarının ortancasıdır
    (nüfus ağırlıksız)."""
    kira = _kira_oku(kira)
    cfg = cfg or _sepet.yukle_config()
    f = fiyat_tablosu(fiyatlar)
    gk = gida_kimlikleri(cfg)
    if detay is None:
        detay = pd.read_csv(DETAY_YOLU, encoding="utf-8-sig")
    km2, pl = kira["kira_m2"], kira["plaka"]

    taban = _net(km2, pl, f, cfg=cfg)
    taban_net = taban.set_index("plaka")["net_ihtiyac_tl"]
    carp = float(cfg["parametreler"]["beklenmedik_gider_carpani"])

    def ozet(kod: str, aciklama: str, net: pd.Series) -> dict:
        return {"kod": kod, "aciklama": aciklama, "ankara_net": float(net.loc[ANKARA]),
                "ulusal_ortanca_net": float(net.median())}

    satir = [ozet("taban", "Taban", taban_net)]
    for ad, c in (("-%10", 0.9), ("+%10", 1.1)):
        satir.append(ozet(f"kira{ad}", f"Kira {ad} (kira_m2 x {str(c).replace('.', ',')})",
                          _net(km2 * c, pl, f, cfg=cfg).set_index("plaka")["net_ihtiyac_tl"]))
    for ad, c in (("-%10", 0.9), ("+%10", 1.1)):
        satir.append(ozet(f"gida{ad}", f"Gıda fiyatları {ad} (göreli kalemler gıdaya çapalı, onlar da oynar)",
                          _net(km2, pl, _gida_carp(f, c, gk), cfg=cfg).set_index("plaka")["net_ihtiyac_tl"]))
    t = taban.set_index("plaka")
    for ad, c in (("-%10", 0.9), ("+%10", 1.1)):
        ara = t["ara_toplam_tl"] + t["gida"] * (c - 1.0)
        satir.append(ozet(f"gida_yalniz{ad}", f"Yalnız gıda kalemi {ad} (göreli kalemler taban değerinde)", ara * carp))
    oran_taban = _sepet.gorece_oranlar(cfg)["ulasim"]
    satir.append(ozet("ulasim_0383", f"Ulaşım/gıda oranı {str(ULASIM_ORANI_ALT).replace('.', ',')} "
                                     f"(taban {str(round(oran_taban, 3)).replace('.', ',')})",
                      _net(km2, pl, f, oran_ustune_yaz={"ulasim": ULASIM_ORANI_ALT}, cfg=cfg)
                      .set_index("plaka")["net_ihtiyac_tl"]))
    for ad, sutun in (("P25", "p25"), ("P75", "p75")):
        satir.append(ozet(f"gida_{ad}", f"Gıda: 30 kalemin hepsi kendi {ad} fiyatında",
                          _net(km2, pl, _gida_ceyrek(f, sutun, gk, detay), cfg=cfg).set_index("plaka")["net_ihtiyac_tl"]))
    d = pd.DataFrame(satir)
    b = d.iloc[0]
    d["ankara_fark_tl"] = d["ankara_net"] - b["ankara_net"]
    d["ulusal_fark_tl"] = d["ulusal_ortanca_net"] - b["ulusal_ortanca_net"]
    d["ankara_fark_pct"] = d["ankara_fark_tl"] / b["ankara_net"] * 100
    d["ulusal_fark_pct"] = d["ulusal_fark_tl"] / b["ulusal_ortanca_net"] * 100
    return d


def kira_modeli_etkisi(kira: pd.DataFrame | None = None, fiyatlar=None, cfg: dict | None = None) -> pd.DataFrame:
    """Satış fiyatı olmayan model-tahminli illerde kira modeli seçiminin (seçilen AG2 ya da B3) net maaşa etkisi.

    Seçim kuralı bu illerde AG2'yi seçti (ortanca hata farkı yalnız ~0,11 puan; docs/KIRA_DENEYI.md bölüm 5). Burada
    aynı illerin kirası B3 (ridge, satış yok) ile de tahmin edilir ve sepet hattı iki kirayla çalıştırılır. Sütunlar:
    plaka, il, secilen_model, kira_m2_secilen, kira_m2_b3, net_secilen, net_b3, net_fark_tl (B3 - seçilen),
    net_alt90, net_ust90 (kira %90 aralığıyla). Hesaba girmez; yalnızca belirsizliği sayıyla gösterir.
    """
    from . import kira as _kira
    kira = _kira_oku(kira)
    cfg = cfg or _sepet.yukle_config()
    f = fiyat_tablosu(fiyatlar)
    secim = json.loads(_kira.SECIM_JSON.read_text(encoding="utf-8"))["secim"].get("satis_yok")
    if secim is None:
        return pd.DataFrame()
    plakalar = [int(p) for p in secim["iller"]]
    t = _kira.il_tablosu(_kira.son_ceyrek())
    gozlenen = t[t["kira_m2"].notna()].reset_index(drop=True)
    eksik = t[t["plaka"].isin(plakalar)].reset_index(drop=True)
    b3 = np.exp(_kira.taban_fonksiyonu("B3", "satis_yok")(gozlenen, eksik))
    k = kira.set_index("plaka")
    km2_b3 = k["kira_m2"].copy()
    km2_b3.loc[eksik["plaka"].astype(int)] = b3
    secilen = _net(kira["kira_m2"], kira["plaka"], f, cfg=cfg).set_index("plaka")["net_ihtiyac_tl"]
    alt = _net(kira["alt90"], kira["plaka"], f, cfg=cfg).set_index("plaka")["net_ihtiyac_tl"]
    ust = _net(kira["ust90"], kira["plaka"], f, cfg=cfg).set_index("plaka")["net_ihtiyac_tl"]
    net_b3 = _net(km2_b3.reset_index(drop=True), pd.Series(km2_b3.index), f, cfg=cfg).set_index("plaka")["net_ihtiyac_tl"]
    satir = []
    for r in eksik.itertuples():
        p = int(r.plaka)
        satir.append({"plaka": p, "il": r.il, "secilen_model": str(k.loc[p, "model"]),
                      "kira_m2_secilen": float(k.loc[p, "kira_m2"]), "kira_m2_b3": float(km2_b3.loc[p]),
                      "net_secilen": float(secilen.loc[p]), "net_b3": float(net_b3.loc[p]),
                      "net_fark_tl": float(net_b3.loc[p] - secilen.loc[p]),
                      "net_alt90": float(alt.loc[p]), "net_ust90": float(ust.loc[p])})
    return pd.DataFrame(satir)


def yaz(d: pd.DataFrame, yol: Path | str = DUYARLILIK_CSV) -> Path:
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    d.to_csv(yol, index=False, encoding="utf-8")
    return yol


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Duyarlılık senaryoları (cikti/duyarlilik.csv)")
    ap.add_argument("--kira-csv")
    ap.add_argument("--cikti", default=str(DUYARLILIK_CSV))
    a = ap.parse_args(argv)
    from .hesapla import kira_oku
    d = senaryolar(kira_oku(a.kira_csv)[0])
    print(d[["kod", "ankara_net", "ankara_fark_pct", "ulusal_ortanca_net", "ulusal_fark_pct"]].round(1).to_string(index=False))
    print("yazıldı:", yaz(d, a.cikti))
    return 0


if __name__ == "__main__":
    sys.exit(main())
