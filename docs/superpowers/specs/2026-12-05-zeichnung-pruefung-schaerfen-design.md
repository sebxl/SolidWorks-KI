# Zeichnungsprüfung schärfen – Design

Stand 05.12.2026. Grundlage: `docs/zeichnungsableitung/analyse-zeit-fehler.md` (Vorschläge 1, 2, 3 und ein Teil von 5).
Freigegeben vom Nutzer am 05.12.2026 („Ja, wie empfohlen“).

## 1. Ziel und Warum

Eine Zeichnung braucht in SolidWorks 31–46 s. Eine Nachbesserungsrunde dauert trotzdem 1–2 h. Die Zeit geht an drei
Stellen verloren:

- **Regressionen findet nur die Live-Suite.** Sie braucht 20–31 min je Lauf; am 04./05.12. warteten die Agenten 108 min
  auf Live-Läufe.
- **Was der Mensch sieht, findet erst der Prüfer.** Am Halter vom 05.12. meldete die Maschine 0 Befunde, der Prüfer
  einen Mangel und 5 Lesbarkeitshinweise. Jeder Fund kostet eine neue Runde.
- **Kein klares Ende.** Die Lesbarkeitsregel Z-LES-1 ist nur ein Hinweis; der Lauf ist „bestanden“, auch wenn sich Linien
  kreuzen. 35 von 55 Prüfer-Hinweisen tragen keine Regel-ID und lösten trotzdem neue Regeln aus.

Ziel: Fehler, die sich geometrisch eindeutig erkennen lassen, findet `swki zeichnung pruefen` in Sekunden und zählen als
Mangel. Regressionen der Platzierung zeigen sich ohne SolidWorks in etwa einer Minute. Eine Runde endet, wenn es keine
Mängel mehr gibt. Der Prüfer urteilt nur noch über das, was die Maschine nicht prüfen konnte.

## 2. Ziele, Nicht-Ziele, Anti-Ziele

**Ziele**

1. Gate: `bestanden` heißt „keine Mängel“. Eindeutige Lesbarkeitsfehler (Überdeckung, Kreuzung) sind Mängel einer
   neuen harten Regel; Geschmacksfragen bleiben Hinweis (Z-LES-1).
2. Eine Ausnahmeliste für bekannte, hingenommene Hinweise. Der Prüfer wiederholt sie nicht. Übrige Hinweise sammelt
   `swki bericht` für den Nutzer („ändern oder hinnehmen“).
3. Der Rückleser liefert die Lage von Maßzahl, Maßlinie, Pfeilen, Hinweislinien, Kanten, Schnittlinie und
   Ansichtsbeschriftung. Daraus entstehen neue maschinelle Prüfungen.
4. Regressionsblätter: `swki zeichnen` zeichnet die Eingaben der Platzierung auf; ein Werkzeug rechnet sie für etwa
   10 Referenzblätter ohne SolidWorks nach und vergleicht einen Score je Blatt mit einer Baseline.
5. Der Prüfer-Auftrag nennt, was der konkrete Prüfbericht maschinell entschieden hat, und die geltenden Ausnahmen.
6. Live-Suite Zeichnung mit Neustart nur über der Speichergrenze.

**Nicht-Ziele**

- Ein gemeinsames Bewertungsmodell für Platzieren und Prüfen (Vorschlag 4 der Analyse) – folgt später.
- Eine Reservierungsdatei für SolidWorks – folgt später.
- Keine neue Platzierungslogik. `_lesbar_anlegen` und die Stufen 1,5/1,75/1,9/2 bleiben, wie sie sind.
- Die PDF-Schleife (Reihen anlegen → PDF → nachrücken) wird nicht offline nachgebildet.

**Anti-Ziele** (wäre ein Fehlschlag, auch wenn es technisch läuft)

- Die Live-Suite wird rot, und Agenten „reparieren“ die Erwartungen in `FAELLE`, statt die Zeichnung oder die Prüfung.
- Der Prüfer schaut weg, wo die Maschine nichts gesehen hat (kein PDF, `ok: None`).
- Eine neue harte Prüfung mit Fehlalarmen, die Runden auslöst, die es vorher nicht gab.
- Ein Umbau von `zeichnen.py`, der das Verhalten der Platzierung ändert.

## 3. Randbedingungen

