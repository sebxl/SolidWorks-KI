# SolidWorks-KI – Regeln für Claude

Design: docs/superpowers/specs/2026-09-26-solidworks-ki-design.md
Stand: Bestandsdateien Etappe 2 (fremde Baugruppen ändern, abgenommen an `lauf-30` der Prüfstation, Runde 1 und 2;
Kollegen-Datei auf SW 2026 offen) – Ergebnisse: docs/bestandsdateien/ergebnisse.md (davor Stufe C3a (Konstruktionsstil im
Schnellbau: Bohrungsfasen, Verrundung in Musterquellen, `austragung`, Instanzpunkte gemusterter Bohrungen):
docs/schnellbau-c3a/ergebnisse.md; Paket Konstruktionsstil: docs/konstruktionsstil/ergebnisse.md; davor Tempo-Optimierung nach
Bewertungsbogen BTP, Umbau 1–3, Score 4,9 → Mittel 7,54:
docs/laufzeit-audit/ergebnisse.md; Bemaßungsbezug: docs/bemassungsbezug/ergebnisse.md; Messstand und
`huellquader: auto`: docs/messstand/ergebnisse.md; Formschräge: docs/formschraege/ergebnisse.md). Nächste Schritte zur Wahl: Stufe 4c (Nut- und Kurvenverknüpfung), Paket
„Messarten“ (Fasen, Gewinde durch, Lagerachse), Paket Speicher.

## Umgebung
- Python immer über `.venv\Scripts\python.exe`, swki über `.venv\Scripts\python.exe -m swki …` (Ausgabe JSON).
  Längere Python-Schnipsel mit dem Write-Tool als Datei anlegen und `.venv\Scripts\python.exe <datei>` ausführen; nie
  `python - <<'EOF' … || python - <<'EOF'` oder andere Befehle, die auf stdin warten (hängen bis zum 2-min-Zeitlimit).
  Der PreToolUse-Hook `werkzeuge/stdin_sperre.py` (`.claude/settings.json`) lehnt solche Bash-Befehle ab.
- SolidWorks-Version und Pfade stehen in `config/rechner.yaml` (pro Rechner, nicht im Git). Nie ein Jahr oder einen Pfad fest in Code schreiben.
  Pfade für Auftragsskripte ebenfalls dort: `blender`, `dateien: {<name>: <pfad>}`.
- Einrichten eines Rechners: `powershell -ExecutionPolicy Bypass -File setup\einrichten.ps1`.
- Werkzeuge (SolidWorks-Neustart, Live-Tests auf frischem SolidWorks, Teil-Diagnose, STL-Hüllquader, Kaufteil-Vorprüfung):
  `werkzeuge/` (Übersicht in `werkzeuge/__init__.py`, Aufruf `-m werkzeuge.<name>`). Ein Hilfsskript, das wiederkommt,
  dorthin übernehmen; Scratch ist Wegwerf. `*.py` in `auftraege/` ist versioniert, der Rest dort bleibt Arbeitsstand.

## SolidWorks
- Gebaut wird nur über `swki` bzw. Spikes/Skripte dieses Repos. Das MCP `solidworks-mcp` dient nur zum Ansehen (Feature-Baum, Masseeigenschaften).
- Vor jedem neuen SolidWorks-API-Aufruf im Code: `swki api methode <Interface.Member>` bzw. `swki api enum <Name>` nachschlagen. Nicht raten. Parameteranzahl und Enum-Werte aus dem Index sind verbindlich.
- Die API rechnet in Metern und Radiant. Spezifikationen und Ausgaben an den Nutzer in mm und Grad.
- Die Oberfläche ist deutsch: keine englischen Feature-/Ebenennamen verwenden; Ebenen über Position im Feature-Baum finden.
- Nur Dokumente anfassen, die selbst angelegt oder über `swki bestand aufnehmen` als Arbeitskopie aufgenommen wurden. Nur im Arbeitsordner speichern (`arbeitsordner` aus `config/rechner.yaml`). Nie in Kundenordner oder Bibliotheks-Originale schreiben.
- Normteile: `swki normteil` kopiert selbst gebaute und geprüfte Teile in die `normteilbibliothek` (config/rechner.yaml) – sonst nichts dorthin schreiben.
- Compiler-Code nur mit API-Aufrufen, die in SW 2025 verfügbar sind (`swki api pruefe-code`).

