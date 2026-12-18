# Berichtsgenerator V5 – Etappenplan

Ausgangspunkt: main nach PR #53. V5 ist die Berichtsversion; der KI-Austausch bleibt Format 4.
Die Gestaltungsreferenz und reale Daten bleiben ausserhalb des öffentlichen Repositorys.

## Architektur

- `app.py`: Auswahl von Wellen und OE (`report_outline`, `prepare_report_selection`, `report_scope`), Aggregation und Vergleich (`report_data`), gemeinsame HTML-Erzeugung (`report`) für Einzelbericht, Vorschau und ZIP (`report_package`).
- `survey_sources.py`, `core.py`: Eingabestand, Ausschlüsse, Zuordnung, Kennzahlen. `report_themes.py` erstellt quantitative Übersichten. Der interne Aggregatvertrag bleibt erhalten.
- `organisation.py`, `population.py`, `report_groups.py` und `report_text_privacy.py`: OE-Pfade, Einladungsgrundmengen, Führungsteam, virtuelle Gruppen und Herkunftsschutz. Quantitative virtuelle Gruppen und zusammengesetzter Rücklaufschutz sind noch nicht in der Berichtsauswahl integriert.
- `freetext_output.for_report`: einziger erlaubter Datenzugriff für Freitext-Berichte. `None` und leere zulässige Ausgabe führen zu keiner Empfängeranzeige. Kein Zugriff des Generators auf HR-Prüfobjekte oder Originalantworten.
- `report_cockpit.py`, `templates/results.html`, `templates/report.html`, `static/report-charts.js`, `static/report-design.js`: Konfiguration, Editorial, Bericht, Diagramme und Exporte.

## Etappen und Abnahmegrenzen

1. **Datenvertrag und Lesestand** (dieses Paket)
   - Vorschau, HTML und Paket halten eine gemeinsame Lesetransaktion; Paket teilt Quellen, Vergleiche und aktive Freitextprojektion je Welle.
   - Explizite OE-ID oder eindeutig auflösbare Alt-/Amtsauswahl. Bei Mehrdeutigkeit und Gesamtansichten mehrerer Ämter kein Freitext.
   - Freitextbezug zur Skalenkarte nur über die aktuelle konfigurierte Ziel-Frage und eine tatsächlich sichtbare quantitative Karte.
   - Öffentliche quantitative Felder über Positivliste; keine Skalenhäufigkeiten oder internen Freitextfelder in HTML-JSON, Multiple Choice bleibt erhalten.
   - Übergangsweise schlichte, offline nutzbare Freitextliste/Zusammenfassung nach öffentlichem Datenvertrag; noch kein V5-Layout oder Folienexport. Bestehende Druck- und PNG-Wege bleiben bestehen.
2. **Quantitative OE-Logik und Rücklauf**
   - `organisation.report_units` und `population.direct_invitations` für virtuelle Gruppen in Auswahl, Berechnung, Paket und Vergleich einsetzen. Exakter Pfad ohne Leitung; vorhandene reguläre Supportteams nicht doppelt zählen.
   - Gemeinsamer Schutz von Zeilen und Summen, keine Rückrechnung kleiner Gruppen; bei fehlender Grundlage keine Quote. Regression für historisch abweichende und unvollständige Grundmengen.
3. **Berichtsoberfläche V5**
   - Überblick/Vertiefung, drei Kennzahlen und Rücklauftabelle, alle quantitativen Fragen vor Freitext. Zeitfenster fünf/sechs Wellen; direkte Beschriftungen, grafische Intervalle; Arial Black/Arial. Bestehende Konfigurationen und Notes erhalten.
4. **Freitextansichten V5**
   - Übersicht und Navigation, Frage/Thema, Liste und Zusammenfassung mit separat referenzierten Beispielen und zugehörigen Aussagen. Aussagenverzeichnis mit kombinierten Filtern, Sortierung, Suche und Pagination; lokale IDs zusammengesetzt verwenden.
5. **Arbeitskopie und Präsentation**
   - Offline speichern, erneut öffnen, Folien auswählen und kombinieren, Folienoptionen speichern, eigene Texte. Eigenständiger Export mit ausschliesslich ausgewählten Daten; keine versteckten nicht ausgewählten Texte, Suchindices oder Bezüge.
