# Bericht V5 – Bedienung

Der V5-Bericht hat die Hauptansichten **Überblick** und **Vertiefung**.
Im Überblick stehen aktuelle Kennzahlen, die kompakte Rücklauftabelle und
Freitextverweise; die Vertiefung enthält Zeitverläufe, OE-Vergleiche,
Einzelfragen sowie die freigegebenen Freitextlisten und Zusammenfassungen.
Über **Ansicht** werden die Darstellungsoptionen angepasst, über **Lesehilfe**
die Erklärungen geöffnet. Die historischen Erläuterungen unten gelten
weiterhin für Berechnungsregeln und Datenhaltung.

- **Rücklauf nach Einheit:** Die Tabelle zeigt direkt nachgelagerte Einheiten,
  Führungsteam und gegebenenfalls virtuelle direkt unterstellte Mitarbeitende
  getrennt. Auch bei weniger als fünf Einladungen bleibt die bekannte
  Anzahl sichtbar. Bei weniger als fünf Teilnahmen steht «Unter 5» und
  die Rücklaufquote wird nicht ausgewiesen.
- **Vergleiche in der Vertiefung** lassen sich unter «Ansicht» einschalten.
  Übergeordnete OE und Amt erscheinen im Zeitverlauf als eigene Linien und im
  OE-Vergleich als senkrechte Referenzlinien. Die Legende zeigt die genauen
  Vergleichswerte. Sehr nahe Linien stehen zur besseren Lesbarkeit direkt
  nebeneinander. Gruppen ohne ausweisbaren Fragewert bleiben mit dem Hinweis
  «Nicht ausgewiesen» sichtbar.
- **Aussagenverzeichnis:** Nur freigegebene Aussagen der gewählten Einheit und
  Bezugswelle; keine Rohantworten oder nicht freigegebenen Inhalte.
  Suche, kombinierbare Filter, Sortierung und Folienvormerkungen.
- **Folien:** Über Plus-Schaltflächen oder den Inhaltskatalog Bausteine auf
  die aktuelle Folie übernehmen. Eigene Texte, Reihenfolge, Metrik,
  Wellenfenster, Intervalle und Vergleiche je Folie festlegen. Die
  Präsentation als eigenständiges HTML enthält nur ausgewählte Bausteine.
  Umfangreiche Folien sind scrollbar.
- **Speichern:** Arbeitskopie als eigenständiges HTML inklusive vollständig
  freigegebenem Bericht, Ansicht, Filtern, Vormerkungen und Folien.
  Beim erneuten Öffnen derselben Datei werden diese Einstellungen
  wiederhergestellt. Eine Arbeitskopie ist keine Kopie der Datenbank und
  aktualisiert sich nicht automatisch. Für die Weitergabe nur die passende
  Berichtseinheit bzw. den ausgewählten Präsentationsexport verwenden.
- Die bisherigen PNG-, ZIP- und Druckwege bleiben verfügbar. Arbeitskopie
  und Präsentation ergänzen den bestehenden Berichtsdateinamen um einen
  eindeutigen Suffix.

Der technische Abnahmestand, die Testergebnisse und die noch offene
visuelle Browserabnahme sind in [BERICHTE_V5_ETAPPEN.md](BERICHTE_V5_ETAPPEN.md)
dokumentiert.

---

## Berichte insgesamt oder zu einer Bezugswelle

Unter «Berichtsgestaltung» lässt sich der Berichtsumfang auswählen:

- **Gesamtauswertung:** alle eingeschalteten Fragen der ausgewählten Vergleichswellen.
- **Bezugswelle:** nur eingeschaltete Fragen, die in dieser Welle erhoben wurden. Für diese Fragen werden alle vorhandenen Vergleichswerte aus dieser und früheren Wellen einbezogen. Spätere Wellen werden nicht angezeigt. Fragen werden anhand der konfigurierten Verknüpfungen über unterschiedliche Quell-IDs hinweg erkannt.

Eine Bezugswelle ist kein reiner Datumsfilter: Sie bestimmt den Fragenumfang, während der Zeitverlauf erhalten bleibt. Beispiel: Eine Frage wurde in Welle 1 und 2 gestellt, eine andere nur in Welle 1. Der Bericht zu Welle 2 enthält die erste Frage mit beiden Messzeitpunkten. Die zweite Frage erscheint nur in der Gesamtauswertung oder im Bericht zu Welle 1.

