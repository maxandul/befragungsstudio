# Bottom-up-Freitext · Entwicklungs- und Abnahmestand

Ausgangsstand: main `b3ae8d0`. Separater Branch `feat/freetext-bottom-up`.
Keine produktive Datenbank, kein Deployment und kein Merge.

## Architektur
- Format 5 (Freitext, unabhängig von Bericht V5). Format 4 bleibt historisch als eigener interner Prüfpfad erhalten. Neu erzeugte V5-Berichte haben ausschliesslich Format-5-Freitext oder keinen Freitext.
- Additive Schema-Migration 2: unveränderlicher Graph in `ft_versions.original`, separate HR-Overlays `ft_bu_edits`, Änderungsprotokoll `ft_changes`, explizite Aktivierung `ft_active`. Sicherung vor Migration. Bestehende Daten werden nicht umgedeutet.
- `freetext_scope.build` liefert zusätzlich tatsächlichen OE-Baum (auch nicht auswertbare und virtuelle Einheiten) und separaten Format-5-Scope-Hash. Die alte Datenschutzmatrix bleibt massgebend. Die Format-4-Hashes werden nicht verändert.
- `freetext_bottom_up.py` ist gleichzeitig Offline-CLI und serverseitiger Validator. Quellen, Personengewichte, unmittelbare und transitive Belege, Fragenbindung, Baumhöhe, initiale/finale Fälle, Schlussabgleich und Revisionsgraph werden lokal berechnet. Die inhaltliche Qualität bleibt eine KI-/HR-Aufgabe.
- Neuer Auftrags- und Prüfworkflow unter Textauswertung (historische Freitextanalyse separat verlinkt). ZIP-Import ist transaktional und idempotent; Wiederholung der Synthese erhält die eingefrorene Codierung. Bei geändertem HR-Schutzstand wird die unveränderte Wiederholung bewusst blockiert; eine neue geprüfte Basis ist erforderlich.
- `freetext_output.for_report` ist der aktuelle geprüfte Empfängerzugriff. Nur aktive, zum aktuellen Inhalt und zur aktuellen Scope-Matrix passende Format-5-Versionen werden projiziert. Export enthält nur lokale Verweis-IDs; keine Rohtexte, Personenschlüssel oder Prüfgründe. Historische Format-4-Vorschau hat eigenen internen Zugriff.
- V5-Originaloberfläche: Hauptansicht in vorgegebener Reihenfolge, Synthesen mit Belegverweisen, vollständiges Verzeichnis nach sichtbaren Synthesen und Restgruppe, Filter Frage/Art/Wortsuche/Herkunft. Keine Trefferzahl, kein Personenfilter; Einzeltexte ohne Personenzahl, Synthesegewichte und Herkunft nur bei hinreichender Gruppengrösse. Folienexport bleibt ausgewählte Projektion.

## Geprüft (synthetische Fixtures)
- Ausgangsstand: 175 Python-Tests.
- Etappe 1: Modell, Höhe 0/1 und beide Budgets, echte Kürzung, disjunkte Belege, Personengewicht, Schutz, Hash, teilweise unzulässiger geerbter Absatz.
- Etappe 2: tatsächlicher ZIP-Export, CLI Einfrieren, nächste Fälle, Zwischenstand, Schlussabgleichpakete, Ergebnis-ZIP, erneuter Syntheselauf, atomarer/idempotenter Import.
- Etappe 3: HTTP-Auftrag, Import, Prüfübersicht, Aktivierung, redaktionelle Änderung, transitive Schutzsperre; keine reale Freigabe.
- Etappe 4: HTTP Einzelbericht und Paket-ZIP, nur Format 5, keine internen IDs oder Schutzmarker; Node-VM-Test des V5-Verzeichnisses, kombinierter Filter und ausgewählter Folien-/Arbeitskopieexport. Historische Tests prüfen Format-4-Projektion nur noch intern.
- Etappe 5: Schlussabgleich-Muster, automatisierte tiefste gemeinsame OE, Revisionskennzeichnung, keine unbegründete Neusynthese, Regression.

```sh
python -m unittest discover -s tests
node tests/check_original_v5.cjs
node tests/check_bottom_up_v5.cjs
python tests/browser_report_v5.py --executable /pfad/zu/chromium
```

## Offene Abnahme / Einschränkungen
- Keine aktuelle produktive Datenbankkopie und keine erneute vollständige externe KI-Auswertung mit realen Pilotdaten verwendet; die fachliche Pilot-Zusammenfassung diente als Referenz, die letzte Präzisierung ist in Anleitung und Tests berücksichtigt. Vor Produktiveinsatz einen neuen echten Auftrag in einer Datenbankkopie durchführen.
- Die technische Prüfung kann nicht beurteilen, ob ein Text semantisch zu seinen Belegen passt, ob eine Bündelung fachlich sinnvoll ist oder eine indirekte Identifikation durch Inhalte verbleibt. Vollständige semantische Gegenprobe und HR-Entscheid sind zwingend.
- Der echte Playwright-Browsertest wurde auf Format 5 angepasst; Chromium war in der Arbeitsumgebung nicht vollständig installiert. Die Node-VM-Prüfung ersetzt keine visuelle Browserabnahme.
- Die komplette neue Synthese auf einem geänderten HR-Schutzstand verlangt einen neuen geprüften Auftragsstand; es gibt keine automatische Umdeutung von Freigaben.
- Gezielte fachliche Sichtprüfung der Abgleichnotizen und Musterentscheidungen bleibt notwendig; der Validator erzwingt Abdeckung, Frage-/OE-Bindung, Budget und Graphregeln, aber keine semantische Qualität der Auswahl.
