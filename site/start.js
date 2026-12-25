// SPDX-License-Identifier: MIT
// Startseite, Karte mit Liste und Diagramme der Befunde: Uhrzeitregler, Straßensuche, Karte zum Verschieben und Vergrößern, Filter, Sortierung.
// Die Seiten stehen fertig im HTML (startseite_bauen.py) und sind auch ohne dieses Skript lesbar. Es liest nur Daten der eigenen Seite, lädt
// höchstens Kacheln des eigenen Kartengrunds (karte/) und speichert nichts.
(function (wurzel) {
  "use strict";
  var LED_B = 17, LED_H = 7;
  var STUFEN = [[10, "dunkelrot"], [7, "rot"], [4, "orange"], [1, "gelb"]];  // stufen.py, docs/stufen.md

  function stufe(v85, limit) {
    if (typeof v85 !== "number" || !limit) { return null; }
    for (var i = 0; i < STUFEN.length; i++) { if (v85 - limit >= STUFEN[i][0]) { return STUFEN[i][1]; } }
    return "gruen";
  }

  function ledPfade(text, muster) {
    var an = {}, start = Math.floor((LED_B - (text.length * 6 - 1)) / 2), pfade = ["", ""];
    text.split("").forEach(function (c, i) {
      for (var k = 0; k < 35; k++) { if (muster[c][k] === "1") { an[(start + i * 6 + k % 5) + "," + Math.floor(k / 5)] = true; } }
    });
    for (var y = 0; y < LED_H; y++) {
      for (var x = 0; x < LED_B; x++) { pfade[an[x + "," + y] ? 0 : 1] += "M" + (4 + x * 10) + " " + (7 + y * 10) + "a4 4 0 1 0 8 0a4 4 0 1 0 -8 0"; }
    }
    return { an: pfade[0], aus: pfade[1] };
  }

  // Straßennamen vergleichbar machen: Groß und klein, Umlaute (auch ae, oe, ue), ß und die Abkürzung „Str.“ spielen keine Rolle
  function norm(s) {
    return String(s).toLowerCase().replace(/ß/g, "ss").replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue")
      .replace(/str(\.|(?=\s|$))/g, "strasse").replace(/[^a-z0-9]+/g, " ").trim();
  }

  function passt(name, frage) {
    var n = norm(name), kompakt = n.replace(/ /g, "");
    return norm(frage).split(" ").every(function (w) { return n.indexOf(w) >= 0 || kompakt.indexOf(w) >= 0; }) || kompakt.indexOf(norm(frage).replace(/ /g, "")) >= 0;
  }

  // Straßen (je Seite eine) zur Suchfrage; Namen, die so beginnen, zuerst
  function suche(messungen, frage, hoechstens) {
    var f = norm(frage), da = {}, out = [];
    if (f.length < 2) { return out; }
    messungen.forEach(function (m) {
      if (passt(m.n, frage)) {
        if (!da[m.s]) { da[m.s] = { s: m.s, n: m.n, limits: [], zahl: 0 }; out.push(da[m.s]); }
        da[m.s].zahl++;
        if (m.l && da[m.s].limits.indexOf(m.l) < 0) { da[m.s].limits.push(m.l); }
      }
    });
    out.sort(function (a, b) { return (norm(a.n).indexOf(f) !== 0) - (norm(b.n).indexOf(f) !== 0) || a.n.localeCompare(b.n, "de"); });
    return out.slice(0, hoechstens);
  }

  // Je Straße ein Punkt: die jüngste Messung der Auswahl, die mitzählt, sonst die jüngste überhaupt (wie startseite_bauen.py: punkte)
  function kartenpunkte(messungen, nummern) {
    var je = {};
    nummern.forEach(function (i) {
      var m = messungen[i], alt = je[m.s] === undefined ? null : messungen[je[m.s]];
      if (m.x === null) { return; }
      if (!alt || (!m.g && alt.g) || (!m.g === !alt.g && m.d > alt.d)) { je[m.s] = i; }
    });
    return Object.keys(je).map(function (s) { return je[s]; });
  }

  function naechster(punkte, x, y, weit) {
    var bester = null, d = weit * weit;
    punkte.forEach(function (p) {
      var q = (p.x - x) * (p.x - x) + (p.y - y) * (p.y - y);
      if (q <= d) { d = q; bester = p; }
    });
    return bester;
  }

  function prozent(x) {
    var r = Math.round(x);
    return ((r === 100 && x < 100) || (r === 0 && x > 0) ? x.toFixed(1).replace(".", ",") : String(r)) + "\u00a0%";
  }

  function vorzeichen(d) { return d > 0 ? "+" + d : d < 0 ? "\u2212" + (-d) : "0"; }

  var api = { stufe: stufe, ledPfade: ledPfade, norm: norm, passt: passt, suche: suche, kartenpunkte: kartenpunkte, naechster: naechster, prozent: prozent, vorzeichen: vorzeichen };
  if (typeof module !== "undefined" && module.exports) { module.exports = api; }
  var doc = wurzel.document;
  if (!doc) { return; }

  // ---------------------------------------------------------------- Hinweis am Zeiger, für alle Elemente mit data-tipp
  var tipp = doc.createElement("div");
  tipp.className = "tipp";
  tipp.hidden = true;
  tipp.setAttribute("aria-hidden", "true");
  doc.body.appendChild(tipp);
  function zeigeTipp(text, x, y) {
    tipp.textContent = text;
    tipp.hidden = false;
    var r = tipp.getBoundingClientRect();
    tipp.style.left = Math.max(6, Math.min(x + 14, doc.documentElement.clientWidth - r.width - 6)) + "px";
    tipp.style.top = (y - r.height - 12 > 6 ? y - r.height - 12 : y + 18) + "px";
  }
  doc.addEventListener("pointermove", function (ev) {
    var z = ev.target.closest ? ev.target.closest("[data-tipp]") : null;
    if (z) { zeigeTipp(z.getAttribute("data-tipp"), ev.clientX, ev.clientY); } else if (!(ev.target.closest && ev.target.closest(".stadtkarte"))) { tipp.hidden = true; }
  });
  doc.addEventListener("focusin", function (ev) {
    var z = ev.target.closest ? ev.target.closest("a[data-tipp]") : null;
    if (!z) { tipp.hidden = true; return; }
    var r = z.getBoundingClientRect();
    zeigeTipp(z.getAttribute("data-tipp"), r.left, r.top);
  });
  doc.addEventListener("scroll", function () { tipp.hidden = true; }, { passive: true });
  doc.addEventListener("keydown", function (ev) { if (ev.key === "Escape") { tipp.hidden = true; } });

  var quelle = doc.getElementById("start-daten");
  if (!quelle) { return; }
  var D = JSON.parse(quelle.textContent), M = D.m;

  // ---------------------------------------------------------------- Display mit Uhrzeit
  var anzeige = doc.querySelector("[data-display]");
  if (anzeige) {
    var regler = anzeige.querySelector("input"), saeulen = anzeige.querySelectorAll(".stunden span"), satz = anzeige.querySelector("p strong");
    var stelle = function (h) {
      var wert = String(Math.round(D.std[h] || 0)), p = ledPfade(wert + "%", D.led);
      anzeige.querySelector(".led-an").setAttribute("d", p.an);
      anzeige.querySelector(".led-aus").setAttribute("d", p.aus);
      anzeige.querySelector("svg").setAttribute("aria-label", wert + " Prozent");
      satz.textContent = "zwischen " + h + " und " + (h + 1) + " Uhr";
      regler.value = h;
      regler.setAttribute("aria-valuetext", h + " bis " + (h + 1) + " Uhr: " + wert + " Prozent");
      for (var i = 0; i < saeulen.length; i++) { saeulen[i].className = i === h ? "an" : ""; }
    };
    regler.hidden = false;
    regler.addEventListener("input", function () { stelle(+regler.value); });
    anzeige.querySelector(".stunden").addEventListener("click", function (ev) {
      var r = this.getBoundingClientRect();
      stelle(Math.max(0, Math.min(23, Math.floor(24 * (ev.clientX - r.left) / r.width))));
    });
    stelle(new Date().getHours());
  }

  // ---------------------------------------------------------------- Straßensuche
  var formular = doc.querySelector("[data-suche]");
  if (formular) {
    var feld = formular.querySelector("input"), treffer = formular.querySelector(".treffer"), meldung = formular.querySelector("[role=status]");
    var zeigeTreffer = function () {
      var t = suche(M, feld.value, 6);
      treffer.textContent = "";
      t.forEach(function (x) {
        var li = doc.createElement("li"), a = doc.createElement("a"), n = doc.createElement("strong"), l = doc.createElement("span");
        a.href = "standorte/" + x.s + ".html";
        n.textContent = x.n;
        l.textContent = x.limits.length ? "Tempo " + x.limits.sort(function (p, q) { return p - q; }).join(" und ") : "";
        a.appendChild(n);
        a.appendChild(l);
        li.appendChild(a);
        treffer.appendChild(li);
      });
      treffer.hidden = !t.length;
      meldung.textContent = norm(feld.value).length < 2 ? "" : t.length ? t.length + (t.length === 1 ? " Straße gefunden" : t.length === 6 ? " Straßen gefunden, Eingabetaste zeigt alle" : " Straßen gefunden") :
        "Dort hat noch kein Display gemessen, oder der Name ist anders geschrieben.";
    };
    feld.addEventListener("input", zeigeTreffer);
    formular.addEventListener("submit", function (ev) {
      var t = suche(M, feld.value, 2);
      if (t.length === 1) { ev.preventDefault(); wurzel.location.href = "standorte/" + t[0].s + ".html"; }
    });
    formular.addEventListener("keydown", function (ev) {
      var links = Array.prototype.slice.call(treffer.querySelectorAll("a")), i = links.indexOf(doc.activeElement);
      if (ev.key === "ArrowDown" && links.length) { ev.preventDefault(); links[Math.min(i + 1, links.length - 1)].focus(); }
      if (ev.key === "ArrowUp" && i >= 0) { ev.preventDefault(); (i ? links[i - 1] : feld).focus(); }
      if (ev.key === "Escape") { treffer.hidden = true; feld.focus(); }
    });
    if (feld.value) { zeigeTreffer(); }  // zurück im Browser
  }

  // ---------------------------------------------------------------- Karte
  var kasten = doc.querySelector("[data-karte]");
  if (!kasten) { return; }
  var svg = kasten.querySelector(".stadtkarte"), orte = svg.querySelector(".orte"), kreis = svg.querySelector(".ort-kreis"), kacheln = svg.querySelector(".kacheln"), namen = Array.prototype.slice.call(svg.querySelectorAll(".namen text"));
  var tafel = kasten.querySelector("[data-tafel]"), SVGNS = "http://www.w3.org/2000/svg";
  var anfang = svg.getAttribute("viewBox").split(" ").map(Number), sicht = anfang.slice(), zoom = 1, ZOOM_MAX = 10;
  var zeit = "alle", nummern = M.map(function (_, i) { return i; }), gewaehlt = null, punkte = [], kachelDa = {};

  function massstab() {  // Bildpunkte je Einheit
    var r = svg.getBoundingClientRect();
    return Math.min(r.width / sicht[2], r.height / sicht[3]) || 0.5;
  }
  function nachEinheiten(x, y) {
    var r = svg.getBoundingClientRect(), m = massstab();
    return { x: sicht[0] + sicht[2] / 2 + (x - r.left - r.width / 2) / m, y: sicht[1] + sicht[3] / 2 + (y - r.top - r.height / 2) / m };
  }
  function werte(m) { return m.z[zeit] || null; }

  function groessen() {
    var m = massstab();
    punkte.forEach(function (p) {
      var c = p.a.querySelector("circle"), an = p.nr === gewaehlt;
      c.setAttribute("r", ((an ? 11 : 8) / m).toFixed(2));
      c.style.strokeWidth = ((p.a.classList.contains("ungenau") ? 4 : an ? 3 : 2) / m).toFixed(2);
    });
    namen.forEach(function (t) { t.setAttribute("font-size", (Math.min(1.25, 0.72 + 0.03 * t.getAttribute("data-groesse") / 14 + 0.12 * zoom) * t.getAttribute("data-groesse") * 0.95 / m).toFixed(2)); });
  }

  function ladeKacheln() {
    if (zoom < 2) { return; }
    var r = svg.getBoundingClientRect(), a = nachEinheiten(r.left, r.top), b = nachEinheiten(r.right, r.bottom), g = D.kachel;
    D.kacheln.forEach(function (k) {
      var name = "k-" + k[0] + "-" + k[1];
      if (kachelDa[name] || (k[0] + 1) * g < a.x || k[0] * g > b.x || (k[1] + 1) * g < a.y || k[1] * g > b.y) { return; }
      var bild = doc.createElementNS(SVGNS, "image");
      bild.setAttribute("href", "karte/" + name + ".svg");
      bild.setAttribute("x", k[0] * g);
      bild.setAttribute("y", k[1] * g);
      bild.setAttribute("width", g);
      bild.setAttribute("height", g);
      kacheln.appendChild(bild);
      kachelDa[name] = true;
    });
  }

  function setzeSicht(mx, my, z) {
    zoom = Math.max(1, Math.min(ZOOM_MAX, z));
    sicht[2] = anfang[2] / zoom;
    sicht[3] = anfang[3] / zoom;
    if (zoom === 1) { mx = anfang[0] + anfang[2] / 2; my = anfang[1] + anfang[3] / 2; }
    sicht[0] = Math.max(anfang[0] - 200, Math.min(anfang[0] + anfang[2] + 200, mx)) - sicht[2] / 2;
    sicht[1] = Math.max(anfang[1], Math.min(anfang[1] + anfang[3], my)) - sicht[3] / 2;
    svg.setAttribute("viewBox", sicht.map(function (v) { return v.toFixed(2); }).join(" "));
    svg.classList.toggle("nah", zoom > 1);
    knoepfe[0].disabled = zoom >= ZOOM_MAX;
    knoepfe[1].disabled = zoom <= 1;
    ladeKacheln();
    groessen();
  }
  function mitte() { return [sicht[0] + sicht[2] / 2, sicht[1] + sicht[3] / 2]; }
  function zoomeBei(x, y, faktor) {  // der Ort unter dem Zeiger bleibt stehen
    var p = nachEinheiten(x, y), c = mitte(), f = Math.max(1, Math.min(ZOOM_MAX, zoom * faktor)) / zoom;
    setzeSicht(p.x + (c[0] - p.x) / f, p.y + (c[1] - p.y) / f, zoom * f);
  }

  function zeichnePunkte() {
    var zahl = { ohne: 0 };
    orte.textContent = "";
    punkte = kartenpunkte(M, nummern).map(function (i) {
      var m = M[i], w = werte(m), s = m.g || !w ? null : stufe(w[0], m.l);
      zahl[s || "ohne"] = (zahl[s || "ohne"] || 0) + 1;
      return { nr: i, x: m.x, y: m.y, s: s };
    });
    var rang = [null, "gruen", "gelb", "orange", "rot", "dunkelrot"];
    punkte.sort(function (a, b) { return (a.nr === gewaehlt) - (b.nr === gewaehlt) || rang.indexOf(a.s) - rang.indexOf(b.s) || a.nr - b.nr; });
    punkte.forEach(function (p) {
      var m = M[p.nr], w = werte(m), a = doc.createElementNS(SVGNS, "a"), c = doc.createElementNS(SVGNS, "circle");
      a.setAttribute("href", "standorte/" + m.s + ".html#" + m.i);
      a.setAttribute("class", "ort " + (p.s || "ohne") + (m.u > 100 ? " ungenau" : "") + (p.nr === gewaehlt ? " an" : ""));
      p.text = m.n + ", Tempo " + m.l + (w ? ", V85 " + w[0] + " km/h" : "");
      a.setAttribute("aria-label", p.text);
      a.addEventListener("click", function (ev) {
        if (ev.ctrlKey || ev.metaKey || ev.shiftKey) { return; }
        ev.preventDefault();
        if (!gezogen) { waehle(p.nr); }
      });
      a.addEventListener("focus", function () { if (a.matches(":focus-visible")) { waehle(p.nr, true); } });
      c.setAttribute("cx", m.x);
      c.setAttribute("cy", m.y);
      a.appendChild(c);
      orte.appendChild(a);
      p.a = a;
    });
    kasten.querySelectorAll("[data-anzahl]").forEach(function (x) { x.textContent = zahl[x.getAttribute("data-anzahl")] || 0; });
    groessen();
  }

  function feldText(name, text) { tafel.querySelector('[data-feld="' + name + '"]').textContent = text; }
  function fuelleTafel() {
    var m = M[gewaehlt], w = werte(m);
    var andere = M.filter(function (x) { return x.s === m.s; }).length - 1, hinweise = [];
    feldText("zeitraum", m.v + " bis " + m.b);
    feldText("name", m.n + (m.r ? " (Richtung " + m.r + ")" : ""));
    feldText("limit", m.l ? m.l + "\u00a0km/h" : "–");
    feldText("v85", w ? w[0] + "\u00a0km/h" : "–");
    feldText("quote", w && w[1] !== null ? prozent(w[1]) : "–");
    if (m.g) { hinweise.push("Zählt in der Übersicht nicht mit: " + m.g + "."); }
    if (m.q) { hinweise.push("Das Gerät zeichnete erst ab dem Tempolimit auf. Wie viele es einhielten, ist nicht bekannt."); }
    if (m.u > 100) { hinweise.push("Lage geschätzt, auf etwa " + m.u + "\u00a0m genau."); }
    if (andere) { hinweise.push(andere === 1 ? "In dieser Straße gibt es eine weitere Messung." : "In dieser Straße gibt es " + andere + " weitere Messungen."); }
    feldText("hinweis", hinweise.join(" "));
    tafel.querySelector('[data-feld="link"]').setAttribute("href", "standorte/" + m.s + ".html#" + m.i);
  }
  function waehle(nr, leise) {
    gewaehlt = nr;
    var m = M[nr];
    punkte.forEach(function (p) { p.a.classList.toggle("an", p.nr === nr); });
    var p = punkte.filter(function (q) { return q.nr === nr; })[0];
    if (p && !leise) { orte.appendChild(p.a); }  // nach oben; nicht beim Durchgehen mit der Tastatur, das änderte die Reihenfolge
    kreis.setAttribute("cx", m.x || 0);
    kreis.setAttribute("cy", m.y || 0);
    kreis.setAttribute("r", m.x !== null && m.u > 30 ? m.u / D.meter : 0);
    groessen();
    fuelleTafel();
    markiereZeile();
  }

  // Verschieben und Vergrößern: Maus zieht; auf dem Handy verschieben zwei Finger (und einer, wenn vergrößert ist), sonst rollt die Seite
  var zeiger = {}, gezogen = false, startPunkt = null;
  function finger() { return Object.keys(zeiger).map(function (k) { return zeiger[k]; }); }
  svg.addEventListener("pointerdown", function (ev) {
    if (ev.pointerType === "mouse" && ev.button !== 0) { return; }
    zeiger[ev.pointerId] = { x: ev.clientX, y: ev.clientY };
    if (finger().length === 1) { gezogen = false; startPunkt = { x: ev.clientX, y: ev.clientY }; }
  });
  svg.addEventListener("pointermove", function (ev) {
    var alt = zeiger[ev.pointerId];
    if (!alt) {
      if (ev.pointerType === "mouse") {
        var q = nachEinheiten(ev.clientX, ev.clientY), n = naechster(punkte, q.x, q.y, 14 / massstab());
        svg.classList.toggle("trifft", !!n);
        if (n) { zeigeTipp(n.text, ev.clientX, ev.clientY); } else { tipp.hidden = true; }
      }
      return;
    }
    var f = finger();
    if (f.length === 1 && Math.abs(ev.clientX - startPunkt.x) + Math.abs(ev.clientY - startPunkt.y) < 6 && !gezogen) { return; }
    if (!gezogen) { gezogen = true; tipp.hidden = true; try { svg.setPointerCapture(ev.pointerId); } catch (fehler) { /* ohne Fang weiter */ } }
    var vorher = f.length > 1 ? { x: (f[0].x + f[1].x) / 2, y: (f[0].y + f[1].y) / 2, d: Math.hypot(f[0].x - f[1].x, f[0].y - f[1].y) } : { x: alt.x, y: alt.y };
    alt.x = ev.clientX;
    alt.y = ev.clientY;
    var nachher = f.length > 1 ? { x: (f[0].x + f[1].x) / 2, y: (f[0].y + f[1].y) / 2, d: Math.hypot(f[0].x - f[1].x, f[0].y - f[1].y) } : { x: alt.x, y: alt.y };
    var c = mitte(), ma = massstab();
    setzeSicht(c[0] - (nachher.x - vorher.x) / ma, c[1] - (nachher.y - vorher.y) / ma, zoom);
    if (f.length > 1 && vorher.d > 10) { zoomeBei(nachher.x, nachher.y, nachher.d / vorher.d); }
  });
  function los(ev) {
    delete zeiger[ev.pointerId];
    if (ev.type === "pointerup" && !gezogen && !(ev.target.closest && ev.target.closest("a"))) {  // knapp daneben getippt: den nächsten Punkt nehmen
      var q = nachEinheiten(ev.clientX, ev.clientY), n = naechster(punkte, q.x, q.y, 22 / massstab());
      if (n) { waehle(n.nr); }
    }
    wurzel.setTimeout(function () { if (!finger().length) { gezogen = false; } }, 0);
  }
  svg.addEventListener("pointerup", los);
  svg.addEventListener("pointercancel", los);
  svg.addEventListener("pointerleave", function () { tipp.hidden = true; });
  svg.addEventListener("dragstart", function (ev) { ev.preventDefault(); });
  svg.addEventListener("dblclick", function (ev) { ev.preventDefault(); zoomeBei(ev.clientX, ev.clientY, 2); });
  svg.addEventListener("wheel", function (ev) {  // nur mit Strg (so melden sich auch Gesten auf dem Touchpad), sonst rollt die Seite
    if (ev.ctrlKey) { ev.preventDefault(); zoomeBei(ev.clientX, ev.clientY, Math.pow(1.0025, -ev.deltaY)); }
  }, { passive: false });
  var leiste = kasten.querySelector(".zoom"), knoepfe = leiste.querySelectorAll("button");
  leiste.hidden = false;
  leiste.addEventListener("click", function (ev) {
    var b = ev.target.closest("button"), c = mitte(), m = gewaehlt === null ? null : M[gewaehlt];
    if (!b) { return; }
    if (b.getAttribute("data-zoom") === "1") { setzeSicht(zoom === 1 && m && m.x ? m.x : c[0], zoom === 1 && m && m.y ? m.y : c[1], zoom * 1.8); } else { setzeSicht(c[0], c[1], zoom / 1.8); }
  });
  wurzel.addEventListener("resize", groessen);

  // ---------------------------------------------------------------- Tageszeit (Startseite: Knöpfe)
  var zeitKnoepfe = doc.querySelector("[data-zeiten]");
  if (zeitKnoepfe) {
    zeitKnoepfe.hidden = false;
    zeitKnoepfe.addEventListener("click", function (ev) {
      var b = ev.target.closest("button");
      if (!b) { return; }
      zeit = b.getAttribute("data-zeit");
      zeitKnoepfe.querySelectorAll("button").forEach(function (x) { x.setAttribute("aria-pressed", String(x === b)); });
      zeichnePunkte();
      waehle(gewaehlt);
    });
  }

  // ---------------------------------------------------------------- Filter und Liste (karte.html)
  var tabelle = doc.querySelector("[data-liste]"), filter = doc.querySelector("[data-filterleiste]"), zeilen = [];
  function markiereZeile() {
    zeilen.forEach(function (z) { z.tr.classList.toggle("an", z.nr === gewaehlt); });
  }
  function zahl(x, stellen) { return x.toLocaleString("de-DE", { maximumFractionDigits: stellen || 0 }); }
  if (tabelle && filter) {
    var koerper = tabelle.querySelector("tbody"), spalten = Array.prototype.slice.call(tabelle.querySelectorAll("th[data-spalte]")), ordnung = ["name", 1];
    zeilen = Array.prototype.map.call(koerper.rows, function (tr) { return { tr: tr, nr: +tr.getAttribute("data-nr") }; });
    var wert = function (m, spalte) {
      var w = werte(m);
      if (spalte === "name") { return norm(m.n); }
      if (spalte === "limit") { return m.l; }
      if (spalte === "bis") { return m.d; }
      if (!w) { return null; }
      return spalte === "v85" ? w[0] : spalte === "abstand" ? w[0] - m.l : spalte === "quote" ? w[1] : w[2];
    };
    var sortiere = function () {
      zeilen.sort(function (a, b) {
        var x = M[a.nr], y = M[b.nr], p = wert(x, ordnung[0]), q = wert(y, ordnung[0]);
        if (!x.g !== !y.g && ordnung[0] !== "name" && ordnung[0] !== "bis") { return x.g ? 1 : -1; }  // was nicht mitzählt, steht unten
        if (p === null || q === null) { return (p === null) - (q === null); }
        return (p < q ? -1 : p > q ? 1 : 0) * ordnung[1] || a.nr - b.nr;
      });
      zeilen.forEach(function (z) { koerper.appendChild(z.tr); });
      spalten.forEach(function (th) {
        if (th.getAttribute("data-spalte") === ordnung[0]) { th.setAttribute("aria-sort", ordnung[1] > 0 ? "ascending" : "descending"); } else { th.removeAttribute("aria-sort"); }
      });
    };
    var fuelleZeilen = function () {
      zeilen.forEach(function (z) {
        var m = M[z.nr], w = werte(m), c = z.tr.cells, s = m.g || !w ? null : stufe(w[0], m.l);
        c[2].textContent = w ? w[0] : "–";
        c[2].className = "num" + (s ? " v85-" + s : "");
        c[3].textContent = w && m.l ? vorzeichen(w[0] - m.l) : "–";
        c[4].textContent = w && w[1] !== null ? prozent(w[1]) : "–";
        c[5].textContent = w && w[2] !== null ? zahl(w[2]) : "–";
      });
    };
    var merkeAdresse = function () {
      var t = [];
      ["q", "limit", "zeit"].forEach(function (n) { var v = filter.elements[n].value; if (v && v !== "alle") { t.push(n + "=" + encodeURIComponent(v)); } });
      if (ordnung[0] !== "name" || ordnung[1] < 0) { t.push("sort=" + ordnung[0] + (ordnung[1] < 0 ? "" : "-auf")); }
      try { wurzel.history.replaceState(null, "", wurzel.location.pathname + (t.length ? "?" + t.join("&") : "") + wurzel.location.hash); } catch (fehler) { /* file:// */ }
    };
    var anwenden = function () {
      var q = filter.elements.q.value, l = filter.elements.limit.value;
      zeit = filter.elements.zeit.value;
      nummern = M.map(function (_, i) { return i; }).filter(function (i) { return (!norm(q) || passt(M[i].n, q)) && (!l || M[i].l === +l); });
      var da = {};
      nummern.forEach(function (i) { da[i] = true; });
      zeilen.forEach(function (z) { z.tr.hidden = !da[z.nr]; });
      fuelleZeilen();
      sortiere();
      zeichnePunkte();
      if (nummern.length && !da[gewaehlt]) { waehle(kartenpunkte(M, nummern)[0] || nummern[0]); } else { waehle(gewaehlt); }
      var n = nummern.length;
      filter.querySelector("[data-status]").textContent = n === M.length ? "" : n ? n + (n === 1 ? " Messung" : " Messungen") : "Keine Messung passt zu dieser Auswahl.";
      merkeAdresse();
    };
    spalten.forEach(function (th) {
      var b = doc.createElement("button");
      b.type = "button";
      b.textContent = th.textContent;
      th.textContent = "";
      th.appendChild(b);
      b.addEventListener("click", function () {
        var s = th.getAttribute("data-spalte");
        ordnung = ordnung[0] === s ? [s, -ordnung[1]] : [s, s === "name" || s === "limit" ? 1 : -1];
        sortiere();
        merkeAdresse();
      });
    });
    koerper.addEventListener("click", function (ev) {
      var tr = ev.target.closest("tr");
      if (tr && !ev.target.closest("a")) { waehle(+tr.getAttribute("data-nr")); }
    });
    var p = new URLSearchParams(wurzel.location.search);
    if (p.get("q")) { filter.elements.q.value = p.get("q"); }
    ["limit", "zeit"].forEach(function (n) {
      var v = p.get(n);
      if (v && filter.elements[n].querySelector('option[value="' + v.replace(/[^a-z0-9]/g, "") + '"]')) { filter.elements[n].value = v; }
    });
    var so = /^([a-z0-9]+)(-auf)?$/.exec(p.get("sort") || "");
    if (so && spalten.some(function (th) { return th.getAttribute("data-spalte") === so[1]; })) { ordnung = [so[1], so[2] ? 1 : -1]; }
    filter.hidden = false;
    filter.addEventListener("input", anwenden);
    filter.addEventListener("submit", function (ev) { ev.preventDefault(); });
  }

  // Start: die Messung, die schon in der Tafel steht
  var link = tafel.querySelector('[data-feld="link"]').getAttribute("href").split("#")[1];
  gewaehlt = M.map(function (m) { return m.i; }).indexOf(link);
  setzeSicht(0, 0, 1);
  if (tabelle && filter) { anwenden(); } else { zeichnePunkte(); waehle(gewaehlt); }
  wurzel.setTimeout(groessen, 300);
})(typeof window !== "undefined" ? window : this);
