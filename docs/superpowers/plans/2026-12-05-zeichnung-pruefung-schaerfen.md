# Zeichnungsprüfung schärfen – Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Geometrisch eindeutige Lesbarkeitsfehler findet `swki zeichnung pruefen` als Mangel (Z-LES-2), der Prüfer
urteilt nur über den Rest, Regressionen der Platzierung zeigen sich offline.

**Architecture:** Neue harte Regel und Stand je Regel im Prüfbericht; Ausnahmeliste und Abdeckung im Katalog steuern den
Prüfer-Auftrag. Der Rückleser liefert Linien- und Textgeometrie; ein reines Modul `geometrie_pruefen` erhebt daraus die
Befunde. `zeichnen` zeichnet die reinen Platzierungsaufrufe auf; `werkzeuge.zeichnung_nachlauf` rechnet sie nach.

**Tech Stack:** Python 3 (venv), pytest, pymupdf, pywin32/COM (SolidWorks 2025 Student auf Rechner A), YAML.

**Spec:** `docs/superpowers/specs/2026-12-05-zeichnung-pruefung-schaerfen-design.md` (Abschnittsverweise „§“ beziehen
sich darauf).

## Global Constraints

- Python nur über `.venv\Scripts\python.exe`. In dieser Worktree fehlt die venv: `C:\Users\User\Documents\Projekte\SolidWorks-KI\.venv\Scripts\python.exe` mit Arbeitsverzeichnis = Worktree (Code der Worktree wird importiert, `PYTHONPATH=.`).
- Keine Befehle, die auf stdin warten (kein `python - <<EOF`); Skripte als Datei schreiben.
- Jeder neue SolidWorks-API-Aufruf: vorher `swki api methode <Interface.Member>` bzw. `swki api enum <Name>`; danach `swki api pruefe-code` ohne Befund (SW 2025).
- SolidWorks ist mit der Session „Recherche Zeichnungsableitung nach Norm“ geteilt. Live-Schritte nur durch den Controller, nach Prüfung offener Dokumente (`mcp__solidworks-mcp__list_open_documents` oder `werkzeuge.sw_neustart.instanzen`); fremde Dokumente offen → nicht starten, warten.
- Nur in Kopien arbeiten, nie in Läufen der anderen Session (Kamerateile lauf-6 nur als Kopie in einem eigenen Auftrag).
- Kein `git push`, kein `swki freigeben`, keine SolidWorks-Dateien ins Git.
- Platzierungslogik (`_lesbar_anlegen`, Stufen 1,5/1,75/1,9/2) nicht ändern. Erlaubt in `zeichnen.py`: Aufzeichnungs-Wrapper an Aufrufstellen, Lizenz in die Übergabe.
- `docs/zeichnungsableitung/ergebnisse.md`: nur anhängen.
- Texte, Kommentare, Meldungen deutsch; Maße an den Nutzer in mm.
- Commit-Trailer: `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Name des neuen Feldes je Prüfung: `stand` (Spec §5.1 nennt `regeln`, das Feld gibt es schon als Liste der IDs).

## Review Focus

1. Alter Prüfbericht ohne neue Felder (`stand`, Rückleser-Geometrie, Übergabe ohne `lizenz`): Prüfer-Auftrag, `swki bericht` und `ist_aus_dict` laufen ohne Fehler, Regeln gelten als nicht maschinell entschieden, Wasserzeichen nicht als Ausnahme. → Tests in Task 1, 3, 4, 6.
2. Prüfbericht ohne PDF (`pdf` None) oder ohne pymupdf: `stand["Z-LES-2"]` ist None, der Prüfer-Auftrag nennt Lesbarkeit als „bitte prüfen“, `bestanden` kippt nicht. → Test in Task 3 und Task 7.
3. Berührung statt Kreuzung: Hilfslinie endet an der Maßlinie, Hinweislinie endet an einer Kante, zwei Maße teilen eine Hilfslinie – kein Befund. → Tests in Task 5.
4. Einzelne Rückleserdaten fehlen (z. B. `zahl` None, `schnittlinie` None): nur die betroffene Teilprüfung entfällt, mit Grund im `hinweis`, die übrigen laufen. → Test in Task 7.
5. Unbekannter Aufrufname oder alte `schema` in einer Aufzeichnung: der Nachlauf meldet das Blatt als „nicht nachrechenbar“ (Exit 1 mit Grund), nie still übersprungen. → Test in Task 9.

## Reihenfolge und Live-Fenster

Ohne SolidWorks zuerst: Task 1–7 und 9 (in dieser Reihenfolge, Implementer nacheinander – eine Worktree, ein
Git-Index). Dann Task 8 (Spike, Rückleser). Danach nur **zwei** Läufe der Live-Suite:

- **Lauf A** (Task 10): sammelt je Blatt `platzierung.json`, Prüfbericht (mit `ist`) und PNG ein. Messlauf und
  Fehlalarme (Task 11) laufen danach offline über `ist_aus_dict` und `bewerte`.
- **Lauf B** (Task 12): nach dem Scharfschalten.

Vor jedem Live-Fenster: Zustand der verknüpften Sessions (`list_sessions {"linked": true}`) und offene Dokumente in
SolidWorks prüfen; arbeitet die andere Session gerade mit SolidWorks, nicht starten.

---

### Task 1: Regelkatalog Z-LES-2, Abdeckung, Stand je Regel, Berichtsmodus

**Files:**
- Modify: `swki/wissen/zeichnungsregeln.yaml`, `swki/zeichnung/regeln.py`, `swki/zeichnung/pruefen.py` (`_pruefung` ab Z. 75, `_nachtragen` Z. 1193, `MELDUNG_REGEL`/`NUR_BERICHT`/`soll_luecken` ab Z. 988)
- Test: `tests/zeichnung/test_regeln.py`, `tests/zeichnung/test_pruefen_hilfslinien.py` (bestehend, ggf. anpassen), neu `tests/zeichnung/test_pruefen_lesbarkeit_stand.py`

**Interfaces:**
- Produces: `Regel.abdeckung: str = "teil"` (`voll|teil|nein`), `Regel.abdeckung_luecke: str = ""`; Prüfungs-dict bekommt `stand: dict[str, bool | None]` (je ID in `regeln`: True = gelaufen ohne Befund, False = harter Mangel dieser Regel, None = nicht gelaufen oder nur Hinweisbefund); `pruefen.Z_LES_2_SCHARF: bool = False`; `pruefen.les_regel() -> str` (gibt `"Z-LES-2"` wenn scharf, sonst `"Z-LES-1"`); `pruefen._pruefung(..., nicht_gelaufen: tuple[str, ...] = ())` – IDs, deren Stand None ist, obwohl kein Befund vorliegt.

- [ ] **Step 1: Failing tests**

```python
def test_z_les_2_im_katalog():
    r = regel(lade_regeln(), "Z-LES-2")
    assert (r.pruefung, r.art, r.herkunft, r.abdeckung) == ("lesbarkeit", "hart", "projekt", "voll")

