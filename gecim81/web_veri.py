"""Site veri dosyası: cikti/ dosyalarından tasarim/veri/gecim81.js üretir.

Çalıştırma (proje kökünden):
    PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.web_veri [--cikti YOL] [--tarih YYYY-AA-GG]

Girdiler: cikti/hane_81_il.csv (python -m gecim81.hane), cikti/maas_81_il.csv (python -m gecim81.hesapla),
config/kaynaklar.yaml (kaynaklar), config/hane.yaml (hane tipleri ve kaynakları), README.md > 'Bilinen sınırlar'.
Hiçbir değer burada hesaplanmaz ve hiçbir sayı yazılmaz: yalnızca çıktı dosyalarındaki sayılar yuvarlanıp biçimlenir.

Sözleşme (site ile üretici arasında): dosya TEK satır `window.GECIM81 = {...};` (file:// ile de açılsın diye JSON yerine JS).

    meta : surum, uretim_tarihi, veri_donemi, asgari_net, asgari_brut, ulusal_ortanca_tek_net,
           hane_tipleri [{id, yetiskin, cocuk, ad}] (10), kalem_adlari {10 anahtar}, kaynaklar [{ad, url}], sinirlar [metin]
    iller: 81 kayıt {plaka ('06'), ad, ibbs2, bolge_adi, kira_kaynagi ('TCMB'|'model'), kira_modeli, endeks,
           hane: {id: {net, net_alt90, net_ust90, brut_tek_gelir, brut_iki_gelir_kisi_basi (yetişkin=1 ise null),
                       isveren_maliyeti_tek, ev: {oda_tipi, m2}, kalemler: {10 anahtar}}}}

Tutarlar TL/ay, tam sayıya yuvarlı (en yakın tam sayı, yarımlar yukarı). `y1c0` değerleri cikti/maas_81_il.csv ile aynıdır
(net_aylik, brut_aylik, isveren_maliyeti, net_alt90, net_ust90); fark yalnızca yuvarlamadır. `endeks` = tek kişi net /
ulusal ortanca tek kişi net x 100 (ham değerlerle, bir ondalık). kira_modeli sözleşmedeki alanlara ek bir alandır (site
'Kira kaynağı' tablosunda kullanır).
"""
from __future__ import annotations

import argparse
import datetime
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from . import CIKTI_DIZINI, CONFIG_DIZINI, KOK, VERI_DIZINI
from . import anahtar as _anahtar
from . import hane as _hane
from . import vergi as _vergi

HEDEF = KOK / "tasarim" / "veri" / "gecim81.js"
HANE_CSV = CIKTI_DIZINI / "hane_81_il.csv"
MAAS_CSV = CIKTI_DIZINI / "maas_81_il.csv"
KIRA_CSV = CIKTI_DIZINI / "kira_81_il.csv"
README = KOK / "README.md"
KAYNAKLAR_YAML = CONFIG_DIZINI / "kaynaklar.yaml"
ONEK = "window.GECIM81 = "

KALEM_ADLARI = {
    "kira": "Kira", "gida": "Gıda", "enerji_su": "Enerji ve su", "ulasim": "Ulaşım", "giyim": "Giyim",
    "ev_esyasi_bakim": "Ev eşyası ve bakım", "saglik": "Sağlık", "iletisim": "İletişim",
    "sosyal_kultur": "Sosyal ve kültür", "kisisel_bakim_cesitli": "Kişisel bakım ve çeşitli",
}
# y1c0 sütunları maas_81_il.csv ile birebir olmalı: (hane csv sütunu, maas csv sütunu)
Y1C0_ESLEME = [("net", "net_aylik"), ("brut_tek_gelir", "brut_aylik"), ("isveren_maliyeti_tek", "isveren_maliyeti"),
               ("net_alt90", "net_alt90"), ("net_ust90", "net_ust90")]
KAYNAK_ONEKI = {"tuik": "TÜİK: ", "sgk": "SGK: ", "hdx": "HDX: ", "tcmb": "TCMB EVDS: "}


