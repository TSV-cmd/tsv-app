# TSV Eitlbrunn – Vereins-App

Eine App für **Android und iPhone**, die Mitglieder auf dem Laufenden hält und die Inhalte von
<https://www.tsveitlbrunn.de> übersichtlich aufbereitet.

## Was die App kann

| Bereich | Inhalt |
|---|---|
| **Aktuell** | Begrüßung, „Heute im Verein“ (Training des heutigen Tages), *Meine Kurse*, Neuigkeiten mit „Neu“-Markierung |
| **Training** | Wochenplan aller Sparten, Filter je Sparte, Kurse mit ☆ merken, „heute“ hervorgehoben |
| **Sparten** | Fitness, Stocksport, Karate (inkl. Kali), Fußball – Beschreibung, Zeiten, Abteilungsleitung (Anrufen per Tipp), Links zu allen Unterseiten |
| **Verein** | Mitglied werden (Aufnahmeantrag, Beitragsordnung, Satzung), Vorstandschaft, Abteilungsleiter, Kontakt + Route, Sponsoren, Impressum/Datenschutz |

Zusätzlich: funktioniert offline (zuletzt geladene Inhalte), heller/dunkler Modus automatisch,
roter Punkt am Tab „Aktuell“, wenn es neue Meldungen gibt.

## Inhalte werden automatisch übernommen

Ein Abholdienst (`scraper/scrape.py`) läuft **jede Stunde** bei GitHub
(`.github/workflows/update.yml`). Er liest alle Seiten von <https://www.tsveitlbrunn.de>,
zerlegt sie in Beiträge (getrennt durch Trennlinien bzw. Überschriften) und schreibt sie nach
`www/data/website.json`. Die App lädt diese Datei bei jedem Öffnen.

- **Ihr pflegt nur die Jimdo-Webseite.** Neue Beiträge, Flyer und Veranstaltungen erscheinen
  spätestens nach einer Stunde in der App, mit „Neu“-Markierung.
- Das Datum eines Beitrags ergibt sich aus dem Hochladedatum seiner Bilder bei Jimdo.
- Tipp für Jimdo: Beiträge mit einer **Überschrift** beginnen und mit einer **Trennlinie**
  abschließen – dann werden sie in der App sauber getrennt und betitelt.
- Sofort aktualisieren: auf GitHub unter **Actions → „Webseite abholen…“ → Run workflow**.

Zusätzliche Meldungen, die nicht auf der Webseite stehen (z. B. „Training fällt heute aus“),
können in `www/data/news.json` eingetragen werden – sie erscheinen ganz oben.

Fest in der App hinterlegt (selten geändert, in `www/index.html` oben): Wochenplan,
Ansprechpartner, Sponsoren. Die Trainingszeiten-Seiten der Webseite werden zusätzlich
live in der jeweiligen Sparte angezeigt („Laut Webseite“).

## Variante A – Web-App über GitHub Pages (empfohlen, kostenlos)

1. Ordner `www` auf einen Webspace mit HTTPS laden (z. B. `app.tsveitlbrunn.de`, GitHub Pages, Netlify Drop).
2. Mitglieder öffnen die Adresse:
   - **iPhone (Safari):** Teilen-Symbol → „Zum Home-Bildschirm“
   - **Android (Chrome):** Menü ⋮ → „App installieren“ / „Zum Startbildschirm hinzufügen“
3. Fertig – die App erscheint mit dem Vereinswappen auf dem Startbildschirm.

Hinweis: Jimdo (auf dem eure Webseite läuft) kann keine eigenen Dateien wie diese App hosten,
daher ein separater (kostenloser) Hoster.

## Variante B – echte Store-Apps (Google Play & Apple App Store)

Voraussetzungen: Node.js 20+, für Android **Android Studio**, für iOS ein **Mac mit Xcode**.
Konten: Google Play Developer (einmalig 25 $), Apple Developer Program (99 $/Jahr –
gemeinnützige Vereine können eine Gebührenbefreiung beantragen).

```bash
npm install
npm run assets        # erzeugt App-Icons & Splashscreens aus resources/
npm run add:android
npm run add:ios
npm run sync
npm run android       # öffnet Android Studio → Build → Generate Signed Bundle
npm run ios           # öffnet Xcode → Product → Archive → hochladen
```

Optional: Damit Neuigkeiten ohne App-Update erscheinen, in `capacitor.config.json` unter
`server` die gehostete Adresse eintragen: `"url": "https://app.tsveitlbrunn.de"`.
(Apple akzeptiert reine Webseiten-Hüllen teils nicht; die App bringt mit Trainingsplan,
Favoriten und Offline-Modus aber eigene Funktionen mit.)

## Push-Benachrichtigungen (optional, nächster Ausbauschritt)

Für echte Push-Nachrichten („Training fällt heute aus!“) eignet sich z. B. **OneSignal**
(kostenlos bis zu großen Mitgliederzahlen) mit dem Plugin `onesignal-cordova-plugin`
bzw. `@capacitor/push-notifications` + Firebase. Dafür werden Store-Apps (Variante B) benötigt.

## Bitte vor Veröffentlichung prüfen

- **Logo:** Das offizielle Wappen ist eingebunden (`www/logo.png`, App-Icons `www/icon-*.png`,
  Store-Icon `resources/icon.png`, Splashscreen `resources/splash.png`).
- **Neuigkeiten:** Die Meldungen auf der Webseite bestehen größtenteils aus Bildern ohne Text
  und Datum; die Start-Meldungen in `news.json` sind daraus abgeleitet – bitte ggf. ergänzen.
- **Datenschutz:** Für die Stores wird eine Datenschutzerklärung-URL benötigt. Die App speichert
  nur Favoriten lokal auf dem Gerät, ohne Tracking.