def test_abdeckung_vorgabe_und_werte():
    assert _regel().abdeckung == "teil"
    with pytest.raises(ValueError):
        _regel(abdeckung="halb")

def test_katalog_teil_hat_luecke():
    assert all(r.abdeckung_luecke.strip() for r in lade_regeln() if r.abdeckung == "teil")

def test_stand_je_regel():
    p = _pruefung("lesbarkeit", REGELN, ("Z-LES-1", "Z-LES-2"),
                  [{"regel": "Z-LES-2", "merkmal": "x", "text": "t"}])
    assert p["ok"] is False and p["stand"] == {"Z-LES-1": True, "Z-LES-2": False}
    p = _pruefung("lesbarkeit", REGELN, ("Z-LES-1", "Z-LES-2"), [], nicht_gelaufen=("Z-LES-2",))
    assert p["ok"] is None and p["stand"] == {"Z-LES-1": True, "Z-LES-2": None}

def test_lesbarkeit_meldung_nach_befundart():
    l = soll_luecken(["LESBARKEIT: text_ueber_text „2,00“ / „5,00“ bei 10/20 mm",
                      "LESBARKEIT: ausserhalb „12,00“ bei 300/5 mm"])
    assert [x["regel"] for x in l] == [les_regel()]          # nur ausserhalb bleibt
    assert "ausserhalb" in l[0]["text"]
```

- [ ] **Step 2: Run** `…python.exe -m pytest tests/zeichnung/test_regeln.py tests/zeichnung/test_pruefen_lesbarkeit_stand.py -q` → FAIL (Z-LES-2 fehlt, `abdeckung` unbekannt).

- [ ] **Step 3: Implement**
  - Katalog: Z-LES-2 wie Spec §5.1, dazu `abdeckung: voll`. Jede bestehende Regel bekommt `abdeckung` mit Kommentar (Begründung): `voll` nur, wo die Prüfung die Regel ganz abdeckt; im Zweifel `teil` mit `abdeckung_luecke` (Z-ANS-1: „Ø-, R- und Winkelmaße prüft `verdeckt` nicht; Darstellung der Ansichten“; Z-LES-1: `teil`, „Geschmack: Enge, Reihenfolge, Lage“). Kopfkommentar der YAML um die beiden Felder ergänzen.
  - `regeln.py`: Felder mit Vorgabe, Prüfung in `__post_init__`.
  - `_pruefung`/`_nachtragen`: `stand` berechnen und bei Nachträgen fortschreiben.
  - `soll_luecken`: `LESBARKEIT:` nach Befundart (Text nach dem Code bis zum ersten Leerzeichen): `ausserhalb` → `("lesbarkeit", les_regel())`; `text_ueber_text`, `linie_durch_text`, `hilfslinie_in_fremder_ansicht` → verworfen wie `NUR_BERICHT`; andere → Z-LES-1 wie bisher.
  - `pruefe_lesbarkeit`, `hilfslinien_in_fremder_ansicht`, `hilfslinien_durch_schraffur`: Befunde der Spec-Tabelle §5.1 mit Ziel Z-LES-2 über `les_regel()`; `ids = ("Z-LES-1", "Z-LES-2")`; ohne PDF bzw. ohne pymupdf `nicht_gelaufen=("Z-LES-2",)`.
  - `test_regeln.py` Z. 14: Z-LES-2 in die Liste.

- [ ] **Step 4: Run** `…python.exe -m pytest tests/zeichnung -q` → PASS (bestehende Tests: `ok` der Lesbarkeit bleibt im Berichtsmodus unverändert, weil `les_regel()` Z-LES-1 liefert).

- [ ] **Step 5: Commit** „Zeichnungsprüfung: Z-LES-2 (Berichtsmodus), Abdeckung je Regel, Stand je Regel im Prüfbericht“.

### Task 2: Ausnahmeliste und Lizenz in der Übergabe

**Files:**
- Create: `swki/wissen/zeichnung_ausnahmen.yaml`, `swki/zeichnung/ausnahmen.py`
- Modify: `swki/zeichnung/zeichnen.py` (`uebergabe(...)` Z. 1647: neuer Parameter `lizenz: str | None = None`; Aufrufer setzt ihn aus `swki.bestand.sw_bestand.lizenz(app, model)["sitzung"]`)
- Test: neu `tests/zeichnung/test_ausnahmen.py`, `tests/zeichnung/test_zeichnen_ohne_sw.py` (Übergabe)

**Interfaces:**
- Produces: `@dataclass(frozen=True) Ausnahme(id: str, text: str, grund: str, gilt: str | dict, erkennen: tuple[str, ...], offen: bool = False)` (`erkennen`: Stichworte, an denen `swki bericht` einen Hinweis der Ausnahme zuordnet; Groß-/Kleinschreibung egal); `lade_ausnahmen(pfad: Path | None = None) -> list[Ausnahme]`; `geltende(ausnahmen: list[Ausnahme], uebergabe: dict | None) -> list[Ausnahme]`; Übergabe-Feld `lizenz` (Text wie `sw_bestand._lizenz_eintrag`, z. B. `"swLicenseType_Student"`, oder fehlt).

- [ ] **Step 1: Failing tests**

```python
def test_katalog_laedt_vier_eintraege():
    assert [a.id for a in lade_ausnahmen()] == ["A-WASSERZEICHEN", "A-SCHRIFTFELD-EINGEPASST",
                                                "A-PROJEKTIONSSYMBOL", "A-SCHNITT-NICHT-UNTERSTUETZT"]