- SolidWorks ist geteilt. Vor Spike und Live-Läufen: offene Dokumente prüfen (nur eigene anfassen); die Session
  „Recherche Zeichnungsableitung nach Norm“ arbeitet am selben SolidWorks. Live-Läufe nur, wenn dort keine Dokumente
  offen sind; sonst warten bzw. nachfragen.
- Die andere Session ist gebeten, bis zum Merge keine neuen Platzierungs- und Prüfregeln auf
  `claude/zeichnung-baugruppenteile` zu setzen. Vor dem Abschluss auf deren neuesten Stand rebasen.
- Jeder neue SolidWorks-API-Aufruf: zuerst `swki api methode <Interface.Member>` bzw. `swki api enum`, dann
  `swki api pruefe-code` (SW 2025). Keine Signaturen raten.
- Kein `git push`, kein `swki freigeben`. Erzeugte SolidWorks-Dateien nicht ins Git.
- Python über die venv; Live-Tests einzeln mit Zeitlimit (`tests/live_einzeln.py` bzw. `-m werkzeuge.live_frisch`).
- In `docs/zeichnungsableitung/ergebnisse.md` liegt in der anderen Worktree eine uncommittete Änderung: dort nur
  anhängen, nichts umschreiben.

## 4. Ansätze

| Ansatz | Was | Abwägung |
|---|---|---|
| A. Prüfung schärfen, Platzierung aufzeichnen (gewählt) | Neue harte Regel aus Rückleser- und PDF-Geometrie; Aufzeichnung der reinen Platzierungsaufrufe, Nachlauf offline | Kein Eingriff in die Platzierungslogik; findet Fehler früher; der Nachlauf sieht nur Einzelaufrufe, keine Folgewirkungen |
| B. Gemeinsames Bewertungsmodell (Vorschlag 4) | Eine Kostenfunktion für Platzieren und Prüfen, lokale Suche über alle Ansichten | Beseitigt die Ursache „Regel für Blatt X verschlechtert Blatt Y“, aber 2–3 Arbeitstage plus Live-Abgleich und Umbau von `zeichnen.py`, an dem die andere Session arbeitet |
| C. Nur Prüfer-Auftrag und Ausnahmeliste (Vorschlag 3 allein) | Regeln und Auftrag, kein Code im Rückleser | Sofort wirksam, findet aber nichts früher; die Runden am Halter blieben |

Der Nutzer hat A gewählt (mit dem Live-Teil von Vorschlag 5). B baut später auf den Daten von A auf: Rückleser-Geometrie
und Regressionsblätter sind die Messgrundlage, die ein gemeinsames Modell braucht.

## 5. Design

### 5.1 Gate und neue Regel Z-LES-2

Z-LES-1 bleibt `art: hinweis`. An ihr hängen auch Meldungen wie `LESBARKEIT_UNGEPRUEFT`, `SCHRAFFUR_UNGELESEN`,
`ANSICHTEN_ENG` und `SAMMELANGABE_UEBERLAUF`, die kein Mangel sein sollen.

Neu im Regelkatalog `swki/wissen/zeichnungsregeln.yaml`:

```yaml
- id: Z-LES-2
  pruefung: lesbarkeit
  text: Keine Überdeckung von Text, keine Kreuzung von Maß- und Hinweislinien, keine Linie auf der Schnittlinie,
        keine vermeidbare Hilfslinie durch Körper oder Schraffur.
  quelle: "Nutzer 05.12.2026 (Design 2026-12-05-zeichnung-pruefung-schaerfen §5.1); R-Kap. 8"
  beleg: B
  art: hart
  herkunft: projekt
```

Die Prüfung `lesbarkeit` trägt dann zwei Regeln. Ihr `ok`:

- `False`, wenn ein Befund der Z-LES-2 vorliegt;
- `None`, wenn nur Z-LES-1-Befunde vorliegen oder die Z-LES-2-Prüfungen nicht laufen konnten (kein PDF, kein
  pymupdf, Rückleserdaten fehlen) – Grund wie bisher im Feld `hinweis` der Prüfung;
- `True` sonst.

Weil `ok` je Prüfung gilt, nicht je Regel, bekommt jede Prüfung zusätzlich ein Feld `regeln` mit dem Stand je Regel
(`{"Z-LES-1": null, "Z-LES-2": true}`; `true` = gelaufen ohne Befund, `false` = Mangel, `null` = nicht oder nur als
Hinweis geprüft). `nicht_geprueft` bleibt die Liste der Prüfungs-IDs. Der Prüfer-Auftrag (§5.3) liest `regeln`.
*Festlegung des Builders.*