6. **Endabnahme**
   - Reale freigegebene Einheiten gegen interne Vorschau kontrollieren. In jeder Etappe Tests; abschliessend Browser, offline, PNG/Druck, ZIP, Präsentationsinhalt und Belastungstest. Kein Merge ohne Freigabe.

## Tests und offene Punkte dieser Etappe

- Synthetisch: keine Freigabe, gültige Freigabe, unterschiedliche Einheiten, Änderung und veralteter Stand, Text-/Skalenbezug, lokale Kartenlinks, mehrdeutige OE, Gesamt ohne OE, Paket mit gemeinsamem Lesestand, keine Skalenhäufigkeiten und Rohtexte im Payload.
- Reale lokale Kopie: Freitext-Ausgabe über die öffentliche Schnittstelle gegen die neue HTML-Ausgabe und ZIP-Einträge verglichen; gültige leere Berichte ohne Freitextnavigation. Keine Freigabe ausgelöst, keine realen Inhalte oder DB-Dateien versioniert.
- Freitext-Scope-Caching ist ausschliesslich auf die laufende Lesetransaktion beschränkt. Ein neuer Abruf liest den aktuellen Stand. Die quantitative Quellenaufbereitung wird pro Paket wiederverwendet; für konsistente Einzelberichte wird derzeit pro Anfrage neu geladen.
- Virtuelle OEs, Rücklauf-Schutz, vollständige V5-Ansicht, Arbeitskopie und Präsentation sind **noch offen**. Die Übergangsansicht dient der Datenabnahme, nicht als endgültige Gestaltung.
- Wenn zu einer Freitextfrage kein eindeutiger konfigurierter Skalenbezug besteht, bleibt sie eigenständig sichtbar. Eine Änderung von `text_parent` kann eine erneute Freitextfreigabe erfordern; keine heuristische Verknüpfung.

## Etappe 2 – umgesetzt

- Quantitative virtuelle Gruppen verwenden `organisation.report_units` und
  `population.direct_invitations` mit wellenspezifischem exaktem Pfad und
  Ausschluss der eigenen Leitung (auch 1000). Nur konsistente Gruppen ab
  Mindestfallzahl sind als Bericht auswählbar; historische Punkte werden
  ebenfalls pro Welle geprüft. In der übergeordneten Rücklauftabelle erscheinen
  auch Gruppe ohne gültigen eigenen Bericht und Führungsteam getrennt.
- Die OE-Auswahl kann nach Wechsel der Wellen aktualisiert werden. Dateinamen
  virtueller Berichte enthalten den Namen ihrer übergeordneten OE; ein
  virtuelles Paket umfasst nicht automatisch seine Geschwister/Eltern.
- Unvollständig migrierte Besetzungsgrundlagen führen nicht zur Berechnung
  einer Ersatzgrundmenge. Interne Zuordnungsprobleme sind in den Grundmengen
  bzw. im Cockpit ersichtlich.
- Teilnahmezahl und Einladungsgrundmenge stammen aus derselben Welle/Gruppe.
  Kleine Teilnahme- und Einladungszahlen sind unterdrückt. Bei einem kleinen
  rechnerischen Rest gegenüber der Gesamtsumme wird mindestens eine zusätzliche
  Vergleichsgruppe (einschliesslich ihrer Chartwerte) unterdrückt. Eine
  ergänzende Unterdrückung ist als «Nicht ausgewiesen» und nicht fälschlich als «Unter 5» markiert. Kleine Teilnehmendengruppen erscheinen als «Unter 5», die Quote als «Nicht ausgewiesen».
  Dabei bleiben Führungsteam und virtuelle Gruppe bevorzugt erhalten, sofern
  es eine reguläre Vergleichsgruppe gibt. Publizierte historische Quoten
  behalten ihre eigene Definition. Die Schutzprüfung bezieht sich auf die
  Angaben im jeweiligen Bericht; eine beliebige Kombination separater,
  bereits verteilter Berichte oder sonstiges Zusatzwissen ist nicht kontrollierbar.