def test_wasserzeichen_nur_ohne_vollversion():
    a = lade_ausnahmen()
    ids = lambda u: {x.id for x in geltende(a, u)}
    assert "A-WASSERZEICHEN" in ids({"lizenz": "swLicenseType_Student"})
    assert "A-WASSERZEICHEN" not in ids({"lizenz": "swLicenseType_Full_Premium"})
    assert "A-WASSERZEICHEN" not in ids({})           # alte Übergabe: Prüfer meldet wie bisher
    assert "A-SCHRIFTFELD-EINGEPASST" in ids({})

def test_projektionssymbol_offen():
    assert next(x for x in lade_ausnahmen() if x.id == "A-PROJEKTIONSSYMBOL").offen is True

def test_uebergabe_traegt_lizenz():
    assert uebergabe([], {}, "sha", [], lizenz="swLicenseType_Student")["lizenz"] == "swLicenseType_Student"
    assert "lizenz" not in uebergabe([], {}, "sha", [])
```

- [ ] **Step 2: Run** `…pytest tests/zeichnung/test_ausnahmen.py -q` → FAIL (Modul fehlt).
- [ ] **Step 3: Implement** YAML wie Spec §5.2 plus `erkennen` (Wasserzeichen: „Wasserzeichen“, „Lehrprodukt“, „Educational“; Schriftfeld: „SCHRIFTFELD_EINGEPASST“, „eingepasst“; Projektionssymbol: „Projektionssymbol“; Schnitt: „SCHNITT_NICHT_UNTERSTUETZT“, „SCHNITT_NICHT_ERZEUGT“, „ungeschnitten“); Vollversion = Name beginnt mit `swLicenseType_Full` (wie `swki/bestand/ausgabe.py:32`). Lizenzabfrage im Aufrufer von `uebergabe` ohne neuen API-Member (Funktion `lizenz` existiert, Fehler → `None`, Feld fehlt).
- [ ] **Step 4: Run** `…pytest tests/zeichnung -q` → PASS.
- [ ] **Step 5: Commit** „Zeichnung: Ausnahmeliste bekannter Hinweise, Lizenz der Sitzung in der Übergabe“.

### Task 3: Prüfer-Auftrag und Agent-Datei

**Files:**
- Modify: `swki/durchlauf.py` (`zeichnungspruefer_auftrag` Z. 75), `.claude/agents/zeichnungspruefer.md`
- Test: bestehende Tests von `zeichnungspruefer_auftrag` (`grep -rn zeichnungspruefer_auftrag tests`) erweitern

**Interfaces:**
- Consumes: `stand` (Task 1), `Regel.abdeckung`/`abdeckung_luecke` (Task 1), `lade_ausnahmen`/`geltende` (Task 2), Übergabe `zeichnung/zeichnung.json` (`swki.zeichnung.zeichnen.uebergabe_datei`).
- Produces: `maschinell_entschieden(bericht: dict, regeln: list[Regel]) -> tuple[list[str], list[str]]` in `swki/zeichnung/pruefen.py` (entschieden, offen – offen mit Lücke als Text „Z-ANS-1 (teilweise: …)“).

- [ ] **Step 1: Failing tests**

```python
def test_entschieden_nur_voll_und_gelaufen():
    bericht = {"pruefungen": [
        {"id": "lesbarkeit", "regeln": ["Z-LES-1", "Z-LES-2"], "ok": None, "stand": {"Z-LES-1": None, "Z-LES-2": True}},
        {"id": "ansichten", "regeln": ["Z-ANS-1"], "ok": True, "stand": {"Z-ANS-1": True}}]}
    entschieden, offen = maschinell_entschieden(bericht, lade_regeln())
    assert "Z-LES-2" in entschieden and "Z-LES-1" not in entschieden
    assert any(o.startswith("Z-ANS-1 (teilweise") for o in offen)

def test_z_les_2_nicht_gelaufen_ist_offen():
    bericht = {"pruefungen": [{"id": "lesbarkeit", "regeln": ["Z-LES-1", "Z-LES-2"], "ok": None,
                               "stand": {"Z-LES-1": None, "Z-LES-2": None}, "hinweis": "kein PDF: …"}]}
    entschieden, offen = maschinell_entschieden(bericht, lade_regeln())
    assert "Z-LES-2" not in entschieden and any(o.startswith("Z-LES-2") for o in offen)

