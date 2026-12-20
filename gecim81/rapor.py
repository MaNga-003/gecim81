"""Teslim için otomatik sonuç raporu: docs/SONUC_RAPORU.md.

Çalıştırma:
    PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.rapor [--cikti MD] [--cikti-dizin DIZIN]
                                                                      [--docs-dizin DIZIN] [--test-ozeti METIN]

Rapor yalnızca MEVCUT çıktı dosyalarını OKUR (hesaplama yapmaz, hesapla/karsilastir/indir çalıştırmaz); her sayı bir
çıktı ya da config dosyasından gelir, elle yazılmış sonuç sayısı yoktur:

    cikti/maas_81_il.csv            81 il tablosu, istatistikler, kalem payları (zorunlu)
    cikti/kalem_dokumu.csv          Ankara kalem grupları ve tutarlılık denetimi
    cikti/kira_secim.json           kira modeli kararı (B3 / AG2)
    cikti/kira_modeli_etkisi.csv    modelin tahmini illerde net üzerindeki etkisi
    cikti/isinma_etkisi.csv         ısınma ölçeklemesinin etkisi
    cikti/duyarlilik.csv            duyarlılık senaryoları
    cikti/kucuk_daire_etkisi.csv    (varsa) küçük daire kirası etkisi
    docs/KUCUK_DAIRE_KIRA.md        (varsa) küçük daire kararı
    config/karsilastirma.yaml, config/vergi_2026.yaml, config/sepet.yaml   Türk-İş tutarı, asgari ücret, çarpan, alan

Dış karşılaştırma sayıları docs/KARSILASTIRMA.md'den okunmaz; `gecim81.karsilastir` modülünün dosya yazmayan SAF
fonksiyonları (turkis, asgari_karsilastirma, bsgp_karsilastirma, sgk_karsilastirma) çağrılır. İsteğe bağlı dosya
yoksa ilgili bölüm "uygulanmadı / çalışma yok" yazar, çökmez. Doğrulama özeti (test sayısı) `--test-ozeti` ile verilir.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

from . import CONFIG_DIZINI, CIKTI_DIZINI, KOK

DOCS_DIZINI = KOK / "docs"
RAPOR_YOLU = DOCS_DIZINI / "SONUC_RAPORU.md"
YUVARLAMA_TL = 10          # sunum yuvarlaması (hesapla.YUVARLAMA_TL ile aynı kullanıcı kararı; test ikisini karşılaştırır)
KUCUK_DAIRE_CSV = "kucuk_daire_etkisi.csv"
KUCUK_DAIRE_MD = "KUCUK_DAIRE_KIRA.md"
YOK_NOTU = "uygulanmadı / çalışma yok"


# ---------------------------------------------------------------------------------------------
# Biçim yardımcıları
# ---------------------------------------------------------------------------------------------
def yuvarla(x, adim: float = YUVARLAMA_TL):
    """En yakın `adim` TL'ye; tam yarımlar yukarı (hesapla.yuvarla ile aynı kural)."""
    return np.floor(np.asarray(x, dtype=float) / adim + 0.5) * adim


def tl(x, n: int = 0) -> str:
    """Türkçe sayı biçimi: 1.234,5. Eksik değer '–' olur (rapora 'nan' girmez)."""
    if x is None:
        return "–"
    try:
        v = float(x)
    except (TypeError, ValueError):
        return "–"
    if not np.isfinite(v):
        return "–"
    s = f"{v:,.{n}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def tl10(x) -> str:
    return tl(float(yuvarla(float(x))))


def yuzde(x, n: int = 1) -> str:
    return tl(float(x) * 100, n) + "%"


def _hucre(v) -> str:
    if isinstance(v, (float, np.floating)):
        return tl(v, 2) if np.isfinite(v) else "–"
    if isinstance(v, (int, np.integer)):
        return str(int(v))
    if v is None or (isinstance(v, str) and v.strip().lower() == "nan"):
        return "–"
    return str(v).replace("|", "/").replace("\n", " ")


def md_tablo(basliklar: list[str], satirlar: list[list]) -> list[str]:
    o = ["| " + " | ".join(basliklar) + " |", "|" + "|".join("---" for _ in basliklar) + "|"]
    for s in satirlar:
        o.append("| " + " | ".join(_hucre(v) for v in s) + " |")
    return o


# ---------------------------------------------------------------------------------------------
# Okuyucular (yoksa None)
# ---------------------------------------------------------------------------------------------
def _csv(dizin: Path, ad: str) -> pd.DataFrame | None:
    y = dizin / ad
    return pd.read_csv(y) if y.exists() else None