**Zuordnung je Befundart** (Zielzustand; scharf geschaltet erst nach dem Messlauf, §5.6):

| Befundart / Meldung | Quelle | Regel | Begründung |
|---|---|---|---|
| `text_ueber_text` | PDF | Z-LES-2 | Zwei Texte überdecken sich: immer ein Fehler |
| `linie_durch_text` | PDF | Z-LES-2 | Linie durch eine Maßzahl oder Notiz (Toleranzrahmen sind schon ausgenommen) |
| `ausserhalb` | `zeichnen` (Meldung `LESBARKEIT: ausserhalb`), später Rückleser | Z-LES-2 | Angabe ragt aus dem Blatt bzw. Zeichenfeld. `pruefe_pdf` kennt diese Art nicht (`lesbarkeit.py:26`); sie entsteht in `zeichnen` aus den Platzierungsdaten. Bis `zeichnung pruefen` sie aus dem Zahlrechteck (§5.4) selbst rechnet, gilt die Meldung als Z-LES-2-Befund |
| `hilfslinie_in_fremder_ansicht` | Rückleser | Z-LES-2 | Nutzer 04.12.2026 (Kamerasäule) |
| `hilfslinie_durch_schraffur` | Rückleser | Z-LES-2 | Nur gemeldet, wenn die Gegenseite deutlich kürzer wäre (schon heute so) |
| neu `masslinie_kreuzt_masslinie` | Rückleser | Z-LES-2 | Maßlinien zweier Maße kreuzen sich |
| neu `hinweislinie_kreuzt` | Rückleser | Z-LES-2 | Hinweislinie kreuzt Maß- oder andere Hinweislinie oder läuft durch eine Pfeilspitze |
| neu `hinweislinie_kreuzt_hilfslinie` | Rückleser | Z-LES-1 | Hinweislinie kreuzt Hilfslinie (Nachtrag Nutzer 06.12.2026, LochbildZ: hinnehmbar; das Brechen der Hilfslinie je Maß bietet die API nicht) |
| neu `linie_auf_schnittlinie` | Rückleser | Z-LES-2 | Maß-, Hilfs- oder Hinweislinie liegt auf der Schnittlinie (kollinear, Überlappung > 1 mm) |
| neu `hilfslinie_durch_koerper` | Rückleser | Z-LES-2 | Hilfslinie kreuzt sichtbare Kanten der eigenen Ansicht, obwohl die Gegenseite weniger Kreuzungen hätte |
| neu `beschriftung_ueberdeckt` | Rückleser + PDF | Z-LES-2 | Ansichts- oder Schnittbeschriftung überdeckt bzw. wird überdeckt (Text, Linie, Kante) |
| neu `hilfslinie_kreuzt` | Rückleser | Z-LES-1 | Hilfslinie kreuzt Maß- oder Hilfslinie: oft unvermeidbar (DIN 406-11 „möglichst“) |
| neu `kreuzt_schnittlinie` | Rückleser | Z-LES-1 | Linie quert die Schnittlinie: oft unvermeidbar |
| `ANMERKUNG_KREUZT`, `ANMERKUNG_ZU_NAH`, `ANGABE_ZU_NAH`, `ANSATZ_NICHT_FREI`, `ANMERKUNG_NICHT_UMGEHAENGT`, `MASSE_NICHT_ANGEORDNET`, `HILFSLINIE_NICHT_MITTELLINIE`, `ANSICHTEN_ENG`, `SAMMELANGABE_UEBERLAUF`, `ZEICHNUNGSHINWEIS_UEBERLAUF` | `zeichnen` | Z-LES-1 | Schätzung zur Zeichenzeit bzw. Geschmack; die harte Prüfung misst dieselben Lagen am Endstand selbst |
| `LESBARKEIT_UNGEPRUEFT`, `SCHRAFFUR_UNGELESEN` | `zeichnen` | Z-LES-1 | Zeigen eine Lücke; Z-LES-2 ist dann `ok: None` für die betroffene Prüfung |
| `LESBARKEIT: text_ueber_text`, `LESBARKEIT: linie_durch_text`, `LESBARKEIT: hilfslinie_in_fremder_ansicht` | `zeichnen` | nur Bericht | Spiegeln Befunde, die `zeichnung pruefen` selbst erhebt (PDF bzw. Rückleser). Vorher stand jeder doppelt im Bericht. Die Zuordnung geht nach der Befundart hinter `LESBARKEIT:`, nicht nur nach dem Code |
| `LESBARKEIT: ausserhalb` | `zeichnen` | Z-LES-2 | siehe Zeile `ausserhalb`; nur Bericht, sobald `zeichnung pruefen` sie selbst rechnet |

