# Zeichnungsableitung – wohin die Zeit geht und woher die Fehler kommen (Analyse 05.12.2026)

Anlass: Frage des Nutzers (05.12.2026): „Du brauchst sehr lange, um Zeichnungen in SolidWorks zu erstellen. Woran liegt
das?“ Die Analyse ist reine Lektüre, ohne SolidWorks. Alle Uhrzeiten in MEZ. Die Sitzungsprotokolle (JSONL) speichern
UTC, sie sind hier um +1 h umgerechnet.

## Kurzfassung

SolidWorks ist nicht der Engpass. Eine Zeichnung braucht 31–46 s plus ~15 s Neustart. In der Runde vom 05.12. (2 h)
liefen die beiden Zielblätter zusammen etwa 4 min in SolidWorks. Die Zeit geht in die Nachbesserungsschleife:
Prüfer-Agent findet → Code-Agent schreibt eine neue Platzierungsregel → Regressionsläufe → neu zeichnen → Prüfer.

| Top-3-Zeitfresser | Beleg |
|---|---|
| 1. Regressionsnachweis nur live | 04./05.12.: 194 von 489 min Agentenzeit in Werkzeugen, davon 108 min Warten auf Live-Läufe; Live-Suite 19 Tests 20–31 min je Lauf, mindestens 4 Läufe; volle pytest-Suite 68 Läufe seit 27.11., Median 137 s |
| 2. Code-Nachbesserung durch Agenten (Modellarbeit, Kontextaufbau, Verdichtungen) | 168 von 489 min; der Agent vom 05.12. wurde in 110 min dreimal verdichtet |
| 3. Leerlauf und Warten | 128 von 489 min: Hintergrundläufe, SolidWorks-Sperren (~30 min), Rückfragen über den Organizer, Prüfer 4–6 min je Lauf |

| Top-3-Fehlerquellen | Beleg |
|---|---|
| 1. Platzierung als Kette lokaler Heuristiken: Jede Regel wird an einem Blatt abgestimmt und verschlechtert ein anderes. | 18 Commits zur Lage, davon 7 belegte Korrekturen einer kurz vorher eingeführten Regel, alle am 04./05.12. |
| 2. Die maschinelle Prüfung sieht keine Linienkreuzungen, dem Rückleser fehlen Hinweislinien, Zahlenlagen, Kanten und Schnittlinie. Z-LES-1 ist nur ein Hinweis, deshalb „bestanden“ trotz Befunden. | Kamerahalter 05.12.: Maschine 0 Befunde, Prüfer 1 Mangel und 5 Hinweise am selben Blatt |
| 3. Ohne Abbruchkriterium treiben die Hinweise des Prüfers die Runden. | 05.12.: von 9 Code-Commits 1 aus dem Mangel, 6 aus Hinweisen, 2 aus Regressionen dieser Korrekturen; 35 von 55 Prüfer-Hinweisen ohne Regel-ID, viele wiederkehrend |

| Top-3-Vorschläge | geschätzter Effekt |
|---|---|
| 1. Prüfer-Befunde maschinell prüfen (Rückleser erweitern, Kreuzungen prüfen) und harte Z-LES-1-Befunde zum Mangel machen | Befunde in 5 s statt 6 min Prüfer plus neue Runde; Prüfer nur noch einmal je Teil |
| 2. Regressionsblätter offline: Platzierung auf gespeicherten SolidWorks-Fakten der Referenzblätter, Score je Blatt | Regressionen in ~1 min statt 31 min; Live-Suite einmal je Runde |
| 3. Abbruchkriterium: bestanden = keine Mängel; bekannte Hinweise in einer Ausnahmeliste, der Nutzer entscheidet über den Rest | wiederkehrende Hinweise ohne Regel-ID (35 von 55) entfallen; die Säule wäre am 05.12. nach dem ersten Prüfer-Lauf fertig gewesen |

## Datenbasis

- Sitzung `zeichnung-pruefstation` (JSONL, 72 MB, seit 16.11.) mit 88 Subagenten. Auswertung per Skript: Werkzeugzeit =
  offener Tool-Aufruf; Leerlauf = Lücke > 90 s ohne offenen Aufruf (Hintergrundlauf, Nachricht, Rückfrage);
  Modellarbeit = Rest. Ausgenommen ist der Agent „Implement Stufe 4 Task 5“ (27.11., 556 min, davon 461 min Leerlauf).
