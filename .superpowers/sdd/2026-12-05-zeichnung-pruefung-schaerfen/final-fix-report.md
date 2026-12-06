# Fix-Welle nach dem Abschluss-Review – Report

Grundlage: `final-fix-brief.md`, `final-review.md` (I1, I2, Minor 1, 8, 9). Kein SolidWorks gestartet, kein Push.
Alle Tests zuerst geschrieben und rot gesehen (TypeError bzw. fehlende Behauptung), dann behoben.

## I1 – `koerper` nimmt ±r nur für Kreise in Draufsicht (`swki/zeichnung/rueckleser.py`)

- Was: `koerper(kanten, achsen=None)`. Ein Kreis in Kantenansicht zählt mit den Endpunkten seiner Strecke
  (`kreis_strecken`), nicht mehr mit ±r in x und y. Draufsicht, schräge Lage und unbekannte Lage: wie bisher ±r.
- Gewähltes Kriterium: die Kreisachse in Ansichtskoordinaten (`_kreisachsen`, schon vorhanden), |z| normiert
  < `KANTENANSICHT_Z` (0,5). Herausgezogen als `_in_kantenansicht(achse)` und von `kreis_strecken` mitbenutzt, also
  dieselbe Entscheidung wie bei den `kanten` der Ansicht.
- Grund: Aus den Feldern der `Kante` allein ist die Kantenansicht nicht sicher ablesbar: Ein Vollkreis hat a = e in
  Draufsicht und in Kantenansicht (die Strecke entsteht erst aus der Achse), und ein Bogen in Kantenansicht ist von
  einem in Draufsicht an a, e nicht zu unterscheiden. Die Achse ist die eine Quelle, die der Rückleser ohnehin liest
  und mit der `kanten` schon gebaut werden. So können `koerper` und `kanten` nie verschieden urteilen.
- Der Rückleser liest die Achsen jetzt einmal je Ansicht (`_kreisachsen`) und gibt sie an `koerper` und
  `_kanten_der_ansicht` (neuer Parameter `achsen`, Vorgabe: selbst lesen, bestehende Aufrufe und Tests unverändert).
  Meldung „Kreislage unbekannt“ weiter höchstens einmal je Ansicht. Ist die Lage unlesbar (Achsen None), bleibt
  `koerper` bei ±r (wie `kreis_strecken` bei None) – `kanten` ist dann None und die Datenlücke gemeldet.
- Tests:
  - `tests/zeichnung/test_rueckleser_geometrie.py`: `test_koerper_bohrung_in_kantenansicht_blaeht_nicht_quer_auf`
    (Vollkreis und Bogen), `test_koerper_kreis_in_draufsicht_mit_radius` (Achse senkrecht, unbekannt, schräg).
  - `tests/zeichnung/test_pruefen_lesbarkeit_geometrie.py`:
    `test_fremde_hilfslinie_5_mm_neben_koerper_mit_bohrung_in_kantenansicht_kein_befund` (Bohrung Ø24 in Kantenansicht
    am Rand, alt: Rechteck bis x = 170, nachgemessen; Hilfslinie endet bei x = 165; kein Befund; dieselbe Hilfslinie
    bis x = 158 meldet weiter).
  - Der bestehende Test `test_koerper_aus_sichtbaren_kanten` (ohne Achsen, ±r) bleibt grün.
- Platzierung (`zeichnen._koerper_je_ansicht`, nicht angefasst): rechnet über `_kanten`/`_strecken` ein eigenes
  Rechteck: Vollkreise als 12-Eck mit Radius aus dem Modell, ohne Kreisachse. Es kennt die Kantenansicht also nicht,
  ist dort (Vollkreis, a = e) nicht enger als die Prüfung früher, sondern nach dem Code ebenfalls um die Bohrung
  geweitet; die beiden Rechnungen sind nicht gleich. Gemeinsame Körperfunktion wie im Review gewünscht: nicht
  umgesetzt (Vorgabe: Platzierung nicht umbauen); Folge für die Platzierung: ihr Abstand zu Nachbaransichten ist bei
  Bohrungen in Kantenansicht eher zu großzügig, kein Fehlalarm.

