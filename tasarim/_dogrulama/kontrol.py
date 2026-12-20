"""Geçim81 site tasarımı: ölçülebilir doğrulama (tekrar çalıştırılabilir).

Çalıştırma (proje kökünden):
    .venv/Scripts/python.exe tasarim/_dogrulama/kontrol.py          # bütün kontroller
    .venv/Scripts/python.exe tasarim/_dogrulama/kontrol.py --boz    # ölçülerin kötü örneği yakaladığını sına

Ölçülenler (her sayfa x 1440/390 px x açık/koyu tema):
  1. Veri sözleşmesi: tasarim/veri/gecim81.js (yoksa gecim81_ornek.js) alanları; 'y1c0' = cikti/maas_81_il.csv (yuvarlama dışında fark yok).
  2. Konsol hatası 0 (veri/gecim81.js henüz yoksa onun "dosya yok" iletisi ayrıca sayılır ve beklenen sayılır).
  3. Yatay taşma yok: document.scrollingElement.scrollWidth <= innerWidth ve kırpılmayan hiçbir öğe görünümün dışına taşmıyor.
  4. Metin kontrastı WCAG 2 AA: normal metin >= 4,5; büyük metin (>= 24 px ya da >= 18,66 px ve kalın) >= 3.
     Oran, measurable-verification becerisindeki color_metrics.contrast_ratio ile hesaplanır. Arka plan CSS katmanlarından
     birleştirilir; geçişli (gradient) ya da SVG üstündeki metinde metin gizlenip ekran görüntüsünden piksel okunur ve
     piksellerin 10. yüzdelik kontrastı alınır (temkinli).
  5. Dokunma hedefi (yalnızca 390 px): görünür etkileşimli öğeler >= 44 x 44 CSS px. Harita il yolları (.prov) WCAG 2.5.8
     'eşdeğer denetim' istisnasıyla sayılmaz: aynı seçim il arama kutusu, hızlı seçim düğmeleri ve Ctrl K listesiyle yapılır.
  6. Ankara tek yetişkin neti sayfada CSV'deki tutarla aynı görünür (anasayfa #famTotal ve #jobNet, harita #cdNet).
  7. Sayfa metninde ve kaynak dosyalarda yasak kelime yok: sektör, yazılım, deneyim (ve eski 'katsayı', 'yapay zek').
  8. Sayfada görünen her ₺ tutarı veriden gelir: veri dosyasındaki tam sayılar, aynı il içindeki iki tutarın farkı
     ya da net ile kalem toplamı farkı (beklenmedik pay). Başka tutar görünürse hata.
  9. Hane tipi verisi null ise sayfa 'Hane hesabı hazırlanıyor' gösterir.
Ekran görüntüleri: tasarim/_dogrulama/ekran/. Sonuç: tasarim/_dogrulama/sonuc.json.
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

BURA = Path(__file__).resolve().parent
TASARIM = BURA.parent
KOK = TASARIM.parent
EKRAN = BURA / "ekran"
BECERI = Path.home() / ".claude" / "skills" / "measurable-verification"
sys.path.insert(0, str(BECERI))
try:
    import color_metrics as cm  # noqa: E402
except ImportError:  # pragma: no cover
    sys.exit(f"color_metrics.py bulunamadı: {BECERI}")

from PIL import Image  # noqa: E402
from playwright.sync_api import sync_playwright  # noqa: E402

GENISLIKLER = [1440, 390]
TEMALAR = ["light", "dark"]
SAYFALAR = ["index.html", "harita.html"]
ESIK_NORMAL = 4.5
ESIK_BUYUK = 3.0
ESIK_DOKUNMA = 44
YASAK = ["sektör", "yazılım", "deneyim", "katsayı", "yapay zek"]
HAZIR = "Hane hesabı hazırlanıyor"


def tr_lower(s: str) -> str:
    return s.replace("I", "ı").replace("İ", "i").lower()


def tl(n: int) -> str:
    return "₺ " + f"{int(n):,}".replace(",", ".")


# ---------------------------------------------------------------- 1. veri sözleşmesi
def veri_oku() -> tuple[dict, str]:
    gercek = TASARIM / "veri" / "gecim81.js"
    yol = gercek if gercek.exists() else TASARIM / "veri" / "gecim81_ornek.js"
    metin = yol.read_text(encoding="utf-8").strip()
    on = "window.GECIM81 = "
    assert metin.startswith(on) and metin.endswith(";"), f"{yol.name}: 'window.GECIM81 = {{...}};' biçiminde değil"
    assert metin.count("\n") == 0, f"{yol.name}: tek satır değil"
    return json.loads(metin[len(on):-1]), yol.name


def sozlesme_kontrol(v: dict, ad: str) -> list[str]:
    h = []
    m = v.get("meta", {})
    for k in ["surum", "uretim_tarihi", "veri_donemi", "asgari_net", "asgari_brut", "ulusal_ortanca_tek_net",
              "hane_tipleri", "kalem_adlari", "kaynaklar", "sinirlar"]:
        if k not in m:
            h.append(f"meta.{k} yok")
    tipler = [t["id"] for t in m.get("hane_tipleri", [])]
    beklenen_tip = [f"y{y}c{c}" for y in (1, 2) for c in range(5)]
    if sorted(tipler) != sorted(beklenen_tip):
        h.append(f"hane_tipleri 10 tip değil: {tipler}")
    kalemler = ["kira", "gida", "enerji_su", "ulasim", "giyim", "ev_esyasi_bakim", "saglik", "iletisim",
                "sosyal_kultur", "kisisel_bakim_cesitli"]
    if list(m.get("kalem_adlari", {}).keys()) != kalemler:
        h.append(f"kalem_adlari anahtarları farklı: {list(m.get('kalem_adlari', {}).keys())}")
    for k in m.get("kaynaklar", []):
        if not k.get("ad") or not str(k.get("url", "")).startswith("http"):
            h.append(f"kaynak eksik: {k}")
    iller = v.get("iller", [])
    if len(iller) != 81:
        h.append(f"il sayısı {len(iller)} (81 bekleniyordu)")
    csvd = {int(r["plaka"]): r for r in csv.DictReader(open(KOK / "cikti" / "maas_81_il.csv", encoding="utf-8"))}
    eslesme = {"net": "net_aylik", "brut_tek_gelir": "brut_aylik", "isveren_maliyeti_tek": "isveren_maliyeti",
               "net_alt90": "net_alt90", "net_ust90": "net_ust90"}
    for il in iller:
        p = il.get("plaka", "")
        if not re.fullmatch(r"\d{2}", p):
            h.append(f"plaka iki haneli metin değil: {p!r}")
            continue
        for k in ["ad", "ibbs2", "bolge_adi", "kira_kaynagi", "endeks", "hane"]:
            if k not in il:
                h.append(f"{p}: {k} yok")
        if il.get("kira_kaynagi") not in ("TCMB", "model"):
            h.append(f"{p}: kira_kaynagi {il.get('kira_kaynagi')!r}")
        if sorted(il.get("hane", {}).keys()) != sorted(beklenen_tip):
            h.append(f"{p}: hane anahtarları eksik")
        for t, x in il.get("hane", {}).items():
            if x is None:
                if ad == "gecim81.js":
                    h.append(f"{p} {t}: asıl veride null")
                continue
            for k in ["net", "net_alt90", "net_ust90", "brut_tek_gelir", "brut_iki_gelir_kisi_basi",
                      "isveren_maliyeti_tek", "ev", "kalemler"]:
                if k not in x:
                    h.append(f"{p} {t}: {k} yok")
            if t.startswith("y1") and x.get("brut_iki_gelir_kisi_basi") is not None:
                h.append(f"{p} {t}: tek yetişkinde brut_iki_gelir_kisi_basi null olmalı")
            if list(x.get("kalemler", {}).keys()) != kalemler:
                h.append(f"{p} {t}: kalem anahtarları farklı")
            for k, val in list(x.get("kalemler", {}).items()) + [(k, x.get(k)) for k in eslesme]:
                if not isinstance(val, int):
                    h.append(f"{p} {t}: {k} tam sayı değil ({val!r})")
        y = il.get("hane", {}).get("y1c0")
        r = csvd.get(int(p)) if p.isdigit() else None
        if y is None or r is None:
            h.append(f"{p}: y1c0 ya da CSV satırı yok")
            continue
        for a, c in eslesme.items():
            if y[a] != round(float(r[c])):
                h.append(f"{p} y1c0.{a}={y[a]} CSV {c}={r[c]}")
        orta = m.get("ulusal_ortanca_tek_net")
        if orta and abs(il["endeks"] - round(float(r["net_aylik"]) / orta * 100, 1)) > 0.11:
            h.append(f"{p}: endeks {il['endeks']} tutarsız")
    return h


def izinli_tutarlar(v: dict) -> set[int]:
    meta = {v["meta"]["asgari_net"], v["meta"]["asgari_brut"], v["meta"]["ulusal_ortanca_tek_net"]}
    izin = set(meta)
    for il in v["iller"]:
        s = set(meta)
        for x in il["hane"].values():
            if not x:
                continue
            ks = [x[k] for k in ["net", "net_alt90", "net_ust90", "brut_tek_gelir", "isveren_maliyeti_tek"]
                  if isinstance(x.get(k), int)]
            if isinstance(x.get("brut_iki_gelir_kisi_basi"), int):
                ks.append(x["brut_iki_gelir_kisi_basi"])
            ks += list(x["kalemler"].values())
            s.update(ks)
            s.add(x["net"] - sum(x["kalemler"].values()))
            s.add(x["ev"]["m2"])
        izin |= s
        izin |= {abs(a - b) for a in s for b in s}
    return izin


def kaynak_yasak() -> list[str]:
    h = []
    dosyalar = [TASARIM / "index.html", TASARIM / "harita.html"] + [
        p for p in (TASARIM / "assets").glob("*.js") if p.name != "il_yollari.js"] + list((TASARIM / "veri").glob("*.js"))
    for d in dosyalar:
        t = tr_lower(d.read_text(encoding="utf-8"))
        for w in YASAK:
            if w in t:
                h.append(f"{d.relative_to(KOK)}: '{w}' geçiyor ({t.count(w)} kez)")
        # elle yazılmış tutar: '₺' ardından rakam, kaynak kodunda olmamalı
        if d.suffix in (".html", ".js") and d.parent.name != "veri":
            for mm in re.finditer(r"₺\s*\d", d.read_text(encoding="utf-8")):
                h.append(f"{d.relative_to(KOK)}: kaynakta elle yazılmış tutar: {mm.group(0)!r}")
    return h


# ---------------------------------------------------------------- tarayıcı ölçümleri
TOPLA_JS = r"""
() => {
  const cv = document.createElement('canvas'); cv.width = cv.height = 1;
  const cx = cv.getContext('2d', { willReadFrequently: true });
  const rgba = (c) => {
    const m = c.match(/^rgba?\(([\d.]+)[, ]+([\d.]+)[, ]+([\d.]+)(?:[,/ ]+([\d.]+%?))?\)$/);
    if (m) { let a = m[4] === undefined ? 1 : (m[4].endsWith('%') ? parseFloat(m[4]) / 100 : parseFloat(m[4])); return [+m[1], +m[2], +m[3], a]; }
    cx.clearRect(0, 0, 1, 1); cx.fillStyle = '#000'; cx.fillStyle = c; cx.fillRect(0, 0, 1, 1);
    const d = cx.getImageData(0, 0, 1, 1).data; return [d[0], d[1], d[2], d[3] / 255];
  };
  const over = (t, b) => [t[0] * t[3] + b[0] * (1 - t[3]), t[1] * t[3] + b[1] * (1 - t[3]), t[2] * t[3] + b[2] * (1 - t[3]), 1];
  const sel = (n) => n.tagName.toLowerCase() + (n.id ? '#' + n.id : '') + ([...(n.classList || [])].slice(0, 2).map(c => '.' + c).join(''));
  const gorunur = (n) => n.checkVisibility ? n.checkVisibility({ opacityProperty: true, visibilityProperty: true }) : !!n.getClientRects().length;
  const out = []; let i = 0;
  const els = [...document.querySelectorAll('body *')];
  for (const el of els) {
    if (['SCRIPT', 'STYLE', 'OPTION', 'TITLE'].includes(el.tagName)) continue;
    const isForm = ['INPUT', 'SELECT', 'TEXTAREA'].includes(el.tagName) && el.type !== 'range' && el.type !== 'hidden';
    const own = [...el.childNodes].some(c => c.nodeType === 3 && c.textContent.trim());
    if (!own && !(isForm && (el.value || el.tagName === 'SELECT'))) continue;
    if (el.closest('[disabled]') || el.disabled) continue;
    if (!gorunur(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    const cs = getComputedStyle(el);
    const isSvg = el instanceof SVGElement;
    let fg = rgba(isSvg ? cs.fill : cs.color);
    let op = 1; for (let n = el; n && n.nodeType === 1; n = n.parentElement) op *= parseFloat(getComputedStyle(n).opacity);
    fg[3] *= op;
    if (fg[3] < 0.02) continue;
    let piksel = isSvg, layers = [];
    if (!isSvg) {
      for (let n = el; n; n = n.parentElement) {
        const s = getComputedStyle(n);
        if (s.backgroundImage !== 'none') { piksel = true; break; }
        const c = rgba(s.backgroundColor);
        if (c[3] > 0) layers.push(c);
        if (c[3] >= 1) break;
      }
    }
    let bg = [255, 255, 255, 1];
    for (let k = layers.length - 1; k >= 0; k--) bg = over(layers[k], bg);
    el.setAttribute('data-olc', String(i));
    out.push({ i, sel: sel(el), text: (isForm ? (el.value || el.options?.[el.selectedIndex]?.text || '') : el.textContent).trim().slice(0, 50),
      fg, bg: piksel ? null : bg, piksel, size: parseFloat(cs.fontSize), weight: parseInt(cs.fontWeight) || 400,
      rect: [r.left + scrollX, r.top + scrollY, r.width, r.height] });
    i++;
  }
  return out;
}
"""

DOKUNMA_JS = r"""
() => {
  const gorunur = (n) => n.checkVisibility ? n.checkVisibility({ opacityProperty: true, visibilityProperty: true }) : !!n.getClientRects().length;
  const sel = (n) => n.tagName.toLowerCase() + (n.id ? '#' + n.id : '') + ([...(n.classList || [])].slice(0, 2).map(c => '.' + c).join(''));
  const q = 'a[href], button, input:not([type=hidden]), select, textarea, [role=button], [tabindex]:not([tabindex="-1"])';
  const out = [];
  for (const el of document.querySelectorAll(q)) {
    if (el.classList.contains('prov')) continue;
    if (el.disabled || !gorunur(el)) continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1 || r.height < 1) continue;
    out.push({ sel: sel(el), text: (el.textContent || el.getAttribute('aria-label') || '').trim().slice(0, 40), w: r.width, h: r.height });
  }
  return out;
}
"""

TASMA_JS = r"""
() => {
  const vw = innerWidth;
  const sw = document.scrollingElement.scrollWidth;
  const gorunur = (n) => n.checkVisibility ? n.checkVisibility({ opacityProperty: true, visibilityProperty: true }) : !!n.getClientRects().length;
  const sel = (n) => n.tagName.toLowerCase() + (n.id ? '#' + n.id : '') + ([...(n.classList || [])].slice(0, 2).map(c => '.' + c).join(''));
  const kirpik = (el) => {
    for (let n = el.parentElement; n && n !== document.body && n !== document.documentElement; n = n.parentElement) {
      const s = getComputedStyle(n);
      if (s.overflowX !== 'visible' || s.overflow === 'hidden' || s.overflow === 'clip') return true;
    }
    return false;
  };
  const tas = [];
  for (const el of document.querySelectorAll('body *')) {
    if (!gorunur(el)) continue;
    const s = getComputedStyle(el);
    if (s.position === 'fixed') continue;
    const r = el.getBoundingClientRect();
    if (r.width < 1) continue;
    if ((r.right > vw + 1 || r.left < -1) && !kirpik(el)) tas.push({ sel: sel(el), left: Math.round(r.left), right: Math.round(r.right) });
  }
  return { vw, sw, tas: tas.slice(0, 15), n: tas.length };
}
"""


def buyuk(o) -> bool:
    return o["size"] >= 24 or (o["size"] >= 18.66 and o["weight"] >= 700)


def renk01(c):
    return (c[0] / 255, c[1] / 255, c[2] / 255)


def harman(fg, bg):
    a = fg[3]
    return tuple(fg[k] * a + bg[k] * (1 - a) for k in range(3))


def kontrast_olc(page, kayitlar, w) -> list[dict]:
    """CSS ile çözülemeyen arka planda (geçiş, SVG): sayfadaki BÜTÜN metin gizlenip tek tam sayfa görüntüsü alınır;
    her metnin kutusundaki piksellere karşı kontrast hesaplanır, 10. yüzdelik alınır (komşu satırın harfleri de gizli olduğu için
    ölçüme karışmaz)."""
    tam = None
    if any(o["piksel"] for o in kayitlar):
        page.evaluate("document.documentElement.classList.add('__olc_hepsi')")
        tam = Image.open(io.BytesIO(page.screenshot(full_page=True, animations="disabled"))).convert("RGB")
        page.evaluate("document.documentElement.classList.remove('__olc_hepsi')")
    sonuc = []
    for o in kayitlar:
        if not o["piksel"]:
            fg = harman(o["fg"], o["bg"])
            oran = cm.contrast_ratio(renk01(fg), renk01(o["bg"]))
        else:
            x, y, ww, hh = o["rect"]
            x0, x1 = max(0, x), min(w, x + ww)
            y0, y1 = max(0, y), min(tam.height, y + hh)
            if x1 - x0 < 1 or y1 - y0 < 1:
                continue  # görünüm dışında (kayan şerit kopyası); aynı öğe görünür kopyada ölçülür
            img = tam.crop((int(x0), int(y0), max(int(x0) + 1, int(x1)), max(int(y0) + 1, int(y1))))
            img.thumbnail((60, 60))
            px = list(img.get_flattened_data()) if hasattr(img, "get_flattened_data") else list(img.getdata())
            oranlar = sorted(cm.contrast_ratio(renk01(harman(o["fg"], p + (1,))), renk01(p)) for p in px)
            oran = oranlar[int(len(oranlar) * 0.10)]
        esik = ESIK_BUYUK if buyuk(o) else ESIK_NORMAL
        sonuc.append({"sel": o["sel"], "text": o["text"], "oran": round(oran, 2), "esik": esik,
                      "yontem": "piksel" if o["piksel"] else "css"})
    return sonuc


GIZLE_CSS = ("html.__olc_hepsi *, html.__olc_hepsi *::before, html.__olc_hepsi *::after { color: transparent !important;"
             " -webkit-text-fill-color: transparent !important; text-shadow: none !important; caret-color: transparent !important; }"
             " html.__olc_hepsi text { fill-opacity: 0 !important; stroke-opacity: 0 !important; }")


def sayfa_ac(b, sayfa, w, tema, boz=None):
    ctx = b.new_context(viewport={"width": w, "height": 900}, reduced_motion="reduce",
                        color_scheme="dark" if tema == "dark" else "light", device_scale_factor=1)
    ctx.add_init_script(f"try{{localStorage.setItem('gecim81-theme','{tema}')}}catch(e){{}}")
    page = ctx.new_page()
    hatalar = []
    page.on("console", lambda m: m.type == "error" and hatalar.append((m.text, m.location.get("url", ""))))
    page.on("pageerror", lambda e: hatalar.append((f"pageerror: {e}", "")))
    page.goto((TASARIM / sayfa).as_uri())
    page.wait_for_function("document.documentElement.dataset.hazir === '1'", timeout=15000)
    try:
        page.evaluate("document.fonts.ready.then(() => 1)")
    except Exception:
        pass
    page.add_style_tag(content=GIZLE_CSS)
    page.evaluate("document.querySelectorAll('.reveal').forEach(e => e.classList.add('in'))")
    if boz:
        page.evaluate(boz)
    page.wait_for_timeout(250)
    return ctx, page, hatalar


def tutar_kontrol(metin: str, izin: set[int]) -> list[str]:
    bulunan = set()
    for mm in re.finditer(r"₺\s*([\d.]+)|(?<![\d.,])(\d{1,3}(?:\.\d{3})+)(?![\d,])", metin):
        s = (mm.group(1) or mm.group(2)).strip(".")
        if s:
            bulunan.add(int(s.replace(".", "")))
    return [f"veride karşılığı olmayan tutar: {n}" for n in sorted(bulunan - izin)]


def calistir(boz: bool = False) -> int:
    v, veri_ad = veri_oku()
    sonuc = {"veri_dosyasi": veri_ad, "sozlesme": sozlesme_kontrol(v, veri_ad), "kaynak": kaynak_yasak(), "gorunum": []}
    izin = izinli_tutarlar(v)
    ank = next(i for i in v["iller"] if i["plaka"] == "06")
    ank_net = tl(ank["hane"]["y1c0"]["net"])
    gercek_yok = not (TASARIM / "veri" / "gecim81.js").exists()
    EKRAN.mkdir(exist_ok=True)
    toplam_hata = len(sonuc["sozlesme"]) + len(sonuc["kaynak"])

    boz_js = None
    if boz:
        # Bilerek bozulan örnekler: soluk metin, yasak kelime, taşan öğe, küçük düğme, veride olmayan tutar
        boz_js = """() => {
          document.querySelector('#famLbl').style.setProperty('color', '#9AA3AD', 'important');
          const d = document.createElement('div'); d.textContent = 'Sektör maaşı ₺ 12.345';
          d.style.cssText = 'width:900px;background:#fff;color:#000'; document.querySelector('main').prepend(d);
          const b = document.createElement('button'); b.textContent = 'x'; b.style.cssText = 'width:30px;height:30px';
          document.querySelector('main').prepend(b);
        }"""
    plan = [("index.html", 390, "light")] if boz else [(s, w, t) for s in SAYFALAR for w in GENISLIKLER for t in TEMALAR]

    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for sayfa, w, tema in plan:
            ctx, page, hatalar = sayfa_ac(b, sayfa, w, tema, boz_js)
            k = {"sayfa": sayfa, "genislik": w, "tema": tema}
            beklenen = [h for h in hatalar if gercek_yok and h[1].endswith("veri/gecim81.js")]
            k["konsol_hata"] = [f"{t} {u}" for t, u in hatalar if (t, u) not in beklenen]
            k["konsol_beklenen_veri_yok"] = len(beklenen)
            ts = page.evaluate(TASMA_JS)
            k["tasma"] = ts
            k["tasma_hata"] = (ts["sw"] > ts["vw"]) or ts["n"] > 0
            kayit = page.evaluate(TOPLA_JS)
            kon = kontrast_olc(page, kayit, w)
            k["kontrast_sayisi"] = len(kon)
            k["kontrast_en_dusuk"] = min((c["oran"] for c in kon), default=None)
            k["kontrast_hata"] = [c for c in kon if c["oran"] < c["esik"]]
            if w <= 400:
                dk = page.evaluate(DOKUNMA_JS)
                k["dokunma_sayisi"] = len(dk)
                k["dokunma_hata"] = [d for d in dk if d["w"] < ESIK_DOKUNMA - 0.01 or d["h"] < ESIK_DOKUNMA - 0.01]
            else:
                k["dokunma_hata"] = []
            metin = page.evaluate("document.body.innerText")
            k["yasak_kelime"] = [wd for wd in YASAK if wd in tr_lower(metin)]
            k["tutar_hata"] = tutar_kontrol(metin, izin)
            # Ankara tek yetişkin neti
            ank_h = []
            if not boz:
                if sayfa == "index.html":
                    page.select_option("#famCity", "06")
                    page.select_option("#jobCity", "06")
                    page.select_option("#jobHane", "y1c0")
                    for s in ["#famTotal", "#jobNet"]:
                        got = page.inner_text(s).strip()
                        if got != ank_net:
                            ank_h.append(f"{s}='{got}' beklenen '{ank_net}'")
                    # null hane tipi
                    page.click("#adultGroup [data-adults='2']")
                    page.wait_for_timeout(100)
                    got = page.inner_text("#famTotal").strip()
                    bos = ank["hane"]["y2c0"] is None
                    if bos and got != HAZIR:
                        ank_h.append(f"y2c0 null iken #famTotal='{got}'")
                    if not bos and got != tl(ank["hane"]["y2c0"]["net"]):
                        ank_h.append(f"y2c0 #famTotal='{got}'")
                    k["null_ekran_metni"] = got
                    page.click("#adultGroup [data-adults='1']")
                else:
                    page.evaluate("window.scrollTo(0,0)")
                    got = page.inner_text("#cdNet").strip()
                    if got != ank_net:
                        ank_h.append(f"#cdNet='{got}' beklenen '{ank_net}'")
                    page.click("#mapHane [data-tip='y2c1']")
                    page.wait_for_timeout(100)
                    lg = page.inner_text("#mapLegend")
                    hepsi_bos = all(i["hane"]["y2c1"] is None for i in v["iller"])
                    if hepsi_bos and HAZIR not in lg:
                        ank_h.append(f"y2c1 null iken lejant: {lg!r}")
                    k["null_ekran_metni"] = lg.strip()
                    page.click("#mapHane [data-tip='y1c0']")
                page.wait_for_timeout(100)
                page.evaluate("window.scrollTo(0,0)")
                page.screenshot(path=str(EKRAN / f"{sayfa.split('.')[0]}_{w}_{tema}.png"), full_page=True,
                                animations="disabled")
            k["ankara_hata"] = ank_h
            n = (len(k["konsol_hata"]) + int(k["tasma_hata"]) + len(k["kontrast_hata"]) + len(k["dokunma_hata"])
                 + len(k["yasak_kelime"]) + len(k["tutar_hata"]) + len(ank_h))
            k["hata"] = n
            toplam_hata += n
            sonuc["gorunum"].append(k)
            ctx.close()
        b.close()

    # ---- rapor
    print(f"Veri: {veri_ad} · sözleşme hatası {len(sonuc['sozlesme'])} · kaynak hatası {len(sonuc['kaynak'])}")
    for h in sonuc["sozlesme"][:10] + sonuc["kaynak"][:10]:
        print("  -", h)
    for k in sonuc["gorunum"]:
        print(f"{k['sayfa']:12} {k['genislik']:4} {k['tema']:5} | konsol {len(k['konsol_hata'])}"
              f" (beklenen veri-yok {k['konsol_beklenen_veri_yok']}) | scrollWidth {k['tasma']['sw']}/{k['tasma']['vw']}"
              f" taşan {k['tasma']['n']} | kontrast {k['kontrast_sayisi']} metin, en düşük {k['kontrast_en_dusuk']},"
              f" eşik altı {len(k['kontrast_hata'])} | dokunma eşik altı {len(k['dokunma_hata'])}"
              f"{' / ' + str(k.get('dokunma_sayisi')) if 'dokunma_sayisi' in k else ''}"
              f" | yasak {len(k['yasak_kelime'])} | tutar {len(k['tutar_hata'])} | Ankara {len(k['ankara_hata'])}")
        for c in k["kontrast_hata"][:8]:
            print(f"    kontrast {c['oran']} < {c['esik']} [{c['yontem']}] {c['sel']} '{c['text']}'")
        for d in k["dokunma_hata"][:8]:
            print(f"    dokunma {d['w']:.0f}x{d['h']:.0f} {d['sel']} '{d['text']}'")
        for x in k["konsol_hata"][:5] + k["tasma"]["tas"][:5] + k["tutar_hata"][:5] + k["ankara_hata"] + k["yasak_kelime"]:
            print("    ", x)
    (BURA / ("sonuc_boz.json" if boz else "sonuc.json")).write_text(
        json.dumps(sonuc, ensure_ascii=False, indent=1), encoding="utf-8")
    print("TOPLAM HATA:", toplam_hata)
    return toplam_hata


def metrik_oz_sinama() -> None:
    """Kontrast ölçüsünün kendisi: bilinen kötü çift düşer, iyi çift geçer."""
    kotu = cm.contrast_ratio(cm.parse("#777777"), cm.parse("#FFFFFF"))   # 4,48
    iyi = cm.contrast_ratio(cm.parse("#595959"), cm.parse("#FFFFFF"))    # 7,0
    assert kotu < ESIK_NORMAL <= iyi, (kotu, iyi)
    print(f"Ölçü öz-sınama: #777 / #fff = {kotu:.2f} (düşer), #595959 / #fff = {iyi:.2f} (geçer)")


if __name__ == "__main__":
    metrik_oz_sinama()
    if "--boz" in sys.argv:
        n = calistir(boz=True)
        g = json.loads((BURA / "sonuc_boz.json").read_text(encoding="utf-8"))["gorunum"][0]
        yakalanan = {"kontrast": len(g["kontrast_hata"]) > 0, "yasak": len(g["yasak_kelime"]) > 0,
                     "tasma": g["tasma_hata"], "dokunma": len(g["dokunma_hata"]) > 0, "tutar": len(g["tutar_hata"]) > 0}
        print("Bozma sınaması (her biri True olmalı):", yakalanan)
        sys.exit(0 if all(yakalanan.values()) else 1)
    sys.exit(1 if calistir() else 0)
