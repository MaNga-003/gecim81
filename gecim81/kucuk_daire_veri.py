"""Küçük daire (1+1) m2 kirası primi: yayımlanmış kaynaklardan kanıt toplama ve temiz tablo.

Bu modül MODELE DOKUNMAZ (sepet.yaml `kucuk_konut_duzeltmesi` 1,0 kalır). Yalnızca şunu ölçer:

    prim = 1+1 konutların ortalama birim kirası (TL/m2) / tüm konutların ortalama birim kirası (TL/m2)

Neden gerekli: kira = 50 m2 x TCMB birim kira (tüm daire büyüklüklerinin ortancası). Küçük dairenin m2 kirası genellikle
daha yüksektir; prim > 1 ise bekâr hane için kira düşük çıkıyordur (README zayıflıklar).

Kullanım (proje kökünden):
    PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.kucuk_daire_veri --liste
    PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.kucuk_daire_veri               # eksik ham dosyayı indir + tabloları yaz
    PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.kucuk_daire_veri --sadece-ham  # ağsız: data/ham/kucuk_daire/ dosyalarından üret

Bulgular (20 Aralık 2026 itibarıyla; ayrıntı data/kucuk_daire_prim.csv):
  1. Endeksa + Hürriyet Emlak Kira Endeksi, 2019-4Ç (PDF) ve 2020-1Ç (haber aktarımı): Türkiye geneli, ilan verisi. 1+1 (ort. 65 m2)
     birim kirası tüm konutların ortalamasının yaklaşık 1,33-1,44 katı. Konut tipi tablosu (1+1 65 m2 16 TL, 2+1 95 m2 12 TL,
     3+1 135 m2 9 TL, 4+1 193 m2 11 TL) birim kiranın büyüklükle azaldığını gösterir. 50 m2'ye ekstrapolasyon "düşük güven" etiketlidir.
  2. Yayar ve Bursal (2019), TÜİK HBS 2017, 2.796 kiracı hane: log kira ~ alan (m2 başına +%0,2). 50 m2 için türetilmiş prim ~1,9
     (katsayı 3 ondalığa yuvarlanmış; mevcut kiracı kirası; düşük güven).
  3. Hürriyet'te Ankara için tek bir uzman beyanı (+%80): sayfa okunamadığından DOĞRULANAMADI; istatistiğe girmez.

Aranıp BULUNAMAYANLAR (sonuç: yok):
  - TCMB: birim kira serisi yalnızca il (ve Türkiye) düzeyinde, 100 m2'lik standart konut ortancası; büyüklük ya da oda kırılımı yok. YKKE
    blogu hedonik regresyon kullanıldığını söyler, değişkenleri adlandırmaz. TÜİK: oda sayısına göre kira istatistiği yok (yalnızca
    HBS mikro verisi, başvuru gerekir). GYODER: oda kırılımlı kira serisi bulunamadı.
  - BETAM-sahibinden "Kiralık Konut Piyasası Görünümü" (2021-2025 raporları incelendi): oda sayısı ya da m2 kırılımı yok (oda_kirilimi_yok/).
  - Endeksa il sayfaları: JavaScript ile çiziliyor; oda süzgeci `?room` robots.txt ile yasak; çekilmedi. Emlakjet-Endeksa aylık raporlarında
    (2026) oda kırılımlı m2 kirası yok.
  - KiraMetre (İstanbul): oda tipine göre medyan kira var (1+1 26.000, 2+1 31.500, 3+1 40.000 TL) ama m2 ve yöntem yok; oran hesaplanamaz.
  - sahibinden.com: 403 veriyor, istek atılmadı. hepsiemlak.com ve steelradar.com haber sayfaları 403 verdi, aşılmadı.

TCMB'ye dönüştürülebilirlik: TCMB değeri DEĞERLEME (bankaların kira takdiri, ortanca, tüm büyüklükler); Endeksa ilan ortalamasıdır. Prim bir
ORAN olduğundan seviye farkı (ilan istemi / değerleme) büyük ölçüde sadeleşir; kalan varsayım "tüm konutlar tabanının aynı tür konut karışımını
(yaklaşık 100-117 m2) temsil ettiği"dir. Bunun kaba denetimi `kucuk_daire_taban_kontrol.csv`: Endeksa (Kasım 2026) / TCMB (2026-3Ç) birim
kira oranı dört ilde 0,97-1,15. Sınır: Endeksa 1+1 ortalama büyüklüğü 65 m2, sepet 50 m2; dönem 2019-2020 (2026 için doğrulanmadı).

Nezaket: genel tarayıcı kimliği, ardışık istekler arası >= bekleme_sn, robots.txt yasaklarına uyum (403 robots.txt = reddet), kişisel veri yok.
İndirilen dosyalar güvenilmeyen veridir: yalnızca ayrıştırılır, sha256 ile sabitlenir.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import math
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from . import CONFIG_DIZINI, KOK, VERI_DIZINI
from .isinma_veri import Indirici, IsinmaVeriHatasi

CONFIG_YOLU = CONFIG_DIZINI / "kaynaklar.yaml"
PRIM_CSV = VERI_DIZINI / "kucuk_daire_prim.csv"
KONTROL_CSV = VERI_DIZINI / "kucuk_daire_taban_kontrol.csv"

# İlk sekiz sütun görev tanımındaki sırada; sonrası ek denetim sütunlarıdır.
SUTUNLAR = ["kaynak", "kapsam", "il", "donem", "oran", "n", "yontem", "url",
            "erisim_tarihi", "oran_alt", "oran_ust", "guvenilirlik", "aciklama"]
GUVENILIRLIK = ("orta", "dusuk", "dogrulanamadi")


class KucukDaireHatasi(RuntimeError):
    """Ham dosya beklenen biçimde değil ya da sha256 tutmuyor; sessizce geçilmez."""


# ---------------------------------------------------------------------------------------------
# Config ve dosya
# ---------------------------------------------------------------------------------------------
def config_yukle(yol: Path = CONFIG_YOLU) -> dict:
    with open(yol, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    if "kucuk_daire" not in cfg:
        raise KucukDaireHatasi("config/kaynaklar.yaml içinde 'kucuk_daire' bölümü yok")
    return cfg


def sha256_dosya(yol: Path) -> str:
    h = hashlib.sha256()
    with open(yol, "rb") as f:
        for blok in iter(lambda: f.read(1 << 20), b""):
            h.update(blok)
    return h.hexdigest()


def ham_yol(cfg: dict, ad: str) -> Path:
    k = cfg["kucuk_daire"]
    return KOK / k["ham_dizin"] / k["dosyalar"][ad]["hedef"]


def ham_dogrula(cfg: dict, ad: str) -> Path:
    """Ham dosya var mı ve sha256'sı config'tekiyle aynı mı."""
    yol = ham_yol(cfg, ad)
    if not yol.exists():
        raise KucukDaireHatasi(f"ham dosya yok: {yol} (önce `python -m gecim81.kucuk_daire_veri`)")
    beklenen = cfg["kucuk_daire"]["dosyalar"][ad]["sha256"]
    gercek = sha256_dosya(yol)
    if gercek != beklenen:
        raise KucukDaireHatasi(f"{yol.name}: sha256 tutmuyor (beklenen {beklenen[:12]}, bulunan {gercek[:12]})")
    return yol


def indir_eksikler(cfg: dict, genel: dict) -> int:
    """Eksik ham dosyaları indirir (varsa atlar). Ağ isteği sayısını döndürür."""
    ind = Indirici(genel)
    for ad, d in cfg["kucuk_daire"]["dosyalar"].items():
        hedef = ham_yol(cfg, ad)
        if hedef.exists():
            continue
        ind.al(d["url"], hedef)
        if sha256_dosya(hedef) != d["sha256"]:
            raise KucukDaireHatasi(f"{hedef.name}: indirilen dosyanın sha256'sı config'tekiyle uyuşmuyor")
    return ind.sayac["ag_istegi"]


# ---------------------------------------------------------------------------------------------
# Metin çıkarma (güvenilmeyen dosyalar yalnızca metne çevrilir)
# ---------------------------------------------------------------------------------------------
def pdf_metni(yol: Path) -> str:
    import pdfplumber
    parca = []
    with pdfplumber.open(yol) as p:
        for sayfa in p.pages:
            parca.append(sayfa.extract_text() or "")
    return "\n".join(parca)


def html_metni(yol: Path) -> str:
    t = yol.read_text(encoding="utf-8", errors="replace")
    t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", t, flags=re.S | re.I)
    return html.unescape(re.sub(r"<[^>]+>", " ", t))


def bosluk_duzelt(metin: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"=====PAGE \d+=====", " ", metin)).strip()


def sayi_tr(s: str) -> tuple[float, float]:
    """Türkçe sayı metni -> (değer, yuvarlama yarım basamağı). '11,79' -> (11.79, 0.005); '1.286' -> (1286, 0.5); '12' -> (12, 0.5)."""
    s = s.strip()
    if "," in s:
        ondalik = len(s.split(",")[1])
        return float(s.replace(".", "").replace(",", ".")), 0.5 * 10 ** (-ondalik)
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        return float(s.replace(".", "")), 0.5
    if "." in s:
        return float(s), 0.5 * 10 ** (-len(s.split(".")[1]))
    return float(s), 0.5


# ---------------------------------------------------------------------------------------------
# Endeksa + Hürriyet Emlak Kira Endeksi ayrıştırıcısı (PDF metni ve haber metni aynı kalıpla)
# ---------------------------------------------------------------------------------------------
_GENEL_RE = re.compile(r"ortalama metrekare kira bedeli ([\d.,]+) TL(?: olurken)?, ortalama kira ([\d.,]+) TL")
_TIP_RE = re.compile(r"(\d\+\d) konutlar(?:ın)? ortalama (?:büyüklüğü )?(\d+) ?m2, ortalama birim kira (\d+) TL/m2")


def endeksa_ayristir(metin: str) -> dict:
    """{'genel': {'birim_kira', 'birim_yari', 'ort_kira'}, 'tipler': {'1+1': {'alan', 'birim_kira'}, ...}}"""
    m = bosluk_duzelt(metin)
    g = _GENEL_RE.search(m)
    if not g:
        raise KucukDaireHatasi("Endeksa metninde 'ortalama metrekare kira bedeli ... ortalama kira ...' cümlesi bulunamadı")
    bk, yari = sayi_tr(g.group(1))
    ok, _ = sayi_tr(g.group(2))
    tipler = {t: {"alan": float(a), "birim_kira": float(b)} for t, a, b in _TIP_RE.findall(m)}
    if "1+1" not in tipler:
        raise KucukDaireHatasi("Endeksa metninde 1+1 konut tipi cümlesi bulunamadı")
    return {"genel": {"birim_kira": bk, "birim_yari": yari, "ort_kira": ok}, "tipler": tipler}


def oran_araligi(pay: float, pay_yari: float, payda: float, payda_yari: float) -> tuple[float, float, float]:
    """(oran, alt, üst): iki yuvarlanmış sayının oranı ve yuvarlama belirsizliğinden gelen en uç değerler."""
    return pay / payda, (pay - pay_yari) / (payda + payda_yari), (pay + pay_yari) / (payda - payda_yari)


def olcek_egrisi(tipler: dict) -> tuple[float, float]:
    """Konut tiplerinden log(birim kira) = a + b log(alan) EKK doğrusu: (a, b)."""
    x = np.log([v["alan"] for v in tipler.values()])
    y = np.log([v["birim_kira"] for v in tipler.values()])
    b, a = np.polyfit(x, y, 1)
    return float(a), float(b)


def ekstrapolasyon(endeksa: dict, hedef_alan: float) -> tuple[float, float, float, float]:
    """50 m2 gibi bir alana ekstrapolasyon: (oran, alt, üst, eğim).

    Oran = EKK eğrisinin hedef alandaki birim kirası / tüm konutların ortalama birim kirası.
    Alt-üst: eğim, 1+1->2+1 (en dik) ve 1+1->3+1 çiftleri ile EKK eğimi arasında değiştirilerek (1+1 noktasından uzatılarak) bulunur.
    """
    t, genel = endeksa["tipler"], endeksa["genel"]["birim_kira"]
    a, b = olcek_egrisi(t)
    oran = math.exp(a + b * math.log(hedef_alan)) / genel
    bir = t["1+1"]
    adaylar = [oran]
    for diger in ("2+1", "3+1"):
        if diger in t:
            e = math.log(t[diger]["birim_kira"] / bir["birim_kira"]) / math.log(t[diger]["alan"] / bir["alan"])
            adaylar.append(bir["birim_kira"] * (hedef_alan / bir["alan"]) ** e / genel)
    return oran, min(adaylar), max(adaylar), b


def endeksa_satirlari(cfg: dict) -> list[dict]:
    k = cfg["kucuk_daire"]
    hedef_alan = float(k["varsayilan_hedef_alan_m2"])
    satirlar: list[dict] = []
    kaynaklar = [
        ("endeksa_he_2019_4c", "2019-4Ç", "Endeksa + Hürriyet Emlak Kira Endeksi (rapor PDF)",
         lambda yol: endeksa_ayristir(pdf_metni(yol))),
        ("ekonomist_endeksa_he_2020_1c", "2020-1Ç", "Endeksa + Hürriyet Emlak Kira Endeksi (haber aktarımı, ekonomist.com.tr)",
         lambda yol: endeksa_ayristir(html_metni(yol))),
    ]
    for ad, donem, kaynak, oku in kaynaklar:
        e = oku(ham_dogrula(cfg, ad))
        d = k["dosyalar"][ad]
        one = e["tipler"]["1+1"]
        oran, alt, ust = oran_araligi(one["birim_kira"], 0.5, e["genel"]["birim_kira"], e["genel"]["birim_yari"])
        satirlar.append({
            "kaynak": kaynak, "kapsam": f"1+1 (ort. {one['alan']:.0f} m2) / tüm konutlar, ortalama birim kira",
            "il": "Türkiye", "donem": donem, "oran": oran, "n": np.nan,
            "yontem": "ilan (ilan sitesi verisi, istenen kira; oda tipi ortalaması)", "url": d["url"],
            "oran_alt": alt, "oran_ust": ust, "guvenilirlik": "orta",
            "aciklama": (f"1+1 {one['birim_kira']:.0f} TL/m2 / tüm konutlar {e['genel']['birim_kira']:g} TL/m2; "
                         f"örneklem büyüklüğü yayımlanmamış; yuvarlama aralığı gösterilir"),
        })
        oran_e, alt_e, ust_e, egim = ekstrapolasyon(e, hedef_alan)
        satirlar.append({
            "kaynak": kaynak, "kapsam": f"{hedef_alan:.0f} m2 eşdeğeri / tüm konutlar (TÜRETİLMİŞ: büyüklük eğrisiyle ekstrapolasyon)",
            "il": "Türkiye", "donem": donem, "oran": oran_e, "n": np.nan,
            "yontem": "ilan; 4 konut tipinden log(birim kira) ~ log(alan) EKK, hedef alana uzatma", "url": d["url"],
            "oran_alt": alt_e, "oran_ust": ust_e, "guvenilirlik": "dusuk",
            "aciklama": (f"EKK eğimi {egim:.2f} (alan %10 azalınca birim kira ~%{-egim * 10:.0f} artar); 65 m2'nin altına ekstrapolasyon; "
                         f"alt-üst: 1+1'den 2+1/3+1 eğimleriyle uzatma"),
        })
    return satirlar


# ---------------------------------------------------------------------------------------------
# Yayar ve Bursal (2019): HBS 2017 hedonik kira
# ---------------------------------------------------------------------------------------------
_YB_ALAN_RE = re.compile(r"Konut Alan " + r"(?:-?[\d,]+\*{0,3} ){6}(-?[\d,]+)\*{0,3} ")
_YB_ORT_RE = re.compile(r"Konut-Alan \(m2\) ([\d,]+) (\d+) (\d+)")
_YB_N_RE = re.compile(r"Gözlem Sayısı (\d+)")


def yayar_ayristir(metin: str) -> dict:
    """Tablo 1'den alan ortalaması, Tablo 4'ten tam logaritmik sütun alan katsayısı ve gözlem sayısı."""
    m = bosluk_duzelt(metin)
    a, o, n = _YB_ALAN_RE.search(m), _YB_ORT_RE.search(m), _YB_N_RE.search(m)
    if not (a and o and n):
        raise KucukDaireHatasi("Yayar-Bursal metninde alan katsayısı, alan ortalaması ya da gözlem sayısı bulunamadı")
    ham_b = a.group(1)                                   # örn. ',002' (üç ondalık)
    b, yari = float(ham_b.replace(",", ".")), 0.5 * 10 ** (-len(ham_b.split(",")[1]))
    return {"b": b, "b_yari": yari, "alan_ort": float(o.group(1).replace(",", ".")),
            "alan_min": float(o.group(3)), "alan_max": float(o.group(2)), "n": int(n.group(1))}


def yari_logaritmik_prim(b: float, alan_ort: float, hedef_alan: float) -> float:
    """log(kira) = c + b*alan ise m2 kirası oranı = [kira(hedef)/hedef] / [kira(ort)/ort] = exp(b*(hedef-ort)) * ort/hedef."""
    return math.exp(b * (hedef_alan - alan_ort)) * alan_ort / hedef_alan


def yayar_satiri(cfg: dict) -> dict:
    k = cfg["kucuk_daire"]
    y = yayar_ayristir(pdf_metni(ham_dogrula(cfg, "yayar_bursal_2019")))
    h = float(k["varsayilan_hedef_alan_m2"])
    if not (y["alan_min"] <= h <= y["alan_max"]):
        raise KucukDaireHatasi(f"{h} m2 örneklem aralığı ({y['alan_min']}-{y['alan_max']}) dışında")
    oran = yari_logaritmik_prim(y["b"], y["alan_ort"], h)
    uclar = [yari_logaritmik_prim(y["b"] + s * y["b_yari"], y["alan_ort"], h) for s in (-1, 1)]
    alt, ust = min(uclar), max(uclar)                  # katsayı küçüldükçe prim büyür: sıra tersine döner
    d = k["dosyalar"]["yayar_bursal_2019"]
    return {
        "kaynak": "Yayar ve Bursal (2019), İTOBİAD 8(3), TÜİK HBS 2017 hedonik kira modeli",
        "kapsam": f"{h:.0f} m2 eşdeğeri / ortalama konut ({y['alan_ort']:.2f} m2) (TÜRETİLMİŞ: alan katsayısından)",
        "il": "Türkiye", "donem": "2017", "oran": oran, "n": y["n"],
        "yontem": "anket (HBS mikro verisi, mevcut kiracıların bildirdiği kira); log(kira) ~ alan (m2, düzey) + diğer 15 değişken",
        "url": d["sayfa_url"], "oran_alt": alt, "oran_ust": ust, "guvenilirlik": "dusuk",
        "aciklama": (f"alan katsayısı {y['b']:g} (üç ondalığa yuvarlanmış; aralık katsayı ±{y['b_yari']:g}); "
                     f"oran = exp(b x ({h:.0f}-{y['alan_ort']:.2f})) x {y['alan_ort']:.2f}/{h:.0f}; örneklem alan aralığı {y['alan_min']:.0f}-{y['alan_max']:.0f} m2; "
                     f"yeni kiracı değil mevcut kiracı kirası, medyan değil ortalama"),
    }


# ---------------------------------------------------------------------------------------------
# Tablolar
# ---------------------------------------------------------------------------------------------
def beyan_satirlari(cfg: dict) -> list[dict]:
    k = cfg["kucuk_daire"]
    out = []
    for b in k.get("beyan", []):
        out.append({
            "kaynak": b["kaynak"], "kapsam": b["kapsam"], "il": b["il"], "donem": b["donem"], "oran": float(b["oran"]),
            "n": np.nan, "yontem": b["yontem"], "url": b["url"], "oran_alt": np.nan, "oran_ust": np.nan,
            "guvenilirlik": "dogrulanamadi", "aciklama": b["aciklama"],
        })
    return out


def prim_tablosu(cfg: dict | None = None) -> pd.DataFrame:
    cfg = cfg or config_yukle()
    satirlar = endeksa_satirlari(cfg) + [yayar_satiri(cfg)] + beyan_satirlari(cfg)
    df = pd.DataFrame(satirlar)
    df["erisim_tarihi"] = cfg["kucuk_daire"]["erisim_tarihi"]
    df = df[SUTUNLAR]
    df["n"] = df["n"].astype("Int64")
    return df


def taban_kontrol_tablosu(cfg: dict | None = None, kira_tablosu: pd.DataFrame | None = None) -> pd.DataFrame:
    """Endeksa (tüm konutlar, Kasım 2026) / TCMB (son çeyrek) birim kira: iki tabanın aynı düzeyde olup olmadığının kaba denetimi."""
    cfg = cfg or config_yukle()
    if kira_tablosu is None:
        from . import kira
        kira_tablosu = kira.il_tablosu("son")
    tcmb = kira_tablosu.set_index("il")["kira_m2"]
    satir = []
    for t in cfg["kucuk_daire"]["taban_kontrol"]:
        il = t["il"]
        if il not in tcmb.index or not np.isfinite(tcmb[il]):
            raise KucukDaireHatasi(f"TCMB kira tablosunda {il} yok")
        satir.append({"il": il, "endeksa_birim_kira": float(t["endeksa_birim_kira"]),
                      "endeksa_ort_buyukluk_m2": float(t["endeksa_ort_buyukluk_m2"]),
                      "tcmb_birim_kira": float(tcmb[il]),
                      "endeksa_tcmb_orani": float(t["endeksa_birim_kira"]) / float(tcmb[il]), "url": t["url"]})
    return pd.DataFrame(satir)


def tablolari_yaz(cfg: dict | None = None) -> dict[str, pd.DataFrame]:
    cfg = cfg or config_yukle()
    prim = prim_tablosu(cfg)
    kontrol = taban_kontrol_tablosu(cfg)
    VERI_DIZINI.mkdir(parents=True, exist_ok=True)
    prim.to_csv(PRIM_CSV, index=False, encoding="utf-8", float_format="%.4f")
    kontrol.to_csv(KONTROL_CSV, index=False, encoding="utf-8", float_format="%.4f")
    return {"kucuk_daire_prim": prim, "kucuk_daire_taban_kontrol": kontrol}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Küçük daire (1+1) m2 kirası primi için kaynak verisi")
    ap.add_argument("--liste", action="store_true", help="ham dosyaları ve sha256 durumlarını göster, çık")
    ap.add_argument("--sadece-ham", action="store_true", help="ağa gitme; ham dosyalardan tabloları üret")
    a = ap.parse_args(argv)
    cfg = config_yukle()
    if a.liste:
        for ad, d in cfg["kucuk_daire"]["dosyalar"].items():
            yol = ham_yol(cfg, ad)
            durum = "yok" if not yol.exists() else ("sha256 tamam" if sha256_dosya(yol) == d["sha256"] else "SHA256 FARKLI")
            print(f"{ad}: {d['url']} -> {yol.name} [{durum}]")
        return 0
    if not a.sadece_ham:
        genel = cfg["genel"]
        try:
            print(f"ağ istekleri: {indir_eksikler(cfg, genel)}")
        except IsinmaVeriHatasi as e:
            print(f"indirilemedi (aşılmaya çalışılmadı): {e}", file=sys.stderr)
            return 1
    for ad, df in tablolari_yaz(cfg).items():
        print(f"{ad}: {len(df)} satır")
    prim = pd.read_csv(PRIM_CSV)
    print(prim[["kaynak", "kapsam", "donem", "oran", "oran_alt", "oran_ust", "guvenilirlik"]].to_string())
    return 0


if __name__ == "__main__":
    sys.exit(main())