class WebVeriHatasi(ValueError):
    """Çıktı dosyaları site sözleşmesine dökülemiyor."""


def yuvarla(x) -> int:
    """En yakın tam sayı; tam yarımlar yukarı (hesapla.yuvarla ile aynı kural, adım 1)."""
    return int(np.floor(float(x) + 0.5))


def _m2(x: float):
    """50 -> 50 (tam sayı), 59.0909 -> 59.1 (bir ondalık)."""
    r = round(float(x), 1)
    return int(r) if r == int(r) else r


# --------------------------------------------------------------------------------------------
# Meta
# --------------------------------------------------------------------------------------------
def _kaynaklar() -> list[dict]:
    """config/kaynaklar.yaml (ve hane tasarımının resmi kaynakları) -> [{ad, url}]; yalnızca http(s) adresleri, tekil."""
    y = yaml.safe_load(KAYNAKLAR_YAML.read_text(encoding="utf-8"))
    sonuc, gorulen = [], set()

    def ekle(ad: str, url: str) -> None:
        if not str(url).startswith("http") or "<" in url or url in gorulen:
            return
        gorulen.add(url)
        sonuc.append({"ad": ad, "url": url})

    for k in y["kaynaklar"]:
        on = KAYNAK_ONEKI.get(str(k["ad"]).split("_")[0], "")
        ad = re.sub(r"\s*\([^()]*(adm1_pcode|\.xlsx)[^()]*\)", "", str(k.get("aciklama") or k["ad"]).split(";")[0]).strip()
        ad = ad[0].upper() + ad[1:]
        if on and ad.upper().startswith(on.strip(": ").upper()):
            on = ""
        ekle(on + ad, k.get("url") or k.get("api_url") or "")
    ekle("MGM: il bazında ısınma gün-derece değerleri", y["isinma"]["mgm_il_istatistik"]["url"])
    ekle("BOTAŞ: il bazında aylık doğalgaz tüketim limitleri", y["isinma"]["botas_kademe_limit"]["url"])
    ekle("marketfiyati.org.tr: market raf fiyatları (gıda sepeti)", "https://marketfiyati.org.tr/")
    for k in _hane.yukle_config().get("kaynaklar", []):
        ekle(k["ad"], k["url"])
    return sonuc


def _sade(metin: str) -> str:
    """Markdown işaretlerini ve dosya yolu atıflarını temizler."""
    m = re.sub(r"\(([^()]*)\)", lambda g: "" if re.search(r"(docs/|cikti/|tests/|config/|\.py|\.csv|\.yaml|`)", g.group(1)) else g.group(0), metin)
    m = m.replace("**", "").replace("`", "")
    m = re.sub(r"\s+", " ", m).strip()
    return re.sub(r"\s+([,.;:])", r"\1", m)


YOL_IZI = re.compile(r"\S*(?:docs/|cikti/|tests/|config/|::)\S*")


def _sinirlar(readme: Path = README, azami: int = 420) -> list[str]:
    """README 'Bilinen sınırlar' bölümünün her maddesinden ilk cümleler (en çok `azami` karakter, cümle sınırında)."""
    t = readme.read_text(encoding="utf-8")
    i = t.find("Bilinen sınırlar")
    if i < 0:
        raise WebVeriHatasi("README.md içinde 'Bilinen sınırlar' bölümü yok")
    bolum = t[i:].split("\n", 1)[1]
    maddeler, cur = [], None
    for sat in bolum.splitlines():
        if sat.startswith("- "):
            cur = [sat[2:].strip()]
            maddeler.append(cur)
        elif sat.startswith("#"):
            break
        elif cur is not None and sat.strip():
            cur.append(sat.strip())
    sonuc = []
    for m in maddeler:
        metin = _sade(" ".join(m))
        cumleler = re.split(r"(?<=[.!?])\s+(?=[A-ZÇĞİÖŞÜ0-9])", metin)
        temiz = [c for c in cumleler if not YOL_IZI.search(c)]       # dosya yolu / test adı anan cümleler sitede anlamsız
        cumleler = temiz or [YOL_IZI.sub("", cumleler[0]).strip()]
        ozet = cumleler[0]
        for c in cumleler[1:]:
            if len(ozet) + 1 + len(c) > azami:
                break
            ozet += " " + c
        if len(ozet) > azami:
            ozet = ozet[:azami].rsplit(" ", 1)[0] + "…"
        sonuc.append(ozet)
    if not sonuc:
        raise WebVeriHatasi("README 'Bilinen sınırlar' bölümünde madde yok")
    return sonuc