Die Reihenfolge ergibt sich aus den Antwortdaten der Wellen. Die Häkchen unter «Vergleichswellen bei eigener Wellenauswahl» gelten nur ohne Bezugswelle. Globale Frageausschlüsse und Ausschlüsse einzelner Quellfragen je Welle werden berücksichtigt. Eine Frage, die in der Bezugswelle vollständig ausgeschlossen ist, erscheint auch nicht mit historischen Ergebnissen im Bericht zu dieser Welle.

Segmentfilter und Mindestfallzahl gelten weiterhin für jeden dargestellten Messzeitpunkt. Liegt eine Frage in der Bezugswelle unter der Mindestfallzahl, können ausreichend grosse historische Stichproben weiterhin gezeigt werden; die geschützten Ergebnisse bleiben ausgeblendet. Vollständige Freitexte sind von der Berichtsausgabe ausgeschlossen.

Die Auswahl gilt für die Berichtsvorschau, heruntergeladene HTML-Berichte und PNG-/ZIP-Exporte. Der Berichtskopf nennt die Bezugswelle; Charts zeigen die tatsächlich dargestellten Zeitpunkte. Der Rücklauf wird für die einbezogenen Vergleichswellen dargestellt.

## OE-Berichte und thematische Besprechungsgrundlage

Unter «Berichtsgestaltung» ersetzt eine Auswahl nach Organisationspfad die bisherigen Freitextfelder Merkmal/Einheit. Die Vorschau öffnet in einem neuen Tab und bietet einen Link zurück zur App. HTML-Downloads bleiben eigenständig nutzbar.

Das gemeinsame OE-Verzeichnis unter «Organisation» unterstützt vollständige CSV-/XLSX-Importe und das Anlegen/Bearbeiten einzelner Einträge. Die ausgefüllten Ebenen bilden den Pfad Amt → Bereich → RAV-Gruppe → Abteilung → RAV → Team; leere Zwischenebenen werden übersprungen. Ein Import ersetzt den vollständigen Verzeichnisstand ab dem angegebenen Datum. Änderungen am selben Gültigkeitsdatum ersetzen diesen Stand; spätere Stände gelten bis zur nächsten Änderung. Die vorhandene Liste wird bei der ersten Änderung als Ausgangsstand erhalten. Das Verzeichnis ändert weder Antwortzuordnungen noch gespeicherte Grundmengen. Beim Import gilt weiterhin die erste Tabelle.

Die Auswahl berücksichtigt den vollständigen Pfad, damit gleich benannte Untereinheiten verschiedener Bereiche getrennt bleiben. Historische, tatsächlich in Antworten vorkommende Pfade bleiben auswählbar. Die Untereinheiten für den aktuellen Vergleich stammen aus dem Verzeichnisstand zum Beginn der Bezugswelle; fehlt ein Verzeichnis, werden die beobachteten Antwortpfade verwendet. Eine neue Verzeichnisversion erzeugt keine rückwirkende Umorganisation historischer Antworten. Umbenennungen bilden zunächst unterschiedliche Pfade; fachlich gewollte historische Zusammenführungen benötigen weiterhin geprüfte wellenbezogene Segmentregeln. Stabile, von der Bezeichnung unabhängige OE-Identitäten und Profilgenerierung sind eine spätere Ausbaustufe.

Berichte gliedern die freigegebenen Fragen nach dem Feld «Thema» aus der Fragenverwaltung. Für Puls AFA kann ein Themenvorschlag übernommen werden; er ergänzt nur leere Themenfelder:

- Engagement und Entwicklung
- Führung und Feedback
- Information und Orientierung
- Zusammenarbeit und Austausch
- Arbeitsbedingungen und Gesundheit

Unter «Weitere Fragen» stehen nicht zugeordnete Fragen. Die Zuordnung ist anschliessend unter «Fragen» editierbar. Aus Themen werden keine neuen Summenscores gebildet.

