// SPDX-License-Identifier: MIT
// Karte zum Verschieben und Vergrößern: die Stadtkarte (site/start.js) und die Lagekarten der Straßenseiten (site/seite.js), gebaut von karten.py.
// Lädt nur Dateien des eigenen Kartengrunds (karte/, tools/kartengrund.py) und speichert nichts. Ohne dieses Skript bleibt der gebaute Ausschnitt.
(function (wurzel) {
  "use strict";
  var SVGNS = "http://www.w3.org/2000/svg";
  var NAH = 1.8;       // Bildpunkte je Einheit, ab denen die Kacheln mit allen Straßen die kräftigen Hauptstraßen ersetzen
  var NAEHEST = 40;    // so weit lässt sich vergrößern: 100 m sind dann rund 290 Bildpunkte
  var NUMMERN = 16;    // ab hier stehen Hausnummern

  // Ortsnamen: Schriftgröße in Bildpunkten; große Orte größer, beim Vergrößern etwas mehr, aber mit Obergrenze (kartengrund.py rechnet mit 1,2)
  function ortsschrift(groesse, m) { return Math.min(1.2, 0.68 + 0.03 * groesse / 14 + 0.18 * m) * groesse * 0.95; }

  // Längste runde Strecke, die höchstens breite Bildpunkte lang ist: [Meter, Bildpunkte]
  function strecke(jeMeter, breite) {
    var l = [10, 20, 50, 100, 200, 500, 1000, 2000, 5000].filter(function (x) { return x * jeMeter <= breite; }).pop() || 10;
    return [l, l * jeMeter];
  }

  // Namen, die bei m Bildpunkten je Einheit Platz haben und im Rechteck a–b liegen (Nummern in liste)
  function sichtbar(liste, m, a, b) {
    var rand = 60 / m, out = [];
    liste.forEach(function (q, i) {
      if (q[4] <= m && q[1] > a.x - rand && q[1] < b.x + rand && q[2] > a.y - rand && q[2] < b.y + rand) { out.push(i); }
    });
    return out;
  }

  // Name der eigenen Straße, der unter dem Punkt p läge: entlang der Straße daneben rücken, liegt in Richtung pfeil (Grad, Kompass) einer, auf die andere Seite
  function ausweichen(q, halb, p, pfeil, m) {
    var w = q[3] * Math.PI / 180, ex = Math.cos(w), ey = Math.sin(w), dx = q[1] - p.x, dy = q[2] - p.y, laengs = dx * ex + dy * ey, weit = (halb + 16) / m;
    var seite = pfeil === null ? laengs : -(Math.sin(pfeil * Math.PI / 180) * ex - Math.cos(pfeil * Math.PI / 180) * ey);
    var frei = pfeil !== null && laengs * seite < 0 ? (halb + 56) / m : weit;  // auf der Seite des Pfeils braucht auch er Platz (karten.pfeile)
    if (Math.abs(laengs) >= frei || Math.abs(dy * ex - dx * ey) * m > 16) { return [q[1], q[2]]; }
    var um = (seite < 0 ? -weit : weit) - laengs;
    return [q[1] + um * ex, q[2] + um * ey];
  }

  if (typeof module !== "undefined" && module.exports) { module.exports = { ortsschrift: ortsschrift, strecke: strecke, sichtbar: sichtbar, ausweichen: ausweichen }; }
  var doc = wurzel.document;
  if (!doc) { return; }

  var namenDaten = {};
  function holeNamen(basis) {
    if (!namenDaten[basis]) {
      namenDaten[basis] = wurzel.fetch(basis + "namen.json").then(function (r) { if (!r.ok) { throw new Error(String(r.status)); } return r.json(); });
      namenDaten[basis].catch(function () { delete namenDaten[basis]; });
    }
    return namenDaten[basis];
  }

  // o.leiste: Kasten mit den Knöpfen; o.gezeichnet(m): nach jeder Änderung; o.klick(x, y, m), o.zeiger(ereignis oder null), o.ziel(): Ort zum Vergrößern,
  // o.punkt und o.pfeil: Messstelle und Seite der Pfeile (Grad, Kompass), denen der Name der eigenen Straße ausweicht
  function starten(svg, o) {
    var kacheln = svg.querySelector(".kacheln"), strassen = svg.querySelector(".hauptstrassen"), schilder = svg.querySelector(".strassennamen");
    var orte = Array.prototype.slice.call(svg.querySelectorAll(".namen text")), nummern = Array.prototype.slice.call(svg.querySelectorAll(".hausnummern text"));
    var g = +svg.getAttribute("data-kachel"), alle = svg.getAttribute("data-kacheln").split(" "), basis = svg.querySelector("image").getAttribute("href").replace(/[^/]*$/, "");
    var grenze = svg.getAttribute("data-grenze").split(" ").map(Number), eigene = svg.getAttribute("data-strasse");
    var anfang = svg.getAttribute("viewBox").split(" ").map(Number), sicht = anfang.slice(), zoom = 1, da = {}, laedt = 0, namen = null, schild = {}, wartet = false;
    var kleinst = Math.min(1, anfang[2] / grenze[2], anfang[3] / grenze[3]);  // weiter weg als die ganze Stadt geht es nicht
    var knoepfe = o.leiste.querySelectorAll("button");
    Array.prototype.forEach.call(kacheln.querySelectorAll("image"), function (b) { da[/k-(\d+-\d+)\.svg/.exec(b.getAttribute("href"))[1]] = true; });

    function massstab() {  // Bildpunkte je Einheit
      var r = svg.getBoundingClientRect();
      return Math.min(r.width / sicht[2], r.height / sicht[3]) || 0;
    }
    function nachEinheiten(x, y) {
      var r = svg.getBoundingClientRect(), m = massstab() || 1;
      return { x: sicht[0] + sicht[2] / 2 + (x - r.left - r.width / 2) / m, y: sicht[1] + sicht[3] / 2 + (y - r.top - r.height / 2) / m };
    }
    function groesst() { var m = massstab(); return m ? Math.max(1, NAEHEST / (m / zoom)) : 10; }
    function mitte() { return [sicht[0] + sicht[2] / 2, sicht[1] + sicht[3] / 2]; }
    function bild(name, x, y, b, h, vor) {
      var i = doc.createElementNS(SVGNS, "image");
      [["href", basis + name], ["x", x], ["y", y], ["width", b], ["height", h]].forEach(function (p) { i.setAttribute(p[0], p[1]); });
      (vor ? svg : kacheln).insertBefore(i, vor || null);
      return i;
    }

    function ladeKacheln(m) {
      var r = svg.getBoundingClientRect(), a = nachEinheiten(r.left, r.top), b = nachEinheiten(r.right, r.bottom);
      if (m >= NAH) {
        alle.forEach(function (name) {
          var k = name.split("-");
          if (da[name] || (+k[0] + 1) * g < a.x || k[0] * g > b.x || (+k[1] + 1) * g < a.y || k[1] * g > b.y) { return; }
          da[name] = true;
          laedt++;
          var fertig = function () { laedt--; wechsel(); };
          var i = bild("k-" + name + ".svg", k[0] * g, k[1] * g, g, g);
          i.addEventListener("load", fertig);
          i.addEventListener("error", function () { i.remove(); da[name] = false; fertig(); });
        });
      }
      wechsel();
    }
    function wechsel() {  // Hauptstraßen erst ausblenden, wenn die Kacheln da sind
      var nah = massstab() >= NAH;
      if (!nah && !strassen) {
        var q = grundmass();
        strassen = bild("strassen.svg", 0, 0, q[0], q[1], kacheln);
      }
      kacheln.style.display = nah ? "" : "none";
      if (strassen) { strassen.style.display = nah && !laedt ? "none" : ""; }
    }
    function grundmass() { var i = svg.querySelector("image"); return [i.getAttribute("width"), i.getAttribute("height")]; }

    function beschrifte() {
      wartet = false;
      var m = massstab(), r = svg.getBoundingClientRect(), jetzt = {};
      if (!m || !namen) { return; }
      sichtbar(namen.l, m, nachEinheiten(r.left, r.top), nachEinheiten(r.right, r.bottom)).forEach(function (i) {
        var q = namen.l[i], t = schild[i];
        jetzt[i] = true;
        if (!t) {
          t = schild[i] = doc.createElementNS(SVGNS, "text");
          t.textContent = namen.n[q[0]];
          if (namen.n[q[0]] === eigene) { t.setAttribute("class", "eigene"); }
          schilder.appendChild(t);
        }
        var ort = o.punkt && namen.n[q[0]] === eigene ? ausweichen(q, t.textContent.length * 3.6, o.punkt, o.pfeil, m) : [q[1], q[2]];
        t.setAttribute("transform", "translate(" + ort[0].toFixed(2) + " " + ort[1].toFixed(2) + ") rotate(" + q[3] + ") scale(" + (1 / m).toFixed(5) + ")");
      });
      Object.keys(schild).forEach(function (i) { if (!jetzt[i]) { schilder.removeChild(schild[i]); delete schild[i]; } });
    }
    function groessen() {
      var m = massstab();
      if (!m) { return; }  // noch nicht sichtbar
      orte.forEach(function (t) { t.setAttribute("font-size", (ortsschrift(+t.getAttribute("data-groesse"), m) / m).toFixed(2)); });
      svg.classList.toggle("mit-nummern", m >= NUMMERN);
      svg.classList.toggle("fern", m < 6);  // dort wären die Häuser nur ein Teppich
      nummern.forEach(function (t) {
        t.style.display = m >= NUMMERN ? "" : "none";
        t.setAttribute("transform", t.getAttribute("transform").replace(/scale\([^)]*\)/, "scale(" + (1 / m).toFixed(5) + ")"));
      });
      if (m >= 2 && !namen && wurzel.fetch) {
        holeNamen(basis).then(function (d) { if (!namen) { namen = d; schilder.textContent = ""; beschrifte(); } }, function () { /* dann ohne weitere Namen */ });
      }
      if (!wartet) { wartet = true; wurzel.requestAnimationFrame(beschrifte); }
      knoepfe[0].disabled = zoom >= groesst() * 0.999;
      knoepfe[1].disabled = zoom <= kleinst * 1.001;
      if (o.gezeichnet) { o.gezeichnet(m); }
    }

    function setze(mx, my, z) {
      zoom = Math.max(kleinst, Math.min(groesst(), z));
      sicht[2] = anfang[2] / zoom;
      sicht[3] = anfang[3] / zoom;
      if (zoom === kleinst) { mx = grenze[0] + grenze[2] / 2; my = grenze[1] + grenze[3] / 2; }
      sicht[0] = Math.max(grenze[0] - 200, Math.min(grenze[0] + grenze[2] + 200, mx)) - sicht[2] / 2;
      sicht[1] = Math.max(grenze[1], Math.min(grenze[1] + grenze[3], my)) - sicht[3] / 2;
      svg.setAttribute("viewBox", sicht.map(function (v) { return v.toFixed(2); }).join(" "));
      svg.classList.toggle("nah", zoom !== 1);
      neu();
    }
    function neu() { var m = massstab(); if (m) { ladeKacheln(m); groessen(); } }
    function zoomeBei(x, y, faktor) {  // der Ort unter dem Zeiger bleibt stehen
      var p = nachEinheiten(x, y), c = mitte(), f = Math.max(kleinst, Math.min(groesst(), zoom * faktor)) / zoom;
      setze(p.x + (c[0] - p.x) / f, p.y + (c[1] - p.y) / f, zoom * f);
    }

    // Maus zieht; auf dem Handy verschieben zwei Finger (und einer, sobald vergrößert oder verkleinert ist), sonst rollt die Seite
    var zeiger = {}, gezogen = false, startPunkt = null;
    function finger() { return Object.keys(zeiger).map(function (k) { return zeiger[k]; }); }
    function lage(f) { return f.length > 1 ? { x: (f[0].x + f[1].x) / 2, y: (f[0].y + f[1].y) / 2, d: Math.hypot(f[0].x - f[1].x, f[0].y - f[1].y) } : { x: f[0].x, y: f[0].y, d: 0 }; }
    svg.addEventListener("pointerdown", function (ev) {
      if (ev.pointerType === "mouse" && ev.button !== 0) { return; }
      zeiger[ev.pointerId] = { x: ev.clientX, y: ev.clientY };
      if (finger().length === 1) { gezogen = false; startPunkt = { x: ev.clientX, y: ev.clientY }; }
    });
    svg.addEventListener("pointermove", function (ev) {
      var alt = zeiger[ev.pointerId];
      if (!alt) { if (ev.pointerType === "mouse" && o.zeiger) { o.zeiger(ev); } return; }
      var f = finger();
      if (f.length === 1 && Math.abs(ev.clientX - startPunkt.x) + Math.abs(ev.clientY - startPunkt.y) < 6 && !gezogen) { return; }
      if (f.length === 1 && ev.pointerType === "touch" && zoom === 1) { return; }  // hier rollt gleich die Seite
      if (!gezogen) { gezogen = true; if (o.zeiger) { o.zeiger(null); } try { svg.setPointerCapture(ev.pointerId); } catch (fehler) { /* ohne Fang weiter */ } }
      var vorher = lage(f);
      alt.x = ev.clientX;
      alt.y = ev.clientY;
      var nachher = lage(finger()), c = mitte(), m = massstab() || 1;
      setze(c[0] - (nachher.x - vorher.x) / m, c[1] - (nachher.y - vorher.y) / m, zoom);
      if (vorher.d > 10) { zoomeBei(nachher.x, nachher.y, nachher.d / vorher.d); }
    });
    function los(ev) {
      delete zeiger[ev.pointerId];
      if (ev.type === "pointerup" && !gezogen && o.klick && !(ev.target.closest && ev.target.closest("a"))) {
        var q = nachEinheiten(ev.clientX, ev.clientY);
        o.klick(q.x, q.y, massstab());
      }
      wurzel.setTimeout(function () { if (!finger().length) { gezogen = false; } }, 0);
    }
    svg.addEventListener("pointerup", los);
    svg.addEventListener("pointercancel", los);
    svg.addEventListener("pointerleave", function () { if (o.zeiger) { o.zeiger(null); } });
    svg.addEventListener("dragstart", function (ev) { ev.preventDefault(); });
    svg.addEventListener("dblclick", function (ev) { ev.preventDefault(); zoomeBei(ev.clientX, ev.clientY, 2); });
    svg.addEventListener("wheel", function (ev) {  // nur mit Strg (so melden sich auch Gesten auf dem Touchpad), sonst rollt die Seite
      if (ev.ctrlKey) { ev.preventDefault(); zoomeBei(ev.clientX, ev.clientY, Math.pow(1.0025, -ev.deltaY)); }
    }, { passive: false });
    svg.addEventListener("keydown", function (ev) {
      var p = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[ev.key], c = mitte();
      if (ev.target !== svg || ev.ctrlKey || ev.metaKey || ev.altKey) { return; }
      if (p) { setze(c[0] + p[0] * sicht[2] / 6, c[1] + p[1] * sicht[3] / 6, zoom); } else if (ev.key === "+" || ev.key === "-") { setze(c[0], c[1], ev.key === "+" ? zoom * 2 : zoom / 2); } else { return; }
      ev.preventDefault();
    });
    o.leiste.hidden = false;
    o.leiste.addEventListener("click", function (ev) {
      var b = ev.target.closest("button"), c = mitte(), z = o.ziel && zoom === kleinst ? o.ziel() : null;
      if (!b) { return; }
      if (b.getAttribute("data-zoom") === "1") { setze(z ? z[0] : c[0], z ? z[1] : c[1], zoom * 2); } else { setze(c[0], c[1], zoom / 2); }
    });
    if (wurzel.ResizeObserver) { new wurzel.ResizeObserver(neu).observe(svg); } else { wurzel.addEventListener("resize", neu); }
    neu();
    return { neu: neu, setze: setze, massstab: massstab, nachEinheiten: nachEinheiten, gezogen: function () { return gezogen; } };
  }

  // Lagekarte einer Messstelle: ein Punkt, Pfeile des erfassten Verkehrs vor dem Display und Maßstab, die beim Vergrößern gleich groß bleiben
  function lagekarte(kasten) {
    var svg = kasten.querySelector(".stadtkarte"), punkt = svg.querySelector(".ort circle"), pfeil = svg.querySelector(".pfeil"), leiste = kasten.querySelector(".massstab");
    var meter = +svg.getAttribute("data-meter");
    svg.setAttribute("tabindex", "0");
    var grad = pfeil ? /rotate\(([-\d.]+)\)/.exec(pfeil.getAttribute("transform")) : null;
    starten(svg, {
      punkt: { x: +punkt.getAttribute("cx"), y: +punkt.getAttribute("cy") },
      pfeil: grad ? +grad[1] + 180 : null,  // der Verkehr kommt von dort
      leiste: kasten.querySelector(".zoom"),
      ziel: function () { return [+punkt.getAttribute("cx"), +punkt.getAttribute("cy")]; },
      gezeichnet: function (m) {
        var s = strecke(m / meter, 110);
        punkt.setAttribute("r", (9 / m).toFixed(3));
        punkt.style.strokeWidth = ((punkt.parentNode.classList.contains("ungenau") ? 4.5 : 3) / m).toFixed(3);
        if (pfeil) { pfeil.setAttribute("transform", pfeil.getAttribute("transform").replace(/scale\([^)]*\)/, "scale(" + (1 / m).toFixed(5) + ")")); }
        leiste.textContent = s[0] >= 1000 ? s[0] / 1000 + " km" : s[0] + " m";
        leiste.style.width = s[1].toFixed(1) + "px";
      }
    });
  }
  wurzel.Karte = { starten: starten, lagekarte: lagekarte };
})(typeof window !== "undefined" ? window : this);