- Reale Datenkopie: genaue direkte Gruppe, reguläres Supportteam ohne
  Doppelzählung, Einladungen und Einzel-/Paketparität geprüft. Keine
  produktiven Daten oder Berichte versioniert.
- V5-Layout, kompakte Tabelle im neuen Überblick, Auswahl der Rücklauftabelle
  als Folie und der vollständige Arbeitskopien-/Präsentationsexport bleiben
  den Folgeetappen vorbehalten.

## Etappe 3 – umgesetzt

- Ein gemeinsames Offline-Layout für Vorschau, HTML und Berichtspaket.
  Überblick mit drei Kennzahlen und aufklappbarem Rücklauf (inklusive
  Direktunterstellten), thematisch geordneten quantitativen Fragen,
  Zustimmungsbalken, Mittelwert, gültigem n, Verlauf und Veränderung.
  Mehrfachauswahl und optionale redaktionelle Texte bleiben sichtbar.
- Die Veränderung bezieht sich auf die direkt vorherige ausgewählte Welle
  und wird nur bei vergleichbarer Skala und Zustimmungsschwelle berechnet.
  Geänderter Wortlaut wird markiert. Fehlende aktuelle Ergebnisse werden
  nicht durch historische Ergebnisse ersetzt.
- Getrennte Vertiefungsansicht, direkte Sprunglinks zu Einzelfragen,
  bestehende Themen-/OE-Diagramme und optionale Konfidenzintervalle.
  Verlaufsfenster von fünf Wellen im Überblick und sechs in der Vertiefung,
  mit Navigation zu älteren Wellen. Fehlende Verlaufspunkte bleiben Lücken.
  Die bestehenden PNG-/ZIP- und Druckpfade bleiben erhalten.
- Die Freitext-Übergangsansicht folgt den quantitativen Übersichten;
  ihre vollständige Überarbeitung ist Etappe 4. Folienauswahl,
  Arbeitskopie und persistente Präsentationsoptionen folgen in Etappe 5.
- 163 automatisierte Tests erfolgreich, darunter Referenzwellenlogik,
  Navigation, Wellenfenster und bestehende Exportregressionen.
  Lokale HTML-Erzeugung für AFM und AFA erfolgreich; Sprungziele und eindeutige
  IDs geprüft. Die visuelle Browserabnahme konnte nicht durchgeführt
  werden, da keine lauffähige Chromium-Installation verfügbar war.
  Layout, Diagrammgrössen und Druckdarstellung sind noch visuell zu prüfen.

## Etappe 4 – umgesetzt

- Unter dem quantitativen Überblick steht die kompakte Freitextübersicht
  mit Verweisen zu Fragen, Themen, Skalenkarten und zum Aussagenverzeichnis.
  Die Vertiefung zeigt die vollständige freigegebene Liste oder (gemäss
  `ansicht`) die unveränderte Zusammenfassung, ihre separaten Beispiele und
  je Abschnitt die zugehörigen Aussagen. Eigenständige Themen sind auch ohne
  Skalenkarte erreichbar. Die alte Bündelung wird nicht wieder eingeführt.
- Alle Aussagen bleiben über die lokale (Fall-ID, Aussage-ID) erreichbar.
  Das Verzeichnis verwendet genau einen Datensatz je Aussage; Beispiele
  und Gedankenverweise erhöhen die Verzeichniszahl nicht. Gemeinsame
  Filter für Art, Frage, Thema, Unterthema, Herkunft, angesprochene
  Führungsebene, Personenzahl und Folienvormerkung, Volltextsuche,
  Sortierung und Seitenwechsel (20 Einträge). In der Fallliste kann die
  Art gefiltert werden; die Zusammenfassung bleibt unverändert und
  bezeichnet ausdrücklich ihren vollständigen Geltungsbereich.
- Optionale Angaben werden ausschliesslich aus der öffentlichen Projektion
  übernommen. Fehlende Personenzahlen werden bei Personenfiltern
  ausgeschlossen und bei der Sortierung zuletzt eingeordnet.
  Keine privaten IDs, zusätzlichen Datenquellen oder Hochrechnungen.
  Bei leerer/fehlender Projektion werden auch Verzeichnis, Filter und
  dessen JavaScript nicht ausgeliefert.