Gesamturteil (`pruefen.bewerte`) bleibt: `bestanden` = keine Prüfung mit `ok is False`. Durch Z-LES-2 wird es
strenger, ohne dass sich die Formel ändert.

`tests/zeichnung/test_regeln.py` schreibt die Regel-IDs fest (Zeile 14): Z-LES-2 dort ergänzen.

### 5.2 Ausnahmeliste und gesammelte Hinweise

Neue Datei `swki/wissen/zeichnung_ausnahmen.yaml` (versioniert, Prüfer und Code lesen dieselbe Liste):

```yaml
# Bekannte, hingenommene Hinweise. Der Zeichnungsprüfer wiederholt sie nicht. Erweitern nur mit Entscheidung des Nutzers.
- id: A-WASSERZEICHEN
  text: Wasserzeichen „SOLIDWORKS Educational Product“ im PDF/PNG
  grund: Studentenlizenz auf Rechner A; Fertigungszeichnungen nur auf der Vollversion
  gilt: {lizenz: nicht_voll}       # nur, wenn die Übergabe eine Nicht-Vollversion nennt
- id: A-SCHRIFTFELD-EINGEPASST
  text: Schrift eines Schriftfelds verkleinert (SCHRIFTFELD_EINGEPASST)
  grund: Z1.5, Protokoll; ob der Wert passt, prüft SCHRIFTFELD_UEBERLAUF
  gilt: immer
- id: A-PROJEKTIONSSYMBOL
  text: Projektionssymbol fehlt im Schriftfeld
  grund: offen bis zur Entscheidung des Nutzers (Stand 05.12.2026)
  gilt: immer
  offen: true
- id: A-SCHNITT-NICHT-UNTERSTUETZT
  text: Draufsicht bzw. Ansicht ungeschnitten (SCHNITT_NICHT_UNTERSTUETZT / SCHNITT_NICHT_ERZEUGT)
  grund: bekannte Grenze; lineare Maße ohne sichtbaren Bezug meldet Z-ANS-1
  gilt: immer
```

- **Lizenz:** `swki zeichnen` schreibt die Lizenz der Sitzung in die Übergabe `zeichnung/zeichnung.json` (Feld
  `lizenz`, über die vorhandene Abfrage `ISldWorks.GetCurrentLicenseType` wie `swki/bestand/sw_bestand.py`). Fehlt das
  Feld (ältere Übergabe), gilt `A-WASSERZEICHEN` nicht – der Prüfer meldet das Wasserzeichen dann, wie bisher.
- **Offene Einträge** (`offen: true`) zeigt `swki bericht` als offene Nutzerentscheidung, bis der Eintrag geändert ist.
- **Gesammelte Hinweise:** `swki bericht` bekommt einen Abschnitt „Hinweise zur Zeichnung (ändern oder hinnehmen)“: die
  `hinweise` des Prüfer-Urteils und die Z-LES-1-Befunde des Prüfberichts, ohne die geltenden Ausnahmen. Zeigt der
  Bericht sie heute schon, dort nur die Ausnahmen herausfiltern.
- **Abbruchkriterium** (Skill `konstruieren`, Abschnitt Zeichnung): Eine Runde endet, wenn Prüfbericht und Prüfer
  bestanden sind. Hinweise gehen gesammelt an den Nutzer; aus einem Hinweis wird erst nach seiner Entscheidung eine
  neue Regel oder ein Ausnahme-Eintrag.

### 5.3 Prüfer-Auftrag

`swki/durchlauf.zeichnungspruefer_auftrag` hängt zwei Teile an. Beide werden aus dem **konkreten** Prüfbericht
abgeleitet, nicht aus einer festen Liste:

1. **Maschinell entschieden:** Regeln, deren Stand in `regeln` (§5.1) `true` oder `false` ist **und** deren
   Katalogeintrag `abdeckung: voll` trägt („nicht systematisch wiederholen“). Alles andere steht ausdrücklich als
   „nicht oder nur teilweise maschinell geprüft – bitte prüfen“ im Auftrag, bei `abdeckung: teil` mit der Lücke
   (`abdeckung_luecke`). Für `lesbarkeit` heißt das: Ist Z-LES-2 gelaufen, prüft der Prüfer nur Z-LES-1 (Geschmack);
   ist es nicht gelaufen (kein PDF), prüft er beides.

   **Abdeckung im Regelkatalog:** neues Feld `abdeckung: voll | teil | nein` (Vorgabe `teil`, wenn es fehlt) und bei
   `teil` ein Text `abdeckung_luecke`. Grund: `ok: True` heißt nicht, dass die ganze Regel geprüft ist. Beispiel
   Z-ANS-1: Ø-, R- und Winkelmaße prüft `verdeckt` nicht (`pruefen.py:348`, `375`, `NUR_BERICHT`
   `SCHNITT_NICHT_ERZEUGT`), und der einzige Mangel am Halter vom 05.12. war genau Z-ANS-1 auf einem maschinell
   bestandenen Blatt. `voll` vergibt der Builder nur mit Begründung im Kommentar je Regel; im Zweifel `teil`.
   *Festlegung des Builders.*
2. **Ausnahmen:** die Einträge aus `zeichnung_ausnahmen.yaml`, die für diese Übergabe gelten (`gilt`).

`.claude/agents/zeichnungspruefer.md`, Checkliste: neuer Punkt „Was der Auftrag als maschinell entschieden nennt,
prüfst du nicht systematisch nach. Siehst du am Bild einen klaren Widerspruch (die Maschine sagt ok, das Bild zeigt den
Fehler), meldest du ihn als Mangel mit dem Zusatz ‚maschinell nicht erkannt‘ – das ist ein Fehler der Prüfung. Ausnahmen
meldest du nie.“ Das Urteilsformat bleibt.

*Festlegung des Builders (nicht vom Nutzer):* Der Widerspruchs-Zusatz hält den Prüfer unabhängig, ohne ihn die ganze
Liste nachprüfen zu lassen.

### 5.4 Rückleser erweitern

Die Prüfungen aus §5.1 brauchen je Maß und Angabe Geometrie in Blattkoordinaten (mm). Neue Felder mit Vorgabewerten
(`None` bzw. leer), damit ältere Prüfberichte ladbar bleiben – Muster: `IstAnsicht.koerper`.

| Datum | Feld (Vorschlag) | Member laut Index (vorhanden) | Frage an den Spike | Rückfall |
|---|---|---|---|---|
| Rechteck der Maßzahl | `IstMass.zahl` (x0, y0, x1, y1) | `IDisplayDimension.GetDisplayData` → `IDisplayData.GetTextCount`, `GetTextAtIndex`, `GetTextPositionAtIndex`, `GetTextHeightAtIndex`, `GetTextAngleAtIndex`, `GetTextRefPositionAtIndex` | Was ist die Position (Ecke, Bezugspunkt)? Einheit? Gibt es die Breite? (`IDisplayData.GetTextBoxAtIndex` und `IAnnotation.GetTextExtent` stehen nicht im Index) | Breite aus dem PDF: Text gleichen Inhalts an der Position (pymupdf `rawdict`); kein Treffer → Prüfung `ok: None` |
| Maßlinie | `IstMass.masslinie` (Strecken) | `IDisplayData` (Linien-Member im Index nachschlagen) | Liefert DisplayData die Maßlinie als Strecken? | Aus Messpunkten und Textlage konstruieren, nur bei linearen Maßen; sonst `ok: None` |
| Pfeile | `IstMass.pfeile` (Spitzen) | `IDisplayData.GetArrowHeadCount`, `IDisplayData.GetArrowHeadAtIndex2` (seit 2015; `IDisplayDimension.GetArrowHeadInfo` nicht im Index) | Inhalt und Einheit der Rückgabe; innen/außen ablesbar? | Enden der Maßlinie |
| Hinweislinien | `IstAngabe.hinweislinien` (Polylinien) | `IAnnotation.GetLeaderCount`, `IAnnotation.GetLeaderPointsAtIndex` | Koordinatensystem (Blatt oder Ansicht)? | keiner nötig |
| Kanten je Ansicht | `IstAnsicht.kanten` (Strecken, sichtbar) | `IView.GetVisibleEntities2` (heute schon genutzt: `zeichnen._kanten`, `anforderungen_setzen.py:150`); `IView.GetPolylines7` steht im Index, wird aber noch nicht gerufen | Reicht der vorhandene Weg (`_kanten` + `_strecken`) für den Rückleser? Bögen als Polygon? | keiner nötig |
| Schnittlinie | `IstAnsicht.schnittlinie` (Polylinie) | `IView.GetSectionLines` (an der Elternansicht) | Liefert sie Koordinaten? (`IDrSection.GetLineInf` nicht im Index) | aus dem PDF: Strichlinie mit Strichpunkt-Muster ist unsicher → `ok: None` |
| Lage der Ansichtsbeschriftung | `IstAnsicht.beschriftung_lage` (Rechteck) | Notiz der Beschriftung über die Annotationen der Ansicht, Position über `IAnnotation` | Welche Annotation ist die Beschriftung? | Rechteck aus dem PDF über den Text der Beschriftung |