## Konstruieren (Stufe 2)
- Spezifikation eines Teils: YAML nach `schema/teil.schema.json` im Auftragsordner (`auftraege/<auftrag>/`).
- `swki validieren <spec>` → `swki freigeben <spec>` (nur nach ausdrücklichem OK des Nutzers) → `swki bauen <spec>`.
- Anforderungsmaße als `parameter` führen; `validieren` meldet feste Zahlen in Features als `hinweise` (die Freigabe
  schützt sie nicht). `freigeben` legt `<spec>.freigegeben.yaml` ab – diese Kopie nie ändern.
- Bemaßungsbezug: Lagen mit `bezug` (`mitte`, `-rand`/`+rand`, `{flaeche: <anker>}`, `ursprung`) an `rechteck`,
  `kreis`, `langloch`, `bohrung`, `normbohrung`; Regeln und Bemaßungsstil im Skill `konstruieren`. Der Bezug ist Bauweg (nicht in der Freigabe-Prüfsumme).
  SolidWorks bekommt Maße als Zahlen, keine Gleichungen und keine globalen Variablen; `gleichungen: true` (Top-Level, oder
  `config/standard.yaml`) nur auf Wunsch des Nutzers. Neue Handler bemaßen über `Kontext.mass` (Maßprotokoll für
  `swki aenderungen`).
- Nach der Freigabe nur noch den Bauweg ändern (Features, Anker, Reihenfolge, Skripte); Parameter, Material, Eigenschaften und
  `pruefung` sind tabu (`swki bauen` verweigert sonst mit FREIGABE_VERALTET).
- Was das Format nicht kann: `typ: skript` mit `luecke:` (Notausgang), nie still weglassen.
- Normbohrungen (`typ: normbohrung`) nur in Größen aus `swki/wissen/bohrungsnormen.yaml`; die Tabelle nur um Größen
  erweitern, die live gemessen sind (Muster: Spike S10, `spikes/s10_f3_normmasse.py`).
- Kompakter Feature-Baum: Modellierregeln im Skill `konstruieren`; `validieren` meldet Zusammenfassbares als
  `hinweise` mit `art: zusammenfassen`.
- Live-Tests einzeln mit Zeitlimit: `.venv\Scripts\python.exe tests\live_einzeln.py <datei> …`.

## Normteile (Stufe 3a)
- Genormte Teile immer über `swki normteil hole` (Skill `normteile`), nie als STEP-Download oder freihändig konstruiert. Herstellerdaten nur für nicht genormte Kaufteile.
- Normtabellen (`swki/wissen/normteile/`) nur mit Abgleich erweitern: ≥ 2 unabhängige recherchierte Quellen je Wert; Widersprüche sperren und den Nutzer fragen.
- Bauvorlagen nur mit neuem Prüfer-Urteil (`swki normteil muster` → Prüfer → `swki normteil urteil`).

## Kaufteile (Stufe 3c)
- Nicht genormte Kaufteile über den Skill `kaufteile`: nur STEP, die Datei des Nutzers nur lesen (swki kopiert sie
  unverändert in den Quellordner der `kaufteilbibliothek`); keine Konten bei Herstellerportalen, keine Anmeldung.
  Downloads von Herstellerdateien nur öffentliche Direktlinks ohne Konto und nur mit ausdrücklichem OK des Nutzers je Datei
  (Name, Quelle, Größe nennen).
- Katalogeintrag `swki/wissen/kaufteile/<hersteller>/<bestellnummer>.yaml` (`art: kaufteil`): Kennmaße mit Beleg
  (Herstellerquelle oder Nutzer allein, Händler nur mit ≥ 2 Domains; Werte aus der STEP sind nie Kennmaße);
  `swki validieren` → Nutzer-OK → `swki freigeben` → `swki kaufteil muster` → Prüfer → `swki kaufteil urteil` →
  `swki kaufteil hole`.
- In die `kaufteilbibliothek` schreibt nur `swki kaufteil` (Quellordner nur Kopien, Cache je SW-Jahr). Importierte Geometrie
  nie reparieren, vereinfachen oder verschieben.