- Folienvormerkungen sind bereits zwischen Beispielen, Listen und Verzeichnis
  synchronisiert und filterbar; Speichern, Wiederöffnen, Folienkombination
  und eigenständiger Präsentationsexport bleiben Etappe 5.
- 165 automatisierte Tests erfolgreich. Die neue Berichtsausgabe wurde
  lokal gegen die tatsächliche interne AFM-Vorschau geprüft: vier befüllte
  und zwei gültig leere Einheiten, 25 Fälle und insgesamt 346 Aussagen
  über die vier Berichte (keine amtweite Gesamtzahl, da sich Einheiten
  überlappen können). Alle gelieferten Felder stimmten nach Abzug der lokalen
  Skalenkartenreferenz überein; eindeutige IDs, Sprungziele und einmalige
  Verzeichniseinträge geprüft. AFA: keine Freitextfreigabe in der verwendeten
  Kopie, quantitativer Bericht ohne Freitextnavigation. Keine Freigabe
  verändert, keine realen Texte oder Datenbankdateien versioniert.
- Browser- und visuelle Abnahme weiterhin offen: lokales Chromium nicht
  ausführbar; Filterlogik und Pagination in Node, HTML-Struktur und fachliche
  Datenparität in Python getestet. B&V-Belastungstest mit der späteren
  AFA-Freigabe und Arbeitskopien-/Präsentationsexport stehen noch aus.

## Etappe 5 – umgesetzt

- «Speichern» erstellt eine eigenständige Offline-Arbeitskopie mit dem
  vollständigen bereits freigegebenen Bericht. Das lokale Zustandsobjekt
  hält die gewählte Ansicht, Übersichtsspalten, Wellenfenster, Metrik,
  Vergleiche, Intervalle, Legenden, Freitextfilter, Seitennummer und
  Vormerkungen sowie Folien und deren Reihenfolge. Die Wiederherstellung
  erfolgt nur im jeweiligen Dokument, nicht zwischen Berichtsgenerationen.
  Der App-Rücklink, automatische ZIP-Erstellung und dynamisch aufgebaute
  Vorschau-/Verzeichnis-DOM-Inhalte werden aus der Arbeitskopie entfernt.
- Der Folieneditor übernimmt Inhalte über Plus-Schaltflächen aus Bericht,
  Freitextzusammenfassung und quantitativen Karten oder aus einem
  durchsuchbaren Katalog. Vorgemerkte Aussagen können auf die aktuelle
  Folie übernommen werden. Folien und Bausteine lassen sich kombinieren,
  umordnen und entfernen; eigene Titel/Texte bleiben bearbeitbar.
- Je Folie Metrik, letztes Jahr bzw. letzte Welle, Fensterlänge (1–6),
  Konfidenzintervalle und optionale Vergleichsreihen festlegen. Der
  aktuelle OE-Vergleich bleibt an die Bezugswelle des Berichts gebunden.
  Die Präsentation verwendet eigenständige SVG-Verläufe, Balken und
  Tabellen auf Basis der bereits freigegebenen Kennzahlen; die bisherigen
  interaktiven Chart.js-/PNG-Wege im Bericht bleiben bestehen. Die
  Folienvorschau benutzt denselben Renderer wie der Export. Lange oder
  dicht kombinierte Folien sind scrollbar; eine automatische
  Seitenteilung erfolgt nicht.
- Die exportierte HTML-Präsentation entsteht ausschliesslich aus einer
  expliziten Projektion der ausgewählten Bausteine. Kein Berichtspayload,
  kein Aussagenverzeichnis/Suchindex und keine Quellverweise aus
  freigegebenen Zusammenfassungen werden eingebettet. Freitextaussagen
  enthalten nur den ausgewählten Wortlaut, Frage-/Themenbezug und
  vorhandene zulässige Metadaten. Alle Textdaten sind HTML-escaped.
  Navigation per Dropdown, Pfeiltasten und Vollbild; Dateinamen basieren
  auf dem Berichtsnamen mit Suffix Arbeitskopie bzw. Praesentation.
