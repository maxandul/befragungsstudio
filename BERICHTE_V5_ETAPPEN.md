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
