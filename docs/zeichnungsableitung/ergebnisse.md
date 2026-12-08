# Zeichnungsableitung – Ergebnisse

Design: `docs/superpowers/specs/2026-11-16-zeichnungsableitung-design.md`. Plan Z1.0/Z1.1:
`docs/superpowers/plans/2026-11-16-zeichnungsableitung-z1-spike-spec.md`. Recherche: `recherche.md`, Härte und Halbzeug:
`haerteangabe.md`.

## Stand 28.11.2026

| Etappe | Stand |
|---|---|
| Z1.0 Spike (API live) | erledigt 17.11. (`spike-z1.md`): alles ohne Dialog außer Bohrungsangaben; Modellmaße nur gefiltert brauchbar |
| Z1.1 Spec-Erweiterung | umgesetzt (Branch `claude/zeichnungsableitung-recherche`) |
| Z1.2 Freistich, Zentrierbohrung | offen (Skill `compiler-erweitern`) |
| Z1.3 Zeichnen | umgesetzt (04.12.: Teile mit Ursprung außerhalb, Abschnitt „Ursprung außerhalb“): Stufe 1 (Blatt, Ansichten) und 2 (Maße) 17.11., Stufe 3 (Bohrungsangaben) 19.11., Stufe 4 (Toleranzen, Rauheit, Form/Lage, Sammelangaben) und 5 (Übergabe an Z1.4, `zeichnung/zeichnung.json`) 28.11.; Nutzerentscheidungen 28.11. umgesetzt (Stiftbohrung ohne Rauheit, Rauheitsfeld, R-Maß frei) |
| Z1.4 Prüfen | umgesetzt 28.11. (Abschnitt Z1.4), Fix-Welle nach dem Gesamtreview 28.11. (Abschnitt „Gesamtreview“) |
| Z1.5 Firmenvorlage | 04.12.: Zeichnungsnummer, Werkstoff, Ausgabedatum aus der Zeichnung, Vorlagenreste entfernt (Abschnitt „Schriftfeld aus der Zeichnung“); vorgezogen 28.11.: Krampe-Format A3 quer, Sammelangaben in den Feldern (Abschnitt „Z1.5 vorgezogen“), Kurzschreibweise der Feldwerte, „DETAIL Z“/„AUSSCHNITT Z“ (Abschnitt „Kurzschreibweise, Detail und Ausschnitt“); A4/A4 quer liefert der Nutzer nach; Fertigungszeichnungen nur auf dem Firmenrechner |

## Z1.1 – was jetzt gilt

- Schema `teil.schema.json`: am Feature (`extrusion`/`schnitt`, `rotation`, `austragung`, `bohrung`, `normbohrung`,
  `verrundung`, `fase`) `funktion`, `passung`, `toleranz`, `rauheit`, `form_lage`, `huelle`, `bearbeitung`,
  `behandlung`; Top-Level `verfahren`, `bezuege`, `toleranzen`, `behandlung`, `halbzeug`.
- Regeltabelle `swki/wissen/funktionen.yaml` (11 Funktionen) mit Quelle, Beleg je Wert, `bestaetigt`. Nur
  `lagersitz_gehaeuse` ist ohne C-Wert; alle anderen meldet `validieren` als Hinweis `funktion`, bis der Nutzer bestätigt.
- `swki/spec/funktionen.py`: `aufloesen` (eigene Werte vor Tabelle, eigene Toleranz ersetzt Tabellenpassung),
  `anforderung_befunde` (blockierend in `validieren`).
- Prüfsumme: `verfahren`, `toleranzen`, `behandlung`, `halbzeug` nur wenn vorhanden; Anforderungen an Features als
  sortierte Tupel [Art, Nenngröße, Felder, Anzahl Instanzen] ohne Feature-IDs. Specs ohne neue Felder: Prüfsumme unverändert
  (fester Hash im Test). `bezuege` sind Bauweg (Anker auf ein unbekanntes Feature ist ein Befund). Jeder Freigabeweg legt die
  aufgelösten Werte in `freigabe.json` (`anforderungen`) ab.
- Hinweise: Regel 8 entfällt bei `bearbeitung: erodieren`; Ra < 0,8 ohne Schleifen; geschliffenes Drehteil ohne
  Freistich.

## Z1.3 Stufe 1 – Blatt und Ansichten (17.11.2026)

- `swki zeichnen <spec> [--lauf N]` (`swki/zeichnung/`): Format A4 hoch oder A3 quer und Vorzugsmaßstab (`blatt.py`),
  Ansichten aus der Spec (`ansichten.py`), Anordnung nach Projektionsmethode 1 mit 25 mm Maßrand (`layout.py`),
  Umsetzung in SolidWorks (`zeichnen.py`); Ausgabe SLDDRW, PDF, PNG unter `<laufordner>/zeichnung/`, Teildatei unverändert.
- Drehteil mit Innenkontur: Stirnansicht als Modellansicht, Hauptansicht = Vollschnitt A-A daraus. Ohne Innenkontur:
  Hauptansicht mit liegender Achse, Stirnansicht projiziert bei Bohrungen. Frästeil: Hauptansicht von der Seite mit den
  meisten Features, Dickenansicht projiziert darunter, Seitenansicht bei Features quer dazu.
- Mittellinien und Mittelpunktmarken über die Dokumentoptionen (automatisch beim Erzeugen der Ansichten).
- Schriftfeld über Eigenschaften der Zeichnung (Gezeichnet, Datum, Werkstoff); das SW-2025-Muster liest Benennung als
  `$PRPSHEET:"Description"` aus dem Modell und die Zeichnungsnummer aus dem Dateinamen – Zuordnung erst mit den
  Formaten des Nutzers (Z1.5).
- Live-Befunde (korrigieren Spike Z1.0): Skizzen in Ansichten liegen in Ansichtskoordinaten ((Blatt − Position) ÷
  Maßstab); in gedrehten Ansichten zusätzlich gedreht, ein Ausbruch dort wirkt nicht. Neue Ansichten sind automatisch
  skaliert; der Maßstab wird je Ansicht gesetzt. `IView.Position` nur als double-Array.
- Laufzeit 39–58 s je Zeichnung (Ursache offen). PDFs zur Durchsicht: `<arbeitsordner>/Z1-STUFE1/`.
- Gezeichnet wird der letzte bestandene Lauf; `--lauf N` erlaubt einen ungeprüften Lauf mit Meldung
  `LAUF_NICHT_BESTANDEN` (nur zur Ansicht). Das Ergebnis führt `meldungen`, wo die Ansichtswahl rät oder ein Schnitt
  nicht erzeugt wird (`SCHNITT_NICHT_UNTERSTUETZT`: Schnitt im Frästeil folgt später).
- **Live ungeprüft:** Drehteil ohne Innenkontur (gedrehte Hauptansicht über `IView.Angle`, Projektion daraus) – nur
  in den reinen Funktionen getestet. Ebenfalls offen: axiale Bohrung als Innenkontur eines Drehteils, Schnitt im
  Frästeil, Hauptseite bei `nahe`-Ankern; kleinere Review-Punkte siehe Ledger („minor (deferred)“).

## Z1.3 Stufe 2 – Maßplan, Ansichten nach Maßbedarf (17.11.2026)

- Maßplan (`massplan.py`): Frästeil = protokollierte Anforderungsmaße des Baus (ohne Hilfsebenen, Konstruktionsmaße,
  Mittellinien, Bohrungsfasen); Drehteil = Ø je Absatz und Längen ab der Stirnfläche mit dem größten Ø, bei Gleichstand der äußeren (Bezug; Nutzer
  18.11.2026: Außenstirn bleibt Bezug, bei der Buchse die Bund-Außenstirn), dazu die
  Modellmaße der übrigen Features (Fasen, Bohrungen).
- Ansichten nach Maßbedarf (Nutzer 17.11.): Frästeil startet mit drei Ansichten; Zuordnung (`zuordnung.py`) mit
  Obergrenze `zeichnung.max_masse_je_ansicht: 12` (`config/standard.yaml`) und Vorzugsansicht (Grundkörper und Merkmale
  der Hauptseite, Muster erben die Richtung ihrer Quelle); volle Ansicht oder Maß ohne Ansicht → weitere Projektion
  (links/oben, höchstens zwei Runden), Ansicht ohne Maß entfällt (außer Haupt- und Basisansicht).
- Umsetzung (`bemassen.py`): `InsertModelAnnotations4` mit `swInsertDimensionsMarkedForDrawing |
  swInsertHoleWizardLocationDimensions`, `HiddenFeatureDims=True`; Kandidaten aus den tatsächlich eingefügten Maßen;
  Duplikate und Nicht-Plan-Maße löschen über `IAnnotation.Select2(False, 0)` + `DeleteSelection2(0)` (Select3 mit leerem
  Dispatch wählt nichts aus, `spikes/z1_diag_loeschen.py`); Drehteil-Ø und -Längen über Kanten (`LineParams` in
  Modellkoordinaten) und `AddDimension2`, Ø-Präfix per `SetText`; danach `AlignDimensions(AutoArrange)` je Ansicht.
- Zeichnung und PDF heißen wie die Zeichnungsnummer (Schriftfeld des ISO-Musters zeigt den Dateinamen groß).
- Live (frisches SolidWorks): Buchse 12/12, Spannplatte 26/26 Plan-Maße, höchstens 10 je Ansicht, 8–30 s je Zeichnung.
- Offen für Stufe 3/4: Fasen ohne „× 45°“, Lochkreis als Radius statt TK Ø, Bohrungs-/Gewindeangaben, Pfadmaße von
  Austragungen (Kabelnut) unruhig, Dezimalstellen aus der Normdatei; Bezug `bezuege.A` beim Drehteil noch nicht
  ausgewertet; Achslage für Drehteile auf der Ebene „rechts“ ungeprüft.

### Nachtrag Lesbarkeit (Nutzer 18.11.2026)

Befund des Nutzers an den Stufe-2-PDFs: Maß auf der Schnittkennzeichnung „A“, 47 und 27 doppelt (Spannplatte), Maßzahlen
von Linien gekreuzt, Maße in der Dickenansicht an Merkmalen, die dort nicht sichtbar sind. Der Live-Test hatte das nicht
erkannt, weil er nur Zahlen und Obergrenzen prüfte.

- Prüfung am PDF (`lesbarkeit.py`, pymupdf): Text auf Text (Kern gegen Kern) und Linie durch eine achsparallele
  Maßzahl; Rand, Rahmen und Schriftfeld ausgenommen. Der Live-Test schlägt bei jedem `LESBARKEIT`-Befund fehl.
- Doppelte Punktmaße: gleiche Lagemaße eines Merkmals (Punkte des Nutpfads auf gleicher Höhe) nur einmal.
- Blickachse: Skizzenmaße nur in der Ansicht senkrecht zur Skizzenebene, Tiefenmaße nur quer dazu (`Mass.achse`,
  `Mass.modus`, `ansichten.blickachsen`).
- Pflichtmaße werden nie verworfen: Zeigt keine Ansicht mit Platz das Merkmal, kommt das Maß über der Obergrenze in die
  passende Ansicht (`ANSICHT_DICHT`). Spannplatte: Hauptansicht 16 Maße, weil nur sie auf die Skizzenebene blickt.
- Reihenanlage (`reihen.py`) statt Nachschieben (Live-Diagnose: Schieben um 6 mm landete im nächsten Konflikt, 30 und
  120 sogar auf derselben Stelle): je Ansichtsseite kurze Spannen innen, lange außen, Spanne samt Zahl nie überlappend;
  Zahl mittig oder außen daneben, möglichst in der Ansichtsbreite; keine Hilfslinie eines äußeren Maßes durch die Zahl;
  klemmt eine Zahl, rückt ihr Maß nach außen, wenn danach weniger klemmen. Spannen und Textlage aus `IDisplayData`
  (`spikes/z1_diag_masslinien.py`), Lage per `IAnnotation.SetPosition2` (Maßlinie folgt der Zahl).
- Beschriftungen von SolidWorks („SCHNITT A-A“, Kennbuchstabe der Schnittlinie) kennt die Reihenanlage nicht: Befund am
  PDF → alle Reihen dieser Ansichtsseite einen Reihenabstand (8 mm) nach außen, neu prüfen, höchstens drei Runden.
- Live (frisches SolidWorks): Buchse 12/12, Spannplatte 22/22 Plan-Maße, beide ohne Lesbarkeitsbefund.
- Offen: Tiefenmaß der Tasche (12) in der Dickenansicht zeigt auf eine dort unsichtbare Kante (braucht Schnitt, Stufe 3);
  Maße vom Ursprung (24, 27 der Kabelnut) ohne gezeichnete Mittellinie; Hinweislinie von R4 läuft quer durch die
  Hauptansicht; außen stehende Zahlen können weit von ihrer Spanne liegen („27,00“ der Spannplatte); Reihen rücken nicht
  gegen Nachbaransichten ab (Maßrand fest 25 mm).

### Nachtrag Einzelheit (Nutzer 18.11.2026: „Detailansicht“ statt dichter Hauptansicht)

- Bleibt eine Ansicht über der Obergrenze, lagert `bemasse` das Merkmal mit den meisten Maßen dort (mindestens 3, nie
  der Grundkörper) in eine Einzelheit aus; seine Maße bekommen die Einzelheit als Vorzug (`EINZELHEIT: k1 …`).
- Bereich als Rechteck-Profil in der Elternansicht skizziert (zuerst um die Hilfslinien-Anfänge, jetzt um die Kanten)
  (`CreateCornerRectangle`, bleibt ausgewählt) → `CreateDetailViewAt4` mit `swDetCirclePROFILE`
  (`spikes/z1_diag_einzelheit.py`). SolidWorks fügt dort die Maße der Merkmale im Bereich ein.
- Nutzer 18.11.2026 (Durchsicht): „Details werden in der Regel vergrößert, sonst braucht man kein Detail.“ Deshalb
  nur mit dem kleinsten Normmaßstab, der mindestens doppelt vergrößert, und nur, wenn Format und Blattmaßstab dabei
  bleiben (`layout.einzelheit_passt`, mit den Ansichten, die Maße bekommen); sonst `EINZELHEIT_ZU_GROSS`, die Ansicht
  bleibt dicht. Lage in der Ecke unter der Seitenansicht oder rechts daneben.
- Bereich aus den sichtbaren Kanten des Merkmals (`IFace2.GetFeature` je Kante, `IView.ModelToViewTransform` liefert
  Blattkoordinaten samt Maßstab, `spikes/z1_diag_merkmalskanten.py`), 2 mm Rand – nicht aus den Bezugspunkten seiner
  Maße (die Nut samt linker Kante und Plattenmitte war 132 × 72 mm und passte vergrößert nicht, ihre Kanten 113 × 36).
  Maße, deren Bezüge außerhalb liegen (100, 10 der Nut), bleiben in der Elternansicht.
- Live-Lehren (`spikes/z1_diag_einzelheit_lage.py`): `IView.Position` einer Einzelheit ist derselbe Modellpunkt wie in
  der Elternansicht (nicht die Rahmenmitte); `GetOutline` folgt einem neuen `ScaleDecimal` nicht, auch nicht nach
  `EditRebuild3`/`ForceRebuild3`/`GraphicsRedraw2`, und trägt rund 12 mm Rand → Größe und Lage selbst gerechnet.
- Mittelpunktkreuze an Taschenecken (Nutzer 18.11.): Vorlagenwert `swDetailingAutoInsertCenterMarksForFillets` war an,
  SolidWorks setzt die Marken beim Anlegen einer Einzelheit in allen Ansichten neu → für Verrundungen und Langlöcher
  ausdrücklich aus; Bohrungen behalten Kreuz und Mittellinie (Buchse jetzt mit Achse und Lochkreis).
- Radiusmaß (Nutzer 18.11.: Pfeil zeigte auf das Kreuz statt auf den Radius – die Zahl stand innen, die Maßlinie lief
  über den Mittelpunkt auf die gedachte Verlängerung des Bogens): Zahl außen auf einem Strahl durch den Bogen
  (`reihen.radius_zahl_frei`), frei von sichtbaren Kanten, den Linien der übrigen Maße und dem Rahmen der Einzelheit;
  unter den freien Lagen die, deren Hinweislinie am wenigsten kreuzt. Bogen über seinen Mittelpunkt (Ende der letzten
  Linie aus `IDisplayData`).
- Lesbarkeitsprüfung: schräge Texte (R, Ø an Hinweislinien) jetzt mit gedrehtem Kernrechteck; nur Linien parallel zur
  Schrift (die eigene Hinweislinie) zählen nicht. Vorher waren schräge Texte ganz ausgenommen.
- Live Spannplatte (18.11.): Blatt 1:2, Einzelheit A 1:1 (Kabelnut), Hauptansicht 12, Einzelheit 4 Maße – die Nutmaße
  27/47/60 zeigten dort aber auf die Plattenmitte außerhalb des Rahmens (überholt, siehe unten).

### Nachtrag Mittellinien (Nutzer 19.11.2026: „Ja, Mittellinien“)

- Mittellinie nur, wo das Maßprotokoll einen Mittenbezug führt (`bezug: ursprung`/`mitte`, jetzt `Mass.bezug`) und
  die Hilfslinie an einem Punkt ohne Kante ansetzt (`mittellinien.ohne_kante`): Bezugspunkt = Anfang der Hilfslinie
  minus 1 mm Lücke; eine gerade Kante legt ihn nur fest, wenn sie nicht parallel zur Messrichtung läuft oder er auf
  ihrem Eckpunkt liegt (Live: „24,00“ in halber Höhe der senkrechten Plattenkante); gedachte scharfe Ecken gerundeter
  Kanten zählen als Kante (50/30 der Tasche). Linie über den Körper + 3 mm, `ISketchManager.CreateCenterLine`
  (im PDF Strichpunkt 0,18 mm, `spikes/z1_diag_mittellinie.py`); die Hilfslinie am Mittenbezug wird mit
  `IDisplayDimension.SetExtensionLineAsCenterline` selbst Mittellinie (lag sonst als Volllinie auf ihr).
- Andere Bezüge ohne Kante werden gemeldet, nicht verziert: `BEZUG_OHNE_KANTE` (Spannplatte: Taschentiefe 12 in der
  Dickenansicht, verdeckter Boden).
- Einzelheit: nur Maße, deren beide Bezüge im Rahmen liegen und die keinen Mittenbezug haben; das Merkmal wird nach der
  Zahl solcher Maße gewählt, Verrundung/Fase zählen zu ihrem Merkmal. Spannplatte: Kabelnut 0 Maße → Tasche t1 mit
  50, 30, R4 (Einzelheit A 1:1). Kennbuchstabe wandert um den Rahmen, bis die PDF-Prüfung ihn frei findet
  (`IDetailCircle.SetLabelPosition`, Blatt-m, `spikes/z1_diag_detailbuchstabe.py`).
- Live: Buchse unverändert, Spannplatte mit Mittellinien in Haupt- (waagrecht, senkrecht) und Seitenansicht, kein
  Lesbarkeitsbefund; Hauptansicht 13 Maße (`ANSICHT_DICHT` für „60,00“ der Nut).
- Entschieden (Nutzer 19.11.2026: „13 Maße hinnehmen“): „60,00“ der Nut (ab Mittellinie die halbe Plattenhöhe, Wiederholung
  von 120/2) bleibt, die Hauptansicht der Spannplatte hat 13 Maße; `ANSICHT_DICHT` bleibt als Hinweis, Spec unverändert.
- Offen: Beschriftung „DETAIL A“ aus der Vorlage (Norm: Einzelheit).

### Nachtrag Schnitt durch Taschen (Nutzer 19.11.2026: „Ggf. solltest du die untere Seitenansicht zu einer
Schnittansicht anpassen“)

- Befund: „12,00“ in der unteren Ansicht war die Taschentiefe auf den dort verdeckten Boden; eine lesbare
  Tiefenangabe fehlte.
- Blinde Taschen (`typ: schnitt` mit Tiefe) in der Hauptfläche machen die untere Ansicht zum Schnitt A-A
  (`Ansicht.durch`); blinde Bohrungen nicht (Tiefe steht in der Bohrungsangabe, Stufe 3). Schnittlinie waagrecht durch
  die Mitte der ersten Tasche (ihre sichtbaren Kanten), `CreateSectionViewAt5` ohne `ChangeDirection`: Pfeile nach
  unten, Taschenöffnung unten wie in der Projektion nach Methode 1 (`spikes/z1_diag_frässchnitt.py`; mit
  `ChangeDirection` stand die Öffnung oben, spiegelverkehrt). Einzelheit heißt dann B.
- Kreisbezug: SolidWorks beginnt Hilfslinien an Bohrungen außen am Kreis; ein Kreismittelpunkt auf der Achse der
  Hilfslinie, höchstens Radius + Lücke entfernt, gilt als Bezug (sonst falsche `BEZUG_OHNE_KANTE`).
- Live: Spannplatte mit Schnitt A-A, Taschentiefe 12 am sichtbaren Boden, kein `BEZUG_OHNE_KANTE`; Buchse unverändert.

## Z1.3 Stufe 3 – Bohrungsangaben, Textzusätze, Beschriftung (19.11.2026)

- Was gilt: Bohrungen und Bohrbilder bekommen statt Ø- und Lagemaßen eine Angabe als Hinweis mit Hinweislinie am
  Kreis (`ANGABE_*`-Meldungen bei Lücken): „5 × M6 – 10 tief / Senkung Ø6 × 90°“, „2 × Ø8 – 15 tief / Fase 0,5 × 45°“
  (Spannplatte), „4 × Ø6 – durch / TK Ø40“ (Buchse; Lochkreis als TK Ø statt Radius). `masse` zählt nur noch Maße
  (Buchse 10 statt 12), neu `angaben = {plan, gesetzt}` (Spannplatte 2/2, Buchse 1/1).
- Textzusätze an Maßen: Reihenmaß „4 × 30,00 (= 120)“, Fasen „× 45°“ (Buchse 1,00 × 45° und 0,50 × 45°); Beschriftung
  „EINZELHEIT B“ statt „DETAIL B“, über der Ansicht.
- Live-Lehren (Spike `spike-z1.md` „Stufe 3“): `SelectEntity` auf die Kante lässt den Pfeil auf der Gegenseite des
  Kreises enden, die Hinweislinie läuft quer durch die Bohrung; `SelectByID2` mit einem Blattpunkt auf dem Kreis zum Text
  hin setzt den Pfeil dorthin (Soll 45°/135°, Ist 49°/137°). Ø, ×, –, ° als Unicode schreiben (`<MOD-DIAM>` zerlegt den
  PDF-Text); `\n` wird in SolidWorks `\r\n`. Größe des Hinweises am PDF vermessen, nicht über `GetExtent`.
  Beschriftung unter der Einzelheit lag auf der Maßreihe; über der Ansicht kein Befund
  (`swDetailingDetailViewLabels_AboveView` vor dem Anlegen setzen).
- Live (frisches SolidWorks, SW 2025): beide Läufe OK (`tests/live/test_live_zeichnen.py`), im PDF jede Zeile der Angaben,
  „4 × 30,00 (= 120)“, „EINZELHEIT“ und zweimal „× 45°“ gefunden, keine `ANGABE_*`-Meldung, `LESBARKEIT` leer.
  Durchsicht der Blätter: Hinweislinien enden am Kreis, keine Überlagerungen.
- Offen: Hinweislinien, die Bauteilkanten kreuzen, werden nicht geprüft (Spannplatte: die Hinweislinie des Ø8 läuft über die Plattenecke unten rechts;
  sie liest sich, ist aber nicht geprüft); Beschriftung „EINZELHEIT“ über der Ansicht braucht das
  OK des Nutzers.
- Offen: Die Hinweislinie ist beim Verschieben der Hinweise kein Hindernis-Kriterium.
- Offen: Ein Befund zwischen zwei Zeilen desselben Hinweises rückt die Reihen.
- Offen: Gewindeangabe nur mit dem Nenndurchmesser aus der Normtabelle; eine unbekannte Größe meldet `ANGABE_UNBEKANNT`.
- Bohrungsangabe (Review): „1 ×“ entfällt bei einer Bohrung, Steigung als „M12 × 1,5“, Senkung einer `bohrung` als Zeile,
  Tiefe, Senkung und Fasenwinkel stehen nur im Angabetext bzw. Suffix (kein zweites Maß); eine Lochkreisposition mit zwei
  Komponenten ungleich 0 meldet `ANGABE_UNVOLLSTAENDIG` (Winkellage).