- 167 Tests erfolgreich (inkl. synthetische Canaries in nicht ausgewählten
  Aussagen, Beispielen, Zusammenfassungen und quantitativen Karten,
  verschiedene Wellenfenster/Intervalle, sichere Textserialisierung,
  Wiederherstellung der Layoutfenster). Lokal HTML-Erzeugung AFM/AFA
  sowie selected-only Präsentation aus einem echten freigegebenen
  AFM-Zusammenfassungsabschnitt und quantitativer Karte geprüft.
  Keine realen Inhalte versioniert. Lokales Chromium fehlt weiterhin.
  Tatsächlicher Offline-Download, erneutes Öffnen der Arbeitskopie,
  Editor-Bedienung, Vollbild und visuelle Abnahme von Folien stehen
  daher noch in Etappe 6 aus.

## Etappe 6 – technische und fachliche Abnahme

Stand: 18.12.2026. Geprüft mit der vorhandenen lokalen Kopie der Datenbank
vom 18.12.2026. Es wurden keine Freigaben verändert und keine Datenbank,
echten Berichte oder Antworttexte ins Repository übertragen.

| Prüfung | Ergebnis |
|---|---|
| Automatisierte Python-/Node-Tests | 167 von 167 erfolgreich, inklusive bisheriger Regressionen, Datenschutz, Auswahl und Exporte |
| AFM, gesamter Paketumfang | 21 HTML-Dateien, 2,07 MiB, ca. 3 Sekunden inkl. drei Einzelberichtvergleichen |
| AFA, Belastungsprüfung | 50 ausgewählte OEs von 190 im Cockpit, 5,19 MiB, ca. 33 Sekunden inkl. drei Einzelberichtvergleichen |
| Paketstruktur | Alle 71 Dateinamen eindeutig; alle Sprungziele vorhanden; keine Skalenhäufigkeiten oder Rohtextfelder in Chartdaten; je Paket 3 Einzelberichte byteidentisch |
| AFM, Freitextabgleich aller 21 Einheiten | 4 befüllte Einheiten, 3 gültig leer, 14 ohne gültige Vorschau; sämtliche Projektionen entsprechen der internen Vorschau, abgesehen von lokalen Skalenkartenreferenzen. Die 25 Fälle und 346 Aussagen über die vier befüllten Berichte sind nicht als amtweite Summe zu interpretieren. |
| AFA, fehlende Freigabe | Quantitative Berichte vollständig erzeugt, ohne Freitextprojektion. B&V ausdrücklich geprüft (18 quantitative Karten). |
| Virtuelle Gruppen | RAV DIE: eigener virtueller Bericht verfügbar; RAV VUL: kein zusätzlicher virtueller Bericht (reguläres Supportteam); synthetische Tests prüfen unter anderem 4/5 Teilnehmende und konsistente Grundlagen. |
| Standalone HTML | Alle fünf ausführbaren eingebetteten Skripte einer synthetischen Freitextausgabe syntaktisch gültig; keine externen Skript-, Bild-, Iframe- oder Stylesheet-Ressourcen im Download. |
| Präsentationsdatenschutz | Synthetische Canaries und realer AFM-Abschnitt: nur ausgewählte Inhalte; kein unverknüpfter Detailtext, vollständiges Datenobjekt oder Suchindex. |

Korrekturen während der Abnahme:
- Zeitverlauf und PNG wählen die Skalenmetadaten der tatsächlich sichtbaren
  Wellen. Nicht vergleichbare Skalen oder Zustimmungsschwellen hinterlassen
  Lücken. Geänderter Wortlaut ist im Tooltip sichtbar. In Themenübersichten
  bleiben Wellen- und OE-Symbole über Fenster und Themen hinweg stabil.
- In Folientabellen wird zwischen ausgewählter OE, Kind-OEs und
  Vergleichseinheiten auch bei gleichlautenden Bezeichnungen unterschieden.
  Nicht vergleichbare Skalenwerte bleiben leer. Pfeiltasten funktionieren
  auch nach Klick auf eine Navigationsschaltfläche (Dropdown behält seine
  normale Tastaturbedienung); die aktive Folie bleibt beim Entfernen einer
  davor angeordneten Folie erhalten.

### Noch offene Abnahme und reproduzierbarer Browser-Test

