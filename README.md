# Befragungsstudio 0.1.26

Erste lokale Umsetzung für Befragungsdaten. Charts mit lokal mitgeliefertem Chart.js 4.4.8; Matplotlib wird nicht benötigt. Python 3.11 oder neuer mit Python
Launcher unter Windows. Alle Oberflächendateien werden mitgeliefert.


## Freitextanalyse: Bottom-up (Format 5)
Der Einstieg erfolgt über **Textauswertung**. Neue Gesamtaufträge enthalten
die verbindlichen Bottom-up-Anleitungen und das offline lauffähige Prüfprogramm.
Format 4 bleibt nur als historischer interner Prüfpfad erhalten; für neue
V5-Berichte ist eine aktuelle, explizit freigegebene Format-5-Analyse nötig.
Siehe [Entwicklungs- und Abnahmestand](FREITEXT_BOTTOM_UP_ETAPPEN.md).
Die älteren Freitext-Anleitungen dienen ausschliesslich der Historie.

## Start

1. ZIP vollständig entpacken.
2. Einmalig `INSTALL.bat` ausführen. Die Installation benötigt Paketdownloadzugriff.
3. `START.bat` öffnen. Die App startet unter http://127.0.0.1:5051.
4. Das Konsolenfenster geöffnet lassen. Strg+C beendet die App.

Alternativ: `python -m pip install -r requirements.txt`, danach
`python app.py --open-browser`. Ein anderer Port ist mit `--port 5061` möglich.
Der Server bindet ausschliesslich an 127.0.0.1. Node.js ist nicht erforderlich.

## Erster Durchlauf

1. Bereich Echonovum oder Andere Daten/Tools öffnen, Befragung anlegen.
2. CSV/XLSX laden. Bei Excel kann ein Blattname ausgewählt werden.
3. Spaltenzuordnung prüfen. Echonovum erhält Vorschläge für Long-Format.
4. Fehlende Wellen über Zeiträume ergänzen. Beispiel für AWI:
   `Puls AWI 2024 | 01.01.2024 | 31.12.2024`.
   Befüllte Wellenfelder haben Vorrang vor Zeiträumen; ein fester Name überschreibt beides.
5. Vorschau prüfen und Daten übernehmen.
6. Unter Fragen Berichtsbezeichnungen, gemeinsame Fragenkennungen, Skalen,
   Zustimmungsgrenzen und fehlende Werte prüfen. Bei Skala 1–10 ist die
   Standardgrenze 4 zu ändern. Mehrfachauswahl benötigt vollständige Optionen.
7. Unter Segmentierung je Welle Quellspalten den frei benennbaren Merkmalen zuordnen.
   Wertzuordnungen vereinheitlichen abweichende Namen.
8. Unter Grundmengen Gesamtzahlen sowie bei Bedarf die Zahlen einzelner Einheiten
   hinterlegen. Es sind vollständige Zahlen inklusive Untereinheiten; keine Summierung.