- Git: 98 Commits an `swki/zeichnung` oder `tests/zeichnung` (main bis eeb7ec8 und Branch
  `claude/zeichnung-baugruppenteile` bis e230dd3). Zeilenangaben zum Code gelten für den Branch-Stand e230dd3.
- Die 13 `*.zeichnung.json` im Arbeitsordner tragen kein `dauer_s` (das steht nur in der Ausgabe von `swki zeichnen`).
  Häufigste `meldungen`: `LAUF_NICHT_BESTANDEN` 11, `LESBARKEIT` 7, `MASS_ENTFAELLT` 6, `ANSICHT_DICHT` 3,
  `EINZELHEIT*` 6.
- Urteile der 7 Läufe des `zeichnungspruefer` (28.11. Spannplatte Z und Buchse Z; 29.11. und 05.12. Kamerasäule und
  Kamerahalter) aus den Agentenprotokollen. Maschinelle Prüfberichte zum selben Blatt aus dem Scratchpad der Sitzung
  (`l6_*`: Neuzeichnung 05.12. 15:05, `l6c_*`: 16:04). Die Dateien in `auftraege/…/protokolle/` werden bei jedem Lauf
  überschrieben: Der Prüfbericht des Halters dort (16:05) gehört nicht zum Urteil dort (SHA 3f9813c3…, Blatt 15:05).
- Live-Suite: `live_suite.jsonl` (05.12.), `baseline_live.jsonl` und `nach_live.jsonl` (04.12.) im Scratchpad.

## 1. Zeitaufteilung

### Maschine

| Schritt | Dauer | Beleg |
|---|---|---|
| `swki zeichnen` je Teil | 31–46 s | `l6_*_zeichnen.json` 31,0/32,3 s; `l6c_*` 46,2/37,4 s |
| SolidWorks-Neustart | ~15 s (Start) + ~3 s (Beenden) | `live_suite.jsonl`, Feld `neustart` |
| `swki zeichnung pruefen` | ~5 s | Brief der Sitzung, Prüfberichte |
| Vorschau beider Kamerateile (Agent, Kopie) | 76–85 s | Protokoll 05.12. 16:19, 16:25, 17:04 |
| `pytest tests/zeichnung` (849 Tests) | 16–24 s | 05.12. 15:43–16:24, nach fast jeder Änderung |
| volle pytest-Suite (4700 Tests) | Median 137 s, bis 180 s | 68 Läufe seit 27.11., ~100 min im Vordergrund |
| Live-Suite Zeichnung (18–19 Tests, je frisches SolidWorks) | 20–31 min | 05.12.: 25,5 + 4,9 min Neustarts (`live_suite.jsonl`); 04.12.: 16,3 + 4,2 und 20,1 + 4,1 min |
| `zeichnungspruefer` je Teil | 4–6 min, zwei Teile parallel | 29.11.: 4,1/5,1 min; 05.12.: 5,8/5,8/5,7 min |

### Typische Nachbesserungsrunde (05.12.2026, Kamerahalter und Kamerasäule, lauf-6)

| Zeit (MEZ) | Schritt | Dauer | Art |
|---|---|---|---|
| 14:58–15:04 | Werkstoff-Rückfrage 7075 hin und zurück, Freigabe | 6 min | Schleife (Nutzer über Organizer) |
| 15:05–15:07 | beide Blätter neu zeichnen und prüfen | ~2 min | **Maschine** |
| 15:07–15:13 | 2 × `zeichnungspruefer` parallel: Säule bestanden, Halter nicht (Z-ANS-1) | 6 min | Schleife (Agent) |
| 15:15–15:35 | Code-Agent: Urteile, Code und Spec lesen, erste Regel (3100235); Kontext nach 18 min verdichtet | 20 min | Schleife (Modell) |
| 15:35–15:37 | Hook sperrt den Worktree, Hauptsitzung gibt ihn frei | 2 min | Reibung |
| 15:37–15:58 | 6 Commits mit Unit-Tests (edc2092 … 16a5ae5), Rückfrage 1,50 | 21 min | Schleife (Modell) |
| 15:49–16:02 | SolidWorks belegt: 43 lauf-6-Dokumente, der Nutzer schließt sie | 13 min (überlappt) | Reibung |
| 15:59–16:02 | volle pytest-Suite, Übergabe „nicht live geprüft“ | 3 min | Maschine |
| 16:03–16:06 | Hauptsitzung zeichnet neu, Sichtprüfung: Schnitt A-A des Halters regressiert (7 Lesbarkeitsbefunde) | 3 min | Maschine + Sicht |
| 16:07–16:13 | `zeichnungspruefer` Säule: bestanden | 6 min | Schleife (Agent) |
| 16:08–16:27 | Agent bessert Schnitt A-A nach, 2 Vorschauen (85 s, 82 s), Commit 23f0e45 | 19 min | Schleife + Maschine |
| 16:27–16:58 | Live-Suite: 15/19 grün, 4 rot (LochbildZ ×2, UrsprungZ, Spannplatte Z) | **31 min** | **Maschine** |
| 16:40–17:01 | Diagnose der Regressionen, Commit e230dd3 | 21 min (überlappt) | Schleife (Modell) |
| 17:01–17:05 | Spannplatte Z einzeln (grün), volle pytest-Suite (151 s), Vorschau 76 s | 4 min | Maschine |