## I2 – `tests/live/test_live_zeichnung_pruefen.py`

- `BEKANNT_LOCHBILD_MAENGEL = {("lesbarkeit", "Z-LES-2", "hinweislinie_kreuzt"): 4}` (dict mit Anzahl).
- Die Schlüssel-Prüfungen (`aus_dem_lesen`, `hart == luecke | bekannt.keys()`) laufen weiter über die Schlüssel;
  zusätzlich zählt ein `Counter` die harten Mängel dieser Art und vergleicht mit der Zahl (4). Ein fünfter (oder
  ein verschwundener) `hinweislinie_kreuzt` lässt die Live-Suite scheitern.
- Kommentar: „Nutzerbestätigung ausstehend (Spec §5.6, Abschluss-Review 06.12.2026)“. Erwartung `bestanden` False für
  LochbildZ unverändert, die Entscheidung bleibt beim Nutzer.
- `pytest tests/live/test_live_zeichnung_pruefen.py --collect-only -m sw -q`: 10 Tests gesammelt, fehlerfrei. Nicht
  live gelaufen (kein SolidWorks).

## Minor 1 – `pruefen._GEO_DATEN["hinweislinie_kreuzt"]`

- `"kanten"` ergänzt. Test `test_hinweislinie_kreuzt_braucht_kanten_ohne_kanten_nicht_voll_gelaufen`: eine Ansicht
  ohne Kanten → `hinweislinie_kreuzt` steht unter den nicht geprüften Teilprüfungen (Grund nennt „Kanten“), wie bei
  `hilfslinie_durch_koerper`.

## Minor 8 – `swki/durchlauf.py` `lies_uebergabe`

- Nicht-dict-JSON (Liste, Zahl, String, null) → `None`. Test
  `tests/zeichnung/test_pruefer_auftrag.py::test_lies_uebergabe_nur_ein_dict_sonst_none` (auch kaputtes JSON und
  fehlende Datei).

## Minor 9 – `werkzeuge/zeichnung_nachlauf.py` `_n_stummel`

- `assert not kw` mit Grund. Sicher, weil die einzige Aufzeichnungsstelle (`zeichnen.py`, `aufz.ruf("stummel", …)`)
  nur Positionsargumente und `roh=` übergibt; Nachlauf über alle 11 Referenzblätter bestätigt es (Exit 0).

## Ergebnisse

- `pruefe-code swki`: `befunde: []`.
- `pytest tests/zeichnung -q`: 1051 passed (vor Minor 1/8/9 gemessen; Gesamtlauf siehe unten).
- `-m werkzeuge.zeichnung_nachlauf`: Exit 0, alle 11 Blätter „gleich“, Scores unverändert zur Baseline, keine
  Baseline-Erneuerung.
- Gesamtlauf `pytest -q`: siehe Ergänzung am Ende dieses Reports.

## Bedenken

- Platzierung und Prüfung rechnen weiter zwei verschiedene Körperrechtecke (s. I1).
- Bei unlesbarer Kreislage fällt `koerper` auf ±r zurück (Fehlalarm-Richtung), die Ansicht trägt dann ohnehin
  `kanten=None` und die Meldung `GEOMETRIE_UNGELESEN`. Live-Bestätigung der neuen Körperrechtecke (Spannplatte
  Zeichenansicht3, Buchse Schnitt A-A) steht aus (kein SolidWorks); die Zahlen im Review stammen aus Lauf B.
- I2: Nutzerbestätigung zur Erwartung LochbildZ `bestanden` False weiter offen.

## Ergänzung: Gesamtlauf

- `pytest -q` (nach allen Änderungen): 4920 passed, 230 deselected (sw), 38 Warnungen (bekannt, optuna).
- `pytest tests/zeichnung/test_nachlauf.py -q`: grün.