## Z1.3 Stufe 4 – Toleranzen, Rauheit, Form/Lage, Sammelangaben (28.11.2026)

Plan `docs/superpowers/plans/2026-11-27-zeichnungsableitung-z13-stufe4.md`, Spike `spike-z1.md` (Nachträge Stufe 4,
a–i), Referenzen `tests/referenz/zeichnung/spannplatte_z.yaml` und `buchse_z.yaml`.

Was jetzt gilt:
- **Toleranz und Passung am Zeichnungsmaß.** An einem eingefügten Modellmaß gingen Toleranz und Textzusatz beim
  Wiederöffnen der SLDDRW verloren (Spike a). Das betraf auch die Zusätze der Stufe 3: „4 × 30,00 (= 120)“ stand im
  PDF, fehlte aber in der wieder geöffneten Zeichnung. Jedes Plan-Maß mit Toleranz oder Zusatz wird deshalb über die
  Bezugspunkte seiner Hilfslinien ein Zeichnungsmaß `RD<n>@<Ansicht>` (`anforderungen_setzen.dauerhaft_machen`). Gelingt
  das nicht, bleibt das Modellmaß stehen, ohne Zusatz und mit `MASS_NICHT_DAUERHAFT`. Drehteilmaße sind schon
  Zeichnungsmaße. Abmaße setzt `SetValues`, Passungen `Type = 7` mit `SetFitValues`, Anzeige einzeilig „20,00 H7“.
- **Ⓔ nur an Passmaßen**, immer als Symbol `<MOD-EP>`, auch in der Bohrungsangabe („2 × Ø8 H7 Ⓔ“). Das Unicode-Zeichen
  lässt den ganzen Maßtext verschwinden (Spike e/f). pymupdf liest das Symbol als alleinstehendes „E“ mit Ring.
- **Rauheit** im Feld a unter dem Strich nach ISO 1302:2002 (`ISFSymbol.SetText(8)`). Die Zeichnung wird dafür von
  ISO 21920-1 (Vorlage) auf ISO 1302:2002 umgestellt (Spike g). Die Hinweislinie setzt an der Kante des Merkmals an.
- **Form/Lage** als Toleranzrahmen mit Bezug, an mehreren Instanzen mit „n ד über dem Rahmen. Bezugsdreiecke stehen
  auf der Fläche oder ihrer Verlängerung (ISO 5459). Form/Lage an einer `extrusion`/`schnitt` gilt für deren Endfläche.
  `form_lage` mit IT-Grad meldet `FORM_LAGE_IT_OHNE_TABELLE` (keine ISO-286-Tabelle).
- **Sammelangaben** als Hinweis im Band über dem Schriftfeld:
  - immer: Allgemeintoleranzen ISO 2768-1:1989 – m, Tolerierung ISO 8015:2011, Kanten ISO 13715 −0,1 … −0,3,
    „Maßgebend ist die Zeichnung“ (seit 28.11. in Kurzform, siehe „Kurzschreibweise, Detail und Ausschnitt“);
  - dazu Behandlung und Halbzeug aus der Spec;
  - rechts daneben das Rauheitsfeld (Symbol „Ra 3,2“, „Alle Flächen ohne andere Angabe“; bis 28.11. die Textzeile
    „Oberflächen ohne Angabe: Ra 3,2“, siehe „Nutzerentscheidungen 28.11.2026“).
- **Buchstaben:** Schnitte ab A ohne I, O, Q und ohne Bezugsbuchstaben (SpannplatteZ: Schnitt C-C, weil A und B
  Bezüge sind). Einzelheiten ab Z rückwärts.
- Anmerkungen (Rauheit, Rahmen, Bezüge) stellen sich der PDF-Prüfung wie die Hinweise. Was keine freie Lage findet,
  wird gemeldet (`ANMERKUNG_KREUZT`, `ANMERKUNG_ZU_NAH`), nie still hingenommen.
- `swki zeichnen` schreibt die Übergabe `zeichnung/zeichnung.json` für die Zeichnungsprüfung Z1.4. Sie enthält Plan,
  Gesetztes, SHA-256 der SLDDRW, Meldungen, Ansichten und die umgewandelten Maße.

Live 28.11.2026 (frisches SolidWorks 2025, `tests/live/test_live_zeichnen.py`, 4/4 grün; Stand vor den
Nutzerentscheidungen, Ra 0,8 an st gibt es seitdem nicht mehr, siehe „Nutzerentscheidungen 28.11.2026“). Jede
Zeichnung wurde danach schreibgeschützt wieder geöffnet (Rückleser Z1.4). Toleranzen, Zusätze, Ⓔ und Bohrungsangaben waren erhalten,
Teil- und Zeichnungs-SHA unverändert, danach keine Dokumente offen.

| Zeichnung | Blatt | Ansichten | Restmeldungen |
|---|---|---|---|
| SpannplatteZ | A3 quer 1:2 | Haupt, Schnitt C-C, Seite, Einzelheit Z 1:1 | `RAUHEIT_NUR_EINE_INSTANZ` (t1 Ra 1,6; st Ra 0,8), `ANMERKUNG_KREUZT: st rauheit „Ra 0,8“` (Linie, 2 Maßlinien, Kante), `FUNKTION_UNBESTAETIGT: st: passung, rauheit`, `ANSICHT_DICHT` (D9@k1_pfad), `EINZELHEIT: t1`, `EINZELHEIT_NICHT_FUER: k1`, `LAUF_NICHT_BESTANDEN` |
| BuchseZ | A3 quer 1:1 | Stirnansicht, Schnitt A-A | nur `LAUF_NICHT_BESTANDEN` |
| Spannplatte (Stufe 3) | A3 quer 1:2 | Haupt, Schnitt A-A, Seite, Einzelheit Z 1:1 | `ANSICHT_DICHT`, `EINZELHEIT: t1`, `EINZELHEIT_NICHT_FUER: k1`, `LAUF_NICHT_BESTANDEN` |
| Buchse (Stufe 3) | A3 quer 1:1 | Stirnansicht, Schnitt A-A | nur `LAUF_NICHT_BESTANDEN` |

- `LAUF_NICHT_BESTANDEN` kommt nur, weil der Test ohne Prüfer-Urteil zeichnet.
- Im PDF gefunden:
  - SpannplatteZ: „2 × Ø8 H7 Ⓔ“ / „15 tief“ / „Fase 0,5 × 45°“ (dreizeilig, ohne Strich am Zeilenende),
    „150,00 ±0,02“, „Ra 0,8“, „Ra 1,6“, „▱ 0,02“, „2 ×“ über „// 0,05 A“, „SCHNITT C-C“, „EINZELHEIT Z“;
  - BuchseZ: „Ø32,00 k6 Ⓔ“, „Ø20,00 H7 Ⓔ“, „einsatzgehärtet und angelassen (60 ± 2) HRC, CHD = (0,8 +0,4/0) mm
    (550 HV1)“, „Halbzeug: Rund EN 10060 – 55“;
  - alle vier: die Sammelzeilen.
- Durchsicht der Blätter (PNG, Ausschnitte):
  - Rahmen, Bezüge A/B und Ra 1,6 im Schnitt C-C stehen frei. Die Hinweislinien laufen durch die Taschenöffnung, nicht
    durch die Schraffur. Die Hinweislinie von Ra 1,6 schneidet dabei die Übergangslinie des Eckradius der eigenen
    Tasche (r1). Gemeldet ist das nicht, vermutlich weil die Öffnung des eigenen Merkmals als frei gilt
    (Nachbesserung C). Das ist ungeprüft.
  - Ra 0,8 (Stiftbohrung) steht links neben der Hauptansicht auf der Maßlinie 27,00. Seine Hinweislinie kreuzt die
    Plattenkante und die Kabelnut, das ist gemeldet.
  - BuchseZ: Die Ø-Maße mit Passung stehen unter dem Schnitt, ihre Maßlinien sind dafür weit nach unten verlängert.
    Das ist lesbar, aber ungewohnt. Die Mittellinie im Schnitt A-A fehlte in einem Lauf und war im letzten da; die
    Ursache ist offen.
  - Das Schriftfeld zeigt keine Benennung (Zuordnung Z1.5).
- 20-mm-Reserve für die Sammelangaben: In jedem echten Lauf sind es mindestens vier Pflichtzeilen à 5 mm
  (`SAMMEL_ZEILE_MM`). Die Ansichten haben dadurch weniger Platz über dem Schriftfeld. Format, Maßstab oder die
  Einzelheit können kippen; `einzelheit_passt` ist mit Reserve nie günstiger. In den Tests ohne SolidWorks
  (`tests/zeichnung/test_layout.py`) verdrängen 40 mm Reserve einen Platzbedarf von 100 × 190 mm vom A4 auf A3 quer, und
  eine Einzelheit, die ohne Reserve passt, gilt mit Reserve nicht mehr als passend. Live hat nur die Spannplatte einen Vorher-Wert: Blatt 1:2 und Einzelheit 1:1
  wie am 18.11. (damals die Kabelnut, seit 19.11. die Tasche). Für die Buchse gibt es keinen dokumentierten Vorher-Wert.
- Die Stufe-3-PDFs in `<arbeitsordner>/Z1-STUFE1/` sind mit diesem Lauf neu geschrieben, jetzt mit Sammelangaben und
  Einzelheit Z. Die Stufe-4-PDFs liegen in `Z1-STUFE4/`, mit `<name>.zeichnung.json` (Meldungen).

Vorschläge – Nutzer entscheidet:
- **Härtestil** nach ISO 15787:2016 / DIN ISO 15787:2018 („(60 ± 2) HRC“, „CHD = (0,8 +0,4/0) mm“) statt DIN 6773
  („58+4 HRC“). Der Normtext liegt uns nicht vor (`haerteangabe.md`). Seit 28.11. schreibt die Zeichnung die
  Kurzform nach Werkstattpraxis („60 ± 2 HRC“, „CHD 0,8 +0,4“); der Stil als Hausregel bleibt offen.
- **Ⓔ aus `toleranzen`:** Jede Passung aus `toleranzen` gilt als Passmaß und bekommt Ⓔ, reine Abmaße nicht. Das ist
  eine feste Regel: `toleranzen` kennt nur `passung` bzw. Abmaße, ein Feld `huelle` gibt es nur am Feature.
  Alternative: `huelle` auch in `toleranzen` zulassen.
- **IT-Grad für Form/Lage** (`{it: 4}` aus `funktionen.yaml`) bleibt ohne Zahl, bis eine ISO-286-Tabelle mit ≥ 2
  Quellen vorliegt (`FORM_LAGE_IT_OHNE_TABELLE`).
- **Symbolnorm Rauheit** – *entschieden 28.11.2026:* ISO 1302:2002 statt ISO 21920-1 der Vorlage. Mit 21920-1
  zeichnet SolidWorks über jedes Symbol einen losen Strich (Spike g), für den Nutzer unbrauchbar.
- **Wortlaut** „Oberflächen ohne Angabe: Ra 3,2“ – *entschieden 28.11.2026:* ersetzt durch das Rauheitsfeld (Symbol
  „Ra 3,2“ und „Alle Flächen ohne andere Angabe“), siehe „Nutzerentscheidungen 28.11.2026“.
- **Schnittbezeichnung C-C** bei Bezügen A/B, damit Schnitt- und Bezugsbuchstaben verschieden sind.
- **Rauheit an nur einer von n Instanzen:** SolidWorks setzt bei Mehrfachauswahl nur eine Hinweislinie (Spike h).
  Optionen: je Instanz ein eigenes Symbol, oder hinnehmen (heute `RAUHEIT_NUR_EINE_INSTANZ`, in Z1.4 ein Mangel).
- **Ra 0,8 an den Stiftbohrungen** findet keine freie Lage (`ANMERKUNG_KREUZT`) – *entschieden 28.11.2026:*
  Stiftbohrungen bekommen keine eigene Rauheit, die Sammelrauheit gilt.

Offen:
- Z1.5: Die ISO-Vorlage druckt „ENTGRATEN UND SCHARFE KANTEN BRECHEN“ und leere Felder „OBERFLÄCHENGÜTE“,
  „TOLERANZEN: LINEAR / WINKEL“. Das widerspricht den Sammelangaben (Kanten ISO 13715 −0,1 … −0,3, ISO 2768-1 m,
  Ra 3,2). Mit dem Firmenformat entscheiden, ob die Werte in die Felder kommen oder der Vordruck entfällt. Ebenso fehlt
  die Benennung im Schriftfeld.
- Stufe-3-Hinweislagen sind nicht neu bewertet (Review Task 5, I-1/M10 zurückgestellt). Live sind sie unverändert.
- Kleinere Punkte aus dem Review der Nachbesserung E (M-2 Umhängen leeren, M-4 zwei Schnitte mit gleichem
  Buchstaben) sind mit der Fix-Welle nach dem Gesamtreview erledigt (siehe unten).

## Nutzerentscheidungen 28.11.2026

- **Stiftbohrung ohne eigene Rauheit.** `funktionen.yaml`: `stiftbohrung` ohne `rauheit` (auch nicht im `beleg`), Quelle
  „Nutzer 28.11.2026“. Passung H7 bleibt C und unbestätigt (`FUNKTION_UNBESTAETIGT: st: passung`). Bestehende Freigaben
  mit `stiftbohrung` melden jetzt `FUNKTIONEN_VERALTET` (Tabellenstand ≠ Freigabe), also neu freigeben. Damit entfallen
  an der SpannplatteZ „Ra 0,8“, `ANMERKUNG_KREUZT` und `RAUHEIT_NUR_EINE_INSTANZ` an st.
- **Rauheitsfeld statt Textzeile.** Rechts oben im Band über dem Schriftfeld ein Kasten 71 × 14 mm mit dem
  Rauheitssymbol (Grundsymbol, Feld a „Ra 3,2“, ohne Hinweislinie) und dem Hinweis „Alle Flächen ohne andere Angabe“
  (zwei Zeilen). Er ersetzt „Oberflächen ohne Angabe: Ra 3,2“. Die Sammelzeilen stehen links daneben, der Kasten
  beginnt an der ersten Zeile, ab der drei Zeilen höchstens 42 Zeichen haben; das Band wird bei den Referenzen nicht
  höher (SpannplatteZ 5, BuchseZ 7 Zeilen). Rahmen als Blattskizze mit Farbe Schwarz (Spike: Blattskizzen folgen dem
  Blattmaßstab und kämen sonst blau ins PDF). Grundsymbol statt „Bearbeitung verlangt“, weil Halbzeugflächen roh
  bleiben dürfen (Vorschlag, Nutzer entscheidet; siehe unten). Geometrie ohne SolidWorks in
  `swki/zeichnung/sammelfeld.py`, genutzt von Zeichnen, PDF-Prüfung (`sammel_pruefen`: Texte im Kasten, keine
  Sammelzeile darüber) und Zeichnungsprüfung. Spike: `spike-z1.md`, Nachtrag Rauheitsfeld.
  - Prüfung: Ein Rauheitssymbol ohne Kante mit Lage (Spitze) im Band ist die Sammelrauheit (Z-SAM-7: genau ein Symbol
    mit Feld a „Ra 3,2“ und der Hinweis), keine Merkmalsrauheit. Außerhalb des Bands bleibt es eine Rauheit ohne
    Merkmal (Z-TOL-4, hart). Die alte Textzeile genügt nicht mehr. Der Rückleser liest die Lage aller Rauheitssymbole
    und meldet ein freies Symbol auf dem Blatt nicht als `RUECKLESEN_UNVOLLSTAENDIG`. Den Regeltext von Z-SAM-7 („nahe
    dem Schriftfeld“) braucht es dafür nicht zu ändern.
- **Symbolnorm ISO 1302:2002** (entschieden). Mit ISO 21920-1 zeigt SolidWorks über jedem Symbol einen losen Strich.
- **R-Maß in der Einzelheit frei.** „R4,00“ in der Einzelheit Z wurde vom Rahmen der Einzelheit durchbrochen. Ursache:
  Hindernis der Radiuszahl war nur der Rahmen in der Elternansicht, nicht der eigene Rahmen in der Einzelheit
  (`zeichnen._radius_rahmen`). Die PDF-Prüfung übersah es, weil SolidWorks diesen Rahmen als Viereck (`qu`) ins PDF
  schreibt und `pruefe_pdf` nur Linien und Rechtecke las; jetzt zählen Vierecke mit (Test mit den Live-Zahlen). Am
  alten PDF findet die Prüfung den Befund jetzt (SpannplatteZ und Spannplatte).
- **Beschriftung „EINZELHEIT Z“ über der Ansicht** bleibt – *abgelöst am selben Tag:* „DETAIL Z“ (vergrößert) bzw.
  „AUSSCHNITT Z“ (Blattmaßstab), Abschnitt „Kurzschreibweise, Detail und Ausschnitt“. Die Lage über der Ansicht bleibt.

Offen: Ob das Grundsymbol (beliebiges Verfahren) oder „Bearbeitung verlangt“ (wie an den Merkmalsrauheiten) gelten
soll, entscheidet der Nutzer. Die Lage des Rahmens im PDF ist an den vier Referenzen (Blatt 1:1 und 1:2) nachgemessen,
nicht in einem Test; Blätter in 2:1 oder 5:1 sind ungeprüft.

Live 28.11.2026 nach den Entscheidungen (je Datei frisches SolidWorks 2025): `tests/live/test_live_zeichnen.py` 4/4,
`tests/live/test_live_zeichnung_pruefen.py` 6/6 grün, darunter neu `test_rauheitssymbol_ausserhalb_des_felds` (Symbol
der Kopie links oben aufs Blatt gesetzt: genau Z-SAM-7 „fehlt“ und Z-TOL-4 „überzählig, ohne Merkmal“). Restmeldungen
der SpannplatteZ jetzt nur `RAUHEIT_NUR_EINE_INSTANZ: t1 Ra 1,6`, `FUNKTION_UNBESTAETIGT: st: passung`,
`ANSICHT_DICHT`, `EINZELHEIT: t1`, `EINZELHEIT_NICHT_FUER: k1`, `LAUF_NICHT_BESTANDEN`; kein `ANMERKUNG_KREUZT`, kein
„Ra 0,8“ im PDF. BuchseZ, Buchse, Spannplatte unverändert bis auf das Rauheitsfeld. „R4,00“ steht in beiden
Spannplatten außerhalb des Rahmens der Einzelheit, nur die Hinweislinie kreuzt ihn. Das Rauheitsfeld steht rechts oben
im Band, schwarz, ohne Überlappung mit den Sammelzeilen; das Band ist so hoch wie vorher (Format und Maßstab gleich).

## Z1.4 – Zeichnungsprüfung (28.11.2026)

Plan `docs/superpowers/plans/2026-11-27-zeichnungsableitung-z14-pruefen.md`, Design §8 (Prüfen) und §10
(Negativfälle). Live-Test `tests/live/test_live_zeichnung_pruefen.py`.

Befehle:
- `swki zeichnung pruefen <spec> [--lauf N]` liest die von `swki zeichnen` gespeicherte SLDDRW schreibgeschützt zurück
  (`swki/zeichnung/rueckleser.py`, Ist-Modell `ist.py`). Danach prüft er sie gegen die Spec (Arbeitsdatei nach
  geprüfter Freigabe, wie `swki zeichnen`), den neu gerechneten Maßplan und den Regelkatalog (`pruefen.py`, rein, ohne
  SolidWorks). Der Bericht steht unter
  `protokolle/<spec>.lauf-<n>.zeichnung.pruefbericht.json`.
  - Kopfprüfung: Weicht die SHA-256 der Zeichnung von der Übergabe `zeichnung/zeichnung.json` ab, kommt
    `ZEICHNUNG_GEAENDERT` (Handänderung). Weicht der Maßplan ab, kommt `ZEICHNUNG_PLAN_VERALTET`; gelten die Werte
    aus `funktionen.yaml` nicht mehr wie bei der Freigabe, `FUNKTIONEN_VERALTET`. Das heißt nie „bestanden“, und das
    PDF wird dann verworfen.
  - Ändert das Rücklesen Teil oder Zeichnung (SHA vorher ≠ nachher), bricht der Befehl ab
    (`ZEICHNUNG_PRUEFUNG_AENDERT`).
  - Geschlossen wird nur, was das Öffnen geladen hat. Bleibt etwas offen, kommt `RUECKLESEN_NICHT_GESCHLOSSEN`.
- `swki durchlauf <spec> --zeichnung` zeichnet den letzten bestandenen Lauf (Teil-Prüfer bestanden), prüft die
  Zeichnung und gibt den fertigen Auftrag für den Agenten aus (`zeichnungspruefer_auftrag`). Es baut nicht neu.
- Agent `zeichnungspruefer` (`.claude/agents/zeichnungspruefer.md`, nur Read und Glob). Er bekommt Eingabe,
  freigegebene Spec, Prüfbericht, PDF/PNG und Regelkatalog, aber keine Bauprotokolle und keinen Maßplan als Maßstab. Sein
  Urteil liegt in `protokolle/<spec>.lauf-<n>.zeichnungspruefer.json`. Fehlt es, meldet `swki bericht`
  `ZEICHNUNGSPRUEFER_FEHLT` („Zeichnung ungeprüft“).

Regelkatalog `swki/wissen/zeichnungsregeln.yaml`:
- 25 Regeln für die neun Prüfungen aus Design §8.1: vollständig 2, überbestimmt 1, Toleranzen 6, Sammelangaben 7,
  Schriftfeld 3, Ansichten 3, Lesbarkeit 1, Gewinde 1, Drehteil 1.
- 24 Regeln sind hart. Nur Z-LES-1 (Lesbarkeit) ist ein Hinweis.
- Belegstärke: 10 × A, 10 × B, 5 × C.
- Herkunft: 17 × `norm`, 8 × `projekt` (Z-TOL-1, Z-TOL-2, Z-SAM-2, Z-SAM-4, Z-SAM-5, Z-SCH-2, Z-ANS-1, Z-GEW-1).
- Der Lader erzwingt: Eine harte Regel hat Beleg A/B oder `herkunft: projekt` mit Quelle (Nutzer bzw. Design und Datum).
  Alle fünf C-Regeln (Z-TOL-1, Z-SAM-4, Z-SAM-5, Z-SCH-2, Z-ANS-1) sind Projektregeln.

Meldungscode → Regel (`MELDUNG_REGEL` in `pruefen.py`):
- Die Meldungen der Übergabe (`swki zeichnen`) und des Rücklesers werden zu Mängeln der Regel, zu der sie gehören.
  `test_jeder_meldungscode_hat_regel` sammelt alle Codes aus `swki/zeichnung/*.py` über den Syntaxbaum.
- Ein unbekannter Code wird Mangel Z-VOLL-1 („unbekannte Zeichnungsmeldung“), nie still.