Ergebnis nach 2 h: Die Säule hat bestanden. Beim Halter war um 17:05 nur die Vorschau auf einer Kopie ohne Befund;
lauf-6 war noch nicht neu gezeichnet und nicht vom Prüfer bestätigt. Der Halter ist seit dem 29.11. nicht bestanden.

**Aufteilung der Runde:** SolidWorks ~42 min (davon 31 min Live-Suite, ~4 min für die beiden Zielblätter), Prüfer
12 min, Modellarbeit ~60 min, Reibung ~15 min. Die meisten Schritte laufen nacheinander, weil es nur eine
SolidWorks-Instanz gibt und jede Regel live belegt werden muss.

### Summe 04./05.12. (alle Agenten der Zeichnungs-Sitzung)

489 min Agentenzeit: Werkzeuge 194 min (40 %, davon 108 min `until …; sleep`-Warteschleifen auf Live-Läufe), Leerlauf
128 min (26 %), Modellarbeit 168 min (34 %). Die Hauptsitzung arbeitete am 04.12. von 14:07 bis 20:00 MEZ (vier
Agenten nacheinander: „Paket A“ 128 min, „Kamerahalter Restmängel“ 98 min, „Aufgabe B“ 67 min, „Säule: Maße an eigene
Ansicht“ 57 min) und am 05.12. von 14:58 bis mindestens 17:05. Die Kamerablätter selbst (Neuzeichnungen und Vorschauen)
brauchten in diesen gut 8 h geschätzt 10–15 Zeichenläufe, zusammen unter 15 min SolidWorks.

Seit dem 28.11. kamen 1196 min Agentenzeit zusammen: Werkzeuge 34 %, Leerlauf 24 %, Modellarbeit 43 %.

### Reibungsverluste

- **SolidWorks-Sperren und Worktree-Konflikte**, zusammen ~30 min an zwei Tagen:
  - 04.12. 14:07–14:10: STEP-Export des Organizers
  - 04.12. ~17:55–18:08: Agent B konnte nicht in den Worktree schreiben
  - 05.12. 15:35: Hook
  - 05.12. 15:49–16:02: 43 fremde Dokumente offen
- **Kontextverdichtungen:** Der Agent vom 05.12. wurde dreimal verdichtet (15:33, 15:59, 16:36), die Hauptsitzung
  viermal seit dem 27.11. Jedes Mal muss der Agent Code und Lage neu lesen. Gelesen wird `zeichnen.py` mit 2385 Zeilen
  (28.11.: 1657) und `anforderungen_setzen.py` mit 1891 Zeilen.
- **Weiterleitung:** Entscheidungen laufen über drei Stationen: Nutzer → Organizer → Hauptsitzung → Agent (am 05.12.
  Langloch-Marken, 1,50, SolidWorks frei).

## 2. Fehlerarten, Häufigkeit, Ursache

### Commits je Befundart (98 Commits, 17.11.–05.12.)

