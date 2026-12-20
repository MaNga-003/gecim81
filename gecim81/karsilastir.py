"""Dış çıktılarla karşılaştırma: docs/KARSILASTIRMA.md.

Çalıştırma: PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.karsilastir [--maas CSV] [--cikti MD]

Karşılaştırılan dış değerler HESABA GİRMEZ (config/karsilastirma.yaml; kaynakları orada). Her karşılaştırma bir
sayısal metrik verir; metrikler `karsilastir()` sözlüğünde de döner (testler bu sözlüğü kullanır).

    1. Türk-İş bekâr çalışan aylık yaşama maliyeti (Ankara)      : oran, +-%25 eşiği, kalem farkı açıklaması
    2. TÜİK BSGP genel fiyat düzeyi (26 İBBS-2 bölgesi)         : Spearman rho ve Pearson r (log); kısmen bağımsız değil
    3. Net asgari ücret                                          : kaç ilde gereken net bunun üstünde
    4. SGK 2025 özel sektör ortalama günlük kazanç x 30          : il bazında oran, en büyük açıklar, yıl farkı
    5. TÜİK GYKA bölgesel yoksulluk sınırı                       : ham dosya varsa yalnızca bağlam
    6. Duyarlılık (gecim81/duyarlilik.py)                        : kira, gıda, ulaşım oranı, gıda P25/P75 senaryoları;
                                                                   6.1 kira modeli seçiminin etkisi (AG2 / B3)
    7. Hane (cikti/hane_81_il.csv, docs/HANE_YONTEMI.md bölüm 8)   : C1 hane/tek oranı ve OECD-değiştirilmiş (TÜİK eşdeğer
                                                                   fert) ölçek; C2 Ankara y2c2/y1c0 ve Türk-İş 4 kişi/bekâr
                                                                   oranı; C3 seviye (xfail strict); C4 gıda (yalnızca rapor)

Dış değerler (config/karsilastirma.yaml) yalnızca bu modülde okunur; hesapla, sepet, vergi, kira ve market modülleri bu
dosyayı hiç okumaz (tests/test_hesapla.py::test_dis_deger_hesaba_girmiyor_* bunu ölçer).
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy import stats

from . import CONFIG_DIZINI, CIKTI_DIZINI, HAM_DIZINI, KOK
from . import veri as _veri
from . import vergi as _vergi
from .anahtar import anahtar

CONFIG_YOLU = CONFIG_DIZINI / "karsilastirma.yaml"
MD_YOLU = KOK / "docs" / "KARSILASTIRMA.md"


def config_oku(yol: Path | str | None = None) -> dict:
    with open(yol or CONFIG_YOLU, encoding="utf-8") as f:
        return yaml.safe_load(f)


def maas_oku(yol: Path | str | None = None) -> pd.DataFrame:
    yol = Path(yol or CIKTI_DIZINI / "maas_81_il.csv")
    if not yol.exists():
        raise FileNotFoundError(f"{yol} yok; önce python -m gecim81.hesapla çalıştırın")
    return pd.read_csv(yol).sort_values("plaka").reset_index(drop=True)


# ---------------------------------------------------------------------------------------------
# Yardımcılar
# ---------------------------------------------------------------------------------------------
def nufus() -> pd.Series:
    """plaka -> nüfus (kullanıcı göstergeleri, 'Nüfus (yardımcı)'); bölge ağırlığı için."""
    g = _veri.oku_gostergeler().set_index("plaka")["Nüfus (yardımcı)"].astype(float)
    if g.isna().any() or (g <= 0).any():
        raise ValueError("Nüfus sütununda eksik ya da pozitif olmayan değer var")
    return g


def bolge_endeksi(maas: pd.DataFrame, sutun: pd.Series | str, agirlik: pd.Series) -> pd.Series:
    """İBBS-2 bölgesi başına nüfus ağırlıklı ortalama / Türkiye nüfus ağırlıklı ortalaması x 100 (TR=100)."""
    d = maas[["plaka", "ibbs2"]].copy()
    d["x"] = (maas[sutun] if isinstance(sutun, str) else sutun).to_numpy(float)
    d["w"] = d["plaka"].map(agirlik).to_numpy(float)
    tr = np.average(d["x"], weights=d["w"])
    b = d.groupby("ibbs2").apply(lambda g: np.average(g["x"], weights=g["w"]), include_groups=False)
    return (b / tr * 100).sort_index()


def korelasyon(a: pd.Series, b: pd.Series) -> dict:
    """Spearman rho ve log değerler üzerinde Pearson r (n, p değerleriyle). a ve b aynı indeksli, pozitif."""
    a, b = a.align(b, join="inner")
    rho, p_rho = stats.spearmanr(a, b)
    r, p_r = stats.pearsonr(np.log(a), np.log(b))
    return {"n": int(len(a)), "spearman_rho": float(rho), "spearman_p": float(p_rho),
            "pearson_r_log": float(r), "pearson_p": float(p_r)}


# ---------------------------------------------------------------------------------------------
# 1) Türk-İş
# ---------------------------------------------------------------------------------------------
KALEM_ADLARI = {"kira": "kira", "gida": "gıda", "enerji_su": "elektrik-doğalgaz-su", "ulasim": "ulaşım",
                "giyim": "giyim", "ev_esyasi_bakim": "ev eşyası ve bakım", "saglik": "sağlık",
                "iletisim": "iletişim", "sosyal_kultur": "sosyal ve kültür",
                "kisisel_bakim_cesitli": "kişisel bakım ve çeşitli", "egitim": "eğitim", "aidat": "aidat"}


def turkis(maas: pd.DataFrame, cfg: dict) -> dict:
    t = cfg["turkis"]
    r = maas[maas["plaka"] == t["il_plaka"]].iloc[0]
    dis = float(t["bekar_calisan_yasama_maliyeti_tl"])
    esik = float(cfg["esik_oran"])
    oran = float(r["net_aylik"] / dis)
    oran_ara = float(r["ara_toplam"] / dis)
    gida_kisi = float(t["dort_kisi_gida_tl"]) / 4.0
    kalemler = {k: float(r[k]) for k in KALEM_ADLARI}
    return {
        "il": r["il"], "bizim_net": float(r["net_aylik"]), "bizim_ara_toplam": float(r["ara_toplam"]),
        "dis": dis, "oran": oran, "oran_beklenmedik_oncesi": oran_ara, "fark_tl": float(r["net_aylik"] - dis),
        "esik": esik, "esik_icinde": bool(abs(oran - 1) <= esik),
        "gida_bizim": float(r["gida"]), "gida_dis_kisi_basi": gida_kisi, "gida_oran": float(r["gida"] / gida_kisi),
        "kalemler": kalemler, "kira_m2": float(r["kira_m2"]),
    }


def turkis_aciklama(tk: dict) -> list[str]:
    """Orana göre olası nedenler. Türk-İş bekâr tutarının kalem dökümü kaynaklarımızda yok: nedenler kalitatiftir,
    yalnızca bizim tarafın kalemleri sayısaldır."""
    k = tk["kalemler"]
    yon_dusuk = tk["oran"] < 1
    s = []
    s.append("Türk-İş'in bekâr çalışan tutarının kalem dökümü elimizdeki kaynakta (docs/ARASTIRMA.md) yok. Bu yüzden "
             "kalem karşılaştırması yalnızca gıda için (4 kişilik mutfak tutarı / 4, kaba) yapılabildi; diğer nedenler "
             "yöntem farkından çıkarılan olasılıklardır, ölçülmüş değil.")
    if yon_dusuk:
        s += [
            f"Kapsam: bizim sepette lokanta-kafe yok (config lokanta dahil:false), eğitim 0 ve aidat 0; Türk-İş "
            f"sepeti bunları barındırabilir. Bizde eğitim {k['egitim']:,.0f} TL, aidat {k['aidat']:,.0f} TL.",
            "Normatif ve asgari tutum: gıda TÜBER 2.200 kcal örüntüsüyle, kira 50 m2 TCMB ortanca birim kirayla "
            "hesaplanır; Türk-İş'in sepeti fiili tüketim alışkanlığını yansıtır ve daha geniştir.",
            "Kira: TCMB birim kira göstergesi (50 m2 ile çarpılır) yeni kiracının güncel ilan fiyatından düşük "
            "kalıyor olabilir (varsayım, bu çalışmada ölçülmedi); Ankara için bizim kira_m2 " + f"{_f(tk['kira_m2'], 1)} TL/m2.",
        ]
    else:
        s += [
            "Kapsam: bizim sepet Türk-İş'in bekâr tutarından geniş olabilir (göreli yöntemle ulaşım araç alımı ve "
            "yakıtı da içeren HBS payıyla hesaplanır; araçsız tek kişi için üst sınırdır), ayrıca x1,05 pay eklenir.",
            f"Ulaşım: bizim ulaşım kalemi {k['ulasim']:,.0f} TL; toplu taşıma tarifesiyle yeniden hesaplanırsa düşer.",
            f"Kira: 50 m2 x TCMB birim kira; bekâr için daha küçük ya da paylaşımlı konut varsayan sendika "
            f"hesabından yüksek olabilir (kira {k['kira']:,.0f} TL).",
        ]
    s.append("Dönem: Türk-İş değeri Kasım 2026; bizim enerji fiyatları Kasım 2026 TÜFE tablosundan, gıda fiyatları "
             "çekim tarihli market verisinden, BSGP deseni 2024'ten gelir.")
    return s


# ---------------------------------------------------------------------------------------------
# 2) BSGP
# ---------------------------------------------------------------------------------------------
def bsgp_karsilastirma(maas: pd.DataFrame) -> dict:
    ag = nufus()
    bs = _veri.oku_bsgp_grup(2024).set_index("ibbs2_kodu")
    genel, konut = bs["genel"], bs["konut"]
    m = maas.copy()
    m["kira_disi"] = m["ara_toplam"] - m["kira"]
    m["bsgp_olcekli"] = m["ara_toplam"] - m["kira"] - m["enerji_su"] - m["aidat"]
    m["net_x"] = m["net_aylik"]
    e_net = bolge_endeksi(m, "net_x", ag)
    e_kira = bolge_endeksi(m, "kira", ag)
    e_kd = bolge_endeksi(m, "kira_disi", ag)
    e_bo = bolge_endeksi(m, "bsgp_olcekli", ag)
    sonuc = {
        "net": korelasyon(e_net, genel),
        "kira_disi": korelasyon(e_kd, genel),
        "yalniz_kira": korelasyon(e_kira, genel),
        "yalniz_kira_konut_endeksi": korelasyon(e_kira, konut),
        "bsgp_olcekli_kalemler": korelasyon(e_bo, genel),
        "net_ve_kira_endeksi": korelasyon(e_net, e_kira),
    }
    tablo = pd.DataFrame({"net_endeksi": e_net, "kira_endeksi": e_kira, "kira_disi_endeksi": e_kd,
                          "bsgp_genel": genel.reindex(e_net.index), "bsgp_konut": konut.reindex(e_net.index)})
    tablo["nufus"] = maas.assign(n=maas["plaka"].map(ag)).groupby("ibbs2")["n"].sum()
    return {"korelasyon": sonuc, "tablo": tablo.reset_index().rename(columns={"index": "ibbs2"}),
            "bolge_sayisi": int(len(e_net))}


# ---------------------------------------------------------------------------------------------
# 3) Asgari ücret
# ---------------------------------------------------------------------------------------------
def asgari_karsilastirma(maas: pd.DataFrame) -> dict:
    net_as = float(_vergi.parametreler()["asgari_ucret"]["net_aylik_resmi"])
    ust = maas[maas["net_aylik"] > net_as]
    return {"net_asgari": net_as, "ust_il_sayisi": int(len(ust)), "il_sayisi": int(len(maas)),
            "ust_alt90": int((maas["net_alt90"] > net_as).sum()), "ust_ust90": int((maas["net_ust90"] > net_as).sum()),
            "min_net": float(maas["net_aylik"].min()), "min_il": maas.loc[maas["net_aylik"].idxmin(), "il"],
            "max_net": float(maas["net_aylik"].max()), "max_il": maas.loc[maas["net_aylik"].idxmax(), "il"],
            "medyan_oran": float(np.median(maas["net_aylik"]) / net_as),
            "ust_iller": ust["il"].tolist(), "alt_iller": maas.loc[maas["net_aylik"] <= net_as, "il"].tolist()}


# ---------------------------------------------------------------------------------------------
# 4) SGK
# ---------------------------------------------------------------------------------------------
def sgk_karsilastirma(maas: pd.DataFrame, cfg: dict) -> dict:
    c = cfg["sgk"]
    s = _veri.oku_sgk_ortalama_kazanc(int(c["yil"])).set_index("plaka")
    m = maas.set_index("plaka")
    d = pd.DataFrame({"il": m["il"], "bizim_brut": m["brut_aylik"],
                      "sgk_ozel_aylik": s["ozel"] * c["gun_sayisi"], "sigortali_ozel": s["sigortali_ozel"]})
    d["oran"] = d["bizim_brut"] / d["sgk_ozel_aylik"]
    rho, p = stats.spearmanr(d["bizim_brut"], d["sgk_ozel_aylik"])
    r, pr = stats.pearsonr(np.log(d["bizim_brut"]), np.log(d["sgk_ozel_aylik"]))
    return {"tablo": d.reset_index(), "oran_medyan": float(d["oran"].median()), "oran_min": float(d["oran"].min()),
            "oran_max": float(d["oran"].max()), "oran_ustu_1": int((d["oran"] > 1).sum()), "n": int(len(d)),
            "spearman_rho": float(rho), "spearman_p": float(p), "pearson_r_log": float(r), "pearson_p": float(pr),
            "yil": int(c["yil"]), "gun": int(c["gun_sayisi"])}


# ---------------------------------------------------------------------------------------------
# 5) GYKA
# ---------------------------------------------------------------------------------------------
def gyka_var(cfg: dict) -> bool:
    return (HAM_DIZINI / cfg["gyka"]["ham_dosya"]).exists()


# ---------------------------------------------------------------------------------------------
# Hepsi
# ---------------------------------------------------------------------------------------------
def karsilastir(maas: pd.DataFrame | None = None, cfg: dict | None = None, hane: pd.DataFrame | None = None) -> dict:
    cfg = cfg or config_oku()
    maas = maas_oku() if maas is None else maas
    s = {"turkis": turkis(maas, cfg), "bsgp": bsgp_karsilastirma(maas), "asgari": asgari_karsilastirma(maas),
         "sgk": sgk_karsilastirma(maas, cfg), "gyka_ham_dosya_var": gyka_var(cfg)}
    if hane is None and HANE_YOLU.exists():
        hane = hane_oku()
    if hane is not None and "hane" in cfg:
        s["hane"] = hane_karsilastirma(hane, cfg)
    return s


def _f(x: float, n: int = 0) -> str:
    s = f"{x:,.{n}f}"
    return s.replace(",", "_").replace(".", ",").replace("_", ".")


def _yuzde(x: float, n: int = 1) -> str:
    """İşaretli yüzde: -4,1 -> '-%4,1'; 4,1 -> '+%4,1'."""
    return ("-" if x < 0 else "+") + "%" + _f(abs(x), n)


def duyarlilik_md(d: pd.DataFrame, cfg: dict) -> list[str]:
    dis = float(cfg["turkis"]["bekar_calisan_yasama_maliyeti_tl"])
    esik = float(cfg["esik_oran"])
    L = ["## 6. Duyarlılık: varsayımlar değişirse net maaş ne kadar oynar?", ""]
    L.append("Her senaryo sepet hattını yeniden çalıştırır (`gecim81/duyarlilik.py`; çıktı `cikti/duyarlilik.csv`). Net, "
             "x1,05 dahil aylık tutardır. 'Ulusal ortanca' 81 ilin net maaşlarının ortancasıdır (nüfus ağırlıksız). "
             "Senaryolar hesaba girmez; yalnızca sonucun ne kadar oynayabileceğini gösterir. Son sütun, Ankara netinin "
             f"Türk-İş tutarına ({_f(dis, 2)} TL) oranıdır: bu oranın 1 ± {_f(esik, 2)} içine girip girmediğine bakılır.")
    L.append("")
    L.append("| Senaryo | Ankara net | Fark | Ulusal ortanca net | Fark | Ankara / Türk-İş |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for r in d.itertuples():
        fa = "" if r.kod == "taban" else f"{_f(r.ankara_fark_tl)} TL ({_yuzde(r.ankara_fark_pct)})"
        fu = "" if r.kod == "taban" else f"{_f(r.ulusal_fark_tl)} TL ({_yuzde(r.ulusal_fark_pct)})"
        L.append(f"| {r.aciklama} | {_f(r.ankara_net)} | {fa} | {_f(r.ulusal_ortanca_net)} | {fu} | "
                 f"{_f(r.ankara_net / dis, 3)} |")
    L.append("")
    en_yuksek = d.loc[d["ankara_net"].idxmax()]
    L.append(f"En yüksek Ankara neti ({en_yuksek['aciklama']}): {_f(en_yuksek['ankara_net'])} TL, Türk-İş oranı "
             f"{_f(en_yuksek['ankara_net'] / dis, 3)}; " +
             ("±%25 eşiğinin içine girer." if abs(en_yuksek["ankara_net"] / dis - 1) <= esik else
              "tek bir senaryo bile ±%25 eşiğine ulaştırmaz: Türk-İş farkı bu varsayımlardan biriyle kapanmıyor."))
    L.append("")
    L.append("Notlar: (1) Gıda senaryosunda göreli kalemler (giyim, ulaşım, sağlık, ...) gıda TL'sine çapalı olduğu için "
             "onlar da oynar; 'yalnız gıda kalemi' satırları yalnızca mutfak payını oynatır. (2) Gıda P25/P75 senaryosu "
             "30 kalemin hepsini aynı anda kendi çeyrek değerine çeker; uç bir durumdur. (3) Ulaşım oranı 0,383, "
             "config'teki 1. ve 2. %20 gelir dilimi ortalamasıdır (taban 0,494 = 2. %20, 2023-25).")
    L.append("")
    return L


def kira_modeli_md(d: pd.DataFrame) -> list[str]:
    """Satış fiyatı olmayan model-tahminli illerde kira modeli seçiminin net maaşa etkisi (duyarlilik.kira_modeli_etkisi)."""
    L = ["### 6.1 Kira modeli seçimi (satış fiyatı olmayan model-tahminli iller)", ""]
    if d is None or d.empty:
        return L + ["Bu senaryoda model tahminli il yok.", ""]
    mx = float(d["net_fark_tl"].abs().max())
    L.append("Seçim kuralı bu illerde AutoGluon AG2'yi seçti, ama AG2'nin B3'e (ridge) üstünlüğü il-dışarıda ortanca hatada "
             "yalnız 0,11 puandır (%9,77 / %9,88); p90'daki üstünlük 3 puandır (docs/KIRA_DENEYI.md bölüm 5). AG2 süre "
             "sınırlı olduğundan tam tekrarlanabilir değildir (iki ek tekrarda üstünlük korundu: ortancada 0,45 ve 0,57 puan; bölüm 5 tekrarlanabilirlik ölçümü). Aynı illerin kirası B3 ile de tahmin edilip sepet hattı "
             "yeniden çalıştırıldığında net şu kadar oynar (hesaba girmez; ham tablo `cikti/kira_modeli_etkisi.csv`):")
    L.append("")
    L.append("| İl | Seçilen model | Kira TL/m² (seçilen) | Kira TL/m² (B3) | Net (seçilen) | Net (B3) | Fark (B3 - seçilen) | "
             "Net %90 aralığı |")
    L.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for r in d.itertuples():
        L.append(f"| {r.il} | {r.secilen_model} | {_f(r.kira_m2_secilen, 1)} | {_f(r.kira_m2_b3, 1)} | {_f(r.net_secilen)} | "
                 f"{_f(r.net_b3)} | {_f(r.net_fark_tl)} TL | {_f(r.net_alt90)} - {_f(r.net_ust90)} |")
    L.append("")
    L.append(f"**Okuma:** model seçimi bu illerde neti en çok {_f(mx)} TL oynatır (yaklaşık ±{_f(round(mx, -2))} TL). Bu illerde tek bir "
             "net rakamı yerine `net_alt90` / `net_ust90` aralığı esas alınmalıdır; aralığın kendisi model seçiminden "
             "daha geniştir. Gözlenen 74 ilde bu belirsizlik yoktur (TCMB değeri aynen kullanılır).")
    L.append("")
    return L


def isinma_md() -> list[str]:
    """6.2 Isınma ölçeklemesinin etkisi (cikti/isinma_etkisi.csv ve isinma_aday_hatalari.csv varsa)."""
    etki_yolu, hata_yolu = CIKTI_DIZINI / "isinma_etkisi.csv", CIKTI_DIZINI / "isinma_aday_hatalari.csv"
    if not (etki_yolu.exists() and hata_yolu.exists()):
        return []
    e, h = pd.read_csv(etki_yolu), pd.read_csv(hata_yolu)
    L = ["### 6.2 Isınma ölçeklemesi (doğalgaz miktarı il HDD'sine bağlı)", ""]
    L.append("Doğalgaz miktarı her ilde 48,1 m3 yerine `taban + ısınma_ulusal x f(HDD_il)` ile hesaplanır; yöntem, aday hataları ve "
             "sınırlar `docs/ISINMA_YONTEMI.md` içindedir. Yalnızca doğalgaz kalemi ve ondan türeyen toplamlar değişir (kira ve gıda aynı). "
             "Önceki çıktı `cikti/isinma_oncesi_maas.csv`, il il fark `cikti/isinma_etkisi.csv`.")
    L.append("")
    L.append("| Aday | Birincil LOO MAPE (il, n=81) | İkincil LOO MAPE (bölge, n=7) |")
    L.append("|---|---:|---:|")
    for r in h.itertuples():
        L.append(f"| {r.aday} ({r.yontem}) | %{_f(r.birincil_loo_mape, 2)} | %{_f(r.ikincil_loo_mape_bolge, 2)} |")
    L.append("")
    L.append(f"Net maaş farkı (yeni - eski): ortalama {_f(e['net_fark'].mean(), 0)} TL, en çok artan {e.loc[e['net_fark'].idxmax(), 'il']} "
             f"(+{_f(e['net_fark'].max(), 0)} TL), en çok azalan {e.loc[e['net_fark'].idxmin(), 'il']} ({_f(e['net_fark'].min(), 0)} TL); "
             f"net sırası değişen il sayısı {int((e['sira_degisimi'] != 0).sum())}/81.")
    L.append("")
    return L


def kucuk_daire_md() -> list[str]:
    """6.3 Küçük daire kira primi: karar ve duyarlılık (cikti/kucuk_daire_karar.csv, kucuk_daire_duyarlilik.csv)."""
    kyol, dyol = CIKTI_DIZINI / "kucuk_daire_karar.csv", CIKTI_DIZINI / "kucuk_daire_duyarlilik.csv"
    if not (kyol.exists() and dyol.exists()):
        return []
    k, d = pd.read_csv(kyol), pd.read_csv(dyol)
    uygula = bool(k.loc[k["olcut"] == "prim_uygulanir", "deger"].iloc[0] in (True, "True"))
    L = ["### 6.3 Küçük daire kira primi (karar: " + ("UYGULANDI" if uygula else "UYGULANMADI, yalnızca duyarlılık") + ")", ""]
    L.append("Kira `50 m2 x TCMB birim kira` olarak hesaplanır; TCMB değeri tüm daire büyüklüklerinin ortancasıdır, küçük dairenin TL/m2 "
             "kirası daha yüksek olabilir. Kanıt, sonuçtan önce yazılan bir kurala göre değerlendirildi (`docs/KUCUK_DAIRE_KIRA.md`; "
             "karar tablosu `cikti/kucuk_daire_karar.csv`). Aşağıdaki senaryolar sepet hattını gerçekten yeniden çalıştırır; "
             "prim uygulanmadığı sürece hesaba GİRMEZ.")
    L.append("")
    L.append("| Senaryo | Ankara kira | Ankara net | Ankara net farkı | Ortanca net (81 il) | Ortanca net farkı |")
    L.append("|---|---:|---:|---:|---:|---:|")
    for r in d.itertuples():
        L.append(f"| {r.aciklama} | {_f(r.ankara_kira)} | {_f(r.ankara_net)} | {_f(r.ankara_net_fark_tl)} TL ({_yuzde(r.ankara_net_fark_pct)}) | "
                 f"{_f(r.ulusal_ortanca_net)} | {_f(r.ortanca_net_fark_tl)} TL ({_yuzde(r.ortanca_net_fark_pct)}) |")
    L.append("")
    return L


# ---------------------------------------------------------------------------------------------
# 7) Hane (eşikler docs/HANE_YONTEMI.md bölüm 8'de ölçümden ÖNCE yazıldı; gevşetilmez)
# ---------------------------------------------------------------------------------------------
HANE_YOLU = CIKTI_DIZINI / "hane_81_il.csv"
HANE_DUYARLILIK_YOLU = CIKTI_DIZINI / "hane_duyarlilik.csv"


def esdeger_olcek(yetiskin: int, cocuk: int, cfg: dict) -> float:
    """TÜİK eşdeğer fert ölçeği (OECD-değiştirilmiş): ilk yetişkin 1 + diğer yetişkin x 0,5 + çocuk x 0,3 (14 yaş altı)."""
    o = cfg["hane"]["tuik_esdeger"]["olcek"]
    return float(o["ilk_yetiskin"]) + float(o["diger_14_yas_ustu"]) * (yetiskin - 1) + float(o["cocuk_14_alti"]) * cocuk


def hane_oku(yol: Path | str | None = None) -> pd.DataFrame:
    yol = Path(yol or HANE_YOLU)
    if not yol.exists():
        raise FileNotFoundError(f"{yol} yok; önce python -m gecim81.hane çalıştırın")
    return pd.read_csv(yol)


def hane_karsilastirma(hane: pd.DataFrame, cfg: dict) -> dict:
    """Hane çıktısının dış ölçülerle karşılaştırması (HESABA GİRMEZ).

    C1: her hane tipi için net(hane)/net(y1c0) 81 il ortancasının eşdeğer ölçeğe oranı; band 1 +- esik_oran (9 tip).
    C2: Ankara net(y2c2)/net(y1c0), Türk-İş 4 kişi yoksulluk sınırı / bekâr çalışan maliyetine bölünür; band 1 +- esik_oran.
    C3: Ankara y2c2 neti / Türk-İş 4 kişi yoksulluk sınırı (seviye); band 1 +- esik_oran.
    C4: Ankara y2c2 gıdası / Türk-İş 4 kişi mutfak tutarı (yalnızca rapor).
    """
    esik = float(cfg["esik_oran"])
    t = cfg["turkis"]
    hid = cfg["hane"]["turkis_hane"]
    net = hane.pivot(index="plaka", columns="hane_tipi", values="net")
    tek = net["y1c0"]
    sat = hane.drop_duplicates("hane_tipi").set_index("hane_tipi")
    c1 = []
    for tip in [k for k in net.columns if k != "y1c0"]:
        y, c = int(sat.loc[tip, "yetiskin"]), int(sat.loc[tip, "cocuk"])
        olc = esdeger_olcek(y, c, cfg)
        oran_il = net[tip] / tek / olc
        ort = float((net[tip] / tek).median())
        c1.append({"hane_tipi": tip, "yetiskin": y, "cocuk": c, "olcek": olc, "ortanca_oran": ort, "oran_olcek": ort / olc,
                   "il_min": float(oran_il.min()), "il_max": float(oran_il.max()),
                   "bant_disi_il": int(((oran_il < 1 - esik) | (oran_il > 1 + esik)).sum()),
                   "esik_icinde": bool(abs(ort / olc - 1) <= esik)})
    ank = int(t["il_plaka"])
    dis_oran = float(t["dort_kisi_yoksulluk_siniri_tl"]) / float(t["bekar_calisan_yasama_maliyeti_tl"])
    ank_oran = float(net.loc[ank, hid] / net.loc[ank, "y1c0"])
    c2 = {"hane_tipi": hid, "bizim_oran": ank_oran, "dis_oran": dis_oran, "oran": ank_oran / dis_oran,
          "ortanca_il_oran": float((net[hid] / tek).median()) / dis_oran,
          "esik_icinde": bool(abs(ank_oran / dis_oran - 1) <= esik)}
    dis_seviye = float(t["dort_kisi_yoksulluk_siniri_tl"])
    c3 = {"hane_tipi": hid, "bizim_net": float(net.loc[ank, hid]), "dis": dis_seviye,
          "oran": float(net.loc[ank, hid]) / dis_seviye, "tek_kisi_oran": float(tek.loc[ank]) / float(t["bekar_calisan_yasama_maliyeti_tl"])}
    c3["esik_icinde"] = bool(abs(c3["oran"] - 1) <= esik)
    g = hane[(hane["plaka"] == ank) & (hane["hane_tipi"] == hid)].iloc[0]
    c4 = {"bizim_gida": float(g["gida"]), "dis": float(t["dort_kisi_gida_tl"]), "oran": float(g["gida"]) / float(t["dort_kisi_gida_tl"])}
    c4["esik_icinde"] = bool(abs(c4["oran"] - 1) <= esik)
    return {"esik": esik, "c1": c1, "c2": c2, "c3": c3, "c4": c4, "il": g["il"]}


def hane_md(h: dict, duy: pd.DataFrame | None, hane: pd.DataFrame | None = None) -> list[str]:
    """7. Hane bölümü: C1-C4 ve duyarlılık (cikti/hane_duyarlilik.csv varsa)."""
    esik = h["esik"]
    c2, c3, c4 = h["c2"], h["c3"], h["c4"]
    L = ["## 7. Hane (yetişkin 1 ya da 2, çocuk 0-4)", ""]
    L.append("Hane hesabı `docs/HANE_YONTEMI.md` yöntemidir; çıktı `cikti/hane_81_il.csv`. Aşağıdaki dış ölçüler HESABA GİRMEZ: "
             "TÜİK eşdeğer fert (OECD-değiştirilmiş) ölçeği ve Türk-İş tutarları yalnızca burada okunur; onlara yaklaşmak için hiçbir "
             f"ayar yapılmadı. Eşikler (±%{_f(esik * 100)}) ölçümden önce `docs/HANE_YONTEMI.md` bölüm 8'de yazıldı ve gevşetilmedi.")
    L.append("")
    L.append("### 7.1 C1: hane/tek oranı ve eşdeğer ölçek (81 il ortancası)")
    L.append("")
    L.append("Ölçek = 1 + 0,5 x (ikinci yetişkin) + 0,3 x çocuk. Oran = net(hane) / net(tek yetişkin), her il için, sonra 81 il ortancası. "
             f"Ölçüt: ortanca oran / ölçek 1 ± {_f(esik, 2)} içinde. 'Bant dışı il', aynı oranın il düzeyinde bandın dışına çıktığı il sayısıdır (rapor).")
    L.append("")
    L.append("| Hane | Ölçek | Ortanca oran | Oran / ölçek | Aralık (il) | Bant dışı il | Ölçüt |")
    L.append("|---|---:|---:|---:|---|---:|---|")
    for r in h["c1"]:
        L.append(f"| {r['hane_tipi']} | {_f(r['olcek'], 1)} | {_f(r['ortanca_oran'], 3)} | {_f(r['oran_olcek'], 3)} | "
                 f"{_f(r['il_min'], 3)}-{_f(r['il_max'], 3)} | {r['bant_disi_il']} | {'geçti' if r['esik_icinde'] else 'GEÇMEDİ'} |")
    L.append("")
    gec = sum(r["esik_icinde"] for r in h["c1"])
    o = {r["hane_tipi"]: r["ortanca_oran"] for r in h["c1"]}
    L.append(f"C1: {gec}/{len(h['c1'])} hane tipinde ölçüt sağlandı. Oran / ölçek {_f(min(r['oran_olcek'] for r in h['c1']), 3)} ile "
             f"{_f(max(r['oran_olcek'] for r in h['c1']), 3)} arasındadır; hepsi 1'in üstündedir, yani sepet eşdeğer ölçeğin varsaydığından biraz pahalı "
             f"hane verir. Ortanca olarak ikinci yetişkin ekleyince net x{_f(o['y2c0'], 3)} (ölçek x1,5), ilk çocuk ekleyince x{_f(o['y1c1'], 3)} "
             "(ölçek x1,3) olur. Bileşim (kira, gıda, enerji kalemleri) `cikti/hane_81_il.csv` içindedir; nedeni ayrıca ölçülmedi.")
    L.append("")
    L.append(f"### 7.2 C2-C4: Türk-İş (4 kişilik hane, {h['il']}; {c2['hane_tipi']})")
    L.append("")
    L.append("| Ölçü | Bizim | Dış | Oran | Ölçüt (±%" + _f(esik * 100) + ") |")
    L.append("|---|---:|---:|---:|---|")
    L.append(f"| C2: {c2['hane_tipi']} / y1c0 oranı, Türk-İş 4 kişi yoksulluk / bekâr çalışan maliyeti | {_f(c2['bizim_oran'], 3)} | "
             f"{_f(c2['dis_oran'], 3)} | {_f(c2['oran'], 3)} | {'geçti' if c2['esik_icinde'] else 'GEÇMEDİ'} |")
    L.append(f"| C3: {h['il']} {c3['hane_tipi']} neti / Türk-İş 4 kişi yoksulluk sınırı (seviye) | {_f(c3['bizim_net'])} | {_f(c3['dis'], 2)} | "
             f"{_f(c3['oran'], 3)} | {'geçti' if c3['esik_icinde'] else 'GEÇMEDİ'} |")
    L.append(f"| C4: {h['il']} {c3['hane_tipi']} gıdası / Türk-İş 4 kişi mutfak (yalnızca rapor) | {_f(c4['bizim_gida'])} | {_f(c4['dis'], 2)} | "
             f"{_f(c4['oran'], 3)} | rapor |")
    L.append("")
    L.append(f"C2, 81 il ortancasıyla {_f(c2['ortanca_il_oran'], 3)}. C3 seviye karşılaştırmasıdır ve tek kişi karşılaştırmasıyla aynı yönde "
             f"başarısız olması beklenir: tek kişi oranı {_f(c3['tek_kisi_oran'], 3)}, hane oranı {_f(c3['oran'], 3)}. "
             + ("C3 ölçütü sağlandı." if c3["esik_icinde"] else
                "C3 ölçütü SAĞLANMIYOR; sonuç dışarıdan doğrulanmadı sayılır (kalıcı işaret: `tests/test_hane.py::test_c3_seviye_turkis_dort_kisi` xfail strict). "
                "Eşik gevşetilmedi, model eşiğe yaklaşmak için ayarlanmadı. Kapsam farkı tek kişidekiyle aynıdır: lokanta, eğitim ve aidat yok."))
    L.append("")
    if duy is not None and not duy.empty:
        L.append("### 7.3 Hane varsayımlarının duyarlılığı (Ankara, hesaba girmez)")
        L.append("")
        L.append("Her satır sepet hattını gerçekten yeniden çalıştırır (`python -m gecim81.hane --duyarlilik`; ham tablo `cikti/hane_duyarlilik.csv`). "
                 "Fark, varsayılan hane modeline göredir. 'Eğitim' satırı yalnızca HBS ortalama oranıyla (hane gıdası x 0,0156 x PLI x 1,05) tahmindir; "
                 "çocuklu hanenin gerçek eğitim payı bunun çok üstünde olabilir, ölçülemedi.")
        L.append("")
        tipler = list(dict.fromkeys(duy["hane_tipi"]))
        L.append("| Senaryo | " + " | ".join(f"{t} fark" for t in tipler) + " |")
        L.append("|---|" + "---:|" * len(tipler))
        for kod in [k for k in dict.fromkeys(duy["kod"]) if k != "taban"]:
            d = duy[duy["kod"] == kod].set_index("hane_tipi")
            hucre = [f"{_f(d.loc[t, 'ankara_fark_tl'])} TL ({_yuzde(d.loc[t, 'ankara_fark_pct'])})" if t in d.index else "-" for t in tipler]
            L.append(f"| {d['aciklama'].iloc[0]} | " + " | ".join(hucre) + " |")
        tb = duy[duy["kod"] == "taban"].set_index("hane_tipi")
        L.append("| (taban) Ankara net | " + " | ".join(f"{_f(tb.loc[t, 'ankara_net'])} TL" if t in tb.index else "-" for t in tipler) + " |")
        L.append("")
    return L


def md_uret(maas: pd.DataFrame, sonuc: dict, cfg: dict) -> str:
    tk, bs, asg, sg = sonuc["turkis"], sonuc["bsgp"], sonuc["asgari"], sonuc["sgk"]
    kr = bs["korelasyon"]
    L = []
    a = L.append
    a("# Dış çıktılarla karşılaştırma")
    a("")
    a("Bu belge `python -m gecim81.karsilastir` ile üretilir (yeniden üretilebilir; elle düzenlemeyin). Karşılaştırılan dış "
      "değerlerin hiçbiri hesaba girmez; kaynakları `config/karsilastirma.yaml` ve `docs/ARASTIRMA.md` içindedir. "
      "Sayılar ham (yuvarlanmamış) değerlerden hesaplanır; sunumda tutarlar 10 TL'ye yuvarlıdır.")
    a("")
    a("Bu bir geçti/kaldı sınavı değildir: dış değerlerin her biri farklı bir şeyi ölçer (hane, kapsam, dönem). Amaç, "
      "farkın büyüklüğünü ve yönünü sayıyla görmek, sapmayı da nedeniyle açıklamaktır.")
    a("")
    # --- 1
    a("## 1. Türk-İş: bekâr çalışanın aylık yaşama maliyeti (Ankara, Kasım 2026)")
    a("")
    a(f"Kaynak: {cfg['turkis']['kaynak']}.")
    a("")
    a("| Ölçüt | Değer |")
    a("|---|---|")
    a(f"| Türk-İş bekâr çalışan aylık yaşama maliyeti | {_f(tk['dis'], 2)} TL |")
    a(f"| Bizim {tk['il']} net maaşı (x1,05 dahil) | {_f(tk['bizim_net'])} TL |")
    a(f"| Oran (bizim / Türk-İş) | {_f(tk['oran'], 3)} |")
    a(f"| Fark | {_f(tk['fark_tl'])} TL ({_f((tk['oran'] - 1) * 100, 1)}%) |")
    a(f"| Oran, beklenmedik gider payı öncesi ara toplamla | {_f(tk['oran_beklenmedik_oncesi'], 3)} |")
    a(f"| Eşik | ±%{_f(tk['esik'] * 100)} |")
    a(f"| Eşik içinde mi | {'EVET' if tk['esik_icinde'] else 'HAYIR (sonuç dışarıdan doğrulanmadı)'} |")
    a("")
    a("Bizim Ankara kalemleri (TL/ay, ham):")
    a("")
    a("| Kalem | Tutar | Ara toplam içindeki payı |")
    a("|---|---:|---:|")
    for k, ad in KALEM_ADLARI.items():
        v = tk["kalemler"][k]
        a(f"| {ad} | {_f(v)} | %{_f(v / tk['bizim_ara_toplam'] * 100, 1)} |")
    a("")
    a(f"Gıda karşılaştırması (kaba): Türk-İş 4 kişilik mutfak tutarı {_f(cfg['turkis']['dort_kisi_gida_tl'], 2)} TL, kişi "
      f"başına {_f(tk['gida_dis_kisi_basi'])} TL. Bizim tek kişilik gıdamız {_f(tk['gida_bizim'])} TL; oran "
      f"{_f(tk['gida_oran'], 3)}. (Türk-İş yaş ve cinsiyete göre ağırlık kullanır; basit bölme kabadır.)")
    a("")
    a(f"**Sonuç:** oran {_f(tk['oran'], 3)}; fark ±%{_f(tk['esik'] * 100)} eşiğinin " +
      ("içinde." if tk["esik_icinde"] else f"DIŞINDA ({'bizim değer düşük' if tk['oran'] < 1 else 'bizim değer yüksek'}). "
                                       "Önceden konan ölçüt sağlanmadığından Ankara sonucu **dışarıdan doğrulanmadı**; eşik gevşetilmedi "
                                       "(`tests/test_hesapla.py::test_turkis_esik_yuzde25_disaridan_dogrulanmadi`, xfail strict). Olası nedenler:"))
    a("")
    if not tk["esik_icinde"]:
        for n in turkis_aciklama(tk):
            a(f"- {n}")
        a("")
    # --- 2
    a("## 2. TÜİK BSGP genel fiyat düzeyi (26 İBBS-2 bölgesi)")
    a("")
    a("Bizim bölge net maaş endeksi: bölgedeki illerin net maaşlarının nüfus ağırlıklı ortalaması, Türkiye nüfus ağırlıklı "
      "ortalamasına bölünür (TR=100). Nüfus: kullanıcı göstergelerindeki 'Nüfus (yardımcı)'. BSGP: 2024 saha ölçümü "
      "'Genel' fiyat düzeyi endeksi (TR=100).")
    a("")
    a("**Bağımsızlık uyarısı:** Bu karşılaştırma kısmen bağımsız DEĞİLDİR. Kira dışı kalemlerin çoğu (gıda ve 7 göreli "
      "kalem) BSGP grup endeksleriyle ölçeklenir (config/sepet.yaml); yani kira dışı kısım BSGP'yi kendi içinde taşır. "
      "Bağımsız olan tek parça kiradır (TCMB, BSGP kullanılmaz). Bu yüzden korelasyon üç ayrı bileşenle verilir.")
    a("")
    a("| Bileşen | n | Spearman rho | p | Pearson r (log) | p |")
    a("|---|---:|---:|---:|---:|---:|")
    adlar = {"net": "Net maaş (tüm sepet x1,05)", "kira_disi": "Yalnız kira dışı kalemler",
             "yalniz_kira": "Yalnız kira bileşeni (BSGP Genel ile)",
             "yalniz_kira_konut_endeksi": "Yalnız kira bileşeni (BSGP Konut ile)",
             "bsgp_olcekli_kalemler": "Yalnız BSGP ile ölçeklenen kalemler (gıda + göreli; neredeyse döngüsel)"}
    for k, ad in adlar.items():
        c = kr[k]
        a(f"| {ad} | {c['n']} | {_f(c['spearman_rho'], 3)} | {c['spearman_p']:.2g} | {_f(c['pearson_r_log'], 3)} | {c['pearson_p']:.2g} |")
    a("")
    c = kr["net_ve_kira_endeksi"]
    a(f"Ek: net endeksi ile kira endeksi arasında Spearman rho {_f(c['spearman_rho'], 3)}, Pearson r (log) "
      f"{_f(c['pearson_r_log'], 3)} (kira, net maaş farkının ne kadarını taşıyor).")
    a("")
    a("Yorum: Bağımsız olan kira bileşeninin BSGP Genel ile uyumu, hesabın fiyat düzeyi sıralamasını dışarıdan "
      "doğrulayan asıl bilgidir. Net maaş ve kira dışı bileşenin yüksek korelasyonu kısmen tanım gereğidir; tek başına "
      "kanıt sayılmaz. BSGP 2025 değerleri yeni ölçüm değil, 2024 çalışmasının TÜFE ile ileri çekilmesidir; desen aynıdır.")
    a("")
    a("Bölge tablosu (endeksler TR=100):")
    a("")
    a("| İBBS-2 | Nüfus | Net endeksi | Kira endeksi | Kira dışı endeksi | BSGP Genel | BSGP Konut |")
    a("|---|---:|---:|---:|---:|---:|---:|")
    for r in bs["tablo"].itertuples():
        a(f"| {r.ibbs2} | {_f(r.nufus)} | {_f(r.net_endeksi, 1)} | {_f(r.kira_endeksi, 1)} | {_f(r.kira_disi_endeksi, 1)} | "
          f"{_f(r.bsgp_genel, 1)} | {_f(r.bsgp_konut, 1)} |")
    a("")
    # --- 3
    a("## 3. Net asgari ücret")
    a("")
    a(f"Net asgari ücret (2026, config/vergi_2026.yaml): {_f(asg['net_asgari'], 2)} TL. Hesaba girmez.")
    a("")
    a(f"- Gereken net maaşın asgari ücretin ÜSTÜNDE olduğu il sayısı: **{asg['ust_il_sayisi']} / {asg['il_sayisi']}**.")
    a(f"- Kira aralığının alt ucuyla {asg['ust_alt90']}, üst ucuyla {asg['ust_ust90']} il.")
    a(f"- Medyan il: asgari ücretin {_f(asg['medyan_oran'], 3)} katı.")
    a(f"- En düşük: {asg['min_il']} {_f(asg['min_net'])} TL; en yüksek: {asg['max_il']} {_f(asg['max_net'])} TL.")
    if asg["alt_iller"]:
        a(f"- Asgari ücretin altında ya da eşit kalan iller ({len(asg['alt_iller'])}): {', '.join(asg['alt_iller'])}.")
    a("")
    a("Yorum: Yaşamaya yetecek asgari net tutar asgari ücretin üstündeyse, tek başına asgari ücretle bu sepetin "
      "karşılanamadığı anlamına gelir; bu bir ürün sonucudur, hata göstergesi değildir. Yine de çok büyük ya da çok "
      "küçük oranlar sepet kapsamını (lokanta, eğitim, aidat dahil değil) gözden geçirmeyi gerektirir.")
    a("")
    # --- 4
    a(f"## 4. SGK {sg['yil']} özel sektör ortalama günlük kazanç x {sg['gun']}")
    a("")
    a(f"SGK Yıllığı {sg['yil']} Tablo 1.17: il bazında özel sektör prime esas ortalama günlük kazanç (brüt, TL) x "
      f"{sg['gun']} = aylık brüt. Bizim brüt aylık maaşla oranlanır (oran > 1: bizim hesapladığımız brüt, ildeki "
      "ortalama özel sektör kazancının üstünde).")
    a("")
    a("**Yıl farkı:** SGK değerleri 2025 yılı kazançlarıdır; bizim sepetimiz Kasım 2026 fiyatlarıyla, brüt maaşlar 2026 "
      "vergi-SGK kurallarıyla hesaplanır. 2025'ten 2026'ya nominal ücret artışı uygulanmamıştır; ham oran bu yüzden "
      "yukarı yanlıdır (2026 ortalama kazancı SGK'nın 2025 değerinden yüksek olacaktır). SGK değeri ayrıca prime esas "
      "kazanç tavanı ve taban yığılmasından etkilenir, medyan değil ortalamadır, işyeri iline göredir (ARASTIRMA.md).")
    a("")
    a("| Ölçüt | Değer |")
    a("|---|---:|")
    a(f"| İl sayısı | {sg['n']} |")
    a(f"| Oran medyanı | {_f(sg['oran_medyan'], 3)} |")
    a(f"| Oran en düşük / en yüksek | {_f(sg['oran_min'], 3)} / {_f(sg['oran_max'], 3)} |")
    a(f"| Oranın 1'i aştığı il sayısı | {sg['oran_ustu_1']} |")
    a(f"| Spearman rho (bizim brüt, SGK özel) | {_f(sg['spearman_rho'], 3)} (p {sg['spearman_p']:.2g}) |")
    a(f"| Pearson r (log) | {_f(sg['pearson_r_log'], 3)} (p {sg['pearson_p']:.2g}) |")
    a("")
    t = sg["tablo"].sort_values("oran", ascending=False)
    a("En büyük açıklar (bizim brüt SGK ortalamasından en çok yüksek olan 10 il):")
    a("")
    a("| İl | Bizim brüt | SGK özel x 30 | Oran | Özel sektör sigortalısı |")
    a("|---|---:|---:|---:|---:|")
    for r in t.head(10).itertuples():
        a(f"| {r.il} | {_f(r.bizim_brut)} | {_f(r.sgk_ozel_aylik)} | {_f(r.oran, 3)} | {_f(r.sigortali_ozel)} |")
    a("")
    a("En küçük oranlı 5 il (SGK ortalaması bizim brütümüze en yakın ya da üstünde):")
    a("")
    a("| İl | Bizim brüt | SGK özel x 30 | Oran | Özel sektör sigortalısı |")
    a("|---|---:|---:|---:|---:|")
    for r in t.tail(5).iloc[::-1].itertuples():
        a(f"| {r.il} | {_f(r.bizim_brut)} | {_f(r.sgk_ozel_aylik)} | {_f(r.oran, 3)} | {_f(r.sigortali_ozel)} |")
    a("")
    # --- 5
    a("## 5. TÜİK GYKA bölgesel yoksulluk sınırı (yalnızca bağlam)")
    a("")
    if sonuc["gyka_ham_dosya_var"]:
        a("Ham GYKA dosyası bulundu; ancak yöntem farkı nedeniyle karşılaştırma bu sürümde otomatik üretilmiyor "
          "(eşdeğer fert geliri ve medyanın %50'si; bizim sepetle aynı tanım değil).")
    else:
        a(f"Ham dosya (`data/ham/{cfg['gyka']['ham_dosya']}`) bu projede yok; TÜİK veri portalı bağlantısı "
          "(docs/ARASTIRMA.md) otomatik istekte HTTP 403 verdi. Bu yüzden sayısal karşılaştırma yapılmadı. "
          "Yöntem farkı: GYKA yoksulluk sınırı eşdeğer fert medyan gelirinin %50'sidir (göreli yoksulluk, gelir "
          "tabanlı, hane ölçeği düzeltmeli); bizim sayı ise tek kişinin normatif tüketim sepetinin maliyetidir "
          "(mutlak, fiyat tabanlı). İkisi aynı şeyi ölçmez; bölgesel sıralama dışında sayısal karşılaştırılmaz.")
    a("")
    # --- 6
    if sonuc.get("duyarlilik") is not None:
        L.extend(duyarlilik_md(sonuc["duyarlilik"], cfg))
    if sonuc.get("kira_modeli") is not None:
        L.extend(kira_modeli_md(sonuc["kira_modeli"]))
    L.extend(isinma_md())
    L.extend(kucuk_daire_md())
    if sonuc.get("hane") is not None:
        L.extend(hane_md(sonuc["hane"], sonuc.get("hane_duyarlilik")))
    a("## Yeniden üretme")
    a("")
    a("```")
    a("PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.hesapla")
    a("PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.hane --duyarlilik")
    a("PYTHONIOENCODING=utf-8 .venv/Scripts/python.exe -m gecim81.karsilastir")
    a("```")
    a("")
    return "\n".join(L)


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description="Dış çıktılarla karşılaştırma (docs/KARSILASTIRMA.md)")
    ap.add_argument("--maas", help="maas_81_il.csv yolu (varsayılan cikti/maas_81_il.csv)")
    ap.add_argument("--cikti", default=str(MD_YOLU), help="markdown çıktı yolu")
    a = ap.parse_args(argv)
    cfg = config_oku()
    maas = maas_oku(a.maas)
    sonuc = karsilastir(maas, cfg)
    if HANE_DUYARLILIK_YOLU.exists():
        sonuc["hane_duyarlilik"] = pd.read_csv(HANE_DUYARLILIK_YOLU)
    from . import duyarlilik as _duy
    sonuc["duyarlilik"] = _duy.senaryolar()
    _duy.yaz(sonuc["duyarlilik"])
    sonuc["kira_modeli"] = _duy.kira_modeli_etkisi()
    sonuc["kira_modeli"].to_csv(_duy.KIRA_MODELI_CSV, index=False, encoding="utf-8")
    Path(a.cikti).write_text(md_uret(maas, sonuc, cfg), encoding="utf-8")
    tk, kr = sonuc["turkis"], sonuc["bsgp"]["korelasyon"]
    print(f"Türk-İş oranı {tk['oran']:.3f} (eşik içinde: {tk['esik_icinde']})")
    for k in ("net", "kira_disi", "yalniz_kira"):
        print(f"BSGP {k}: rho {kr[k]['spearman_rho']:.3f}, r(log) {kr[k]['pearson_r_log']:.3f}")
    print(f"Asgari ücret üstü il: {sonuc['asgari']['ust_il_sayisi']}/81")
    if "hane" in sonuc:
        h = sonuc["hane"]
        print(f"Hane: C1 {sum(r['esik_icinde'] for r in h['c1'])}/{len(h['c1'])}; C2 {h['c2']['oran']:.3f} (eşik içinde: {h['c2']['esik_icinde']}); "
              f"C3 {h['c3']['oran']:.3f} (eşik içinde: {h['c3']['esik_icinde']}); C4 gıda {h['c4']['oran']:.3f}")
    print(f"SGK oran medyanı {sonuc['sgk']['oran_medyan']:.3f}, rho {sonuc['sgk']['spearman_rho']:.3f}")
    d = sonuc["duyarlilik"].set_index("kod")
    print("Duyarlılık (Ankara net fark %): " + ", ".join(f"{k} {v:+.1f}" for k, v in d["ankara_fark_pct"].items() if k != "taban"))
    print("yazıldı:", a.cikti)
    return 0


if __name__ == "__main__":
    sys.exit(main())