| Meldungen | Regel |
|---|---|
| `MASS_NICHT_DAUERHAFT`, `MASS_NICHT_GEPLANT`, `MASS_NICHT_GESETZT`, `MASS_OHNE_ANSICHT`, `ANGABE_*` (nicht gesetzt, ohne Ansicht/Hinweislinie/Achse, unbekannt, unvollständig), `RUECKLESEN_UNVOLLSTAENDIG` | Z-VOLL-1 |
| `ANGABE_DOPPELT`, `ANMERKUNG_DOPPELT`, `MASS_NICHT_GELOESCHT` | Z-VOLL-2 |
| `TOLERANZ_NICHT_GESETZT`, `TOLERANZ_OHNE_MASS`, `TOLERANZ_MEHRDEUTIG`, `FORM_LAGE_IT_OHNE_TABELLE`, `FUNKTION_UNBEKANNT` | Z-TOL-1 |
| `RAUHEIT_NICHT_GESETZT`, `RAUHEIT_NUR_EINE_INSTANZ` | Z-TOL-4 |
| `FORM_LAGE_NICHT_GESETZT`, `FORM_LAGE_NUR_EINE_INSTANZ` | Z-TOL-5 |
| `BEZUG_NICHT_GESETZT` | Z-TOL-6 |
| `SAMMELANGABE_FEHLT`, `SAMMELANGABEN_NICHT_GESETZT` | Z-SAM-1 (Zeile der Sammelrauheit: Z-SAM-7) |
| `EINZELHEIT_BUCHSTABE`, `SCHNITT_BUCHSTABE` | Z-ANS-2 |
| `BEZUG_OHNE_KANTE`, `MITTELLINIE_NICHT_GEZEICHNET` | Z-ANS-1 |
| `ANMERKUNG_KREUZT`, `ANMERKUNG_ZU_NAH`, `ANGABE_ZU_NAH`, `ANSATZ_NICHT_FREI`, `LESBARKEIT`, `LESBARKEIT_UNGEPRUEFT`, `SCHRAFFUR_UNGELESEN`, `ANMERKUNG_NICHT_UMGEHAENGT`, `MASSE_NICHT_ANGEORDNET`, `HILFSLINIE_NICHT_MITTELLINIE`, `SAMMELANGABE_UEBERLAUF`, `ANSICHTEN_ENG` (seit 04.12.2026) | Z-LES-1 (Hinweis); Überlauf der Sammelrauheit: Z-SAM-7 |
| `FUNKTION_UNBESTAETIGT`, `LAUF_NICHT_BESTANDEN`, `ANSICHT_DICHT`/`_VOLL`, `EINZELHEIT*` (Ansichtswahl), `ANSICHT_GERATEN`, `ANSICHT_NICHT_GELOESCHT`, `SCHNITT_NICHT_*`, `RUECKLESEN_NICHT_GESCHLOSSEN`, `ZEICHNUNG_GEAENDERT`, `ZEICHNUNG_PLAN_VERALTET`, `PDF_VERWORFEN` | nur Bericht, mit Begründung (`NUR_BERICHT`); Kopfmeldungen setzen bestanden False |

Live 28.11.2026 (frisches SolidWorks 2025): `swki zeichnung pruefen <spec> --lauf 1` auf den Läufen der Stufe 4
(`<arbeitsordner>/Z1S4-spz`, `Z1S4-bz`, `Z1S4-stil`). Teil- und Zeichnungs-SHA waren vorher und nachher gleich.
`GetDocuments` war vorher und nachher leer.

| Zeichnung | Ergebnis | Mängel und Hinweise |
|---|---|---|
| SpannplatteZ | nicht bestanden | 2 × Z-TOL-4 aus `RAUHEIT_NUR_EINE_INSTANZ` (t1 Ra 1,6; st Ra 0,8), Hinweis Z-LES-1 (`ANMERKUNG_KREUZT` st Ra 0,8) |
| BuchseZ | bestanden (seit der Fix-Welle: nicht bestanden, Z-SCH-1 Schriftfeld, s. u.) | – |
| Spannplatte (Stufe 3) | bestanden (seit der Fix-Welle: nicht bestanden, Z-SCH-1 Schriftfeld, s. u.) | – |

- Die Prüfberichte liegen unter `protokolle/<spec>.lauf-1.zeichnung.pruefbericht.json` neben den Arbeits-Specs der
  drei Läufe. Diese Specs liegen im Scratchpad der Sitzung, nicht im Repo; die Berichte sind also temporär.
- SpannplatteZ ist nicht bestanden, weil die Regel hart bleibt: Eine Rauheit an nur einer von n Instanzen ist ein
  Mangel (Vorschlag Stufe 4, Entscheidung des Nutzers offen). Der Rückleser selbst verursacht keinen harten Mangel.
- Nachweise zur Nachbesserung 4b (Commits c16a541, 3c9676d):
  - Alle sechs Anforderungen der SpannplatteZ hängen an einer Kante mit Merkmal: Ra 0,8 → st, ▱ 0,02 → f1,
    „2 ד // 0,05 A → t1, Bezüge A und B → f1, Ra 1,6 → t1. Es gibt kein „ohne Merkmal“ und kein
    `RUECKLESEN_UNVOLLSTAENDIG`, die Meldungen des Rücklesers sind in allen drei Läufen leer.
  - BuchseZ: Die vier linearen Ø-Maße im Längsschnitt (Präfix `<MOD-DIAM>`, Ø50, Ø32 k6, Ø20 H7, Ø30) haben lesbare
    Hilfslinien, `verdeckt` ist bestimmt (False).
  - Einzelheit Z (Tasche 50 × 30 mit R4) in SpannplatteZ und Spannplatte: 50 und 30 sind nicht verdeckt, die gedachte
    Ecke wird erkannt. Die Prüfung `ansichten` ist ok, es gibt keinen Z-ANS-1. Das R4-Maß selbst hat `verdeckt` None
    (Radiusmaß, bekannte Grenze).
  - Kein lineares Maß hat `verdeckt` None.
  - Eine Eigenschaft „Blatt“ gibt es nicht. Das Schriftfeld-Feld Blatt ist deshalb „nicht geprüft“ (Prüfung
    `schriftfeld` ok None, zusammen mit dem Hinweis Eigentümer leer). Vor der Nachbesserung stand „Blatt: 1/1“ im Ist,
    das hatte der Rückleser selbst gesetzt (M5).
- `tests/live/test_live_zeichnung_pruefen.py` sichert diese Nachweise für SpannplatteZ und BuchseZ zu (Merkmal je
  Anforderung, lineare Ø-Maße, `ansichten` und `ueberbestimmt` ok, Blatt „nicht gelesen“). Die Stufe-3-Spannplatte
  ist nur über die CLI gelaufen, nicht im Test. Ganze Datei über `tests\live_einzeln.py --zeit 1500` auf frischem
  SolidWorks: 5/5 „OK“. Davon ist der Sammelnotiz-Fall ein xfail (siehe unten); `live_einzeln` zeigt einen xfail als
  „OK“ an. *(Stand vor dem Gesamtreview; seither echt grün, Abschnitt „Gesamtreview“.)*

Negativfälle live (Kopie der Zeichnung im Laufordner per COM verändert und gespeichert, geprüft über dieselbe Kette
wie `swki zeichnung pruefen`). Verglichen wird mit dem Bericht des unveränderten Originals. Teil und Original-Zeichnung
haben vor und nach der Prüfung dieselbe SHA.

| Kopie | Manipulation | neue Mängel (genau diese) |
|---|---|---|
| SpannplatteZ | Maß 27 (Kabelnut k1) gelöscht | Z-VOLL-1 k1 „fehlt: 27 (k1)“ |
| | Bohrungsangabe „2 × Ø8 H7 Ⓔ“ → H8 | Z-VOLL-1 st „fehlt: Angabe 2 × Ø8 H7 Ⓔ – 15 tief“ (seit dem Gesamtreview: Z-TOL-1 st) |
| | „ <MOD-EP>“ (Ⓔ) an 150 ±0,02 | Z-TOL-2 st „150: Ⓔ an einem Maß ohne Passung“ |
| | Notiz „ISO 2768-mK“ | Z-SAM-3 „verboten: ISO 2768-mK“ |
| | Eigenschaft Benennung geleert | Z-SCH-1 „Pflichtfeld Benennung leer (Eigenschaft Benennung)“ |
| BuchseZ | Ø20: Passung H7 → H8 (`SetFitValues`) | Z-TOL-1 f1 „Ø20: Toleranz H8 statt H7“ |
| SpannplatteZ | Sammelangaben-Notiz per `SetPosition2` unter das Blatt (y = −50 mm) | **keiner** (Befund, xfail; seit dem Gesamtreview: Z-SAM-1) |

- Abweichungen vom Plan (Task 6, Step 1):
  - **Passung H7 → H8 an der SpannplatteZ** ergibt Z-VOLL-1, nicht Z-TOL-1. Die Passung der Stiftbohrung steht nur in
    der Bohrungsangabe (Plan-Quelle `angabe`, kein Maß mit Passung). Angaben werden über den Textanfang abgeglichen
    (Entscheidung 1). Der Mangel ist hart und dem Merkmal st zugeordnet, der Text nennt das Soll H7.
  - Für Z-TOL-1 an einem Passmaß deshalb eine zweite Kopie, die BuchseZ (Ø20 H7, Zeichnungsmaß).
  - Ob eine falsche Passung in einer Bohrungsangabe als Z-TOL-1 gemeldet werden soll: Vorschlag – Nutzer entscheidet.
- **Befund Sammelangabe außerhalb des Blatts:** Die Prüfung meldet nichts. Der Rückleser liest Text, keine Lage, und
  `pruefe_sammelangaben` prüft nur den Text. Die Lage auf dem Blatt prüft nur `swki zeichnen` am PDF
  (`SAMMELANGABE_FEHLT` → Z-SAM-1, `SAMMELANGABE_UEBERLAUF` → Z-LES-1).
  - Im CLI-Weg hält eine solche Handänderung nur die Kopfprüfung auf (`ZEICHNUNG_GEAENDERT`, SHA ≠ Übergabe), keine
    Regel.
  - Der Test `test_sammelnotiz_ausserhalb_des_blatts` endet als xfail, solange kein Mangel entsteht. Er erwartet Z-SAM-1.
- „Geschlossene Kette“ (Z-UEB-1) und „Maß an verdeckter Kante“ (Z-ANS-1) sind nur Unit-Tests
  (`tests/zeichnung/test_pruefen_masse.py`).
  - `swki zeichnen` erzeugt keines von beiden.
  - Die Regeln sind reine Funktionen über das Ist und dort getestet.
  - Live gezeigt ist der Anteil des Rücklesers: Bezugspunkte, Richtung und `verdeckt` sind für jedes lineare Maß
    bestimmt, `ueberbestimmt` und `ansichten` sind auf den drei Referenzen ok.
  - Ein Live-Negativfall bräuchte ein per COM neu gesetztes Maß an einer Kette bzw. einer verdeckten Kante. Das ist
    nicht gemacht.

Grenzen:
- Gelesen wird nur das aktuelle Blatt. Hat eine Zeichnung mehrere Blätter, kommt `RUECKLESEN_UNVOLLSTAENDIG`.
- Merkmal einer Angabe ist das Feature der angehängten Kante (über die Nachbarflächen), nicht die Fläche. Eine Kante
  zwischen zwei Merkmalen ergibt „a/b“ und deckt genau einen Plan-Eintrag. Ohne Merkmal ist eine Angabe nie ein Joker,
  sondern überzählig.
- Die Instanzzahl der Rauheit kennt die Prüfung nur aus der Übergabe (`RAUHEIT_NUR_EINE_INSTANZ`). Das Rauheitssymbol
  hat kein „n ד wie der Toleranzrahmen.
- Z-DRE-1 an Linearmaßen des Längsschnitts: Dort kommt Ø als Präfix `<MOD-DIAM>`, und der Rückleser liest die Maßart
  aus dem Präfix (`rueckleser.massart`). Fehlt dort das Ø, ist das Maß eine Länge. Laut Code (nicht live) kommt dann
  Z-VOLL-1 „fehlt: Ø…“ und Z-VOLL-2 „überzählig“, nicht Z-DRE-1. Hart bleibt es trotzdem.
- `verdeckt` gibt es nur für lineare Maße. Ø-, R- und Winkelmaße haben None und werden nicht als Mangel gezählt; die
  Darstellung beurteilt der Zeichnungsprüfer.
- Die Lage von Anmerkungen und Sammelangaben prüft nur das PDF aus `swki zeichnen`, nicht der Rückleser (Befund oben).
- Überbestimmung gilt je Ansicht und Richtung (Entscheidung 2). Maße verschiedener Ansichten gelten als unabhängig, das
  steht als Hinweis in der Prüfung `ueberbestimmt`.

Vorschläge – Nutzer entscheidet (Plan „Entscheidungen“):
1. **Abgleich Ist ↔ Plan** als Multimenge je (Ist-Art, Wert auf 0,01 mm), unabhängig von der Ansicht. Angaben werden je
   Merkmal der Hinweislinie mit ganzem Text abgeglichen (seit dem Gesamtreview), Zusätze („4 × “, „ (= 120)“) exakt
   verglichen.
2. **Überbestimmt** je Ansicht und Richtung als Maßgraph. Hilfsmaße in Klammern schließen eine Kette ohne Mangel.
3. **Schriftfeld:** acht Pflichtfelder nach ISO 7200, Zuordnung zu den Eigenschaften in `config/standard.yaml`
   (`zeichnung.schriftfeld`).
   - Eigentümer leer ist nur ein Hinweis bis Z1.5.
   - „Freigegeben“ bleibt leer.
   - Dokumentart „Einzelteilzeichnung“ als Hausregel.
   - Blatt nicht geprüft, solange keine Eigenschaft da ist.
4. **Lesbarkeit** (Z-LES-1) ist nur ein Hinweis. Die PDF-Prüfung bekommt die gelegten Toleranzrahmen mit.
5. **Maßstab aus der Vorzugsreihe** nach ISO 5455 für Blatt und Einzelheit.
6. **Lesart von `durchlauf --zeichnung`:** zeichnet und prüft den letzten bestandenen Lauf, baut nicht neu. Das
   Teil-Prüfer-Urteil ist Voraussetzung für `swki zeichnen`, deshalb kann ein Aufruf nicht bauen, prüfen und zeichnen.

### Urteile des Agenten `zeichnungspruefer` (28.11.2026, Lauf 1 der Referenzen, Urteil unverändert abgelegt)

Beide Urteile lauten „maengel“. Der Agent findet, was die Maschine nicht sieht: Die Maschine vergleicht die Zeichnung mit
dem **Maßplan**, der Agent mit der **Spezifikation**. Fehlt ein Maß schon im Maßplan, bemerkt es nur der Agent.

| Zeichnung | Mängel (Regel) | Herkunft |
|---|---|---|
| BuchseZ | Benennung nicht im Schriftfeld, Dokumentart nirgends auf dem Blatt (Z-SCH-1) | Vorlage SW 2025 → Z1.5; seit der Fix-Welle auch maschinell |
| SpannplatteZ | Radius R20 des Nutbogens und Lage des auslaufenden Schenkels fehlen (Z-VOLL-1, k1) | Maßplan Stufe 2 |
| | Kernlochtiefe 12 fehlt, nur „M6 – 10 tief“ (Z-GEW-1, g1/m1) | Bohrungsangabe Stufe 3 |
| | 16 + 4 = 20 über Seitenansicht und Schnitt geschlossen (Z-UEB-1, k1) | Maßplan Stufe 2 (Kette über Ansichten) |
| | Nutlage doppelt: 27 (Hauptansicht) und 24 + 6/2 (Seitenansicht) (Z-VOLL-2, k1) | Maßplan Stufe 2 |
| | Rechte Tasche (Spiegelung s1) ohne „2 ד bzw. Symmetriekennzeichen (Z-VOLL-1, s1) | Maßplan Stufe 2/3 |
| | Benennung/Dokumentart wie bei der Buchse (Z-SCH-1) | Z1.5 |

Hinweise des Agenten u. a.: Fasenmaße der Buchse als senkrechte Maße schwer lesbar (besser Hinweislinie), zwei
Nachkommastellen überall (Vorschlag: ohne Nachkommanullen), Passflächen ohne eigene Rauheit (Spec verlangt keine).
Die Maßplan-Lücken sind Folgearbeit (nicht Teil von Stufe 4/Z1.4); die maschinelle Prüfung wird sie erst finden, wenn sie
auch gegen die Spec statt nur gegen den Maßplan prüft (Vorschlag: Ketten über Ansichten, Kernlochtiefe aus `tiefe` ≠
`gewindetiefe`, Radien aller Bögen).

## Gesamtreview Z1.3 Stufe 4 + Z1.4 – Fix-Welle (28.11.2026)

Befund `c2cb853..2013662`, eine Fix-Welle:
- **C1** `funktionen_veraltet` (`swki/spec/freigabe.py`): die aufgelösten Anforderungen in `freigabe.json` gegen die
  heutige Auflösung der freigegebenen Kopie (Mehrfachmenge ohne Feature-ID; fehlt der Schlüssel: keine). `swki zeichnen`
  bricht mit `FUNKTIONEN_VERALTET` ab, `swki zeichnung pruefen` setzt es als Kopfmangel.
- **I1** `zeichnung pruefen` nimmt die Arbeitsdatei und prüft die Freigabe (wie `zeichnen`); eine Bauweg-Umbenennung
  nach der Freigabe macht den Plan nicht mehr „veraltet“.
- **I2** `swki bericht`: Zeichnung im letzten Lauf ohne Prüfbericht → `ZEICHNUNG_PRUEFBERICHT_FEHLT`, „Zeichnung ungeprüft“.
- **I3/M4** Bohrungs- und Gewindeangaben je Merkmal der Hinweislinie, ganzer Text: nur die Toleranz anders → Z-TOL-1
  („H8 Ⓔ statt H7 Ⓔ“), sonst „weicht ab“ (Z-VOLL-1); eine Angabe an fremder Hinweislinie fehlt am Soll-Merkmal (Z-VOLL-1)
  und ist dort überzählig (Z-VOLL-2); passender Text ohne angehängte Kante → `RUECKLESEN_UNVOLLSTAENDIG` (Z-VOLL-1).
- **I4** `swki zeichnen` ohne Extra pdf: `SAMMELANGABE_FEHLT … ungeprüft – pymupdf fehlt` statt ImportError.
- **(a)** Jeder Schnitt bekommt den nächsten freien Buchstaben; zwei gleiche Schnittbezeichnungen sind Z-ANS-2.
- **(b)** Umhängen einer Anmerkung leert die gewählte Lage; scheitert es zum Ort der besten Runde, verfällt deren Lage.
- **(c)** Lage der Sammelangaben: der Rückleser liest `IAnnotation.GetPosition` je Notiz (`IstAngabe.lage`); jede Notiz
  mit einer Sammelzeile steht mit ihrem Ankerpunkt im Band über dem Schriftfeld (±1 mm), sonst Z-SAM-1 … bzw. Z-SAM-7.
- **M2** Position und Koaxialität (Ø-Zone, theoretisch exakte Maße fehlen): `FORM_LAGE_NICHT_UNTERSTUETZT` (Z-TOL-5),
  `validieren` meldet sie als Hinweis art `zeichnung`.
- **M3** Rückleser: beide Passungswerte gesetzt → „H7/g6“ (an einer Bohrung mit H7 ein Z-TOL-1).
- **Schriftfeld (Controller)** Ein gesetztes Pflichtfeld muss mit seinem Wert im Schriftfeld des PDFs stehen (ganzes
  Wort, Mehrfachmenge), sonst Z-SCH-1 „nicht auf dem Blatt“; ohne PDF nicht geprüft. Die SW-2025-Vorlage zeigt
  BENENNUNG und die Dokumentart nicht: die Referenzen fallen damit durch, bis das Schriftfeld des Nutzers kommt (Z1.5).

Live 28.11. (frisches SolidWorks): `tests/live/test_live_zeichnung_pruefen.py` 5/5 grün, auch
`test_sammelnotiz_ausserhalb_des_blatts` (vorher xfail; jetzt genau ein neuer Mangel Z-SAM-1); im Negativfall der
Spannplatte Z ist H7 → H8 im Hinweis jetzt Z-TOL-1 an st. Die Buchse Z liest H7 an Ø20 ohne Wellenwert (M3 ohne
Fehlalarm). `swki zeichnung pruefen --lauf 1` auf den drei Referenzen: Kopf ok, alle nicht bestanden durch Z-SCH-1
Benennung und Dokumentart „nicht auf dem Blatt“; die Spannplatte Z hat dazu wie bisher RAUHEIT_NUR_EINE_INSTANZ (t1, st,
Z-TOL-4). Teil- und Zeichnungs-SHA unverändert.

Kurzreview der Fix-Welle (28.11.), bewusst so gelassen bzw. offen:
- Eine Freigabe ohne gespeicherten Tabellenstand (vor Z1.1, 17.11.) bei Specs mit `funktion` gilt als
  `FUNKTIONEN_VERALTET`: Die Tabellenwerte sind dann nie freigegeben worden, also neu freigeben. Praktisch betrifft das
  keine Spec, weil `funktion` erst mit Z1.1 kam.
- Schriftfeld am PDF: Werte, die die Vorlage umbricht oder anders formatiert (Datum), würden als „nicht auf dem Blatt“
  gemeldet; kurze Werte könnten eine fremde Zeile treffen. Mit dem Firmenschriftfeld (Z1.5) nachschärfen.
- Lage der Sammelangaben: Jede Hinweisnotiz mit „Ra 3,2“ muss im Band stehen (seit 28.11.: der Hinweis des
  Rauheitsfelds und die Spitze des Symbols). Geprüft wird nur der Ankerpunkt, also links oben; bei anderer
  Textausrichtung passt das nicht. `_angaben_abgleich` läuft doppelt. Alles Minor.

## Z1.5 vorgezogen – Krampe-Format (28.11.2026)

Nutzerentscheidung 28.11.2026, wörtlich „Ja, in die Felder“: Mit dem Firmenformat stehen die Sammelangaben in den
Feldern des Krampe-Schriftfelds statt im Band über dem Schriftfeld und im Rauheitsfeld.

**Herkunft des Formats.** `Krampe Blatt1 420x297.slddrt` (A3 quer, SW 2025) wurde aus einer Kopie der Nutzerzeichnung
`Auspresscheibe.SLDDRW` per `ISheet.SaveFormat` herausgespeichert. Das Original blieb ungeöffnet. Ablage:
`<arbeitsordner>/vorlagen/krampe_sw2025/`. Am PDF der Vorschau vermessen (Linien und Bild über pymupdf):

- Zeichenfeld wie ISO 5457 (links 20 mm, sonst 10 mm).
- Schriftfeld 180 × 63 mm rechts unten (SW-Standard: 180 × 55).
- Logo 50 × 21,9 mm über dem rechten Rand des Schriftfelds (A3 quer: x 359–409, y 73,9–95,8).
- Feldraster je Zelle, z. B. Allgemeintoleranz 40 × 9 mm, Bemerkung 70 × 9 mm, Härtetiefe 30 × 9 mm.

Alles steht als Code-Konstante mit Quelle in `swki/zeichnung/formatsatz.py`. Die Felder sind `$PRPSHEET`-Verknüpfungen,
zeigen also **Eigenschaften des Teils**. „Dokumentenart: Einzelteilzeichnung“ und „Krampe Werkzeuge“ sind Aufdruck.

**Konfiguration.** `config/rechner.yaml`: `zeichnung_formatsatz: krampe` und `zeichnung_formatsaetze: {krampe: {A3quer:
…}}`; `zeichnung` (SW-Standardformate) bleibt der Rückfall ohne Formatsatz. Dokumentiert in
`config/rechner.beispiel.yaml`. Fehlt im Satz das Format, das die Layoutwahl will (A4, A4 quer), nimmt `swki zeichnen`
mit gleichem Maßstab das nächstgrößere vorhandene und meldet `FORMAT_ERSATZ: A4 → A3quer` (Hinweis, kein Mangel).
Das Layout kennt Schriftfeld und Logo als belegte Fläche (Freiflächen: über dem Logo volle Breite, über dem
Schriftfeld links vom Logo, links vom Schriftfeld). Die Reserve für das Band (`sammelhoehe_mm`) entfällt.

**Feldabbildung** (`toleranzangaben.schriftfeld_soll`/`schriftfeld_werte`, Regel wie im Band):