| Befundart | Commits | Code-Zeilen ± | davon Korrektur einer früheren Regel |
|---|---|---|---|
| Lage/Layout (Maße, Hilfslinien, Hinweise, Seiten, Format/Maßstab) | 18 | 2075 | **7** |
| Angaben, Toleranzen, Rauheit (Stufe 3/4) | 17 | 4815 | 0 (dafür 5 Live-Runden A–E an Task 5) |
| Infrastruktur, Teillauf, Doku | 16 | 549 | 0 |
| Prüfung, Rückleser (Z1.4) | 13 | 2113 | 0 (eine Rückleser-Korrektur in 23f0e45) |
| Schriftfeld, Format, Sammelangaben | 12 | 1989 | 0 |
| Ansichten, Schnitt, Einzelheit, Mittellinien | 11 | 1691 | 0 |
| Maßplan, Bezug | 11 | 1668 | 2 (df0a971, 8fc443e: Seitenwechsel, Umhängen) |

Am 04./05.12. betrafen 12 von 24 Code-Commits die Lage, darunter alle 7 Lage-Korrekturen. Als Korrektur zählt nur, was
der Commit-Text als Folge eines früheren Stands belegt; neue Regeln auf Wunsch des Nutzers (0cd01eb, 2364d11) zählen
nicht. Belegte Ketten:

- **Format und Maßstab** 9fe5492 → eeab4d9 → 1bb9b49 → 604ef01, vier Commits in 65 min:
  - „Größe aus den Kanten“: Bei UrsprungZ liegt die oberste Maßreihe außerhalb des Rahmens.
  - Danach: Die Spannplatte rückt zu eng, die Stiftangabe liegt auf Maßlinien.
  - Danach: LochbildZ kommt auf A4 statt A3, die Bohrungsangabe liegt auf Maßlinien.
- **Seitenwechsel und Umhängen** fbbde8d → df0a971 („Seitenwechsel stabil“) → 8fc443e („Umhängen nur im Schnitt“) →
  150501e (Schraffur geht dem Seitenwechsel vor).
- **Schnitt A-A des Halters** 150501e/16a5ae5/092c5ba → 23f0e45: Nach dem Neuzeichnen um 16:04 überlagern die Zahl
  der 1,50 und die Hilfslinien der 2,50 die Beschriftung „SCHNITT A-A“, und das „A“ steht auf einer Hilfslinie.
- **Hinweislinie und Stummel** 0359bb4/16a5ae5 → e230dd3: Die Live-Suite findet zwei Regressionen an anderen Teilen.
  Bei LochbildZ läuft eine Hinweislinie durch den eigenen Text („2 × Ø4 H7“), bei UrsprungZ eine Hilfslinie durch
  „2,00“.
- **Maßreihen** 8025faf (18.11., Ausrücken) → edc2092 (05.12., „kleinere Maße innen, Ausrücken nur ohne neue
  Kreuzung“). Das ändert bewusst den Live-Fall vom 18.11., der Test wurde angepasst.
- **Prüflücke statt Korrektur:** d3d413a (28.11.): Der Rahmen der Einzelheit brach das R von R4,00. Gesehen hat es der
  Nutzer; die PDF-Prüfung las den Rahmen nicht, weil SolidWorks ihn als Viereck (`qu`) schreibt.

**Ursache:** `_lesbar_anlegen` in `zeichnen.py` (Zeilen 1953–2070) legt die Reihen in SolidWorks an. Danach baut
sie neu, speichert das PDF, prüft es und rückt nach, höchstens `runden` Mal. Davor und danach laufen eigene Schritte:
Vorwahl, Schraffur-Vorwahl, Gegenseiten, Stummel, Seitenwechsel, Beschriftung rückt nach. Jeder Schritt kennt nur
seinen Teil. Bewertungen sind feste Stufen: Eine Hinweislinie, die kreuzt, zählt 1,5; mit Text in der Nähe 1,75; durch
den eigenen Text 1,9; Text auf einer fremden Linie 2. Die Ergebnisse (Branch, Abschnitt „Nachbesserung lauf-6“)
benennen die Grenze selbst:

- „jede weitere Stufung der Kreuzungen wirkt auf andere Zeichnungen“
- „Der Seitenwechsel prüft die Lücke nicht“
- „vor der Reihenanlage steht ihre Seite nicht fest“

Abgestimmt wird eine Regel am gerade beanstandeten Blatt, mit Unit-Tests aus dessen Zahlen. Ob sie ein anderes Blatt
verschlechtert, zeigt erst die Live-Suite nach 31 min.

### Was nur der Prüfer findet

Paare desselben Blatts (gleiche Zeichnung, maschineller Bericht und Urteil):

