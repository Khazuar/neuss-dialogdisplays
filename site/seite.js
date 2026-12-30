// SPDX-License-Identifier: MIT
// Straßenseiten: Wahl der Messung und der Tageszeit, Ablesen der Diagramme, Abschnitte unter „Genauer hinsehen“. Deren Inhalt liegt in eigenen
// kleinen Seiten (standorte/teile/) und wird erst beim Aufklappen geladen; ohne JavaScript führen Verweise dorthin, und alle Messungen stehen
// untereinander. Auch die kleinen Seiten selbst benutzen dieses Skript.
// Adresse: #<eintrag>[/<filter>…][/<abschnitt>][/gehend], etwa #e-47-bonner-strasse-12/zeit-nacht/tage-samstag/gefaehrdung (e-: eigene Auswertung,
// s-: städtische, a-: Auslesung). „analyse“ und „gegenverkehr“ waren eigene Abschnitte und führen jetzt zur Leiste oben. Ältere Adressen (#m-... für eine Datei, die Namen der früheren Reiter) führen weiter zum richtigen Abschnitt.
(function (wurzel) {
  "use strict";
  var ALT = { allgemein: "daten", messung: "daten", laerm: "gefaehrdung", vergleich: "verwaltung" };  // frühere Reiter -> Abschnitt

  // Zerlegt eine Adresse in {eintrag, abschnitt, anker, seite}. kennt(id): ID des Eintrags in der Auswahl oder null; arten: vorhandene Abschnitte.
  function zerlege(hash, kennt, arten) {
    var h = String(hash || "").replace(/^#/, ""), out = { eintrag: null, abschnitt: null, anker: null, seite: "kommend", filter: {}, mehr: false };
    try { h = decodeURIComponent(h); } catch (fehler) { /* so nehmen, wie sie ist */ }
    h.split("/").forEach(function (t) {
      if (!t) { return; }
      if (t === "gehend" || t === "gegenverkehr") { out.seite = "gehend"; return; }
      if (t === "analyse") { out.mehr = true; return; }
      var f = /^(zeit|tage|ferien|wetter|ampel|abschnitt)-(\w+)$/.exec(t);
      if (f) { out.filter[f[1]] = f[2]; return; }
      var id = kennt(/^m-/.test(t) ? "a-" + t.slice(2) : t), art = ALT[t] || t;
      if (id) { out.eintrag = id; } else if (arten.indexOf(art) >= 0) {
        out.abschnitt = art;
        out.anker = t === "laerm" ? t : null;
      }
    });
    return out;
  }

  // Höhen der Balken: der höchste füllt das Diagramm
  function hoehen(werte, voll, hoechster) {
    var m = hoechster || Math.max.apply(null, werte) || 1;
    return werte.map(function (w) { return Math.round(10 * voll * w / m) / 10; });
  }

  function zahl(x, stellen) { return x.toLocaleString("de-DE", { minimumFractionDigits: stellen || 0, maximumFractionDigits: stellen || 0 }); }
  function prozent(x) {  // wie startseite_bauen.prozent: 99,7 wird nicht zu 100 und 0,3 nicht zu 0
    var r = Math.round(x);
    return (r === 100 && x < 100) || (r === 0 && x > 0) ? zahl(x, 1) : zahl(r);
  }
  function rate(x) { return x >= 9.5 ? zahl(x) : zahl(x, 1); }

  // Werte für eine Auswahl, die nicht fertig in der Seite steht: gleiche Form wie dort (strassenseite.richtung_js). A: site/filter.js, quelle: Zellen
  // der Messung, f: {zeit, tage, ferien, wetter, ampel, abschnitt}, bis: Ende der Achse. Der Schulweg gilt ohne Wahl der Tage für Montag bis Freitag.
  var MIN_FAHRZEUGE = 30, WENIGE = 300;  // darunter kein Bild; darunter der Hinweis, dass die Werte unsicher sind
  function rechne(A, quelle, f, limit, bis) {
    var x = A.datenFuer(quelle, f.abschnitt, f.wetter, f.ampel, f.ferien), tage = f.zeit === "schulweg" && f.tage === "alle" ? "werktag" : f.tage;
    var w = A.waehle(x, f.zeit, tage, false), k = A.kennzahlen(w.hist, limit), n = k ? k.n : 0, z = { std: A.ZEIT[f.zeit], n: zahl(Math.round(n)), wenige: n < WENIGE, vergleich: "" }, i;
    var out = { z: z, verlauf: A.verlauf(x, tage, limit), geteilt: !!limit && !x.erstAb,
                unbekannt: x.erstAb ? "Nicht bestimmbar: Das Gerät zeichnete erst ab " + x.erstAb + " km/h auf, langsamere Fahrzeuge fehlen." : "" };
    if (n < MIN_FAHRZEUGE) {
      z.v85 = z.quote = z.rate = z.je_stunde = z.mittel = z.v95 = z.v99 = "–";
      z.abstand = "Zu wenige Fahrzeuge";
      return out;
    }
    var ab = k.v85 - limit;
    z.v85 = k.v85; z.v95 = k.v95; z.v99 = k.v99; z.mittel = zahl(k.mittel, 1);
    z.abstand = !limit ? "V85" : ab ? "V85, " + Math.abs(ab) + " km/h " + (ab > 0 ? "über" : "unter") + " dem Limit" : "V85, genau am Limit";
    z.stufe = A.klasseV85(k.v85, limit).replace(" v85-", "");
    z.quote = limit && !x.erstAb ? prozent(k.einhaltung) + " %" : "–";
    z.rate = limit && w.stunden ? rate(n * (100 - k.qualifiziert) / 100 / w.stunden) : "–";
    z.je_stunde = w.stunden ? rate(n / w.stunden) : "–";
    z.h = [];
    for (i = 0; i <= bis; i++) { z.h.push(Math.round(10000 * (w.hist[i] || 0) / n) / 10); }
    return out;
  }

  // Inhalt des Tagesverlaufs wie strassenseite.verlauf_bild; m: Wert, der das Bild füllt
  function verlaufBild(std, geteilt, m, blass) {
    var s = [1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000].filter(function (x) { return m / x <= 4; })[0] || 2000, f = 194 / m, sp = 446 / 24, z = [], i;
    for (i = 1; i <= Math.floor(m / s); i++) {
      z.push('<line class="hist-gitter" x1="34" y1="' + (210 - i * s * f).toFixed(1) + '" x2="480" y2="' + (210 - i * s * f).toFixed(1) + '"/><text class="hist-text" x="28" y="' +
             (214 - i * s * f).toFixed(1) + '" text-anchor="end">' + i * s + '</text>');
    }
    std.forEach(function (p, h) {
      if (!p) { return; }
      var hg = p[0] * f, hu = geteilt ? hg * p[1] / 100 : hg, x = (34 + h * sp + 1.5).toFixed(1), b = (sp - 3).toFixed(1), luecke = geteilt && hg - hu > 3 && hu > 0 ? 1.5 : 0;
      z.push('<g data-std="' + h + '"' + (blass(h) ? ' class="blass"' : '') + '>' + (geteilt ? '<rect class="hist-ueber" x="' + x + '" y="' + (210 - hg).toFixed(1) + '" width="' + b + '" height="' +
             Math.max(0, hg - hu - luecke).toFixed(1) + '"/>' : '') + '<rect class="hist-ok" x="' + x + '" y="' + (210 - hu).toFixed(1) + '" width="' + b + '" height="' + hu.toFixed(1) + '"/></g>');
    });
    z.push('<line class="hist-grund" x1="34" y1="210" x2="480" y2="210"/>');
    [0, 6, 12, 18].forEach(function (h) { z.push('<text class="hist-text" x="' + (34 + (h + 0.5) * sp).toFixed(1) + '" y="229" text-anchor="middle">' + h + ' Uhr</text>'); });
    return z.join("");
  }

  var d = wurzel.document;
  if (typeof module !== "undefined" && module.exports) { module.exports = { zerlege: zerlege, hoehen: hoehen, rechne: rechne, verlaufBild: verlaufBild }; }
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
      w.addEventListener("change", function () { seite = w.value; zeigeSeite(d); if (!teilseite) { zeigeWerte(); } adresse(); });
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
  if (!messwahl) {  // Straße, in der erst eine Messung läuft: nur die Karte
    if (wurzel.Karte) { alle("[data-lagekarte]").forEach(wurzel.Karte.lagekarte); }
    return;
  }

  // ---------------------------------------------------------------- Straßenseite
  var labor = d.documentElement.classList.contains("labor");
  var ansichten = alle("[data-ansicht]"), abschnitte = alle("details[data-reiter]").filter(function (x) { return labor || !x.classList.contains("labor"); });
  var eintrag = messwahl.value, ansicht = ansichten.length ? ansichten[0].getAttribute("data-ansicht") : null, offen = null;
  var filter = {}, mehr = false;  // gewählte Filter, nur was vom Standard abweicht; mehr: Feld mit weiteren Filtern offen
  var arten = abschnitte.map(function (x) { return x.getAttribute("data-reiter"); }), speicher = {};

  function kennt(id) {
    var o = alle("option", messwahl.closest(".messwahl")).filter(function (x) { return x.value && (x.value === id || x.getAttribute("data-auch") === id); })[0];
    return o ? o.value : null;
  }

  var FELDER = ["zeit", "tage", "ferien", "wetter", "ampel", "abschnitt"];
  function adresse() {
    if (teilseite || !messwahl) { return; }
    var neu = "#" + eintrag + FELDER.map(function (n) { return filter[n] ? "/" + n + "-" + filter[n] : ""; }).join("") + (offen ? "/" + offen : "") + (seite === "gehend" ? "/gehend" : "");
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
      var fw = d.querySelector("[data-fachwerkzeug]"), fa = werkzeug(id);
      fw.hidden = !fa;
      if (fa) { fw.href = fa; }
    }
    if (id !== ansicht && ansichten.some(function (a) { return a.getAttribute("data-ansicht") === id; })) {
      ansicht = id;
      filter = filter.zeit ? { zeit: filter.zeit } : {};  // Abschnitte und Wetter gehören zur Messung
    }
    zeigeAnsicht();
    zeigeWerte();
    abschnitte.forEach(fuelle);
  }

  var geladen = false;
  function ausAdresse() {
    var z = zerlege(wurzel.location.hash, kennt, arten);
    if (geladen && !z.eintrag && !z.abschnitt) { return; }  // Sprung innerhalb der Seite, etwa #messungen
    geladen = true;
    seite = z.seite;
    if (z.eintrag && ansichten.some(function (a) { return a.getAttribute("data-ansicht") === z.eintrag; })) { ansicht = z.eintrag; }
    filter = z.filter;
    mehr = z.mehr || !!(filter.tage || filter.ferien || filter.wetter || filter.ampel || filter.abschnitt);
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

  // Werte und Diagramme zur Auswahl in der Leiste. Tageszeiten und beide Richtungen stehen fertig in der Seite; für weitere Filter lädt die Seite die
  // Zellen der Messung nach und rechnet selbst (site/filter.js).
  var daten = {}, zellen = {};
  function hier() { return ansichten.filter(function (x) { return x.getAttribute("data-ansicht") === ansicht; })[0]; }
  function datenVon(a) {
    var id = a.getAttribute("data-ansicht"), s = a.querySelector("script.ansicht-daten");
    if (!daten[id] && s) { daten[id] = JSON.parse(s.textContent); }
    return daten[id];
  }
  function werkzeug(id) {  // Adresse der eigenen Seite mit allen Filtern
    var a = alle('[data-oben="analyse"] a[data-eintrag]').filter(function (x) { return x.getAttribute("data-eintrag") === id; })[0];
    return a ? a.href : null;
  }

  function ladeZellen(a) {  // Zellen beider Richtungen und die Auswahlfelder; null, solange sie laden
    var id = a.getAttribute("data-ansicht"), adr = werkzeug(id);
    if (zellen[id] || !adr) { return; }
    zellen[id] = { laedt: true };
    hole(adr).then(function (teil) {
      var k = teil.querySelector('[data-seite="kommend"]') || teil, g = teil.querySelector('[data-seite="gehend"]'), feld = a.querySelector(".filterfeld .controls");
      function lies(x) { var s = x && x.querySelector("script.filter-daten"); return s ? JSON.parse(s.textContent) : null; }
      zellen[id] = { kommend: lies(k), gehend: lies(g), standard: {} };
      function baue(n, s, richtung) {
        var block = d.importNode(s.parentNode, true), sel = block.querySelector("select");
        sel.id = "f-" + n + (richtung ? "-" + richtung : "") + "-" + id;
        if (richtung) { block.setAttribute("data-nur", richtung); }
        block.querySelector("label").htmlFor = sel.id;
        zellen[id].standard[n] = sel.options[0].value;
        sel.addEventListener("change", function () { setze(n, sel.value); });
        feld.appendChild(block);
      }
      FELDER.forEach(function (n) {
        var s = k.querySelector('select[data-feld="' + n + '"]'), sg = n === "ampel" && g && g.querySelector('select[data-feld="ampel"]');
        if (s) { baue(n, s, n === "ampel" ? "kommend" : null); }
        if (sg) { baue(n, sg, "gehend"); }  // die Grünphase ist je Richtung geschätzt, manchmal nur für eine
      });
      zeigeWerte();
    }).catch(function () {
      delete zellen[id];
      a.querySelector(".filterfeld .controls").innerHTML = '<p class="notice" role="note">Die Filter ließen sich nicht laden.</p>';
    });
  }

  function setze(name, wert) {
    var c = zellen[ansicht];
    if (wert === (c && c.standard ? c.standard[name] : "alle")) { delete filter[name]; } else { filter[name] = wert; }
    zeigeWerte();
    adresse();
  }

  var stand = null;  // was gerade zu sehen ist: {z, verlauf, geteilt, unbekannt, bezug}
  function zeigeWerte() {
    var a = hier(), D = a && datenVon(a);
    if (!D) { return; }
    var gehend = seite === "gehend" && !!D.gehend, f = {}, c = zellen[ansicht], feld = a.querySelector(".filterfeld"), svg = a.querySelector("svg[data-hist]");
    if (c && c.kommend) {  // Auswahl Ampelphase der gewählten Richtung
      alle("[data-nur]", feld).forEach(function (b) { b.hidden = b.getAttribute("data-nur") !== (gehend ? "gehend" : "kommend"); });
      var ampelfeld = alle('select[data-feld="ampel"]', feld).filter(function (s) { return !s.parentNode.hidden; })[0];
      if (filter.ampel && !(ampelfeld && alle("option", ampelfeld).some(function (o) { return o.value === filter.ampel; }))) { delete filter.ampel; adresse(); }
    }
    var fertig = !filter.tage && !filter.ferien && !filter.wetter && !filter.ampel && !filter.abschnitt, name = filter.zeit || "alle";
    var bis = svg ? +svg.getAttribute("data-bis") : 0;
    if ((mehr || !fertig || !D.zeiten[name]) && !(c && c.kommend)) { ladeZellen(a); c = zellen[ansicht]; }
    var bereit = !!(c && c.kommend);
    function hole_(richtung) {
      var R = richtung === "gehend" ? D.gehend : D;
      if (fertig && R.zeiten[name]) { return { z: R.zeiten[name], verlauf: R.verlauf, geteilt: R.geteilt, unbekannt: R.unbekannt }; }
      if (bereit && c[richtung]) { return rechne(wurzel.Auswahl, c[richtung], f, D.limit, bis); }
      return { z: R.zeiten.alle, verlauf: R.verlauf, geteilt: R.geteilt, unbekannt: R.unbekannt };  // noch am Laden
    }
    if (bereit) { FELDER.forEach(function (n) { f[n] = filter[n] || c.standard[n] || "alle"; }); }
    stand = hole_(gehend ? "gehend" : "kommend");
    var ganz = !gehend && fertig && name === "alle";
    var bezug = ganz ? null : gehend ? hole_("kommend").z : D.zeiten.alle, z = stand.z;
    var bezugName = gehend ? "Richtung zum Display" : "insgesamt", vor = gehend ? "Zum Display: " : "Insgesamt: ";
    if (bereit && filter.ampel) {  // eine Phase gegen alle Phasen derselben Stunden, alle Phasen gegen die ganze Messung dieser Richtung
      var phase = filter.ampel !== "takt", g = {};
      Object.keys(f).forEach(function (n) { g[n] = f[n]; });
      g.ampel = "takt";
      bezug = phase ? rechne(wurzel.Auswahl, c[gehend ? "gehend" : "kommend"], g, D.limit, bis).z : (gehend ? D.gehend : D).zeiten.alle;
      bezugName = phase ? "alle Phasen" : "insgesamt";
      vor = phase ? "Alle Phasen: " : "Insgesamt: ";
    }
    stand.bezug = bezug;
    stand.bezugName = bezugName;

    // Leiste und Filterfeld
    alle("[data-zeit]", a).forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-zeit") === name)); });
    alle("[data-richtung]", a).forEach(function (b) { b.setAttribute("aria-pressed", String((b.getAttribute("data-richtung") === "gehend") === gehend)); });
    var knopf = a.querySelector("[data-mehrfilter]");
    knopf.setAttribute("aria-expanded", String(mehr));
    knopf.parentNode.hidden = !werkzeug(ansicht);
    feld.hidden = !mehr;
    feld.toggleAttribute("aria-busy", !bereit);
    var ampelhinweis = feld.querySelector("[data-ampelhinweis]");
    if (ampelhinweis) {
      ampelhinweis.textContent = !bereit ? "" : filter.ampel ? "Die Phasen sind aus den Daten geschätzt, die Signalzeiten sind nicht bekannt. Es zählen nur Stunden mit festem Ampelprogramm. Werte je Stunde gelten je Stunde dieser Phase." :
        !ampelfeld ? "Die Ampelphase ließ sich hier nur " + (gehend ? "für die Fahrtrichtung zum Display" : "für den Gegenverkehr") + " schätzen." : "";
    }
    if (bereit) { alle("select[data-feld]", feld).forEach(function (s) { s.value = f[s.getAttribute("data-feld")]; }); }
    alle("[data-gegenverkehr]", a).forEach(function (h) { h.hidden = !gehend; });

    // Zeile mit der Auswahl
    var teile = [];
    if (fertig && z.zeit) { teile.push(z.zeit); } else if (bereit) {
      alle("select[data-feld]", feld).forEach(function (s) { if (!s.parentNode.hidden && filter[s.getAttribute("data-feld")]) { teile.push(s.options[s.selectedIndex].text); } });
      if (filter.zeit === "schulweg" && !filter.tage) { teile.push("Mo–Fr ohne Feiertage"); }
    } else { teile.push("Wird geladen …"); }
    if (gehend) { teile.push("Gegenverkehr"); }
    teile.push(z.n + "\u00a0Fahrzeuge" + (z.wenige ? " (wenige, Werte unsicher)" : ""));
    a.querySelector("[data-stand]").textContent = teile.join(" · ");
    a.querySelector("[data-zurueck]").hidden = ganz;
    var fw = a.querySelector("[data-ferienwahl]");  // Vorschlag beim Schulweg, wo die Messung beides enthält
    if (fw) {
      fw.hidden = filter.zeit !== "schulweg" || !!filter.tage || !!filter.abschnitt;
      fw.querySelector("span").hidden = !!filter.ferien;
      alle("[data-ferien]", fw).forEach(function (b) { b.setAttribute("aria-pressed", String(b.getAttribute("data-ferien") === filter.ferien)); });
    }

    // Werte
    var w = { bezug: stand.bezugName, unbekannt: stand.unbekannt, bezug_v85: "", bezug_quote: "", bezug_rate: "" };
    if (bezug && bezug.v85 !== "–") {
      w.bezug_v85 = vor + bezug.v85 + " km/h";
      w.bezug_quote = stand.unbekannt ? "" : vor + bezug.quote;
      w.bezug_rate = vor + bezug.rate;
    }
    alle("[data-wert]", a).forEach(function (x) { var n = x.getAttribute("data-wert"); x.textContent = n in w ? w[n] : z[n]; });
    var p = a.querySelector("[data-stufe]"), median = a.querySelector("[data-median]"), t = a.querySelector("svg[data-verlauf]");
    if (p) { p.className = "punkt " + (z.stufe || "ohne"); }
    if (median) { median.hidden = !z.vergleich; }

    if (svg) { zeigeHist(svg, z, bezug && bezug.h, D.limit); }
    if (t && stand.verlauf) {
      var pt = t.closest(".tafelbild").querySelector(".ablesen");
      pt.setAttribute("data-text", "Ein Balken je Stunde" + (filter.ampel ? " dieser Ampelphase" : "") + ", im Mittel " + (fertig ? "aller" : "der gewählten") + " Tage. Antippen zeigt den Wert.");
      ablesenAus(t.closest(".tafelbild"));
      var m = 0;
      [stand.verlauf, D.verlauf].forEach(function (v) { (v || []).forEach(function (x) { if (x) { m = Math.max(m, x[0]); } }); });
      t.innerHTML = verlaufBild(stand.verlauf, stand.geteilt, m || 1, function (h) { return z.std.indexOf(h) < 0; });
    }
  }

  function zeigeHist(h, z, vergleich, limit) {
    var kasten = h.closest(".tafelbild"), linie = kasten.querySelector("[data-vergleichslinie]");
    kasten.classList.toggle("leer", !z.h);
    linie.hidden = !z.h || !vergleich;
    if (z.h) {
      var hoechster = Math.max(Math.max.apply(null, z.h), vergleich ? Math.max.apply(null, vergleich) : 0) || 1;
      var hoch = hoehen(z.h, 176, hoechster), von = +h.getAttribute("data-von"), breite = 480 / z.h.length;
      alle("rect", h).forEach(function (r, i) { r.setAttribute("y", (210 - hoch[i]).toFixed(1)); r.setAttribute("height", hoch[i]); });
      h.querySelector(".hist-vergleich").setAttribute("d", vergleich ? "M0 210" + hoehen(vergleich, 176, hoechster).map(function (y, i) {
        return "V" + (210 - y).toFixed(1) + "H" + ((i + 1) * breite).toFixed(1);
      }).join("") : "");
      var x = (z.v85 + 0.5 - von) * breite, l = h.querySelector(".hist-v85"), m = h.querySelector(".marke-v85"), lm = h.querySelector(".marke-limit");
      var links = !limit || z.v85 <= limit;
      l.setAttribute("x1", x.toFixed(1)); l.setAttribute("x2", x.toFixed(1));
      m.textContent = "V85 " + z.v85;
      m.setAttribute("x", (x + (links ? -6 : 6)).toFixed(1)); m.setAttribute("text-anchor", links ? "end" : "start");
      if (lm) {
        var lx = (limit + 1 - von) * breite;
        lm.setAttribute("x", (lx + (links ? 6 : -6)).toFixed(1)); lm.setAttribute("text-anchor", links ? "start" : "end");
      }
      h.setAttribute("aria-label", "Balken je km/h. V85: " + z.v85 + " km/h.");
    }
    ablesenAus(kasten, z.h ? null : "Zu wenige Fahrzeuge in dieser Auswahl für ein Bild.");
  }

  function ablesenAus(kasten, text) {
    var p = kasten.querySelector(".ablesen");
    p.textContent = text || p.getAttribute("data-text");
    markiere(kasten, null);
  }
  function markiere(kasten, balken) {  // der Balken, dessen Wert über dem Bild steht
    alle(".gewaehlt", kasten).forEach(function (b) { if (b !== balken) { b.classList.remove("gewaehlt"); } });
    if (balken) { balken.classList.add("gewaehlt"); }
  }

  ansichten.forEach(function (a) {
    var l = a.querySelector(".leiste");
    if (l) {
      l.hidden = false;
      l.addEventListener("click", function (ev) {
        var b = ev.target.closest("button");
        if (!b) { return; }
        if (b.hasAttribute("data-mehrfilter")) { mehr = !mehr; zeigeWerte(); return; }
        if (b.hasAttribute("data-richtung")) { seite = b.getAttribute("data-richtung"); zeigeSeite(d); zeigeWerte(); adresse(); return; }
        setze("zeit", b.getAttribute("data-zeit"));
      });
      a.querySelector("[data-zurueck]").addEventListener("click", function () {
        filter = {};
        seite = "kommend";
        zeigeSeite(d);
        zeigeWerte();
        adresse();
        l.querySelector("button").focus({ preventScroll: true });
      });
    }
    alle("[data-ferien]", a).forEach(function (b) {  // ein zweiter Klick hebt die Wahl auf
      b.addEventListener("click", function () { var w = b.getAttribute("data-ferien"); setze("ferien", filter.ferien === w ? "alle" : w); });
    });
    alle("svg.bild", a).forEach(function (svg) {
      var kasten = svg.closest(".tafelbild"), p = kasten.querySelector(".ablesen"), hist = svg.hasAttribute("data-hist");
      function lies(ev) {
        var r = svg.getBoundingClientRect(), x = (ev.clientX - r.left) / r.width * 480, text = null, balken = null, z = stand && stand.z;
        function anteil(v) { return komma(v / 10, v < 10 ? 2 : 1) + " %"; }
        if (!z) { return; }
        if (hist && z.h) {
          var i = Math.floor(x / (480 / z.h.length));
          if (i >= 0 && i < z.h.length) {
            balken = svg.querySelectorAll("rect")[i];
            text = (i + +svg.getAttribute("data-von")) + " km/h: " + anteil(z.h[i]) + " der Fahrzeuge" + (stand.bezug && stand.bezug.h ? " (" + stand.bezugName + " " + anteil(stand.bezug.h[i]) + ")" : "");
          }
        } else if (!hist) {
          var h = Math.floor((x - 34) / (446 / 24)), w = stand.verlauf && stand.verlauf[h];
          if (w) { balken = svg.querySelector('[data-std="' + h + '"]'); text = h + " bis " + (h + 1) + " Uhr: " + komma(w[0], w[0] < 10 ? 1 : 0) + " Fahrzeuge je Stunde" + (stand.geteilt ? ", " + Math.round(w[1]) + " % im Limit" : ""); }
        }
        if (text) { p.textContent = text; markiere(kasten, balken); } else if (!hist || z.h) { ablesenAus(kasten); }
      }
      svg.addEventListener("pointermove", lies);
      svg.addEventListener("pointerdown", lies);
      svg.addEventListener("pointerleave", function (ev) {  // nach dem Antippen bleibt der Wert stehen
        if (ev.pointerType !== "touch" && (!hist || (stand && stand.z.h))) { ablesenAus(kasten); }
      });
    });
    var wz = a.querySelector("[data-werkzeug]"), adr = werkzeug(a.getAttribute("data-ansicht"));
    if (wz && adr) { wz.href = adr; }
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
