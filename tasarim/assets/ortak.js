/* Geçim81 ortak betik: veri yükleme, biçimlendirme, tema, il arama, erişilebilirlik.
   Sayfadaki her tutar window.GECIM81 verisinden gelir; bu dosyada tutar yoktur. */
(function () {
  "use strict";
  var G = (window.G81 = {});

  G.$ = function (s) { return document.querySelector(s); };
  G.$$ = function (s) { return Array.prototype.slice.call(document.querySelectorAll(s)); };

  /* Tam sayı TL, Türkçe binlik ayırıcıyla: 33012 -> "33.012" */
  G.tl = function (n) { return Math.round(n).toLocaleString("tr-TR"); };
  G.tlp = function (n) { return "₺ " + G.tl(n); };
  G.ondalik = function (n, h) { return Number(n).toLocaleString("tr-TR", { minimumFractionDigits: h, maximumFractionDigits: h }); };
  G.norm = function (s) {
    return s.toLocaleLowerCase("tr-TR").replace(/ı/g, "i").replace(/ğ/g, "g").replace(/ü/g, "u")
      .replace(/ş/g, "s").replace(/ö/g, "o").replace(/ç/g, "c").replace(/â/g, "a");
  };
  G.esc = function (s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  };
  /* Bulunma eki: Ankara'da, Kars'ta, İzmir'de */
  G.loc = function (n) {
    var k = n.toLocaleLowerCase("tr-TR");
    var v = (k.match(/[aeıioöuüâ]/g) || ["a"]).pop();
    var back = "aıouâ".indexOf(v) >= 0;
    var hard = "fstkçşhp".indexOf(k.slice(-1)) >= 0;
    return n + "'" + (hard ? "t" : "d") + (back ? "a" : "e");
  };
  G.reduced = !!(window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches);

  /* Önce veri/gecim81.js (asıl üretici), yoksa veri/gecim81_ornek.js. */
  G.yukle = function (cb) {
    function ekle(src, ok, err) {
      var s = document.createElement("script");
      s.src = src; s.onload = ok; s.onerror = err;
      document.head.appendChild(s);
    }
    function hata() {
      var d = document.createElement("div");
      d.className = "veri-hata";
      d.setAttribute("role", "alert");
      d.textContent = "Veri dosyası bulunamadı (tasarim/veri/gecim81.js ya da gecim81_ornek.js).";
      document.body.prepend(d);
    }
    function ornek() {
      ekle("veri/gecim81_ornek.js", function () { G.kur(window.GECIM81, "ornek"); cb(); }, hata);
    }
    ekle("veri/gecim81.js", function () {
      if (window.GECIM81 && window.GECIM81.iller) { G.kur(window.GECIM81, "gercek"); cb(); } else ornek();
    }, ornek);
  };

  G.kur = function (veri, kaynak) {
    G.veri = veri;
    G.meta = veri.meta;
    G.kaynak = kaynak;
    G.iller = veri.iller;
    G.ilMap = {};
    veri.iller.forEach(function (i) { G.ilMap[i.plaka] = i; });
    G.alfabe = veri.iller.slice().sort(function (a, b) { return a.ad.localeCompare(b.ad, "tr"); });
    G.tipMap = {};
    veri.meta.hane_tipleri.forEach(function (t) { G.tipMap[t.id] = t; });
    G.kalemAnahtar = Object.keys(veri.meta.kalem_adlari);
    /* Tek kişi netine göre 5 dilim (eşit sayılı); sınırlar veriden */
    G.dilimler = G.dilimSinir(veri.iller.map(function (i) { return i.hane.y1c0 ? i.hane.y1c0.net : null; }));
  };

  G.il = function (pl) { return G.ilMap[pl] || G.ilMap["06"] || G.iller[0]; };
  G.hane = function (il, tip) { return (il.hane && il.hane[tip]) || null; };
  G.tipId = function (y, c) { return "y" + y + "c" + c; };

  /* Dilim sınırları: geçerli değerlerin 20/40/60/80. yüzdelikleri (sıralı dizide indis) */
  G.dilimSinir = function (degerler) {
    var s = degerler.filter(function (v) { return typeof v === "number"; }).sort(function (a, b) { return a - b; });
    if (s.length < 5) return null;
    return [1, 2, 3, 4].map(function (k) { return s[Math.floor((s.length * k) / 5)]; });
  };
  G.dilim = function (v, sinir) {
    if (!sinir || typeof v !== "number") return -1;
    var t = 0;
    while (t < 4 && v >= sinir[t]) t++;
    return t;
  };
  /* Dilim renkleri: düşük (yeşil) -> yüksek (kırmızı), tasarımın harita paletinden */
  G.DILIM_RENK = ["#059669", "#2EA887", "#3B82F6", "#F59E0B", "#E11D48"];

  /* Beklenmedik gider payı: net ile kalemler toplamı farkı (veriden türetilir) */
  G.kalemToplam = function (h) {
    return G.kalemAnahtar.reduce(function (t, k) { return t + (h.kalemler[k] || 0); }, 0);
  };

  /* Kalem satırları [ad, TL, renk]; son satır beklenmedik gider payı = net - kalemler toplamı */
  G.kalemSatir = function (h, renkler) {
    var rows = G.kalemAnahtar.map(function (k, i) { return [G.meta.kalem_adlari[k], h.kalemler[k], renkler[i % renkler.length]]; });
    var top = G.kalemToplam(h);
    var pay = h.net - top;
    if (pay > 0) rows.push(["Beklenmedik gider payı (%" + G.ondalik((h.net / top - 1) * 100, 0) + ")", pay, "var(--ink-3)"]);
    return rows;
  };

  G.rollTL = function (el, target) {
    if (!el) return;
    var from = typeof el._v === "number" ? el._v : target;
    el._v = target;
    if (G.reduced || from === target) { el.textContent = G.tlp(target); return; }
    if (el._raf) cancelAnimationFrame(el._raf);
    var t0 = performance.now();
    var step = function (now) {
      var t = Math.min(1, (now - t0) / 340);
      var e = 1 - Math.pow(1 - t, 3);
      el.textContent = G.tlp(t < 1 ? from + (target - from) * e : target);
      if (t < 1) el._raf = requestAnimationFrame(step);
    };
    el._raf = requestAnimationFrame(step);
  };

  var toastTimer = null;
  G.toast = function (msg) {
    var t = G.$("#toast");
    t.textContent = msg;
    t.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(function () { t.classList.remove("show"); }, 2200);
  };

  /* Örnek veri uyarısı */
  G.ornekUyari = function () {
    if (G.kaynak !== "ornek") return;
    var d = document.createElement("div");
    d.className = "ornek-bant";
    d.setAttribute("role", "note");
    d.innerHTML = "<div class=\"wrap\"><b>Örnek veri.</b> Bu sürümde yalnızca tek yetişkin hesabı var; diğer hane tipleri hazırlanıyor. Veri dönemi: " +
      G.esc(G.meta.veri_donemi) + "</div>";
    var h = G.$(".site-header");
    h.parentNode.insertBefore(d, h.nextSibling);
  };

  G.chrome = function (onQuickPick) {
    G.$("#themeToggle").addEventListener("click", function () {
      var cur = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
      var next = cur === "dark" ? "light" : "dark";
      document.documentElement.setAttribute("data-theme", next);
      try { localStorage.setItem("gecim81-theme", next); } catch (e) { }
      G.toast(next === "dark" ? "Gece modu açık" : "Gündüz modu açık");
    });

    var openCmd = function () {
      G.$("#cmdBg").classList.add("open"); G.$("#cmdBox").classList.add("open");
      G.$("#cmdInput").value = ""; renderCmd("");
      setTimeout(function () { G.$("#cmdInput").focus(); }, 40);
    };
    var closeCmd = function () { G.$("#cmdBg").classList.remove("open"); G.$("#cmdBox").classList.remove("open"); };
    var renderCmd = function (q) {
      var nq = G.norm(q.trim());
      var hits = nq ? G.alfabe.filter(function (p) { return G.norm(p.ad).indexOf(nq) >= 0 || p.plaka.indexOf(nq) >= 0; }) : G.alfabe;
      G.$("#cmdList").innerHTML = hits.slice(0, 10).map(function (p) {
        var h = p.hane.y1c0;
        return '<button type="button" class="cmd-item" data-pick="' + p.plaka + '">' +
          '<span><span class="cmd-pl">' + p.plaka + "</span><strong>" + G.esc(p.ad) + '</strong> <small class="ink3">· ' + p.ibbs2 + "</small></span>" +
          '<span class="mono cmd-val">' + (h ? G.tlp(h.net) : "") + "</span></button>";
      }).join("");
      G.$$("#cmdList .cmd-item").forEach(function (b) {
        b.addEventListener("click", function () { closeCmd(); onQuickPick(b.dataset.pick); });
      });
    };
    G.$("#cmdTrigger").addEventListener("click", openCmd);
    G.$("#cmdBg").addEventListener("click", closeCmd);
    G.$("#cmdInput").addEventListener("input", function (e) { renderCmd(e.target.value); });
    document.addEventListener("keydown", function (e) {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") { e.preventDefault(); openCmd(); }
      if (e.key === "Escape") closeCmd();
    });

    var aOpen = false, hi = false;
    G.$("#a11yBtn").addEventListener("click", function () {
      aOpen = !aOpen; G.$("#a11yDialog").classList.toggle("open", aOpen);
      G.$("#a11yBtn").setAttribute("aria-expanded", String(aOpen));
    });
    G.$$(".a11y-sz").forEach(function (b) {
      b.addEventListener("click", function () {
        G.$("#pageRoot").style.zoom = b.dataset.zoom;
        G.$$(".a11y-sz").forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); });
      });
    });
    G.$("#contrastBtn").addEventListener("click", function () {
      hi = !hi; G.$("#pageRoot").style.filter = hi ? "contrast(1.3)" : "none";
      G.$("#contrastBtn").setAttribute("aria-pressed", String(hi));
    });

    if ("IntersectionObserver" in window && !G.reduced) {
      var io = new IntersectionObserver(function (es) {
        es.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add("in"); io.unobserve(en.target); } });
      }, { threshold: 0.1 });
      G.$$(".reveal").forEach(function (el) { io.observe(el); });
    } else G.$$(".reveal").forEach(function (el) { el.classList.add("in"); });
  };

  /* Haritayı çiz: yollar assets/il_yollari.js'ten; renk fonksiyonu sayfadan */
  G.haritaCiz = function (svg, secenek) {
    var NS = "http://www.w3.org/2000/svg";
    var Y = window.G81_YOLLAR;
    var el = function (t, a) {
      var n = document.createElementNS(NS, t);
      Object.keys(a || {}).forEach(function (k) { n.setAttribute(k, a[k]); });
      return n;
    };
    var on = secenek.onek || "m";
    var defs = el("defs");
    var cT = el("clipPath", { id: on + "t" }), cA = el("clipPath", { id: on + "a" });
    cT.appendChild(el("path", { d: Y.thrace })); cA.appendChild(el("path", { d: Y.anatolia }));
    defs.appendChild(cT); defs.appendChild(cA); svg.appendChild(defs);
    var gT = el("g", { "clip-path": "url(#" + on + "t)" }), gA = el("g", { "clip-path": "url(#" + on + "a)" });
    Y.iller.forEach(function (p) {
      var il = G.ilMap[p.plaka];
      [[p.t, gT], [p.a, gA]].forEach(function (x) {
        if (!x[0]) return;
        var a = { d: x[0], "data-id": p.plaka };
        if (secenek.sinif) a["class"] = secenek.sinif;
        var path = el("path", a);
        if (secenek.her) secenek.her(path, p, il);
        x[1].appendChild(path);
      });
    });
    svg.appendChild(gT); svg.appendChild(gA);
    return { el: el };
  };
})();
