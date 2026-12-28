# Betrieb: GitHub Pages und Impressum

Einmalige Einrichtung auf GitHub, damit der Workflow `pages.yml` die Seite veröffentlichen kann.

## GitHub Pages aktivieren

Settings → Pages → Source: **GitHub Actions**. Das Repository muss öffentlich sein, sonst benötigt
GitHub Pages einen kostenpflichtigen Plan.

## Impressum-Angaben als Repository-Variablen

Die Anschrift soll nicht in der Git-Historie stehen. Sie wird deshalb beim Bauen der Seite aus
Repository-Variablen in das Impressum eingesetzt (Vorlage `site/impressum.html`, Skript `site/impressum_bauen.py`). Das Impressum steht im Fuß
jeder Seite, aber nicht in der Sitemap, und bittet Suchmaschinen, es nicht aufzunehmen (`noindex`), damit die Anschrift nicht in Suchergebnissen steht.

Settings → Secrets and variables → Actions → **Variables** → New repository variable:

| Variable | Inhalt | Pflicht |
|----------|--------|---------|
| `IMPRESSUM_STRASSE` | Straße und Hausnummer | ja |
| `IMPRESSUM_ORT` | PLZ und Ort | ja |

Es sind bewusst **Variables** und keine Secrets: Secrets sind für Werte gedacht, die nie öffentlich
werden. Die Anschrift steht im veröffentlichten Impressum, nur eben nicht im Git.

Fehlt eine Pflichtvariable, bricht der Workflow mit einer Fehlermeldung ab. Die Seite wird dann nicht
neu veröffentlicht, die letzte Version bleibt online.

## Suchmaschinen

`seo_bauen.py` schreibt `robots.txt` und `sitemap.xml`. Google und Bing lesen die Sitemap regelmäßig, wenn sie in der Google Search Console und
in den Bing Webmaster Tools eingetragen ist.

Zusätzlich meldet `indexnow.py` nach jedem Veröffentlichen die Seiten, deren Text sich geändert hat, an [IndexNow](https://www.indexnow.org/). Der Dienst
gibt sie an Bing und andere teilnehmende Suchmaschinen weiter; Google nimmt nicht teil. Welche Seiten sich geändert haben, zeigt der Vergleich mit
`seitenstand.json` auf der veröffentlichten Seite. Schlägt die Meldung fehl, bleibt die Veröffentlichung davon unberührt.

Der Schlüssel steht als **Secret** `INDEXNOW_KEY` in den Repository-Einstellungen (8 bis 128 Zeichen aus Buchstaben, Ziffern und Bindestrich, zum Beispiel
aus `openssl rand -hex 16`). Fehlt er, etwa in einem Fork, wird nichts gemeldet.

## Seite vor dem Push lokal ansehen

Kopfzeile, Navigation, Fuß und die Angaben im `<head>` aller Seiten stehen einmal in `rahmen.py`: `seiten_bauen.py` ruft sie auf, in den festen
Seiten (`site/tabelle.html`, `site/lizenzen.html`, `site/datenschutz.html`, `site/impressum.html`) ersetzt `rahmen.py` die Marken `<!--RAHMEN:…-->`. Direkt aus `site/` geöffnet, haben diese
Seiten darum weder Gestaltung noch Kopf und Fuß.

`lokal_bauen.py` führt dieselben Schritte aus wie `pages.yml` (ohne Tests) und schreibt die Seite nach `_vorschau/`:

```sh
python3 -I lokal_bauen.py                      # bauen, die Adresse der Startseite nennen
python3 -I lokal_bauen.py --serve --oeffnen    # bauen, lokalen Server starten und den Browser öffnen (http://127.0.0.1:8000/)
```

Der Server lauscht nur auf `127.0.0.1`, also nur auf diesem Rechner. Ohne ihn, direkt aus dem Ordner geöffnet, laden die Abschnitte der
Straßenseiten und die großen Tabellen (`tabelle.html`) nicht. Der erste Lauf dauert knapp fünf Minuten
(8 Prozesse: `--jobs 8`), danach rechnet der Zwischenspeicher (`.zwischenspeicher/`) nur Geändertes neu. Das Impressum wird aus
denselben Umgebungsvariablen gebaut wie im Workflow (`IMPRESSUM_STRASSE`, `IMPRESSUM_ORT`); ohne sie steht dort
ein Platzhalter. `_vorschau/` und `.zwischenspeicher/` gehören nicht ins Repository (die Whitelist in `.gitignore` lässt sie weg).

## Ablauf

- Push auf `main` oder manuell (Actions → Pages → Run workflow): Seite neu bauen und veröffentlichen. Der Build führt
  die Tests aus, erzeugt die Auswertungen (`dsd2csv.py`, mit 4 Prozessen und einem Zwischenspeicher, der zwischen den Läufen
  erhalten bleibt; ein Lauf ohne Zwischenspeicher dauert einige Minuten, ein Lauf mit gleichen Daten Sekunden; siehe
  [gruppen.md](gruppen.md#zwischenspeicher)), rechnet die Zahlen über alle Messstellen
  (`stadtzahlen.py`, `start.json`), baut je Standort eine Detailseite (`seiten_bauen.py`, Ergebnis `standorte/<name>.html` mit den
  Abschnitten in `standorte/teile/`) und daraus Startseite, Karte, Befunde und Datenseite (`startseite_bauen.py`). Die Detailseiten lesen
  `belege/metadaten.json` und `belege/uhr-bewertung.json` aus dem Repository; wer die Metadaten oder die
  Uhr-Bewertung neu erzeugt (`metadaten.py`, `uhr_belege.py`), muss die Ergebnisse mit committen.
- Tag `v*`: `release.yml` hängt ein ZIP mit allen Ergebnissen (CSV und YAML) an ein Release.