Geometrische Prüfungen kommen in ein eigenes, reines Modul (Vorschlag `swki/zeichnung/geometrie_pruefen.py`):
Strecken-Schnitt, Kollinearität mit Überlappung, Rechteck-Überdeckung, Zählung der Kantenkreuzungen beider Seiten.
`reihen.kreuzungen` und `seiten.strecke_in_schraffur` wiederverwenden, wo sie passen. Toleranz 0,2 mm (Linienstärke),
Berührung an gemeinsamen Endpunkten (Hilfslinie an Maßlinie, Hinweislinie an Kante) zählt nicht.

**Spike** (Pflicht vor dem Rückleser-Code, Wegwerf in `spikes/`): an einer eigenen Testzeichnung (Buchse Z oder
LochbildZ) jeden Member aus der Tabelle aufrufen, Werte mit dem PDF vergleichen, Ergebnis als Tabelle
„Datum → Member, Einheit, Koordinatensystem, Abweichung zum PDF“ in `docs/zeichnungsableitung/ergebnisse.md` anhängen.
Fällt ein Datum ganz aus, bleibt die zugehörige Prüfung `ok: None` mit Grund, und der Prüfer-Auftrag nennt sie als
„nicht maschinell geprüft“.

### 5.5 Regressionsblätter (Aufzeichnen und Nachrechnen)

`_lesbar_anlegen` wird nicht umgebaut. Aufgezeichnet wird an den Aufrufstellen der reinen Funktionen:

- `seiten.vorwahl`, `seiten.stummel`, `seiten.schraffur_seiten`, `angaben.hinweis_lagen_bewertet`, `reihen.reihen`
  (dazu `reihen._ausweichlagen` und `reihen.radius_zahl_frei`, falls direkt aus `zeichnen.py` gerufen).
- **Eine Ebene höher, wo der Aufrufer die Argumente rein (ohne COM) baut:** Aufgezeichnet werden dann die Rohdaten vor
  diesem Schritt, und der Nachlauf ruft den reinen Helfer aus `zeichnen.py` mit. Beispiel: e230dd3 änderte nicht
  `seiten.stummel`, sondern `zeichnen._stummel_fremd`, das das Argument `fremd` baut. Aufgezeichnet werden deshalb `m`,
  `umriss`, `schraffur`, `kanten` und die Liste `masse`; der Nachlauf rechnet `_stummel_fremd(m, masse)` und dann
  `seiten.stummel` nach. Dasselbe gilt für Hindernislisten, die `zeichnen.py` vor `hinweis_lagen_bewertet` zusammenstellt.
  Reine Helfer aus `zeichnen.py` zu importieren ist kein Umbau; Helfer mit COM-Zugriff bleiben außen vor.
  *Festlegung des Builders.*
- Je Aufruf: Funktionsname, Runde, Argumente und Ergebnis als JSON. Ein dünner Wrapper in `zeichnen.py` (z. B.
  `_aufzeichnen(name, fn, *args, **kw)`) ruft die Funktion unverändert und hängt den Eintrag an; ohne Aufzeichnung kein
  Unterschied im Verhalten.
- Datei: `zeichnung/platzierung.json` im Laufordner, mit `schema: 1`, Blattdaten (Spec, Format, Maßstab) und
  `aufrufe: [...]`. Schreiben immer (klein, keine SolidWorks-Datei).

**Referenzblätter** (etwa 10): die Blätter der Live-Suite (Spannplatte Z, Buchse Z, Buchse Z mit SW-Rückfall,
LochbildZ ×2, UrsprungZ, Spannplatte und Buchse aus `test_live_zeichnen.py`) und Kamerahalter und Kamerasäule (lauf-6).
Ablage der Aufzeichnungen: `tests/zeichnung/daten/blaetter/<blatt>.platzierung.json` (versioniert; nur Zahlen, keine
SolidWorks-Datei). Die Kamerateile liegen in `auftraege/` (nicht versioniert); ihre Aufzeichnungen werden einmal live
erzeugt und in die Testdaten kopiert.