Jedes Thema zeigt zunächst gemeinsame Punktdiagramme mit bis zu fünf Fragen gleicher Skala: Zeitvergleich der ausgewählten OE und aktueller Vergleich der direktunterstellten Einheiten inklusive des ausgewählten Gesamtergebnisses. Die AFA-Themen folgen der obigen Reihenfolge. Unterschiedliche Skalen erscheinen getrennt; Fragen mit im Zeitverlauf veränderter Skala bleiben in den Details. Farben und Symbole kennzeichnen Wellen bzw. Einheiten; die Legende erlaubt deren Auswahl. Fehlende oder geschützte aktuelle Werte bleiben leer und werden nicht mit historischen Werten aufgefüllt. Es werden keine Themenmittelwerte berechnet. Mittelwert/Zustimmung gilt auch für die Übersichten.

Die Einzelfragen stehen unter «Einzelfragen und Details» aufklappbar bereit; Themen ohne Skalenübersicht zeigen die Details zunächst offen. Dort bleiben die bisherigen Diagrammkarten verfügbar: Zeitverlauf der ausgewählten OE und aktueller Vergleich der direktunterstellten Einheiten. Der vollständige Fragewortlaut stammt aus der Exportspalte `Question`, ersatzweise aus dem konfigurierten Fragetitel. Mittelwert/Zustimmung werden für den Bericht gemeinsam umgeschaltet. Skalenachsen beschriften ganze Werte; halbe Werte erhalten dezente Hilfslinien. Tabellen unter einzelnen Charts entfallen; gültige n bleiben sichtbar.

Vergleichslinien zeigen die direkt übergeordnete OE und das Projektgesamtresultat. Beide Vergleiche lassen sich über getrennte Checkboxen schalten. Ist eine übergeordnete OE verfügbar, ist zunächst dieser Vergleich aktiv; andernfalls das Gesamtergebnis. In den Themenübersichten stehen die Vergleichswerte in der aktuellen OE-Grafik, auch bei OEs ohne Untereinheiten. Die historischen Themenübersichten zeigen weiterhin nur die gewählten Wellen der ausgewählten OE. Einzelne Reihen lassen sich zusätzlich über die Legende schalten. Diese Auswahl bleibt beim Wechsel von Kennzahl oder Vergleich erhalten und wird beim PNG-/ZIP-Export übernommen. Die Werte der ausgewählten OE stehen in den Themenübersichten rechts neben der Grafik, damit sie die Vergleichspunkte nicht überdecken. Der PNG-Export übernimmt den sichtbaren Linienzustand. Beide Vergleichsgrössen enthalten die ausgewählte OE. Alle Ergebnisse werden aus Antworten berechnet, nicht als ungewichteter Durchschnitt der Untereinheiten. Die Mindestfallzahl gilt auch für Untereinheiten und Vergleichslinien.

Teilnahme/Grundmengen/Rücklauf stehen am Anfang, zusätzlich für die direktunterstellten Einheiten in der Bezugswelle (bei Gesamtauswertung: letzte ausgewählte Welle). Grundmengen werden nicht addiert. Bei mehrfach vergebenem Dimensionswert mit verschiedenen Eltern bleibt eine nur nach Dimension/Wert hinterlegte Grundmenge offen: Sie lässt sich dem konkreten Teilpfad nicht eindeutig zuordnen. Fehlende historische Grundmengen werden nicht ersetzt. Personen ohne Untereinheitszuordnung können im übergeordneten Ergebnis enthalten sein; die Untereinheiten müssen sich deshalb nicht zum Gesamtergebnis summieren.

## Berichtstexte und Freitexte

Eigene redaktionelle Texte bleiben je OE und Bezugswelle verfügbar. Die aktuelle
Berichtsausgabe enthält quantitative Ergebnisse und diese Berichtstexte.
Frühere Einstellungen für Volltexte, Zitate und alte Analysen haben keine Wirkung.
Das gilt auch für Vorschau, Druck, HTML-Download, Direktlinks und Berichtspakete.
Bereits versandte Berichte und die gespeicherten Belegzuordnungen bleiben erhalten.

PNG-/ZIP-Exporte enthalten weiterhin drei Grössen, zusätzlich die OE-Vergleichsgrafiken. Die Grafiken nennen Befragung, OE, Fragewortlaut, Zeitpunkte und gültige n; die wiederholten Befragungsmetadaten entfallen in der HTML-Chartdarstellung. Zusätzlich lassen sich Themenverlauf und Themenvergleich als eigene 1920 × 1080-PNGs exportieren; sie werden auch in das vollständige ZIP aufgenommen. Diese Folien enthalten vollständige Fragewortlaute und n je Frage in der Reihenfolge der Legende. Pro Folie stehen höchstens fünf Fragen. Redaktionelle Texte bleiben im HTML-Bericht und fehlen in den Grafikexporten. Der Export eines gesamten Kapitels inklusive redaktioneller Texte bleibt offen.

