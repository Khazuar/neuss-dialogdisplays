// SPDX-License-Identifier: MIT
// Straßenseiten: Wahl der Messung und der Tageszeit, Ablesen der Diagramme, Abschnitte unter „Genauer hinsehen“. Deren Inhalt liegt in eigenen
// kleinen Seiten (standorte/teile/) und wird erst beim Aufklappen geladen; ohne JavaScript führen Verweise dorthin, und alle Messungen stehen
// untereinander. Auch die kleinen Seiten selbst benutzen dieses Skript.
// Adresse: #<eintrag>, #<eintrag>/<abschnitt> oder #<eintrag>/<abschnitt>/gehend, etwa #e-47-bonner-strasse-12/analyse (e-: eigene Auswertung,
// s-: städtische, a-: Auslesung). Ältere Adressen (#m-... für eine Datei, die Namen der früheren Reiter) führen weiter zum richtigen Abschnitt.
(function (wurzel) {
  "use strict";
  var ALT = { allgemein: "daten", messung: "daten", laerm: "gefaehrdung", vergleich: "verwaltung" };  // frühere Reiter -> Abschnitt

  // Zerlegt eine Adresse in {eintrag, abschnitt, anker, seite}. kennt(id): ID des Eintrags in der Auswahl oder null; arten: vorhandene Abschnitte.
  function zerlege(hash, kennt, arten) {
    var h = String(hash || "").replace(/^#/, ""), out = { eintrag: null, abschnitt: null, anker: null, seite: "kommend" };
    try { h = decodeURIComponent(h); } catch (fehler) { /* so nehmen, wie sie ist */ }
    h.split("/").forEach(function (t) {
      if (!t) { return; }
      if (t === "gehend") { out.seite = "gehend"; return; }
      var id = kennt(/^m-/.test(t) ? "a-" + t.slice(2) : t), art = ALT[t] || t;
      if (id) { out.eintrag = id; } else if (arten.indexOf(art) >= 0) {
        out.abschnitt = art;
        out.anker = t === "laerm" ? t : null;
      }
    });
    return out;
  }

  // Höhen der Balken: der höchste füllt das Diagramm
  function hoehen(werte, voll) {
    var m = Math.max.apply(null, werte) || 1;
    return werte.map(function (w) { return Math.round(10 * voll * w / m) / 10; });
  }

  var d = wurzel.document;
  if (typeof module !== "undefined" && module.exports) { module.exports = { zerlege: zerlege, hoehen: hoehen }; }
  if (!d) { return; }

  function alle(sel, in_) { return Array.prototype.slice.call((in_ || d).querySelectorAll(sel)); }
  function komma(x, stellen) { return x.toFixed(stellen).replace(".", ","); }

  var seite = "kommend";  // "kommend" (auf das Display zu, sieht die Anzeige) oder "gehend" (vom Display weg); gilt für alle Abschnitte
  var teilseite = d.getElementById("teil"), messwahl = d.querySelector("select[data-messwahl]"), fachwahl = d.querySelector("select[data-fachwahl]");

  // ---------------------------------------------------------------- Bedienung innerhalb eines Abschnitts
  function zeigeSeite(in_) {
    alle("[data-seitenwahl]", in_).forEach(function (w) {
      w.hidden = false;
      w.querySelector("select").value = seite;
      Array.prototype.forEach.call(w.parentNode.children, function (b) { if (b.hasAttribute("data-seite")) { b.hidden = b.getAttribute("data-seite") !== seite; } });
    });
  }

  function einrichten(in_) {
    alle("input[data-wurzel]", in_).forEach(function (feld) {  // Phasenbild: Helligkeit nach der Wurzel oder proportional
      feld.closest(".check").hidden = false;
      feld.addEventListener("change", function () {
        alle("rect[data-anteil]", feld.closest("figure")).forEach(function (r) {
          var a = parseFloat(r.getAttribute("data-anteil"));
          r.setAttribute("fill-opacity", (0.04 + 0.96 * (feld.checked ? Math.sqrt(a) : a)).toFixed(2));
        });
      });
    });
    alle("[data-seitenwahl] select", in_).forEach(function (w) {
      w.addEventListener("change", function () { seite = w.value; zeigeSeite(d); adresse(); });
    });
    zeigeSeite(in_);
    alle("[data-abschnittwahl]", in_).forEach(function (w) {  // Zeitabschnitt in Gefährdung und Lärm
      var sel = w.querySelector("select");
      function zeige() {
        Array.prototype.forEach.call(w.parentNode.children, function (b) { if (b.hasAttribute("data-abschnitt")) { b.hidden = b.getAttribute("data-abschnitt") !== sel.value; } });
      }
      sel.addEventListener("change", zeige);
      w.hidden = false;
      zeige();
    });
    alle("[data-ohne-skript]", in_).forEach(function (x) { x.hidden = true; });
    if (wurzel.Karte) { alle("[data-lagekarte]", in_).forEach(wurzel.Karte.lagekarte); }  // site/karte.js
    if (wurzel.Auswahl) { alle("[data-filter]", in_).forEach(wurzel.Auswahl.starten); }  // site/filter.js
  }

  if (teilseite) {
    seite = zerlege(wurzel.location.hash, function () { return null; }, []).seite;
    einrichten(d);
    return;
  }
  if (!messwahl) { return; }

  // ---------------------------------------------------------------- Straßenseite
  var labor = d.documentElement.classList.contains("labor");
  var ansichten = alle("[data-ansicht]"), abschnitte = alle("details[data-reiter]").filter(function (x) { return labor || !x.classList.contains("labor"); });
  var eintrag = messwahl.value, ansicht = ansichten.length ? ansichten[0].getAttribute("data-ansicht") : null, zeit = "alle", offen = null;
  var arten = abschnitte.map(function (x) { return x.getAttribute("data-reiter"); }), speicher = {};

  function kennt(id) {
    var o = alle("option", messwahl.closest(".messwahl")).filter(function (x) { return x.value && (x.value === id || x.getAttribute("data-auch") === id); })[0];
    return o ? o.value : null;
  }

  function adresse() {
    if (teilseite || !messwahl) { return; }
    var neu = "#" + eintrag + (offen ? "/" + offen : "") + (seite === "gehend" && offen ? "/gehend" : "");
    if (wurzel.location.hash !== neu) { wurzel.history.replaceState(null, "", neu); }
  }

  function zeigeAnsicht() {
    ansichten.forEach(function (a) { a.hidden = a.getAttribute("data-ansicht") !== ansicht; });
    alle(".messreihe a").forEach(function (a) {
      if (a.getAttribute("data-messung-link") === ansicht) { a.setAttribute("aria-current", "true"); } else { a.removeAttribute("aria-current"); }
    });
  }

  function verweis(det) { return alle("a[data-eintrag]", det).filter(function (a) { return a.getAttribute("data-eintrag") === eintrag; })[0]; }

  function hole(adr) {  // Inhalt einer kleinen Seite; Verweise und Bilder darin gelten von ihr aus und werden absolut
    if (!speicher[adr]) {
      speicher[adr] = wurzel.fetch(adr).then(function (r) {
        if (!r.ok) { throw new Error(String(r.status)); }
        return r.text();
      }).then(function (text) {
        var teil = new wurzel.DOMParser().parseFromString(text, "text/html").getElementById("teil");
        if (!teil) { throw new Error("Abschnitt fehlt"); }
        ["href", "src"].forEach(function (n) {
          alle("[" + n + "]", teil).forEach(function (x) { if (x.getAttribute(n).charAt(0) !== "#") { x.setAttribute(n, new URL(x.getAttribute(n), adr).href); } });
        });
        alle("noscript", teil).forEach(function (x) { x.parentNode.removeChild(x); });
        return teil;
      });
      speicher[adr].catch(function () { delete speicher[adr]; });
    }
    return speicher[adr];
  }

  function fuelle(det) {
    var a = verweis(det), ziel = det.querySelector(".teil-inhalt");
    det.hidden = !a;
    if (!a || !det.open || ziel.getAttribute("data-von") === a.href) { return Promise.resolve(); }
    ziel.setAttribute("data-von", a.href);
    ziel.setAttribute("aria-busy", "true");
    if (!ziel.firstChild) { ziel.innerHTML = '<p class="muted">Wird geladen …</p>'; }
    return hole(a.href).then(function (teil) {
      if (ziel.getAttribute("data-von") !== a.href) { return; }  // inzwischen etwas anderes gewählt
      ziel.textContent = "";
      Array.prototype.forEach.call(d.importNode(teil, true).childNodes, function (x) { ziel.appendChild(x.cloneNode(true)); });
      ziel.removeAttribute("aria-busy");
      einrichten(ziel);
    }, function () {
      ziel.removeAttribute("data-von");
      ziel.removeAttribute("aria-busy");
      ziel.innerHTML = '<p class="notice" role="note">Dieser Abschnitt ließ sich nicht laden. <a>Als eigene Seite öffnen</a></p>';
      ziel.querySelector("a").href = a.href;
    });
  }

  function waehle(id) {
    eintrag = id;
    var vorn = alle("option", messwahl).some(function (x) { return x.value === id; });
    if (vorn) { messwahl.value = id; }
    if (fachwahl) {  // Zeiträume der Verwaltung und einzelne Dateien; der Teil oben bleibt bei der Messung
      fachwahl.value = vorn ? "" : id;
      if (!vorn) { fachwahl.closest("details").open = true; }
      d.querySelector("[data-fachhinweis]").hidden = vorn;
    }
    if (ansichten.some(function (a) { return a.getAttribute("data-ansicht") === id; })) { ansicht = id; }
    zeigeAnsicht();
    zeigeZeit();
    abschnitte.forEach(fuelle);
  }

  function ausAdresse() {
    var z = zerlege(wurzel.location.hash, kennt, arten);
    seite = z.seite;
    waehle(z.eintrag || eintrag);
    zeigeSeite(d);
    offen = z.abschnitt;
    var det = abschnitte.filter(function (x) { return x.getAttribute("data-reiter") === z.abschnitt; })[0];
    if (det && !det.hidden) {
      det.open = true;
      fuelle(det).then(function () { ((z.anker && det.querySelector('[data-anker="' + z.anker + '"]')) || det).scrollIntoView(); });
    } else {
      offen = null;
      if (z.eintrag) { wurzel.scrollTo(0, 0); }
    }
  }

  // Tageszeit: Werte, Verteilung und die passenden Stunden im Tagesverlauf
  var daten = {};
  function datenVon(a) {
    var id = a.getAttribute("data-ansicht"), s = a.querySelector("script.ansicht-daten");
    if (!daten[id] && s) { daten[id] = JSON.parse(s.textContent); }
    return daten[id];
  }

  function zeigeZeit() {
    var a = ansichten.filter(function (x) { return x.getAttribute("data-ansicht") === ansicht; })[0], D = a && datenVon(a);
    if (!D) { return; }
    var jetzt = D.zeiten[zeit] ? zeit : "alle", z = D.zeiten[jetzt];
    alle("[data-zeit]", a).forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-zeit") === jetzt)); });
    alle("[data-wert]", a).forEach(function (x) { x.textContent = z[x.getAttribute("data-wert")]; });
    var p = a.querySelector("[data-stufe]"), h = a.querySelector("svg[data-hist]"), t = a.querySelector("svg[data-verlauf]");
    if (p) { p.className = "punkt " + (z.stufe || "ohne"); }
    if (h) {
      var kasten = h.closest(".tafelbild");
      kasten.classList.toggle("leer", !z.h);
      if (z.h) {
        var hoch = hoehen(z.h, 176), von = +h.getAttribute("data-von"), breite = 480 / z.h.length;
        alle("rect", h).forEach(function (r, i) { r.setAttribute("y", (210 - hoch[i]).toFixed(1)); r.setAttribute("height", hoch[i]); });
        var x = (z.v85 + 0.5 - von) * breite, l = h.querySelector(".hist-v85"), m = h.querySelector(".marke-v85"), lm = h.querySelector(".marke-limit");
        var links = !D.limit || z.v85 <= D.limit;
        l.setAttribute("x1", x.toFixed(1)); l.setAttribute("x2", x.toFixed(1));
        m.textContent = "V85 " + z.v85;
        m.setAttribute("x", (x + (links ? -6 : 6)).toFixed(1)); m.setAttribute("text-anchor", links ? "end" : "start");
        if (lm) {
          var lx = (D.limit + 1 - von) * breite;
          lm.setAttribute("x", (lx + (links ? 6 : -6)).toFixed(1)); lm.setAttribute("text-anchor", links ? "start" : "end");
        }
      }
      ablesenAus(kasten, z.h ? null : "Zu wenige Fahrzeuge in dieser Zeit für ein Bild.");
    }
    if (t) { alle("[data-std]", t).forEach(function (g) { g.classList.toggle("blass", z.std.indexOf(+g.getAttribute("data-std")) < 0); }); }
  }

  function ablesenAus(kasten, text) {
    var p = kasten.querySelector(".ablesen");
    p.textContent = text || p.getAttribute("data-text");
  }

  ansichten.forEach(function (a) {
    var wahl = a.querySelector(".zeitwahl");
    if (wahl && wahl.querySelectorAll("button").length > 1) {
      wahl.hidden = false;
      wahl.addEventListener("click", function (ev) {
        var b = ev.target.closest("button");
        if (b) { zeit = b.getAttribute("data-zeit"); zeigeZeit(); }
      });
    }
    alle("svg.bild", a).forEach(function (svg) {
      var kasten = svg.closest(".tafelbild"), p = kasten.querySelector(".ablesen"), hist = svg.hasAttribute("data-hist");
      function lies(ev) {
        var r = svg.getBoundingClientRect(), x = (ev.clientX - r.left) / r.width * 480, D = datenVon(a), z = D.zeiten[zeit] || D.zeiten.alle, text = null;
        if (hist && z.h) {
          var i = Math.floor(x / (480 / z.h.length));
          if (i >= 0 && i < z.h.length) { text = (i + +svg.getAttribute("data-von")) + " km/h: " + komma(z.h[i] / 10, z.h[i] < 10 ? 2 : 1) + " % der Fahrzeuge"; }
        } else if (!hist) {
          var h = Math.floor((x - 34) / (446 / 24)), w = D.verlauf[h];
          if (w) { text = h + " bis " + (h + 1) + " Uhr: " + komma(w[0], w[0] < 10 ? 1 : 0) + " Fahrzeuge je Stunde" + (D.geteilt ? ", " + w[1] + " % im Limit" : ""); }
        }
        if (text) { p.textContent = text; } else { ablesenAus(kasten); }
      }
      svg.addEventListener("pointermove", lies);
      svg.addEventListener("pointerdown", lies);
      svg.addEventListener("pointerleave", function () { ablesenAus(kasten); });
    });
  });

  if (wurzel.Karte) { alle("[data-lagekarte]").forEach(wurzel.Karte.lagekarte); }  // die Karten oben; die in den Abschnitten startet einrichten
  messwahl.closest(".messwahl").hidden = false;
  alle(".teil-verweise").forEach(function (x) { x.hidden = true; });
  alle("[data-ohne-skript]").forEach(function (x) { x.hidden = true; });
  messwahl.addEventListener("change", function () { waehle(messwahl.value); adresse(); });
  if (fachwahl) { fachwahl.addEventListener("change", function () { waehle(fachwahl.value || messwahl.value); adresse(); }); }
  abschnitte.forEach(function (det) {
    var art = det.getAttribute("data-reiter");
    det.addEventListener("toggle", function () {
      if (det.open) { fuelle(det); }
      if (det.open ? offen !== art : offen === art) { offen = det.open ? art : null; adresse(); }
    });
  });
  d.addEventListener("click", function (ev) {  // Verweise auf eine andere Messung derselben Seite: nach oben, nicht zum Block springen
    var a = ev.target.closest ? ev.target.closest("a[data-messung-link]") : null;
    if (!a) { return; }
    ev.preventDefault();
    offen = null;
    waehle(kennt(a.getAttribute("data-messung-link")) || eintrag);
    adresse();
    var h1 = d.querySelector("h1");
    h1.tabIndex = -1;
    h1.focus({ preventScroll: true });
    wurzel.scrollTo(0, 0);
  });
  wurzel.addEventListener("hashchange", ausAdresse);
  ausAdresse();
})(typeof window !== "undefined" ? window : this);