- Baugruppen: `quelle: {kaufteil: "<Hersteller> <Bestellnummer>"}`, Referenzen nur `EINBAU_*` und Gewindepositionen; die
  Baugruppen-Freigabe schützt den Eintrag mit (`FREIGABE_VERALTET` nennt das Kaufteil).
- Regressions-Suite enthält den Motorhalter mit Nanotec GPLE60-2S-32 (`tests/referenz/motorhalter/`). Die
  Herstellerdatei liegt nur im Quellordner der `kaufteilbibliothek`; fehlt sie, meldet die Regression
  `KAUFTEIL_QUELLE_FEHLT` mit der Download-URL (Nutzer fragen, dann `swki kaufteil untersuchen`). Speicher: Motorhalter
  Spitzen ~9,1–9,3 GB; Live-Läufe mit Kaufteilen wie Baugruppen je Test auf frischem SolidWorks.

## Baugruppen (Stufe 3b)
- Baugruppen über den Skill `baugruppe`: Baugruppen-Spec nach `schema/baugruppe.schema.json` und Teil-Specs im selben
  Auftragsordner; **eine** Freigabe (`swki freigeben <baugruppe.yaml>`) für alles. Verknüpfungen sind Bauweg.
- `swki bauen` übernimmt unveränderte Eigenteile aus einem früheren Lauf desselben Auftrags (Schlüssel und Datei-SHA-256,
  `swki/baugruppe/wiederverwendung.py`) und baut geänderte zuerst; `--alles-neu` baut alle, Schalter `wiederverwenden`
  in `config/standard.yaml`. `swki pruefen` misst trotzdem jedes Teil gegen die freigegebene Kopie.
- Normteile kommen über `swki normteil hole` und werden in den Lauf-Ordner kopiert; die Baugruppe verweist nie auf die
  Bibliothek.
- Die Spec ist die Quelle: `MANUELL_GEAENDERT` heißt, jemand hat gebaute Dateien geändert → `swki aenderungen`, Nutzer
  fragen: übernehmen → Spec ändern, validieren, Nutzer-OK, `swki freigeben`, dann `swki bauen --uebernommen` (nur mit
  Freigabe, die neuer als der Lauf ist); verwerfen → `swki bauen --verwerfen` nur auf ausdrückliche Anweisung. Gilt auch
  für Einzelteile.
- Regressions-Suite enthält das Stehlager (`tests/referenz/stehlager/`).

## Bewegungen (Stufe 4a)
- Bewegliche Komponenten: Grenzverknüpfung (`grenze_abstand`/`grenze_winkel`, bewegt wird Seite `a`, `min`/`max` als
  Parameter), `freiheitsgrade: 1`, eine Bewegung je Grenze; Scharnier mit Anlage. Regeln im Skill `baugruppe` (§6).
- `swki pruefen` prüft die Bewegungen mit; `SPEICHER_KNAPP` mit `frisch: false` → SolidWorks selbst neu starten und erneut prüfen, mit `frisch: true` (Prüfung begann auf frischem SolidWorks) → nicht neu starten, Nutzer nach `speicher_grenze_mb` fragen.
- Vor jedem Live-Lauf mit Bewegungen SolidWorks frisch starten (Spitzen: Stehlager 10,8 GB, Schlitten 9,9–10,2 GB, Prüfstation AP 6.8 mit zwei Bewegungen 14,3 GB; die Abfrage vor jedem Lauf sieht nur das Dauerniveau). Grenze: `speicher_grenze_mb` in `config/standard.yaml`.
- Standardweg mit Bewegungen: `swki durchlauf <spec> --neustart` (startet SolidWorks vor Bauen und vor Prüfen frisch).
- Regressions-Suite enthält den Linearschlitten (`tests/referenz/schlitten/`).

## Verzahnung und Kopplungen (Stufe 4b)
- Zahnräder und Zahnstangen nur als `typ: verzahnung` (Evolvente, Bezugsprofil DIN 867, Modul DIN 780 Reihe 1,
  `zahndickenabmass` < 0); Regeln im Skill `konstruieren`. Die Modultabelle (`swki/wissen/module_din780.yaml`) nur mit
  Abgleich (≥ 2 Quellen) erweitern.