## Redaktion und Detailansicht ab 0.1.11

Die Lesehilfe «So liest du die Ergebnisse» erklärt Teilnahme, Kennzahlen, Vergleiche,
Konfidenzintervalle und Vollerfassung in einer abgestimmten Kurzfassung.
Der Zusatz zum Führungsteam erscheint nur, wenn die Gruppe im Bericht enthalten ist.

- Fragen unter «Fragen» mit ganzzahligen Reihenfolgen innerhalb des Abschnitts sortieren. Die Sortierung gilt für Einzelcharts, Themenübersichten und PNGs von oben nach unten.
- Die einmaligen AFA-Ergänzungen verschieben Entwicklungsmöglichkeiten aus der früheren Standardgruppe zu Arbeitsbedingungen/Gesundheit und ergänzen die bekannten Textbeziehungen und den BGM2-Optionskatalog. Eigene Themen, Reihenfolgen und Optionskataloge bleiben erhalten. Bestehende übergeordnete Zusammenfassungen werden nicht automatisch umgeschrieben.
- Unter Einzelcharts steht statt des wiederholten gültigen n die Zahl ohne auswertbare Antwort (fehlend definierte/leere Werte und Teilnahmen ohne Antwortzeile). Vorhandene ungeklärte Werte stehen separat. Daraus lässt sich kein sicherer Anteil bewusst übersprungener Fragen ableiten; bedingt nicht angezeigte Fragen können ebenfalls enthalten sein.
- HTML-Downloads enthalten keinen Rücklink zur lokalen App; die Vorschau behält ihn. Die Produktzeile entfällt. Die Zustimmungserklärung nennt für die Standardskala ausdrücklich Antworten 4 und 5; PNGs mit einer abweichenden Grenze nennen diese.

## Lesestruktur und Grundmengenverwaltung ab 0.1.12

Diagramme haben eine dezente Umrandung. Vorschau und HTML-Download verwenden dieselbe Darstellung.

Gespeicherte Grundmengen lassen sich je Zeile bearbeiten oder löschen. Eine Änderung der Welle oder Einheit wird atomar durchgeführt und bei einem bereits belegten Ziel abgewiesen. Die Bearbeitung prüft Projekt und bisherigen Wert, damit eine veraltete Seite keine neuere Korrektur überschreibt. Gelöscht wird nur die konkrete Grundmenge, nicht die Antworten oder die zugrunde liegende Mitarbeitendenbasis. Ohne Grundmenge wird kein Rücklauf berechnet; ein späterer Seed-Lauf kann einen fehlenden Wert erneut ergänzen.

## OE-Leitung und Rücklaufbasis ab 0.1.13

Die Leitung der jeweils dargestellten OE wird anhand von Kadertyp `100` oder `1000` und exaktem vollständigem Organisationspfad ausgeschlossen. Unterstellte Leitungen bleiben enthalten; `110` und andere Werte führen nicht zum Ausschluss. Das gilt unabhängig für die ausgewählte OE, ihre Untereinheiten, Eltern- und Gesamtvergleiche. Der Filter wirkt vor allen Kennzahlen und Mindestfallzahlen. Ohne verfügbare Kadertyp-Kennzeichnung können keine Leitungspersonen aus den Antworten identifiziert werden.

Die Grundmenge wird nicht anhand der beobachteten Leitungsantworten verändert. Unter Grundmengen kann stattdessen die Anzahl der darin enthaltenen eingeladenen eigenen Leitungspersonen bestätigt werden. Der Bericht zieht diese Zahl ab; unbekannte Anteile lassen die Rücklaufquote offen, wenn das Exportformat Kadertypen führt. Bereits ohne eigene Leitung erfasste Grundmengen werden mit Leitungsanteil `0` bestätigt. Einzelkorrekturen, Verschiebung und Löschung behandeln Grundmenge und Leitungsanteil gemeinsam; die Quelldaten bleiben erhalten.

## Konfidenzintervalle ab 0.1.14