| Blatt | `swki zeichnung pruefen` | `zeichnungspruefer` |
|---|---|---|
| Kamerahalter, 05.12. 15:05 (`l6_kamerahalter_rev2_pruefen.json`, Urteil SHA 3f9813c3…) | bestanden, Lesbarkeit geprüft, 0 Befunde | **Mangel Z-ANS-1:** Maße an der nicht gezeichneten Langlochmitte, eine Hilfslinie liegt auf der Schnittlinie A-A. **Z-LES-1:** Hilfslinie 7,50 durch die Schraffur, Hilfslinie 1,50 täuscht eine Kante vor, Hilfslinien durch den Körper, Hinweislinie durch einen Maßpfeil, Maßlinie 10,50 kreuzt Hilfslinie 38,50. Dazu das Funktionsmaß als Kette. |
| Kamerasäule, 05.12. 15:05 (`l6_kamerasaeule_rev2_pruefen.json`) | bestanden, 0 Befunde (ebenso am 04.12. ~19:50: „ohne Mängel und ohne Z-LES-1“) | bestanden mit 2 × Z-LES-1: Hilfslinie 5,00 kreuzt Maßlinie 12,50; Bohrungsgruppe nur über „2 ד zuzuordnen |

Fünf von fünf Lesbarkeitsbefunden am Halter fand nur der Prüfer. `pruefe_pdf` erkennt Text über Text und Linie durch
Text. Die Kreuzung zweier Linien (Hilfslinie/Maßlinie, Hinweislinie/Maßpfeil) und Linien durch Körper und Schraffur
prüft es nicht. Seit dem 04./05.12. kommen sie Stück für Stück aus dem Rückleser dazu:

- c00041b: Hilfslinie in fremder Ansicht
- 82b9a96: Hilfslinie durch Schraffur
- 092c5ba: Bogenmitte ohne Kreuz

Jede dieser Prüfungen entstand erst nach einem Prüfer-Befund. Die Schraffur-Prüfung meldete am Halter zuerst einen
Fehlalarm: 37,4 mm Schraffur, obwohl die Hilfslinie auf der Kante lag. Behoben in 23f0e45.

**Fehlende Daten im Rückleser** (Prüfbericht `l6c_kamerahalter_rev2_pruefen.json`, Feld `ist`):

- Je Maß stehen Messpunkte, Hilfslinien und die Schraffurlänge. Die Maßlinie ergibt sich nur aus den Enden der
  Hilfslinien.
- Es fehlen: Lage und Größe der Maßzahl, Pfeile, die Hinweislinie einer Bohrungsangabe (Angaben tragen nur `lage`),
  die Kanten in einer Ansicht (Ansichten tragen nur ein Körper-Rechteck), die Schnittlinie und die Lage der
  Ansichtsbeschriftung.

Genau diese Daten bräuchten die Befunde des Prüfers vom 05.12.: Hinweislinie kreuzt Maßpfeil, Hilfslinie auf der
Schnittlinie, Beschriftung überdeckt.

### Das Gate stimmt nicht mit dem Ziel überein

- Z-LES-1 ist in `swki/wissen/zeichnungsregeln.yaml` als `art: hinweis` geführt. Lesbarkeitsbefunde setzen `ok` deshalb
  auf `None`, nie auf `False` (`pruefen.py` Zeilen 951–976 und 1190–1221). Ein Bericht mit 11 Lesbarkeitsbefunden ist
  „bestanden“ (Halter, 16:05). 4 dieser 11 stehen doppelt, einmal aus der PDF-Prüfung und einmal als Meldung
  `LESBARKEIT`. Verschieden sind 7.
- Gearbeitet wurde aber, bis auch die Hinweise weg waren. Am 05.12. folgten von 9 Code-Commits 6 aus
  Hinweisen (Z-LES-1 und Funktionsmaß), 2 aus Regressionen dieser Korrekturen (23f0e45, e230dd3) und einer aus dem
  Mangel Z-ANS-1 (092c5ba). Die Säule war schon bestanden; ihre
  beiden Hinweise lösten edc2092 aus.
