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