Die optionalen punktweisen 95%-Intervalle stehen standardmässig ausgeschaltet in «Einzelfragen und Details» zur Verfügung. Mittelwerte verwenden das t-Verfahren (`scipy.special.stdtrit`, Stichprobenvarianz mit n−1), Zustimmungsanteile Wilson mit z = Φ⁻¹(0.975). Beide verwenden ausschliesslich gültige Antworten nach der bestehenden Filterung. Ohne gültige Werte gibt es keine Grenzen; bei n=1 wird kein t-Intervall berechnet. Wilson bleibt auch bei 0 oder 100 Prozent nicht künstlich punktförmig. Bei konstanter Antwort ist das rechnerische t-Intervall punktförmig.

Zeitverläufe zeigen ausschliesslich die Intervalle der ausgewählten OE, Einheitenvergleiche die Intervalle jeder dargestellten Untereinheit. Themenübersichten und Auswahlcharts bekommen keine zusätzlichen Intervalle. Sichtbare Intervalle werden in Einzel-PNGs und im ZIP übernommen; n und Grenzen stehen im Tooltip. Die festen Skalen bleiben erhalten; die Zeichnung wird an den Skalenrändern begrenzt, ohne die berechneten t-Grenzen zu ändern. Die PNG-Beschriftung nennt 95%-KI, Verfahren und einen Hinweis, dass Nichtteilnahme nicht abgebildet wird.

Keine Korrektur für endliche Grundmengen oder Mehrfachvergleiche. Keine Signifikanzbehauptung aus Intervallüberlappungen. Keine Abbildung von Nonresponse-Bias und keine Aussage, dass wiederholte Wellen oder überlappende OE-Gruppen unabhängig seien. Für die angestrebte Vollerhebung ist dies eine optionale modellbasierte Vertiefung.