| Feld (Eigenschaft) | Wert | Regel | BuchseZ | SpannplatteZ |
|---|---|---|---|---|
| Titel/ Benennung (`Benennung`) | `eigenschaften.Benennung`, sonst `name` | Z-SCH-1 | Führungsbuchse | Spannplatte |
| Zeichnungsnummer | seit 04.12.: `zeichnungsnummer`, sonst `eigenschaften.Zeichnungsnummer`, sonst `name` ohne Auftragspräfix; Eigenschaft der Zeichnung | Z-SCH-1 | BuchseZ | SpannplatteZ |
| Erstellt durch (`Konstrukteur`) | „swki“ | Z-SCH-1 | swki | swki |
| Ausgabedatum (`DateCompleted`) | Baudatum (s. u.); seit 04.12. Zeichnungsdatum (Eigenschaft der Zeichnung) | Z-SCH-1 | 28.11.2026 | 28.11.2026 |
| Werkstoff (`Material`) | `material` (wie bisher); seit 04.12. `werkstoff`, sonst `material`, Eigenschaft der Zeichnung | – (seit 04.12. Z-SAM-5) | 1.7131 | 1.0503 |
| Allgemeintoleranz | „ISO 2768-m:1989“ (bis 28.11. „ISO 2768-1:1989 – m“) | Z-SAM-1 | ✓ | ✓ |
| Oberfläche (allg.) (`Oberflächengüte`) | „Ra 3,2“ | Z-SAM-7 | ✓ | ✓ |
| Werkstückkanten ISO 13715 | „−0,1 … −0,3“ | Z-SAM-6 | ✓ | ✓ |
| Bemerkung | „ISO 8015:2011; Zeichnung maßgebend“ (bis 28.11. „Tolerierung ISO 8015:2011; Maßgebend ist die Zeichnung“) | Z-SAM-2, Z-SAM-4 | ✓ | ✓ |
| Wärmebehandlung / Oberflächenbehandlung | Verfahren (+ Temperatur/Dauer, „vor dem Schleifen“, Schicht) | Z-SAM-5 | Einsatzhärten / – | – |
| Härte | Härte, Kernhärte | Z-SAM-5 | 60 ± 2 HRC | – |
| Härtetiefe CHD/ NHD | Art, Maß, Grenzhärte außer Regelfall | Z-SAM-5 | CHD 0,8 +0,4 | – |
| Halbzeug | Art, Norm, Lieferzustand | Z-SAM-5 | Rund EN 10060 | Flach EN 10058 |
| Rohmaß | Maße (× statt x, Ø beim Rundstab), Toleranz | Z-SAM-5 | Ø55 | 120 × 20 |

Mehrere Behandlungen stehen je Feld mit „; “ getrennt. Ein Test sichert, dass jedes Wort der bisherigen Sammelzeile in
genau einem Feld landet (Kernhärte, „vor dem Schleifen“, Schicht, Halbzeug-Toleranz und -Zustand).
Die Halbzeugzeile ist so aufgeteilt: Art, Norm und Zustand beschreiben das Halbzeug, Maße und Toleranz das Rohmaß.
`EN 10060` bezeichnet den Durchmesser mit der bloßen Zahl, im Feld „Rohmaß“ steht deshalb „Ø55“.
Tolerierungsgrundsatz und „Maßgebend“ haben kein eigenes Feld und stehen in der Bemerkung.
Leer bleiben (keine Daten in der Spec, offen beim Nutzer):

- Techn. Ref. (Wz-Nr.) Art. Nr.
- Dokumentenstatus
- Kunde/ Projekt
- Pos., Stück
- Änd.
- Masse
- Genehmigt von – bleibt bis zur Abnahme leer (Z-SCH-2)

**Bauen.** `swki bauen` schreibt die Feldwerte als Teil-Eigenschaften (`compiler.eigenschaften.schriftfeld_eigenschaften`,
nur Eigenteile über `baue_teil_dokument`, nicht Normteile); Eigenschaften der Spec gehen vor. Die Freigabe-Prüfsumme
ist nicht berührt (keine neuen Spec-Felder; seit 28.11. gibt es `behandlung[].temperatur`/`dauer`, beide nur in der
Prüfsumme, wenn vorhanden); die Teil-SHA ändert sich nur durch den Bau selbst. Läufe, die vor der Kurzschreibweise
gebaut wurden, tragen die alten Feldwerte im Teil: `zeichnen` und Prüfung melden dann `SCHRIFTFELD_WERT_FEHLT`, also
neu bauen.
`swki bestand abgleich` zählt die Feldwerte weder als neu noch als fehlend, eine Handänderung bleibt eine Änderung.

**Ausgabedatum = Baudatum (Abweichung; seit 04.12.2026 erledigt: Zeichnungsdatum, siehe „Schriftfeld aus der Zeichnung“
unten).** Das Feld zeigt `DateCompleted` **des Teils**. `swki zeichnen` darf das Teil
nicht ändern und speichern; das Zeichnungsdatum kann deshalb nicht dort stehen. Weglassen hätte Z-SCH-1 gebrochen
(Ausgabedatum ist Pflichtfeld). Es steht das Datum des Baus.

**Zeichnen.** `swki zeichnen` liest die Teil-Eigenschaften nur. Fehlt eine, weil der Lauf vor dem 28.11.2026 gebaut
wurde, meldet es `SCHRIFTFELD_EIGENSCHAFT_FEHLT: <name>` (Z-SCH-1) statt still leer zu lassen. Mit Krampe-Format
entfallen Band, Sammelnotiz und Rauheitsfeld; mit SW-Standardformat bleibt alles wie bisher.

**Einpassen (seit der Kurzschreibweise nur noch Rückfall).** Mit der Schreibweise bis 28.11. waren mehrere Werte in der
Schrift des Formats breiter als ihr Feld (Sonde 28.11., `GetExtent`):

| Feld | Text | Feld | Format-Schrift |
|---|---|---|---|
| Bemerkung | 90,7 mm | 70 mm | 2,5 mm |
| Härtetiefe | 52,7 mm | 30 mm | 2,5 mm |
| Allgemeintoleranz | 44,1 mm | 40 mm | 3,5 mm |
| Wärmebehandlung | 51,7 mm | 50 mm | 2,5 mm |

Zweizeilige Werte (Zeilenumbruch in der Eigenschaft) rendert SolidWorks, sie laufen aber unten aus der Zelle, weil die
Notiz an ihrer Oberkante hängt. `swki zeichnen` verkleinert deshalb nur in dieser Zeichnung die Schrift der
betroffenen Feldnotiz: erst die Höhe bis 1,8 mm (so klein schreibt das Format selbst „Kunde/ Projekt“), dann den
Breitenfaktor bis 0,7. Die `.slddrt` bleibt unverändert. Jede Änderung meldet `SCHRIFTFELD_EINGEPASST` (nur Bericht).
Was danach noch übersteht, meldet `SCHRIFTFELD_UEBERLAUF` (Mangel der Feldregel).

Gemessen wird mit `INote.GetExtent` vor der Änderung. Das PDF taugt dafür nicht: Es schneidet Text jenseits der
Blattkante ab, die Bemerkung maß dort 80 statt 91 mm. Ergebnis live:

| Feld | Schrift | betrifft |
|---|---|---|
| Bemerkung | 2,5 → 1,85 mm | alle vier Referenzen |
| Allgemeintoleranz | 3,5 → 2,95 mm | alle vier Referenzen |
| Wärmebehandlung | 2,5 → 2,3 mm | BuchseZ |
| Härtetiefe | 2,5 → 1,8 mm, Breitenfaktor 0,72 | BuchseZ |

Alle Werte stehen danach im eigenen Feld.

**Prüfen (Z1.4).** Die Übergabe `zeichnung.json` nennt den Formatsatz (`formatsatz`). Die Prüfung nimmt ihn von dort,
nicht aus der aktuellen Konfiguration. Mit Feldern gilt:

- Soll aus der Spec (`schriftfeld_soll`), Ist aus dem PDF-Text der jeweiligen Zelle (`formatsatz.feldzeilen`, ohne die
  Feldbeschriftung). Nie wird die Teil-Eigenschaft mit sich selbst verglichen.
- Ein Wert im falschen Feld, ein leeres Feld, Zusatztext im Feld (der ganze Feldtext muss stimmen: „Ø55“ steckt
  auch in „Ø550“) oder eine Zeile, die aus ihrer Zelle ragt, ist ein Mangel der Feldregel (Z-SAM-1/2/4/5/6/7 bzw.
  Z-SCH-1). Z-SAM-3 prüft Notizen und Feldtexte.
- Pflichtfelder: Benennung, Zeichnungsnummer und Ersteller gleich dem Soll; Ausgabedatum ein Datum; Dokumentart und
  Eigentümer als Aufdruck; Blatt „n/m“; „Genehmigt von“ leer (Z-SCH-2). Der Eigentümer ist damit kein Hinweis mehr.
- Ein freies Rauheitssymbol ist ohne Band nie die Sammelrauheit (Z-TOL-4).
- Ohne PDF: Sammelangaben und Schriftfeld nicht geprüft (ok None). `bestanden` bleibt dann wie bei jeder nicht
  prüfbaren Prüfung True; der Bericht nennt beide unter `nicht_geprueft`.
- Der Rückleser liest die Feldnotizen des Formats als Hinweise auf dem Blatt (mit Lage). Ein PDF-unabhängiger Weg
  für die Feldprüfung (und für Negativfälle an einer Kopie) wäre möglich, ist aber nicht gebaut.
- Neue Codes: `SCHRIFTFELD_WERT_FEHLT`, `SCHRIFTFELD_UEBERLAUF` (Regel in Klammern am Ende), `SCHRIFTFELD_EIGENSCHAFT_FEHLT`
  (Z-SCH-1), `FORMAT_ERSATZ` und `SCHRIFTFELD_EINGEPASST` (nur Bericht).

Die Regeltexte in `zeichnungsregeln.yaml` verlangen das Band nicht und bleiben unverändert.

**Live 28.11.2026** (je Datei frisches SolidWorks 2025):

- `tests/live/test_live_zeichnen.py` 5/5: Buchse, Spannplatte, SpannplatteZ, BuchseZ mit Krampe-Format, dazu BuchseZ im
  SW-Rückfall. Ablage `Z1-STUFE1`, `Z1-STUFE4`, `Z1-STUFE4-SW`.
- `tests/live/test_live_zeichnung_pruefen.py` 8/8.
- Endstand (Prüfung des ganzen Feldtexts, Vorbedingung `_krampe_noetig`) in einem Durchgang erneut: 5/5 und 8/8.
- Im ersten Durchgang scheiterten die zwei Krampe-Fälle an einer zu strengen Testannahme („kein Hinweis mit
  ISO 2768“): Der Rückleser liest die Feldnotizen des Formats als Hinweise auf dem Blatt. Der Test prüft jetzt nur,
  dass keine Sammelnotiz des Bands dasteht.
- **BuchseZ besteht die Zeichnungsprüfung.** Buchse und Spannplatte (Stufe 3) bestehen ebenfalls; `test_zeichnen` ruft
  jetzt `swki zeichnung pruefen` mit auf.
- **SpannplatteZ** hat nur noch den harten Mangel Z-TOL-4 (Ra 1,6 an einer von zwei Taschen, offene
  Nutzerentscheidung).
- Restmeldungen: `SCHRIFTFELD_EINGEPASST` wie oben, kein `SCHRIFTFELD_UEBERLAUF`, kein `SCHRIFTFELD_WERT_FEHLT`
  (Stand vor der Kurzschreibweise; seitdem kein `SCHRIFTFELD_EINGEPASST` mehr, siehe „Kurzschreibweise, Detail und
  Ausschnitt“).
- `FORMAT_ERSATZ` kam an den Referenzen nicht vor: Alle wollten ohnehin A3 quer.
- Bildbefund (PDF als PNG, Schriftfeld vergrößert): alle gefüllten Felder lesbar, kein Text über einer Feldlinie.
  Ansichten liegen weder auf Logo noch auf Schriftfeld. Das Blatt ist sonst wie bisher.
- Rückfall BuchseZ unverändert: Band, Rauheitsfeld, SW-Schriftfeld.

**Was fehlt.**

- A4 und A4 quer im Krampe-Format: liefert der Nutzer nach. Bis dahin A3 quer mit `FORMAT_ERSATZ` (nur per Unit-Test
  gezeigt). Blätter in 2:1 oder 5:1 mit Krampe-Format sind live ungeprüft.
- Die Live-Tests setzen `zeichnung_formatsatz: krampe` in der `config/rechner.yaml` des Rechners voraus und sagen das
  klar (`_krampe_noetig`); der Hauptordner hat die Schlüssel noch nicht.
- Die eingepasste Schrift (seit der Kurzschreibweise nur noch Rückfall) ist am PDF belegt. Ob sie nach dem
  Wiederöffnen der SLDDRW erhalten ist, ist ungeprüft:
  Sie wird mit der Zeichnung gespeichert; ob SolidWorks das Blattformat beim Öffnen aus der .slddrt neu lädt, ist offen.
- Werkstoff zeigt die Eigenschaft `Material` (Werkstoffnummer). `$PRPSHEET:"SW-Material"` und `"SW-Mass"` lösen am Teil
  leer auf (Sonde), deshalb bleibt die Masse leer. Eine verknüpfte Eigenschaft `Gewicht` = `"SW-Mass@<Teil>.SLDPRT"`
  zeigt die Masse (Sonde: „291.92“, in g ohne Einheit). Die Schreibweise entscheidet der Nutzer.
- Status, Projekt, Pos., Stück, Änderungsindex, Werkzeugnummer: Quelle offen.
- Einpassen (Schrift bis 1,8 mm, Breitenfaktor bis 0,7): mit der Kurzschreibweise (Nutzer 28.11.2026) bei den
  Referenzen nicht mehr nötig; es bleibt als Rückfall mit `SCHRIFTFELD_EINGEPASST` für lange Werte (Kernhärte,
  „vor dem Schleifen“, abweichende Grenzhärte, Schichtbezeichnungen).

## Kurzschreibweise, Detail und Ausschnitt (Nutzerentscheidungen 28.11.2026)

**Kurzschreibweise der Feldwerte.** Wörtlich: „Lieber kürzer schreiben. Außerdem, Punkte wie Wärmebehandlung, wenn da
ein Satz gehärtet steht, dann wird das meist einfach angegeben mit Einsatzhärten und in Klammern die Temperatur und
Dauer, ganz kurz. Dass da jemand ‚einsatzgehärtet und angelassen‘ reinschreibt, ist unüblich.“ Die Feldbezeichnung
steht schon im Schriftfeld, der Wert wiederholt sie nicht. Im Band des SW-Rückfalls stehen dieselben Werte, mit Vorsatz
(„Allgemeintoleranzen …“, „Tolerierung …“, „Kanten …“), weil dort die Feldbeschriftung fehlt. Es gibt also eine
Schreibweise (`toleranzangaben.py`; `behandlungstext` setzt die Feldwerte zusammen).

| Feld | bis 28.11. | jetzt | Breite (Format-Schrift) |
|---|---|---|---|
| Allgemeintoleranz (40 mm, 3,5 mm Schrift) | ISO 2768-1:1989 – m | ISO 2768-m:1989 | 44,1 → 36,6 mm (frei 37,5) |
| Bemerkung (70 mm, 2,5 mm) | Tolerierung ISO 8015:2011; Maßgebend ist die Zeichnung | ISO 8015:2011; Zeichnung maßgebend | 90,7 → 62,1 mm (frei 67,5) |
| Wärmebehandlung (50 mm) | einsatzgehärtet und angelassen | Einsatzhärten (mit `temperatur`/`dauer`: „Einsatzhärten (930 °C, 4 h)“) | 51,7 → 21,2 mm |
| Härte (30 mm) | (60 ± 2) HRC | 60 ± 2 HRC | 19,6 → 17,2 mm |
| Härtetiefe (30 mm) | CHD = (0,8 +0,4/0) mm (550 HV1) | CHD 0,8 +0,4 | 52,7 → 20,6 mm |
| Band: Behandlung | einsatzgehärtet und angelassen (60 ± 2) HRC, CHD = (0,8 +0,4/0) mm (550 HV1) (zwei Zeilen) | Einsatzhärten, 60 ± 2 HRC, CHD 0,8 +0,4 (eine Zeile) | – |
| Band: Maßgebend | Maßgebend ist die Zeichnung | Zeichnung maßgebend | – |

- **Entschieden (Nutzer 28.11.2026): „ISO 2768-m“ ohne Jahr** – ersetzt „mit Ausgabejahr“ vom 16.11.; Feld und Band
  (Rückfall) schreiben „ISO 2768-m“, Regeltext Z-SAM-1 angepasst. Der folgende Vorschlag ist damit überholt.
- **Allgemeintoleranz „ISO 2768-m:1989“ (Vorschlag, Nutzer entscheidet; Abweichung von den Beispielen).** Die
  Nutzerentscheidung vom 16.11. (Klasse m mit Ausgabejahr) gilt weiter.
  - Die beiden Beispielformen passen in der Schrift des Formats nicht ins Feld (frei 37,5 mm): „ISO 2768-1:1989-m“ ist
    40,8 mm breit, „ISO 2768-m (1989)“ 40,1 mm. Beide bräuchten Verkleinerung.
  - „ISO 2768-m“ ist der übliche Eintrag (`recherche.md` Kap. 7, B), das Jahr steht dahinter. Das ist keine gängige
    Normschreibweise.
  - Lesbar ist die Angabe trotzdem eindeutig: m ist eine Klasse von Teil 1, Teil 2 hat H, K, L und ist seit 2021
    zurückgezogen, beide Teile sind von 1989 (`recherche.md`). Am Normtext ist das nicht geprüft.
  - Im Feld fehlt „-1“, der Regeltext Z-SAM-1 sagt „nach ISO 2768-1“.
  - Gemessen mit der Schrift des Formats (Century Gothic, pymupdf, am Live-PDF auf 0,1 mm kalibriert), live 36,6 mm.
  - Alternativen: „ISO 2768-1:1989-m“ mit Einpassen (Schrift etwa 3,2 statt 3,5 mm, `SCHRIFTFELD_EINGEPASST`) oder das
    Jahr weglassen („ISO 2768-1-m“, 29,2 mm; widerspricht der Entscheidung vom 16.11.).
- **Bemerkung mit Jahr der ISO 8015**, weil es passt. „Tolerierung“ entfällt im Feld, im Band bleibt es als Vorsatz.
- **Behandlung:** Verfahren als Substantiv, auch für die Oberflächen. Temperatur und Dauer nur aus den neuen optionalen
  Feldern `behandlung[].temperatur` (°C) und `dauer` (h), nie erfunden; die Referenz-Specs nennen keine. Härte ohne
  Klammern, CHD ohne „=“, „mm“ und „/0“; die Grenzhärte 550 HV1 entfällt als Regelfall der CHD. Regeln im Einzelnen:
  `haerteangabe.md`, Abschnitt „Kurzschreibweise“. Der Härtestil als Hausregel (ISO 15787 oder DIN 6773) bleibt offen;
  die Kurzform folgt der Werkstattpraxis.
- **Prüfsumme:** `temperatur`/`dauer` stehen nur in der Prüfsumme, wenn vorhanden. Die Freigabe der BuchseZ bleibt
  gültig (fester Hash im Test).
- **Prüfung:** Die Soll-Texte (`schriftfeld_soll`, Band) kommen aus denselben Konstanten. Z-SAM-3 schlägt bei
  „ISO 2768-m:1989“ nicht an, bei „ISO 2768-mK:1989“ schon (Tests für Notiz und Feld). Regeltext Z-SAM-4 jetzt
  „Zeichnung maßgebend“.
- **Einpassen** bleibt als Rückfall mit `SCHRIFTFELD_EINGEPASST`, etwa für Kernhärte, „vor dem Schleifen“, eine
  abweichende Grenzhärte oder Schichtbezeichnungen. Bei den vier Referenzen ist es nicht mehr nötig. Die Live-Tests
  lassen die Meldung dort nicht mehr zu, ein Unit-Test misst die Breiten ohne SolidWorks.
- Folge im Rückfall: Das Band der BuchseZ ist eine Zeile niedriger (6 statt 7 Zeilen), weil die Behandlung in eine Zeile
  passt.

**Detail und Ausschnitt.** Wörtlich zuerst: „Hier wählt man normalerweise Ausschnitt oder so, aber nicht Einzelheit.“
Präzisiert: „Sobald wir etwas vergrößern, würde es Detail genannt. Wenn wir den gleichen Maßstab beibehalten, dann ist
es ein Ausschnitt.“ Die Beschriftung über der Ansicht lautet deshalb „DETAIL Z“, wenn die Einzelheit größer als das Blatt
gezeichnet ist, sonst „AUSSCHNITT Z“ (darunter weiter „MASSSTAB 1 : 1“). Die Buchstaben laufen weiter ab Z rückwärts;
interne Namen (Rolle `einzelheit`, Codes `EINZELHEIT_*`) bleiben.

- Reine Funktion `blatt.einzelheit_wort(Blattmaßstab, Ansichtsmaßstab)` mit Test für beide Fälle.
- `swki zeichnen` legt die Einzelheit mit „DETAIL“ an (2 × Elternansicht). Nach dem Layout setzt es das Wort neu, aus
  dem endgültigen Blatt- und Ansichtsmaßstab (Dokumentoption `…_CustomName`).
- Die Zeichnungsprüfung (Z-ANS-3, Regeltext ergänzt) sucht „<Wort> <Buchstabe>“ im PDF-Text. Nicht geprüft wird die
  Beschriftung, wenn das PDF fehlt oder Buchstabe bzw. Maßstab nicht gelesen sind; beides steht als Hinweis im Bericht.
  Der Beleg A der Regel gilt nur für den Maßstab, die Bezeichnung ist eine Projektregel.
- Eine Dokumentoption gilt für alle Einzelheiten eines Blatts. Das reicht, solange es höchstens eine gibt.
- Die Referenzen vergrößern immer (SpannplatteZ und Spannplatte: Blatt 1:2, Einzelheit 1:1), also „DETAIL Z“.
  „AUSSCHNITT“ belegt ein eigener Live-Test (Sonde): `einzelheit_wort` liefert dort fest „AUSSCHNITT“, und die
  Beschriftung folgt dem Wort, das erst nach dem Layout gesetzt wird. Dieselbe Sonde ist der Negativfall der Prüfung:
  Die Einzelheit 1:1 auf Blatt 1:2 müsste „DETAIL Z“ heißen, `swki zeichnung pruefen` meldet genau einen Mangel
  Z-ANS-3. Das Sonde-Blatt (`<arbeitsordner>/Z1-AUSSCHNITT-SONDE/`) zeigt also absichtlich die falsche Beschriftung.

**Live 28.11.2026** (je Datei frisches SolidWorks 2025, Stand ef54615):

- `tests/live/test_live_zeichnen.py` 6/6: Buchse, Spannplatte, SpannplatteZ, BuchseZ (Krampe), BuchseZ im SW-Rückfall
  und neu der Test mit erzwungenem „AUSSCHNITT“.
- `tests/live/test_live_zeichnung_pruefen.py` 8/8.
- Bei keiner Referenz `SCHRIFTFELD_EINGEPASST`, `SCHRIFTFELD_UEBERLAUF` oder `SCHRIFTFELD_WERT_FEHLT`. Alle Feldwerte
  stehen in der Schrift des Formats (Allgemeintoleranz 3,5 mm, die anderen 2,5 mm). „ISO 2768-m:1989“ endet 1,9 mm
  vor der Feldlinie.
- Im PDF steht „DETAIL Z“ bei SpannplatteZ und Spannplatte. Die Sonde zeigt „AUSSCHNITT Z“, und zwar nur durch das
  späte Setzen; ein „EINZELHEIT“ gibt es nirgends.
- Restmeldungen wie vorher: SpannplatteZ `RAUHEIT_NUR_EINE_INSTANZ: t1`, `FUNKTION_UNBESTAETIGT: st: passung`,
  `ANSICHT_DICHT`, `EINZELHEIT: t1`, `EINZELHEIT_NICHT_FUER: k1`, `LAUF_NICHT_BESTANDEN`; sonst nur
  `LAUF_NICHT_BESTANDEN`.
- Bildbefund (PNG, Schriftfeld vergrößert, `<arbeitsordner>/Z1-KURZFORM-PNG/`): alle Werte lesbar, nichts berührt eine
  Feldlinie, das Band im Rückfall hat sechs Zeilen. Nach den Läufen sind keine Dokumente offen.

Offen: Ein Blatt, auf dem die Einzelheit im Blattmaßstab bleibt, kommt bei den Referenzen nicht vor. Der Zweig
„AUSSCHNITT“ ist darum nur über die Sonde und Unit-Tests belegt.

## Härte und Halbzeug (Nachrecherche `haerteangabe.md`)

