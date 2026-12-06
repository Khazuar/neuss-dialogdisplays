// SPDX-License-Identifier: MIT
// Standortseiten: Reiter, Auswahl der Auswertung oder Auslesung, Auswahl des Abschnitts (Gefährdung, Lärm) und der Richtung
// (kommend oder gehend, auf allen Reitern dieselbe). Ohne JavaScript stehen alle Reiter, Einträge und Richtungen untereinander. Adresse:
// #<eintrag> oder #<eintrag>/<reiter>, etwa #a-47-bonner-strasse-12/analyse (e-: eigene Auswertung, s-: städtische, a-: Auslesung); mit der
// Richtung gehend #<eintrag>/<reiter>/gehend. Ältere Adressen (#m-... für eine Datei, Reiter "messung", "gehend" für gehend) führen
// zur Auslesung, zu "daten" und zur Richtung gehend.
(function () {
  "use strict";
  var d = document;
  var nav = d.querySelector(".reiter");
  if (!nav) { return; }
  var labor = d.documentElement.classList.contains("labor");  // site/labor.js: Reiter mit der Klasse "labor" nur im Labor-Modus
  var knoepfe = Array.prototype.filter.call(nav.querySelectorAll('[role="tab"]'), function (k) { return labor || !k.classList.contains("labor"); });
  var flaechen = d.querySelectorAll('[role="tabpanel"]');
  var messwahl = d.querySelector("select[data-messwahl]");
  var reiter = knoepfe.length ? knoepfe[0].getAttribute("data-ziel") : null;
  var messung = messwahl ? messwahl.value : null;
  var seitenwahlen = d.querySelectorAll("[data-seitenwahl]");
  var wurzeln = d.querySelectorAll("input[data-wurzel]");  // Phasenbild: Helligkeit nach der Wurzel oder proportional
  for (i = 0; i < wurzeln.length; i++) {
    wurzeln[i].closest(".check").hidden = false;  // ohne JavaScript bleibt die Checkbox verborgen
    wurzeln[i].addEventListener("change", function () {
      var felder = this.closest("figure").querySelectorAll("rect[data-anteil]"), w = this.checked;
      for (var j = 0; j < felder.length; j++) {
        var a = parseFloat(felder[j].getAttribute("data-anteil"));
        felder[j].setAttribute("fill-opacity", (0.04 + 0.96 * (w ? Math.sqrt(a) : a)).toFixed(2));
      }
    });
  }
  var seite = "kommend";  // "kommend" (auf das Display zu, sieht die Anzeige) oder "gehend" (vom Display weg)
  var i;

  function adresse() {
    var teile = [];
    if (messung && messwahl) { teile.push(messung); }
    if (reiter) { teile.push(reiter); }
    if (seite === "gehend" && seitenwahlen.length) { teile.push("gehend"); }
    var neu = "#" + teile.join("/");
    if (window.history && window.history.replaceState && window.location.hash !== neu) { window.history.replaceState(null, "", neu); }
  }

  function sichtbar() {  // Reiter, die es für die gewählte Messung gibt (data-ohne an der Option, siehe seiten_bauen.ohne_reiter)
    var opt = messwahl ? messwahl.querySelector('option[value="' + String(messung).replace(/"/g, "") + '"]') : null;
    var ohne = opt ? (opt.getAttribute("data-ohne") || "").split(" ") : [];
    return knoepfe.filter(function (k) { return ohne.indexOf(k.getAttribute("data-ziel")) < 0; });
  }

  function zeige() {
    var da = sichtbar();
    for (i = 0; i < knoepfe.length; i++) { knoepfe[i].hidden = da.indexOf(knoepfe[i]) < 0; }
    if (da.length && !da.some(function (k) { return k.getAttribute("data-ziel") === reiter; })) { reiter = da[0].getAttribute("data-ziel"); }
    for (i = 0; i < knoepfe.length; i++) {
      var an = knoepfe[i].getAttribute("data-ziel") === reiter;
      knoepfe[i].setAttribute("aria-selected", an ? "true" : "false");
      knoepfe[i].tabIndex = an ? 0 : -1;
    }
    for (i = 0; i < flaechen.length; i++) { flaechen[i].hidden = flaechen[i].getAttribute("data-reiter") !== reiter; }
    if (messwahl) {
      var teile = d.querySelectorAll("[data-messung]");
      for (i = 0; i < teile.length; i++) {
        if (teile[i].classList.contains("messung-teil")) { teile[i].hidden = teile[i].getAttribute("data-messung") !== messung; }
      }
      messwahl.value = messung;
      var ordner = d.querySelectorAll("[data-messungen]");  // Teile eines Ordners (Lage im Reiter Allgemein): nur zur gewählten Auswahl
      for (i = 0; i < ordner.length; i++) { ordner[i].hidden = (ordner[i].getAttribute("data-messungen") || "").split(" ").indexOf(messung) < 0; }
    }
    for (i = 0; i < seitenwahlen.length; i++) {
      var w = seitenwahlen[i], bloecke = w.parentNode.querySelectorAll(":scope > [data-seite]");
      w.querySelector("select").value = seite;
      w.hidden = false;
      for (var j = 0; j < bloecke.length; j++) { bloecke[j].hidden = bloecke[j].getAttribute("data-seite") !== seite; }
    }
    adresse();
  }

  function ausAdresse() {
    var h = decodeURIComponent((window.location.hash || "").replace(/^#/, ""));
    if (!h) { return; }
    var teile = h.split("/");
    seite = teile.indexOf("gehend") >= 0 || teile.indexOf("gehend") >= 0 ? "gehend" : "kommend";
    for (var k = 0; k < teile.length; k++) {
      var t = teile[k];
      if (/^m-/.test(t)) { t = "a-" + t.slice(2); }
      if (t === "messung") { t = "daten"; }
      if (messwahl && messwahl.querySelector('option[value="' + t.replace(/"/g, "") + '"]')) { messung = t; }
      for (var j = 0; j < knoepfe.length; j++) { if (knoepfe[j].getAttribute("data-ziel") === t) { reiter = t; } }
    }
  }

  for (i = 0; i < knoepfe.length; i++) {
    knoepfe[i].addEventListener("click", function () { reiter = this.getAttribute("data-ziel"); zeige(); });
    knoepfe[i].addEventListener("keydown", function (ev) {  // Pfeiltasten zwischen den Reitern
      var liste = sichtbar(), k = liste.indexOf(this);
      if (ev.key === "ArrowRight" || ev.key === "ArrowLeft") {
        k = (k + (ev.key === "ArrowRight" ? 1 : liste.length - 1)) % liste.length;
        reiter = liste[k].getAttribute("data-ziel");
        zeige();
        liste[k].focus();
        ev.preventDefault();
      }
    });
  }
  if (messwahl) { messwahl.addEventListener("change", function () { messung = messwahl.value; zeige(); }); }
  for (i = 0; i < seitenwahlen.length; i++) {  // eine Wahl gilt für alle Reiter und Einträge
    seitenwahlen[i].querySelector("select").addEventListener("change", function () { seite = this.value; zeige(); });
  }
  var verweise = d.querySelectorAll("[data-messung-link]");
  for (i = 0; i < verweise.length; i++) {
    verweise[i].addEventListener("click", function (ev) {
      messung = this.getAttribute("data-messung-link");
      reiter = "daten";
      zeige();
      ev.preventDefault();
    });
  }
  window.addEventListener("hashchange", function () { ausAdresse(); zeige(); });

  // Abschnitt in Gefährdung und Lärm
  var wahlen = d.querySelectorAll("[data-abschnittwahl]");
  for (i = 0; i < wahlen.length; i++) {
    (function (w) {
      var sel = w.querySelector("select"), behaelter = w.parentNode;
      function abschnitt() {
        var bloecke = behaelter.querySelectorAll(":scope > [data-abschnitt]");
        for (var j = 0; j < bloecke.length; j++) { bloecke[j].hidden = bloecke[j].getAttribute("data-abschnitt") !== sel.value; }
      }
      sel.addEventListener("change", abschnitt);
      w.hidden = false;
      abschnitt();
    })(wahlen[i]);
  }

  var hinweise = d.querySelectorAll("[data-ohne-skript]");
  for (i = 0; i < hinweise.length; i++) { hinweise[i].hidden = true; }
  var titel = d.querySelectorAll(".messung-titel");
  for (i = 0; i < titel.length; i++) { titel[i].hidden = true; }  // die Auswahl oben nennt den Eintrag
  nav.hidden = false;
  ausAdresse();
  zeige();
})();