- Kopplungen `zahnrad`/`zahnstange` über den Skill `baugruppe` §7: Seite a `gekoppelt`, Kopplungen zuletzt, Endlagen der
  gekoppelten Wellen mit `pi`, Drehsinn aus der Geometrie.
- Regressions-Suite enthält den Zahnstangentrieb und seine Teile (`tests/referenz/zahnstangentrieb/`); Live-Läufe mit
  Kopplungen wie Bewegungen je Test auf frischem SolidWorks. Speicher: Zahnstangentrieb Spitzen ~9,8–10,3 GB (über
  `speicher_grenze_mb` (damals 10000), ohne `SPEICHER_KNAPP`, weil die Abfrage nur das Dauerniveau sieht).

## Formschräge (Paket Formschräge)
- Schräge Wände nur als `formschraege` im `ende` von `extrusion`/`schnitt` (Regeln im Skill `konstruieren`): Winkel als
  Parameter, Richtung `kleiner`/`groesser` aus Sicht der Skizze. `swki pruefen` misst sie gegen die freigegebene Kopie.
- Ein eigenes Feature für Formschrägen an beliebigen Flächen (`InsertMultiFaceDraft`) gibt es nicht; erst bei Bedarf über
  den Skill `compiler-erweitern`.
- Regressions-Suite enthält die Zentrieraufnahme (`tests/referenz/zentrieraufnahme/`).

## Bestandsdateien (fremde Dateien ändern)
- Fremde Teile und Baugruppen (Datei eines Kollegen, nicht von swki) nur über den Skill `aendern`: `swki bestand aufnehmen` → Punkte
  zuordnen → Spec `art: aenderung` → `swki validieren` → Nutzer-OK → `swki durchlauf --freigeben` (Baugruppen mit `--neustart`) →
  Prüfer → `swki bestand ausgabe`. Baugruppen (Etappe 2): Teil-Punkte mit `in_datei`, Punkte `komponente_*`/`verknuepfung_*`, neue
  Teile über Teil-Specs im Auftrag (eine Freigabe); geprüft werden Komponenten, Verknüpfungen, Lage, Bestimmtheit, Kollision, Dateien
  (SHA-256), Pfade und die Bewegungen gegen den Bestand.
- Das Original nur lesen, nie in SolidWorks öffnen. Ausgabe im Arbeitsordner unter dem Originalnamen; zurück kopiert der Nutzer.
- Nichts aufräumen: Punkte nennt der Nutzer, alles andere bleibt, wie der Kollege es gebaut hat.
- Eigene swki-Datei, von Hand weiterbearbeitet und vom Nutzer als Stand erklärt: `swki bestand aufnehmen` in einen **neuen** Auftrag
  (der Lauf-Ordner ist dann das Original); was von Hand geändert wurde, zeigt `swki bestand abgleich <auftrag> --spec <alte Spec>`.
- Vor der Freigabe-Vorlage neue Teile und ihren Einbau ins Konstruktionsreview geben (Montierbarkeit, Schlüsselzugang,
  Druckrichtung, frei zu haltende Felder): Die Prüfung findet nur, was die Spec verlangt.
- Regressions-Suite enthält den Lagerdeckel und die Hubeinheit (`tests/referenz/bestand/`, Muster als SolidWorks-Dateien im Git).
  Die Muster gelten nur für ihr SW-Jahr; jedes andere Jahr erzeugt sie mit `-m werkzeuge.bestand_muster` im Arbeitsordner, nicht im Git.
- Firmenrechner: SW 2026, Vollversion; Dateien von dort kann Rechner A (SW 2025, Student) nicht bearbeiten. Dort noch nicht in
  Betrieb, Ablauf: `docs/bestandsdateien/inbetriebnahme-firmenrechner.md`.

## Konstruktionsstil (Paket Konstruktionsstil)
- Feature-Baum wie vom Konstrukteur nach dem Standard des Nutzers (Bohrungsfasen, Fräserradius, Spiegeln, Muster,
  `austragung`): Modellierregeln 3, 4, 6, 8 im Skill `konstruieren`; `validieren` meldet Abweichungen als `hinweise`
  (`zusammenfassen`, `fertigung`), in Bestandsdateien nur `zusammenfassen`.
