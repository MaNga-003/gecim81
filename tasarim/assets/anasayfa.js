/* Geçim81 anasayfa: bütün tutarlar window.GECIM81'den okunur; sayfada formül ya da sabit tutar yoktur. */
(function () {
  "use strict";
  var G = window.G81, $ = G.$, $$ = G.$$;
  var HAZIR = "Hane hesabı hazırlanıyor";
  var grossMode = false;
  var KALEM_RENK = ["var(--bad)", "var(--warn)", "var(--cyan)", "var(--good)", "var(--brand)",
    "var(--brand)", "var(--good)", "var(--cyan)", "var(--warn)", "var(--brand)"];

  function tipAd(id) { return G.tipMap[id] ? G.tipMap[id].ad : id; }
  function gerekli(h) { return grossMode ? h.brut_tek_gelir : h.net; }
  function modTxt() { return grossMode ? "brüt (tek gelir)" : "net"; }

  /* ---------- Giriş kartı: veriden seçilen iller (en yüksek 3, ortanca, en düşük 3) ---------- */
  var spot = [], spI = 0;
  function spotHazirla() {
    var s = G.iller.filter(function (i) { return i.hane.y1c0; })
      .sort(function (a, b) { return b.hane.y1c0.net - a.hane.y1c0.net; });
    var orta = s[Math.floor(s.length / 2)];
    spot = s.slice(0, 3).concat([orta], s.slice(-3));
  }
  function tickHero() {
    var p = spot[spI];
    if (!p) return;
    var h = p.hane.y1c0;
    $("#hfCity").textContent = p.ad + " · endeks";
    $("#hfIdx").textContent = G.ondalik(p.endeks, 1);
    G.rollTL($("#hfWage"), gerekli(h));
    $("#hfSub").textContent = "Tek yetişkin · aylık en düşük " + modTxt();
  }

  function buildTicker() {
    var list = G.iller.filter(function (i) { return i.hane.y1c0; })
      .sort(function (a, b) { return b.hane.y1c0.net - a.hane.y1c0.net; });
    $("#tickerTrack").innerHTML = list.concat(list).map(function (p, k) {
      var col = G.DILIM_RENK[G.dilim(p.hane.y1c0.net, G.dilimler)];
      return '<a class="tick-item" href="harita.html?il=' + p.plaka + '"' + (k >= list.length ? ' aria-hidden="true" tabindex="-1"' : "") + ">" +
        '<span class="tick-dot" style="background:' + col + '"></span>' +
        "<strong>" + G.esc(p.ad) + "</strong>" +
        '<span class="tick-k">' + G.tlp(p.hane.y1c0.net) + "</span></a>";
    }).join("");
    var play = !G.reduced;
    if (!play) { $("#tickerWrap").classList.add("paused"); $("#tickToggle").textContent = "▶"; $("#tickToggle").setAttribute("aria-label", "Şeridi oynat"); }
    $("#tickToggle").addEventListener("click", function () {
      play = !play; $("#tickerWrap").classList.toggle("paused", !play);
      $("#tickToggle").textContent = play ? "❚❚" : "▶";
      $("#tickToggle").setAttribute("aria-label", play ? "Şeridi durdur" : "Şeridi oynat");
    });
  }

  /* ---------- Hane çizimi (tasarımdaki figürler) ---------- */
  function drawFamilyScene(adults, children) {
    var total = adults + children;
    var startX = 195 - (total * 50) / 2;
    var figs = '<g class="char-pop" transform="translate(' + startX + ', 14)">' +
      '<ellipse cx="20" cy="102" rx="15" ry="3.5" fill="#0B1528" opacity=".15"/>' +
      '<path d="M15,70 L13,98 M25,70 L27,98" stroke="var(--ill-stroke)" stroke-width="5.6" stroke-linecap="round"/>' +
      '<path d="M6,36 Q20,30 34,36 L36,74 L4,74 Z" fill="#1D4ED8"/>' +
      '<circle cx="20" cy="19" r="11" fill="#EAC096"/>' +
      '<path d="M9,17 Q11,5 22,6 Q31,7 30,18 Q25,12 19,12 Q13,12 9,17 Z" fill="#0F172A"/></g>';
    if (adults === 2) {
      figs += '<g class="char-pop" transform="translate(' + (startX + 48) + ', 18)">' +
        '<ellipse cx="20" cy="98" rx="15" ry="3.5" fill="#0B1528" opacity=".15"/>' +
        '<path d="M15,68 L13,94 M25,68 L27,94" stroke="var(--ill-stroke)" stroke-width="5.6" stroke-linecap="round"/>' +
        '<path d="M7,36 Q20,31 33,36 L37,72 L3,72 Z" fill="#059669"/>' +
        '<circle cx="20" cy="19" r="10.5" fill="#F2C8A2"/>' +
        '<path d="M9,19 Q11,5 21,6 Q31,7 31,20 Q25,13 20,13 Q14,13 9,19 Z" fill="#0F172A"/></g>';
    }
    var cCols = ["#0284C7", "#F59E0B", "#6366F1", "#10B981"];
    for (var i = 0; i < children; i++) {
      var cx = startX + adults * 50 + i * 40;
      var sc = 0.84 - i * 0.04;
      var y = 42 + (1 - sc) * 74;
      figs += '<g class="char-pop" style="animation-delay:' + i * 50 + 'ms" transform="translate(' + cx + "," + y + ") scale(" + sc + ')">' +
        '<ellipse cx="17" cy="78" rx="11" ry="3" fill="#0B1528" opacity=".14"/>' +
        '<path d="M12,54 L11,76 M22,54 L23,76" stroke="var(--ill-stroke)" stroke-width="5" stroke-linecap="round"/>' +
        '<rect x="6" y="27" width="22" height="30" rx="7" fill="' + cCols[i % 4] + '"/>' +
        '<circle cx="17" cy="15" r="9.2" fill="#F2C8A2"/>' +
        '<path d="M8,13 Q10,4 19,5 Q27,6 26,14 Q21,9 16,9 Q11,9 8,13 Z" fill="#0F172A"/></g>';
    }
    $("#familySvg").innerHTML = '<line x1="16" y1="118" x2="374" y2="118" stroke="var(--border-2)" stroke-width="2" stroke-linecap="round"/>' + figs;
  }

  /* ---------- Kalem dökümü çubukları ---------- */
  G.kalemCubuk = function (h) {
    var rows = G.kalemSatir(h, KALEM_RENK);
    var maxR = Math.max.apply(null, rows.map(function (r) { return r[1]; })) * 1.05;
    return rows.map(function (r) {
      return '<div class="cb-row"><span>' + G.esc(r[0]) + "</span>" +
        '<span class="cb-track"><span class="cb-fill" style="width:' + (r[1] / maxR * 100).toFixed(1) + "%;background:" + r[2] + '"></span></span>' +
        '<span class="cb-num">' + G.tlp(r[1]) + "</span></div>";
    }).join("");
  };

  /* ---------- 01 Hane bütçesi ---------- */
  var fam = { city: "06", adults: 1, children: 0, income: null, elle: false };
  function sliderMax() {
    var m = 0;
    G.iller.forEach(function (i) {
      Object.keys(i.hane).forEach(function (t) {
        var h = i.hane[t];
        if (h) m = Math.max(m, h.net, h.brut_tek_gelir);
      });
    });
    return Math.ceil((m * 1.5) / 5000) * 5000;
  }
  function varsayilanGelir() { return grossMode ? G.meta.asgari_brut : G.meta.asgari_net; }

  function renderFamily() {
    var p = G.il(fam.city);
    var tip = G.tipId(fam.adults, fam.children);
    var h = G.hane(p, tip);
    if (!fam.elle) fam.income = varsayilanGelir();
    $("#famIncome").value = fam.income ? G.tl(fam.income) : "";
    $("#famRange").value = Math.min(Number($("#famRange").max), Math.max(0, fam.income || 0));
    $("#incomeNote").textContent = fam.elle ? "" : "Başlangıç değeri: aylık " + (grossMode ? "brüt" : "net") + " asgari ücret.";

    drawFamilyScene(fam.adults, fam.children);
    $("#childVal").textContent = fam.children === 0 ? "Çocuk yok" : fam.children + " çocuk";
    $("#childMinus").disabled = fam.children <= 0;
    $("#childPlus").disabled = fam.children >= 4;
    $$(".mode-lbl").forEach(function (el) { el.textContent = grossMode ? "brüt" : "net"; });

    var arc = $("#covArc"), circ = 276.46;
    $("#famLbl").textContent = p.ad + " · " + tipAd(tip) + " · " + modTxt();
    if (!h) {
      $("#famVerdict").className = "verdict-box bos";
      $("#famTotal").textContent = HAZIR;
      $("#famTotal")._v = undefined;
      $("#famStatus").textContent = "";
      $("#famStatus").hidden = true;
      arc.style.strokeDashoffset = circ;
      $("#covPct").textContent = "–";
      $("#famKira").hidden = true;
      $("#famEv").textContent = "";
      $("#famBars").innerHTML = '<p class="bos-not">' + HAZIR + ". Bu hane tipi için kalem dökümü henüz veride yok.</p>";
      return;
    }
    var need = gerekli(h);
    var inc = fam.income || 0;
    var diff = inc - need;
    var cls = diff >= 0 ? "ok" : inc / need >= 0.9 ? "mid" : "no";
    arc.style.strokeDashoffset = (circ * (1 - Math.min(1, inc / need))).toFixed(1);
    arc.style.stroke = cls === "ok" ? "var(--good)" : cls === "mid" ? "var(--warn)" : "var(--bad)";
    $("#covPct").textContent = "%" + Math.min(999, Math.round((inc / need) * 100));
    G.rollTL($("#famTotal"), need);
    $("#famVerdict").className = "verdict-box " + cls;
    var st = $("#famStatus");
    st.hidden = false;
    st.textContent = diff >= 0 ? "✓ " + G.tlp(diff) + " artıyor" : G.tlp(-diff) + " eksik";
    st.className = "v-pill " + cls;

    if (p.kira_kaynagi === "model") {
      $("#famKira").hidden = false;
      $("#famKira").innerHTML = "<b>Tahmini kira (model).</b> Bu ilde TCMB kira verisi yok; %90 aralığına göre net " +
        G.tlp(h.net_alt90) + " – " + G.tlp(h.net_ust90) + ".";
    } else $("#famKira").hidden = true;
    $("#famEv").textContent = "Ev: " + h.ev.oda_tipi + ", " + G.tl(h.ev.m2) + " m²";
    $("#famBars").innerHTML = G.kalemCubuk(h);
  }

  /* ---------- 02 Görüşmede alt sınır ---------- */
  var job = { city: "06", tip: "y1c0" };
  function renderJob() {
    var p = G.il(job.city);
    var h = G.hane(p, job.tip);
    $("#jobBandK").textContent = p.ad + " · " + tipAd(job.tip) + " · aylık en düşük";
    if (!h) {
      $("#jobBand").innerHTML = '<div class="bt-row"><span class="bt-v">' + HAZIR + "</span></div>";
      $("#jobDist").hidden = true;
      $("#mkAsgari").textContent = ""; $("#mkNeed").textContent = "";
      $("#jobPills").innerHTML = "";
      $("#jobScript").textContent = HAZIR + ".";
      return;
    }
    $("#jobDist").hidden = false;
    var iki = G.tipMap[job.tip].yetiskin === 2;
    var html = '<div class="bt-row"><span class="bt-k">Net</span><span class="bt-v" id="jobNet">' + G.tlp(h.net) + "</span></div>" +
      '<div class="bt-row"><span class="bt-k">Brüt, tek gelir</span><span class="bt-v" id="jobBrut">' + G.tlp(h.brut_tek_gelir) + "</span></div>";
    if (iki && typeof h.brut_iki_gelir_kisi_basi === "number")
      html += '<div class="bt-row"><span class="bt-k">Brüt, iki gelirde kişi başı</span><span class="bt-v">' + G.tlp(h.brut_iki_gelir_kisi_basi) + "</span></div>";
    $("#jobBand").innerHTML = html;

    var a = G.meta.asgari_net;
    var maxS = Math.max(h.net, a) * 1.12;
    $("#distNeed").style.left = "0%";
    $("#distNeed").style.width = (h.net / maxS * 100).toFixed(1) + "%";
    $("#distAsgari").style.left = (a / maxS * 100).toFixed(1) + "%";
    $("#mkAsgari").textContent = "Asgari ücret net: " + G.tlp(a);
    $("#mkNeed").textContent = "Gereken net: " + G.tlp(h.net);

    var fn = h.net - a, fb = h.brut_tek_gelir - G.meta.asgari_brut;
    var isaret = function (v) { return (v >= 0 ? "+" : "−") + G.tlp(Math.abs(v)); };
    var pills = [
      "Asgari ücretle fark: " + isaret(fn) + " net, " + isaret(fb) + " brüt",
      "Asgari ücretin %" + Math.round(h.net / a * 100) + "'i",
      "İşveren maliyeti: " + G.tlp(h.isveren_maliyeti_tek)
    ];
    if (p.kira_kaynagi === "model") pills.push("Tahmini kira (model): net " + G.tlp(h.net_alt90) + " – " + G.tlp(h.net_ust90));
    $("#jobPills").innerHTML = pills.map(function (t) { return '<span class="b-pill">' + G.esc(t) + "</span>"; }).join("");

    var kisi = iki && typeof h.brut_iki_gelir_kisi_basi === "number"
      ? " İki yetişkin de çalışıyorsa kişi başı brüt " + G.tlp(h.brut_iki_gelir_kisi_basi) + " yeter." : "";
    $("#jobScript").textContent = "“" + G.loc(p.ad) + " " + tipAd(job.tip).toLocaleLowerCase("tr-TR") +
      " için kira, gıda ve faturaları karşılayan en düşük aylık net gelir " + G.tlp(h.net) +
      " (brüt " + G.tlp(h.brut_tek_gelir) + "). Bu rakamın altındaki bir teklifle temel giderlerimi karşılayamam." + kisi + "”";
  }

  /* ---------- 03 Yöntem, sınırlar, kaynaklar ---------- */
  function renderYontem() {
    var ank = G.il("06").hane.y1c0;
    $("#ytPay").textContent = ank ? "%" + G.ondalik((ank.net / G.kalemToplam(ank) - 1) * 100, 0) : "";
    $("#ytOrtanca").textContent = G.tlp(G.meta.ulusal_ortanca_tek_net);
    var model = G.iller.filter(function (i) { return i.kira_kaynagi === "model"; });
    $("#ytModelSay").textContent = String(model.length);
    $("#modelRows").innerHTML = model.map(function (i) {
      var h = i.hane.y1c0;
      return "<tr><th scope=\"row\">" + G.esc(i.ad) + '<span class="model-rozet">Tahmini kira</span></th>' +
        '<td class="mono">' + (h ? G.tlp(h.net) : "–") + "</td>" +
        '<td class="mono">' + (h ? G.tlp(h.net_alt90) + " – " + G.tlp(h.net_ust90) : "–") + "</td>" +
        "<td>" + G.esc(i.kira_modeli || "model") + "</td></tr>";
    }).join("");
    $("#sinirList").innerHTML = G.meta.sinirlar.map(function (s) { return "<li>" + G.esc(s) + "</li>"; }).join("");
    $("#kaynakList").innerHTML = G.meta.kaynaklar.map(function (k) {
      return '<li><a href="' + G.esc(k.url) + '" rel="noopener" target="_blank">' + G.esc(k.ad) + "</a></li>";
    }).join("");
    $("#veriDonemi").textContent = "Veri dönemi: " + G.meta.veri_donemi + " · üretim: " + G.meta.uretim_tarihi;
  }

  function buildPreviewMap() {
    G.haritaCiz($("#previewMap"), {
      onek: "pv",
      her: function (path, p, il) {
        var h = il && il.hane.y1c0;
        var t = h ? G.dilim(h.net, G.dilimler) : -1;
        path.setAttribute("fill", t >= 0 ? G.DILIM_RENK[t] : "#475569");
        path.setAttribute("stroke", "#091325");
        path.setAttribute("stroke-width", "1");
      }
    });
    var Y = window.G81_YOLLAR, NS = "http://www.w3.org/2000/svg";
    [["van", ".7"], ["tuz", ".6"]].forEach(function (x) {
      var n = document.createElementNS(NS, "path");
      n.setAttribute("d", Y[x[0]]); n.setAttribute("fill", "#091325"); n.setAttribute("opacity", x[1]);
      $("#previewMap").appendChild(n);
    });
  }

  function init() {
    G.ornekUyari();
    spotHazirla();
    buildTicker();
    buildPreviewMap();
    renderYontem();

    var opts = G.alfabe.map(function (p) { return '<option value="' + p.plaka + '">' + G.esc(p.ad) + (p.kira_kaynagi === "model" ? " (tahmini kira)" : "") + "</option>"; }).join("");
    $("#famCity").innerHTML = opts;
    $("#jobCity").innerHTML = opts;
    $("#jobHane").innerHTML = G.meta.hane_tipleri.map(function (t) { return '<option value="' + t.id + '">' + G.esc(t.ad) + "</option>"; }).join("");

    var urlIl = new URLSearchParams(location.search).get("il");
    if (urlIl && G.ilMap[urlIl]) { fam.city = urlIl; job.city = urlIl; }
    $("#famCity").value = fam.city;
    $("#jobCity").value = job.city;
    $("#jobHane").value = job.tip;
    $("#famRange").max = sliderMax();

    $$("#globalGrossToggle button").forEach(function (b) {
      b.addEventListener("click", function () {
        grossMode = b.dataset.gross === "1";
        $$("#globalGrossToggle button").forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); });
        tickHero(); renderFamily();
      });
    });
    $("#famCity").addEventListener("change", function (e) { fam.city = e.target.value; renderFamily(); });
    $$("#adultGroup .seg-btn").forEach(function (b) {
      b.addEventListener("click", function () {
        fam.adults = Number(b.dataset.adults);
        $$("#adultGroup .seg-btn").forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); });
        renderFamily();
      });
    });
    $("#childMinus").addEventListener("click", function () { if (fam.children > 0) { fam.children--; renderFamily(); } });
    $("#childPlus").addEventListener("click", function () { if (fam.children < 4) { fam.children++; renderFamily(); } });
    var syncInc = function (v) { fam.elle = true; fam.income = Math.max(0, Number(v) || 0); renderFamily(); };
    $("#famIncome").addEventListener("input", function (e) { syncInc(e.target.value.replace(/[^0-9]/g, "")); });
    $("#famRange").addEventListener("input", function (e) { syncInc(e.target.value); });

    $("#jobCity").addEventListener("change", function (e) { job.city = e.target.value; renderJob(); });
    $("#jobHane").addEventListener("change", function (e) { job.tip = e.target.value; renderJob(); });
    $("#copyScript").addEventListener("click", function () {
      var txt = $("#jobScript").textContent;
      if (navigator.clipboard) navigator.clipboard.writeText(txt).catch(function () { });
      G.toast("✓ Görüşme ifadesi kopyalandı");
    });

    tickHero();
    if (!G.reduced) setInterval(function () { spI = (spI + 1) % spot.length; tickHero(); }, 3600);
    renderFamily();
    renderJob();

    G.chrome(function (id) {
      fam.city = id; job.city = id;
      $("#famCity").value = id; $("#jobCity").value = id;
      renderFamily(); renderJob();
      $("#gecim").scrollIntoView({ behavior: G.reduced ? "auto" : "smooth" });
      G.toast(G.il(id).ad + " seçildi");
    });
    document.documentElement.setAttribute("data-hazir", "1");
  }

  G.yukle(init);
})();