def test_alter_bericht_ohne_stand_alles_offen():
    entschieden, offen = maschinell_entschieden({"pruefungen": [{"id": "lesbarkeit", "regeln": ["Z-LES-1"], "ok": True}]},
                                                lade_regeln())
    assert entschieden == [] and any("Z-LES-1" in o for o in offen)

def test_auftrag_nennt_entschieden_offen_und_ausnahmen(tmp_path):
    text = zeichnungspruefer_auftrag(spec, 1, bericht_mit_sha_und_stand)
    assert "Maschinell entschieden" in text and "Nicht oder nur teilweise maschinell geprüft" in text
    assert "A-SCHRIFTFELD-EINGEPASST" in text
```

- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** Auftrag hängt drei Sätze an: „Maschinell entschieden (nicht systematisch nachprüfen): …“, „Nicht oder nur teilweise maschinell geprüft – bitte prüfen: …“, „Bekannte Ausnahmen (nie melden): <id>: <text>; …“. Agent-Datei: neuer Checklistenpunkt wörtlich aus Spec §5.3 (Widerspruch als Mangel mit Zusatz „maschinell nicht erkannt“; Ausnahmen nie melden). Urteilsformat unverändert.
- [ ] **Step 4: Run** `…pytest tests/zeichnung tests/test_durchlauf.py -q` → PASS.
- [ ] **Step 5: Commit** „Zeichnungsprüfer-Auftrag: maschinell entschieden aus Stand und Abdeckung, Ausnahmen“.

### Task 4: `swki bericht` sammelt Hinweise, Abbruchkriterium im Skill

**Files:**
- Modify: `swki/pruefung/bericht.py` (`zeichnung_urteil_hinweise` Z. 200, `_zeichnung_abschnitt` Z. 231), `.claude/skills/konstruieren/SKILL.md` (Abschnitt Zeichnung, um Z. 246)
- Test: bestehende Bericht-Tests (`grep -rln _zeichnung_abschnitt tests`)

**Interfaces:**
- Consumes: `lade_ausnahmen`, `geltende` (Task 2); Prüfbericht-Mängel mit `regel == "Z-LES-1"`.

- [ ] **Step 1: Failing tests** – Abschnitt „Hinweise zur Zeichnung (ändern oder hinnehmen)“ enthält Urteil-Hinweise und Z-LES-1-Befunde des Prüfberichts; ein Hinweis mit einem `erkennen`-Stichwort einer geltenden Ausnahme (z. B. „Wasserzeichen … Lehrprodukt“ bei Lizenz Student) fehlt, bei Vollversion steht er da; offene Ausnahmen stehen unter „Offene Entscheidungen“.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** Zuordnung Hinweis → Ausnahme über `Ausnahme.erkennen` (Task 2): ein Stichwort im Hinweistext genügt. Skill: Abbruchkriterium aus Spec §5.2 als zwei Sätze.
- [ ] **Step 4: Run** `…pytest tests -q -k bericht` und `tests/zeichnung` → PASS.
- [ ] **Step 5: Commit** „Bericht: Hinweise zur Zeichnung gesammelt ohne Ausnahmen; Abbruchkriterium im Skill“.

### Task 5: Reines Geometriemodul

**Files:**
- Create: `swki/zeichnung/geometrie_pruefen.py`
- Test: `tests/zeichnung/test_geometrie_pruefen.py`

**Interfaces:**
- Produces (alle Koordinaten Blatt-mm, `Strecke = tuple[tuple[float, float], tuple[float, float]]`, `Rechteck = (x0, y0, x1, y1)`):
  - `TOL_MM = 0.2`, `KOLLINEAR_MIN_MM = 1.0`
  - `kreuzen(a: Strecke, b: Strecke, tol: float = TOL_MM) -> bool` – echter Schnitt im Inneren beider Strecken; Endpunkt-Berührung (Abstand ≤ tol von einem Ende) zählt nicht.
  - `deckungsgleich(a: Strecke, b: Strecke, tol: float = TOL_MM) -> float` – Überlappungslänge kollinearer Strecken (0, wenn nicht kollinear).
  - `rechteck_trifft(r: Rechteck, s: Strecke) -> bool`, `rechtecke_ueberlappen(a: Rechteck, b: Rechteck) -> bool` (Wiederverwendung von `lesbarkeit._schneidet`/`_ueberlappt`, wenn passend).
  - `kreuzungen_mit(s: Strecke, kanten: list[Strecke]) -> int`.

- [ ] **Step 1: Failing tests**

```python
def test_kreuzen_echt_und_beruehrung():
    assert kreuzen(((0, 0), (10, 0)), ((5, -5), (5, 5)))
    assert not kreuzen(((0, 0), (10, 0)), ((10, 0), (10, 5)))      # Hilfslinie endet an der Maßlinie
    assert not kreuzen(((0, 0), (10, 0)), ((5, 0.1), (5, 5)))      # endet 0,1 mm daneben: Berührung
def test_deckungsgleich():
    assert deckungsgleich(((0, 0), (10, 0)), ((5, 0.05), (20, 0.05))) == pytest.approx(5, abs=0.1)
    assert deckungsgleich(((0, 0), (10, 0)), ((0, 1), (10, 1))) == 0
def test_kreuzungen_mit():
    assert kreuzungen_mit(((0, 5), (20, 5)), [((5, 0), (5, 10)), ((15, 0), (15, 10)), ((20, 0), (20, 10))]) == 2