9. Wellen und Organisationseinheit auswählen. Für jede Frage gilt eine feste Mindestfallzahl von fünf.
10. Die [Freitextanalyse](#freitextanalyse--hr-prüfung-einer-welle) getrennt vorbereiten und freigeben.
11. Den quantitativen Bericht unter «Berichtsgestaltung» konfigurieren und als HTML oder PNG-ZIP herunterladen.

## Daten und Sicherung

Daten und gespeicherte Regeln liegen im Ordner `instance`. Zur Sicherung die App
beenden und diesen Ordner vollständig kopieren. Beim Update bleibt er erhalten.
Die SQLite-Datei enthält Originalantworten und Rohwerte einschliesslich Freitexten.
Das Auslieferungspaket enthält keine Befragungs- oder Personaldaten.
Die App führt keine Netzwerkaufrufe aus. Berichte enthalten Chart.js, die berechneten Ergebnisdaten und den Exportcode vollständig eingebettet;
Empfänger benötigen keine laufende App und keinen Internetzugang.

Antworten werden über Befragung + Welle + Fragebogenkennung + Quellfrage
wiedererkannt. Erneutes Importieren aktualisiert vorhandene Antworten und ergänzt
neue. Aus dem Export entfernte Antworten werden nicht automatisch gelöscht.
Ohne ID im breiten Format ist nur dieselbe unveränderte Datei wiedererkennbar.
Für aktualisierte Exporte ist eine stabile ID erforderlich.

## Umfang und nächste Etappen

Dies ist ein erster funktionsfähiger Durchlauf, noch keine vollständige Umsetzung
aller besprochenen Funktionen. Implementiert sind zwei Importwege, gespeicherte
Konfiguration, Fragen- und Wertzuordnung, manuelle Grundmengen, Mittelwerte,
Zustimmungsanteile, Auswahlhäufigkeiten und HTML/PNG-Exporte. Im Bericht kann bei Skalen zwischen Mittelwert und Zustimmungsanteil gewechselt werden.

Das OE-Verzeichnis kann bereits importiert werden. Es ändert keine historischen
Antwortzuordnungen. Diese werden vorerst über die Segmentregeln gepflegt.
Die Berichtsauswahl erfolgt über den vollständigen Organisationspfad inklusive unterstellter Einheiten. Unter «Organisation» lassen sich Einträge und datierte Verzeichnisstände pflegen.
Skalencharts zeigen Mittelwerte oder Zustimmungsanteile über die Wellen. Auswahlcharts zeigen die letzte
Welle nach dem frühesten Antwortdatum. Rücklaufquoten werden als Tabelle gezeigt.
Fragen werden zunächst anhand ihrer Quell-ID angelegt. Änderungen des Wortlauts
bei gleicher ID werden noch nicht automatisch als neue Version angezeigt.

Pulsimporte enthalten gemäss vereinbartem Exportverfahren nur abgeschlossene
Feedbacks. Andere Tabellen sind vor dem Import auf die gewünschte Teilnahmebasis
zu beschränken. Mindestfallzahlen gelten je Frage; Teilnahmezahlen sind sichtbar.
Mehrfachauswahl mit unklaren Resten wird als ungeklärt ausgewiesen und nicht
teilweise gezählt. Wellen werden nach ihrem frühesten Antwortdatum sortiert; ohne Datumsangaben
werden sie ans Ende gestellt und nach Namen sortiert.

## Tests

`python -m unittest discover -s tests -v`
Die Tests arbeiten ausschliesslich mit synthetischen Daten und temporären Datenbanken.

## Update von 0.1

Matplotlib ist vollständig entfernt. Chart.js ist als lokale JavaScript-Datei
mitgeliefert (MIT-Lizenz unter static/vendor). Kein npm, kein CDN-Aufruf beim
Betrieb und kein zusätzliches Python-Chartpaket sind nötig. Bereits vorhandene
Python-Abhängigkeiten wie Flask, Waitress, pandas und openpyxl bleiben erforderlich.
Wenn diese fehlen, kann die App ohne deren Installation weiterhin nicht starten.

Die App beenden und die Programmdateien aus dem ZIP ersetzen; den bestehenden
Ordner instance mit Daten und Konfiguration beibehalten. Neue Datenbankfelder werden beim Start automatisch ergänzt. Nach dem Update START.bat ausführen. Eine erneute Installation nur
wegen des Chartwechsels ist nicht nötig.

PNGs werden im Browser erstellt, mit weissem Hintergrund, Berichtskontext und
aktueller Metrik. Grössen: 1920 × 1080, 960 × 1080 und 1200 × 900 Pixel. Der
ZIP-Export bündelt alle drei Formate je sichtbarem Chart. Ein vorhandener Einstieg
«Alle PNGs als ZIP» öffnet dafür den Bericht und startet die Erstellung.
Downloads setzen einen Browser mit aktiviertem JavaScript und erlaubten Downloads
voraus. Die Tabellen bleiben auch ohne JavaScript lesbar.

Die automatisierten Tests prüfen Berechnung, Import, eingebettete Berichte,
Exportkonfiguration und ZIP-Struktur. Der optionale Node-Test verwendet ein
Canvas-Testdouble und ist kein Nachweis für die tatsächliche Browserdarstellung.

## Startdiagnose ab 0.1.2

START.bat zeigt sofort den Programmordner und den Aufruf von Python. run_web.py
zeigt anschliessend das Laden jedes Pakets, die Datenbankinitialisierung und das
Belegen des lokalen Ports. Die Browserseite öffnet erst nach erfolgreichem
Serverstart. Ohne automatische Browseröffnung die angezeigte Adresse manuell
öffnen. Das Fenster bleibt auch nach einem Fehler offen.

Diagnoseprotokoll: instance/start.log. Bei Startproblemen die letzte sichtbare
Meldung und gegebenenfalls das Protokoll weitergeben. Wenn die Ausgabe nach
«Starte Python» stehenbleibt, wurde der Python-Code noch nicht erreicht; eine
Ursache kann dann ausserhalb der App liegen. Bei einem Lade-Schritt ist das
betroffene Paket sichtbar. Bei Portkonflikten wird der Fehler angezeigt.
Der Fix benötigt keine zusätzlichen Pakete. Die Batchdatei selbst wurde hier
nicht unter Windows ausgeführt; die Python-Startlogik ist automatisiert geprüft.

## Portkorrektur

Standardport ist 5051. Port 5060 wird von Chromium-basierten Browsern als unsicherer Port blockiert (ERR_UNSAFE_PORT). Keine Browser-Sicherheitsausnahme erforderlich.

## Verständlichere Importzuordnung ab 0.1.3

Teilnahme-ID ersetzt die missverständliche Fragebogenkennung. Bei Echonovum ist
Feedback ID die Kennung einer Teilnahme, Survey ID dagegen die Befragung.
Long bedeutet eine Zeile je Frage und Teilnahme; Breit eine Zeile je Teilnahme.

Die Quelle der Erhebungszuordnung wird ausdrücklich gewählt:
- Jahr und Monat des Antwortdatums (neuer Echonovum-Standard, z. B. 2026-06).
- Eigene Erhebungszeiträume, als Tabelle mit Name, Von und Bis.
- Eine Spalte, z. B. Befragung (object).
- Ein fester Name für die ganze Datei.

Datumsmethoden ignorieren das Befragungsattribut. Monat bedeutet Gruppierung aller
Zeilen nach Jahr und Monat, keinen Ausschluss anderer Monate. Für übergreifende
Durchläufe (etwa Juni/Juli) einen gemeinsamen Zeitraum verwenden. Nicht zugeordnete
Antworten verhindern die Übernahme und werden nicht still ausgeschlossen.
Gespeicherte alte Einrichtungen verwenden zunächst die bisherige Regel, bis die
Methode ausdrücklich geändert wird. Bereits importierte Wellen werden nicht
rückwirkend umbenannt oder zusammengeführt. Bei bereits importierten Daten die
Wellendefinition vor einem weiteren Import beibehalten; eine Umgruppierung alter
Importe ist in dieser Etappe noch nicht implementiert.

## Fragen gemeinsam bearbeiten ab 0.1.4

Die Fragenverwaltung zeigt eine Karte pro gemeinsamer Berichtsfrage. Alle Änderungen
lassen sich mit «Alle Änderungen speichern» gesammelt speichern. Mit aktiviertem
JavaScript geschieht das ohne Seitenwechsel. Bei einer Verknüpfung wird die Liste
aktualisiert und die Scrollposition wiederhergestellt. Suche reduziert die sichtbaren
Karten, ohne Änderungen an ausgeblendeten Fragen zu verwerfen.

Fragen markieren, Zielfrage auswählen, «Markierte Fragen verknüpfen» ausführen.
Die Zielfrage bestimmt Berichtsbezeichnung und Einstellungen der gemeinsamen Frage.
Gleicher Fragetyp und gleiche Skala/Zustimmungsgrenze sind Voraussetzung. Die fachliche
Gleichwertigkeit ist anhand der angezeigten Originaltexte zu prüfen. Gleiche Bedeutung
wird nicht automatisch aus ähnlichen Texten abgeleitet. Enthält eine Teilnahme mehrere
der Quellfragen, wird die Verknüpfung vor dem Speichern verhindert. Quell-IDs, Wellen
und Rohantworten bleiben erhalten. Einzelne Quellfragen können wieder getrennt werden.

«Thema» heisst jetzt «Berichtsabschnitt (optional)» und dient der thematischen
Anordnung, beispielsweise Führung oder Zusammenarbeit. Es berechnet keinen Index.

Fehlende Antwortwerte werden zentral pro Befragung gepflegt und von allen Fragen
ohne Ausnahme geerbt, auch bei zukünftigen Importen. Eigene Listen sind nur bei
aktivierter Ausnahme nötig. Beim Update bleiben abweichende alte Fragenlisten als
Ausnahme erhalten; unveränderte Standardlisten verwenden die gemeinsame Einstellung.
Das Update ergänzt die Datenbank automatisch, ohne Neuimport oder Paketinstallation.
Vor dem Update die App beenden und den Ordner instance sichern.

## Speichern und Sitzungen ab 0.1.5

Der AJAX-Speicheraufruf liest die Zieladresse nun ausdrücklich über getAttribute.
Buttons mit dem Namen action können dadurch nicht mehr die Formularadresse
überdecken und einen Aufruf an eine falsche URL verursachen.

Die App verwendet einen eigenen Session-Cookie-Namen, damit andere localhost-Apps
mit dem Standardnamen session sie nicht überschreiben. Bei abgelaufenem CSRF-Token
wird die Sitzung einmal ohne Seitenwechsel erneuert und nur der zuvor abgewiesene
Aufruf erneut gesendet. Andere Fehler werden nicht automatisch wiederholt.
Validierungsfehler, HTTP-Fehler und interne Serverfehler liefern bei AJAX-Anfragen
lesbare JSON-Meldungen. Interne Fehler erhalten eine Kennung und ein Protokoll in
instance/app.log. Formularwerte werden dabei nicht gezielt protokolliert.

Update: App beenden, Programmdateien ersetzen, .venv und instance beibehalten,
START.bat ausführen und die Browserseite neu laden. Keine neuen Pakete nötig.
Noch nicht gespeicherte Änderungen vor dem Neuladen separat sichern.

## Datenvorschau für Segmentierungen ab 0.1.6

Unter Segmentierung zuerst eine Erhebung auswählen. Typische Organisations- und
Segmentspalten werden mit Anzahl befüllter Teilnahmen, verschiedenen Werten und
Beispielen angezeigt. Mit «Auch andere Datenfelder anzeigen» werden weitere
befüllte Spalten sichtbar. Eine Suche kann Spaltennamen und Beispielwerte filtern.
Nach Auswahl einer Spalte zeigt die Vorschau alle Werte samt Teilnahmezahlen,
fehlende Angaben und widersprüchliche Werte innerhalb einer Teilnahme.

Nach Speichern der Spaltenzuordnung können vorhandene Werte für eine Namensregel
ausgewählt werden. Die Vorschau zeigt Originalwert, aktuellen Berichtsnamen und
Berichtsnamen nach der vorgeschlagenen Änderung, zusätzlich die resultierende
Verteilung. Die Vorschau verwendet dieselben Prioritäten wie die Auswertung und
speichert selbst keine Regeln. Die gewählte Erhebung gilt für beide Formulare.
Alle Erhebungen gemeinsam zählen Teilnahmen über ihre Kombination aus Welle und
Feedback-ID. Antwortzeilen werden nicht mehrfach als Teilnahmen gezählt.
Bei widersprüchlichen Werten kann die Summe über die Werte grösser als die Zahl
der Teilnahmen sein; die Vorschau weist solche Konflikte ausdrücklich aus.

Namensregeln vergleichen jeweils den ursprünglichen Merkmalswert. Eine speziellere
Regel überschreibt eine allgemeine Regel; Umbenennungen werden nicht als Kette
aufeinander angewendet.

## Merkmalauswahl ab 0.1.7

Merkmale werden über ein vollständiges Dropdown ausgewählt. Amt, Bereich,
Abteilung, RAV Gruppe, RAV und Team sind immer sichtbar. Gespeicherte eigene
Merkmale ergänzen die Liste; gleiche Namen erscheinen nur einmal, auch wenn sie
für mehrere Erhebungen zugeordnet sind. Über «Eigenes Merkmal …» wird ein eigener
Name erfasst, der nach dem Speichern ebenfalls in der Liste erscheint.
Beim Wechsel von Merkmal oder Erhebung wird die bereits gespeicherte Quellspalte
für diese Kombination angezeigt. Fehlt eine Regel, bleibt die Quellspalte leer,
damit nicht versehentlich die zuvor ausgewählte Spalte zugeordnet wird.

## Pulsreihen automatisch vorbereiten (Version 0.1.8)

1. App beenden und die aktualisierten Programmdateien übernehmen. `instance` und `.venv` behalten; keine Neuinstallation erforderlich.
2. Die drei ursprünglichen Puls-CSV-Exporte in einen lokalen Ordner legen. Optional `OE_Liste.xlsx` dazulegen. Es dürfen auch nur einzelne Pulsreihen im Ordner liegen.
3. `SEED_PULS.bat` ausführen und diesen Ordner angeben. Das Skript erkennt AWI, AFA und GS anhand der Survey ID. Alternativ zunächst `SEED_PULS.bat --dry-run` für eine Vorschau ohne Datenbankänderung.
4. `instance/seed_puls_report.txt` lesen, dann `START.bat` ausführen.

Vor Änderungen wird eine SQLite-Sicherung unter `instance/backups` angelegt. Die Einrichtung ergänzt vorhandene Projekte und Daten, übernimmt eindeutige bestehende Wellenbezeichnungen und lässt bereits gespeicherte Antworten sowie eigene Berichtstitel erhalten. Bei widersprüchlicher Wellenzuordnung bricht sie ab. Ein erneuter Lauf erzeugt keine doppelten Antworten. Die drei gelieferten Exporte enthalten gemäss Vorgabe ausschliesslich abgeschlossene Feedbacks; ein Statusfilter wird mangels Statusfeld nicht erfunden.

Vorbereitet werden:

- AWI: Juli 2024, Januar 2025, Juni/Juli 2025, Januar 2026 und Juni/Juli 2026. AFA: Oktober/November 2024, 2025 und 2026. GS: September 2024 und August 2026. Diese Zeitfenster sind Vorlagen für die vorliegenden Exporte; spätere Wellen müssen zusätzlich erfasst werden. Ein bestehendes Importprofil wird erhalten.
- Berichtstitel ohne `(PAFA)`, `(PAWI)`, `(PGS)` oder `(PAFM)`, ohne unsichtbare Leerzeichen. GS: «Initiative» wird zu «Leistungsbereitschaft», der falsche Titel «Führungskultur im AWI» zu «Führungskultur im GS».
- 15 geprüfte AFA-Fragenpaare und ein GS-Fragenpaar mit unterschiedlichen IDs. Das Skript kontrolliert zusätzlich Wortlaut, gleiche Einstellungen und doppelte Teilnahmen. Manuell konfigurierte Gruppen werden erhalten. Ähnliche Fragen mit unterschiedlicher Bedeutung bleiben getrennt, insbesondere Feedback durch Vorgesetzte und Feedbackkultur im Team. «Detail BGM» mit den IDs 144807/145766 bleibt wegen unterschiedlichem Inhalt getrennt.
- AWI Januar 2025: sechs Zusatzfragen werden nur für diese Welle ausgeschlossen, wenn alle sechs tatsächlich nur derselben einzelnen Teilnahme zugeordnet sind. Alle Rohantworten, die übrigen Antworten und der Rücklauf bleiben erhalten. Keine pauschale Unterdrückung aller kleinen Fallzahlen.
- Eindeutig benannte Segmentspalten werden als Ausgangsbasis ergänzt. Eine mitgelieferte OE-Liste wird als Referenz ergänzt. AI/AZ werden wegen der Reorganisation getrennt erhalten.

**Noch zu prüfen:** Historische HS-/Hierarchiespalten sind nicht durchgehend identische Ebenen. Deshalb wird HS3 nicht pauschal als Abteilung oder RAV Gruppe gesetzt. Widersprüchliche historische OE-Zuordnungen bleiben offen; die Einrichtung liefert noch keine bereinigte Zuordnung pro Feedback ID für den Anbieter. Auch die vollständigen Optionskataloge für Mehrfachauswahlfragen fehlen im Antwortexport und müssen aus dem Fragebogen ergänzt werden. Vorher erscheinen diese Antworten als nicht auswertbar. Grundmengen für Rücklaufquoten werden nicht aus der Zahl der Antworten geschätzt.

Ausschlüsse lassen sich unter **Fragen → Quellfragen und Erhebungen vergleichen** pro Quell-ID und Welle setzen oder wieder aufheben. «Alle Änderungen speichern» übernimmt sie gemeinsam mit den übrigen Einstellungen. Beim erneuten Seed-Lauf werden einmal bewusst aufgehobene Januar-Ausschlüsse nicht wieder gesetzt.

CLI: `python seed_puls.py --input-dir "C:\Pfad\Exporte" --dry-run`; ohne `--dry-run` werden die Änderungen gespeichert. Für einen abweichenden Datenordner gibt es `--instance`. Keine neuen Python-Pakete erforderlich.


## Puls-Neustart statt vorhandene Einrichtung ergänzen (Version 0.1.9)

Die separat bereitgestellte vollständige Fragenliste enthält 159 Berichtsfragen mit stabilen Kennungen, Quell-IDs, Typen, Wellen und sämtlichen Wortlautvarianten aus den vorliegenden Exporten. Die bestätigten Berichtsausschlüsse sind im Seed hinterlegt: 29 AWI- und 8 AFA-Berichtsfragen werden für alle Wellen ausgeschaltet. Zusätzlich bleiben die sechs AWI-Zusatzfragen im Januar 2025 wellenspezifisch ausgeschlossen. Die Rohantworten und die Teilnahmezählung bleiben erhalten.

Für einen vollständigen Neustart die App beenden und **`SEED_PULS_NEUSTART.bat`** starten. Den Ordner mit den ursprünglichen Puls-CSV-Dateien angeben. Das Skript sichert die Datenbank, entfernt die bisherigen Projekte samt Antworten, Importprofilen, Grundmengen und Frage-/Segmentierungseinstellungen für die mitgelieferten Pulsreihen und richtet sie anschliessend frisch ein. Es ersetzt keine anderen Projekte und löscht nicht das gemeinsame OE-Verzeichnis. Alte Daten und Einstellungen bleiben in der Sicherung erhalten. Es findet keine Löschung auf deinem Rechner statt, bevor du das Skript dort ausführst.

Die Projektzuordnung erfolgt über die Survey ID in den Daten, auch bei abweichenden Projektnamen. Leere Echonovum-Projekte mit dem Namen «Puls AWI», «Puls AFA», «Puls AWA» oder «Puls GS» werden nur entfernt, wenn der passende Export mitgeliefert wird. Enthält ein Projekt zusätzlich andere Befragungen, bricht der Neustart ab. Zurücksetzen und Neuimport laufen in einer gemeinsamen Transaktion: Schlägt die Neueinrichtung fehl, werden auch die Löschungen zurückgerollt.

Vorschau ohne Änderung: `SEED_PULS_NEUSTART.bat --dry-run`. CLI: `python seed_puls.py --reset-puls --input-dir "C:\Pfad\Exporte"`. `SEED_PULS.bat` bleibt für das bisherige Ergänzen erhalten.

Frisch angelegte Wellen heissen nun **AWI: 2024-07, 2025-01, 2025-07, 2026-01, 2026-07** und **AFA: 2024-10, 2025-10, 2026-10**. Die Sommerwellen umfassen weiterhin Juni/Juli und die AFA-Wellen Oktober/November. GS: 2024-09 und 2026-08. Beim blossen Ergänzen werden vorhandene eindeutige Wellenbezeichnungen weiterhin übernommen. Neue zukünftige Wellen müssen im Import einmal mit Namen und Zeitraum ergänzt werden.


## AFA-Grundmengen Oktober 2026 (Version 0.1.10)

`EXPORT_Sendout.XLSX` und `OE_Liste.xlsx` zu den Puls-CSV-Exporten in denselben lokalen Ordner legen. Nach dem App-Update `SEED_PULS.bat` ausführen, um die Grundmengen zu einer bereits eingerichteten AFA-Befragung zu ergänzen. Ein Neustart der Einrichtung ist dafür nicht erforderlich. Bei einer vollständigen Neueinrichtung übernimmt auch `SEED_PULS_NEUSTART.bat` diese Grundmengen. Beide Skripte unterstützen weiterhin `--dry-run` und legen vor dem Speichern eine Datenbanksicherung an.

Die Mitarbeitendenliste enthält eine Spalte mit einem OE-Kürzel pro Person. Jede Zeile zählt eine Person; gleiche Kürzel werden nicht dedupliziert. Die Zuordnung zum Amt erfolgt über das Blatt «OE Liste» des OE-Verzeichnisses, unabhängig vom Spaltentitel der Mitarbeitendenliste. Es werden ausschliesslich Grundmengen für das AFA und die Erhebung Oktober/November 2026 gespeichert. Bestehende eindeutige Wellenbezeichnungen werden übernommen. Andere Ämter und frühere AFA-Wellen erhalten keine Grundmengen aus diesem Export.

Gespeichert werden die Gesamtgrundmenge, Amt, Bereiche, Abteilungen, RAV-Gruppen, RAVs und Teams gemäss den Zuordnungsspalten der OE-Liste. Jede Person zählt auf jeder zugeordneten Ebene genau einmal. Übergeordnete Werte enthalten die über ihre Pfadmerkmale zugehörigen Untereinheiten. Personen mit leerem Bereich bleiben in der Gesamtgrundmenge enthalten, ohne einem Bereich zugeschlagen zu werden. Referenzeinheiten ohne zugeordnete Mitarbeitende werden mit null gespeichert. Direkte OE-Besetzungen werden separat für alle AFA-Kürzel des Verzeichnisses gespeichert, damit direkte Besetzung und Grundmengen inklusive Untereinheiten unterscheidbar bleiben.

Unter «Grundmengen» ist die gespeicherte Mitarbeitendenbasis mit den direkten Besetzungen je OE-Kürzel einsehbar. Ein Quellen- und OE-Verzeichnis-Fingerabdruck dokumentiert die Basis. Die Originaldateien und die berechneten Ist-Zahlen werden nicht ins öffentliche Repository übernommen.

Unbekannte oder mehrdeutige OE-Kürzel, fehlende Pflichtspalten und eine auf mehrere Wellen verteilte AFA-Erhebung führen zum Abbruch statt zu einer unvollständigen Grundmenge. Abweichende bereits manuell hinterlegte Grundmengen werden beim Ergänzen beibehalten und im Seed-Protokoll zur Prüfung ausgewiesen. Bei bewusstem vollständigem Neustart werden sie aus den Dateien neu aufgebaut. Die Stammdateien müssen nach wie vor die tatsächlich eingeladenen Personen abbilden; das Skript erfindet keine weiteren Teilnahmefilter. Historische Segmentkonflikte in den Befragungsdaten werden durch den Grundmengenimport nicht umgedeutet.

Für die zukünftige Profilerstellung steht die wiederverwendbare Berechnung in `population.py` bereit. Die Erstellung der Profile samt automatischer Grundmengensicherung im UI ist noch nicht umgesetzt. Keine zusätzlichen Python-Pakete erforderlich.

## Thematische Berichte für Besprechungen

Die Berichte zeigen pro Thema gemeinsame Punktdiagramme für Zeitverlauf und aktuelle Untereinheiten. Einzelfragen stehen darunter aufklappbar zur Verfügung. Bis zu fünf Fragen gleicher Skala werden auf einer Übersicht zusammengefasst; eine Übersicht berechnet keinen Summenscore. Mittelwert und Zustimmung lassen sich gemeinsam umschalten. Fehlende aktuelle Werte bleiben leer.

Themenverlauf und Themenvergleich können als PNG für eine ganze PPT-Folie heruntergeladen werden. Die Themen-PNGs stehen zusätzlich im vollständigen PNG-ZIP und enthalten Fragewortlaut, OE, Wellen und gültige n. Redaktionelle Texte ergänzen die Themen im HTML-Bericht. Einzelheiten und Grenzen: `BERICHTE.md`.

Aktuelle Themenübersichten zeigen zusätzlich die direkt übergeordnete OE und das klar benannte Gesamtergebnis als getrennt schaltbare Referenzen. Das funktioniert auch ohne Untereinheiten. Ausgeblendete Legendenreihen bleiben beim Wechsel von Mittelwert/Zustimmung und im PNG-/ZIP-Export ausgeblendet.

## Fragenreihenfolge und Berichtsdetails (Version 0.1.11)

Unter «Fragen» legt «Reihenfolge im Berichtsabschnitt» die Reihenfolge fest: kleinere ganze Zahlen zuerst, etwa 10, 20, 30. Gleiche Zahlen werden nach Fragetitel sortiert. «Alle Änderungen speichern» übernimmt die Reihenfolge für den HTML-Bericht, die Themenübersichten und die PNGs.

Textfragen können einer Skalenfrage zugeordnet werden. Die Analyse erhält den Wortlaut der Skalenfrage als Kontext.

BGM2 erhält für Puls AFA den geprüften Optionskatalog mit beiden vorliegenden Wortlautversionen. Die vollständige Option «Nein, aktuell wirkt sich kein Aspekt negativ auf meine Gesundheit aus» und Kommas innerhalb von Optionen bleiben zusammen. Vorhandene eigene Optionskataloge bleiben erhalten. Neue, nicht im Katalog enthaltene Inhalte bleiben ungeklärt; andere Multiple-Choice-Fragen erhalten keinen geratenen Optionskatalog.

Die bisherigen doppelten n-Angaben unter den Einzelcharts entfallen. Stattdessen steht dort die Anzahl ohne auswertbare Antwort, zusätzlich zu gegebenenfalls ungeklärten Antworten. «Ohne auswertbare Antwort» schliesst leere/als fehlend definierte Werte und Teilnahmen ohne Eintrag zur Frage ein. Nicht beantwortet und nicht angezeigt lassen sich aus dem Export nicht zuverlässig unterscheiden. Die Antwortbasis von Auswahlcharts wird separat ausgewiesen.

Heruntergeladene HTML-Berichte enthalten keinen Link zur App; in der Vorschau bleibt er verfügbar. Die zusätzliche Produktzeile entfällt. Zustimmungsanteile werden als Antworten 4 und 5 der gültigen Antworten erklärt; abweichende Grenzen werden weiterhin beachtet.

Update: App beenden, `instance` sichern, Programmdateien aktualisieren und `START.bat` starten. Kein Neuimport und kein erneuter Seed-Lauf erforderlich. Die einmaligen AFA-Anpassungen respektieren eigene Abschnittszuordnungen und bereits gespeicherte Reihenfolgen; spätere Änderungen werden nicht bei jedem Start zurückgesetzt. 51 automatisierte Tests bestanden; BGM2-PNGs mit AFA-Daten in Ganz- und Halbfoliengrösse visuell geprüft.

## Lesbarkeit und Grundmengen korrigieren (Version 0.1.12)

Berichte trennen Kopf, Teilnahme, Navigation und Themen durch eigene Flächen und grössere Abstände. Diagramme erhalten dezente Rahmen und Schatten.

Unter «Grundmengen» steht bei jedem gespeicherten Eintrag «Bearbeiten». Anzahl, Welle, Merkmal und Einheit können korrigiert werden. Existiert für ein neues Ziel bereits eine Grundmenge, wird die Änderung abgewiesen und keiner der beiden Einträge überschrieben. «Grundmenge löschen» entfernt ausschliesslich den betreffenden Wert. Antwortdaten, andere Einheiten und die ursprüngliche Mitarbeitendenbasis bleiben erhalten; ohne Grundmenge bleibt die Rücklaufquote offen. Zwischenzeitlich geänderte Einträge können aus einem alten Browser-Tab nicht überschrieben oder gelöscht werden.

Ein erneuter Seed-Lauf kann fehlende Grundmengen wieder aus der Mitarbeitendenbasis ergänzen. Manuelle Änderungen betreffen die im Bericht verwendeten Werte, nicht die gespeicherte Herkunft der ursprünglichen Berechnung.

Die Zuordnung der Grundmengen im Bericht wird für jede Befragungswelle anhand des damals gültigen OE-Verzeichnisses und der Antwortpfade dieser Welle geprüft. Historische Pfade aus anderen Wellen bleiben auswählbar, blockieren aber keine eindeutige Grundmenge der aktuellen Welle. Bei mehreren gleichnamigen Einheiten innerhalb derselben Welle oder einem abweichenden ausgewählten Pfad erscheint «Zuordnung nicht eindeutig»; fehlende Grundmengen werden weiterhin mit «Nicht hinterlegt» bezeichnet.

Für einzelne historische Rücklaufquoten können getrennte Darstellungsregeln in `participation_policies` hinterlegt werden. `published` zeigt einen bestätigten veröffentlichten Prozentwert mit seiner damaligen Definition. Zähler und Nenner bleiben in dieser Zeile leer, damit die historische Quote nicht neben heute anders berechneten Fallzahlen steht. `omit` lässt eine nicht vergleichbare Quote samt Einladungszahl weg und zeigt die Begründung. Die Regeln gelten je Projekt, Welle, Merkmal und Einheit in Vorschau, Bericht und HTML-Download; Mindestfallzahlen für unterstellte Einheiten gelten weiter. Mehrdeutige Teilpfade erhalten keine veröffentlichte Gesamtquote. Antworten, Ergebnisberechnung, Leitungs­ausschluss und gespeicherte Grundmengen werden nicht geändert; Werte werden nicht auf 100 % begrenzt. Die Regeln sind nicht im öffentlichen Quellcode vorbelegt und werden bei einem vollständigen Puls-Neustart des betreffenden Projekts entfernt.

54 Tests bestanden, darunter Korrektur, Löschung, Kollisionen, Validierung, veraltete Browser-Tabs und Abgrenzung nach Projekt. Keine neuen Pakete, keine Datenbankänderung und kein Neuimport nötig. Der vollständige Browser-Layouttest bleibt in der Ausführungsumgebung eingeschränkt.

## Leitung der eigenen OE ausschliessen (Version 0.1.13)

In OE-Auswertungen werden ausschliesslich Teilnahmen mit Kadertyp `100` oder `1000` ausgeschlossen, deren vollständiger Organisationspfad genau der ausgewerteten OE entspricht. Leitungspersonen unterstellter Einheiten bleiben im übergeordneten Ergebnis enthalten. Andere Kadertypen, beispielsweise `110`, bleiben erhalten. Mehrere direkte Leitungspersonen mit `100` oder `1000` werden vollständig ausgeschlossen. Für die Gesamtauswertung betrifft dies die Leitung der obersten Organisationsebene. Die Zuordnung verwendet die gepflegten wellenbezogenen Segmentregeln und vollständigen Pfade, keine Personennamen oder pauschalen Kaderstufen.

Der Ausschluss erfolgt vor Berechnung und Mindestfallzahlprüfung. Er gilt für Mittelwert, Zustimmung, Auswahlhäufigkeiten, Teilnahme, fehlende Antworten und Freitexte. Jede Vergleichs-OE wird nach derselben Regel für ihre eigene Leitung berechnet. Rohantworten und redaktionelle Zusammenfassungen bleiben unverändert; vorhandene Zusammenfassungen sind fachlich zu prüfen.

Für Rücklaufquoten ist bei «Grundmengen» zusätzlich «Davon Leitungspersonen dieser OE (Kadertyp 100 oder 1000)» zu hinterlegen. Gezählt werden die eingeladenen eigenen Leitungspersonen, nicht die tatsächlich eingegangenen Leitungsantworten und nicht unterstellte Leitungen. Der Bericht zieht den bestätigten Anteil von der gespeicherten Grundmenge ab. `0` bedeutet, dass in der erfassten Grundmenge keine eigene Leitung enthalten ist; leer bedeutet unbekannt. Bei Exporten mit Kadertyp-Feld bleibt die Quote ohne bestätigten Leitungsanteil offen. Die bisherige Mitarbeitendenliste mit ausschliesslich OE-Kürzeln erlaubt keine automatische Bestimmung dieses Anteils. Bei einem Puls-Neustart werden diese Angaben nur für die zurückgesetzten Projekte entfernt.

57 Tests bestanden. Neu geprüft sind eigene/unterstellte Leitungen, mehrere direkte Leitungen, Kadertyp 110, Freitext- und Fallzahlschutz, Vergleichswerte sowie ausdrücklich bestätigte Einladungszahlen unabhängig vom Rücklauf der Leitungspersonen. Das Update ergänzt eine Tabelle für Leitungsanteile automatisch; kein Neuimport nötig.

## Optionale 95%-Konfidenzintervalle (Version 0.1.14)

Im Bericht unter den Darstellungseinstellungen «95%-Konfidenzintervalle in den Einzelfragen anzeigen» einschalten. Der Schalter ist zunächst aus und betrifft ausschliesslich «Einzelfragen und Details», nicht die kompakten Themenübersichten. Im Zeitverlauf erhält die ausgewählte OE vertikale Fehlerbalken; die Vergleichslinien bleiben ohne Intervalle. Im aktuellen Einheitenvergleich erhält jede dargestellte Untereinheit horizontale Fehlerbalken. Tooltip und PNG-/ZIP-Export berücksichtigen Kennzahl, Intervallschalter und die sichtbaren Reihen. PNG-Dateien mit Intervallen tragen `_ci95` im Namen und nennen Methode und Modellhinweis.

Mittelwerte: zweiseitiges punktweises 95%-t-Intervall mit n−1 Freiheitsgraden und Stichprobenstandardabweichung. Mindestens zwei gültige Antworten sind nötig. Zustimmungsanteile: zweiseitiges 95%-Wilson-Intervall für die konfigurierte Zustimmungsgrenze. Fehlende oder ungeklärte Antworten bleiben ausgeschlossen. Die bestehenden Leitungsausschlüsse und Mindestfallzahlen gelten unverändert. Rechnerische t-Grenzen ausserhalb der Skala werden nur im Diagramm abgeschnitten; im Tooltip bleiben sie vollständig. Bei identischen Antworten kann das t-Intervall rechnerisch die Breite null haben.

Die Intervalle beruhen auf einem Modell unabhängiger Beobachtungen, nicht auf einer abgesicherten Zufallsauswahl aus der Belegschaft. Sie erfassen keine Verzerrung durch Nichtteilnahme. Bei einer angestrebten Vollerhebung dienen sie als optionale Analysehilfe; die Ergebnisse der Teilnehmenden sind deskriptiv bekannt. Es gibt keine Korrektur für endliche Grundmengen oder Mehrfachvergleiche. Überlappungen sind kein Signifikanztest. Für Zeit- und überlappende OE-Vergleiche wird keine Unabhängigkeit der verglichenen Gruppen behauptet.

Vollständig erfasste Skalenfragen erhalten pro Frage, Welle und OE ein Sternchen am Wert und kein Konfidenzintervall. Voraussetzung sind eine eindeutig zugeordnete, bekannte Grundmenge, bestätigte eigene Leitungsanteile bei vorhandenen Kaderangaben und genau so viele Teilnehmende und gültige Antworten wie die bereinigte Grundmenge. Historische Prozentangaben ersetzen diese Prüfung nicht. Die Erklärung steht einmal unter «So liest du die Ergebnisse»; Charts, Tooltips und PNGs übernehmen nur die Markierung. Bei unvollständigen Antworten bleiben die bisherigen Intervalle unverändert.

Wenn direktunterstellte OEs angezeigt werden, erscheint zusätzlich das «Führungsteam»: Kadertyp 100 oder 1000 am exakten OE-Pfad einer unmittelbar unterstellten Einheit. Die eigene Leitung und tiefere Führungsebenen gehören nicht dazu. Die Gruppe umfasst ausschliesslich die Bezugswelle, benötigt die Mindestfallzahl an Teilnehmenden und wird je Frage erst ab der Mindestanzahl gültiger Antworten gezeigt. Ihre Antworten bleiben im Gesamtergebnis enthalten. Die zusätzliche Gruppe wird weder mit den OE-Ergebnissen addiert noch als eigene Organisationseinheit gespeichert. Ohne bekannte Einladungsgrundmenge wird keine Rücklaufquote oder Vollerfassungsmarkierung abgeleitet.

Die Einladungsgrundmenge des Führungsteams entspricht der Summe der bestätigten eigenen Leitungsanteile aller unmittelbar unterstellten OEs in der Bezugswelle, auch bei mehreren Leitungen einer OE. Die Basis muss für alle nicht leeren OEs vollständig und eindeutig zugeordnet sein; Teilmengen und historische Rücklaufprozente ersetzen sie nicht. Aus dieser Grundmenge werden Rücklauf und Vollerfassungsmarkierung je Frage berechnet. Fehlende Leitungsanteile bleiben ausdrücklich als fehlend erkennbar.

Die Teilnahmeübersicht der direktunterstellten OEs und des Führungsteams bleibt unabhängig von «Ergebnisse direktunterstellter OEs anzeigen» sichtbar. Die Auswahl steuert ausschliesslich die Ergebnisvergleiche. Unter der Mindestfallzahl werden Teilnahmen und Quoten weiterhin als «n < Mindestfallzahl» geschützt; die bekannte Einladungszahl bleibt sichtbar. Ohne bekannte oder beobachtete Führungsteam-Basis wird keine leere zusätzliche Gruppe erzeugt.

## Nächste Schritte im Bericht (Version 0.1.23)

Unter «Berichtsgestaltung» → «Berichtstexte bearbeiten» steht das freie
Textfeld «Nächste Schritte» für Massnahmen, Zuständigkeiten und Termine bereit.
Der gespeicherte Inhalt gilt für die ausgewählte OE und Welle. Er erscheint am
Berichtsende vor den Berechnungshinweisen, mit einem Link im Inhaltsverzeichnis.
Vorschau, eigenständiger HTML-Export, Berichtspakete und Druck/PDF verwenden
denselben Abschnitt. Ohne Text wird er ausgeblendet. Keine Datenmigration nötig.


## Verständliche Methodik, Enthaltungen und PDF (Version 0.1.24)

Im Abschnitt Teilnahme und Rücklauf wird der Ausschluss der jeweils vorstehenden
Führungskräfte sichtbar erklärt, einschliesslich der Regel für unterstellte Einheiten.
«So lesen Sie die Ergebnisse» erklärt Mittelwerte, Zustimmung, Rücklauf, Vergleiche
und Unsicherheitsbereiche mit Alltagsbeispielen. Technische Formeln bleiben vertiefbar.

Enthaltungen sind ausschliesslich tatsächlich gespeicherte, nicht leere Antwortcodes
aus der Fragenverwaltung (z. B. «Keine Antwort»). Nicht vorhandene Fragezeilen und
leere Felder zählen nicht als Enthaltungen. Dadurch werden Personen ohne die nur an
Führungskräfte gestellte Frage nicht aus der Gesamtteilnahme heraus als Enthaltungen
ermittelt. Die bestehende Diagnosezahl `unanswered` bleibt intern kompatibel, wird
im Bericht aber nicht mehr als Enthaltungszahl verwendet. Nicht zuordenbare Antworten
werden weiterhin separat ausgewiesen.

PDF über Browserdruck: A4 mit Druckrändern, kleinere Schrift, einspaltige Details und
Seitenumbrüche zwischen Themen/Detailfragen. Vor dem Druck werden die für die Druckvorlage passenden Details
und die verständliche Methodik geöffnet; die kompakte GL-Fassung lässt wiederholte
Skalen-Detailcharts weg und behält Auswahlfragen bei; Diagramme werden in fester Druckgrösse als
Bilder ausgegeben. Nach dem Druck werden Aufklappzustände und Chartgrössen wiederhergestellt.
Der Druckknopf ist erst nach der Chartinitialisierung aktiv.


## Schlankere Berichte und Vergleiche (Version 0.1.25)

Die Standardvorlage heisst «Kompakt» und eignet sich auch für Bereiche und andere OEs.
Die Lesehinweise stehen am Anfang und erklären den Ausschluss der eigenen Leitung.

Bei einer einzigen obersten OE entfällt die zusätzliche Auswahl «Gesamtbefragung»;
alte Links bleiben nutzbar und zeigen den Namen dieser OE. Bestehende Berichtstexte
der früheren Gesamtansicht bleiben auch bei Auswahl der obersten OE erhalten. Die
oberste OE vergleicht sich nicht mit sich selbst; identische übergeordnete und
Gesamt-Vergleichspfade werden nur einmal angeboten. Bei mehreren obersten OEs bleibt
«Alle Organisationseinheiten» als gemeinsame Auswahl erforderlich.

Auswahlcharts ordnen Optionen nach Häufigkeit.
Auch bei direktunterstellten Einheiten werden eingeschaltete Vergleichsgruppen
als Referenzlinien angezeigt. Jeder OE-Wert wird weiterhin mit dem Ausschluss seiner
eigenen Leitung berechnet; übergeordnete Werte enthalten unterstellte Leitungen.


## Inhaltliche Gruppen innerhalb einer Themenübersicht

Optional kann eine Befragung in `projects.config.overview_groups` benannte Gruppen
für die Skalenübersichten hinterlegen, ohne die Berichtsabschnitte zu verändern.
Jeder Eintrag enthält `theme` (exakter Abschnittsname), `title` (Zwischenüberschrift)
und `questions` (Liste gemeinsamer Fragenkennungen). Innerhalb einer Gruppe bleibt
die eingestellte Fragenreihenfolge erhalten. Nicht zugeordnete Skalenfragen erscheinen
weiterhin in der normalen Themenübersicht. Unterschiedliche Skalen und die bestehende
Grenze von fünf Fragen je Übersicht bleiben getrennt; jede Skalenfrage erscheint genau
einmal. Ohne Konfiguration bleibt die bisherige Darstellung unverändert.

Die Gruppentitel erscheinen im Bericht und in den PNG-Titeln und Dateinamen.
Einzelberichte, HTML-Downloads und Berichtspakete verwenden dieselbe Gruppierung.
Die Einstellung ist derzeit eine Datenbankkonfiguration, kein neues Feld der Fragenpflege.

Bei Mehrfachauswahl müssen weiterhin alle vollständigen Antwortoptionen zeilenweise
im Feld «Optionen» hinterlegt sein. Kommas innerhalb einer Option gehören zum Wortlaut;
eine Liste aller Kommafragmente wäre keine gültige Optionsliste. Ausgeschlossene
Frageversionen bleiben mit ihren Originalantworten erhalten.

## Freitextanalyse · HR-Prüfung einer Welle

Je Amt und Welle unter **Textauswertung** einen Gesamtauftrag vorbereiten.
Vor dem ersten Download die Exporttexte auf Namen und indirekte Personenbezüge prüfen.
Beim Download wird die Fassung festgeschrieben. Das ZIP enthält die Anleitung für die
Auswertung, die Antworten in Paketen und das eigenständige Prüfprogramm.
Für jeden Auftrag einen eigenen KI-Chat mit Python und Dateiverarbeitung verwenden.
Der kopierbare Starttext steht beim Download. Die [Anleitung](FREITEXT_AUFTRAG.md)
und die [Sprachregeln](FREITEXT_SPRACHE.md) sind im ZIP enthalten.
Bei einem Chatwechsel mit dem Zwischenstand weiterarbeiten. Das Prüfprogramm
markiert Formulierungen und Zahlen zur Gegenprobe. Die Prüfung der Bedeutung,
der Belege und der Anonymität bleibt eine fachliche Aufgabe.
Nur das vollständige Ergebnis-ZIP importieren. Eine identische Rückgabe erhält die
manuellen Korrekturen. Eine abweichende Rückgabe erzeugt eine neue Auswertung zur Prüfung.

Unter **Textauswertung** die Welle wählen, den Auftrag des Amtes öffnen und nach
dem Import bei der gewünschten Auswertung **Prüfübersicht öffnen** wählen.

1. Markierte Originalantworten zuerst prüfen. «Antwort noch zu prüfen» bedeutet,
   dass eine Aussage auf diese Entscheidung wartet. Die Freigabe einer Antwort
   gilt für alle zugehörigen Aussagen. Eine eigene offene Pflichtprüfung einer
   Aussage bleibt bestehen. Unter «Durch HR ausgeschlossen» erscheinen nur
   ausdrückliche Entscheidungen von HR und deren Folgen. Antworten ohne eigene
   Aussage sind separat mit der Begründung der KI einsehbar.
2. Aussagen mit den Originalantworten vergleichen. Bei geändertem Wortlaut
   bestätigen, dass alle zugehörigen Antworten die Formulierung stützen.
   **Weiter zur Vorschau** zeigt die Folgen. Über **Zurück zum Bearbeiten**
   lässt sich der Entwurf anpassen. Erst **Änderung speichern** übernimmt ihn.
3. Ab 17 Aussagen für eine Frage oder ein Thema in einer Einheit die offenen
   Zusammenfassungen prüfen. Der Vergleich zeigt Änderungen seit dem Import
   oder der letzten Bestätigung für diese Einheit und Frage. Jeder Abschnitt
   fasst die darunter aufgeführten Aussagen zusammen. Personenzahlen zählen
   dieselbe Person pro Abschnitt nur einmal. Drei bis fünf Beispiele werden
   separat ausgewählt. Wenn Text, Zahlen und Beispiele weiterhin passen, kann
   der bestehende Text unverändert bestätigt werden.
4. **Freigabe prüfen** zeigt verfügbare und zurückgehaltene Einheiten.
   **Auswertung freigeben** aktiviert die Auswertung. Der bisherige Stand
   bleibt im Archiv. Änderungen an einer freigegebenen Auswertung wirken mit
   dem Speichern. Offene Zusammenfassungen halten nur betroffene Einheiten zurück.

Die Freigabe gilt für die Analysedaten. Die Anbindung an den Berichtsgenerator
folgt separat. Bereits exportierte Dateien bleiben unverändert.

Nach der Freigabe unter **Textauswertung → Berichtseinheit auswählen** die interne
Vorschau öffnen. Die [Berichtsdokumentation](BERICHTE.md) beschreibt die Ausgabe.
Die bisherigen Aufträge und Analysen bleiben in der Datenbank. Neue Berichte enthalten
weder ihre Inhalte noch Originalantworten oder ausgewählte Zitate. Wellen ohne neue
Auswertung brauchen zuerst einen neuen Gesamtauftrag.