**Werkzeug** `-m werkzeuge.zeichnung_nachlauf [--blatt <name>] [--baseline-erneuern]`:

1. rechnet jeden aufgezeichneten Aufruf mit dem aktuellen Code nach und meldet je Blatt die abweichenden Aufrufe;
2. berechnet je Blatt einen Score aus den Ergebnissen mit einem **eigenen geometrischen Maßstab** aus
   `geometrie_pruefen` (§5.4): Kreuzungen (Reihen, Hinweislinien, Stummel gegen fremde Hilfslinien), Linie durch
   Text, Schraffurstrecke der Hilfslinien, Hilfslinien in fremder Ansicht; kleiner ist besser. Nicht die Bewertung von
   `hinweis_lagen_bewertet` selbst: zurückgenommener Code hielte seine eigene Wahl sonst für gleich gut;
3. vergleicht mit `tests/zeichnung/daten/blaetter/baseline.json` und endet mit Exit 1, wenn ein Blatt schlechter ist.

Ein pytest (`tests/zeichnung/test_nachlauf.py`) ruft den Nachlauf über alle Blätter; er gehört damit zur normalen
Suite (ohne SolidWorks). Baseline erneuern nur mit `--baseline-erneuern`, im selben Commit wie die Codeänderung, mit
Grund im Commit-Text.

**Grenze:** Der Nachlauf sieht jeden Aufruf einzeln. Ändert eine frühe Wahl die Eingaben späterer Aufrufe, sieht er das
nicht; die PDF-Schleife (Nachrücken nach dem PDF) bleibt ganz live. Die Live-Suite läuft deshalb weiter, aber einmal je
Runde statt je Regel.

**Abnahme des Nutzens:** Die Logik von e230dd3 (Hinweislinie durch den eigenen Text 1,9; Stummel meidet Hilfslinien
quer) probeweise zurücknehmen → der Nachlauf meldet LochbildZ und UrsprungZ als abweichend und schlechter. Gelingt das
nicht, ist der Score zu erweitern, bis es gelingt; danach die Rücknahme verwerfen.

### 5.6 Reihenfolge und Messlauf

Die neue harte Regel wird erst nach einem Messlauf scharf, damit die Live-Suite nicht aus falschen Gründen rot wird:

1. Gate-Unabhängiges zuerst: Ausnahmeliste, Prüfer-Auftrag, Agent-Datei, Abschnitt in `swki bericht`, Skill-Text
   (hängt nicht am Spike).
2. Spike zur API (§5.4), Ergebnis in `ergebnisse.md`. **Tor:** Erst danach Rückleser-Code.
3. Rückleser-Felder und geometrische Prüfungen; zunächst nur berichtet (Befunde unter Z-LES-1).
4. Aufzeichnung und Nachlauf-Werkzeug (§5.5); Referenzblätter live erzeugen.
5. Messlauf: Live-Suite und Kamerateile mit den neuen Prüfungen im Berichtsmodus. Je Blatt und Befundart zählen; jeden
   Befund am PNG ansehen: echter Fehler oder Fehlalarm. Ergebnis in `ergebnisse.md`.
6. Fehlalarme in der Prüfung beheben (nicht in den Erwartungen). Dann Z-LES-2 scharf schalten. Wird ein
   Referenzblatt dadurch „nicht bestanden“ und der Befund ist echt, steht das als Befund im Bericht an den Nutzer;
   `FAELLE` ändert sich nur, wenn der Nutzer den Befund als Zeichnungsfehler bestätigt.
   Schon bekannte, offen geführte Befunde der Live-Tests bleiben bekannt: UrsprungZ führt „Hilfslinie kreuzt den
   Kennbuchstaben A“ als `BEKANNT_URSPRUNG` (`tests/live/test_live_zeichnen.py:487`, seit 04.12.); der Eintrag wandert
   als (Z-LES-2, Merkmal) nach `BEKANNT_URSPRUNG_MAENGEL`, mit demselben Kommentar. Das Urteil des Blatts lautet dann
   ehrlich „nicht bestanden“; die Platzierung ändert sich nicht. Gleich verfahren mit `hart == luecke` in
   `tests/live/test_live_zeichnung_pruefen.py`: bekannte Lücken bleiben bekannt, neue echte Befunde gehen an den
   Nutzer. *Festlegung des Builders.*