def _veri_donemi() -> str:
    from . import kira as _kira
    from . import sepet as _sepet
    cfg = _sepet.yukle_config()
    fa = cfg["fiyat_tablosu"]["fiyat_ayi"]
    g = pd.read_csv(_sepet.EK_FIYAT_YOLU, encoding="utf-8-sig")
    gida_tarih = str(g.loc[g["kaynak"].astype(str).str.contains("market", case=False), "tarih"].max())
    return (f"Kira: TCMB {_kira.son_ceyrek()} · gıda fiyatı: {gida_tarih} · "
            f"enerji fiyatı: TÜİK {fa['ay']} {fa['yil']} · vergi: {_vergi.parametreler()['yil']}")


def _bolge_adlari() -> dict[str, str]:
    """İBBS-2 kodu -> 'Adana, Mersin' (TÜİK BSGP bölge tanımı, il adları Türkçe)."""
    a = _anahtar.anahtar()
    ad_of = {_anahtar.ad_anahtari(r.il): r.il for r in a.itertuples()}
    return {kod: ", ".join(ad_of[k] for k in adlar) for kod, adlar in _anahtar.bsgp_bolge_il_adlari().items()}


# --------------------------------------------------------------------------------------------
# Üretim
# --------------------------------------------------------------------------------------------
def uret(hane: pd.DataFrame | None = None, maas: pd.DataFrame | None = None, kira: pd.DataFrame | None = None, *,
         tarih: str | None = None, sinirlar: list[str] | None = None, kaynaklar: list[dict] | None = None,
         veri_donemi: str | None = None) -> dict:
    """Sözleşmeye uygun sözlük (window.GECIM81 değeri)."""
    hane = pd.read_csv(HANE_CSV) if hane is None else hane
    maas = pd.read_csv(MAAS_CSV).sort_values("plaka").reset_index(drop=True) if maas is None else maas
    kira = pd.read_csv(KIRA_CSV).sort_values("plaka").reset_index(drop=True) if kira is None else kira
    hcfg = _hane.yukle_config()
    tipler = hcfg["hane_tipleri"]
    if len(hane) != 81 * len(tipler) or set(hane["hane_tipi"]) != set(tipler):
        raise WebVeriHatasi(f"hane tablosu {len(tipler)} tip x 81 il olmalı, {len(hane)} satır")
    ptk = {(int(r.plaka), r.hane_tipi): r for r in hane.itertuples()}
    if len(ptk) != len(hane):
        raise WebVeriHatasi("hane tablosunda yinelenen (plaka, hane_tipi)")

    # y1c0 maas_81_il.csv ile birebir (yuvarlama dışında fark yok)
    y1 = hane[hane["hane_tipi"] == _hane.VARSAYILAN].sort_values("plaka").reset_index(drop=True)
    for h_s, m_s in Y1C0_ESLEME:
        fark = float(np.abs(y1[h_s].to_numpy(float) - maas[m_s].to_numpy(float)).max())
        if fark > 1e-6:
            raise WebVeriHatasi(f"y1c0 {h_s} cikti/maas_81_il.csv {m_s} ile aynı değil (en büyük fark {fark})")

    ortanca = float(np.median(y1["net"].to_numpy(float)))
    ak = _anahtar.anahtar().set_index("plaka")
    bolge = _bolge_adlari()
    par = _vergi.parametreler()["asgari_ucret"]
    asgari_brut = float(par["brut_aylik"])
    meta = {
        "surum": f"hane-v{hcfg['surum']}",
        "uretim_tarihi": tarih or datetime.date.today().isoformat(),
        "veri_donemi": veri_donemi or _veri_donemi(),
        "asgari_net": yuvarla(_vergi.yillik_ortalama_net(asgari_brut)),
        "asgari_brut": yuvarla(asgari_brut),
        "ulusal_ortanca_tek_net": yuvarla(ortanca),
        "hane_tipleri": [{"id": i, "yetiskin": int(t["yetiskin"]), "cocuk": int(t["cocuk"]), "ad": t["ad"]}
                         for i, t in tipler.items()],
        "kalem_adlari": dict(KALEM_ADLARI),
        "kaynaklar": kaynaklar if kaynaklar is not None else _kaynaklar(),
        "sinirlar": sinirlar if sinirlar is not None else _sinirlar(),
    }

    kmodel = kira.set_index("plaka")["model"]
    iller = []
    for p in range(1, 82):
        r1 = ptk[(p, _hane.VARSAYILAN)]
        hd = {}
        for tip in tipler:
            r = ptk[(p, tip)]
            iki = r.brut_iki_gelir_kisi_basi
            hd[tip] = {
                "net": yuvarla(r.net), "net_alt90": yuvarla(r.net_alt90), "net_ust90": yuvarla(r.net_ust90),
                "brut_tek_gelir": yuvarla(r.brut_tek_gelir),
                "brut_iki_gelir_kisi_basi": None if (int(r.yetiskin) == 1 or pd.isna(iki)) else yuvarla(iki),
                "isveren_maliyeti_tek": yuvarla(r.isveren_maliyeti_tek),
                "ev": {"oda_tipi": r.oda_tipi, "m2": _m2(r.m2)},
                "kalemler": {k: yuvarla(getattr(r, k)) for k in KALEM_ADLARI},
            }
        a = ak.loc[p]
        iller.append({
            "plaka": f"{p:02d}", "ad": a["il"], "ibbs2": a["ibbs2_kodu"], "bolge_adi": bolge[a["ibbs2_kodu"]],
            "kira_kaynagi": str(r1.kira_kaynagi), "kira_modeli": str(kmodel.loc[p]),
            "endeks": round(float(r1.net) / ortanca * 100.0, 1),
            "hane": hd,
        })
    return {"meta": meta, "iller": iller}