```

- [ ] **Step 2–4:** Run → FAIL; implementieren; Run → PASS.
- [ ] **Step 5: Commit** „Zeichnung: reines Geometriemodul für Kreuzung, Deckung, Überdeckung“.

### Task 6: Neue Ist-Felder (ohne COM)

**Files:**
- Modify: `swki/zeichnung/ist.py`
- Test: `tests/zeichnung/test_ist.py`

**Interfaces:**
- Produces (alle mit Vorgabe `None`, Blatt-mm):
  - `IstMass.zahl: Rechteck | None`, `IstMass.masslinie: tuple[Strecke, ...] | None`, `IstMass.pfeile: tuple[tuple[float, float], ...] | None`
  - `IstAngabe.hinweislinien: tuple[tuple[tuple[float, float], ...], ...] | None` (Polylinien), `IstAngabe.rechteck: Rechteck | None`
  - `IstAnsicht.kanten: tuple[Strecke, ...] | None`, `IstAnsicht.schnittlinie: tuple[tuple[float, float], ...] | None`, `IstAnsicht.beschriftung_lage: Rechteck | None`

- [ ] **Step 1: Failing tests** – Rundreise `ist_aus_dict(json.loads(json.dumps(ist_zu_dict(ist))))` mit allen neuen Feldern gefüllt ergibt Gleichheit; ein dict ohne die Felder (alter Prüfbericht, z. B. `tests/zeichnung/daten/*` falls vorhanden) lädt mit `None`.
- [ ] **Step 2–4:** Run → FAIL; Felder und Umwandlung Liste→Tupel in `_mass`/`ist_aus_dict` ergänzen; Run `tests/zeichnung` → PASS.
- [ ] **Step 5: Commit** „Ist: Geometrie für Maßzahl, Maßlinie, Pfeile, Hinweislinien, Kanten, Schnittlinie, Beschriftung“.

### Task 7: Neue Lesbarkeitsprüfungen aus der Ist-Geometrie

**Files:**
- Modify: `swki/zeichnung/pruefen.py` (`pruefe_lesbarkeit` Z. 958 und neue Helfer daneben)
- Test: neu `tests/zeichnung/test_pruefen_lesbarkeit_geometrie.py`

**Interfaces:**
- Consumes: Task 1 (`les_regel`, `nicht_gelaufen`), Task 5, Task 6.
- Produces: `lesbarkeit_geometrie(ist: Ist, regeln: list[Regel], pdf_texte: list[tuple[str, Rechteck]] | None) -> tuple[list[dict], list[str]]` (Befunde, Gründe für nicht gelaufene Teilprüfungen). Befundarten (Merkmal = Art, Text nennt Maß/Angabe und Ansicht): `masslinie_kreuzt_masslinie`, `hinweislinie_kreuzt`, `linie_auf_schnittlinie`, `hilfslinie_durch_koerper`, `beschriftung_ueberdeckt`, `ausserhalb` (über `les_regel()`); `hilfslinie_kreuzt`, `kreuzt_schnittlinie` (immer Z-LES-1).

- [ ] **Step 1: Failing tests** – je Befundart ein Fall mit nachgebauter Geometrie aus den Prüfer-Urteilen 04./05.12. (Spec §6):
  - `test_hinweislinie_durch_pfeil_16_35`: Hinweislinie von „3 × Ø3,4“ läuft durch die Pfeilspitze von 16,35 und kreuzt die Hilfslinie von 38,50 (Seitenansicht Kamerahalter) → `hinweislinie_kreuzt`.
  - `test_hilfslinien_durch_koerper_5_50_17_00`: Hilfslinien vom Langloch nach oben durch zwei Körperkanten, Gegenseite 0 Kreuzungen → `hilfslinie_durch_koerper`; gleiche Lage, Gegenseite ebenfalls 2 → kein Befund.
  - `test_masslinie_kreuzt_hilfslinie_10_50`: Maßlinie 10,50 schneidet Hilfslinie 38,50 → `hilfslinie_kreuzt` mit Regel Z-LES-1.
  - `test_hilfslinie_30_kreuzt_schnittkennzeichnung`: Hilfslinie 30,00 quert Schnittlinie A → `kreuzt_schnittlinie` (Z-LES-1); liegt sie 3 mm auf ihr → `linie_auf_schnittlinie`.
  - `test_beschriftung_schnitt_a_a_ueberdeckt`: Rechteck „SCHNITT A-A“ überlappt Maßzahl → `beschriftung_ueberdeckt`.
  - `test_masslinien_kreuzen`: zwei Maßlinien kreuzen → `masslinie_kreuzt_masslinie`.
  - `test_ausserhalb_aus_zahl`: Zahlrechteck außerhalb des Zeichenfelds (`blatt.zeichenfeld(format_)`) → `ausserhalb`.
  - Review Focus 3: geteilte Hilfslinie, Hilfslinie endet an Maßlinie, Hinweislinie endet an Kante → keine Befunde.
  - Review Focus 4: `ist` ohne `schnittlinie` → nur Schnittlinien-Prüfungen entfallen, Grund in der Liste.
  - Review Focus 2: `pruefe_lesbarkeit(None, …, ist=ist)` → `stand["Z-LES-2"] is None`, Geometrie-Befunde trotzdem enthalten.
  - `test_eine_teilpruefung_fehlt_stand_none`: scharf, PDF da, aber `masslinie` überall None → `stand["Z-LES-2"] is None`, `hinweis` nennt „masslinie_kreuzt_masslinie“.
  - `test_berichtsmodus_stand_none`: Schalter False, alles gelesen, keine Befunde → `stand["Z-LES-2"] is None`.
  - Mit `Z_LES_2_SCHARF` per `monkeypatch` auf True: `masslinie_kreuzt_masslinie` macht `ok` False.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** in `pruefe_lesbarkeit` aufrufen; Gründe in `hinweis`. `stand["Z-LES-2"]` ist True nur, wenn **alle** Teilprüfungen (PDF und jede Geometrie-Befundart) liefen; fällt eine aus, `nicht_gelaufen=("Z-LES-2",)` und der Grund nennt die ausgefallene Teilprüfung. Im Berichtsmodus (`Z_LES_2_SCHARF` False) ist `stand["Z-LES-2"]` immer None. `hilfslinie_durch_koerper`: Gegenseite = Hilfslinie an die andere Seite gespiegelt (wie `IstMass.schraffur`), Befund nur bei mindestens einer Kreuzung weniger.
- [ ] **Step 4: Run** `…pytest tests/zeichnung -q` → PASS.
- [ ] **Step 5: Commit** „Zeichnungsprüfung: Kreuzungen, Schnittlinie, Körper und Beschriftung aus der Rückleser-Geometrie“.

### Task 8: API-Spike (live, Controller) und Rückleser

**Files:**
- Create: `spikes/zps_rueckleser_geometrie.py` (Wegwerf, versioniert wie andere Spikes)
- Modify: `swki/zeichnung/rueckleser.py` (`_masse` Z. 313, `_angaben` Z. 449, `_lies` Z. 493), `docs/zeichnungsableitung/ergebnisse.md` (anhängen)
- Test: `tests/zeichnung/test_rueckleser.py` (reine Umrechnungen), live `tests/live/test_live_zeichnung_pruefen.py` (ein Fall prüft, dass `zahl`, `hinweislinien`, `kanten` gefüllt sind)

**Interfaces:**
- Consumes: Task 6 Felder.
- Produces: gefüllte Felder; was nicht lesbar ist, bleibt `None` und erzeugt eine Rückleser-Meldung `GEOMETRIE_UNGELESEN: <Datum> – <Grund>` (in `NUR_BERICHT` eintragen: „Lücke der Geometrie; die betroffene Teilprüfung entfällt mit Grund“).

- [ ] **Step 1: API nachschlagen** – `swki api methode` für jeden Member der Spec-Tabelle §5.4 inkl. `IDisplayData.GetArrowHeadCount`, `IDisplayData.GetArrowHeadAtIndex2`, Linien-Member von `IDisplayData`, `IView.GetSectionLines`, `IAnnotation.GetLeaderPointsAtIndex`; Ergebnis (Parameterzahl, Rückgabe) in den Kopf des Spike-Skripts.
- [ ] **Step 2: Spike live** (Controller, nach Fremddokument-Prüfung): eigene Testzeichnung (Buchse Z aus einem Lauf der Live-Suite) öffnen, je Datum Werte lesen, gegen PDF-Textrechtecke (`lesbarkeit.texte`) vergleichen. Erwartet: Tabelle „Datum → Member, Einheit, Koordinatensystem, Abweichung zum PDF (mm)“.
- [ ] **Step 3: Tabelle an `ergebnisse.md` anhängen; Tor:** Rückleser-Code erst danach. Fällt ein Datum aus, Rückfall laut Spec §5.4 oder `None` + Meldung.
- [ ] **Step 4: Failing tests** für reine Umrechnungen (Ansichts- → Blatt-mm, Breite aus PDF-Treffer zur Zahl), dann Implementierung in `rueckleser.py`; Kanten über vorhandenes `anf`-Lesen (`GetVisibleEntities2`, `zeichnen._kanten`-Weg).
- [ ] **Step 5: Run** `…pytest tests/zeichnung -q` → PASS; `…python.exe -m swki api pruefe-code swki/zeichnung/rueckleser.py` → ohne Befund; live `tests\live_einzeln.py tests\live\test_live_zeichnung_pruefen.py --zeit 600` (Controller) → OK.
- [ ] **Step 6: Commit** „Rückleser: Geometrie der Maße, Angaben, Kanten, Schnittlinie (Spike 05.12.)“.

### Task 9: Aufzeichnung der Platzierung und Nachlauf-Werkzeug

**Files:**
- Create: `swki/zeichnung/aufzeichnung.py`, `werkzeuge/zeichnung_nachlauf.py`, `tests/zeichnung/test_nachlauf.py`, `tests/zeichnung/daten/blaetter/` (Testblatt `mini.platzierung.json`, `baseline.json`)
- Modify: `swki/zeichnung/zeichnen.py` (Aufrufstellen Z. 364 `radius_zahl_frei`, 869 und 1083 `hinweis_lagen_bewertet`, 1799 `reihen`, 1830 `beschriftung_lage`, 1887 `schraffur_seiten`, 1890 `stummel`, 1916 `vorwahl`; Schreiben von `zeichnung/platzierung.json` neben der Übergabe), `werkzeuge/__init__.py` (Übersicht)

**Interfaces:**
- Produces:
  - `SCHEMA = 1`; `class Aufzeichnung: def ruf(self, name: str, fn: Callable, *args, roh: dict | None = None, **kw)` → ruft `fn(*args, **kw)` unverändert, hängt `{"name", "runde", "args", "kw", "roh", "ergebnis"}` an; `als_dict(self, blatt: dict) -> dict`; `kodiere(obj) -> JSON-fähig` / `dekodiere(obj)` mit Typ-Marke für `LinMass` und Tupel.
  - Recorder auf Modulebene, keine Signaturänderungen: `aktiv: Aufzeichnung | None = None`, `starte() -> Aufzeichnung`, `beende() -> Aufzeichnung | None`, `ruf(name, fn, *args, roh=None, **kw)` (Modulfunktion: ohne aktive Aufzeichnung nur `fn(*args, **kw)`). `zeichnen` ruft `starte()` am Anfang und `beende()` vor dem Schreiben der Übergabe (auch im Fehlerfall in `finally`). Je Aufrufstelle ändert sich genau eine Zeile.
  - Größe: Wiederholte Listen (Kanten, Schraffur) je Ansicht einmal ablegen und per Schlüssel referenzieren, wenn ein Blatt sonst > 1 MB wird; Größe vor dem Commit der Testdaten prüfen (Ziel < 500 KB je Blatt).
  - Aufrufname `"stummel"`: `roh={"m", "umriss", "schraffur", "kanten", "masse"}`; der Nachlauf rechnet `zeichnen._stummel_fremd(m, masse)` und dann `seiten.stummel`. Gleiches Muster überall, wo `zeichnen.py` die Argumente rein baut.
  - `werkzeuge.zeichnung_nachlauf`: `nachrechnen(aufz: dict) -> dict` (`{"blatt", "abweichend": [<index>], "score": float, "fehler": str | None}`), `score(ergebnisse: list[dict]) -> float` aus `geometrie_pruefen` (Spec §5.5 Punkt 2), CLI `[--blatt NAME] [--baseline-erneuern]`, Exit 1 bei schlechterem Score oder `fehler`.

- [ ] **Step 1: Failing tests**

```python
def test_ruf_aendert_nichts():
    a = Aufzeichnung(); assert a.ruf("f", lambda x: x + 1, 1) == 2 and a.aufrufe[0]["ergebnis"] == 2
def test_kodieren_rundreise_linmass():
    m = LinMass(...)  # Felder aus reihen.py Z. 28
    assert dekodiere(json.loads(json.dumps(kodiere([m, (1.0, 2.0)])))) == [m, (1.0, 2.0)]
def test_nachlauf_mini_blatt_gleich():
    assert nachrechnen(json.loads(MINI.read_text("utf-8")))["abweichend"] == []
def test_nachlauf_alte_schema_meldet():
    assert nachrechnen({"schema": 0, "aufrufe": []})["fehler"]
def test_nachlauf_unbekannter_aufruf_meldet():
    assert nachrechnen({"schema": 1, "blatt": {}, "aufrufe": [{"name": "gibtsnicht"}]})["fehler"]
def test_alle_blaetter_nicht_schlechter_als_baseline():
    for f in BLAETTER.glob("*.platzierung.json"):
        r = nachrechnen(json.loads(f.read_text("utf-8")))
        assert r["fehler"] is None and r["score"] <= BASELINE[r["blatt"]["name"]] + 1e-9, r
```

  `mini.platzierung.json` von Hand mit je einem Aufruf `vorwahl`, `stummel`, `reihen` aus bestehenden Testdaten von `test_seiten.py`/`test_reihen.py`.
- [ ] **Step 2: Run** → FAIL.
- [ ] **Step 3: Implement** Wrapper an den Aufrufstellen (nur Umleitung durch `ruf`, Argumente unverändert); `platzierung.json` schreiben wie `schreibe_uebergabe` (atomar). Ohne SolidWorks testbar über `tests/zeichnung/test_zeichnen_ohne_sw.py`-Muster.
- [ ] **Step 4: Run** `…pytest tests/zeichnung -q` → PASS.
- [ ] **Step 5: Commit** „Zeichnung: Aufzeichnung der Platzierung, Nachlauf ohne SolidWorks mit Score und Baseline“.

### Task 10: Referenzblätter live erzeugen, Live-Suite mit Speichergrenze (Controller)

**Files:**
- Create: `tests/zeichnung/daten/blaetter/<blatt>.platzierung.json` (8 aus der Live-Suite + Kamerahalter, Kamerasäule), `baseline.json`
- Modify: `docs/zeichnungsableitung/ergebnisse.md` (anhängen)

- [ ] **Step 1:** Fremddokumente prüfen; dann Live-Suite mit Speichergrenze, Protokoll ins Scratchpad:
  `…python.exe -m werkzeuge.live_frisch tests\live\test_live_zeichnen.py tests\live\test_live_zeichnung_pruefen.py --grenze-mb 4000 --protokoll <scratchpad>\zps_live.jsonl` (im Hintergrund). Erwartet: gleiche Ergebnisse wie die Live-Suite 05.12. nach e230dd3 (19/19 OK), Spitze < 4000 MB, keine offenen eigenen Dokumente zwischen den Tests.
- [ ] **Step 2:** Je Blatt `platzierung.json`, `zeichnung.pruefbericht` (mit `ist`) und PNG einsammeln (Scratchpad für Bericht und PNG, `tests/zeichnung/daten/blaetter/` für die Aufzeichnung). `platzierung.json` der Testläufe einsammeln (Lauf-Ordner aus den Testprotokollen bzw. `tmp_path`-Ausgaben; nötigenfalls einen Schalter `SWKI_PLATZIERUNG_SAMMELN=<ordner>` im Testcode, der die Datei dorthin kopiert) und nach `tests/zeichnung/daten/blaetter/` legen.
- [ ] **Step 3:** Kamerahalter und Kamerasäule (Zeitlimit 30 min): Auftragsordner der anderen Session nur lesen; Spec, Freigabe-Kopie, Protokolle und Lauf in einen eigenen Auftrag `zps-mess-kamerateile` im Arbeitsordner kopieren, dort `swki zeichnen`; Aufzeichnung übernehmen. Nie im Original-Lauf zeichnen, kein `freigeben`. Braucht `zeichnen` den ganzen Baugruppen-Auftrag und klappt die Kopie nicht im Zeitlimit: Kamerateile weglassen, im Bericht nennen.
- [ ] **Step 4:** `…python.exe -m werkzeuge.zeichnung_nachlauf --baseline-erneuern`; `…pytest tests/zeichnung/test_nachlauf.py -q` → PASS.
- [ ] **Step 5: Nutzen-Abnahme** (nur bei sauberem Baum, am besten in einer Wegwerf-Worktree `git worktree add <scratchpad>/zps-revert HEAD`): Logik von e230dd3 probeweise zurücknehmen (`git show e230dd3 -- swki/zeichnung | git apply -R`; scheitert das wegen fb66ab1, die beiden Logikstellen von Hand: Hinweislinie durch den eigenen Text 1,9 in `angaben.hinweis_lagen_bewertet`, `fremd` in `zeichnen._stummel_fremd`) → `zeichnung_nachlauf` meldet LochbildZ und UrsprungZ abweichend **und** schlechter (Exit 1). Sonst Score erweitern (Task 9 nachbessern). Wegwerf-Worktree danach entfernen.
- [ ] **Step 6:** Dauer, Spitze und Ergebnis beider Läufe in `ergebnisse.md` anhängen; **Commit** „Regressionsblätter: 10 Aufzeichnungen und Baseline; Live-Suite mit --grenze-mb 4000“.

### Task 11: Messlauf im Berichtsmodus, Fehlalarme (offline aus Lauf A)

**Files:**
- Modify: Prüfcode aus Task 7/8 (nur Fehlalarme), `docs/zeichnungsableitung/ergebnisse.md`

- [ ] **Step 1:** Für jedes Referenzblatt die Prüfberichte aus Lauf A offline neu bewerten (`ist_aus_dict` + `bewerte` mit dem PDF aus Lauf A; ein kleines Skript im Scratchpad). Je Blatt und Befundart zählen.
- [ ] **Step 2:** Jeden Befund, der unter Z-LES-2 fallen würde, am PNG ansehen: echt oder Fehlalarm. Tabelle in `ergebnisse.md` anhängen.
- [ ] **Step 3:** Je Fehlalarm ein failing test in `test_pruefen_lesbarkeit_geometrie.py` (nachgebaute Geometrie), Prüfung beheben, Run → PASS. Erwartungen der Live-Tests werden hier nicht angefasst.
- [ ] **Step 4: Commit** „Zeichnungsprüfung: Messlauf Z-LES-2 im Berichtsmodus, Fehlalarme behoben“.

### Task 12: Z-LES-2 scharf schalten, Live-Erwartungen, Doku

**Files:**
- Modify: `swki/zeichnung/pruefen.py` (`Z_LES_2_SCHARF = True`), `tests/live/test_live_zeichnen.py` (Z. 487–488, 533), `tests/live/test_live_zeichnung_pruefen.py` (um Z. 185, `hart == luecke`), `CLAUDE.md` (Abschnitt Zeichnungsableitung), `.claude/skills/konstruieren/SKILL.md` (Live-Suite-Aufruf mit `--grenze-mb 4000`), `docs/zeichnungsableitung/ergebnisse.md`

- [ ] **Step 1:** Schalter auf True; `…pytest -q` (ganz, ohne SolidWorks) → bestehende Tests, die Lesbarkeit als Hinweis erwarten, nur dort anpassen, wo die Befundart laut Spec-Tabelle §5.1 Z-LES-2 ist; jede Anpassung im Commit-Text begründen.
- [ ] **Step 2:** Live-Erwartungen: `BEKANNT_URSPRUNG` → zusätzlich `("Z-LES-2", <Merkmal>)` in `BEKANNT_URSPRUNG_MAENGEL` mit demselben Kommentar; die Filterzeile Z. 533 lässt Z-LES-1 weiter durch. Bekannte Lücken in `test_live_zeichnung_pruefen.py` bleiben bekannt. Ein **neuer** echter Befund ändert keine Erwartung, sondern geht in den Abschlussbericht an den Nutzer.
- [ ] **Step 3:** Live-Suite wie Task 10 Step 1 (Controller) → Ergebnis wie dort, Abweichungen nur durch belegte echte Befunde.
- [ ] **Step 4:** Doku: CLAUDE.md (Z-LES-2, Ausnahmeliste, Nachlauf `-m werkzeuge.zeichnung_nachlauf`, Live-Suite `--grenze-mb 4000`), Skill, `ergebnisse.md` (Stand).
- [ ] **Step 5: Commit** „Zeichnungsprüfung: Z-LES-2 scharf; Live-Erwartungen und Doku“.

### Task 13: Abschluss

- [ ] **Step 1:** Auf den neuesten Stand von `claude/zeichnung-baugruppenteile` rebasen (Konflikte in `zeichnen.py`/`pruefen.py` sorgfältig lösen, Aufzeichnungs-Wrapper an neue Aufrufstellen anpassen).
- [ ] **Step 2:** `…pytest -q` (ganz) → PASS; `…python.exe -m swki api pruefe-code swki` → ohne Befund; `…pytest tests/zeichnung/test_nachlauf.py -q` → PASS.
- [ ] **Step 3:** Gesamtreview des Branches (Subagent, Code statt Schlussfolgerung).
- [ ] **Step 4:** Bericht an Nutzer und Mutter-Session: Commits, Messlauf-Tabelle, neue echte Befunde, Festlegungen aus Spec §8. Kein Push.