### 5.7 Live-Suite mit Neustart nur über der Speichergrenze

`werkzeuge/live_frisch.py` kann das schon (`--grenze-mb`). Neu sind nur Aufruf und Doku:

```
.venv\Scripts\python.exe -m werkzeuge.live_frisch tests\live\test_live_zeichnen.py tests\live\test_live_zeichnung_pruefen.py --grenze-mb 4000 --protokoll <datei>
```

Abnahme: ein Vergleichslauf mit denselben Ergebnissen wie der letzte Lauf mit Neustart je Test (05.12.: 19 Tests),
keine offenen eigenen Dokumente zwischen den Tests, Dauer und Speicherspitze im Protokoll. 4000 MB ist die Grenze, ab
der SolidWorks ohnehin neu gestartet wird (Spitze Zeichnung ~3,1 GB). Doku in Skill `konstruieren` und CLAUDE.md
(Abschnitt Zeichnungsableitung).

## 6. Abnahme gesamt

- `pytest` ohne SolidWorks grün, darin `tests/zeichnung` mit neuen Tests für Z-LES-2, Geometrieprüfungen,
  Ausnahmeliste, Prüfer-Auftrag, Nachlauf.
- `swki api pruefe-code` ohne Befund.
- Spike-Ergebnis und Messlauf in `docs/zeichnungsableitung/ergebnisse.md`.
- Nachlauf erkennt die zurückgenommene Logik von e230dd3 (§5.5).
- Live-Suite Zeichnung grün bzw. jede Änderung des Urteils als echter Befund belegt (§5.6), gelaufen mit `--grenze-mb`.
- Befunde des Prüfers vom 05.12. am Halter und an der Säule: Das damalige Blatt (Urteil SHA 3f9813c3…) ist
  überschrieben und die Befunde sind seither behoben. Abnahme deshalb ohne Neuzeichnen alter Stände: Je geometrisch
  eindeutigem Befund aus den Urteilen vom 04./05.12. (Kreuzungen, Hilfslinie durch Schraffur, Überdeckung der
  Schnittbeschriftung) ein Test in `tests/zeichnung` mit nachgebauter Geometrie, der den Befund als Z-LES-2 meldet. Die
  Befundtexte stehen in den Prüfer-Urteilen (`protokolle/*.zeichnungspruefer.json` bzw. Agentenprotokolle der Analyse).
  Am heutigen lauf-6 von Halter und Säule läuft der Messlauf (§5.6). *Festlegung des Builders.*
- Doku: CLAUDE.md (Zeichnungsableitung), Skill `konstruieren`, `.claude/agents/zeichnungspruefer.md`, `ergebnisse.md`.
- Commits auf `claude/zeichnung-pruefung-schaerfen`, kein Push.

## 7. Dem Builder überlassen

- Namen der neuen Felder, Module und Befundarten (Vorschläge oben).
- Gewichte im Score des Nachlaufs, solange die Abnahme in §5.5 gelingt.
- Ob die Geometrieprüfung PDF-Rechtecke und Rückleser-Strecken in einem Durchgang oder getrennt abgleicht.
- Aufteilung der Arbeit in Aufgaben und Commits.

## 8. Festlegungen ohne Rückfrage (zum Gegenlesen durch den Nutzer)

Nach dem Builder-Check (05.12.2026) entschieden, weil die Antwort aus Code und Design folgt:

1. Neue harte Regel Z-LES-2; Z-LES-1 bleibt Hinweis (§5.1). Zuordnung je Befundart in der Tabelle §5.1.
2. Stand je Regel im Prüfbericht (`regeln`) und Abdeckung im Regelkatalog (`abdeckung`); der Prüfer bekommt nur
   voll abgedeckte, gelaufene Regeln als „maschinell entschieden“ (§5.1, §5.3).
3. Ausnahmeliste `swki/wissen/zeichnung_ausnahmen.yaml`; Wasserzeichen nur bei Nicht-Vollversion laut Übergabe (§5.2).
4. Aufzeichnung auch eine Ebene über den reinen Funktionen, wo `zeichnen.py` die Argumente rein baut (§5.5).
5. Abnahme der Prüfer-Befunde vom 05.12. über nachgebaute Geometrie statt Neuzeichnen alter Stände (§6).
6. Bekannte offene Befunde der Live-Tests bleiben bekannt (UrsprungZ „A“), ihr Blatturteil wird ehrlich „nicht
   bestanden“ (§5.6).
