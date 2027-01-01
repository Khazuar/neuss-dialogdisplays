// SPDX-License-Identifier: MIT
// Auswahl nach Tageszeit, Tagen, Schulferien, Abschnitt und Verhaltensgruppe auf den Detailseiten der Standorte.
// Liest ausschliesslich die Datentabelle (script.filter-daten) der eigenen Seite und rechnet daraus Kennzahlen und
// Histogramm. Keine Verbindungen zu anderen Servern, nichts wird gespeichert. Datenformat: gruppen.py (Zellen) und
// verhalten.py (Verhaltensgruppen je Abschnitt), Beschreibung in docs/verhalten.md.
// Eine Auswahl ist die Summe der Zellen (Tagschluessel, Stunde); Tage in den Schulferien haben den Tagschluessel + 10. Eine Verhaltensgruppe hat ein festes Geschwindigkeitsprofil
// (2-km/h-Klassen) und je Zelle eine erwartete Zahl von Fahrzeugen (Summe der Stundenraten des Modells, das Tageszeit, Licht,
// Wetter, Ferien und Verkehrsmenge kennt). Fuer eine Auswahl ist die Gruppe: Summe der erwarteten Fahrzeuge mal Profil.
// Fahrzeuge werden den Gruppen nicht zugeordnet; das Modell enthaelt alle aufgezeichneten Fahrten, auch den Rauschboden.
(function (wurzel) {
  "use strict";

  var ZEIT = {
    alle: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23],
    nacht: [22, 23, 0, 1, 2, 3, 4, 5], vormittag: [6, 7, 8, 9, 10, 11], nachmittag: [12, 13, 14, 15, 16, 17, 18],
    abend: [19, 20, 21], schulweg: [7]
  };
  var FERIEN = 10;  // gruppen.FERIEN: Tagschluessel ab hier liegen in den Schulferien
  var TAGE = { alle: [0, 1, 2, 3, 4, 5, 6, 7], werktag: [0, 1, 2, 3, 4], samstag: [5], sonn: [6, 7] };
  for (var i = 0; i < 8; i++) { TAGE[String(i)] = [i]; }
  for (var name in TAGE) { TAGE[name] = TAGE[name].concat(TAGE[name].map(function (t) { return t + FERIEN; })); }  // mit und ohne Ferien; datenFuer trennt
  var HIST = { B: 600, H: 312, L: 50, R: 12, T: 46, U: 52, BREITE_MAX: 5, MIN_FAHRZEUGE: 50, WENIG_FAHRZEUGE: 1000, VMAX: 255 };
  var PROFIL_BREITE = 2;  // km/h je Klasse der Profile (verhalten.py), die letzte Klasse ist "ab 90"

  // Histogramm {v: Anzahl} der Auswahl (cleaned oder Rauschboden) und die Summe der aufgezeichneten Stunden dieser Zellen
  var WETTER_NAMEN = { trocken: "Ohne Regen", regentage: "Regentage, ohne Regen", trockentage: "Trockene Tage" };

  function waehle(daten, zeit, tage, rausch) {
    var quelle = rausch ? daten.r : daten.z, hist = {}, stunden = 0;
    var ts = TAGE[tage] || [], hs = ZEIT[zeit] || [];
    for (var a = 0; a < ts.length; a++) {
      for (var b = 0; b < hs.length; b++) {
        var key = ts[a] + "|" + hs[b];
        stunden += (daten.tage && daten.tage[key]) || 0;
        var zelle = quelle && quelle[key];
        if (!zelle) { continue; }
        for (var j = 0; j < zelle.length; j += 2) { hist[zelle[j]] = (hist[zelle[j]] || 0) + zelle[j + 1]; }
      }
    }
    return { hist: hist, stunden: stunden };
  }

  function summe(hist) {
    var s = 0;
    for (var v in hist) { s += hist[v]; }
    return s;
  }

  // Erwartete Fahrzeuge einer Verhaltensgruppe (Nummer k ab 1) in der Auswahl, verteilt nach ihrem Profil auf km/h-Werte:
  // eine 2-km/h-Klasse je zur Haelfte auf ihre beiden Werte, die letzte Klasse (ab 90) auf 91. Gibt {hist, n} oder null.
  function verhaltensgruppe(daten, zeit, tage, k) {
    var vg = daten.verhalten;
    if (!vg || !vg.profile || !vg.profile[k - 1]) { return null; }
    var ts = TAGE[tage] || [], hs = ZEIT[zeit] || [], n = 0, a, b;
    for (a = 0; a < ts.length; a++) {
      for (b = 0; b < hs.length; b++) {
        var r = vg.raten[ts[a] + "|" + hs[b]];
        if (r) { n += r[k - 1]; }
      }
    }
    var prof = vg.profile[k - 1], hist = {}, letzte = prof.length - 1;
    for (var j = 0; j < prof.length; j++) {
      var m = n * prof[j];
      if (m <= 0) { continue; }
      if (j === letzte) { hist[91] = (hist[91] || 0) + m; continue; }
      hist[PROFIL_BREITE * j] = (hist[PROFIL_BREITE * j] || 0) + m / 2;
      hist[PROFIL_BREITE * j + 1] = (hist[PROFIL_BREITE * j + 1] || 0) + m / 2;
    }
    return { hist: hist, n: n };
  }

  function sortiert(hist) {
    return Object.keys(hist).map(Number).sort(function (a, b) { return a - b; });
  }

  function quantilWert(hist, vs, n, q) {
    var kum = 0;
    for (var i = 0; i < vs.length; i++) {
      kum += hist[vs[i]];
      if (kum >= q * n - 1e-9) { return vs[i]; }
    }
    return vs.length ? vs[vs.length - 1] : null;
  }

  function toleranz(v) { return v < 100 ? 3 : Math.ceil(0.03 * v); }

  // groesste ganze Geschwindigkeit, die noch als eingehalten zaehlt (dsd2csv.eingehalten_bis): Limit + 3 km/h
  function eingehaltenBis(limit) {
    var v = limit;
    while (v + 1 - toleranz(v + 1) <= limit) { v++; }
    return v;
  }

  // Farbklasse eines Tempos (strassenseite.tempo_art); marke: kleinstes Tempo mit Aufprall 30, aus der Datentabelle (dsd2csv.aufprall_marke)
  function tempoArt(v, limit, marke) { return !limit || v <= eingehaltenBis(limit) ? "ok" : marke && v >= marke ? "auf" : "ueber"; }

  // qualifiziert: Anteil bis Limit + 3 km/h; aufprall: Anteil ab marke
  function kennzahlen(hist, limit, marke) {
    var vs = sortiert(hist), n = 0, summeV = 0, auf = 0, okq = 0, i, v;
    for (i = 0; i < vs.length; i++) {
      v = vs[i]; n += hist[v]; summeV += v * hist[v];
      if (limit && marke && v >= marke) { auf += hist[v]; }
      if (limit && v - toleranz(v) <= limit) { okq += hist[v]; }
    }
    if (n <= 0) { return null; }
    return {
      n: n, mittel: summeV / n, v85: quantilWert(hist, vs, n, 0.85), v95: quantilWert(hist, vs, n, 0.95), v99: quantilWert(hist, vs, n, 0.99),
      qualifiziert: limit ? 100 * okq / n : null, aufprall: limit && marke ? 100 * auf / n : null
    };
  }

  // wie seiten_bauen.klassenbreite: mit Limit nur Breiten, bei denen Limit + 3 und Aufprall 30 auf Klassengrenzen fallen
  function klassenbreite(hist, n, limit, marke) {
    var vs = sortiert(hist), q1 = quantilWert(hist, vs, n, 0.25), q3 = quantilWert(hist, vs, n, 0.75), iqr = q3 - q1;
    if (n < 2 || iqr <= 0) { return 1; }
    var b = Math.max(1, Math.min(HIST.BREITE_MAX, Math.round(2 * iqr * Math.pow(n, -1 / 3)))), spanne = limit && marke ? marke - eingehaltenBis(limit) - 1 : 0;
    while (spanne > 0 && spanne % b) { b--; }
    return b;
  }

  function de(x, stellen) {
    return x.toLocaleString("de-DE", { minimumFractionDigits: stellen, maximumFractionDigits: stellen });
  }

  function schrittNice(maximum) {
    var s = [0.1, 0.2, 0.5, 1, 2, 5, 10, 20, 50];
    for (var i = 0; i < s.length; i++) { if (maximum / s[i] <= 5) { return s[i]; } }
    return 100;
  }

  // Histogramm als SVG-Text (gleiche Klassen wie auf den uebrigen Seiten); Hoehe = Fahrzeuge je Stunde in der Klasse,
  // bezogen auf opt.stunden; ohne Stunden Anteil der Fahrzeuge je km/h in %.
  // hist: alle Fahrzeuge der Auswahl; opt.vorder: Teil davon (Gruppe oder Rest), farbig bis zur Hoehe seiner Werte, der Rest grau;
  // opt.linie: Kurve der Gruppe als Linie; opt.aufprall: kleinstes Tempo mit Aufprall 30 (Grenze der Farben).
  function histogrammSvg(hist, kz, limit, opt) {
    opt = opt || {};
    var vs = sortiert(hist), n = kz.n, breite = klassenbreite(hist, n, limit, opt.aufprall), stunden = opt.stunden > 0 ? opt.stunden : 0;
    function hoehe(c) { return stunden ? c / stunden : 100 * c / n / breite; }
    var oben = quantilWert(hist, vs, n, 0.9999) + 3;
    oben = Math.min(Math.max(oben, limit ? limit + 15 : 0), vs[vs.length - 1]);
    var von = Math.floor(vs[0] / 10) * 10, bis = Math.max(Math.ceil(oben / 10) * 10, von + 10);
    var versatz = limit ? (eingehaltenBis(limit) + 1) % breite : 0, i, v, start, a;
    function nachKlassen(h) {
      var k = {}, s;
      for (var w in h) {
        v = Number(w);
        if (v < von || v > bis) { continue; }
        s = v - (((v - versatz) % breite) + breite) % breite;
        k[s] = (k[s] || 0) + h[w];
      }
      return k;
    }
    var klassen = nachKlassen(hist), vorder = opt.vorder ? nachKlassen(opt.vorder) : null, linie = opt.linie ? nachKlassen(opt.linie) : null;
    var erster = von - (((von - versatz) % breite) + breite) % breite, liste = [], ymax = 0;
    for (start = erster; start <= bis; start += breite) {
      a = hoehe(klassen[start] || 0);
      ymax = Math.max(ymax, a);
      liste.push([start, klassen[start] || 0, a]);
    }
    var schritt = schrittNice(ymax), ytop = Math.max(schritt, Math.ceil(ymax / schritt) * schritt);
    var pw = HIST.B - HIST.L - HIST.R, ph = HIST.H - HIST.T - HIST.U, sc = pw / (bis - von + 1);
    function x(w) { return HIST.L + (w - 0.5 - von) * sc; }
    function y(p) { return HIST.T + ph * (1 - p / ytop); }
    var s = ['<svg class="hist" viewBox="0 0 ' + HIST.B + ' ' + HIST.H + '" role="img" aria-label="Histogramm der Auswahl, Klassenbreite ' + breite + ' km/h"' +
             ' data-von="' + von + '" data-bis="' + bis + '" data-sc="' + sc + '" data-breite="' + breite + '" data-versatz="' + versatz + '">'];
    if (opt.bereich) {  // gewaehlter Geschwindigkeitsbereich: hinterlegtes Band
      var bv = Math.max(opt.bereich.von, von), bb = Math.min(opt.bereich.bis, bis);
      if (bb >= bv) {
        s.push('<rect class="hist-bereich" x="' + x(bv).toFixed(1) + '" y="' + HIST.T + '" width="' + ((bb - bv + 1) * sc).toFixed(1) + '" height="' + ph + '"/>');
      }
    }
    var k = Math.round(ytop / schritt);
    for (i = 0; i <= k; i++) {
      a = i * schritt;
      s.push('<line class="hist-gitter" x1="' + HIST.L + '" x2="' + (HIST.B - HIST.R) + '" y1="' + y(a).toFixed(1) + '" y2="' + y(a).toFixed(1) + '"/>' +
             '<text class="hist-text" x="' + (HIST.L - 5) + '" y="' + (y(a) + 4).toFixed(1) + '" text-anchor="end">' + (schritt < 1 ? de(a, 1) : Math.round(a)) + (stunden ? '' : ' %') + '</text>');
      if (i === k && stunden) {
        s.push('<text class="hist-text" x="' + HIST.L + '" y="' + (HIST.T - 8) + '" text-anchor="start">je Stunde</text>');
      }
    }
    var tick = bis - von <= 130 ? 10 : 20;
    for (v = von; v <= bis; v += tick) {
      s.push('<line class="hist-gitter" x1="' + (x(v) + sc / 2).toFixed(1) + '" x2="' + (x(v) + sc / 2).toFixed(1) + '" y1="' + (HIST.T + ph) + '" y2="' + (HIST.T + ph + 4) + '"/>' +
             '<text class="hist-text" x="' + (x(v) + sc / 2).toFixed(1) + '" y="' + (HIST.T + ph + 19) + '" text-anchor="middle"' + ((v / tick) % 2 ? ' data-schmal-weg' : '') + '>' + v + '</text>');
    }
    s.push('<text class="hist-text" x="' + (HIST.L + pw / 2) + '" y="' + (HIST.H - 6) + '" text-anchor="middle">Geschwindigkeit in km/h</text>');
    for (i = 0; i < liste.length; i++) {
      if (!liste[i][1]) { continue; }
      var bisw = liste[i][0] + breite - 1, bereich = breite === 1 ? liste[i][0] : liste[i][0] + "–" + bisw;
      var breiteX = Math.max(0.5, breite * sc - 0.6).toFixed(1), farbe = "hist-" + tempoArt(liste[i][0], limit, opt.aufprall);
      var titel = bereich + ' km/h: ' + de(liste[i][1], 0) + ' Fahrzeuge (' + (stunden ? de(liste[i][2], 2) + ' je Stunde' : de(100 * liste[i][1] / n, 2) + ' %') + ')';
      if (vorder) {  // alle Fahrzeuge grau, der Teil der Auswahl farbig bis zur Hoehe seiner Werte
        var teil = Math.min(vorder[liste[i][0]] || 0, liste[i][1]), at = hoehe(teil);
        s.push('<rect class="hist-grau" x="' + x(liste[i][0]).toFixed(1) + '" y="' + y(liste[i][2]).toFixed(1) + '" width="' + breiteX +
               '" height="' + (HIST.T + ph - y(liste[i][2])).toFixed(1) + '"><title>' + titel + '</title></rect>');
        if (teil > 0) {
          s.push('<rect class="' + farbe + '" x="' + x(liste[i][0]).toFixed(1) + '" y="' + y(at).toFixed(1) + '" width="' + breiteX +
                 '" height="' + (HIST.T + ph - y(at)).toFixed(1) + '"><title>' + bereich + ' km/h: ' + de(teil, 0) + ' von ' + de(liste[i][1], 0) + ' Fahrzeugen</title></rect>');
        }
      } else {
        s.push('<rect class="' + farbe + '" x="' + x(liste[i][0]).toFixed(1) + '" y="' + y(liste[i][2]).toFixed(1) + '" width="' + breiteX +
               '" height="' + (HIST.T + ph - y(liste[i][2])).toFixed(1) + '"><title>' + titel + '</title></rect>');
      }
    }
    if (linie) {
      var punkte = [];
      for (start = erster; start <= bis; start += breite) {
        punkte.push((x(start) + breite * sc / 2).toFixed(1) + "," + y(hoehe(linie[start] || 0)).toFixed(1));
      }
      s.push('<polyline class="hist-modell" points="' + punkte.join(" ") + '"/>');
    }
    var marken = [];
    if (limit && limit >= von && limit <= bis) { marken.push([x(limit + 1), "Limit " + limit, "hist-limit"]); }
    for (i = 0; i < marken.length; i++) {
      var ty = 14, ende = marken[i][0] > HIST.B - 90;
      s.push('<line class="' + marken[i][2] + '" x1="' + marken[i][0].toFixed(1) + '" x2="' + marken[i][0].toFixed(1) + '" y1="' + (ty - 12) + '" y2="' + (HIST.T + ph) + '"/>' +
             '<text class="hist-text ' + marken[i][2] + '-text" x="' + (marken[i][0] + (ende ? -4 : 4)).toFixed(1) + '" y="' + ty + '" text-anchor="' + (ende ? "end" : "start") + '">' + marken[i][1] + '</text>');
    }
    s.push("</svg>");
    return { svg: s.join(""), breite: breite };
  }

  // Zelle mit der Quote auf ihrer Farbe (farbskala.js, erzeugt aus farbskala.py)
  function quoteZelle(q) {
    var F = wurzel.Farbskala || (typeof globalThis !== "undefined" ? globalThis.Farbskala : null);
    return '<td class="num quote"' + (F ? F.stil(q) : "") + '>' + de(q, 2) + ' %</td>';
  }

  // optionen.gesamt: Daten des ganzen Zeitraums (alle Abschnitte, Zeiten, Tage, Wetter), Bezug der grauen Gesamtkurve (Standard: daten);
  // optionen.isoliert: die Auswahl allein darstellen, Hoehe bezogen auf die Auswahl (frueheres Verhalten) statt auf alle Fahrzeuge.
  function ergebnisHtml(daten, auswahl, optionen) {
    optionen = optionen || {};
    var limit = daten.limit, marke = daten.aufprall, gruppe = auswahl.gruppe || "alle", rausch = gruppe === "rausch", vg = /^v\d+$/.test(gruppe);
    var basis = waehle(daten, auswahl.zeit, auswahl.tage, false), rauschHist = null, nBasis;
    if (rausch || vg) {  // alle aufgezeichneten Fahrten (Fahrzeuge und Rauschboden) grau: das Verhaltensmodell enthaelt auch den Rauschboden
      rauschHist = waehle(daten, auswahl.zeit, auswahl.tage, true).hist;
      var alle = {}, w;
      for (w in basis.hist) { alle[w] = basis.hist[w]; }
      for (w in rauschHist) { alle[w] = (alle[w] || 0) + rauschHist[w]; }
      basis = { hist: alle, stunden: basis.stunden };
    }
    nBasis = summe(basis.hist);
    if (nBasis < 1) { return "<p>Für diese Auswahl liegen keine Fahrzeuge vor.</p>"; }
    var vorder = null, linie = null, anteil = false, titel = "Kennzahlen der Auswahl", name = null;
    if (rausch) { vorder = rauschHist; anteil = true; titel = "Kennzahlen des Rauschbodens (aus den Fahrten herausgerechnet)"; }
    if (vg) {
      var nr = parseInt(gruppe.slice(1), 10), g = verhaltensgruppe(daten, auswahl.zeit, auswahl.tage, nr);
      if (!g) { return "<p>Für diese Auswahl gibt es keine Verhaltensgruppen.</p>"; }
      name = (daten.verhalten.namen && daten.verhalten.namen[nr - 1]) || ("Gruppe " + nr);
      vorder = linie = g.hist;
      anteil = true;
      titel = "Kennzahlen der Verhaltensgruppe " + name + " (Schätzung des Modells)";
    }
    // Geschwindigkeitsbereich (auswahl.bereich {von, bis}, km/h, beide eingeschlossen): Kennzahlen nur aus diesem Bereich; das Histogramm zeigt
    // weiter alles, mit dem Bereich hinterlegt
    var bereich = auswahl.bereich || null, nOhneBereich = nBasis;
    function imBereich(h) {
      if (!bereich || !h) { return h; }
      var out = {};
      for (var w in h) { if (Number(w) >= bereich.von && Number(w) <= bereich.bis) { out[w] = h[w]; } }
      return out;
    }
    var histVoll = basis.hist, vorderVoll = vorder, kzVoll = kennzahlen(histVoll, limit, marke);
    if (bereich) {
      basis = { hist: imBereich(basis.hist), stunden: basis.stunden };
      vorder = imBereich(vorder);
      nBasis = summe(basis.hist);
      titel += " im Bereich " + bereich.von + " bis " + bereich.bis + " km/h";
    }
    var kzAlle = kennzahlen(basis.hist, limit, marke), kz = vorder ? kennzahlen(vorder, limit, marke) : kzAlle;
    var bild = histogrammTeil(daten, auswahl, optionen, histVoll, kzVoll, vorderVoll, linie, kz, nOhneBereich, rausch, vg, limit, basis.stunden, bereich);
    if (!kz || kz.n < 0.5) {
      return (bereich ? "<p>Im gewählten Bereich (" + bereich.von + " bis " + bereich.bis + " km/h) liegen keine Fahrzeuge dieser Auswahl.</p>" :
        rausch ? "<p>Für diese Auswahl wurde kein Rauschboden herausgerechnet.</p>" : "<p>Für diese Auswahl liegt nichts in dieser Gruppe.</p>") + (bereich ? bild : "");
    }
    var je = basis.stunden ? de(kz.n / basis.stunden, 1) : "–";
    if (bereich && !anteil) { anteil = true; nBasis = nOhneBereich; }
    var html = '<div class="tablewrap"><table><caption class="muted">' + titel + '</caption><thead><tr><th class="num">Fahrzeuge</th>' +
      (anteil ? '<th class="num">Anteil an allen</th>' : "") + '<th class="num">je Stunde</th>' +
      (limit ? '<th class="num">Einhaltung</th>' + (marke ? '<th class="num">ab ' + marke + ' km/h (Aufprall 30)</th>' : "") : "") +
      '<th class="num">Ø km/h</th><th class="num">V85</th><th class="num">V95</th><th class="num">V99</th>' +
      '</tr></thead><tbody><tr><td class="num">' + de(Math.round(kz.n), 0) + '</td>' + (anteil ? '<td class="num">' + de(100 * kz.n / nBasis, 1) + ' %</td>' : "") +
      '<td class="num">' + je + '</td>';
    if (limit && daten.erstAb) {
      html += '<td class="num">–</td>' + (marke ? '<td class="num">–</td>' : "");
    } else if (limit) {
      html += quoteZelle(kz.qualifiziert) + (marke ? '<td class="num">' + de(kz.aufprall, 2) + ' %</td>' : "");
    }
    html += '<td class="num">' + de(kz.mittel, 1) + '</td><td class="num">' + kz.v85 + '</td><td class="num">' + kz.v95 + '</td><td class="num">' + kz.v99 + '</td>';
    html += '</tr></tbody></table></div>';
    if (limit && daten.erstAb) {
      html += '<p class="muted">Einhaltung nicht bestimmbar: Das Gerät zeichnete erst ab ' + daten.erstAb + ' km/h auf, langsamere Fahrzeuge fehlen.</p>';
    }
    if (daten.tageAlle) {  // nur trockene Stunden: wie viel von der Auswahl bleibt
      var alleStunden = waehle({ tage: daten.tageAlle, z: {} }, auswahl.zeit, auswahl.tage, false).stunden;
      var wName = WETTER_NAMEN[daten.wetter] || "Nur trockene Stunden";
      html += '<p class="muted">' + wName + ': ' + de(basis.stunden, 0) + ' von ' + de(alleStunden, 0) + ' vollständig aufgezeichneten Stunden der Auswahl' +
        (alleStunden ? ' (' + de(100 * basis.stunden / alleStunden, 0) + ' %)' : '') +
        (daten.anzahlTage !== undefined && daten.anzahlTage !== null ? '; im ganzen Zeitraum ' + de(daten.anzahlTage, 0) + (daten.anzahlTage === 1 ? ' Tag' : ' Tage') + ' mit solchen Stunden' : '') + '.</p>';
    }
    if (daten.ampel) {  // Zeitscheibe nach dem Ampeltakt
      html += '<p class="muted">Ampelphase: nur Stunden der Programmzeiten des Takts, deren Tag eine Phase hat (Abschnitt „Verkehrstaktung“). ' +
        'Jede Zeitscheibe zählt von einer Stunde nur ihren Anteil am Umlauf, hier zusammen ' + de(basis.stunden, 0) + ' Stunden: Raten je Stunde ' +
        'gelten je Stunde dieser Phase und sind zwischen den Scheiben vergleichbar. Vom Rauschboden verliert jede Scheibe ebenso ihren Anteil.</p>';
    }
    if (limit) {
      html += '<p class="muted">Einhaltung: Anteil der Fahrzeuge bis ' + eingehaltenBis(limit) + ' km/h (Tempolimit und 3 km/h Toleranz). V85: 85 von 100 Fahrzeugen fahren höchstens so schnell.</p>';
    }
    if (vg) {
      html += '<p class="muted">Die Gruppe ist eine Schätzung: Ihre Form ist fest (2-km/h-Klassen, die V-Werte sind deshalb nur auf etwa 2 km/h genau), ' +
        'ihre Menge folgt aus dem Modell für die Stunden der Auswahl (Tageszeit, Licht, Wetter, Ferien, Verkehrsmenge). Fahrzeuge werden ' +
        'den Gruppen nicht zugeordnet; Stunden ohne Wetterdaten fehlen im Modell.</p>';
    }
    if (anteil && nBasis < HIST.WENIG_FAHRZEUGE) {
      html += '<p class="muted">Wenige Fahrzeuge in dieser Auswahl: Die Anteile der Gruppen sind unsicher.</p>';
    }
    return html + bild;
  }

  // Was die Farben der Saeulen heissen, mit den Grenzen dieses Limits
  function farbtext(limit, marke) {
    if (!limit) { return ""; }
    var bis = eingehaltenBis(limit);
    return ": blau eingehalten (bis " + bis + " km/h, mit 3 km/h Toleranz), orange zu schnell" + (marke ? ", rot Aufprall 30 (ab " + marke + " km/h)" : "");
  }

  // Histogramm der Auswahl (immer ueber alle Geschwindigkeiten; ein gewaehlter Bereich ist hinterlegt) mit Unterschrift.
  function histogrammTeil(daten, auswahl, optionen, hist, kzHist, vorder, linie, kz, nAlle, rausch, vg, limit, stundenAuswahl, bereich) {
    var basis = { hist: hist, stunden: stundenAuswahl }, nBasis = nAlle, kzAlle = kzHist;
    if (nBasis < HIST.MIN_FAHRZEUGE) { return "<p class=\"muted\">Zu wenige Fahrzeuge für ein Histogramm.</p>"; }
    // Gesamtkurve: alle Fahrzeuge des ganzen Zeitraums grau, die Auswahl farbig in derselben Hoehe-Skala (Anteil an allen); so zeigt sich, wie
    // klein oder gross die Auswahl ist. Mit "isoliert" stattdessen nur die Auswahl, Hoehe bezogen auf sie selbst.
    var gesamt = null, gesamtN = 0, gesamtQuelle = optionen.gesamt || daten;
    if (!optionen.isoliert) {
      var gh = waehle(gesamtQuelle, "alle", "alle", false).hist;
      if (rausch || vg) {
        var gr = waehle(gesamtQuelle, "alle", "alle", true).hist;
        for (var q in gr) { gh[q] = (gh[q] || 0) + gr[q]; }
      }
      gesamtN = summe(gh);
      if (gesamtN > nBasis * 1.0005 || (vorder && gesamtN > 0)) { gesamt = gh; }
    }
    var bezug = gesamt ? waehle(gesamtQuelle, "alle", "alle", false).stunden : basis.stunden, h;
    if (gesamt) {
      h = histogrammSvg(gesamt, kennzahlen(gesamt, limit), limit, { vorder: vorder || basis.hist, linie: linie, aufprall: daten.aufprall, stunden: bezug, bereich: bereich });
    } else {
      h = histogrammSvg(basis.hist, kzAlle, limit, { vorder: vorder, linie: linie, aufprall: daten.aufprall, stunden: bezug, bereich: bereich });
    }
    var hoeheText = bezug > 0 ?
      'Höhe der Säulen: Fahrzeuge je Stunde in der Klasse, bezogen auf ' + (gesamt ? 'alle' : 'die') + ' ' + de(bezug, 0) + ' vollständig aufgezeichneten Stunden ' +
        (gesamt ? 'des ganzen Zeitraums' : 'der Auswahl') :
      (gesamt ? 'Anteil an allen Fahrzeugen des ganzen Zeitraums je km/h' : 'Anteil der Fahrzeuge der Auswahl je km/h');
    // sichtbar bleibt, was man zum Lesen braucht; Bezug und Klassenbreite stehen im Aufklapper
    var kurz = 'Jede Säule zeigt, wie viele Fahrzeuge mit diesem Tempo fuhren' + farbtext(limit, daten.aufprall) + '.';
    if (gesamt && !vorder) { kurz += ' Farbig: die Auswahl, grau dahinter: alle Fahrzeuge des ganzen Zeitraums.'; }
    var unterschrift = hoeheText + ' (Klassenbreite ' + h.breite +
      ' km/h). "je Stunde" in der Tabelle: Fahrzeuge je vollständig aufgezeichneter Stunde der Auswahl.';
    if (gesamt && !vorder) {
      unterschrift += ' Grau: alle Fahrzeuge des ganzen Zeitraums (alle Abschnitte, Tageszeiten, Tage und Wetter). Farbig: die Auswahl; ihre Höhe ist im Vergleich ' +
        'zu allen Fahrzeugen zu lesen. Mit „Auswahl isoliert darstellen“ bezieht sich die Höhe auf die Auswahl selbst.';
    }
    if (vorder) {
      kurz += (gesamt ? ' Grau: alle aufgezeichneten Fahrten des ganzen Zeitraums' : ' Grau: alle aufgezeichneten Fahrten der Auswahl') +
        ' (Fahrzeuge und Rauschboden). Farbig: ' +
        (rausch ? 'der Rauschboden, der herausgerechnet wurde' : 'der Teil, den die Verhaltensgruppe erklärt (höchstens so hoch wie die Säule), Linie: die Gruppe selbst') + '.';
    }
    if (bereich) {
      kurz += ' Hinterlegt: der gewählte Geschwindigkeitsbereich (' + bereich.von + ' bis ' + bereich.bis + ' km/h); die Tabelle gilt nur für ihn.';
    }
    return '<figure class="histfig">' + h.svg + '<figcaption class="muted">' + kurz + '</figcaption><details class="frage" data-bild-erklaert><summary>Bild genauer erklärt</summary><p>' + unterschrift + '</p></details></figure>';
  }

  // km/h unter einer Stelle des Histogramms (clientX) und die Grenzen seiner Klasse; null ausserhalb der Achse
  function klasseBei(svg, clientX) {
    var r = svg.getBoundingClientRect();
    if (!r.width) { return null; }
    var px = (clientX - r.left) * HIST.B / r.width, von = Number(svg.getAttribute("data-von")), bis = Number(svg.getAttribute("data-bis"));
    var sc = Number(svg.getAttribute("data-sc")), breite = Number(svg.getAttribute("data-breite")), versatz = Number(svg.getAttribute("data-versatz"));
    var v = Math.floor((px - HIST.L) / sc + von + 0.5);
    v = Math.max(von, Math.min(bis, v));
    var start = v - (((v - versatz) % breite) + breite) % breite;
    return { von: start, bis: start + breite - 1 };
  }

  // Bereich aus zwei Eingaben (leer: offen); null, wenn beide leer sind
  function bereichAus(vonText, bisText) {
    var a = vonText === "" ? null : Math.round(Number(vonText)), b = bisText === "" ? null : Math.round(Number(bisText));
    if ((a === null || isNaN(a)) && (b === null || isNaN(b))) { return null; }
    a = a === null || isNaN(a) ? 0 : a;
    b = b === null || isNaN(b) ? HIST.VMAX : b;
    return a <= b ? { von: a, bis: b } : { von: b, bis: a };
  }

  // Kleinste aufgezeichnete Geschwindigkeit, wenn das Geraet erst ab dem Tempolimit aufzeichnete, sonst null (Regel wie einhaltung.py):
  // dann fehlen die langsameren Fahrzeuge, und die Einhaltung laesst sich nicht bestimmen. Unter 100 Fahrzeugen kein Urteil,
  // ein kleiner Abschnitt folgt der ganzen Messung.
  function erstAb(quelle, ganze, limit) {
    var ab = null, n = 0, k, i, z;
    for (k in quelle.z || {}) {
      z = quelle.z[k];
      for (i = 0; i < z.length; i += 2) { if (z[i + 1] > 0) { n += z[i + 1]; ab = ab === null ? z[i] : Math.min(ab, z[i]); } }
    }
    if (n < 100) { return quelle === ganze ? null : erstAb(ganze, ganze, limit); }
    return limit && ab !== null && ab >= limit - 1 ? ab : null;
  }

  // Nur die Zellen in den Schulferien ("ja") oder ausserhalb ("nein")
  function nurFerien(zellen, ferien) {
    var out = {};
    for (var k in zellen || {}) { if ((parseInt(k, 10) >= FERIEN) === (ferien === "ja")) { out[k] = zellen[k]; } }
    return out;
  }

  // Daten fuer die Auswahl: ganzer Zeitraum oder ein Abschnitt (eigene Zellen und Gruppen, gleiches Tempolimit), auf Wunsch nur die trockenen
  // Stunden (eigene Zellen "trocken", dsd2csv.py). Die Verhaltensgruppen gelten fuer alle Stunden und entfallen dann.
  function datenFuer(daten, nr, wetter, ampel, ferien) {
    var quelle = daten, d = {}, i, k;
    if (nr && nr !== "alle" && daten.abschnitte) {
      for (i = 0; i < daten.abschnitte.length; i++) {
        if (String(daten.abschnitte[i].nr) === String(nr)) { quelle = daten.abschnitte[i]; }
      }
    }
    for (k in quelle) { if (quelle.hasOwnProperty(k)) { d[k] = quelle[k]; } }
    d.limit = daten.limit;
    d.aufprall = daten.aufprall;
    d.erstAb = erstAb(quelle, daten, daten.limit);
    d.v = daten.v;
    var mitWetter = wetter && wetter !== "alle";
    if (mitWetter) {  // Variante "Wetter" (Zellen "trocken", "regentage", "trockentage"); fehlt sie, ist die Auswahl leer
      var w = quelle[wetter] || { tage: {}, z: {}, r: {} };
      d.tageAlle = quelle.tage;
      d.tage = w.tage;
      d.z = w.z;
      d.r = w.r;
      d.wetter = wetter;
      d.anzahlTage = w.anzahl_tage;
      d.verhalten = null;
    }
    if (ampel && ampel !== "alle") {  // Zeitscheibe nach dem Ampeltakt: einzelne Fahrzeuge, ohne Rauschboden, nur Programmstunden mit Phase
      var sch = (quelle.ampel || {})[ampel] || { tage: {}, z: {} }, x = mitWetter ? (sch[wetter] || { tage: {}, z: {} }) : sch;
      d.tageAlle = null;
      d.tage = x.tage;
      d.z = x.z;
      d.r = x.r || {};
      d.verhalten = null;
      d.ampel = ampel;
    }
    if (ferien && ferien !== "alle") {
      d.tage = nurFerien(d.tage, ferien);
      d.z = nurFerien(d.z, ferien);
      d.r = nurFerien(d.r, ferien);
      if (d.tageAlle) { d.tageAlle = nurFerien(d.tageAlle, ferien); }
      if (d.verhalten) { d.verhalten = { profile: d.verhalten.profile, klassen: d.verhalten.klassen, namen: d.verhalten.namen, raten: nurFerien(d.verhalten.raten, ferien) }; }
    }
    return d;
  }

  function starten(abschnitt) {
    var tabelle = abschnitt.querySelector("script.filter-daten"), ziel = abschnitt.querySelector(".filter-ergebnis");
    if (!tabelle || !ziel) { return; }
    var daten;
    try { daten = JSON.parse(tabelle.textContent); } catch (fehler) { return; }
    var felder = abschnitt.querySelectorAll("select[data-feld]");
    var abWahl = abschnitt.querySelector('select[data-feld="abschnitt"]'), grWahl = abschnitt.querySelector('select[data-feld="gruppe"]');
    var abInfo = abschnitt.querySelector(".filter-abschnitt-info"), aktivNr = null;
    var wetterWahl = abschnitt.querySelector('select[data-feld="wetter"]');
    var ampelWahl = abschnitt.querySelector('select[data-feld="ampel"]');
    var ferienWahl = abschnitt.querySelector('select[data-feld="ferien"]');
    var isolWahl = abschnitt.querySelector('input[data-isoliert]');
    function gruppenOptionen(d) {  // die Verhaltensgruppen gehoeren zum Abschnitt (bei einem Abschnitt auch zum ganzen Zeitraum)
      if (!grWahl) { return; }
      var alt = grWahl.value, opts = [["alle", "Alle Daten"]], i, vg = d.verhalten;
      var labor = wurzel.document.documentElement.classList.contains("labor");  // site/labor.js: Verhaltensgruppen sind noch Forschungsstand
      if (labor && vg && vg.profile) {
        for (i = 0; i < vg.profile.length; i++) { opts.push(["v" + (i + 1), (vg.namen && vg.namen[i]) || ("Gruppe " + (i + 1))]); }
      }
      var r = d.r, hatRausch = false;
      for (i in r) { if (r.hasOwnProperty(i)) { hatRausch = true; break; } }
      if (hatRausch) { opts.push(["rausch", "Rauschboden (herausgerechnet)"]); }
      grWahl.innerHTML = "";
      var gefunden = false;
      for (i = 0; i < opts.length; i++) {
        var o = wurzel.document.createElement("option");
        o.value = opts[i][0];
        o.textContent = opts[i][1];
        if (opts[i][0] === alt) { o.selected = true; gefunden = true; }
        grWahl.appendChild(o);
      }
      if (!gefunden) { grWahl.value = "alle"; }
      if (grWahl.parentNode) { grWahl.parentNode.hidden = opts.length < 2; }  // nur "Alle Daten": die Auswahl entfaellt
    }
    // Geschwindigkeitsbereich: zwei Eingaben und Ziehen im Histogramm (ein Klick waehlt die Klasse der Saeule)
    var bereich = null, doc = wurzel.document;
    var bw = doc.createElement("div");
    bw.className = "bereich-wahl";
    bw.innerHTML = '<label>Geschwindigkeitsbereich <input type="number" min="0" max="' + HIST.VMAX + '" step="1" inputmode="numeric" data-bereich="von" aria-label="von km/h"></label>' +
      '<label>bis <input type="number" min="0" max="' + HIST.VMAX + '" step="1" inputmode="numeric" data-bereich="bis" aria-label="bis km/h"> km/h</label>' +
      '<button type="button" data-bereich="aus">Ganzer Bereich</button>' +
      '<span class="muted">Im Histogramm lässt sich ein Bereich auch ziehen oder eine Säule anklicken; die Kennzahlen gelten dann nur für diese Geschwindigkeiten.</span>';
    ziel.parentNode.insertBefore(bw, ziel);
    var bVon = bw.querySelector('[data-bereich="von"]'), bBis = bw.querySelector('[data-bereich="bis"]'), bAus = bw.querySelector('[data-bereich="aus"]');
    function bereichSetzen(b) {
      bereich = b;
      bVon.value = b ? b.von : "";
      bBis.value = b ? (b.bis >= HIST.VMAX ? "" : b.bis) : "";
      bAus.disabled = !b;
      zeichnen();
    }
    function ausEingaben() { bereichSetzen(bereichAus(bVon.value, bBis.value)); }
    bVon.addEventListener("change", ausEingaben);
    bBis.addEventListener("change", ausEingaben);
    bAus.addEventListener("click", function () { bereichSetzen(null); });
    bAus.disabled = true;
    var zug = null;
    ziel.addEventListener("pointerdown", function (ev) {
      var svg = ev.target.closest ? ev.target.closest("svg.hist") : null;
      if (!svg || (ev.pointerType === "mouse" && ev.button !== 0)) { return; }
      var k = klasseBei(svg, ev.clientX);
      if (!k) { return; }
      zug = { svg: svg, start: k, ende: k, id: ev.pointerId, band: null };
      if (svg.setPointerCapture) { try { svg.setPointerCapture(ev.pointerId); } catch (e) { /* ohne Capture weiter */ } }
    });
    ziel.addEventListener("pointermove", function (ev) {
      if (!zug || ev.pointerId !== zug.id) { return; }
      var k = klasseBei(zug.svg, ev.clientX);
      if (!k) { return; }
      zug.ende = k;
      var a = Math.min(zug.start.von, k.von), b = Math.max(zug.start.bis, k.bis), sc = Number(zug.svg.getAttribute("data-sc")), von = Number(zug.svg.getAttribute("data-von"));
      if (!zug.band) {
        zug.band = doc.createElementNS("http://www.w3.org/2000/svg", "rect");
        zug.band.setAttribute("class", "hist-bereich-zug");
        zug.band.setAttribute("y", HIST.T);
        zug.band.setAttribute("height", HIST.H - HIST.T - HIST.U);
        zug.svg.appendChild(zug.band);
      }
      zug.band.setAttribute("x", (HIST.L + (a - 0.5 - von) * sc).toFixed(1));
      zug.band.setAttribute("width", ((b - a + 1) * sc).toFixed(1));
    });
    function zugEnde(ev) {
      if (!zug || ev.pointerId !== zug.id) { return; }
      var a = Math.min(zug.start.von, zug.ende.von), b = Math.max(zug.start.bis, zug.ende.bis);
      zug = null;
      if (ev.type === "pointerup") { bereichSetzen({ von: a, bis: b }); }
      else { zeichnen(); }
    }
    ziel.addEventListener("pointerup", zugEnde);
    ziel.addEventListener("pointercancel", zugEnde);

    function zeichnen() {
      var nr = abWahl ? abWahl.value : null, wetter = wetterWahl ? wetterWahl.value : "alle";
      var ampel = ampelWahl ? ampelWahl.value : "alle";
      var ferien = ferienWahl ? ferienWahl.value : "alle", stand = [nr, wetter, ampel, ferien].join("|");
      var d = datenFuer(daten, nr, wetter, ampel, ferien);
      if (stand !== aktivNr) {  // Abschnitt, Wetter, Ampelphase oder Ferien gewechselt: andere Gruppen (Verhaltensgruppen nur für alle Stunden)
        aktivNr = stand;
        gruppenOptionen(d);
        if (abInfo) {
          abInfo.textContent = !d.von ? "Ganzer Zeitraum." +
            (wurzel.document.documentElement.classList.contains("labor") ? " Verhaltensgruppen gibt es je Abschnitt: Wählen Sie einen Abschnitt, um sie zu sehen." : "") :
            "Abschnitt " + d.nr + ": " + d.von.split("-").reverse().join(".") + " bis " + d.bis.split("-").reverse().join(".") + ".";
        }
      }
      var auswahl = {};
      for (var i = 0; i < felder.length; i++) { auswahl[felder[i].getAttribute("data-feld")] = felder[i].value; }
      auswahl.bereich = bereich;
      var erklaert = ziel.querySelector("[data-bild-erklaert]"), offen = !!(erklaert && erklaert.open);
      ziel.innerHTML = ergebnisHtml(d, auswahl, { gesamt: daten, isoliert: !!(isolWahl && isolWahl.checked) });
      erklaert = ziel.querySelector("[data-bild-erklaert]");
      if (erklaert) { erklaert.open = offen; }
    }
    for (var i = 0; i < felder.length; i++) { felder[i].addEventListener("change", zeichnen); }
    if (isolWahl) { isolWahl.addEventListener("change", zeichnen); }
    abschnitt.hidden = false;
    zeichnen();
  }

  // Stundenwerte des Tagesverlaufs für eine Auswahl von Tagen: je Stunde [Fahrzeuge je Stunde, Anteil bis Limit + 3 km/h in %] oder null
  function verlauf(daten, tage, limit) {
    var ts = TAGE[tage] || [], bis = limit ? eingehaltenBis(limit) : 0;
    return ZEIT.alle.map(function (h) {
      var stunden = 0, n = 0, ok = 0;
      ts.forEach(function (t) {
        var z = (daten.z || {})[t + "|" + h] || [];
        stunden += (daten.tage && daten.tage[t + "|" + h]) || 0;
        for (var j = 0; j < z.length; j += 2) { n += z[j + 1]; if (limit && z[j] <= bis) { ok += z[j + 1]; } }
      });
      return stunden >= 1 ? [n / stunden, n ? 100 * ok / n : 0] : null;
    });
  }

  var api = { ZEIT: ZEIT, verlauf: verlauf, waehle: waehle, datenFuer: datenFuer, bereichAus: bereichAus, verhaltensgruppe: verhaltensgruppe, kennzahlen: kennzahlen, eingehaltenBis: eingehaltenBis, tempoArt: tempoArt, klassenbreite: klassenbreite,
              histogrammSvg: histogrammSvg, ergebnisHtml: ergebnisHtml };
  if (typeof module !== "undefined" && module.exports) { module.exports = api; }
  if (wurzel.document) {
    api.starten = starten;
    wurzel.Auswahl = api;  // site/seite.js startet die Auswahl, sobald ein Abschnitt geladen ist
  }
})(typeof window !== "undefined" ? window : this);