Der lokale Chromium-Wrapper verweist auf ein fehlendes Programm.
Auch beim Start über Playwright fehlt das Chromium-Executable. Der
Remote-Browser konnte den lokalen synthetischen Testserver nicht erreichen.
Daher wurde **keine vollständige visuelle oder interaktive Endabnahme**
behauptet. Die AFA-Freitextabnahme bleibt bis zu einer entsprechenden
Freigabe offen. Vor dem Merge insbesondere die tatsächliche Bedienung mit
dem AFM-Bericht im lokalen Browser prüfen.

Neu: optionaler Browser-Smoke-Test mit ausschliesslich synthetischen Daten,
abgeschotteter Browser-Verbindung und temporären Dateien. Aus dem
Repository-Ordner in der Python-Umgebung der App:

```powershell
python -m pip install playwright
python -m playwright install chromium
python tests/browser_report_v5.py
```

Mit `--headed` zusätzlich sichtbaren Browser und Vollbild testen; mit
`--executable "Pfad/zur/chrome.exe"` einen bereits installierten
Chromium-/Chrome-Browser verwenden; `--output <Ordner>` behält die
synthetischen Testdateien. Kein Zugriff auf eine produktive Datenbank.
Der Testcode ist syntaktisch geprüft; die Ausführung in dieser Umgebung
scheitert vor der ersten Browserinteraktion am fehlenden Executable.

Manuelle Sichtprüfung (reale Berichte ausschliesslich lokal):
1. Überblick AFM, B&V und RAV DIE öffnen; Rücklaufzeilen, mobile Breite,
   Navigationssprünge, Zustimmungsbalken, Mittelwerte und Mehrfachauswahl prüfen.
2. Vertiefung: Wellenfenster umschalten, Legenden, Intervalle, PNG, ZIP,
   Druck/PDF prüfen; keine abgeschnittenen Werte oder Titel.
3. AFM-Freitext: Liste, Zusammenfassung, Beispiele und Abschnittsverweise,
   kombinierbare Filter und Vormerkung prüfen.
4. Mehrere Folien erstellen und umordnen, eigene Texte eingeben,
   Arbeitskopie speichern und bei getrennter Netzwerkverbindung wieder
   öffnen; Ansicht, Filter und Folien müssen erhalten bleiben.
5. Präsentation im Vollbild, per Dropdown und Pfeiltasten durchgehen;
   Folien auf genügend grosse Schrift und Scrollbedarf prüfen. Zu dichte
   Folien ggf. aufteilen. Die separate Präsentation darf keine übrigen
   Berichtsinhalte enthalten.

Der technische Stand ist bereit zur lokalen Abnahme; ein Merge auf main
erfolgt erst nach dieser Prüfung und ausdrücklicher Freigabe.

## Korrektur nach Praxisfeedback – Oberfläche des V5-Originalentwurfs

- Nur das Stylesheet der abgestimmten Originaldatei wurde übernommen, ohne
  Demonstrationsdaten oder Annahmen aus dem Prototyp-Skript. Der gemeinsame
  datensichere Serverrenderer, Chart.js-Exporte und die selektive
  Folienprojektion bleiben bestehen. Der CSS-Adapter verbindet die
  vorhandenen geprüften Daten-/Exportselektoren mit dem V5-Layout.
- Kompakte Navigation, Kopfbereich mit Teilnahme, Übersichtstabellen und
  seitliche Dialoge für Ansicht, Lesehilfe und Speichern. Vertiefung jeweils
  einer ausgewählten Einzelfrage, eines Themenvergleichs, einer Freitextfrage
  oder des Aussagenverzeichnisses. Freitextübersicht als Tabelle, Fragenleiste,
  Beispiele und vollständige Liste als getrennte Ansichten der gleichen
  freigegebenen Daten. Eigener Folienarbeitsbereich mit Auswahl-Dialog
  und Vorschau vor den Bearbeitungsoptionen.
- Reale lokale AFM-/AFA-Berichte generiert; eindeutige HTML-IDs, gültige
  Sprungziele, Teilnahme und bestehende Datenschutz-/Exportregressionen
  überprüft. Nach der fachlichen AFM-Korrektur ist die frühere
  Freitextfreigabe nicht mehr aktuell; die neue Freitextansicht wurde
  deshalb mit synthetisch freigegebenen Daten geprüft.
