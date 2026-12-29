// SPDX-License-Identifier: MIT
// Startseite, Karte mit Liste und Diagramme der Befunde: Uhrzeitregler, Straßensuche, Karte zum Verschieben und Vergrößern, Filter, Sortierung.
// Die Seiten stehen fertig im HTML (startseite_bauen.py) und sind auch ohne dieses Skript lesbar. Es liest nur Daten der eigenen Seite und
// speichert nichts. Das Verschieben und Vergrößern der Karte steht in site/karte.js.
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

  // Straßennamen vergleichbar machen: Groß und klein, Umlaute (auch ae, oe, ue), ß, „Str.“ und „Sankt“ spielen keine Rolle (wie ortsverzeichnis.py: norm)
  function norm(s) {
    return String(s).toLowerCase().replace(/ß/g, "ss").replace(/ä/g, "ae").replace(/ö/g, "oe").replace(/ü/g, "ue")
      .replace(/str(\.|(?=\s|$))/g, "strasse").replace(/\bsankt\b/g, "st").replace(/[^a-z0-9]+/g, " ").trim();
  }

  function passt(name, frage) {
    var n = norm(name), kompakt = n.replace(/ /g, "");
    return norm(frage).split(" ").every(function (w) { return n.indexOf(w) >= 0 || kompakt.indexOf(w) >= 0; }) || kompakt.indexOf(norm(frage).replace(/ /g, "")) >= 0;
  }

  // Straßen (je Seite eine) zur Suchfrage, mit den Nummern ihrer Messungen, die neueste zuerst; Namen, die so beginnen, zuerst
  function suche(messungen, frage, hoechstens) {
    var f = norm(frage), da = {}, out = [];
    if (f.length < 2) { return out; }
    messungen.forEach(function (m, i) {
      if (passt(m.n, frage)) {
        if (!da[m.s]) { da[m.s] = { s: m.s, n: m.n, limits: [], nr: [] }; out.push(da[m.s]); }
        da[m.s].nr.push(i);
        if (m.l && da[m.s].limits.indexOf(m.l) < 0) { da[m.s].limits.push(m.l); }
      }
    });
    out.forEach(function (x) { x.nr.sort(function (a, b) { return messungen[a].d < messungen[b].d ? 1 : messungen[a].d > messungen[b].d ? -1 : a - b; }); });
    out.sort(function (a, b) { return (norm(a.n).indexOf(f) !== 0) - (norm(b.n).indexOf(f) !== 0) || a.n.localeCompare(b.n, "de"); });
    return out.slice(0, hoechstens);
  }

  // Größere Nachsicht, wenn sonst nichts passt: Umlaute ohne Punkte, doppelte Buchstaben, Leerzeichen
  function grob(s) { return norm(s).replace(/([aou])e/g, "$1").replace(/(.)\1/g, "$1").replace(/ /g, ""); }

  // Tippfehler zwischen der Frage und dem Anfang des Namens (Levenshtein); der Rest des Namens zählt nicht
  function fehler(frage, name) {
    var alt = [], neu, i, j;
    for (j = 0; j <= name.length; j++) { alt.push(j); }
    for (i = 1; i <= frage.length; i++) {
      neu = [i];
      for (j = 1; j <= name.length; j++) { neu.push(Math.min(alt[j] + 1, neu[j - 1] + 1, alt[j - 1] + (frage[i - 1] === name[j - 1] ? 0 : 1))); }
      alt = neu;
    }
    return Math.min.apply(null, alt);
  }

  // Suche über alles: gemessene Straßen, Stadtteile und Ortslagen, Straßen ohne Messung (suche.json, ortsverzeichnis.py; null, solange es nicht geladen ist).
  // Ergebnis: [{art: "messung" | "ort" | "strasse", n: Name, x: Eintrag}], das Genaueste zuerst; ungefaehr: nichts passte genau.
  function sucheAlles(messungen, verzeichnis, frage, hoechstens) {
    var f = norm(frage), alle = [], V = verzeichnis || { orte: [], strassen: [] };
    if (f.length < 2) { return { treffer: [], ungefaehr: false }; }
    suche(messungen, frage, 99).forEach(function (x) { alle.push({ art: "messung", n: x.n, x: x }); });
    var sammle = function (gut) {
      V.orte.forEach(function (o) { if ([o[0]].concat(o[5]).some(gut)) { alle.push({ art: "ort", n: o[0], x: o }); } });
      V.strassen.forEach(function (s) { if (gut(s[0])) { alle.push({ art: "strasse", n: s[0], x: s }); } });
    };
    sammle(function (n) { return passt(n, frage); });
    var ungefaehr = !alle.length;
    if (ungefaehr && f.length >= 4) {
      var g = grob(frage), erlaubt = g.length < 5 ? 0 : g.length < 9 ? 1 : 2, aehnlich = function (n) { return grob(n).indexOf(g) >= 0 || fehler(g, grob(n)) <= erlaubt; }, da = {};
      messungen.forEach(function (m) { if (!da[m.s] && aehnlich(m.n)) { da[m.s] = true; alle.push({ art: "messung", n: m.n, x: suche(messungen, m.n, 99).filter(function (y) { return y.s === m.s; })[0] }); } });
      sammle(aehnlich);
      var guete = function (t) { return fehler(g, grob(t.n)); };
      alle.sort(function (a, b) { return guete(a) - guete(b); });
      return { treffer: alle.slice(0, hoechstens), ungefaehr: true };
    }
    var arten = ["messung", "ort", "strasse"], rang = function (t) {
      var n = norm(t.n);
      return (n === f || n === f + "strasse" || n === f + " strasse" ? 0 : n.indexOf(f) === 0 ? 10 : 20) + arten.indexOf(t.art);
    };
    alle.sort(function (a, b) { return rang(a) - rang(b) || a.n.localeCompare(b.n, "de"); });
    return { treffer: alle.slice(0, hoechstens), ungefaehr: false };
  }

  // Bei welchen Treffern stehen die Messungen einzeln darunter: bei Straßen mit mehreren, von oben an, solange die Liste höchstens platz Zeilen hat
  function einzeln(treffer, platz) {
    var frei = platz - treffer.length, voll = false;
    return treffer.map(function (t) {
      var n = t.art === "messung" ? t.x.nr.length : 0;
      if (n < 2) { return false; }
      if (n > frei) { voll = true; }
      if (!voll) { frei -= n; }
      return !voll;
    });
  }

  // Passt eine Messung zur Frage: unter ihrer Straße oder unter ihrem Stadtteil oder Ort
  function passtMessung(m, frage) {
    return passt(m.n, frage) || (m.o || []).some(function (o) { return passt(o, frage); });
  }

  // Abstand aus suche.json (in 100 m) als Text
  function abstandText(hundert) { return hundert < 10 ? "etwa " + hundert * 100 + "\u00a0m" : "etwa " + (hundert / 10).toFixed(1).replace(".", ",") + "\u00a0km"; }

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

  var api = { stufe: stufe, ledPfade: ledPfade, norm: norm, passt: passt, suche: suche, sucheAlles: sucheAlles, einzeln: einzeln, passtMessung: passtMessung, abstandText: abstandText, kartenpunkte: kartenpunkte, naechster: naechster, prozent: prozent, vorzeichen: vorzeichen };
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

  // ---------------------------------------------------------------- Verzeichnis aller Straßen; wird erst geladen, wenn jemand sucht
  var verzeichnis = null, unterwegs = null;
  function ladeVerzeichnis() {
    if (!unterwegs) {
      unterwegs = wurzel.fetch("suche.json").then(function (a) { if (!a.ok) { throw new Error(a.status); } return a.json(); })
        .then(function (d) { verzeichnis = d; }).catch(function () { /* ohne Verzeichnis findet die Suche nur gemessene Straßen */ });
    }
    return unterwegs;
  }
  function el(name, text, klasse) {
    var x = doc.createElement(name);
    if (text) { x.textContent = text; }
    if (klasse) { x.className = klasse; }
    return x;
  }

  // Straße oder Ort ohne eigene Messung: die nächsten Messstellen und der Weg zu einer Messung
  var kasten0 = doc.querySelector("[data-ungemessen]");
  function zeigeUngemessen(t) {
    if (!kasten0) { return; }
    kasten0.textContent = "";
    kasten0.hidden = !t;
    if (!t) { return; }
    var strasse = t.art === "strasse", bezirke = (t.x[2] || []).filter(Boolean), nah = strasse ? t.x[3] : t.x[4], wo = strasse ? t.x[1].join(" und ") : t.x[1];
    var titel = el("p"), liste = el("ul", "", "treffer");
    titel.appendChild(el("strong", t.n));
    titel.appendChild(doc.createTextNode(" (" + wo + "): Hier hat noch kein Display gemessen. Am nächsten " + (nah.length === 1 ? "liegt:" : "liegen:")));
    nah.forEach(function (p) {
      var seite = verzeichnis.seiten[p[0]], i = kartenpunkte(M, M.map(function (_, k) { return k; }).filter(function (k) { return M[k].s === seite; }))[0], m = M[i];
      if (!m) { return; }
      var w = m.z.alle, li = el("li"), a = el("a"), links = el("span", "", "name"), s = m.g || !w ? null : stufe(w[0], m.l);
      a.href = "standorte/" + m.s + ".html";
      links.appendChild(el("span", "", "punkt " + (s || "ohne")));
      links.appendChild(el("strong", m.n));
      a.appendChild(links);
      a.appendChild(el("span", abstandText(p[1])));
      li.appendChild(a);
      liste.appendChild(li);
    });
    var weg = el("p"), v = el("a", "So lässt sich eine Messung vorschlagen");
    v.href = "messung-vorschlagen.html" + (bezirke.length ? "#bezirk-" + bezirke[0].toLowerCase() : "");
    weg.appendChild(doc.createTextNode(bezirke.length ? "Zuständig " + (bezirke.length > 1 ? "sind die Bezirksausschüsse " : "ist der Bezirksausschuss ") +
      bezirke.map(function (b) { return b + " (" + verzeichnis.bezirke[b] + ")"; }).join(" und ") + ". " : ""));
    weg.appendChild(v);
    kasten0.appendChild(titel);
    kasten0.appendChild(liste);
    kasten0.appendChild(weg);
  }

  // ---------------------------------------------------------------- Straßensuche
  var formular = doc.querySelector("[data-suche]");
  if (formular) {
    var feld = formular.querySelector("input"), treffer = formular.querySelector(".treffer"), meldung = formular.querySelector("[role=status]");
    var ergebnis = { treffer: [] };
    var ziel = function (t) { return t.art === "messung" ? "standorte/" + t.x.s + ".html" : t.art === "ort" && t.x[3] ? "karte.html?q=" + encodeURIComponent(t.n) : null; };
    var angabe = function (t) {
      if (t.art === "messung" && t.x.nr.length > 1) { return t.x.nr.length + " Messungen"; }
      if (t.art === "messung") { return t.x.limits.length ? "Tempo " + t.x.limits.sort(function (p, q) { return p - q; }).join(" und ") : ""; }
      if (t.art === "ort") { return t.x[1] + (t.x[3] ? ", " + t.x[3] + (t.x[3] === 1 ? " Messstelle" : " Messstellen") : ", keine Messung"); }
      return t.x[1].join(" und ") + ", keine Messung";
    };
    var zeigeTreffer = function () {
      ergebnis = sucheAlles(M, verzeichnis, feld.value, 7);
      zeigeUngemessen(null);
      treffer.textContent = "";
      var offen = einzeln(ergebnis.treffer, 12);
      ergebnis.treffer.forEach(function (t, k) {
        var li = el("li"), weiter = ziel(t), a = el(weiter ? "a" : "button");
        if (weiter) { a.href = weiter; } else {
          a.type = "button";
          a.addEventListener("click", function () { feld.value = t.n; treffer.hidden = true; meldung.textContent = ""; zeigeUngemessen(t); });
        }
        a.appendChild(el("strong", t.n));
        a.appendChild(el("span", angabe(t)));
        li.appendChild(a);
        if (offen[k]) {
          var unter = el("ul");
          unter.setAttribute("aria-label", "Messungen: " + t.n);
          t.x.nr.forEach(function (i) {
            var zeile = el("li"), b = el("a");
            b.href = "standorte/" + M[i].s + ".html#" + M[i].i;
            b.appendChild(el("span", M[i].w, "wann"));
            b.appendChild(el("span", M[i].k));
            zeile.appendChild(b);
            unter.appendChild(zeile);
          });
          li.appendChild(unter);
        }
        treffer.appendChild(li);
      });
      var n = ergebnis.treffer.length;
      treffer.hidden = !n;
      meldung.textContent = norm(feld.value).length < 2 ? "" : !n ? (verzeichnis ? "In Neuss ist keine Straße und kein Ortsteil mit diesem Namen verzeichnet." : "Dort hat noch kein Display gemessen, oder der Name ist anders geschrieben.")
        : ergebnis.ungefaehr ? "Nicht genau gefunden, das sind ähnliche Namen." : n === 7 ? "Mehr als sechs Treffer, die Eingabetaste zeigt alle Messungen dazu" : n + " Treffer";
    };
    feld.addEventListener("focus", function () { ladeVerzeichnis().then(function () { if (feld.value && kasten0.hidden) { zeigeTreffer(); } }); });
    feld.addEventListener("input", function () { ladeVerzeichnis(); zeigeTreffer(); });
    formular.addEventListener("submit", function (ev) {
      var t = ergebnis.treffer, genau = t[0] && norm(t[0].n) === norm(feld.value) && !(t[1] && norm(t[1].n) === norm(feld.value));
      if (t.length !== 1 && !genau && (!t.length || t.some(function (x) { return ziel(x); })) && !ergebnis.ungefaehr) { return; }  // karte.html?q= zeigt alle Messungen dazu
      ev.preventDefault();
      if (t.length === 1 || genau) { treffer.querySelector("a, button").click(); }
    });
    formular.addEventListener("keydown", function (ev) {
      var links = Array.prototype.slice.call(treffer.querySelectorAll("a, button")), i = links.indexOf(doc.activeElement);
      if (ev.key === "ArrowDown" && links.length) { ev.preventDefault(); links[Math.min(i + 1, links.length - 1)].focus(); }
      if (ev.key === "ArrowUp" && i >= 0) { ev.preventDefault(); (i ? links[i - 1] : feld).focus(); }
      if (ev.key === "Escape") { treffer.hidden = true; feld.focus(); }
    });
    if (feld.value) { ladeVerzeichnis().then(zeigeTreffer); }  // zurück im Browser
  }

  // ---------------------------------------------------------------- Karte
  var kasten = doc.querySelector("[data-karte]");
  if (!kasten) { return; }
  var svg = kasten.querySelector(".stadtkarte"), orte = svg.querySelector(".orte"), kreis = svg.querySelector(".ort-kreis"), meter = +svg.getAttribute("data-meter");
  var tafel = kasten.querySelector("[data-tafel]"), SVGNS = "http://www.w3.org/2000/svg";
  var zeit = "alle", nummern = M.map(function (_, i) { return i; }), gewaehlt = null, punkte = [];
  function werte(m) { return m.z[zeit] || null; }

  function groessen(m) {  // die Punkte bleiben beim Vergrößern gleich groß
    punkte.forEach(function (p) {
      var c = p.a.querySelector("circle"), an = p.nr === gewaehlt;
      c.setAttribute("r", ((an ? 11 : 8) / m).toFixed(2));
      c.style.strokeWidth = ((p.a.classList.contains("ungenau") ? 4 : an ? 3 : 2) / m).toFixed(2);
    });
  }
  var karte = wurzel.Karte.starten(svg, {
    leiste: kasten.querySelector(".zoom"),
    gezeichnet: groessen,
    ziel: function () { var m = M[gewaehlt]; return m && m.x !== null ? [m.x, m.y] : null; },
    zeiger: function (ev) {
      var q = ev && karte.nachEinheiten(ev.clientX, ev.clientY), n = q && naechster(punkte, q.x, q.y, 14 / karte.massstab());
      svg.classList.toggle("trifft", !!n);
      if (n) { zeigeTipp(n.text, ev.clientX, ev.clientY); } else { tipp.hidden = true; }
    },
    klick: function (x, y, m) {  // knapp daneben getippt: den nächsten Punkt nehmen
      var n = naechster(punkte, x, y, 22 / m);
      if (n) { waehle(n.nr); }
    }
  });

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
        if (!karte.gezogen()) { waehle(p.nr); }
      });
      a.addEventListener("focus", function () { if (a.matches(":focus-visible")) { waehle(p.nr, true); } });
      c.setAttribute("cx", m.x);
      c.setAttribute("cy", m.y);
      a.appendChild(c);
      orte.appendChild(a);
      p.a = a;
    });
    kasten.querySelectorAll("[data-anzahl]").forEach(function (x) { x.textContent = zahl[x.getAttribute("data-anzahl")] || 0; });
    groessen(karte.massstab() || 0.5);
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
    kreis.setAttribute("r", m.x !== null && m.u > 30 ? m.u / meter : 0);
    groessen(karte.massstab() || 0.5);
    fuelleTafel();
    markiereZeile();
  }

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
      nummern = M.map(function (_, i) { return i; }).filter(function (i) { return (!norm(q) || passtMessung(M[i], q)) && (!l || M[i].l === +l); });
      var da = {};
      nummern.forEach(function (i) { da[i] = true; });
      zeilen.forEach(function (z) { z.tr.hidden = !da[z.nr]; });
      fuelleZeilen();
      sortiere();
      zeichnePunkte();
      if (nummern.length && !da[gewaehlt]) { waehle(kartenpunkte(M, nummern)[0] || nummern[0]); } else { waehle(gewaehlt); }
      var n = nummern.length;
      filter.querySelector("[data-status]").textContent = n === M.length ? "" : n ? n + (n === 1 ? " Messung" : " Messungen") : "Keine Messung passt zu dieser Auswahl.";
      zeigeUngemessen(null);
      if (norm(q).length > 2 && !M.some(function (m) { return passtMessung(m, q); })) {  // die Straße gibt es vielleicht, nur ohne Messung
        ladeVerzeichnis().then(function () {
          if (filter.elements.q.value !== q) { return; }
          var e = sucheAlles(M, verzeichnis, q, 2), t = e.treffer;
          if (t.length && (t.length === 1 || norm(t[0].n) === norm(q)) && t[0].art !== "messung") { zeigeUngemessen(t[0]); }
        });
      }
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
  if (tabelle && filter) { anwenden(); } else { zeichnePunkte(); waehle(gewaehlt); }
})(typeof window !== "undefined" ? window : this);