def _yaml(yol: Path) -> dict | None:
    if not yol.exists():
        return None
    with open(yol, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _json(yol: Path) -> dict | None:
    if not yol.exists():
        return None
    with open(yol, encoding="utf-8") as f:
        return json.load(f)


def maas_oku(cikti_dizini: Path) -> pd.DataFrame:
    y = cikti_dizini / "maas_81_il.csv"
    if not y.exists():
        raise FileNotFoundError(f"{y} yok; önce python -m gecim81.hesapla çalıştırın")
    return pd.read_csv(y).sort_values("plaka").reset_index(drop=True)


# ---------------------------------------------------------------------------------------------
# Bölümler. Her biri satır listesi döndürür.
# ---------------------------------------------------------------------------------------------
def bolum_amac(sepet: dict | None, maas: pd.DataFrame) -> list[str]:
    alan = (sepet or {}).get("konut", {}).get("alan_m2")
    alan_s = f"{tl(alan)} m2" if alan is not None else "50 m2 (config/sepet.yaml okunamadı)"
    egitim = float(maas["egitim"].sum())
    aidat = float(maas["aidat"].sum())
    kisi = (sepet or {}).get("parametreler", {}).get("kisi_sayisi")
    return [
        "## 1. Amaç ve tanım",
        "",
        f"Bu çalışma, Türkiye'nin {len(maas)} ili için **tek bir kişinin** (1+1, yaklaşık {alan_s} evde yeni kiracı"
        + (f"; kişi sayısı {kisi}" if kisi is not None else "")
        + ") **minimum insanca yaşamaya yetecek aylık maaşını** hesaplar: net (yıllık ortalama aylık) ve 2026 vergi-SGK "
        "kurallarıyla brüt. Maaş, dışarıdan çekilen ham verilerden bu projede hesaplanır; hazır bir yaşam ücreti ya da "
        "açlık sınırı rakamı hesaba girmez, yalnızca karşılaştırmada kullanılır. Ticari değildir.",
        "",
        "Kapsam kararları:",
        "",
        f"- Lokanta-kafe sepette yok; eğitim ve aidat kalemleri sıfırdır (81 ilde eğitim toplamı {tl(egitim)} TL, "
        f"aidat toplamı {tl(aidat)} TL). Kullanıcı kararıdır; üçü de sonucu aşağı çeker.",
        "- Ulaşım yöntemi kullanıcı kararıdır: toplu taşıma biniş yöntemine geçilmedi, ulaşım gelir-payı (HBS) "
        "yöntemiyle hesaplanır (araç alımı dahil bir üst sınır; bkz. bölüm 10).",
    ]


def bolum_yontem(sepet: dict | None, maas: pd.DataFrame) -> list[str]:
    carpan = (sepet or {}).get("parametreler", {}).get("beklenmedik_gider_carpani")
    c_s = tl(carpan, 2) if carpan is not None else "çarpan"
    # çarpan veriden de doğrulanır: net / ara_toplam
    veri_carpan = float((maas["net_aylik"] / maas["ara_toplam"]).median())
    return [
        "## 2. Yöntem",
        "",
        "```",
        f"Net  = [kira + aidat + elektrik/doğalgaz/su + gıda + diğer kalemler] x {c_s}   (beklenmedik gider payı)",
        "Brüt = Net'i yıllık ortalama net hedefi sayan 2026 vergi-SGK brütleştirmesi",
        "```",
        "",
        f"Çıktıdan ölçülen net / ara toplam oranı (81 il ortancası): {tl(veri_carpan, 3)}.",
        "",
        "| Kalem | Nasıl hesaplanır |",
        "|---|---|",
        "| Kira | Ev alanı x TCMB birim kira (TL/m2, il bazında); TCMB'nin gözlemediği illerde model tahmini (bölüm 6) |",
        "| Elektrik, doğalgaz, su | Normatif aylık miktar x ulusal tarife; doğalgaz miktarı ilin ısınma gün-derecesine göre ölçeklenir (bölüm 7) |",
        "| Gıda | 30 kalemlik 2.200 kcal sepeti x market ortanca fiyatı x BSGP gıda endeksi (il farkı) |",
        "| Ulaşım, giyim, ev eşyası, sağlık, iletişim, sosyal, kişisel bakım | Gıda tutarına HBS pay oranıyla bağlanır, BSGP grup endeksiyle ölçeklenir |",
        "| Eğitim, aidat | 0 |",
        "| Brüt | 2026 gelir vergisi dilimleri, SGK, damga vergisi ve asgari ücret istisnasıyla brütleştirme; işveren maliyeti işveren SGK payı dahil |",
    ]


def bolum_tablo(maas: pd.DataFrame) -> list[str]:
    d = maas.sort_values("net_aylik", ascending=False).reset_index(drop=True)
    satir = []
    for i, r in d.iterrows():
        satir.append([i + 1, int(r["plaka"]), r["il"], tl10(r["net_aylik"]), tl10(r["brut_aylik"]),
                      tl10(r["isveren_maliyeti"]), tl10(r["kira"]), tl10(r["gida"]), tl10(r["enerji_su"])])
    o = [f"## 3. {len(maas)} ilin tablosu",
         "",
         f"Aylık, TL, {YUVARLAMA_TL} TL'ye yuvarlı; nete göre büyükten küçüğe sıralı. Enerji = elektrik + doğalgaz + su. "
         "Kira kaynağı model olan iller bölüm 6'dadır.",
         ""]
    o += md_tablo(["Sıra", "Plaka", "İl", "Net", "Brüt", "İşveren maliyeti", "Kira", "Gıda", "Enerji"], satir)
    return o


def bolum_istatistik(maas: pd.DataFrame, asgari: dict | None) -> list[str]:
    n = maas["net_aylik"]
    b = maas["brut_aylik"]
    imin, imax = n.idxmin(), n.idxmax()
    satir = [
        ["Net, ortanca", tl10(n.median()), tl10(b.median())],
        ["Net, ortalama (nüfus ağırlıksız)", tl10(n.mean()), tl10(b.mean())],
        ["En düşük", f"{tl10(n.min())} ({maas.loc[imin, 'il']})", tl10(b.min())],
        ["En yüksek", f"{tl10(n.max())} ({maas.loc[imax, 'il']})", tl10(b.max())],
        ["En yüksek / en düşük", tl(float(n.max() / n.min()), 2), tl(float(b.max() / b.min()), 2)],
    ]
    o = ["## 4. Özet istatistikler", ""]
    o += md_tablo(["Ölçü", "Net (TL)", "Brüt (TL)"], satir)
    o.append("")
    if asgari:
        o.append(f"Net asgari ücret ({tl(asgari['net_asgari'], 2)} TL, config/vergi_2026.yaml) üstünde kalan il sayısı: "
                 f"**{asgari['ust_il_sayisi']} / {asgari['il_sayisi']}** (kira tahmininin %90 aralığının alt ucunda "
                 f"{asgari['ust_alt90']}, üst ucunda {asgari['ust_ust90']}). Ortanca net, asgari ücretin "
                 f"{tl(asgari['medyan_oran'], 3)} katıdır.")
        if asgari["alt_iller"]:
            o.append("")
            o.append("Asgari ücretin altında ya da eşit kalan iller: " + ", ".join(asgari["alt_iller"]) + ".")
    else:
        o.append("Net asgari ücret karşılaştırması hesaplanamadı (config/vergi_2026.yaml okunamadı).")
    return o


def bolum_kalem(maas: pd.DataFrame, kalem: pd.DataFrame | None, plaka: int = 6) -> list[str]:
    s = maas[maas["plaka"] == plaka]
    if s.empty:
        return ["## 5. Kalem payları", "", f"Plaka {plaka} maas tablosunda yok; bölüm atlandı."]
    r = s.iloc[0]
    net = float(r["net_aylik"])
    carpan = net / float(r["ara_toplam"])
    adlar = [("kira", "Kira"), ("aidat", "Aidat"), ("elektrik", "Elektrik"), ("dogalgaz", "Doğalgaz"), ("su", "Su"),
             ("gida", "Gıda"), ("ulasim", "Ulaşım"), ("giyim", "Giyim"), ("ev_esyasi_bakim", "Ev eşyası ve bakım"),
             ("saglik", "Sağlık"), ("iletisim", "İletişim"), ("sosyal_kultur", "Sosyal ve kültür"),
             ("kisisel_bakim_cesitli", "Kişisel bakım ve çeşitli"), ("egitim", "Eğitim")]
    satir = [[ad, tl10(r[k]), yuzde(float(r[k]) * carpan / net)] for k, ad in adlar]
    satir.append(["Beklenmedik gider payı", tl10(r["beklenmedik"]), yuzde(float(r["beklenmedik"]) / net)])
    satir.append(["**Net**", f"**{tl10(net)}**", "**100,0%**"])
    o = [f"## 5. Kalem payları ({r['il']} örneği)", "",
         f"Aylık, TL, {YUVARLAMA_TL} TL'ye yuvarlı (yuvarlama nedeniyle satırlar toplamdan birkaç lira sapabilir). Pay, "
         "kalemin beklenmedik gider çarpanıyla büyütülmüş hali / net.", ""]
    o += md_tablo(["Kalem", "Tutar", "Net içindeki pay"], satir)
    o.append("")
    top5 = sorted([(float(r[k]), ad) for k, ad in adlar], reverse=True)[:3]
    o.append("En büyük üç kalem: " + ", ".join(f"{ad} ({yuzde(v * carpan / net)})" for v, ad in top5) + ".")
    if kalem is not None:
        kk = kalem[kalem["plaka"] == plaka]
        if not kk.empty:
            toplam = float(kk["tutar_tl"].sum())
            fark = toplam - float(r["ara_toplam"])
            o.append("")
            o.append("Kalem dökümü (cikti/kalem_dokumu.csv) grup toplamları: "
                     + ", ".join(f"{g} {tl10(v)}" for g, v in kk.groupby("grup")["tutar_tl"].sum().items())
                     + f". Döküm toplamı ile maas_81_il.csv ara toplamı farkı: {tl(fark, 2)} TL.")
    else:
        o.append("")
        o.append(f"Kalem dökümü (cikti/kalem_dokumu.csv): {YOK_NOTU}.")
    return o


def _il_adi(maas: pd.DataFrame) -> dict[int, str]:
    return {int(p): i for p, i in zip(maas["plaka"], maas["il"])}


def bolum_kira(maas: pd.DataFrame, secim: dict | None, etki: pd.DataFrame | None) -> list[str]:
    o = ["## 6. Kira modeli kararı ve tahmini illerde aralık", ""]
    tahmin = maas[maas["kira_kaynagi"].astype(str).str.upper() != "TCMB"]
    o.append(f"TCMB {len(maas) - len(tahmin)} ilin birim kirasını verir; **{len(tahmin)} ilin kirası model tahminidir**. "
             "Bu illerde tek rakam yerine %90 aralığı esas alınmalıdır.")
    o.append("")
    if secim is not None:
        adlar = _il_adi(maas)
        ceyrek = secim.get("ceyrek")
        o.append("Model seçimi (cikti/kira_secim.json" + (f", çeyrek {ceyrek}" if ceyrek else "") + "):")
        o.append("")
        satir = []
        for grup, v in secim.get("secim", {}).items():
            iller = ", ".join(adlar.get(int(p), str(p)) for p in v.get("iller", []))
            satir.append([grup, v.get("secilen"), v.get("en_iyi_taban"), v.get("en_iyi_ag"), v.get("q90"), iller,
                          v.get("neden")])
        o += md_tablo(["Grup", "Seçilen", "En iyi taban", "En iyi AutoGluon", "q90", "İller", "Neden"], satir)
        o.append("")
        o.append("Kural: AutoGluon yalnızca ortanca ve p90 hatanın ikisinde birden en iyi taban çizgisinden iyiyse "
                 "seçilir; aksi halde taban çizgisi (B3) kalır.")
    else:
        o.append(f"Kira modeli kararı (cikti/kira_secim.json): {YOK_NOTU}.")
    o.append("")
    if len(tahmin):
        satir = []
        for _, r in tahmin.sort_values("net_aylik", ascending=False).iterrows():
            satir.append([r["il"], r["kira_modeli"], tl10(r["net_aylik"]), tl10(r["net_alt90"]), tl10(r["net_ust90"]),
                          tl10(r["brut_alt90"]), tl10(r["brut_ust90"])])
        o.append("Tahmini illerde net ve brüt %90 aralığı (kira tahmininin aralık uçlarıyla yeniden hesaplanmış):")
        o.append("")
        o += md_tablo(["İl", "Kira modeli", "Net", "Net alt %90", "Net üst %90", "Brüt alt %90", "Brüt üst %90"], satir)
        genislik = (tahmin["net_ust90"] - tahmin["net_alt90"])
        o.append("")
        o.append(f"Aralık genişliği (net üst - alt): en dar {tl10(genislik.min())}, en geniş {tl10(genislik.max())} TL.")
    o.append("")
    if etki is not None and len(etki):
        o.append("Model seçiminin net üzerindeki etkisi (seçilen model - B3; cikti/kira_modeli_etkisi.csv):")
        o.append("")
        satir = [[r["il"], r["secilen_model"], tl10(r["net_secilen"]), tl10(r["net_b3"]), tl10(r["net_fark_tl"])]
                 for _, r in etki.iterrows()]
        o += md_tablo(["İl", "Seçilen model", "Net (seçilen)", "Net (B3)", "Fark"], satir)
        o.append("")
        o.append(f"En büyük mutlak etki: {tl10(etki['net_fark_tl'].abs().max())} TL "
                 f"({etki.loc[etki['net_fark_tl'].abs().idxmax(), 'il']}).")
    else:
        o.append(f"Kira modeli etkisi (cikti/kira_modeli_etkisi.csv): {YOK_NOTU}.")
    return o


def bolum_isinma(maas: pd.DataFrame, e: pd.DataFrame | None) -> list[str]:
    o = ["## 7. Isınma etkisi", ""]
    if e is None or e.empty:
        return o + [f"Isınma etkisi (cikti/isinma_etkisi.csv): {YOK_NOTU}."]
    o.append("Doğalgaz miktarı ilin ısınma gün-derecesine (HDD) göre ölçeklenir; ulusal ortalama miktar korunur. "
             "Aşağıda ölçeklemenin, sabit ulusal miktara göre il bazındaki etkisi (cikti/isinma_etkisi.csv) var.")
    o.append("")
    f = e["net_fark"]
    sd = e["sira_degisimi"]
    o += md_tablo(["Ölçü", "Değer"], [
        ["Gaz miktarı (yeni), en düşük", f"{tl(e['gaz_m3_yeni'].min(), 1)} m3 ({e.loc[e['gaz_m3_yeni'].idxmin(), 'il']})"],
        ["Gaz miktarı (yeni), en yüksek", f"{tl(e['gaz_m3_yeni'].max(), 1)} m3 ({e.loc[e['gaz_m3_yeni'].idxmax(), 'il']})"],
        ["Gaz miktarı (eski, sabit ulusal) ortanca", f"{tl(e['gaz_m3_eski'].median(), 1)} m3"],
        ["Net farkı (yeni - eski), ortanca", f"{tl(f.median())} TL"],
        ["Net farkı, en düşük", f"{tl(f.min())} TL ({e.loc[f.idxmin(), 'il']})"],
        ["Net farkı, en yüksek", f"+{tl(f.max())} TL ({e.loc[f.idxmax(), 'il']})"],
        ["Neti artan il sayısı", int((f > 0).sum())],
        ["Neti azalan il sayısı", int((f < 0).sum())],
        ["Sırası değişen il sayısı", int((sd != 0).sum())],
        ["En büyük sıra değişimi", f"{int(sd.abs().max())} basamak ({e.loc[sd.abs().idxmax(), 'il']})"],
    ])
    # tutarlılık: etki dosyasındaki yeni net, güncel maas tablosuyla aynı mı
    m = maas.set_index("plaka")["net_aylik"]
    ort = e.set_index("plaka")["net_yeni"]
    ortak = m.index.intersection(ort.index)
    sapma = float((m.loc[ortak] - ort.loc[ortak]).abs().max()) if len(ortak) else float("nan")
    o.append("")
    o.append(f"Tutarlılık: etki dosyasındaki 'net_yeni' ile maas_81_il.csv neti arasındaki en büyük mutlak fark "
             f"{tl(sapma, 2)} TL ({len(ortak)} il).")
    return o


def bolum_kucuk_daire(dizin: Path, docs_dizini: Path) -> list[str]:
    o = ["## 8. Küçük daire kirası", ""]
    d = _csv(dizin, KUCUK_DAIRE_CSV)
    md = docs_dizini / KUCUK_DAIRE_MD
    if d is None and not md.exists():
        return o + [f"Küçük daire kirası düzeltmesi: {YOK_NOTU} (cikti/{KUCUK_DAIRE_CSV} ve docs/{KUCUK_DAIRE_MD} yok)."]
    if md.exists():
        karar = _karar_satirlari(md.read_text(encoding="utf-8"))
        o.append(f"Karar (docs/{KUCUK_DAIRE_MD}):")
        o.append("")
        o += [("> " + s) if s.strip() else ">" for s in karar]
    else:
        o.append(f"Karar belgesi (docs/{KUCUK_DAIRE_MD}): {YOK_NOTU}.")
    o.append("")
    if d is not None and len(d):
        o.append(f"Etki tablosu (cikti/{KUCUK_DAIRE_CSV}, {len(d)} satır):")
        o.append("")
        o += _genel_ozet(d)
    else:
        o.append(f"Etki tablosu (cikti/{KUCUK_DAIRE_CSV}): {YOK_NOTU}.")
    return o


def _karar_satirlari(metin: str, azami: int = 25) -> list[str]:
    """'Karar' geçen başlığın gövdesi (aynı ya da üst düzey sonraki başlığa kadar); yoksa bir yönlendirme."""
    satirlar = metin.splitlines()
    for i, s in enumerate(satirlar):
        m = re.match(r"^(#+)\s*(.*)$", s)
        if m and "karar" in m.group(2).lower():
            seviye = len(m.group(1))
            govde = []
            for t in satirlar[i + 1:]:
                m2 = re.match(r"^(#+)\s", t)
                if m2 and len(m2.group(1)) <= seviye:
                    break
                govde.append(t.rstrip())
            while govde and not govde[0].strip():
                govde.pop(0)
            while govde and not govde[-1].strip():
                govde.pop()
            if govde:
                return govde[:azami] + (["..."] if len(govde) > azami else [])
    return ["(belgede 'Karar' başlığı bulunamadı; ayrıntı için belgenin kendisine bakın.)"]


def _genel_ozet(d: pd.DataFrame) -> list[str]:
    """Şeması önceden bilinmeyen etki tablosu: 'fark' sütunlarının özeti ve en büyük etkili 5 il."""
    o = []
    farklar = [c for c in d.columns if "fark" in c.lower() and pd.api.types.is_numeric_dtype(d[c])]
    if farklar:
        satir = []
        for c in farklar:
            x = d[c].dropna()
            if len(x):
                satir.append([c, tl(x.median(), 1), tl(x.min(), 1), tl(x.max(), 1)])
        o += md_tablo(["Sütun", "Ortanca", "En düşük", "En yüksek"], satir)
        ana = farklar[0]
        if "il" in d.columns:
            en = d.reindex(d[ana].abs().sort_values(ascending=False).index).head(5)
            o.append("")
            o.append(f"'{ana}' sütununda mutlak değeri en büyük 5 il:")
            o.append("")
            sut = [c for c in ["il", ana] if c in d.columns]
            o += md_tablo(sut, en[sut].values.tolist())
    else:
        o += md_tablo([str(c) for c in d.columns[:8]], d.head(10).iloc[:, :8].values.tolist())
        if len(d) > 10:
            o.append("")
            o.append(f"(İlk 10 satır gösterildi; toplam {len(d)}.)")
    return o


def _guvenli(f, *a, **k):
    """Karşılaştırma fonksiyonu hata verirse (veri dosyası yok vb.) (None, neden) döner."""
    try:
        return f(*a, **k), None
    except Exception as ex:  # noqa: BLE001 - rapor çökmemeli, neden raporda yazılır
        return None, f"{type(ex).__name__}: {ex}"


def dis_sonuclar(maas: pd.DataFrame, cfg: dict | None, cfg_hata: str | None) -> dict:
    """gecim81.karsilastir'in SAF fonksiyonları; dosya yazan `main`/`md_uret` çağrılmaz."""
    from . import karsilastir as k  # geç içe aktarım: yalnızca raporlama sırasında
    s: dict = {"cfg_hata": cfg_hata}
    s["asgari"], s["asgari_hata"] = _guvenli(k.asgari_karsilastirma, maas)
    if cfg is None:
        s["turkis"], s["turkis_hata"] = None, cfg_hata
        s["sgk"], s["sgk_hata"] = None, cfg_hata
    else:
        s["turkis"], s["turkis_hata"] = _guvenli(k.turkis, maas, cfg)
        s["sgk"], s["sgk_hata"] = _guvenli(k.sgk_karsilastirma, maas, cfg)
    s["bsgp"], s["bsgp_hata"] = _guvenli(k.bsgp_karsilastirma, maas)
    return s


def bolum_dis(maas: pd.DataFrame, cfg: dict | None, dis: dict) -> list[str]:
    o = ["## 9. Dış karşılaştırma", "",
         "Dış değerler hesaba girmez; yalnızca burada okunur. Sayılar config dosyaları ve çıktı tablolarından, "
         "`gecim81.karsilastir` modülünün dosya yazmayan fonksiyonlarıyla hesaplanmıştır.", ""]
    tk = dis["turkis"]
    o.append("### Türk-İş bekâr çalışan yaşama maliyeti")
    o.append("")
    if tk:
        t = (cfg or {}).get("turkis", {})
        o += md_tablo(["Ölçü", "Değer"], [
            ["Bizim net (" + tk["il"] + f", {YUVARLAMA_TL} TL yuvarlı)", tl10(tk["bizim_net"]) + " TL"],
            ["Türk-İş tutarı (" + str(t.get("donem", "")) + ")", tl(tk["dis"], 2) + " TL"],
            ["Oran (bizim / Türk-İş)", tl(tk["oran"], 3)],
            ["Fark (yuvarlamasız)", tl(tk["fark_tl"], 0) + " TL"],
            [f"Önceden konan ±{yuzde(tk['esik'], 0)} eşiği içinde mi", "evet" if tk["esik_icinde"] else "HAYIR"],
            ["Gıda oranı (bizim / Türk-İş 4 kişilik mutfak ÷ 4, kaba)", tl(tk["gida_oran"], 3)],
        ])
        o.append("")
        if tk["esik_icinde"]:
            o.append("Sonuç Türk-İş değerinin önceden konan eşiği içindedir.")
        else:
            o.append("Sonuç Türk-İş değerinin önceden konan eşiği dışındadır; eşik gevşetilmemiştir. Sonuç dışarıdan "
                     "doğrulanmış sayılmamalıdır. Türk-İş kalem dökümü elimizde olmadığından fark kalem kalem "
                     "açıklanamıyor." + (" Kapsam farkı (lokanta, eğitim, aidat sıfır) sonucu aşağı çeker."
                                 if tk["oran"] < 1 else ""))
    else:
        o.append(f"Türk-İş karşılaştırması hesaplanamadı ({dis['turkis_hata']}).")
    o.append("")
    o.append("### TÜİK BSGP fiyat düzeyi sıra ilişkisi (İBBS-2 bölgeleri)")
    o.append("")
    bs = dis["bsgp"]
    if bs:
        ad = {"net": "Net endeksi - BSGP genel", "kira_disi": "Kira dışı kalemler - BSGP genel",
              "yalniz_kira": "Yalnız kira (bağımsız bileşen) - BSGP genel",
              "yalniz_kira_konut_endeksi": "Yalnız kira - BSGP konut",
              "bsgp_olcekli_kalemler": "BSGP ile ölçeklenen kalemler (neredeyse döngüsel)"}
        satir = [[ad[k], v["n"], tl(v["spearman_rho"], 3), tl(v["pearson_r_log"], 3)]
                 for k, v in bs["korelasyon"].items() if k in ad]
        o += md_tablo(["Karşılaştırma", "Bölge sayısı", "Spearman rho", "Pearson r (log)"], satir)
        o.append("")
        o.append("BSGP hem hesapta (gıda ve göreli kalemler) hem karşılaştırmada kullanıldığı için ilişki kısmen "
                 "bağımsız değildir; bağımsız bileşen yalnızca kiradır.")
    else:
        o.append(f"BSGP karşılaştırması hesaplanamadı ({dis['bsgp_hata']}).")
    o.append("")
    o.append("### SGK özel sektör ortalama kazancı")
    o.append("")
    sg = dis["sgk"]
    if sg:
        o += md_tablo(["Ölçü", "Değer"], [
            [f"SGK yılı / günlük kazanç x gün", f"{sg['yil']} / {sg['gun']}"],
            ["Oran (bizim brüt / SGK özel aylık), ortanca", tl(sg["oran_medyan"], 3)],
            ["Oran, en düşük - en yüksek", f"{tl(sg['oran_min'], 3)} - {tl(sg['oran_max'], 3)}"],
            ["Oranı 1'in üstünde il sayısı", f"{sg['oran_ustu_1']} / {sg['n']}"],
            ["Spearman rho (bizim brüt, SGK özel)", tl(sg["spearman_rho"], 3)],
            ["Pearson r (log)", tl(sg["pearson_r_log"], 3)],
        ])
        o.append("")
        o.append("SGK değerleri geçmiş yıl kazancıdır, hesap 2026'dır; ham oran bu yüzden yukarı yanlıdır.")
    else:
        o.append(f"SGK karşılaştırması hesaplanamadı ({dis['sgk_hata']}).")
    return o


def bolum_duyarlilik(d: pd.DataFrame | None) -> list[str]:
    o = ["### Duyarlılık senaryoları", "", "Net tutarlar yuvarlamasızdır (cikti/duyarlilik.csv); fark yüzdeleri taban senaryoya göredir.", ""]
    if d is None or d.empty:
        return o + [f"Duyarlılık (cikti/duyarlilik.csv): {YOK_NOTU}."]
    satir = [[r["aciklama"], tl(r["ankara_net"]), tl(r["ankara_fark_pct"], 1) + "%",
              tl(r["ulusal_ortanca_net"]), tl(r["ulusal_fark_pct"], 1) + "%"] for _, r in d.iterrows()]
    o += md_tablo(["Senaryo", "Ankara net", "Ankara fark", "Ulusal ortanca net", "Ulusal fark"], satir)
    return o


def bolum_sinirlar(maas: pd.DataFrame, dis: dict, ek: dict) -> list[str]:
    tahmin = int((maas["kira_kaynagi"].astype(str).str.upper() != "TCMB").sum())
    o = ["## 10. Bilinen sınırlar", ""]
    s = [
        "Tek kişi, 1+1 yaklaşık ev (kullanıcı kararı); resmi bir 1+1 alanı istatistiği yoktur. Çok kişili hane kapsam dışıdır.",
        "Lokanta, eğitim ve aidat sepette yoktur (kullanıcı kararı); üçü de sonucu aşağı çeker, etkisi ölçülemedi.",
    ]
    a = maas[maas["plaka"] == 6]
    if not a.empty:
        r = a.iloc[0]
        s.append(f"Ulaşım gelir-payı (HBS) yöntemiyle hesaplanır ve araç alımını içerir; araçsız tek kişi için üst sınırdır "
                 f"({r['il']}: {tl10(r['ulasim'])} TL, ara toplamın {yuzde(float(r['ulasim']) / float(r['ara_toplam']), 0)}). "
                 "Toplu taşıma yöntemine geçilmemesi kullanıcı kararıdır.")
    s.append(f"{tahmin} ilin kirası model tahminidir; bu illerde tek net yerine %90 aralığı esas alınmalıdır (bölüm 6). "
             "TCMB birim kirası küçük daire için düşük kalıyor olabilir (bölüm 8).")
    s.append("Isınma ölçeklemesi tek yıllık, gürültülü il gözlemine dayanır; soğuk illerde enerji hâlâ eksik olabilir (bölüm 7).")
    s.append("Gıda fiyatı sınırlı sayıda ilin örnekleminden gelir; il farkı BSGP gıda endeksinden taşınır.")
    tk = dis.get("turkis")
    if tk and not tk["esik_icinde"]:
        s.append(f"Türk-İş ölçütü sağlanmıyor (oran {tl(tk['oran'], 3)}, eşik ±{yuzde(tk['esik'], 0)}); sonuç dışarıdan "
                 "doğrulanmadı sayılmalıdır.")
    s.append("BSGP hem hesapta hem karşılaştırmada kullanıldığı için BSGP sıra ilişkisi kısmen bağımsız değildir.")
    s.append("SGK karşılaştırması geçmiş yıl kazancıdır (yıl farkı, oran yukarı yanlı).")
    s.append("Brüt, 12 ay aynı maaş (zam yok) varsayar; engelli indirimi gibi özel durumlar yoktur.")
    o += [f"- {x}" for x in s]
    return o


def bolum_dogrulama(test_ozeti: str | None) -> list[str]:
    o = ["## 11. Doğrulama özeti", ""]
    if test_ozeti and test_ozeti.strip():
        o.append(test_ozeti.strip())
    else:
        o.append("Test özeti verilmedi (rapor `--test-ozeti` parametresi olmadan üretildi); test sayısı bu raporda yazılmaz.")
    return o


def bolum_dosyalar(dizin: Path, docs_dizini: Path) -> list[str]:
    dosyalar = ["maas_81_il.csv", "kalem_dokumu.csv", "duyarlilik.csv", "isinma_etkisi.csv", "kira_secim.json",
                "kira_modeli_etkisi.csv", KUCUK_DAIRE_CSV]
    satir = [[f"cikti/{f}", "var" if (dizin / f).exists() else YOK_NOTU] for f in dosyalar]
    satir.append([f"docs/{KUCUK_DAIRE_MD}", "var" if (docs_dizini / KUCUK_DAIRE_MD).exists() else YOK_NOTU])
    return ["## Ek. Rapora girdi olan dosyalar", ""] + md_tablo(["Dosya", "Durum"], satir)


# ---------------------------------------------------------------------------------------------
# Üretim
# ---------------------------------------------------------------------------------------------
def uret(cikti_dizini: Path | str | None = None, docs_dizini: Path | str | None = None,
         config_dizini: Path | str | None = None, test_ozeti: str | None = None) -> str:
    """Markdown rapor metnini döndürür (dosya yazmaz)."""
    dizin = Path(cikti_dizini or CIKTI_DIZINI)
    docs = Path(docs_dizini or DOCS_DIZINI)
    cfgd = Path(config_dizini or CONFIG_DIZINI)
    maas = maas_oku(dizin)
    sepet = _yaml(cfgd / "sepet.yaml")
    cfg = _yaml(cfgd / "karsilastirma.yaml")
    cfg_hata = None if cfg is not None else "config/karsilastirma.yaml yok"
    dis = dis_sonuclar(maas, cfg, cfg_hata)
    secim = _json(dizin / "kira_secim.json")

    parcalar = [
        ["# 81 il için tek kişinin minimum insanca yaşam maaşı: sonuç raporu", "",
         "Bu rapor `python -m gecim81.rapor` ile mevcut çıktı dosyalarından otomatik üretilmiştir; her sayı bir çıktı ya da "
         "config dosyasından gelir."],
        bolum_amac(sepet, maas),
        bolum_yontem(sepet, maas),
        bolum_tablo(maas),
        bolum_istatistik(maas, dis["asgari"]),
        bolum_kalem(maas, _csv(dizin, "kalem_dokumu.csv")),
        bolum_kira(maas, secim, _csv(dizin, "kira_modeli_etkisi.csv")),
        bolum_isinma(maas, _csv(dizin, "isinma_etkisi.csv")),
        bolum_kucuk_daire(dizin, docs),
        bolum_dis(maas, cfg, dis) + [""] + bolum_duyarlilik(_csv(dizin, "duyarlilik.csv")),
        bolum_sinirlar(maas, dis, {}),
        bolum_dogrulama(test_ozeti),
        bolum_dosyalar(dizin, docs),
    ]
    return "\n\n".join("\n".join(p) for p in parcalar).rstrip() + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Sonuç raporu (docs/SONUC_RAPORU.md) üretir; yalnızca okur, hesaplamaz.")
    ap.add_argument("--cikti", default=str(RAPOR_YOLU), help="yazılacak Markdown dosyası")
    ap.add_argument("--cikti-dizin", default=str(CIKTI_DIZINI), help="okunacak çıktı CSV/JSON dizini")
    ap.add_argument("--docs-dizin", default=str(DOCS_DIZINI), help="okunacak docs dizini (KUCUK_DAIRE_KIRA.md için)")
    ap.add_argument("--config-dizin", default=str(CONFIG_DIZINI), help="okunacak config dizini")
    ap.add_argument("--test-ozeti", default=None, help="doğrulama bölümüne yazılacak metin (test sayısı vb.)")
    a = ap.parse_args(argv)
    metin = uret(a.cikti_dizin, a.docs_dizin, a.config_dizin, a.test_ozeti)
    yol = Path(a.cikti)
    yol.parent.mkdir(parents=True, exist_ok=True)
    yol.write_text(metin, encoding="utf-8")
    print(f"Rapor yazıldı: {yol} ({len(metin.splitlines())} satır)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