def serilestir(veri: dict) -> str:
    """Tek satır `window.GECIM81 = {...};` (sonda yeni satır)."""
    govde = json.dumps(veri, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return f"{ONEK}{govde};\n"


def ayristir(metin: str) -> dict:
    """serilestir çıktısını sözlüğe geri okur (test ve doğrulama için)."""
    m = metin.strip()
    if not (m.startswith(ONEK) and m.endswith(";")) or "\n" in m:
        raise WebVeriHatasi("dosya tek satır 'window.GECIM81 = {...};' olmalı")
    return json.loads(m[len(ONEK):-1])


def yaz(veri: dict, yol: Path | str = HEDEF) -> Path:
    yol = Path(yol)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(serilestir(veri), encoding="utf-8", newline="\n")
    return yol


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="cikti/ dosyalarından tasarim/veri/gecim81.js üretir")
    ap.add_argument("--cikti", default=str(HEDEF), help="çıktı dosyası")
    ap.add_argument("--tarih", help="uretim_tarihi (varsayılan bugün)")
    a = ap.parse_args(argv)
    try:
        veri = uret(tarih=a.tarih)
    except (WebVeriHatasi, FileNotFoundError) as e:
        print("HATA:", e, file=sys.stderr)
        return 1
    yol = yaz(veri, a.cikti)
    print(f"yazıldı: {yol} ({yol.stat().st_size:,} bayt; {len(veri['iller'])} il x {len(veri['meta']['hane_tipleri'])} hane tipi)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