Methodische Referenzen: [t-Intervall, NIST](https://www.itl.nist.gov/div898/handbook/eda/section3/eda352.htm), [Wilson, NIST](https://itl.nist.gov/div898/handbook/prc/section2/prc241.htm), [SciPy t-Quantile](https://docs.scipy.org/doc/scipy/reference/generated/scipy.special.stdtrit.html).

62 Tests bestanden, einschliesslich externer numerischer Referenzwerte, n=0/1, konstanter Antworten, Zustimmungsanteilen 0/100, abweichender Grenzen, vorhandener Leitungsausschlüsse, Fallzahlschutz, Tooltip, Zeichenrichtung und Exportzustand. PNGs mit AFA-Daten visuell geprüft. Für das Update ist einmal `INSTALL.bat` zum Ergänzen von SciPy nötig; keine Änderung am Datenbankschema.

## Einstellungen und Berichtstexte wiederverwenden

Unter «Berichtsgestaltung» öffnen Vorschau, HTML und PNG-ZIP den Bericht mit der aktuell sichtbaren Auswahl. Im Berichtspaket erhält jede angehakte OE einen eigenen Bericht. Die Suche im OE-Baum behält bereits gesetzte Häkchen bei.

Eine benannte Konfiguration speichert die Berichtsoptionen, Wellen, OE und die Paket-Auswahl für das Projekt. Beim nächsten Öffnen erscheint die zuletzt gespeicherte Konfiguration. Unter einem anderen Namen lässt sich eine Variante speichern.


«Berichtstexte bearbeiten» öffnet die Redaktion für den gewählten Umfang und die Bezugswelle.
«Alle Berichtstexte speichern» übernimmt die Abschnitte zusammen.
Die Auswahl im Berichtspaket umfasst bis zu 50 Einheiten eines Zweigs.

Einzelne HTML-Berichte und die HTML-Dateien im Berichtspaket heissen `JJJJ_MM_Puls_OE.html`. Massgebend ist die Bezugswelle oder bei eigener Wellenauswahl die letzte ausgewählte Welle in der Berichtsreihenfolge. Enthält der Wellenname keinen Monat, wird der Monat der ersten datierten Antwort verwendet. Ohne bestimmbare Zeitangabe steht `0000` für das fehlende Jahr und `00` für den fehlenden Monat. Bei gleichen Dateinamen im ZIP erhalten die betroffenen Berichte separate nummerierte Ordner.

## Übergabe der neuen Freitextanalyse

Das Studio zeigt unter **Textauswertung** die Übersicht der verfügbaren und
zurückgehaltenen Einheiten. Die Vorschau verwendet dieselbe Funktion wie der
künftige Berichtsgenerator. Sie erzeugt kein neues Berichtslayout.

`freetext_output.for_report(c, pid, wave, unit, missing)` liest in einer gemeinsamen
SQLite-Lesetransaktion mit `sqlite3.Row` die aktive Fassung und prüft den aktuellen
Datenstand. `unit` ist die lokale ID aus der Berichtsstruktur einschliesslich der
virtuellen Gruppen. `missing` ist der globale Standard für Fehlwerte.
Bei einer veralteten oder fehlenden Freigabe, unbekannten Einheit oder offenen
Zusammenfassung liefert die Funktion `None`. In diesem Fall keine Ersatzdaten
einsetzen. Eine leere Liste von Fällen bedeutet eine gültige Ausgabe ohne Aussagen.

| Feld | Inhalt |
|---|---|
| `einheit`, `faelle` | Anzeigename der ausgewählten Einheit und ihre zulässigen Fälle |
| `id`, `typ`, `titel`, optional `skalenfrage` | Lokaler Fallverweis, Frage oder Thema, Titel und gegebenenfalls zugehörige Skalenfrage |
| `anzahl`, optional `personen` | Anzahl verschiedener Aussagen und gegebenenfalls verschiedener Personen |
| `aussagen` | Vollständige Liste mit falllokaler ID, Text und Art. Unterthema, Führungsebene, Herkunft und Gewicht in Personen sind optional. |
| `ansicht` | Bis 16 Aussagen Liste, ab 17 Zusammenfassung |
| `gedanken`, `beispiele` | Ab 17 Aussagen geordnete Gedanken mit ihren Aussageverweisen sowie drei bis fünf separate Beispielverweise |

Nur vorhandene Felder für Anzeige, Filter und Sortierung verwenden. Verweise gelten
innerhalb eines Falls. Keine Quellen, Originaltexte, zentralen Kennungen oder
internen Sperrgründe ergänzen. Folien übernehmen nur ausgewählte Inhalte.
Die Art allein beeinflusst die Reichweite nicht. Hervorhebungen nur für «Wunsch
aus der Befragung» und «Vorschlag aus der Befragung» verwenden.

Die fünf gültigen Antworten werden je Ursprungsfrage und Berichtseinheit geprüft.
Die Gruppen für Herkunft, Führungsteam und «ad hoc» beruhen auf der Teilnahme.
Eine einzelne Aussage darf eine Person vertreten. Bei gemischter Herkunft mit
weniger als fünf Personen in einer beteiligten Herkunftsgruppe entfällt die
Herkunftsliste. Sind es auch insgesamt weniger als fünf, entfällt das Gewicht.
Bei verdeckten Gewichten entfällt die Personenzahl des Falls. Eine fehlende Zahl
ist kein Nullwert. Inhaltliche Deckung und Zahlen im Fliesstext bleiben Teil der
fachlichen Prüfung.

Das [Beispielobjekt](tests/fixtures/freitext_report.json) zeigt beide Ansichten mit erfundenen Aussagen. Die Tests in `tests/test_freetext_output.py` vergleichen die erzeugte Ausgabe mit diesem Objekt.
Sie prüfen die verfügbaren Verweise, den Schwellenwechsel, die Sperre einzelner
Einheiten und den Vergleich des gesamten Datenobjekts mit und ohne sensible Aussage.

### AFM: Amtsleitung in einer administrativen Untereinheit

Die Amtsleitung und die Assistenz sind beim AFM organisatorisch in AFM AL
(520AL) erfasst. Für die Auswertung wird nur bei Kadertyp 100 bzw. 1000
am exakten Pfad AFM / AFM AL die fachliche Leitungszuordnung auf AFM
verschoben. Die Assistenz und die importierten Quellwerte bleiben unverändert.
Die Grundmengen bleiben inklusive der physischen Zuordnung gespeichert.
Bei bestätigtem Leitungsanteil 1 auf beiden Ebenen ist die Amtsleitung
bereits in der Untereinheit enthalten; sie wird bei der Berechnung der
direkt Eingeladenen nicht ein zweites Mal abgezogen und gehört nicht zum
Führungsteam der unterstellten Einheiten. Abweichende Angaben werden
weiter als Prüfbedarf gekennzeichnet. Die Freitextfreigabe muss nach
Änderung der fachlichen Zuordnung erneut geprüft werden, da sich die
freigegebenen Berichtskohorten ändern können.