- **Der Prüfer endet nie bei null Hinweisen:** In 7 Urteilen stehen 55 Hinweise, 35 davon ohne Regel-ID. Wiederkehrend
  und auf Rechner A nicht behebbar oder nicht Teil des Katalogs:
  - Wasserzeichen Lehrprodukt (6×)
  - Schriftfeld eingepasst, Vorlagenreste, Werkstoffname (11×)
  - Projektionssymbol fehlt (3×, keine Regel im Katalog)
  - `SCHNITT_NICHT_UNTERSTUETZT` (3×)
  - Mittellinien oder implizite Lagen fluchtender Bohrungen (3×)

  Jede Runde liest und bewertet diese Hinweise neu.
- Die Mängel insgesamt: 13 in 7 Urteilen. Z-VOLL-1 4×, Z-SCH-1 3× (vor dem Krampe-Format), Z-VOLL-2 2×, Z-ANS-1 2×,
  Z-GEW-1 und Z-UEB-1 je 1×. Sie betreffen Maßplan und Angaben und wurden jeweils in einem Paket behoben (Plan 04.12.).
  Die vielen kleinen Runden entstehen bei der Lage.

### Wer die Anlässe am 04./05.12. lieferte

| Anlass | Commits |
|---|---|
| Plan 04.12. aus den Urteilen vom 29.11. | 9eaefa5, 9fe5492, a3778fd, 7d24edc |
| eigene Live-Läufe des Agenten (andere Referenzblätter verschlechtert) | eeab4d9, 1bb9b49, 604ef01 |
| Code-Review-Agent | 245bc63, df0a971, 8fc443e |
| Nutzer (Maße zwischen den Ansichten der Säule) | c00041b |
| Prüfer 05.12. | 3100235, edc2092, 092c5ba, 0359bb4, 150501e, 82b9a96, 16a5ae5 |
| Sichtprüfung nach dem Neuzeichnen (Regression) | 23f0e45 |
| Live-Suite (Regression an anderen Teilen) | e230dd3 |

## 3. Vorschläge

1. **Prüfer-Befunde zur maschinellen Prüfung machen, harte Z-LES-1 als Mangel.**
   - Den Rückleser um die fehlenden Daten erweitern: Zahlenrechteck und Pfeile je Maß, Hinweislinien der Angaben,
     Kanten je Ansicht, Schnittlinie, Lage der Ansichtsbeschriftung. Hilfslinien, Messpunkte und Schraffur hat er
     schon (`ist.masse`, c00041b, 82b9a96).
   - Damit lassen sich ohne Schätzung prüfen: Linie kreuzt Linie, Hilfslinie durch Körper oder Schraffur, Linie auf
     der Schnittlinie, Maß an einem nicht gezeichneten Punkt, Beschriftung überdeckt.
   - Diese Befunde zählen als Mangel (neue Regel-ID oder Z-LES-1 `art: mangel` für die geometrisch eindeutigen Fälle).
   - Der Prüfer bekommt im Auftrag die Liste dessen, was schon maschinell geprüft ist, und urteilt nur über den Rest.
   - Effekt: Am Halter 05.12. wären 6 von 7 Befunden in `zeichnung pruefen` (5 s) aufgefallen statt im Prüfer (6 min)
     plus neuer Runde. Rechnerisch spart das je Fund eine Runde von 1–2 h. Den Prüfer braucht es nur noch einmal am
     Ende je Teil.
2. **Regressionsblätter offline.**
   - Je Referenzblatt (Spannplatte, Buchse, Z-Varianten, LochbildZ, UrsprungZ, Kamerahalter, Kamerasäule; 10 Blätter)
     die SolidWorks-Fakten nach dem Einfügen der Maße einmal speichern: Ansichten, Umrisse, Kanten, Schraffur,
     Ankerpunkte, Textgrößen aus dem PDF.
   - Darauf die Platzierung als reine Funktion laufen lassen. `seiten.py`, `reihen.py` und `angaben.hinweis_lagen_bewertet`
     sind schon ohne SolidWorks testbar. Je Blatt einen Score berechnen (Kreuzungen, Überdeckungen, Schraffurlänge,
     Abstand zur Ansicht) und gegen den letzten Stand vergleichen.
   - Effekt: Die beiden Regressionen der Live-Suite vom 05.12. (LochbildZ, UrsprungZ) entstanden in der Wahl der
     Hinweis- und Stummellage. Sie wären wahrscheinlich vor dem Commit sichtbar gewesen, in ~1 min statt 31 min. Die
     Überdeckung der Beschriftung im Schnitt A-A hängt an Notizlagen aus SolidWorks. Sie wäre nur sichtbar, wenn diese
     Lagen mit gespeichert sind. Die Live-Suite läuft dann einmal je Runde, nicht je Regel.
   - Grenze: Die PDF-Schleife (Reihen anlegen → PDF → nachrücken) bleibt live. Offline lässt sich nur die Wahl vor dem
     Anlegen nachrechnen.