- Härteangabe nach DIN ISO 15787:2018-08 (= ISO 15787:2016): Wert mit Grenzabmaßen in Klammern, „(60 ± 2) HRC“;
  „58+4 HRC“ ist der alte Stil (DIN 6773). Schema: `haerte`/`kernhaerte` als `{wert, plus?, minus?, verfahren}`,
  `tiefe` als `{art: CHD|SHD|NHD|CLT, wert, plus?, minus?, grenzhaerte?}`, `zustand: fertigteil|vor_schleifen`,
  `schicht: {norm, bezeichnung, dicke_um?}` (z. B. DIN EN ISO 19598 „Fe//Zn8//Cn//T0“), optionale `id` für örtliche
  Behandlung. `halbzeug` ohne `werkstoff` (aus `material`), mit `toleranz`, `zustand`.
- Offen beim Nutzer: Härtestil als Hausregel (ISO 15787:2016 empfohlen oder DIN 6773); Angabe „darf nicht behandelt
  werden“ (z. B. weich bleibendes Gewinde) hat noch kein Feld; PDF-Kandidaten (iTeh-Auszug ISO 15787:2016) brauchen OK.

## Teile aus Baugruppen-Aufträgen zeichnen (29.11.2026)

Eine Teil-Spec in einem Baugruppen- oder Änderungs-Auftrag hat keine eigenen Läufe; gebaut und geprüft wird sie im Lauf
der Baugruppe (Design §5). `swki.pruefung.teillauf` löst das auf: Hat die Teil-Spec keine `<teil>.lauf-N.protokoll.json`,
sucht es im selben Ordner die Specs mit `art: baugruppe` oder `aenderung` (ohne Freigabe-Kopien), deren Lauf-Protokolle
`teile["<teil>.yaml"]` tragen. Mehrere solche Specs: `TEIL_LAUF_MEHRDEUTIG`; Läufe vorhanden, aber keiner baut das Teil:
`TEIL_NICHT_IM_LAUF`. Je Lauf liefert es das Teilprotokoll (Maßplan), die Teildatei im Lauf-Ordner (Baugruppe:
`<auftrag>_<name>.sldprt`; Änderung: `<name>.SLDPRT` aus `neue_dateien`) und „bestanden“: Lauf der Baugruppe bestanden
(Bau, `swki pruefen`, Prüfer), Teil gebaut und Teilprüfung im Prüfbericht bestanden (Baugruppe unter der Komponenten-ID,
Änderung unter dem Dateinamen; fehlt sie: nicht bestanden). Eigene Läufe haben Vorrang, dann bleibt alles wie bisher.

- `swki zeichnen`, `swki zeichnung pruefen`, `durchlauf --zeichnung` nehmen den letzten bestandenen Lauf der Baugruppe;
  `--lauf N` zeichnet auch einen ungeprüften Lauf (Meldung `LAUF_NICHT_BESTANDEN` mit Grund). `durchlauf --zeichnung` baut
  für ein solches Teil nie (das Teil entsteht im Lauf der Baugruppe) und nennt die Baugruppe. Der Zeichnungsprüfer
  bekommt nur die Freigabe-Kopie des Teils.
- Dateien: Prüfbericht und Urteil heißen nach der Teil-Spec mit der Laufnummer der Baugruppe
  (`<teil>.lauf-N.zeichnung.pruefbericht.json`, `<teil>.lauf-N.zeichnungspruefer.json`); die Übergabe heißt
  `lauf-N/zeichnung/<teil>.zeichnung.json`, damit sich zwei Teile eines Laufs nicht überschreiben (Einzelteil-Läufe
  behalten `zeichnung.json`). Gleicher Zeichnungsname zweier Teile eines Laufs: `ZEICHNUNG_NAME_BELEGT`.
- Freigabe: Jede Teil-Spec hat im Baugruppen- und Änderungs-Auftrag einen eigenen Eintrag in `freigabe.json` samt Kopie
  und `anforderungen`; `pruefe_freigabe` und `funktionen_veraltet` gelten für sie unverändert (wie beim Einzelteil).
  Gilt die Freigabe der Baugruppe bzw. Änderung nicht mehr, weil ein **anderes** Teil geändert wurde, steht das als
  Meldung `FREIGABE_AUFTRAG_VERALTET` (nur Bericht) im Ergebnis, ohne zu sperren. Bei einer Änderung zeichnet
  `swki zeichnen` aus der Freigabe-Kopie, aus der auch gebaut wurde.
- Bindung an das Teil (Review-Fix 29.11.2026): Das Teilprotokoll im Lauf der Baugruppe bzw. Änderung trägt `baustand`
  (SHA-256 der Freigabe-Kopie laut `freigabe.json` und der gebauten Spec, geschrieben von `swki bauen`, auch bei
  übernommenen Teilen, und vom Bestands-Bau, vor dem Bau). Ist das Teil selbst nach dem Lauf neu freigegeben (andere
  Kopie), gilt seine Freigabe nicht mehr (Anforderung geändert, nicht neu freigegeben), ist seine
  Spec geändert (Baugruppe: Arbeitsdatei samt Bauweg; Änderung: Freigabe-Kopie) oder nennt die Baugruppe es nicht mehr,
  ist der Lauf für das Teil `veraltet`: nie bestanden (`swki status` Empfehlung `baugruppe` mit Grund), `swki zeichnen`
  und `zeichnung pruefen` brechen auch mit `--lauf N` ab (`TEIL_LAUF_VERALTET`) – nie Zeichnung mit neuem Soll auf dem
  alten Teil. Läufe ohne `baustand` (vor dem 29.11.2026): Freigabezeitpunkt des Teils nach Laufbeginn gilt als
  Neufreigabe; eine Neufreigabe der Baugruppe stempelt alle Teile neu, alte Läufe gelten dann für alle Teile als
  veraltet (neu bauen, Unverändertes wird übernommen). Den Bauweg eines solchen alten Laufs prüft nichts (offen).
- Fehler werden nicht mehr verschluckt: `swki status` meldet `TEIL_LAUF_MEHRDEUTIG`, `TEIL_NICHT_IM_LAUF`,
  `TEIL_LAUF_SPEC_UNLESBAR` (unlesbare YAML im Ordner, sie könnte die Baugruppe sein) und `TEIL_LAUF_PROTOKOLL_UNLESBAR`
  (Protokoll oder Prüfbericht kein JSON) als Empfehlung `fehler` mit `code`; ohne Lauf der Baugruppe heißt die Empfehlung
  `baugruppe` (nie Erstbau des Teils allein); `swki bericht` bricht in beiden Fällen klar ab.
- `swki status` nennt für ein solches Teil die Läufe der Baugruppe (`baugruppe`, Empfehlung `bestanden` oder
  `baugruppe`); `swki bericht` schreibt `<teil>.bericht.md` (bericht.md gehört der Baugruppe), der Bericht der Baugruppe
  zeigt keine Zeichnungen ihrer Teile.
- Im Auftrag AP68-Pruefstation-Rev2 (29.11., nur gelesen): Rutsche, Kamerahalter und Kamerasäule lösen auf Lauf 3 von
  `pruefstation_rev2.yaml` auf (bestanden, Teildateien vorhanden). Kamerahalter und Kamerasäule haben eine veraltete
  Teil-Freigabe (Arbeitsdatei am 29.11. geändert: `halbzeug`, `verfahren`, `funktion`, Eigenschaft Halbzeug entfernt;
  `swki zeichnen` bricht mit FREIGABE_VERALTET ab), die Rutsche zeichnete mit FREIGABE_AUFTRAG_VERALTET (seit der Nutzerentscheidung vom 29.11. entfällt ihre Zeichnung: ABS, Druckteil). Lauf 3 ist vom
  16.11., vor Z1.5: Den Teilen fehlen die Schriftfeld-Eigenschaften (SCHRIFTFELD_EIGENSCHAFT_FEHLT, Z-SCH-1) – für eine
  prüfbare Zeichnung braucht es nach der neuen Freigabe der Änderung einen neuen Lauf.

## Nutzerentscheidung 29.11.2026: Zeichnungsableitung nur für spanend gefertigte Teile

Wörtlich (Präzisierung, ersetzt „Alle Teile, die am Ende 3D gedruckt werden, müssen nicht in die Zeichnungsableitung“):
Zeichnungsableitung nur für Teile, die gefräst, gedreht, geschliffen oder erodiert werden. Additiv gefertigte Teile und
Kaufteile (dazu zählen Normteile und Profile wie profil_40x80) werden nicht abgeleitet.

- Form nach Design §4.1: `verfahren` bleibt das Grundverfahren, neu `druck` (additiv) neben `fraesen` und `drehen`;
  Schleifen und Erodieren stehen weiter als `bearbeitung` am Feature (ein geschliffenes Drehteil hat `verfahren: drehen`),
  deshalb kein `schleifen`/`erodieren` in `verfahren`. Prüfsumme wie bisher nur, wenn `verfahren` vorhanden ist.
- `swki.zeichnung.pflicht`: `verfahren` fraesen/drehen → zeichnen; `druck` oder `art: kaufteil` → `swki zeichnen`,
  `swki zeichnung pruefen` und `durchlauf --zeichnung` zeichnen nicht und melden `ZEICHNUNG_ENTFAELLT: <teil> – <Grund>
  (Nutzer 29.11.2026)` (Ergebnis `entfaellt: true`, kein Fehler, `durchlauf --zeichnung` baut dann auch nicht). Ohne
  `verfahren` wird rückwärtskompatibel gezeichnet, mit Meldung `VERFAHREN_FEHLT`; ohne `verfahren` mit typischem
  Druckwerkstoff (ABS, PLA, PETG, ASA, PA12, exakt verglichen) entfällt die Zeichnung mit dem Hinweis „verfahren setzen“.
  `swki validieren` meldet einen Druckwerkstoff ohne `verfahren` als Hinweis (`art: zeichnung`, Pfad `verfahren`).
- Beide Codes stehen in `NUR_BERICHT` (kein Mangel der Zeichnung). Die Referenzen `buchse/buchse.yaml` und
  `stil/spannplatte.yaml` haben kein `verfahren` und bleiben so (Prüfsumme, Wiederverwendung); der Live-Test
  `test_live_zeichnen.test_zeichnen` erwartet dort `VERFAHREN_FEHLT`. Die Z-Referenzen tragen `verfahren`.
- Offen: Eine Teil-Spec, die nur ein Profil oder Kaufteil nachbildet (in AP68-Pruefstation-Rev2 `profil_40x80`,
  `nutenstein`, je `art: teil` ohne `verfahren`: gezeichnet mit `VERFAHREN_FEHLT`), erkennt swki
  nicht sicher; dort setzt der Nutzer künftig `verfahren` bzw. zeichnet sie nicht. Die Rutsche-Spec des Nutzers bleibt
  unverändert (ABS ohne `verfahren`: Zeichnung entfällt mit Hinweis; ebenso `kabelbindersockel`).

## Lochbild-Maße und Zeichnungshinweise (Nutzer 29.11.2026, Prüfstation AP 6.8)

**Bohrungsbezug.** An `bohrung`/`normbohrung` darf eine Achse von `bezug` eine Liste je Position sein, mit
`{bohrung: n}` (Nummer ab 1 wie `instanz`) für „Abstand zur Bohrung n“. Der Skizzierer bemaßt zwischen den beiden Punkten
(gleiche Lage: Ausrichtung, kein Maß 0); roh im Maßprotokoll ist der Unterschied der Koordinaten (`=(SZ1+SA) - (SZ1)`),
also trägt das Zeichnungsmaß die Toleranz des Parameters im Ausdruck (`toleranzen`). Bauweg wie jeder `bezug`;
`validieren` prüft Listenlänge, Nummer, Selbstbezug und Zyklen. Kamerasäule: `v: ["-rand", {bohrung: 1}]` mit
`"=SZ1+SA"`, `SA` ±0,02. Kamerahalter: u 1 → 2 (21), 2 → 3 (10,5), 3 zum Rand; v 1 zum Rand, 2 fluchtet, 3 → 1 (44,14);
`T3`, `A2` ±0,1 – so hängt kein toleriertes Maß am Rand (eine Randlage mit `=KY-T3/2` trüge ±0,1 mit). Das Maß 10,5
trägt T3 ±0,1 (Nutzerentscheidung offen). Ein anderes Feature als Ziel gibt es noch nicht.
Zeichnung: zwischen versetzten Bohrungen misst `AddDimension2` schräg (live 45,37 statt 10,5); `_ersetze` setzt das
Zeichnungsmaß dann achsgebunden (`AddHorizontalDimension2`/`AddVerticalDimension2`).

**Zeichnungshinweise.** Top-Level `zeichnungshinweise: ["Innenkanten R ≤ 1"]`, Anforderung (Prüfsumme nur wenn
vorhanden, alte Freigaben bleiben gültig). Krampe: in die Bemerkung nur, wenn die ganze Bemerkung ohne Verkleinerung
passt (Breite ohne SolidWorks aus den Vorschüben der Century Gothic, kalibriert an 62,1 mm); die Bemerkung belegt
62,1 von 67,5 mm, praktisch kommt jeder Hinweis als Notiz in ein Band über dem Schriftfeld links vom Logo (Platz im
Layout reserviert). SW-Rückfall: Zeile im Band. Regel Z-SAM-8 (Projekt, Nutzer 29.11.2026), Prüfung am PDF, ohne PDF
nicht geprüft; Meldungen `ZEICHNUNGSHINWEIS_FEHLT`/`_NICHT_GESETZT` (Z-SAM-8), `_UEBERLAUF` (Z-LES-1).
`stiftbohrung` H7 ist bestätigt (Nutzer 29.11.2026), `FUNKTION_UNBESTAETIGT` entfällt dort.

**Live 29.11.2026.** `test_live_bemassungsbezug.py` 12/12 (neu: Lochbild voll bestimmt, Gleichung treibt den Abstand).
`test_zeichnen_lochbild[krampe]` (Referenz `tests/referenz/zeichnung/lochbild_z.yaml`), noch nicht bestanden:

- Lauf 1: 15,00 ±0,02 und 21,00 ±0,10 als Zeichnungsmaß im PDF, „Innenkanten R ≤ 1“ über dem Schriftfeld. 10,5 und
  44,14 ohne Toleranz: `AddDimension2` maß schräg (45,37). Die Notiz lag auf der Schriftfeldlinie.
- Korrekturen: achsgebundener Rückfall in `_ersetze` (nur per Attrappe belegt), Band 6 + 1 mm.
- Lauf 2 (SolidWorks dabei nicht frei: fremde, ungespeicherte STEP-Baugruppe DB_3000_Brecheinheit und eine Zeichnung
  offen, kein Neustart möglich): die Notiz steht frei über dem Schriftfeld; das neue Maß misst jetzt den richtigen
  Wert und sitzt auf den Bohrungsmitten, aber der Vergleich mit den Bezugspunkten des Modellmaßes scheitert (Hilfslinien
  der Modellmaße 5,8 mm entlang der eigenen Hilfslinie neben der Mitte), dazu BEZUG_OHNE_KANTE an allen Lagemaßen der
  Bohrungen. In Lauf 1 kam beides nicht. Ursache offen (fremde Sitzung oder Geometrie der Senkung/Mittelpunktsmarke).
- `ANGABE_ZU_NAH` (f3 neben „10,50“, Z-LES-1) in beiden Läufen; im Test erlaubt, Lage der Angabe offen.
- Offen: Wiederholen auf freiem, frisch gestartetem SolidWorks, danach `test_live_normbohrung.py`, die
  Regressions-Suite (`tests/referenz`, mindestens `stil`), `test_live_zeichnen.py` und `test_live_zeichnung_pruefen.py`.

## Ursprung außerhalb (Plan 2026-12-04, Aufgabe A, Punkte 1–5)

Anlass: Urteile des Zeichnungsprüfers zu Kamerahalter und Kamerasäule Rev2 (lauf-6, Maschinenkoordinaten). Plan
`docs/superpowers/plans/2026-12-04-zeichnung-ursprung-aussen.md`. Referenz `tests/referenz/zeichnung/ursprung_z.yaml`
(Winkel nach dem Kamerahalter), Live-Test `test_live_zeichnen.test_zeichnen_ursprung_aussen`.

Was jetzt gilt:
- **Quadermodell** (`swki/zeichnung/quader.py`): Flächenlagen aus der Spec ohne SolidWorks und ohne Schnellbau
  (Standard-, Versatz-, Flächenebenen; rechteck, polygon, kontur, kreis, langloch; blind, mittig, durch_alles).
  Was es nicht kennt, steht in `fehlt`; dann bleibt der Maßplan wie bisher.
- **1 – Lagen nie zum Ursprung** (`ursprung.py`): Liegt der Ursprung auf der Messachse außerhalb des Teils, entfällt
  jedes Lagemaß zum Ursprung und jeder Ebenenversatz am Grundkörper (nur Größe) und an Elementen, die bündig an einem
  früheren Aufsatz liegen; kann das Quadermodell es nicht entscheiden, bleibt es mit `MASSBEZUG_UNGEPRUEFT` (nur
  Bericht; Drehteile ausgenommen); sonst wird es ein neues Maß (Quelle `neu`, `geometrie.modellachse/von/bis`) zur nächsten
  Fläche aus `bezuege`, ohne solche zur nächsten Anlagefläche (Flächenanker eines `bezug`) oder Außenfläche. Die Toleranz
  des treibenden Parameters geht mit. `zeichnen` setzt es zwischen zwei Kanten quer zur Achse in der ersten Ansicht,
  die beide zeigt (`_kantenmasse_setzen`, Wert gegen den Plan geprüft). Liegt der Ursprung im Teil (Spannplatte), bleibt
  alles wie bisher. Kamerahalter: 172, 17,9, 208,3 entfallen, neu 7,5 von der Anlagekante X −187 zu Schenkel B.
- **2 – Doppelte Maße:** gleiche Strecke (Modellachse, von, bis) aus mehreren Features nur einmal, die Toleranz eines
  entfallenden geht auf das bleibende über; die Tiefe eines Schnitts, der durch das Material geht, entfällt.
- **3 – Gewinde mit Bohrtiefe:** bei `tiefe` ≠ `gewindetiefe` die Zeile „Kernloch 16 tief“ unter dem Kopf („2 × M5 – 14
  tief / Kernloch 16 tief / Senkung Ø5 × 90°“). Wortlaut nach dem Plan; recherche.md Kap. 5 hat dazu nur C („M6 × 12 /
  Ø5 × 16“, unsicher) – **Nutzer entscheidet**. `pruefe_gewinde` prüft die Zeile gegen die Spec, nicht gegen den
  Plantext (der Fehlschluss aus „Offen“ entfällt).
- **4 – Angaben von der Eintrittsseite:** Seiten- bzw. Draufsicht entsteht auf der Seite, von der Bohrungen eintreten
  (`seite_rechts`/`unter`, Projektionsmethode 1), die weiteren Rollen sind die Gegenseiten. Die Betrachterseite jeder
  Ansicht liest `zeichnen` an der Ansicht (`ModelToViewTransform`, an der Hauptansicht geeicht; sonst Tabelle und
  `ANSICHT_RICHTUNG`); eine Angabe nur von der Gegenseite meldet `ANGABE_GEGENSEITE` (Z-ANS-1). Live stimmten Tabelle
  und Ansicht überein.
- **5 – Maßstab nach Teilgröße:** der Maßstab aus den sichtbaren Kanten je Ansicht (`GetOutline` umfasst die
  eingefügten Maße – beim Kamerahalter bis zum Maschinenursprung), Format und Plätze aus dem Umriss, wenn er bei diesem
  Maßstab auf ein Format des Satzes passt (`layout.anordnen_mit_umriss`); sonst Format und Plätze aus den Kanten in
  der Freifläche mit dem meisten Spielraum. `FORMAT_ERSATZ` nur, wenn das gewollte Format im Satz fehlt. Vorzugsreihe
  unverändert (ISO 5455, Vergrößerung nur auf A4, das der Krampe-Satz nicht hat).

Live 04.12.2026 (je Test frisches SolidWorks 2025, `test_live_zeichnen.py` + `test_live_zeichnung_pruefen.py`):
vorher 14/18, nachher 15/19 (neu `test_zeichnen_ursprung_aussen`: A3 1:1, keine Maschinenkoordinaten, 5,00 im Schnitt,
„Kernloch 10 tief“, Angabe der M3 in der Ansicht von −X); die vier Lochbild-Fälle sind mit denselben Befunden wie vorher
rot (Aufgabe B). Drei Zwischenstände waren schlechter und sind behoben: nur Kanten für die Plätze →
Stiftangabe der Spannplatten auf Maßlinien; Format nach den Kanten → LochbildZ im SW-Rückfall auf A4 mit gekreuzter
Bohrungsangabe; erste statt geräumigster Freifläche → oberste Maßreihe der UrsprungZ außerhalb des Rahmens.

Kopien der Prüfstation (lauf-6-Teile und freigegebene Specs, Scratch-Auftrag `<arbeitsordner>/Z1-URSPRUNG-PRUEFSTATION`,
ohne Freigabe über einen Treiber gezeichnet, nur zur Ansicht):
- Kamerahalter: A3 1:1 (vorher 1:2); keine Maschinenkoordinaten, keine Ursprungs-Mittellinien; Ansicht von −X mit der
  Angabe „3 × Ø3,4 – durch / Senkung …“ an sichtbaren Senkungen; 60 einmal, keine Langlochtiefe; 7,5 im Schnitt A-A.
  Maschinell nicht bestanden nur wegen der bekannten Lücken unten.
- Kamerasäule: A3 1:2 (210 lang); 187 und 256,8 entfallen; Ansicht von +Z mit „M5 – 12 tief / Kernloch 14 tief“,
  „17,00 ±0,10“ jetzt dauerhaft; Kernloch-Zeilen an allen Gewinden. Maschinell bestanden (Hinweis Z-LES-1: „200,00“
  in der Lücke zwischen den Ansichten gekreuzt).

Offen (Stand nach der Nachbesserung unten):
- ~~Lagemaß zur Langlochmitte ohne Kante~~, ~~Tiefenmaße im Frässchnitt~~, ~~„SCHNITT A-A“ von Hilfslinien gekreuzt~~:
  erledigt (Nachbesserung A). ~~Kamerasäule: „200,00“ in der Lücke zwischen Haupt- und Seitenansicht gekreuzt (Hinweis
  Z-LES-1)~~: erledigt (Abschnitt „Maße außen an der eigenen Ansicht“, 04.12.2026).
- Vergrößerung (2:1) gibt es nur auf A4; der Krampe-Satz hat kein A4, kleine Teile kommen deshalb höchstens auf 1:1.

### Nachbesserung A (04.12.2026): Kamerahalter maschinell bestanden

Befunde der Kopie (Scratch-Auftrag `Z1-URSPRUNG-PRUEFSTATION`), jeweils allgemein gelöst:
- **Lage zur Langlochmitte** (`BEZUG_OHNE_KANTE`, `MASS_NICHT_DAUERHAFT` an „17 ±0,1“): Ein Bezugspunkt ohne Kante in
  der Mitte zweier gleicher Bögen eines Features (`mittellinien.langloch`) bekommt die Mittellinie des Langlochs quer
  zur Messrichtung, über das Langloch + 3 mm (`langloch_linie`, nicht über den Körper); die Hilfslinie dort wird
  Mittellinie. Ein toleriertes Maß wird dauerhaft an der Bogenmitte auf der Seite der Maßlinie (`bogen_des_langlochs`,
  gleiche gemessene Koordinate; Bogenbedingung Mitte `IDimension.SetArcEndCondition`, falls der Wert abweicht) – live
  „17,00 ±0,10“ nach dem Wiederöffnen; ein untoleriertes bleibt Modellmaß an der Mittellinie (Rückleser: Punkt auf
  einer Konstruktionslinie der Ansicht). Gezeichnet wird nur die Linie, die ein Maß als Bezug braucht – keine Marke an
  jedem Langloch. Seit dem **Nutzerentscheid 05.12.2026 („Ja, nur dann“)** ist das die Regel, keine Abweichung mehr:
  Mittelpunktkreuze an den Bögen eines Langlochs und seine Mittellinie nur, wenn ein Maß an ihnen hängt; sonst gilt
  weiter „keine automatischen Langloch-Marken“ (18.11.). Umsetzung im Abschnitt „Nachbesserung Prüfstation lauf-6“.
- **Tiefenmaße im Frässchnitt** (D1@f1 10, D1@f5 1,5): der Bezugspunkt lag im Material (die Stufe sitzt dahinter, die
  Kante derselben Lage beginnt erst 15 mm weiter). Bezugspunkte ohne Kante ohne Mittenbezug werden umgehängt
  (`dauerhaft_machen(umhaengen=…)`): je Punkt die der Maßlinie nächste sichtbare gerade Kante quer zur Messrichtung auf
  derselben Geraden (`kante_auf_gerade`), als Zeichnungsmaß mit Wertprüfung; entlang der Hilfslinie zählt die Lage
  dann nicht (`bezuege_abweichung(nur_mess=…)`). Nur in Schnittansichten; gelingt es nicht, bleibt `BEZUG_OHNE_KANTE`.
- **Lesbarkeit**: (a) gleich lange, um die halbe Spanne versetzte Maße (Langlochlage 30 und Bogenabstand 30): klemmt
  die Zahl, kommen Lagen direkt neben den kreuzenden Hilfslinien bzw. außen neben der Spanne dazu
  (`reihen._ausweichlagen`, nur im Klemmfall – vorher blieb die erste, gekreuzte Lage; beim Kamerahalter steht „30,00“
  jetzt außen unter der Spanne). (b) Hilfslinien durch „SCHNITT A-A“: das Maß wechselt die Seite der Ansicht
  (`_seitenwechsel`, nur an Beschriftungen mit mehr als zwei Zeichen, nicht an Maßzahlen und Kennbuchstaben; die
  Zielseite bleibt fest – live pendelte das Maß sonst je Runde, und an Kennbuchstaben verschob der Wechsel bei der
  UrsprungZ den Konflikt nur auf die andere Seite). (c) Bohrungsangabe zu nah an einer Maßlinie (Text 51 × 15 mm
  zwischen Rahmen, Nachbaransicht und Maßen; offline gegen die Endlage geprüft: keine der 16 Lagen frei): weitere Lagen
  (60°/120°/240°/300°, 45 mm, Text auch auf der anderen Seite des Hinweislinienendes), die erst nach allen freien der
  ersten 16 und nach der dreizeiligen Form zählen.
- Live (frisches SolidWorks 2025, Kopie über den Scratch-Treiber): Kamerahalter `zeichnung pruefen` bestanden, keine
  Mängel (Meldungen nur LAUF_NICHT_BESTANDEN, SCHRIFTFELD_EINGEPASST, MASS_ENTFAELLT); Kamerasäule wie vorher
  (bestanden, Hinweis „200,00“). Offen am Blatt (kein Prüfbefund): die Hinweislinie der M3-Angabe kreuzt die Maßlinie
  von „16,35“; die Hilfslinie von „7,50“ im Schnitt läuft durch die Schraffur des Stegs (Kantenmaß aus Aufgabe A).

### Review 04.12.2026 zu Aufgabe A (4c8952c..264ec6e)

- **Grundkörper „nur Größe“** nur bei genau einem Rechteck oder Kreis (`ursprung._einfacher_grundkoerper`); ein Polygon
  oder mehrere Elemente bekommen neue Lagen zu den Hüllflächen (L-Profil: 50/10 in x, 40/10 in y), neue Maße gleicher
  Strecke einmal.
- **Bündig** über die Größe nur bei Rechteck, Kreis, Langloch; bei Polygon/Kontur zählt nur der gemessene Punkt (eine
  innere Ecke behält ihr Maß).
- **Doppelmaße** nur, wenn sich die Quader quer zur Achse berühren oder überlappen; mit abweichender Toleranz bleiben
  beide (die engere ging sonst verloren). Was entfällt, meldet `MASS_ENTFAELLT` (Bericht, `NUR_BERICHT`).
- **Toleranz am neuen Lagemaß** nur, wenn es sich mit dem Treiber um ±1 ändert (`ursprung.steigung`, numerisch über das
  Quadermodell); bei −1 mit getauschten Abmaßen, sonst `TOLERANZ_NICHT_UEBERTRAGEN` (Z-TOL-1).
- **Neues Lagemaß zur Mitte**: beim Rechteck auf die nähere Rechteckkante; bei Bohrung, Kreis, Langloch über die
  Kreiskante, die die Ansicht als Kreis zeigt (`zeichnen._kreis_quer`, Bogenbedingung Mitte); Ansichten mit solchen
  Kantenmaßen bleiben, auch ohne Modellmaß (`_kantenmass_rollen`). Nur mit Attrappen belegt, live ohne Fall.
- **Tiefe eines durchgehenden Schnitts / Doppelmaße bei Ursprung innen** (Entscheidung über den Organizer: darf
  entfallen, nie still): Regression an echten Protokollen alt (4c8952c) gegen neu – Stehlager (SBREF lauf-4) Unterteil
  `D1@f4` 50 und Deckel `D1@f3` 50 (Lagerbohrung geht durch), Motorhalter Motorbock `D1@f2_skizze` 60 (= Höhe des
  Grundkörpers); jeweils mit `MASS_ENTFAELLT`. Stehlager MESSREF lauf-1, Motorhalter-Grundplatte, Spannplatte:
  unverändert.
- `MASSBEZUG_UNGEPRUEFT` entfällt, wenn der Ursprung in der Hülle der bekannten Aufsätze liegt; beim Ebenenversatz sagt
  die Meldung „Ebenenversatz entfällt wie bisher“. `ANSICHT_RICHTUNG` auch bei gedrehter Hauptansicht ohne Tabelle,
  wenn eine Angabe eine Eintrittsseite hat (BuchseZ hat keine – live gab die erste Fassung dort eine fremde Meldung).
- Testdaten: Specs und Protokolle der Prüfstation aus `tests/zeichnung/daten` entfernt; die Tests laufen auf
  `zeichnung/ursprung_z.yaml` (mit dem Maßprotokoll ihres Live-Baus, `daten/ursprung_z.protokoll.json`) und der
  synthetischen `daten/saeule_z.yaml` (Protokoll von Hand, nur die nötigen Einträge).
- Nachgezogen: ein Aufsatz, der über das Teil hinausragt, bildet selbst die Hüllfläche – seine eigenen Kanten sind kein
  Bezug (sonst „bündig mit der Bezugsfläche“, die Lage entfiel still); Umhängen an Kanten gleicher Lage nur in
  Schnittansichten (ungeschnitten bleibt `BEZUG_OHNE_KANTE`, dort liegt der Bezug meist verdeckt); lehnt SolidWorks ein
  Kantenmaß ab, kommt wieder die nächste passende Ansicht; der ganze Plan von Spannplatte und Buchse ist gegen den Stand
  vor Aufgabe A festgehalten (`daten/plan_vor_aufgabe_a.json`, einzige Änderung die Kernloch-Zeile der M6).
- Grenzen: „geht durch“ stützt sich nur auf das Quadermodell (nicht auf das Blatt); `stil/vorher/spannplatte` war nicht
  in der Regression (kein echtes Protokoll); `ANSICHT_RICHTUNG` ohne Tabelle nur, wenn eine Angabe eine Eintrittsseite
  hat (enger als im Review verlangt); Kantenmaß zur Mitte und der Erhalt der Ansicht (5, 7) nur mit Attrappen belegt;
  Grundkörper aus mehreren Elementen nicht eigens getestet (nur Polygon).
- Offen (Review 11–13): Kontur mit Bogen am Rand, U-Lücke, Kantenmaße in der Obergrenze je Ansicht – nicht bearbeitet.

Live 04.12.2026 (je Test frisches SolidWorks 2025, `test_live_zeichnen.py` + `test_live_zeichnung_pruefen.py`): 15/19
wie vorher; rot nur die vier Lochbild-Fälle (Aufgabe B; `test_zeichnen_lochbild[krampe]` auf dem Stand 264ec6e mit
demselben Befund „10,50 ±0,10“ gekreuzt nachgefahren). Zwei Zwischenstände waren schlechter und sind behoben: die
erste Fassung von `ANSICHT_RICHTUNG` meldete bei BuchseZ (2 Fälle rot); der Seitenwechsel an „A“ schob bei der
UrsprungZ „16,00“ auf den linken Kennbuchstaben (Stand 264ec6e dort grün, nachgefahren mit Diagnose-Plugin).
`test_zeichnen_ursprung_aussen` ist verschärft: die bisher erlaubten Befunde (Langlochmitte, Frässchnitt, „SCHNITT A-A“,
`MASS_NICHT_DAUERHAFT` an „12 ±0,1“) sind jetzt Fehler, „12 ±0,1“ muss das Wiederöffnen überstehen; erlaubt bleibt
`MASS_ENTFAELLT` und die gekreuzte Kennung „A“ (offen). Nach der Nachfrage zum Review (Umhängen nur im Schnitt, eigene
Kanten kein Bezug, Kantenmaß-Rückfall) live nachgefahren: Kamerahalter-Kopie bestanden ohne Mängel, Kamerasäule
unverändert (Maße, Ansichten, Meldungen wie vorher), UrsprungZ, Spannplatte, SpannplatteZ (Zeichnen und Prüfen) grün.

## Schriftfeld aus der Zeichnung, Lochbild (Plan 2026-12-04, Aufgabe B, Punkte 6–9)

Entscheidungen des Organizers 04.12.2026: Felder in der Zeichnung setzen statt im Teil; Ausgabedatum gleich mit; Reste
der Vorlage entfernen; Lauf gilt weiter, wenn sich nur Zeichnungsfelder ändern. `swki freigeben` blieb verboten.

**Das Teil bleibt unverändert (Sonde 04.12.2026).** Die Felder des Krampe-Formats sind `$PRPSHEET`-Notizen, sie zeigen
Eigenschaften des Teils. `INote.PropertyLinkedText` lässt sich setzen (get/set). Im Blattformat **dieser** Zeichnung
(`EditTemplate`) zeigen die Feldnotizen Zeichnungsnummer, Werkstoff und Ausgabedatum danach `$PRP:"…"`, also die
Eigenschaft der Zeichnung. Die `.slddrt` bleibt unberührt. Die Verknüpfung übersteht Speichern und Wiederöffnen; die
SHA-256 der Teile blieb gleich (Sonde, Live-Tests, Kopien der Prüfstation: lauf-6-SHA vorher = nachher).
`toleranzangaben.ZEICHNUNG_FELDER` = Zeichnungsnummer, Material, DateCompleted. Das Umhängen läuft nach dem letzten
`SetupSheet5` (das Format wird dort neu geladen). Hält eine Verknüpfung nicht oder fehlt die Notiz:
`SCHRIFTFELD_VERKNUEPFUNG` (Z-SCH-1). `swki bauen` schreibt die Teil-Eigenschaften wie bisher (`swki bestand abgleich`
bleibt gleich); `SCHRIFTFELD_EIGENSCHAFT_FEHLT` fragt die drei Felder im Teil nicht mehr ab.

- **6 – Zeichnungsnummer.** Spec-Feld `zeichnungsnummer` (Schema: dateinamensicher `^[A-Za-z0-9][A-Za-z0-9._-]*$`, bis
  40 Zeichen). Vorrang: Feld, dann Eigenschaft `Zeichnungsnummer` (bisheriger Weg), dann der **Name ohne
  Auftragspräfix**. Begründung des Rückfalls: Ein Änderungsauftrag übernimmt Teile aus dem Lauf eines früheren
  Auftrags. Deren Name trägt dessen Dateinamen „<Auftrag>_<Name>“ (`auftrag.dateiname`), z. B.
  „AP68-Pruefstation_Kamerahalter_Rev2“ im Auftrag „AP68-Pruefstation-Rev2“. Das Präfix ist dort Ablageinformation,
  keine Nummer. Abgeschnitten werden führende `_`-Segmente nur, wenn sie einen Bindestrich tragen (Auftragskürzel) und
  der Auftragsname wörtlich mit ihnen an einer Wortgrenze beginnt. „Formplatte_DS“, „Anschlag_Neu“, „Lagerdeckel_Rev“
  und „BuchseZ“ bleiben (Unit-Test). Auch „Kamerahalter_Rev2“ ist mit 44 mm breiter als das Feld (37,5 mm bei 3,5 mm
  Schrift). Dann meldet `ZEICHNUNGSNUMMER_LANG` (nur Bericht): `zeichnungsnummer` setzen; `_schriftfeld_einpassen`
  verkleinert wie bisher. Datei und PDF heißen weiter wie die Nummer (`zeichnungsname(spec, auftrag)`), ebenso die
  Prüfung von `ZEICHNUNG_NAME_BELEGT`.
- **7 – Werkstoff.** Spec-Feld `werkstoff` (z. B. „EN AW-6061-T6“), Rückfall `material`. Trägt der Bibliotheksname einen
  Klammerzusatz („6061-T6 (SS)“), meldet `WERKSTOFF_BIBLIOTHEKSNAME` (nur Bericht), dass `werkstoff` gesetzt werden
  soll. Geprüft wird das Feld Werkstoff am PDF unter **Z-SAM-5**; der Regeltext nennt jetzt „Werkstoff, Behandlung und
  Halbzeug“. `Material` im Teil bleibt `material`.
- **Prüfsumme.** `zeichnungsnummer` und `werkstoff` stehen in `OPTIONAL_TEIL` wie `zeichnungshinweise`: Anforderung,
  in der Summe nur, wenn vorhanden. Bestehende Freigaben bleiben gültig (fester Hash der BuchseZ im Test).
- **Ausgabedatum = Zeichnungsdatum** (Design §7; bis 04.12. Baudatum aus dem Teil, Abschnitt „Z1.5 vorgezogen“).
- **8 – Vorlagenreste.** `SetupSheet5` bringt aus der `.slddrt` Eigenschaften der Nutzerzeichnung mit (Sonde). Die
  Zeichnungsvorlage selbst hat keine.
  - Entfernt (`Formatsatz.vorlagenreste`, `ICustomPropertyManager.Delete2`): Zeichnungsstatus = Freigegeben,
    Brennfläche (Verweis auf eine fremde Komponente), Kunde = KW, Punch-ID = 01, Auslenktyp = 3D Orbital.
  - Material = C100S und Description = Krampe Messer überschreibt `swki zeichnen` wie bisher.
  - Bleiben: Firmenname, Abteilung (passen), SWFormatSize/SWFormatGröße, UNIT_OF_MEASURE sowie leere Felder
    (Freigegeben, Geprüft, Zeichnungsindex …).
  - `zeichnung pruefen`: Eine Zeichnungseigenschaft mit dem Wert „Freigegeben“ und das Feld Dokumentenstatus
    „Freigegeben“ sind Mängel **Z-SCH-2** (beide Formatsätze; geprüft wird der Wert, nicht der Name).
- **Laufwahl.** Reine Zeichnungsfelder (`freigabe.ZEICHNUNGSFELDER`: zeichnungsnummer, werkstoff,
  zeichnungshinweise) ändern das gebaute Teil nicht. Der `baustand` trägt jetzt `geometrie_sha256` (Spec ohne sie).
  `teillauf` vergleicht mit `freigabe.gleicher_bau`: Ist die heutige Spec bis auf diese Felder die gebaute, gilt der
  Lauf weiter, auch nach einer Neufreigabe. Stände ohne `geometrie_sha256` (vor dem 04.12.) gelten, wenn die Felder
  nur ergänzt sind. Für lauf-6 der Prüfstation nachgerechnet: Kopie heute = gebaute Spec; mit ergänzter Nummer und
  Werkstoff gilt der Lauf. Ende-zu-Ende ohne SolidWorks belegt (`test_teil_aus_baugruppe`): Baugruppe bzw. Änderung
  samt Teil neu freigegeben, `zeichnen` nimmt den alten Lauf und das neue Soll; mit dem alten Vergleich sind beide
  Tests rot. `swki bestand abgleich` zählt eine nach dem Bau gesetzte Zeichnungsnummer nicht als Handänderung.
  - Grenze: Ein Zeichnungshinweis, der in die Bemerkung passt, steht im Teil (`swki bauen`). Ändert er sich ohne
    Neubau, meldet die Prüfung `SCHRIFTFELD_WERT_FEHLT` (Z-SAM-8), nicht still.
- **9 – Lochbild.** Die vier Tests fielen nicht am Wiederöffnen: Die Toleranzen „10,50 ±0,10“ und „44,14 ±0,10“
  bleiben erhalten (volle Logs der Läufe vor der Änderung). Alle vier scheiterten an `LESBARKEIT: linie_durch_text
  „10,50 ±0,10“`. `test_zeichnung_pruefen[lochbild_z]` scheiterte zusätzlich an der Erwartung der Spannplatte Z
  (Z-TOL-4); jetzt gilt je Fall „nichts“ (Krampe) bzw. die Lücke des SW-Schriftfelds (Rückfall).
  - **Ursache** (Diagnose-Plugin, Maße der Hauptansicht unten): Die Zahl (27,1 mm) passt nicht zwischen ihre
    Hilfslinien (10,5 mm) und steht außen. Rechts kreuzt die Hilfslinie der 21 (Reihe weiter außen). Links belegt die
    Zahl der Stiftlage 12 dieselbe Reihe. Die nächste freie Lage liegt hinter der Hilfslinie der Gesamtbreite 90, 35 mm
    neben der Spanne. Die Außenlagen von `reihen._textlagen` reichen nur 15 × 1,5 mm weit, und `_ausweichlagen` gab
    für außen stehende Zahlen nichts. Die Reihenanlage behielt dann die erste, gekreuzte Lage.
  - **Kamerahalter:** Dort lag die kreuzende Außenkante (38,50) 6 mm neben der Spanne, innerhalb des Rasters. Darum
    stand die Zahl dort frei.
  - **Lösung:** Für eine klemmende, außen stehende Zahl liefert `_ausweichlagen` Lagen direkt jenseits jeder kreuzenden
    Hilfslinie, die nächste zuerst. Unit-Test mit den Live-Werten. LochbildZ: „10,50 ±0,10“ steht rechts neben der
    Plattenkante, frei; die Maßlinie läuft dafür über zwei Hilfslinien.
  - LochbildZ trägt jetzt `zeichnungsnummer: Z1-LB` und `werkstoff: EN AW-6061-T6`. Der Live-Test prüft Werkstoff,
    Nummer und Ausgabedatum (heute) im Feld.

**Live 04.12.2026** (frisches SolidWorks 2025 je Test): die vier Lochbild-Tests grün (vorher rot), `test_live_zeichnen.py`
und `test_live_zeichnung_pruefen.py` 19/19 (vorher 15/19). Ohne SolidWorks 4657 grün, `swki api pruefe-code` ohne Befund.
Ein Zwischenstand war rot: Der Live-Test erwartete im Feld Werkstoff noch `material`; jetzt erwartet er `werkstoff`,
Nummer und Ausgabedatum aus der Zeichnung.

**Vorschau Prüfstation** (Scratch-Auftrag `Z1-URSPRUNG-PRUEFSTATION`, Kopien der lauf-6-Teile, ohne Freigabe; reine
Vorschauwerte `zeichnungsnummer` AP68-KH-R2 / AP68-KS-R2, `werkstoff` EN AW-6061-T6 nur in den Scratch-Kopien):

- **Kamerahalter** `AP68-KH-R2`: A3 1:1, `zeichnung pruefen` bestanden ohne Mängel und ohne Hinweise. Zeichnungsnummer
  in Standardschrift (kein `SCHRIFTFELD_EINGEPASST` an der Nummer), Werkstoff „EN AW-6061-T6“, Ausgabedatum
  04.12.2026, Dokumentenstatus leer. Eingepasst bleibt die lange Benennung (5 → 2,6 mm).
- **Kamerasäule** `AP68-KS-R2`: A3 1:2, bestanden, keine harten Mängel, ein Hinweis Z-LES-1 (Lesbarkeit `ok`
  None): „200,00“ wird gekreuzt, die Maße 210/200/162,9 der Hauptansicht stehen im Umriss der Säule. Felder wie beim
  Halter. Gegen den Stand vor Aufgabe B (Kopie am 04.12., 17:45) unverändert: Maßstab, Maße, Angaben, Meldungen und
  Prüfergebnis; neu fehlt nur `SCHRIFTFELD_EINGEPASST` an der Zeichnungsnummer.
- Teil-SHA-256 nach dem Zeichnen = SHA der lauf-6-Teile (1595e2d8…, af4da55a…).

Grenzen und Abweichungen:
- Nur per Unit-Test belegt, live ohne Fall: Rückfall der Nummer mit `ZEICHNUNGSNUMMER_LANG` und Einpassen an der
  umgehängten Notiz, `SCHRIFTFELD_VERKNUEPFUNG`, Z-SCH-2 als Negativfall (die Vorlagenreste sind live entfernt).
- Regeltext Z-SAM-5 erweitert (Werkstoff). „10,50 ±0,10“ der LochbildZ steht 35 mm neben seiner Spanne (rechts der
  Plattenkante) – frei, aber weit; ein Tausch der Reihen fand keine freie Lage.
- Der Dateiname folgt der Nummer: Alte Zeichnungen unter dem langen Namen bleiben in den Lauf-Ordnern liegen; für
  lauf-6 der Prüfstation findet `zeichnung pruefen` erst nach dem neuen Zeichnen eine Zeichnung zur neuen Nummer.
- Der echte zweite Zeichnungslauf (Aufgabe C) braucht die Freigabe der neuen Felder durch den Nutzer.

## Maße außen an der eigenen Ansicht (Nutzer 04.12.2026, Kamerasäule AP68-KS-R2)

Befund des Nutzers an der Vorschau `Z1-URSPRUNG-PRUEFSTATION/lauf-1/zeichnung/AP68-KS-R2.png` (A3 1:2): Haupt- und
Seitenansicht stehen als schmale Streifen nebeneinander. Die Maße der Hauptansicht (210, 200, 55, 15 ±0,02, 12,5, 5)
standen in der Lücke zur Seitenansicht. Ihre Hilfslinien liefen bis in die Seitenansicht und verbanden oben und unten
beide Ansichten zu einem Rechteck, das sich als ein etwa 87 mm breites Teil lesen ließ. Dazu kam Z-LES-1 an „200,00“.

**Ursache** (Diagnose am Live-Stand, `IDisplayData` je Maß vor und nach der Reihenanlage):
- Die Reihenanlage behielt die Seite, die SolidWorks gewählt hatte (`reihen.seite`), und kannte die Nachbaransicht
  nicht. Alle sechs senkrechten Maße der Hauptansicht lagen links, also in der 50-mm-Lücke.
- Zwei Lesbarkeitsrunden rückten die Reihen um weitere 16 mm nach außen. Die 210 stand danach innerhalb der
  Seitenansicht (Maßlinie bei x 89,3, Seitenansicht 81,8–94,3).
- Die 162,9 der Seitenansicht stand rechts, also ebenfalls in der Lücke. Sie lag auf derselben Linie wie die 55 der
  Hauptansicht (beide x 105,2).

Was jetzt gilt (`swki/zeichnung/seiten.py`):
- **Seitenwahl** (`vorwahl`): Zeigt genau eine Seite einer Ansicht zu einer Nachbaransicht, kommen die Maße dieser
  Richtung auf die andere Seite. Voraussetzung: Dort ist Platz für die Reihen samt Zahl, bis zur nächsten Ansicht, zum
  Zeichenfeld oder zum Schriftfeld (`platz`, `tiefen`). Kurze Spannen kommen zuerst, und nur so viele, wie hinpassen.
  Zeigen beide oder keine Seite zu einer Nachbaransicht, bleibt die Seite von SolidWorks.
- **Bedingung, Abweichung vom Wortlaut:** Ein Maß wechselt nur, wenn seine Hilfslinien dadurch höchstens `UMWEG_MM` =
  30 mm länger werden. Grund: DIN 406-11 verlangt kurze Hilfslinien und das Maß nahe am Formelement. Bei der Säule
  messen 6,2 / 18,2 / 12 Bohrungen am unteren Ende. Oben wären ihre Hilfslinien über 100 mm durch das Teil gelaufen.
  Sie bleiben unten zwischen Haupt- und Draufsicht. Dort reicht die Lücke, und die Draufsicht bemaßt nicht dorthin.
  **Nutzer entscheidet**, ob das so bleiben soll.
- Die Fußpunkte der Hilfslinien liefert `IDisplayData` (`LinMass.fuss`).
- `_lesbar_anlegen` wählt die Seiten einmal vorab (`_vorwahl`). Ein Seitenwechsel aus Nachbesserung A (Hilfslinie
  durch „SCHNITT A-A“) geht der Vorwahl vor.
- Ein Reihenabstand nach außen (Befund an einer Maßzahl) unterbleibt, wenn die Reihen danach an eine andere Ansicht,
  das Zeichenfeld oder das Schriftfeld stießen (`_rueckt_frei`).
- **Abstand der Ansichten** (`abstaende`, `_abstaende_anpassen`): Bleiben Maße beider Ansichten in ihrer gemeinsamen
  Lücke und reicht sie samt 4 mm nicht, rückt die Nachbaransicht entlang ihrer Flucht vom Anker weg. Das geschieht
  nach dem Anordnen der Maße und vor Mittellinien, Angaben und Reihen, damit nichts Gesetztes veraltet. Die
  Hauptansicht, die Einzelheit und ihre Elternansicht rücken nie. Gerückt wird nur so weit, wie vor der abgewandten
  Seite Platz für die Ansicht samt ihren Maßen bleibt; sonst `ANSICHTEN_ENG` (Z-LES-1).
- **Prüfung** (Z-LES-1, `pruefen.hilfslinien_in_fremder_ansicht`, `seiten.hilfslinien_fremd`): Der Rückleser liest je
  Ansicht den Körper (Rechteck der sichtbaren Kanten, `rueckleser.koerper`, `IstAnsicht.koerper`) und je lineares Maß
  beide Hilfslinien (`IstMass.hilfslinien`). Reicht eine Hilfslinie in den Körper einer anderen Ansicht samt 3 mm
  (`FREMD_RAND_MM`), ist das ein Hinweis Z-LES-1 („hilfslinie_in_fremder_ansicht“). `swki zeichnen` meldet dasselbe
  als `LESBARKEIT` (an den Live-Tests ein Fehler).
- **Hüllring** (Live-Befund beim Nachfahren): Die Angabe der Passbohrung stand jetzt links der Hauptansicht. Dort war
  die zweizeilige Form „2 × Ø4 H7 Ⓔ – 9 tief / Fase 0,5 × 45°“ frei. Der Ring um das E ist aber höher als die Zeile
  und lag auf „45°“ (LESBARKEIT „Fase 0,5 × 45°“). Das passiert an jeder Lage. Eine Textform, deren Hüllring in die
  Nachbarzeile reicht (`huellring_stoesst`, nach Zeichenzahl), wird nur noch gewählt, wenn es keine andere gibt; hier
  gilt dann die dreizeilige Form.

Ältere Prüfberichte ohne die neuen Felder lesen sich weiter (Defaults None, keine Prüfung).

Belege ohne SolidWorks: `tests/zeichnung/test_seiten.py` (Werte des Live-Stands der Säule),
`test_pruefen_hilfslinien.py`, `test_zeichnen_ohne_sw.py` (Vorwahl gegen Seitenwechsel, Hüllring). Die neue Prüfung
meldet am alten Blatt der Säule genau 210 (D1@f1) und 200 (D2@f5) „reicht in Zeichenansicht3“.

**Live 04.12.2026** (frisches SolidWorks 2025, vor jedem Lauf ohne fremde Dokumente):
- **Kamerasäule** `AP68-KS-R2` (Kopie über den Scratch-Treiber, A3 1:2): `zeichnung pruefen` bestanden ohne Mängel und
  ohne Z-LES-1. Vorher gab es zwei Hinweise an „200,00“.
  - 210, 200, 55, 15 ±0,02, 12,5 und 5 stehen rechts der Hauptansicht, außen; 162,9 steht links der Seitenansicht.
  - Zwischen den beiden Ansichten stehen keine Maße mehr. Keine Hilfslinie reicht in eine andere Ansicht.
  - Die Bohrungsangaben der Hauptansicht stehen jetzt links, in der Lücke. Sie sind frei und kreuzen nichts.
  - Die Angabe der Passbohrung ist dreizeilig.
- **Kamerahalter** `AP68-KH-R2` (A3 1:1): bestanden ohne Mängel und ohne Hinweise. Einzige Änderung: „44,14 ±0,10“
  steht links der Seitenansicht statt in der Lücke zur Hauptansicht.
- Teil-SHA-256 beider Teile nach dem Zeichnen unverändert (1595e2d8…, af4da55a…).
- `test_live_zeichnen.py` und `test_live_zeichnung_pruefen.py`: 19/19 wie vorher. Ohne SolidWorks 4679 grün;
  `swki api pruefe-code` ohne Befund (keine neuen API-Aufrufe, `IView.Position` wie bisher).

Grenzen:
- **Rücken der Nachbaransicht:** Im regulären Lauf rückte bei Säule und Halter nichts. Erzwungen (Scratch,
  `LUECKE_MM` = 30) rückte der Schnitt A-A des Halters 9,3 mm nach unten. Flucht, Beschriftung, Maße und Schraffur
  gingen mit, `zeichnung pruefen` blieb bestanden ohne Mängel (`scratchpad/les_ruecken.py`). Belegt ist damit nur das
  Rücken nach unten; seitlich nur per Unit-Test.
- **Strukturgrenze (Halter):** `abstaende` bemisst die Lücke vor der Lesbarkeitsschleife. Damals stand „10,00“ des
  Schnitts noch unten (Protokoll: Lage 58,5, Seite „-“). Erst der Seitenwechsel an „SCHNITT A-A“ (Nachbesserung A)
  holte es nach oben in die Lücke zur Hauptansicht. Dort teilen sich jetzt 15 / 40 (Hauptansicht) und 10 / 7,5
  (Schnitt) die 38,8 mm. Am Blatt liegen die Zahlen 8 mm auseinander, ohne Befund. Der Seitenwechsel prüft die Lücke
  nicht, anders als `_rueckt_frei` den Reihenabstand.
- Die Lücke wird nur zwischen der Hauptansicht und ihren direkten Nachbarn betrachtet.
- `huellring_stoesst` schätzt nach Zeichenzahl, nicht nach der Schriftbreite.
- Die Einzelheit hat im Rückleser keinen Körper (ihre Kanten sind die ganzen Modellkanten). Hilfslinien in eine
  Einzelheit prüft deshalb nur `swki zeichnen` (Rahmen aus dem Layout).
- Angaben (Bohrungsangaben) dürfen weiter in einer Lücke stehen. Die Regel gilt für Maße.

## Nachbesserung Prüfstation lauf-6 (Zeichnungsprüfer AP68-KH-R2 / AP68-KS-R2, 05.12.2026)

Anlass: Urteile des `zeichnungspruefer` zu lauf-6 (Kamerahalter nicht bestanden, Z-ANS-1 Langloch; Hinweise Z-LES-1 an
beiden Blättern). Je Punkt allgemein gelöst, mit Test ohne SolidWorks:
- **Funktionsmaß direkt** (`ursprung.entscheide`, `_funktionsflaechen`): ein neues Lagemaß (Ursprung außerhalb) zielt
  auf eine Kante, die eine Funktionsfläche ist – in `pruefung.masse_pruefen` gegen einen Punkt oder ein anderes
  Feature gemessen (eine Dicke am selben Feature zählt nicht) oder Anker eines Bezugs –, statt auf die Skizzenebene bzw.
  die nähere Kante. Kamerahalter: Montagefläche 2,50 ab der Anlagekante statt 7,50 (Kette 10 − 7,5 entfällt).
- **Schnittlinie neben der Mitte** (`zeichnen.schnitthoehe`): hat das geschnittene Merkmal senkrechte gerade Kanten
  (Langloch, Tasche), liegt die Schnittlinie 3 mm neben der Mitte, höchstens im halben Abstand zum Ende des geraden
  Teils; ein Kreis bleibt auf der Mitte. Vorher lag die Hilfslinie des Lagemaßes zur Langlochmitte (30,00) auf A-A.
  Versetzt wird zur Schnittansicht hin (Nachtrag lauf-6 neu gezeichnet): Pfeile und Kennbuchstaben stehen auf der
  anderen Seite, eine Pfeillänge (~12 mm) weit; 3 mm darüber stand das „A“ auf der Hilfslinie der oberen Bogenmitte.
  Ein Umsetzen wie beim Einzelheitenbuchstaben gibt es für die Schnittlinie nicht (`IDrSection` hat keine Textlage
  zum Setzen); der Pfeilschaft kreuzt jetzt die Hilfslinie der Langlochmitte (Linie über Linie, kein Text).
- **Kleinere Maße innen** (`reihen._seite_anlegen`, DIN 406-11): eine klemmende Zahl rückt ihr Maß nur noch nach
  außen, wenn dabei keine Hilfslinie eine Maßlinie zwischen deren Hilfslinien kreuzt. Kamerasäule: 5,00 steht wieder
  innen vor 12,50/15,00 (vorher zwei Reihen außen, ihre Hilfslinie kreuzte die 12,50). Bewusste Änderung zum Live-Fall
  18.11. („20,00“ eine Reihe außerhalb 30/40): die 20 bleibt innen, ihre Zahl steht außen (Test angepasst).
  Versetzt überlappende Spannen (12,50/15,00) kreuzen in jeder Reihenfolge einmal – unvermeidbar.
- **Kreuzendes Maß wechselt auf eine freie Gegenseite** (`reihen.reihen(gegenseiten=…)`, `zeichnen._gegenseiten`):
  kreuzt eine äußere Hilfslinie die Verlängerung der Maßlinie bis zur außen stehenden Zahl (Kamerahalter: „10,50 ±0,10“
  jenseits der Hilfslinie der 38,50), wechselt eines der beiden Maße auf eine Seite ohne Nachbaransicht, nur so tief,
  wie dort Platz ist. Die Zahl wählt zuerst Lagen ohne solche Kreuzung.
- **Hinweislinie** (`angaben.hinweis_lagen_bewertet(linien=…)`): kreuzt die Hinweislinie einer Bohrungsangabe eine
  Maß- oder Hilfslinie oder einen Pfeil, ist die Lage schlechter (1,5) als jede freie und jede nur nahe. Nachtrag:
  die Hinweislinie wird wie bei SolidWorks zur ersten Zeile gerechnet (zur Textmitte unter 45° verfehlte sie den Pfeil
  der 16,35, den sie traf), und kreuzt sie ohnehin, zählt die Nähe des Texts weiter (1,75) – sonst gewann nach
  Reihenfolge die Lage 25 mm mit dem Textanfang bei x 106,33, etwa 1,3 mm neben der Hilfslinie der 38,50 bei x 105
  (ANGABE_ZU_NAH f3, lauf-6 neu gezeichnet). Am oberen Loch des Kamerahalters kreuzt jede Lage unter 45° etwas (Maße
  darüber); gewählt ist jetzt 35 mm: Text frei, die Hinweislinie läuft weiter über die Hilfslinie der 38,50 und die
  Pfeilspitze der 16,35 (offen; jede weitere Stufung der Kreuzungen wirkt auf andere Zeichnungen). Läuft die
  Hinweislinie durch den eigenen Text (Live-Suite 05.12., LochbildZ „2 × Ø4 H7“: Text rechts vom Linienende über der
  Bohrung, Linie von unten an „8 tief“ und „Fase“ vorbei zur ersten Zeile), zählt die Lage 1,9 – schlechter als jede
  gekreuzte Hinweislinie, besser als ein Text auf einer fremden Linie (2). Die weitere Lage der Nachbesserung A
  (Text links vom Linienende über der Bohrung) hatte denselben Fehler und ist jetzt ebenfalls 1,9.
- **Schraffur** (`seiten.schraffur_seiten`, `zeichnen._schraffur_vorwahl`): in Schnittansichten nimmt jedes lineare
  Maß die Seite, auf der seine Hilfslinien kürzer durch die Schraffur laufen (Anfang der Hilfslinie am Ende der Kante,
  an der das Maß hängt); geht der Vorwahl und dem Seitenwechsel an „SCHNITT A-A“ vor (Organizer 05.12.: Funktionsmaß
  vor freier Seite). Kamerahalter 2,50: unten 11,5 mm, oben 48,5 mm → unten.
- **Stummelmaß an der Kante** (Organizer 05.12.2026, 1,50 „an die Stufe“; `seiten.stummel`): läuft in einer
  Schnittansicht auf beiden Seiten eine Hilfslinie durch die Schraffur oder parallel näher als 2,5 mm an einer Kante
  über mehr als 10 mm (täuscht eine Kante vor), steht das Maß außerhalb der Reihen 3 mm hinter dem Ende einer Kante,
  an der es hängt – Hilfslinien so kurz wie möglich und ohne Schraffur, Maßlinie außerhalb des Materials, Zahl außen
  auf der Seite ohne Schraffur. Kamerahalter 1,50: Maßlinie bei x 173, Hilfslinie bei y 68,5 3 mm, y 70 auf der Kante
  von Schenkel A, Zahl unter der Stufe (links lief die Hilfslinie bei y 70 15 mm durch die Schraffur, rechts 25 mm
  1,5 mm unter Schenkel A). Gibt es keinen solchen Ort (2,50), bleibt das Maß in der Reihe. Nachtrag: die Zahl
  meidet die Hilfslinien der Maße quer dazu, deren Reihe auf ihrer Seite liegt (die Maßlinie rückt in 1-mm-Schritten
  bis 5 mm weiter weg; 1,50 jetzt bei x 176, die Hilfslinie der 2,50 bei x 170 lief durch „1,50“), und die Reihen
  dieser Seite beginnen 1,5 mm hinter der Zahl (`seiten.stummel_vorlauf`; die Maßlinie der 2,50 lief durch „1,50“).
  Die Hilfslinien quer zum Stummel zählen auf beiden Seiten (`zeichnen._stummel_fremd`): vor der Reihenanlage steht
  ihre Seite nicht fest (Live-Suite 05.12., UrsprungZ: die 5,00 war vorab oben, kam nach unten, ihre Hilfslinie bei
  x 166 lief durch „2,00“ an der Maßlinie x 169).
- **Beschriftung des Schnitts unter das unterste Maß** (Organizer 05.12.2026; `seiten.beschriftung_lage`,
  `zeichnen._beschriftungen_setzen`): „SCHNITT A-A“ ist eine Notiz der Schnittansicht (`IView.GetFirstNote`, Live
  05.12.: Zeile 1 leer, Zeile 2 „SCHNITT “, Anker Mitte oben, `IAnnotation.SetPosition2` wirkt); nach jeder
  Reihenanlage rückt sie 2 mm unter das unterste Maß der Ansicht – nur nach unten, nur im Zeichenfeld, nie auf eine
  andere Ansicht oder das Schriftfeld; sonst bleibt sie. Kamerahalter: vorher lagen die Zahl der 1,50 und die
  Hilfslinien der 2,50 auf der Beschriftung.
- **Rückleser: Hilfslinie auf einer Kante** (`seiten.strecke_in_schraffur`): Stücke näher als 0,05 mm an einem Rand
  der Schraffur zählen nicht. Die 10,00 (Dicke Schenkel B) setzt am Skizzenpunkt y 80 an, ihre Hilfslinien liegen auf
  den Kanten von Schenkel B; gerade/ungerade auf dem Rand hatte 37,4 mm gemeldet (und 10,8 mm am Stummel 1,50).
- **Mittelpunktkreuze nur mit Maß** (Nutzer 05.12. „Ja, nur dann“; `anforderungen_setzen.marken_boegen`,
  `zeichnen._bogen_marken`, `IDrawingDoc.InsertCenterMark3(Einzeln)`): an jedem Bogen ohne Vollkreis, an dessen Mitte
  ein lineares Maß ansetzt (nach dem Umhängen der tolerierten Maße); das Maß hängt an der Bogenmitte (Skizzenmaß bzw.
  Zeichnungsmaß mit Bogenbedingung Mitte). Scheitert es: `KREUZ_NICHT_GESETZT` (Z-ANS-1).
- **Zeichnungsprüfung:** (a) eine Bogenmitte ohne Vollkreis ist nur mit Mittelpunktkreuz oder Mittellinie ein Bezug
  (`rueckleser.verdeckt`, Kreuze aus `IView.GetAnnotations`, Typ swCenterMarkSym), sonst Z-ANS-1; (b) Z-LES-1
  `hilfslinie_durch_schraffur` (`IstMass.schraffur`: Länge hier und auf der Gegenseite), nur wenn die Gegenseite
  weniger Schraffur hätte – unvermeidbar (2,50) kein Befund.
- Live 05.12.2026 (frisches SolidWorks 2025 je Test, `test_live_zeichnen.py` + `test_live_zeichnung_pruefen.py`):
  erster Lauf auf 23f0e45 15/19 – rot LochbildZ ×2 (Hinweislinie durch den eigenen Text), UrsprungZ („2,00“ von der
  Hilfslinie der 5,00 gekreuzt) und `test_zeichnung_pruefen[spannplatte_z]` (Z-UEB-1: die 50 stand im Haupt- statt im
  Einzelheitsbild; der Lauf fiel in eine Codeänderung, einzeln auf e230dd3 grün). Nach e230dd3 **19/19**. Vorschau
  Kamerahalter und Kamerasäule (Scratch-Kopien): `zeichnung pruefen` ohne Befund, Teil-SHA unverändert.

### Gesamtmaß je Achse (Zeichnungsprüfer lauf-6 Kamerahalter, Z-VOLL-1, 05.12.2026)

- **Befund:** lauf-6 des Kamerahalters (gezeichnet mit 0ffae3b) maschinell ohne Befund, vom `zeichnungspruefer` aber
  abgelehnt: die Teiltiefe 50 (Y 208,3…258,3) stand nirgends. Die Kamerasäule (210/24/25), die Spannplatte und
  SäuleZ bekommen ihre Gesamtmaße aus dem Grundkörper (Rechteck und Tiefe eines Features). Der Halter setzt sich in
  der Tiefe aus drei Features zusammen (f4 38,5 + f1 10 + f5 1,5), kein Feature hat die Gesamtstrecke. Die
  `MASS_ENTFAELLT` von D2@f4_skizze/D2@f5_skizze (Höhe 60, gleiche Strecke wie D2@f1_skizze) sind nicht die Ursache.
  Die 60 steht weiter.
- **Regel** (`massplan._gesamtmasse`): Jede Achse des Hüllquaders (`modell.huelle`) bekommt ein Gesamtmaß. Steht die
  Strecke schon im Plan (gleiche Lage, oder Längenmaß aus dem Modell mit gleichem Wert ohne eigene Strecke, z. B. am
  Polygon), kommt nichts dazu. Sonst legt die Kette der Features es fest, und es kommt als **Hilfsmaß in Klammern**
  dazu (`Mass.hilfsmass`, Kantenmaß `gesamt:<achse>`, Lage nach den bestehenden Regeln für Kantenmaße;
  `IDisplayDimension.ShowParenthesis`; scheitert das: `KLAMMER_NICHT_GESETZT`, Z-VOLL-1). Protokoll:
  `GESAMTMASS_HILFSMASS`. Betroffen in den Referenzen nur Kamerahalter z (50) und UrsprungZ z (42).
- **Prüfung** (`pruefen._abgleich`, `pruefe_vollstaendig`): Ein Hilfsmaß findet nur ein Maß in Klammern. Fehlt es,
  meldet `zeichnung pruefen` „fehlt: Gesamtmaß … als Hilfsmaß in Klammern“ als Z-VOLL-1. Z-UEB-1 lässt Maße in Klammern
  aus (wie bisher).
- **Grenze:** Ohne Hüllquader (Drehteil, Features außerhalb des Quadermodells) kommt kein Gesamtmaß dazu und wird
  keins geprüft. Dort bleibt es beim Zeichnungsprüfer.
- Vorschau Kamerahalter (Scratch-Kopie): „(50,00)“ links an Schnitt A-A, über die ganze Tiefe, frei; die übrigen
  Ansichten unverändert, `zeichnung pruefen` ohne Befund. Kamerasäule unverändert (14 Maße), ohne Befund.
  Die zwei Z-LES-1-Hinweise (Pfeilschaft A an der Hilfslinie der 30,00, Hinweislinie f3 an 38,50/16,35) bleiben
  Hinweise.
- **Offen:** Live-Suite nach fb66ab1 abgebrochen (5/19 grün, übrige 14 nicht gelaufen), weil ab dann keine neuen
  Platzierungs- oder Prüfregeln auf diesen Branch kommen (Nutzer 05.12.: Paket „Prüfung schärfen“ zuerst, Branch
  `claude/zeichnung-pruefung-schaerfen` ab fb66ab1). lauf-6 trägt noch das Halterblatt von 0ffae3b (sha256_slddrw
  87a0f977…, Urteil: Z-VOLL-1); die Säule ist bestanden (7c929ad7…). Den Halter zeichnet die Zeichnungs-Sitzung nach
  dem Paket neu, gegen die schärfere Prüfung (Nutzer 05.12.: „Nach dem Paket“).

## Spike Rückleser-Geometrie (Zeichnungsprüfung schärfen, Task 8, 05.12.2026)

Spike `spikes/zps_rueckleser_geometrie.py` an fünf eigenen Testzeichnungen (BuchseZ Z1S4-bz, SpannplatteZ Z1S4-spz,
Spannplatte Z1S4-stil, AP68-KH-R2 und AP68-KS-R2 aus Z1-URSPRUNG-PRUEFSTATION; Ansichtsmaßstab 1:1, 1:2 und eine
Einzelheit 1:1), SW 2025, schreibgeschützt geöffnet, nichts gespeichert. Abweichung = Abstand zur nächsten PDF-Linie
bzw. zur Ecke des PDF-Textrechtecks (`lesbarkeit.texte`, pymupdf).

| Datum | Member | Einheit, Koordinaten | Abweichung zum PDF | Folgerung |
|---|---|---|---|---|
| Maßlinie, Hilfslinien | `IDisplayDimension.GetDisplayData` → `IDisplayData.GetLineCount`, `GetLineAtIndex3` (Start/Ende ab Index 4) | m, Blatt absolut (auch bei 1:2 und in der Einzelheit) | ≤ 0,09 mm (Summe beider Enden) | Maßlinie = Linien parallel zur Pfeilrichtung durch eine Pfeilspitze; die übrigen sind Hilfslinien (Strichpunkt-Linien sind Mittellinien als Hilfslinien) |
| Pfeile | `IDisplayData.GetArrowHeadCount`, `GetArrowHeadAtIndex2` | Spitze und Richtung, m, Blatt absolut | Spitze liegt auf dem Maßlinienende | innen/außen aus der Richtung ablesbar; R-Maß: ein Pfeil |
| Maßzahl | `IDisplayData.GetTextCount`, `GetTextAtIndex`, `GetTextPositionAtIndex`, `GetTextHeightAtIndex`, `GetTextAngleAtIndex` | Position m Blatt absolut (nicht Versatz, wie die Hilfe sagt) = Ecke unten links im Leserichtungssystem; Höhe 3,5 mm; Winkel rad | waagerecht: x = PDF-x0 (0,00), y = PDF-y0 + 0,42; senkrecht (π/2): x = PDF-x1 − 0,42, y = PDF-y0 | Breite fehlt (`GetTextBoxAtIndex` nicht im Index): Rechteck = PDF-Textzeile, deren Ecke an der Position liegt (≤ 1 mm). Ø- und Ⓔ-Teile kommen als eigene Texte (`<MOD-DIAM>`, `<MOD-EP>`, Leertexte) – Vereinigung aller Treffer |
| Hinweislinien | `IAnnotation.GetLeaderCount`, `GetLeaderPointsAtIndex` | Feld aus Doubles [x, y, z] je Punkt, m, Blatt absolut (z ist ein Ansichtsversatz, ohne Bedeutung) | ≤ 0,16 mm (Notizen, Rauheit, Toleranzrahmen, 1:1 und 1:2) | direkt nutzbar |
| Kasten der Angabe | `IAnnotation.GetDisplayData` (Texte wie Maßzahl, Linien des Symbols/Rahmens) | wie Maßzahl | wie Maßzahl | Texte über PDF wie Maßzahl, Symbol/Rahmen aus den DisplayData-Linien ohne die Hinweislinie |
| Kanten je Ansicht | `IView.GetVisibleEntities2` über `anforderungen_setzen.sichtbare_kanten` (vorhandener Weg) | Blatt-mm; Kreise als (Mitte, Radius), Vollkreis: Anfang = Ende | ≤ 0,08 mm | reicht; Bögen als Polygon. Einzelheit: ganze Modellkanten, auf den Ansichtsrahmen zu beschneiden |
| Schnittlinie | `IView.GetSectionLineInfo2` an der Elternansicht, Zuordnung über `GetSectionLineStrings` („A“ ↔ Schnitt „A-A“) | Segmente relativ zur Ansichtsposition (m), Pfeile und Buchstaben absolut | Pfeilenden liegen auf der Linie (0,00) | Bei Maßstab 1 ist offen, ob die Segmente mit dem Ansichtsmaßstab skaliert sind (kein Schnitt mit Ansicht ≠ 1:1 vorhanden): beide Lesarten an den absoluten Pfeilenden prüfen, keine passt → `None` + Meldung. `GetSectionLines` liefert nur Objekte, `IDrSection.GetLineInf` steht nicht im Index |
| Lage der Ansichtsbeschriftung | Notiz der Schnittansicht (`IView.GetAnnotations`, Typ 6) mit Texten „SCHNITT “ und „A-A“ | wie Maßzahl | wie Maßzahl | Notiz der Ansicht, deren Text mit der Beschriftung endet; Rechteck über das PDF wie Maßzahl |
| Winkelmaße | – | – | – | in keiner Testzeichnung vorhanden (alle Maße Typ 2, 5, 11, 12); die Maßlinie eines Winkelmaßes ist ein Bogen (`GetArcCount`, `GetArcAtIndex` ohne Beschreibung im Index) → ausdrücklich ausgenommen (Ruling R3) |

Nicht im Spike: Schraffurstrecken (vorhandener Weg `schraffur_strecken`; der Rückleser meldet einen Lesefehler bisher
nicht als `SCHRAFFUR_UNGELESEN` – wird mit dem Rückleser nachgezogen).

## Regressionsblätter und Lauf A (Zeichnungsprüfung schärfen, Task 10, 05.12.2026)

**Lauf A:** Live-Suite Zeichnen und Prüfen mit `-m werkzeuge.live_frisch … --grenze-mb 4000`, Sammel-Schalter
`SWKI_PLATZIERUNG_SAMMELN`.
- Ablauf: 21:29–21:50 (20,7 min), 18/19 OK, 2 Neustarts von SolidWorks (Start 7790 MB, vor Test 12 4231 MB).
- Speicherspitze: 6155 MB.
- `--grenze-mb` prüft nur den Stand vor jedem Test. Spitzen über der Grenze sind damit möglich; der Plan hatte „Spitze
  < 4000 MB“ erwartet.
- Gegenüber der Live-Suite mit Neustart vor jedem Test entfallen 17 Neustarts zu je etwa 15 s.

**Einziger Fehler:** `test_zeichnen_ursprung_aussen` – „(42,00)“ fehlt im PDF-Text.
- Das Hilfsmaß ist gesetzt (`ShowParenthesis` zurückgelesen).
- Die Maßzahl ist senkrecht, im PDF-Text steht „ 42,00 “: Die Klammern kommen als Leerzeichen bzw. nicht als Text.
- Die Erwartung stammt aus fb66ab1 (Gesamtmaß als Hilfsmaß), nicht aus diesem Paket. Offen: Prüfung über die
  Rückleser-Eigenschaft statt über den PDF-Text, oder die Klammer im PDF anders finden.

**Blätter** (`tests/zeichnung/daten/blaetter/`), je Spec und Formatsatz eines:

| Blatt | Score (Baseline) |
|---|---|
| buchse | 10,52 |
| buchse_z_sw | 11,52 |
| einzelheit_spannplatte_z | 502,99 |
| kamerahalter | 143,14 |
| kamerasaeule | 16,0 |
| lochbild_z_sw | 101,0 |
| spannplatte | 510,99 |
| spannplatte_z | 502,99 |
| spannplatte_z_sw | 520,99 |
| ursprung_z | 313,20 |

- Dazu kommt `mini` (Testblatt).
- Die Kamerateile sind in einer Kopie des Auftrags gezeichnet (`zps-mess-kamerateile`, lauf-6, 35 s bzw. 31 s), nicht
  im Original-Lauf.
- Die Aufzeichnungen sind 50–220 KB groß.
- Den Score der Spannplatten treibt `text` (≈ 400): Das ist ein Punkt für den Messlauf (Task 11).

**Abnahme des Nutzens (Spec §5.5):** Die Logik von e230dd3 wurde in einer Wegwerf-Worktree zurückgenommen (Hinweislinie
durch den eigenen Text 1,9; `_stummel_fremd` wieder nur auf der Seite der Reihe).
- Erster Versuch: UrsprungZ war schlechter (316,2 → 320,2), LochbildZ aber besser (105 → 102).
  - Ursache: Der Score zählte jede Strecke. Die aufgezeichneten Linienlisten enthalten doppelte und kollineare Stücke;
    LochbildZ Aufruf 1 zählte 5 statt 3 Kreuzungen.
- Nach der Umstellung auf Kreuzungen je Kreuzungspunkt (5882325): LochbildZ 101 → 102 und UrsprungZ 313,2 → 317,2,
  beide abweichend und schlechter, Exit 1.
  - Die Lücke bei LochbildZ ist knapp (1,0) und hängt an den Gewichten.

**Nebenbefund:** `sammle` lief vor `_png`, die PNG fehlte in jedem Sammelordner. Behoben in 4801994; die PNGs aus Lauf A
sind aus den PDFs nachgerendert (110 dpi).

## Messlauf Z-LES-2 (Task 11, 05.12.2026)

Offline aus Lauf A (13 Prüfberichte mit `ist`, davon 2 Kamerateile): Lesbarkeit je Blatt mit dem aktuellen Code neu
bewertet (`pruefe_lesbarkeit` wie in `bewerte`, Meldungen über `soll_luecken`, Z-LES-2 zum Zählen scharf). Jeder
künftige Z-LES-2-Befund am PNG bzw. am Ausschnitt aus dem PDF beurteilt. `Z_LES_2_SCHARF` bleibt False (Task 12).

**Zählung Z-LES-2** (Summe über 13 Blätter): vorher 401, nach den Fixes offline 383, nach erneutem Lesen der Zeichnungen
19 (simuliert: Zonenbeschriftung aus dem Ist entfernt, weil die Prüfberichte keinen `OwnerType` tragen). Z-LES-1
(`hilfslinie_kreuzt`, `kreuzt_schnittlinie`) ist auf allen Blättern unverändert.

| Blatt | Befundart | Anzahl (vorher → nachher) | echt/Fehlalarm | Begründung |
|---|---|---|---|---|
| alle 13 (krampe und sw) | `ausserhalb` Angabe „A“…„F“, „1“…„8“ (Blatt1) | 28 je Blatt, 364 → 0 nach Neulesen | Fehlalarm | Zonenbeschriftung des Blattrahmens ist Blattformat. Der Rückleser lässt Notizen der Vorlage (`IAnnotation.OwnerType` = 2) im Rahmenband aus; Schriftfeld-Notizen und „Innenkanten R ≤ 1“ bleiben. Live bestätigt (06.12., Kamerahalter und Lauf B) |
| Kamerahalter | `hinweislinie_kreuzt` „3 × Ø3,4“ × Hilfslinie D3@f3_positionen (10,5) | 1 → 0 | Fehlalarm | Schnittpunkt im Kreis der eigenen Bohrung (1,69 mm von der Mitte, Radius 3,75), an der auch die Hilfslinie beginnt |
| Kamerahalter | `hinweislinie_kreuzt` „3 × Ø3,4“ × Hilfslinie 38,5, × Maßlinie 16,35 | 2 → 2 | echt | im PNG sichtbar |
| Kamerahalter | `hilfslinie_durch_koerper` D1@f4_skizze (38,5) | 1 → 0 | Fehlalarm | Hilfslinien liegen 59 mm auf den Körperkanten x = 105 und x = 66,5 und treten an der Oberkante aus |
| Spannplatte, SpannplatteZ (Ausschnitt, Stufe 4), SW-Rückfall ×3 | `hilfslinie_durch_koerper` D3@k1_skizze (24) | 6 → 0 | Fehlalarm | untere Hilfslinie 1 mm auf der Absatzkante, Austritt an der Ecke; die obere quert den Körper auf beiden Seiten (1 zu 1) |
| SW-Rückfall ×3 (Z1-Z14NEG-*) | `hilfslinie_durch_koerper` D1@k1_skizze (6) | 0 → 3 | echt (neu) | Hilfslinien laufen nach links durch die ganze Platte; rechts lägen sie nur auf den Absatzkanten. Vorher verdeckt: die Gegenseite zählte den Eckaustritt mit (2 zu 2) |
| LochbildZ ×2 | `hinweislinie_kreuzt` × Hilfslinien 90, 12, 21 | 4 je Blatt | echt | im PNG sichtbar, außerhalb des Körpers bzw. der Bohrung (21: 4,55 mm von der Mitte, Radius 3,75) |
| LochbildZ ×2 | `hinweislinie_kreuzt` × Hilfslinie 70 | 2 je Blatt → 0 | Fehlalarm (Ruling Controller 06.12.) | Die Hilfslinie der 70 liegt an der Kreuzung auf der Unterkante; sichtbar gequert wird nur die Körperkante |
| Spannplatte | `hinweislinie_kreuzt` „2 × Ø8 – 15 tief“ × Hilfslinie 120 | 1 → 0 | Fehlalarm (Ruling Controller 06.12.) | Kreuzung 1,3 mm neben der Ecke, Hilfslinie liegt dort auf der Unterkante |
| SpannplatteZ (Ausschnitt, Stufe 4, SW-Rückfall ×3) | `hinweislinie_kreuzt` „Ra 1,6“ × Hilfslinie 12 | 5 → 0 | Fehlalarm (Ruling Controller 06.12.) | Hilfslinie liegt an der Kreuzung auf der Unterkante |
| SW-Rückfall ×3 | `hinweislinie_kreuzt` „5 × M6 – 10 tief“ × Hilfslinie 120 | 3 → 0 | Fehlalarm (Ruling Controller 06.12.) | Hilfslinie liegt an der Kreuzung auf der Oberkante |
| SW-Rückfall ×3 | `text_ueber_text` „20,00 mit C“ | 3 | echt | Maßzahl über dem Schnittbuchstaben |
| SW-Rückfall ×3 | `ausserhalb` Maßzahl D1@g1_positionen (40) | 3 | echt | Zahlkasten bis y = 287,37, Zeichenfeld bis 287 |

**Fixes** (Tests in `test_pruefen_lesbarkeit_geometrie.py`, `test_rueckleser_geometrie.py`):
- `rueckleser.rahmenbeschriftung`: Notiz der Vorlage, Lage im Rahmenband (Blatt ohne `blatt.zeichenfeld`) → keine
  Angabe. Ist `OwnerType` nicht lesbar, bleibt die Notiz.
- `pruefen._in_eigener_bohrung`: Eine Hinweislinie kreuzt die Hilfslinie nicht, wenn der Schnittpunkt im Kreis der
  Bohrung liegt, an der beide ansetzen. Der Kreis muss in den Kanten der Ansicht rundum belegt sein; einzelne Sehnen
  eines anderen Kreises zählen nicht.
- `pruefen._ohne_deckung`: Stücke einer Hilfslinie auf einer Körperkante zählen bei `hilfslinie_durch_koerper` nicht
  mit, hier und auf der Gegenseite.
- `pruefen._auf_kante` (Ruling Controller 06.12.): Eine Hinweislinie kreuzt eine Hilfslinie nicht, wenn der
  Schnittpunkt auf dem Stück liegt, das kollinear auf einer sichtbaren Kante derselben Ansicht liegt. Dort quert sie
  im Bild nur die Körperkante, und eine Hinweislinie in den Körper darf das. Kreuzungen mit dem Stück außerhalb des
  Körpers und mit Maßlinien bleiben.

**Stand nach dem Neulesen:** 19 Z-LES-2-Befunde, alle echt: LochbildZ 4 je Blatt, Kamerahalter 2, SW-Rückfall
(Negativtests) je 3. Mit Z-LES-2 scharf fallen LochbildZ und der Kamerahalter durch; Spannplatte, SpannplatteZ, Buchse,
BuchseZ und Kamerasäule bestehen. Lauf B hat das für die Blätter der Live-Suite bestätigt, der Kamerahalter ist live
nachgeprüft (Abschnitt unten).

## Z-LES-2 scharf (Task 12, 06.12.2026)

- `Z_LES_2_SCHARF = True` in `swki/zeichnung/pruefen.py`: Z-LES-2 ist hart, `ok` der Lesbarkeit False bei einem Befund.
- Live geprüft (Controller, 06.12.): `IAnnotation.OwnerType` = 2 für die Zonenbeschriftung des Rahmens, sie wird ausgelassen;
  der Kamerahalter zeigt live genau die 2 simulierten Befunde `hinweislinie_kreuzt`.
- Erwartete Durchfaller mit echten Befunden: LochbildZ (4 je Blatt, beide Formatsätze; im Live-Test als
  `BEKANNT_LOCHBILD_MAENGEL` geführt), Kamerahalter (2, nicht in der Live-Suite), die Negativblätter im SW-Rückfall (je 3:
  `hilfslinie_durch_koerper` D1@k1, `text_ueber_text` „20,00 mit C“, `ausserhalb` Maßzahl D1@g1; im Original und im Negativ
  gleich, fallen beim Vergleich mit `_neue_maengel` heraus). UrsprungZ: die Schnittlinie kreuzt „A“ jetzt als
  Z-LES-2 `linie_durch_text` (`BEKANNT_URSPRUNG_MAENGEL`). Der Fehler „(42,00)“ in UrsprungZ stammt aus fb66ab1, nicht aus
  diesem Paket.
- **Lauf B** (06.12., `-m werkzeuge.live_frisch tests/live/test_live_zeichnen.py tests/live/test_live_zeichnung_pruefen.py
  --grenze-mb 4000`): 16 von 19 beim ersten Durchgang.
  - UrsprungZ scheitert wie in Lauf A an „(42,00)“ (fb66ab1). Die Zahl steht ohne Klammern im PDF-Text.
  - Beide LochbildZ-Fälle scheiterten an einem Fehler im Live-Test. Er las die Härte eines Mangels am `ok` seiner
    Prüfung ab, sodass die 6 Z-LES-1-Hinweise (`hilfslinie_kreuzt`) mitzählten. Behoben in f916cee: Z-LES-1 zählt dort
    nicht als hart. Danach bestanden beide LochbildZ-Fälle live (2 von 2).
  - Z-LES-2-Befunde je Blatt, live wie simuliert:
    - LochbildZ 4× `hinweislinie_kreuzt` (krampe und sw);
    - die drei Negativblätter je 1× `hilfslinie_durch_koerper`, `text_ueber_text` und `ausserhalb`;
    - Spannplatte, SpannplatteZ, Buchse und BuchseZ keine.
  - Keine Zonenbeschriftung als `ausserhalb`.
  - Die Negativtests und das Stufe-3-Teil (Krampe, `bestanden` True) bestehen.
  - Spitze 6047 MB (`--grenze-mb` prüft nur vor jedem Test).
- **Abschluss-Review (06.12.), Fix 154bf50:**
  - `rueckleser.koerper` nimmt den Radius eines Kreises nur noch in Draufsicht dazu. Eine Bohrung von der Seite blähte das
    Körperrechteck bis 11,5 mm auf; mit Z-LES-2 hart drohte daraus ein Fehlalarm `hilfslinie_in_fremder_ansicht`.
  - Die Platzierung (`zeichnen._koerper_je_ansicht`) rechnet weiter ihr eigenes Rechteck.
  - Live nachgeprüft: SpannplatteZ, BuchseZ, LochbildZ und Spannplatte grün (4 von 4).
  - Die LochbildZ-Erwartung (`bestanden` False, genau 4× `hinweislinie_kreuzt`) wartet auf die Bestätigung des Nutzers
    (Spec §5.6).
- **Hinweislinie über Hilfslinie (Nutzer 06.12.2026):**
  - Der Nutzer hat die 4 Kreuzungen im LochbildZ am Bild geprüft. SolidWorks könnte die Hilfslinie an der Kreuzung brechen,
    sonst „Wir können mit dem auch leben“.
  - Live-Sonde an einer Kopie der Kamerahalter-Zeichnung: Die Lücke `swDetailingDimBreakGap` steht schon auf 1,524 mm,
    `swDetailingDimBreakAroundArrow` auf False. Gebrochen wird aber nur bei Maßen mit dem Häkchen „Linien brechen“. Das
    Häkchen je Maß bietet die API von SW 2025 nicht (`IDisplayDimension`: nur `SetBrokenLeader2`, das betrifft den
    Maßtext). Ein Brechen ist also nicht möglich.
  - Deshalb ist „Hinweislinie kreuzt Hilfslinie“ jetzt Z-LES-1 (`hinweislinie_kreuzt_hilfslinie`, wie `hilfslinie_kreuzt`).
    Hart (Z-LES-2) bleiben Hinweislinie über Maßlinie, durch eine Pfeilspitze und über eine andere Hinweislinie
    (`hinweislinie_kreuzt`). Kreuzt eine Hinweislinie Maß- und Hilfslinie desselben Maßes, gibt es zwei Befunde.
  - LochbildZ besteht wieder (Krampe `bestanden` True, `BEKANNT_LOCHBILD_MAENGEL` entfällt). Der Kamerahalter behält
    1 harten Befund (Hinweislinie „3 × Ø3,4“ über die Maßlinie der 16,35); die Kreuzung mit der Hilfslinie der 38,5 ist
    ein Hinweis.

## Offen für Z1.3/Z1.4

- **Kamerahalter Rev2, beim nächsten Bau (Nutzer 05.12.2026: „Vorerst so lassen“; kein Neubau, keine Freigabe, Spec
  unverändert, gezeichnet wird weiter auf lauf-6):**
  - Anlageecke: eigener Zeichnungshinweis statt nur „Innenkanten R ≤ 1“ (Nutzer: „Hinweis scharfkantig“, Geometrie
    bleibt, kein Freistich). Text: „Innenecke Anlagestufe 1,50 (Schnitt A-A) scharfkantig, R ≤ 0,2“ und „übrige
    Innenkanten R ≤ 1“. Grund: Mit R ≤ 1 läge die Säulenkante nicht an beiden Anlageflächen satt an (Zeichnungsprüfer
    lauf-6, Hinweis).
  - Benennung kürzen (Nutzer: „Kürzen“) auf „Kamerahalter Rev2 Prüfstation AP 6.8“, gebildet wie bei der Säule.
  - Beides macht lauf-6 veraltet und kommt deshalb erst mit dem nächsten Bau: `eigenschaften.Benennung` ist eine
    Teileigenschaft in der .sldprt, kein Zeichnungsfeld. Der Baustand von lauf-6 (29.11.) trägt nur `spec_sha256`,
    deshalb darf sich ein dort schon vorhandenes Zeichnungsfeld (`zeichnungshinweise`) nicht ändern, nur eines
    dazukommen (`freigabe.gleicher_bau`; geprüft am 05.12. an einem Entwurf: beide Varianten veraltet).
- **Werkzeugpunkt: Zeichnungsfelder an alten Bauständen (Variante 2, Organizer 05.12.2026):** `gleicher_bau` für
  Baustände ohne `geometrie_sha256` transitiv machen. Der Stand gilt weiter, wenn sich die Spec nur in Zeichnungsfeldern
  von der aktuell freigegebenen Kopie unterscheidet und diese selbst zum Stand passt. Dazu prüfen, ob die Benennung
  ein Zeichnungsfeld werden soll (Schriftfeld am Blatt, `$PRP` wie Zeichnungsnummer); dann wichen Teileigenschaft und
  Zeichnung voneinander ab.

- **Teil-Specs als Nachbildung eines Profils/Kaufteils (Nutzer 29.11.2026):** nicht sicher erkennbar; dort `verfahren`
  setzen bzw. nicht zeichnen. **Bauweg alter Baugruppen-Läufe ohne `baustand`:** nur der Freigabezeitpunkt wird geprüft.
- **Maßplan-Lücken (Urteile des Zeichnungsprüfers, 28.11.):** Radius R20 und Schenkellage der Kabelnut, Kette
  16 + 4 = 20 über Seitenansicht und Schnitt, Nutlage doppelt (27 und 24 + 6/2), gespiegelte Tasche ohne „2 ד bzw.
  Symmetrie. Eigene Folgeaufgabe (Stufe 2/3). (Kernlochtiefe der Gewinde und der Fehlschluss von Z-GEW-1: erledigt
  04.12.2026, Abschnitt „Ursprung außerhalb“.)
- **Bauweg-Änderung braucht neue Freigabe (Plan 2026-12-04, offener Punkt):** Änderungsaufträge bauen aus der
  freigegebenen Kopie – eine reine Bauweg-Änderung braucht deshalb eine neue Freigabe, auch bei gleicher Prüfsumme.
  Für swki klären: Bauweg aus der Arbeitsdatei, Anforderungen aus der Kopie (wie bei Einzelteilen)?
- **Langloch-Marken – entschieden (Nutzer 05.12.2026, „Ja, nur dann“):** Mittelpunktkreuze an den Bögen und die
  Mittellinie des Langlochs nur, wenn ein Maß an ihnen hängt (Kamerahalter: Bogenabstand 30,00, „17,00 ±0,10“), sonst
  keine (18.11. gilt weiter). Umgesetzt 05.12. („Nachbesserung Prüfstation lauf-6“), live belegt 05.12. (Vorschau
  Kamerahalter, Live-Suite 19/19).
- **`halbzeug` ist kein reines Zeichnungsfeld:** Eine Änderung nur des Halbzeugs (Schriftfeld Rohmaß) macht einen
  gebauten Lauf veraltet (`freigabe.ZEICHNUNGSFELDER` enthält nur `zeichnungsnummer`, `werkstoff`,
  `zeichnungshinweise`). Die Felder Halbzeug und Rohmaß kommen noch als Teil-Eigenschaft (`$PRPSHEET`) ins Schriftfeld;
  als Zeichnungsfeld bräuchten sie das Umhängen wie Nummer und Werkstoff. Prüfen, ob `halbzeug` dazugehört (ändert die
  Geometrie nicht). Anlass: Prüfstation Rev2 auf 7075 (05.12.2026) – dort ohnehin Neubau wegen `material`.
- **Z-SCH-1 am PDF (Vorschlag – Nutzer entscheidet; mit Krampe-Format seit 28.11. erledigt, gilt nur noch im SW-Rückfall):** Bis zum Firmenschriftfeld (Z1.5) fällt damit jede Zeichnung
  durch, weil die SW-2025-Vorlage Benennung und Dokumentart nicht zeigt (auch an der Prüfstation). Alternative: bis
  Z1.5 nur als Hinweis führen.
- Bezugsvorschlag aus `deckungsgleich`-Verknüpfungen der Baugruppe (Design §4.1).
- Zahlenwert für `form_lage` mit `it` (Rundheit IT4/IT5) aus ISO 286 rechnen.
- Prüfung der Lage und Anzahl der Funktionsmerkmale am Modell (`ANFORDERUNG_GEAENDERT`, Design §4.2).
- Hinweis „Parameter in `toleranzen` treibt mehrere Maße“ (§4.1), Mindestradius beim Drahterodieren (§4.5).
- Kleinere Review-Punkte (Ledger „minor (deferred)“): weitere Plausibilitätsprüfungen der Toleranzfelder, Beleg je
  Feld im Hinweis, `lagersitz_gehaeuse` vom Nutzer bestätigen lassen, RWDR-Hinweis in der Auflösung.