- Die visuelle und interaktive Browserabnahme bleibt erforderlich:
  Chromium-Wrapper ist vorhanden, das ausführbare Chromium fehlt jedoch.
  Der Browser-Prüfpfad ist auf die neue Navigation aktualisiert.

## Verbindliche V5-Basis – Abnahme 18.12.2026

Der vorherige CSS-Adapter-Ansatz ist abgelöst. Der mit echten AFM-Zahlen
generierte HTML-Bericht auf Basis des **Originalentwurfs (CSS und
JavaScript)** wurde vom Anwender visuell bestätigt. Diese Fassung ist
die verbindliche Grundlage für weitere Anpassungen; keine Beimischung
der alten Berichtsfunktionen (Themenvergleich, PNG, Druck/PDF,
redaktionelle Abschnitte). Die alten internen Daten werden dabei nicht
gelöscht. Der alte PNG-ZIP-Endpunkt leitet auf die Vorschau um.

- Quantitative Daten und freigegebene Freitexte werden ausschliesslich
  über die geprüfte Empfängerprojektion eingebettet. Fragen ohne
  Skalenverknüpfung sind über den Freitextüberblick und das Verzeichnis
  zugänglich. Nicht freigegebene und veraltete Freitextdaten fehlen
  vollständig.
- Rücklauf nach direkt unterstellten Einheiten bleibt erhalten; die
  historische Definition bereits kommunizierter Quoten bleibt getrennt
  von den heutigen Teilnehmerzahlen.
- Alle 171 Tests erfolgreich (unittest discovery); alte
  DOM- und Export-Erwartungen auf die neue V5-Ausgabe übertragen,
  fachliche Daten- und Datenschutzprüfungen beibehalten. Neuer
  Node-Prüfpfad für die echten Rendering-Funktionen mit freigegebener
  synthetischer Analyse, fehlender Freigabe, Filterung, Wellenfenster,
  Folienauswahl, Löschen/Wiederherstellen, Arbeitskopie und
  selektivem Export. Der Browser-Prüfpfad wurde ebenfalls an V5 angepasst.
- AFM: Die alte Freigabe passt nach der Organisationskorrektur nicht
  mehr zur Datenbasis; reale Freitextabnahme nach erneuter Freigabe
  offen. Keine Freigaben in der realen Datenbank ausgelöst.
- Der automatisierte Browserlauf war weiterhin durch das fehlende
  Chromium-Programm blockiert. Die visuelle Bestätigung durch den
  Anwender ersetzt nicht die automatisierte Browserprüfung.

### Erneute Freigabe nach einer Änderung der Organisationsgrundlage (Studio)

Wenn ein bereits importierter Auftrag wegen einer veränderten OE-Grundlage
veraltet ist, prüft das Studio, ob die bisherigen Analysegrundlagen vollständig
gleich geblieben sind: Rohantworten und Fragekontext, zulässige Quellen,
pseudonyme Personen- und Fragezuordnungen, Berichtseinheiten, Herkunft und
Zulässigkeit jeder einzelnen Quelle je Einheit. Eine Änderung ausschliesslich
der Teilnehmendenzahl ohne Auswirkungen auf diese Grundlage ist zulässig.

Nur in diesem Fall wird im alten Auftrag **Auswertung erneut prüfen**
angeboten. Die Überprüfung findet unter einer Schreibtransaktion erneut statt;
die ursprünglichen Importdaten, Referenzen und HR-Korrekturen bleiben bestehen.
Eine alte Freigabe dieses Auftrags wird aufgehoben, die Änderung protokolliert
und die Prüfübersicht geöffnet. Die Auswertung muss aktiv erneut freigegeben
werden, bevor ihre Daten wieder in Berichte einfliessen. Ändert sich eine
freitextrelevante Zuordnung oder eine Antwort, ist ein neuer Gesamtauftrag
erforderlich. Bereits erzeugte Berichtsdateien bleiben unverändert.

AFM-Praxistest auf separater Kopie: 7/7 Berichtseinheiten nach erneuter
Freigabe verfügbar; V5-Amtsbericht enthält 13 Freitextfälle. Originaldatenbank
unverändert.