3. **Abbruchkriterium und Ausnahmeliste.**
   - Eine Runde endet bei „keine Mängel, keine harten Lesbarkeitsbefunde“.
   - Bekannte Hinweise stehen in einer Liste je Auftrag, die der Prüfer nicht wiederholt: Wasserzeichen auf Rechner A,
     Einpassung im Schriftfeld, Projektionssymbol bis zur Entscheidung, ungeschnittene Draufsicht.
   - Übrige Hinweise gehen gesammelt an den Nutzer („ändern oder hinnehmen“), statt jeden sofort in eine neue Regel zu
     gießen.
   - Effekt: Am 05.12. wäre die Säule nach dem ersten Prüfer-Lauf fertig gewesen (ihre beiden Hinweise lösten
     edc2092 aus). Beim Halter blieben der Mangel und die harten Kreuzungen: Diese Runden entfallen nicht, mit
     Vorschlag 1 werden sie nur früher gefunden. Wegfallen die wiederkehrenden Hinweise ohne Regel-ID (35 von 55), und
     der Prüfer-Auftrag wird kürzer.
4. **Ein gemeinsames Bewertungsmodell für Platzieren und Prüfen** (größerer Umbau, nach Vorschlag 2).
   - Eine Kostenfunktion: Kreuzungen, Überdeckungen, Schraffur, kleinere Maße innen nach DIN 406-11, Nähe zur Ansicht.
   - Kandidaten je Maß (Seite, Reihe, Lage der Zahl) und je Hinweis, gelöst mit Greedy plus lokaler Suche über alle
     Ansichten eines Blatts, statt der festen Schrittfolge mit Stufen 1,5/1,75/1,9/2.
   - `zeichnen` und `zeichnung pruefen` nutzen dieselbe Funktion. Dann gibt es keine Befunde, die das Platzieren nicht
     kennt.
   - Effekt: Das Muster „Regel für Blatt X verschlechtert Blatt Y“ (9 Korrekturen) entfällt weitgehend. Aufwand nach
     Schätzung 2–3 Arbeitstage plus Live-Abgleich.
5. **Ablauf straffen.**
   - Live-Suite für Zeichnungen in einer SolidWorks-Sitzung, Neustart nur über der Speichergrenze: Zeichnungen haben
     ~3,1 GB Spitze im Live-Test, die Neustarts kosten 4,9 von 30 min.
   - Eine Reservierungsdatei für SolidWorks und den Worktree. Sie hätte die ~30 min Sperren des 04./05.12. vermieden.
   - Den Prüfer erst nach grüner Live-Suite für beide Teile zusammen.
   - `zeichnen.py` in Ablauf und Platzierung teilen (weniger Kontext, weniger Verdichtungen).
   - Entscheidungen des Nutzers gebündelt einholen statt einzeln weiterreichen.
   - Effekt: zusammen geschätzt 20–30 min je Runde.

Reihenfolge der Umsetzung: 3 (sofort, nur Regeln und Prüfer-Auftrag) → 1 → 2 → 4. Vorschlag 5 geht nebenher.

## Unsicherheiten

- Die Zuordnung „Modellarbeit“ ist eine Restgröße. Lücken unter 90 s gelten als Denken, auch wenn ein kurzer
  Hintergrundlauf läuft.
- Die Klassifizierung der Commits ist von Hand nach Betreff und geänderten Modulen gemacht. Als „Korrektur“ zählt nur,
  was der Commit-Text als Folge eines früheren Stands belegt. Nachgelesen sind die Commit-Texte der Ketten oben;
  7d24edc zählt nicht, weil die Lochbild-Tests schon vorher rot waren.
- Von früheren Runden fehlen die Urteile auf der Platte, weil sie überschrieben werden. Die Zählung stützt sich auf die
  Agentenprotokolle. Läufe des Prüfers vor dem 28.11. gingen über allgemeine Agenten und sind nicht mitgezählt.
