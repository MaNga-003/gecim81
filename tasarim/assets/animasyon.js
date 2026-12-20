/* Geçim81 animasyon katmanı (anime.js 5.1.0, global `anime`).
 *
 * Sayfa yapısından bağımsızdır: HTML'e yalnızca data- öznitelikleriyle bağlanır.
 *   data-anim="giris"            görünür olunca kayarak/solarak girer (IntersectionObserver)
 *   data-anim-sira               kapsayıcıya konur: içindeki data-anim="giris" öğeleri sırayla (stagger) girer
 *   data-sayac="41250"           sayarak artar; son metin TAM olarak biçimli hedef ("41.250 TL")
 *     data-sayac-sonek=" TL"     son ek (varsayılan " TL"; "" verilirse son ek yok)
 *     data-sayac-ondalik="0"     ondalık basamak (varsayılan 0)
 *   data-cubuk="0.62"            0–1 oranında yatay çubuk (scaleX); öznitelik değişince yeniden canlanır
 *   data-anim-bas                düğme/çip basma geri bildirimi
 *   data-anim-segment            sekme/segment kapsayıcısı; seçili düğmenin altına kayan gösterge
 *   data-anim-kart               kart hover (yükselme + gölge, yalnızca transform/opacity)
 *
 * Genel API: window.GECIM81Anim
 *   baslat(kok)                  kok içini tarar (varsayılan document); tekrar çağrılabilir
 *   sayacGuncelle(el, deger)     eski değerden yeni değere sayar
 *   cubukGuncelle(el, oran)      çubuğu yeni orana götürür
 *   haritaBoya(yollar, renkFn, secenek)  illeri sırayla renklendirir; secenek.yon: "bati-dogu" | "merkez"
 *   panelGecis(eski, yeni)       sekme paneli geçişi
 *   hareket(acik?)               hareketi aç/kapat; argümansız çağrılırsa durumu döndürür
 *   durdur()                     bütün animasyonları son hâline getirir, gizli öğeleri gösterir
 *
 * Kurallar: yalnızca transform ve opacity canlanır (layout tetikleyen özellik yok).
 * prefers-reduced-motion: reduce ya da hareket(false) ise her şey anında son hâlindedir.
 * Sayaç metni animasyon bitince birebir hedeftir; animasyon başlamadan önce sayfanın yazdığı metne dokunulmaz.
 */