- `swki pruefen` prüft Muster und Kantenmaße gegen die freigegebene Kopie (`muster`, `kanten`), Bohrbilder nach Wirkung
  (`bohrbild`): eine Lochreihe darf beim Nachbessern zwischen `positionen` und Muster wechseln.
- Regressions-Suite enthält die Spannplatte (`tests/referenz/stil/`); Ergebnisse: `docs/konstruktionsstil/ergebnisse.md`.

## Zeichnungsableitung (Stufe Z1, in Arbeit)
- Design `docs/superpowers/specs/2026-11-16-zeichnungsableitung-design.md`, Recherche (Normregeln mit Belegstärke)
  `docs/zeichnungsableitung/recherche.md`, Stand `docs/zeichnungsableitung/ergebnisse.md`.
- Toleranzen, Passungen, Rauheit, Form/Lage folgen aus der Funktion: `funktion` am Feature (Tabelle
  `swki/wissen/funktionen.yaml`, nur mit Quelle und Beleg erweitern, C-Werte vom Nutzer bestätigen lassen), dazu
  `verfahren`, `bezuege`, `toleranzen`, `behandlung`, `halbzeug`. Anforderungen: die Prüfsumme schützt sie nach Wirkung
  (ohne Feature-IDs); ISO 8015, Hülle Ⓔ nur an Passmaßen, Allgemeintoleranz ISO 2768-1 Klasse m, geschrieben „ISO 2768-m“ ohne Jahr (Nutzer 16. und 28.11.2026).
- Zeichnungen für die Fertigung nur auf der SolidWorks-Vollversion (Firmenrechner); Rechner A (Student) nur Entwicklung.
- Nach der Zeichnung: `swki zeichnung pruefen` (oder `durchlauf --zeichnung`), dann Agent `zeichnungspruefer` (Pflicht, Urteil an `sha256_slddrw` gebunden), Skill `konstruieren`.
- Lesbarkeit: Z-LES-2 ist hart (Überdeckung, Kreuzung von Maß- und Hinweislinien, Linie auf der Schnittlinie, vermeidbare
  Hilfslinie durch Körper/Schraffur), Z-LES-1 bleibt Hinweis. Bekannte Hinweise stehen in `swki/wissen/zeichnung_ausnahmen.yaml`.
- Nachlauf ohne SolidWorks: `-m werkzeuge.zeichnung_nachlauf` (Exit 1, wenn ein Regressionsblatt schlechter ist); Baseline nur
  mit `--baseline-erneuern` im selben Commit wie die Codeänderung, mit Grund. Live-Suite der Zeichnung:
  `-m werkzeuge.live_frisch … --grenze-mb 4000`.

## Schnellbau und Simulation (Stufe C1)
- Zweites Backend der Spec ohne SolidWorks (Entscheidung `docs/entscheidungen/2026-10-25-schnelle-konstruktionsschleife.md`,
  Spec `docs/superpowers/specs/2026-10-25-schnellbau-c1-design.md`): `swki schnellbau teil <spec> [--setze N=w] [--stl]`,
  `swki schnellbau mjcf <baugruppe> <sim.yaml> <aus.xml>` (Extra `schnellbau`: build123d, mujoco, optuna – Versionen fest).
- Für Simulationen Geometrie nie aus Specs abschreiben, sondern über `swki.schnellbau` (Lage/Gelenke aus der
  Baugruppen-Spec, konvexe Zerlegung, Trägheit aus der B-Rep). Was der Schnellbau nicht kann (skript, Drehungen im
  Lagelöser, Kopplungen), meldet er (`SCHNELLBAU_NICHT_UNTERSTUETZT` bzw. `meldungen`) – nie still weglassen.
- Seit C3a baut der Schnellbau auch `fase` an Bohrungen, `verrundung`/`fase` in Quellen von Muster und Spiegeln
  (als Differenzkörper) und `austragung`; Instanzpunkte gemusterter Bohrungen und der Drehsinn des Kreismusters
  (`BEZUGSACHSE` in `swki/spec/instanzen.py`) wie im Compiler. Specs mit `optimierung` dürfen Eckradien als `verrundung` führen.
