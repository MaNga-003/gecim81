/* Geçim81 harita: 81 il, seçilen hane tipinin en düşük gelirine göre renklenir. Tutarlar window.GECIM81'den. */
(function () {
  "use strict";
  var G = window.G81, $ = G.$, $$ = G.$$;
  var HAZIR = "Hane hesabı hazırlanıyor";
  var grossMode = false;
  var selId = "06";
  var tip = "y1c0";
  var sinir = null;
  var KALEM_RENK = ["var(--brand)"];

  function deger(h) { return h ? (grossMode ? h.brut_tek_gelir : h.net) : null; }
  function modTxt() { return grossMode ? "brüt, tek gelir" : "net"; }
  function tipAd(id) { return G.tipMap[id] ? G.tipMap[id].ad : id; }

  function buildMap() {
    var svg = $("#turkeySvg");
    var arac = G.haritaCiz(svg, {
      onek: "ct", sinif: "prov",
      her: function (path, p, il) {
        var delay = Math.round((p.cx / 960) * 440);
        path.setAttribute("tabindex", "0");
        path.setAttribute("role", "button");
        path.setAttribute("aria-label", il ? il.ad : p.plaka);
        path.setAttribute("style", "animation-delay:" + delay + "ms");
        path.addEventListener("mouseenter", function (e) { showTip(il, e); });
        path.addEventListener("mousemove", moveTip);
        path.addEventListener("mouseleave", function () { $("#tip").classList.remove("show"); });
        path.addEventListener("click", function () { selectCity(p.plaka); });
        path.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); selectCity(p.plaka); } });
      }
    });
    var el = arac.el, Y = window.G81_YOLLAR;
    svg.appendChild(el("path", { d: Y.van, "class": "sea" }));
    svg.appendChild(el("path", { d: Y.tuz, "class": "sea" }));
    svg.appendChild(el("path", { d: Y.thrace, "class": "coast" }));
    svg.appendChild(el("path", { d: Y.anatolia, "class": "coast" }));
    /* Plaka etiketleri: tasarımdaki seçili iller */
    var SHOW = ["34", "06", "35", "16", "07", "01", "42", "27", "65", "25", "61", "55", "21", "48", "38", "26", "41", "63", "04", "22", "31", "33"];
    Y.iller.forEach(function (p) {
      if (SHOW.indexOf(p.plaka) < 0) return;
      /* Plaka etiketi koyu bir zemin üstünde: hangi il rengine ya da denize düşerse düşsün okunur */
      var g = el("g", { "class": "pl-g", "data-lbl": p.plaka });
      var t = el("text", { x: p.cx, y: p.cy, "class": "pl-lbl" });
      t.textContent = p.plaka;
      g.appendChild(t);
      svg.appendChild(g);
      var bb = t.getBBox();
      g.insertBefore(el("rect", { x: bb.x - 4, y: bb.y - 2.5, width: bb.width + 8, height: bb.height + 5, rx: 3.5, "class": "pl-bg" }), t);
    });
    var pinG = el("g", { id: "pinG" });
    pinG.appendChild(el("circle", { "class": "pin-r", r: "10", cx: "0", cy: "0" }));
    pinG.appendChild(el("circle", { r: "4.5", cx: "0", cy: "0", fill: "#FFFFFF", stroke: "#0B1528", "stroke-width": "2.2" }));
    svg.appendChild(pinG);
  }

  function colorMap() {
    sinir = G.dilimSinir(G.iller.map(function (i) { return deger(G.hane(i, tip)); }));
    G.iller.forEach(function (i) {
      var t = G.dilim(deger(G.hane(i, tip)), sinir);
      $$('.prov[data-id="' + i.plaka + '"]').forEach(function (el) {
        el.style.fill = t >= 0 ? G.DILIM_RENK[t] : "var(--border-2)";
        el.classList.toggle("active", i.plaka === selId);
        el.classList.toggle("tahmini", i.kira_kaynagi === "model");
      });
      /* Seçili ilin etiketi iğnenin altında kalır: gizlenir (il adı sağ panelde) */
      var lb = document.querySelector('[data-lbl="' + i.plaka + '"]');
      if (lb) lb.style.display = i.plaka === selId ? "none" : "";
    });
    var yol = window.G81_YOLLAR.iller.filter(function (p) { return p.plaka === selId; })[0];
    if (yol) $("#pinG").style.transform = "translate(" + yol.cx + "px, " + yol.cy + "px)";
    $$("#quickRow .q-chip").forEach(function (q) { q.classList.toggle("active", q.dataset.id === selId); });

    if (!sinir) {
      $("#mapLegend").innerHTML = "<span>" + HAZIR + ": " + G.esc(tipAd(tip)) + " için veri henüz yok.</span>";
      return;
    }
    var k = function (v) { return G.tl(v); };
    var sw = [
      "&lt; " + k(sinir[0]),
      k(sinir[0]) + " – " + k(sinir[1]),
      k(sinir[1]) + " – " + k(sinir[2]),
      k(sinir[2]) + " – " + k(sinir[3]),
      "≥ " + k(sinir[3])
    ];
    $("#mapLegend").innerHTML = '<div class="sw-row">' + sw.map(function (s, n) {
      return '<span class="sw"><i style="background:' + G.DILIM_RENK[n] + '"></i>' + s + "</span>";
    }).join("") + "</div><span>" + G.esc(tipAd(tip)) + " · aylık " + modTxt() + ", ₺ · her renkte yaklaşık eşit sayıda il</span>";
  }

  function showTip(il, e) {
    if (!il) return;
    var h = G.hane(il, tip);
    $("#tipName").textContent = il.ad;
    $("#tipPl").textContent = il.plaka;
    $("#tipK").textContent = h ? G.tlp(deger(h)) : HAZIR;
    $("#tipS").textContent = tipAd(tip) + " · " + modTxt() + (il.kira_kaynagi === "model" ? " · tahmini kira" : "");
    $("#tip").classList.add("show");
    moveTip(e);
  }
  function moveTip(e) {
    var r = $("#mapCanvas").getBoundingClientRect();
    $("#tip").style.left = Math.max(100, Math.min(r.width - 100, e.clientX - r.left)) + "px";
    $("#tip").style.top = Math.max(78, e.clientY - r.top) + "px";
  }

  function renderCityDetail() {
    var p = G.il(selId);
    var h = G.hane(p, tip);
    var sirali = G.iller.filter(function (i) { return i.hane.y1c0; }).sort(function (a, b) { return b.hane.y1c0.net - a.hane.y1c0.net; });
    var rank = sirali.findIndex(function (x) { return x.plaka === p.plaka; }) + 1;
    $("#cdPlate").textContent = p.plaka;
    $("#cdName").textContent = p.ad;
    $("#cdReg").textContent = p.ibbs2 + " · tek yetişkin netinde " + rank + " / " + sirali.length + " (en yüksekten)" +
      (p.kira_kaynagi === "model" ? " · tahmini kira" : " · kira: TCMB");
    $("#cdIdx").textContent = G.ondalik(p.endeks, 1);
    $("#mapModeLbl").textContent = grossMode ? "brüt, tek gelir" : "net";
    $("#cdTipLbl").textContent = tipAd(tip) + " · aylık en düşük";

    if (!h) {
      $("#cdOzet").innerHTML = '<div class="ch-box ch-wide"><small>' + G.esc(tipAd(tip)) + "</small><b>" + HAZIR + "</b></div>";
      $("#cdKira").hidden = true;
      $("#cdKalem").innerHTML = '<p class="bos-not">' + HAZIR + ".</p>";
    } else {
      var a = G.meta.asgari_net;
      var fark = h.net - a;
      var ozet = [
        ["Net", G.tlp(h.net)],
        ["Brüt, tek gelir", G.tlp(h.brut_tek_gelir)],
        ["İşveren maliyeti", G.tlp(h.isveren_maliyeti_tek)],
        ["Net asgari ücretle fark", (fark >= 0 ? "+" : "−") + G.tlp(Math.abs(fark))]
      ];
      if (G.tipMap[tip].yetiskin === 2 && typeof h.brut_iki_gelir_kisi_basi === "number")
        ozet.splice(2, 0, ["Brüt, iki gelirde kişi başı", G.tlp(h.brut_iki_gelir_kisi_basi)]);
      $("#cdOzet").innerHTML = ozet.map(function (o, n) {
        return '<div class="ch-box"><small>' + o[0] + "</small><b" + (n === 0 ? ' id="cdNet"' : "") + ">" + o[1] + "</b></div>";
      }).join("");
      if (p.kira_kaynagi === "model") {
        $("#cdKira").hidden = false;
        $("#cdKira").innerHTML = "<b>Tahmini kira (model).</b> TCMB bu il için kira yayımlamıyor; %90 aralığına göre net " +
          G.tlp(h.net_alt90) + " – " + G.tlp(h.net_ust90) + ".";
      } else $("#cdKira").hidden = true;
      var rows = G.kalemSatir(h, KALEM_RENK);
      var maxR = Math.max.apply(null, rows.map(function (r) { return r[1]; })) * 1.05;
      $("#cdKalemLbl").innerHTML = "Kalem dökümü (TL/ay) · ev " + G.esc(h.ev.oda_tipi) + ', <span class="nt">' + G.tl(h.ev.m2) + " m²</span>";
      $("#cdKalem").innerHTML = rows.map(function (r, n) {
        return '<div class="sd-row' + (n === 0 ? " hl" : "") + '"><span title="' + G.esc(r[0]) + '">' + G.esc(r[0]) + "</span>" +
          '<span class="sd-track"><span class="sd-fill" style="width:' + (r[1] / maxR * 100).toFixed(1) + '%"></span></span>' +
          '<span class="sd-val">' + G.tlp(r[1]) + "</span></div>";
      }).join("");
    }

    $("#cdHane").innerHTML = G.meta.hane_tipleri.map(function (t) {
      var x = G.hane(p, t.id);
      return '<button type="button" class="ch-box ch-btn' + (t.id === tip ? " on" : "") + '" data-tip="' + t.id + '" aria-pressed="' + (t.id === tip) + '">' +
        "<small>" + G.esc(t.ad) + "</small><b>" + (x ? G.tlp(deger(x)) : '<span class="hz">hazırlanıyor</span>') + "</b></button>";
    }).join("");
    $$("#cdHane .ch-btn").forEach(function (b) { b.addEventListener("click", function () { setTip(b.dataset.tip); }); });

    $("#linkFam").href = "index.html?il=" + p.plaka + "#gecim";
    $("#linkJob").href = "index.html?il=" + p.plaka + "#gorusme";
  }

  function setTip(id) {
    tip = id;
    $$("#mapHane .s-tab").forEach(function (x) { x.setAttribute("aria-pressed", String(x.dataset.tip === tip)); });
    colorMap(); renderCityDetail();
  }
  function selectCity(id) { selId = id; colorMap(); renderCityDetail(); }

  function init() {
    G.ornekUyari();
    buildMap();

    $("#mapHane").innerHTML = G.meta.hane_tipleri.map(function (t) {
      return '<button type="button" class="s-tab" data-tip="' + t.id + '" aria-pressed="' + (t.id === tip) + '">' + G.esc(t.ad) + "</button>";
    }).join("");
    $$("#mapHane .s-tab").forEach(function (b) { b.addEventListener("click", function () { setTip(b.dataset.tip); }); });

    /* Hızlı seçim: tek kişi netinde en yüksek 3 ve en düşük 3 il (veriden) */
    var s = G.iller.filter(function (i) { return i.hane.y1c0; }).sort(function (a, b) { return b.hane.y1c0.net - a.hane.y1c0.net; });
    var hizli = s.slice(0, 3).concat(s.slice(-3));
    $("#quickRow").innerHTML = hizli.map(function (p) { return '<button type="button" class="q-chip" data-id="' + p.plaka + '">' + G.esc(p.ad) + "</button>"; }).join("");
    $$("#quickRow .q-chip").forEach(function (b) { b.addEventListener("click", function () { selectCity(b.dataset.id); }); });

    $$("#mapGrossToggle button").forEach(function (b) {
      b.addEventListener("click", function () {
        grossMode = b.dataset.gross === "1";
        $$("#mapGrossToggle button").forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); });
        colorMap(); renderCityDetail();
      });
    });

    var inp = $("#mapSearch"), list = $("#searchList");
    inp.addEventListener("input", function () {
      var q = G.norm(inp.value.trim());
      if (!q) { list.classList.remove("open"); return; }
      var hits = G.alfabe.filter(function (p) { return G.norm(p.ad).indexOf(q) >= 0 || p.plaka.indexOf(q) >= 0; }).slice(0, 8);
      if (!hits.length) { list.classList.remove("open"); return; }
      list.innerHTML = hits.map(function (p) {
        var h = G.hane(p, tip);
        return '<button type="button" class="s-item" data-id="' + p.plaka + '"><span><strong>' + G.esc(p.ad) + '</strong> <small class="ink3">(' + p.plaka + ")</small></span>" +
          '<strong class="mono cmd-val">' + (h ? G.tlp(deger(h)) : "") + "</strong></button>";
      }).join("");
      list.classList.add("open");
      list.querySelectorAll(".s-item").forEach(function (btn) {
        btn.addEventListener("click", function () {
          selectCity(btn.dataset.id);
          inp.value = G.il(btn.dataset.id).ad;
          list.classList.remove("open");
        });
      });
    });
    document.addEventListener("click", function (e) { if (!e.target.closest(".search-wrap")) list.classList.remove("open"); });

    var urlIl = new URLSearchParams(location.search).get("il");
    if (urlIl && G.ilMap[urlIl]) selId = urlIl;
    selectCity(selId);
    G.chrome(function (id) { selectCity(id); G.toast(G.il(id).ad + " haritada seçildi"); });
    document.documentElement.setAttribute("data-hazir", "1");
  }

  G.yukle(init);
})();