(function () {
  "use strict";

  var A = window.anime;
  var html = document.documentElement;
  var DEPO = "gecim81-hareket";
  var SURE = { giris: 700, sayac: 1100, cubuk: 800, harita: 1100, panel: 320 };
  var KOLAY = "outQuint";

  var mq = window.matchMedia ? window.matchMedia("(prefers-reduced-motion: reduce)") : null;
  var tercih = null; // kullanıcının açık tercihi: true / false / null (sistemi izle)
  try {
    var t = localStorage.getItem(DEPO);
    if (t === "acik") tercih = true; else if (t === "kapali") tercih = false;
  } catch (e) { }

  function hareketVar() {
    if (!A) return false;
    if (tercih !== null) return tercih;
    return !(mq && mq.matches);
  }

  // Gizli başlangıç hâli yalnızca hareket varsa ve JS çalışıyorsa uygulanır (betik <head>'de olursa ilk karede).
  function sinifGuncelle() {
    html.classList.toggle("g81a-hazir", hareketVar() && "IntersectionObserver" in window);
    html.classList.toggle("g81a-hareketsiz", !hareketVar());
  }
  sinifGuncelle();

  var calisan = []; // çalışan anime örnekleri
  var gozlem = null; // IntersectionObserver
  var degisim = null; // MutationObserver
  var taranan = new WeakSet();
  var kokler = [];

  function izle(an) {
    calisan.push(an);
    var temizle = function () { var i = calisan.indexOf(an); if (i >= 0) calisan.splice(i, 1); };
    if (an && an.then) an.then(temizle);
    return an;
  }

  function hepsiniBitir() {
    calisan.slice().forEach(function (an) { try { an.complete(); } catch (e) { } });
    calisan.length = 0;
  }

  /* ---------------- biçim ---------------- */
  function sayacAyar(el) {
    var sonek = el.hasAttribute("data-sayac-sonek") ? el.getAttribute("data-sayac-sonek") : " TL";
    var ond = parseInt(el.getAttribute("data-sayac-ondalik") || "0", 10) || 0;
    return { sonek: sonek, ond: ond };
  }
  function bicim(n, ayar) {
    return Number(n).toLocaleString("tr-TR", { minimumFractionDigits: ayar.ond, maximumFractionDigits: ayar.ond }) + ayar.sonek;
  }
  function sayiOku(s) {
    if (s == null) return NaN;
    s = String(s).trim();
    if (s === "") return NaN;
    if (/^-?\d+(\.\d+)?$/.test(s)) return parseFloat(s); // makine biçimi: 41250 ya da 41250.5
    s = s.replace(/[^\d,\-]/g, "").replace(",", "."); // tr-TR biçimi: 41.250,5 TL
    return parseFloat(s);
  }
  function hedefOku(el) {
    var v = sayiOku(el.getAttribute("data-sayac"));
    if (isNaN(v)) v = sayiOku(el.textContent);
    return v;
  }

  /* ---------------- sayaç ---------------- */
  function sayacYaz(el, v, ayar) { el.textContent = bicim(v, ayar); }

  function genislikSabitle(el, sonMetin) {
    // Sayarken kutu genişliği değişip komşuları kaydırmasın (layout shift ≈ 0).
    var eski = el.textContent;
    el.style.minWidth = "";
    el.textContent = sonMetin;
    var w = el.getBoundingClientRect().width;
    el.style.minWidth = Math.ceil(w) + "px";
    el.textContent = eski;
  }

  function sayacOynat(el, bas, son) {
    var ayar = sayacAyar(el);
    if (el._g81Sayac) { try { el._g81Sayac.pause(); } catch (e) { } el._g81Sayac = null; }
    el._g81Hedef = son;
    var sonMetin = bicim(son, ayar);
    if (!hareketVar() || bas === son || isNaN(bas)) {
      el.textContent = sonMetin;
      el._g81Deger = son;
      return;
    }
    genislikSabitle(el, sonMetin);
    var kat = Math.pow(10, ayar.ond);
    var o = { v: bas };
    el._g81Deger = bas;
    sayacYaz(el, bas, ayar);
    el._g81Sayac = izle(A.animate(o, {
      v: son,
      duration: SURE.sayac,
      ease: "outExpo",
      onUpdate: function () {
        var v = Math.round(o.v * kat) / kat;
        el._g81Deger = v;
        sayacYaz(el, v, ayar);
      },
      onComplete: function () {
        el.textContent = sonMetin; // birebir hedef
        el._g81Deger = son;
        el._g81Sayac = null;
      }
    }));
  }

  function sayacGuncelle(el, deger) {
    if (!el) return;
    var son = typeof deger === "number" ? deger : sayiOku(deger);
    if (isNaN(son)) return;
    var bas = typeof el._g81Deger === "number" ? el._g81Deger : hedefOku(el);
    el._g81YaziyorAz = true;
    el.setAttribute("data-sayac", String(son));
    el._g81YaziyorAz = false;
    el._g81Basladi = true;
    sayacOynat(el, bas, son);
  }

  function sayacIlk(el) {
    if (el._g81Basladi) return;
    el._g81Basladi = true;
    var son = hedefOku(el);
    if (isNaN(son)) return;
    sayacOynat(el, 0, son);
  }

  /* ---------------- çubuk ---------------- */
  function oranOku(el) {
    var v = sayiOku(el.getAttribute("data-cubuk"));
    if (isNaN(v)) return 0;
    return Math.max(0, Math.min(1, v));
  }

  function cubukYaz(el, s) { el.style.transform = "scaleX(" + s + ")"; }

  function cubukGuncelle(el, oran) {
    if (!el) return;
    var son = typeof oran === "number" ? Math.max(0, Math.min(1, oran)) : oranOku(el);
    if (typeof oran === "number") {
      el._g81YaziyorAz = true;
      el.setAttribute("data-cubuk", String(son));
      el._g81YaziyorAz = false;
    }
    var bas = typeof el._g81Oran === "number" ? el._g81Oran : 0;
    el._g81Basladi = true;
    if (el._g81Cubuk) { try { el._g81Cubuk.pause(); } catch (e) { } el._g81Cubuk = null; }
    el._g81Oran = son;
    if (!hareketVar() || bas === son) { cubukYaz(el, son); return; }
    cubukYaz(el, bas);
    el._g81Cubuk = izle(A.animate(el, {
      scaleX: [bas, son],
      duration: SURE.cubuk,
      ease: KOLAY,
      delay: el._g81Gecikme || 0,
      onComplete: function () { cubukYaz(el, son); el._g81Cubuk = null; }
    }));
    el._g81Gecikme = 0;
  }

  /* ---------------- giriş ---------------- */
  function girisBitir(el) {
    el.classList.add("g81a-gorundu");
    el.style.opacity = "";
    el.style.transform = "";
  }

  function girisOynat(liste) {
    if (!liste.length) return;
    if (!hareketVar()) { liste.forEach(girisBitir); return; }
    liste.forEach(function (el) {
      el.classList.add("g81a-gorundu");
      el.style.opacity = "0";
      el.style.transform = "translateY(18px)";
    });
    izle(A.animate(liste, {
      opacity: [0, 1],
      translateY: [18, 0],
      duration: SURE.giris,
      ease: KOLAY,
      delay: A.stagger(70),
      onComplete: function () { liste.forEach(girisBitir); }
    }));
  }

  // Aynı karede görünür olan öğeleri sıra grubuna göre toplayıp tek staggered animasyonla oynat.
  var bekleyen = [];
  var bekleyenRaf = 0;
  function gorunurOldu(el) {
    bekleyen.push(el);
    if (!bekleyenRaf) bekleyenRaf = requestAnimationFrame(function () {
      bekleyenRaf = 0;
      var liste = bekleyen.splice(0);
      var gruplar = new Map();
      liste.forEach(function (e) {
        var g = e.closest("[data-anim-sira]") || e;
        if (!gruplar.has(g)) gruplar.set(g, []);
        gruplar.get(g).push(e);
      });
      gruplar.forEach(function (ogeler) {
        var giris = [];
        ogeler.forEach(function (e) {
          if (e.matches('[data-anim="giris"]')) giris.push(e);
          if (e.hasAttribute("data-sayac")) sayacIlk(e);
          if (e.hasAttribute("data-cubuk") && !e._g81Basladi) cubukGuncelle(e);
        });
        // belge sırasına göre diz
        giris.sort(function (a, b) { return a.compareDocumentPosition(b) & 4 ? -1 : 1; });
        girisOynat(giris);
      });
    });
  }

  function gozlemci() {
    if (gozlem || !("IntersectionObserver" in window)) return gozlem;
    gozlem = new IntersectionObserver(function (kayitlar) {
      kayitlar.forEach(function (k) {
        if (!k.isIntersecting) return;
        gozlem.unobserve(k.target);
        gorunurOldu(k.target);
      });
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.01 });
    return gozlem;
  }

  /* ---------------- segment ---------------- */
  function seciliDugme(kap) {
    return kap.querySelector('[aria-selected="true"],[aria-pressed="true"],[aria-checked="true"],[data-secili],.aktif,.active,.on');
  }

  function segmentKonum(kap, dugme, anlik) {
    var g = kap._g81Gosterge;
    if (!g || !dugme) return;
    var kr = kap.getBoundingClientRect(), dr = dugme.getBoundingClientRect();
    var taban = g.offsetWidth || 100;
    var x = dr.left - kr.left - kap.clientLeft;
    var sx = dr.width / taban;
    var ilk = !kap._g81SegHazir;
    kap._g81SegHazir = true;
    g.style.opacity = "1";
    if (anlik || ilk || !hareketVar()) {
      g.style.transform = "translateX(" + x + "px) scaleX(" + sx + ")";
      return;
    }
    if (kap._g81SegAn) { try { kap._g81SegAn.pause(); } catch (e) { } }
    kap._g81SegAn = izle(A.animate(g, { translateX: x, scaleX: sx, duration: 420, ease: "outBack(1.2)" }));
  }

  function segmentKur(kap) {
    if (kap._g81Gosterge) return;
    var g = document.createElement("span");
    g.className = "g81a-segment-gosterge";
    g.setAttribute("aria-hidden", "true");
    kap.insertBefore(g, kap.firstChild);
    kap._g81Gosterge = g;
    kap.addEventListener("click", function (e) {
      var d = e.target.closest("button,[role='tab'],[role='radio'],a");
      if (!d || !kap.contains(d)) return;
      // Sayfa seçili durumu kendi yönetir; bir sonraki karede seçili olanı izle, yoksa tıklananı al.
      requestAnimationFrame(function () { segmentKonum(kap, seciliDugme(kap) || d); });
    });
    new MutationObserver(function () { segmentKonum(kap, seciliDugme(kap)); })
      .observe(kap, { subtree: true, attributes: true, attributeFilter: ["aria-selected", "aria-pressed", "aria-checked", "data-secili", "class"] });
    requestAnimationFrame(function () { segmentKonum(kap, seciliDugme(kap) || kap.querySelector("button,[role='tab']"), true); });
  }

  function segmentleriYenile() {
    document.querySelectorAll("[data-anim-segment]").forEach(function (kap) {
      if (kap._g81Gosterge) segmentKonum(kap, seciliDugme(kap), true);
    });
  }

  function panelGecis(eski, yeni) {
    if (eski && eski !== yeni) eski.hidden = true;
    if (!yeni) return;
    yeni.hidden = false;
    if (!hareketVar()) { yeni.style.opacity = ""; yeni.style.transform = ""; return; }
    izle(A.animate(yeni, {
      opacity: [0, 1], translateY: [10, 0], duration: SURE.panel, ease: KOLAY,
      onComplete: function () { yeni.style.opacity = ""; yeni.style.transform = ""; }
    }));
  }

  /* ---------------- basma ---------------- */
  function basmaKur(el) {
    el.addEventListener("pointerdown", function () {
      if (!hareketVar()) return;
      if (el._g81Bas) { try { el._g81Bas.pause(); } catch (e) { } }
      el._g81Bas = izle(A.animate(el, { scale: 0.95, duration: 110, ease: "outQuad" }));
    });
    var birak = function () {
      if (!hareketVar()) { el.style.transform = ""; return; }
      if (el._g81Bas) { try { el._g81Bas.pause(); } catch (e) { } }
      el._g81Bas = izle(A.animate(el, {
        scale: 1, duration: 420, ease: "outElastic(1, .5)",
        onComplete: function () { el.style.transform = ""; }
      }));
    };
    el.addEventListener("pointerup", birak);
    el.addEventListener("pointerleave", function () { if (el._g81Bas) birak(); });
    el.addEventListener("pointercancel", birak);
  }

  /* ---------------- harita ---------------- */
  function haritaBoya(yollar, renkFn, secenek) {
    secenek = secenek || {};
    var liste = Array.prototype.slice.call(yollar || []);
    if (!liste.length) return null;
    var yon = secenek.yon || "bati-dogu";
    var toplam = secenek.sure || SURE.harita;
    // Aynı ile ait birden çok yol (ör. Trakya + Anadolu parçası) aynı anda boyansın.
    var gruplar = new Map();
    liste.forEach(function (p, i) {
      var k = p.getAttribute("data-id") || ("#" + i);
      if (!gruplar.has(k)) gruplar.set(k, { yollar: [], kutu: null });
      gruplar.get(k).yollar.push(p);
    });
    var minX = Infinity, minY = Infinity, maxX = -Infinity, maxY = -Infinity;
    gruplar.forEach(function (g) {
      var x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      g.yollar.forEach(function (p) {
        var b; try { b = p.getBBox(); } catch (e) { b = { x: 0, y: 0, width: 0, height: 0 }; }
        x0 = Math.min(x0, b.x); y0 = Math.min(y0, b.y); x1 = Math.max(x1, b.x + b.width); y1 = Math.max(y1, b.y + b.height);
      });
      g.cx = (x0 + x1) / 2; g.cy = (y0 + y1) / 2;
      minX = Math.min(minX, x0); minY = Math.min(minY, y0); maxX = Math.max(maxX, x1); maxY = Math.max(maxY, y1);
    });
    var mx = (minX + maxX) / 2, my = (minY + maxY) / 2;
    var dizi = Array.from(gruplar.values());
    dizi.forEach(function (g) {
      g.anahtar = yon === "merkez" ? Math.hypot(g.cx - mx, g.cy - my) : g.cx;
    });
    dizi.sort(function (a, b) { return a.anahtar - b.anahtar; });
    var n = dizi.length;
    var adim = n > 1 ? (toplam * 0.7) / (n - 1) : 0;

    var hedefler = [];
    dizi.forEach(function (g, sira) {
      g.yollar.forEach(function (p) {
        var i = liste.indexOf(p);
        var renk = renkFn ? renkFn(p, i) : null;
        if (renk != null) p.style.fill = renk;
        p.classList.add("g81a-il");
        p._g81Sira = sira;
        hedefler.push(p);
      });
    });
    if (!hareketVar()) {
      hedefler.forEach(function (p) { p.style.opacity = ""; });
      return null;
    }
    hedefler.forEach(function (p) { p.style.opacity = "0.12"; });
    return izle(A.animate(hedefler, {
      opacity: [0.12, 1],
      duration: Math.max(240, toplam * 0.3),
      ease: "outQuad",
      delay: function (p) { return p._g81Sira * adim; },
      onComplete: function () { hedefler.forEach(function (p) { p.style.opacity = ""; }); }
    }));
  }

  /* ---------------- tarama ---------------- */
  function oge(el) {
    if (taranan.has(el)) return;
    taranan.add(el);
    var io = gozlemci();
    var gorsel = el.matches('[data-anim="giris"]') || el.hasAttribute("data-sayac") || el.hasAttribute("data-cubuk");
    if (el.hasAttribute("data-anim-bas")) basmaKur(el);
    if (el.hasAttribute("data-anim-segment")) segmentKur(el);
    if (!gorsel) return;
    if (el.hasAttribute("data-cubuk")) {
      // Başlangıç hâli: hareket varsa 0, yoksa son oran.
      if (hareketVar()) { el._g81Oran = 0; cubukYaz(el, 0); } else { el._g81Oran = oranOku(el); cubukYaz(el, el._g81Oran); el._g81Basladi = true; }
    }
    if (!hareketVar() || !io) {
      if (el.matches('[data-anim="giris"]')) girisBitir(el);
      if (el.hasAttribute("data-sayac")) sayacIlk(el);
      if (el.hasAttribute("data-cubuk")) cubukGuncelle(el);
      return;
    }
    io.observe(el);
  }

  var SECICI = '[data-anim="giris"],[data-sayac],[data-cubuk],[data-anim-bas],[data-anim-segment]';

  function tara(kok) {
    if (!kok) return;
    if (kok.nodeType === 1 && kok.matches(SECICI)) oge(kok);
    if (kok.querySelectorAll) kok.querySelectorAll(SECICI).forEach(oge);
  }

  function degisimKur() {
    if (degisim) return;
    degisim = new MutationObserver(function (kayitlar) {
      kayitlar.forEach(function (k) {
        if (k.type === "childList") {
          k.addedNodes.forEach(function (n) { if (n.nodeType === 1) tara(n); });
          return;
        }
        var el = k.target;
        if (el._g81YaziyorAz) return;
        if (k.attributeName === "data-sayac" && el._g81Basladi) {
          var v = hedefOku(el);
          if (!isNaN(v) && v !== el._g81Hedef) sayacGuncelle(el, v);
        } else if (k.attributeName === "data-cubuk" && el._g81Basladi) {
          if (oranOku(el) !== el._g81Oran) cubukGuncelle(el);
        }
      });
    });
    kokler.forEach(function (kok) {
      degisim.observe(kok === document ? document.body : kok, {
        childList: true, subtree: true, attributes: true, attributeFilter: ["data-sayac", "data-cubuk"]
      });
    });
  }

  function baslat(kok) {
    kok = kok || document;
    if (kokler.indexOf(kok) < 0) {
      kokler.push(kok);
      if (degisim) degisim.observe(kok === document ? document.body : kok, {
        childList: true, subtree: true, attributes: true, attributeFilter: ["data-sayac", "data-cubuk"]
      });
    }
    sinifGuncelle();
    tara(kok);
    degisimKur();
  }

  function hepsiniGoster() {
    // Gözlenen ama henüz görünmemiş öğeleri son hâline getir.
    if (gozlem) { gozlem.disconnect(); gozlem = null; }
    document.querySelectorAll('[data-anim="giris"]').forEach(girisBitir);
    document.querySelectorAll("[data-sayac]").forEach(function (el) {
      if (el._g81Sayac) { try { el._g81Sayac.pause(); } catch (e) { } el._g81Sayac = null; }
      var v = typeof el._g81Hedef === "number" ? el._g81Hedef : hedefOku(el);
      el._g81Basladi = true;
      if (!isNaN(v)) { el.textContent = bicim(v, sayacAyar(el)); el._g81Deger = v; el._g81Hedef = v; }
    });
    document.querySelectorAll("[data-cubuk]").forEach(function (el) {
      if (el._g81Cubuk) { try { el._g81Cubuk.pause(); } catch (e) { } el._g81Cubuk = null; }
      el._g81Oran = oranOku(el); el._g81Basladi = true; cubukYaz(el, el._g81Oran);
    });
    document.querySelectorAll(".g81a-il").forEach(function (p) { p.style.opacity = ""; });
  }

  function durdur() {
    hepsiniBitir();
    hepsiniGoster();
    if (degisim) { degisim.disconnect(); degisim = null; }
    kokler.length = 0;
    taranan = new WeakSet();
    html.classList.remove("g81a-hazir");
  }

  function hareket(acik) {
    if (arguments.length === 0) return hareketVar();
    tercih = acik === null ? null : !!acik;
    try {
      if (tercih === null) localStorage.removeItem(DEPO);
      else localStorage.setItem(DEPO, tercih ? "acik" : "kapali");
    } catch (e) { }
    if (!hareketVar()) { hepsiniBitir(); hepsiniGoster(); }
    sinifGuncelle();
    // Hareket açıldıysa gözlemciyi yeniden kur: yalnızca yeni eklenenler canlanır, görünenler olduğu gibi kalır.
    return hareketVar();
  }

  if (mq) {
    var dinle = function () { if (tercih === null) { if (!hareketVar()) { hepsiniBitir(); hepsiniGoster(); } sinifGuncelle(); } };
    if (mq.addEventListener) mq.addEventListener("change", dinle); else if (mq.addListener) mq.addListener(dinle);
  }
  window.addEventListener("beforeprint", function () { hepsiniBitir(); hepsiniGoster(); });
  var yenidenBoyut = 0;
  window.addEventListener("resize", function () {
    cancelAnimationFrame(yenidenBoyut);
    yenidenBoyut = requestAnimationFrame(segmentleriYenile);
  });

  window.GECIM81Anim = {
    baslat: baslat,
    sayacGuncelle: sayacGuncelle,
    cubukGuncelle: cubukGuncelle,
    haritaBoya: haritaBoya,
    panelGecis: panelGecis,
    hareket: hareket,
    durdur: durdur,
    bicim: function (n, sonek, ondalik) { return bicim(n, { sonek: sonek == null ? " TL" : sonek, ond: ondalik || 0 }); },
    calisanSayisi: function () { return calisan.length; }
  };

  // Elle başlatma istenmediyse DOM hazır olunca belgeyi tara.
  if (!window.GECIM81_ANIM_ELLE) {
    if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", function () { baslat(document); });
    else baslat(document);
  }
})();