- SolidWorks bleibt der verbindliche Bau. Gleichheit beider Backends: `tests/schnellbau` (ohne SolidWorks, gegen
  `sw_referenz.json`) und live `-m werkzeuge.schnellbau_abgleich` nach Änderungen am Compiler oder am Schnellbau.

## Optimierung (Stufe C2)
- Autonome Optimierung einer Spec über den Skill `optimieren`: Block `optimierung` (`schema/optimierung.schema.json`,
  Spec `docs/superpowers/specs/2026-10-25-optimierung-c2-design.md`), `swki optimiere <spec>` im Hintergrund, Claude
  liest am Ende nur `plateau.md` (Grund ZIEL | PLATEAU | BUDGET | FEHLER). Bewertung während eines Laufs eingefroren.
- Freigaberegel (Nutzer 25.10. und 30.10.2026): Die Freigabe des Auftrags gibt den Raum frei (Stellschrauben mit Rahmen,
  Ziel, Szenarien, Nebenbedingungen); darin läuft die Schleife ohne Rückfrage. Formänderungen nur aus
  `erlaubte_formaenderungen`, sonst Rückfrage. Der SolidWorks-Bau eines Ergebnisses läuft nie automatisch:
  `swki optimiere <spec> --uebernehmen` schreibt die Werte und die Freigabe-Vorlage, gebaut wird erst nach
  ausdrücklichem OK des Nutzers (dann `swki freigeben <spec> --im-raum`). Prüfer bleibt Pflicht, Bericht an den Nutzer.

## Prüfen und Nachbessern (Stufe 2)
- Ablauf komplett im Skill `konstruieren`: `swki bauen` → `swki pruefen <spec>` → Prüfer-Agent `pruefer` (nur Eingabe,
  freigegebene Spezifikation, Prüfbericht, Screenshots) → Urteil unverändert (nur das JSON-Objekt, ohne Code-Fences) nach
  `protokolle/<spec>.lauf-<n>.pruefer.json` → `swki status <spec>` → nachbessern oder `swki bericht <spec>`.
- `swki pruefen` prüft Normbohrungen gegen die freigegebene Kopie (Größen sind Text, die Prüfsumme schützt sie nicht).
- Wiederholt sich eine Lücke oder ein Handlerfehler: Skill `compiler-erweitern` (Test zuerst, Regressions-Suite).
- Regressions-Suite: `.venv\Scripts\python.exe tests\live_einzeln.py tests\referenz` (SolidWorks geöffnet).
- Schneller Weg: `swki durchlauf <spec> [--freigeben]` (validieren → freigeben → bauen → prüfen → status, kompakt;
  `--freigeben` nur nach Nutzer-OK). `swki pruefen` schreibt dazu `steckbrief.txt` (Zylinder, Hüllquader, Schwerpunkt
  aus STL) für Lage- und Vorzeichenkontrolle.

## Messstand
- KPI-Messung der KI-Konstruktion: `-m werkzeuge.messstand` (Spec `docs/superpowers/specs/2026-10-09-messstand-design.md`,
  Ergebnisse `docs/messstand/ergebnisse.md`, Daten unter `<arbeitsordner>/MESSSTAND/`). Läufe je Aufgabe in eigenem
  Worktree ohne `docs/`/Referenzen; Freigabe ohne Rückfrage **nur** in Messstand-Aufträgen `MESS-*` (Nutzer 09.10.2026).
- Bewertungsbogen BTP (Tempo und Präzision): `docs/superpowers/specs/2026-10-23-bewertungsbogen-design.md`, Ablauf
  `docs/laufzeit-audit/goal-auftrag.md`; Score `-m werkzeuge.messstand btp <n>`, Entscheidung über einen Umbau nach dem
  Mittel aus zwei Durchgängen (`btp-mittel`).

## Git
- Kein `git push` ohne Rückfrage.
- Erzeugte SolidWorks-Dateien kommen nicht ins Git (Ausnahmen: Test-STEP
  `tests/referenz/motorhalter/muster/gm42-10.step`, interne Testdatei; Musterdateien `tests/referenz/bestand/muster/`).
  Herstellerdateien (STEP, Datenblätter) nie ins Git.

## Tests
- `.venv\Scripts\python.exe -m pytest` (ohne SolidWorks), `… -m sw` (mit geöffnetem SolidWorks).
