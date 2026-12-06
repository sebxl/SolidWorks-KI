"""Zeichnungsableitung Z1.3 Stufe 1: zeichnen.py ohne SolidWorks – Laufwahl und Ansichtserzeugung mit Fake-COM
(Review I1, I5)."""

import math
from dataclasses import replace
from pathlib import Path

import pytest

from swki.zeichnung import anforderungen_setzen as anf
from swki.zeichnung import zeichnen as z
from swki.zeichnung.ansichten import Ansicht
from swki.zeichnung.massplan import Mass


def _lauf(n, bestanden):
    return {"lauf": n, "bestanden": bestanden, "bau": "ok", "code_maengel": 0, "pruefer": "bestanden" if bestanden else None}


def test_letzter_bestandener_lauf(monkeypatch):
    monkeypatch.setattr(z, "lies_laeufe", lambda p: [_lauf(1, True), _lauf(2, False)])
    assert z.lauf_waehlen(None, None)[:2] == (1, [])


def test_kein_bestandener_lauf_fehler(monkeypatch):
    monkeypatch.setattr(z, "lies_laeufe", lambda p: [_lauf(1, False)])
    with pytest.raises(z.ZeichnungFehler) as e:
        z.lauf_waehlen(None, None)[:2]
    assert e.value.daten["code"] == "ZEICHNUNG_LAUF_NICHT_BESTANDEN" and "--lauf" in str(e.value)


def test_ausdruecklicher_lauf_mit_meldung(monkeypatch):
    monkeypatch.setattr(z, "lies_laeufe", lambda p: [_lauf(1, False)])
    lauf, meldungen = z.lauf_waehlen(None, 1)[:2]
    assert lauf == 1 and any("nicht bestanden" in m for m in meldungen)


class _View:
    def __init__(self, name):
        self.GetName2, self.GetOutline, self.Position, self.ScaleDecimal, self.Angle = name, (0.1, 0.1, 0.2, 0.15), (0.15, 0.125), 1.0, 0


class _Drw:
    def __init__(self):
        self.n, self.schnitte, self.label = 0, 0, None
        self.Extension = type("E", (), {"SelectByID2": lambda *a: True})()
        self.SketchManager = type("S", (), {"CreateLine": lambda *a: object()})()

    def _neu(self):
        self.n += 1
        return _View(f"Zeichenansicht{self.n}")

    def CreateDrawViewFromModelView3(self, *a):
        return self._neu()

    def CreateUnfoldedViewAt3(self, *a):
        return self._neu()

    def CreateSectionViewAt5(self, x, y, z, label, *a):
        self.schnitte += 1
        v = self._neu()
        v.GetName2 = f"Schnittansicht {label}-{label}"
        v.GetSection = type("Sch", (), {"GetLabel": self.label or label})()  # `label`: so trägt ihn SolidWorks
        return v

    def ActivateView(self, name):
        return True


def test_fraesteil_schnitt_nicht_unterstuetzt_wird_gemeldet():
    drw = _Drw()
    views, schnitt, meldungen, _ = z._erzeuge(drw, None, z.Path("t.sldprt"),
                                              [Ansicht("haupt", "*Oben"), Ansicht("drauf", None, schnitt=True)])
    assert set(views) == {"haupt", "drauf"} and schnitt is None and drw.schnitte == 0
    assert any("SCHNITT_NICHT_UNTERSTUETZT" in m for m in meldungen)


def test_drehteil_laengsschnitt_aus_stirn():
    drw = _Drw()
    views, schnitt, meldungen, buchstaben = z._erzeuge(drw, None, z.Path("t.sldprt"),
                                                       [Ansicht("seite", "*Oben"), Ansicht("haupt", None, schnitt=True)])
    assert schnitt == "Schnittansicht A-A" and drw.schnitte == 1 and meldungen == [] and buchstaben == {"A"}


def test_schnittbuchstabe_ohne_bezugsbuchstaben():
    """Runde E: Schnitte ab A vorwärts ohne I, O, Q und ohne die Bezugsbuchstaben (SpannplatteZ: Bezüge A, B →
    Schnitt C-C); der Buchstabe wird nach Wirkung geprüft (`IView.GetSection` → `IDrSection.GetLabel`)."""
    assert [z.schnitt_buchstabe(i) for i in range(4)] == ["A", "B", "C", "D"]
    assert z.schnitt_buchstabe(0, {"A", "B"}) == "C"
    alle = [z.schnitt_buchstabe(i) for i in range(23)]
    assert not {"I", "O", "Q"} & set(alle) and len(set(alle)) == 23 and alle[-1] == "Z"
    drw = _Drw()
    views, schnitt, meldungen, _ = z._erzeuge(drw, None, z.Path("t.sldprt"),
                                              [Ansicht("seite", "*Oben"), Ansicht("haupt", None, schnitt=True)],
                                              {"A", "B"})
    assert schnitt == "Schnittansicht C-C" and meldungen == []
    drw = _Drw()
    drw.label = "A"                                                  # SolidWorks übergeht den verlangten Buchstaben
    _, _, meldungen, _ = z._erzeuge(drw, None, z.Path("t.sldprt"),
                                    [Ansicht("seite", "*Oben"), Ansicht("haupt", None, schnitt=True)], {"A", "B"})
    assert meldungen == ["SCHNITT_BUCHSTABE: „C“ verlangt, Schnitt trägt „A“"]


def test_buchstaben_aus_gemeldet_statt_indexerror():
    """Runde E: Gehen die Buchstaben aus, kommt None (Meldung beim Aufrufer), kein IndexError."""
    alle = set("ABCDEFGHJKLMNPRSTUVWXYZ")
    assert z.schnitt_buchstabe(0, alle) is None and z.einzelheit_buchstabe(0, alle) is None
    assert z.schnitt_buchstabe(23) is None and z.einzelheit_buchstabe(23) is None
    meld: list = []
    assert z._einzelheit(None, None, {"haupt": None}, "haupt", [("t1", ["D1"])], [], {}, set(), None, {}, meld) is None
    assert meld == ["EINZELHEIT_BUCHSTABE: kein freier Buchstabe – Einzelheit entfällt"]
    drw = _Drw()
    _, _, meldungen, _ = z._erzeuge(drw, None, z.Path("t.sldprt"),
                                    [Ansicht("seite", "*Oben"), Ansicht("haupt", None, schnitt=True)], alle)
    assert meldungen[0].startswith("SCHNITT_BUCHSTABE: kein freier Buchstabe") and drw.schnitte == 1


def test_zeichnungsname_kurz():
    """Schriftfeld: das ISO-Muster zeigt den Dateinamen groß (Nutzer 17.11.2026: Titel zu groß)."""
    assert z.zeichnungsname({"name": "Buchse"}) == "Buchse"
    assert z.zeichnungsname({"name": "Buchse", "eigenschaften": {"Zeichnungsnummer": "Z-1044-01"}}) == "Z-1044-01"


# --- Stufe 3 Task 4: Angaben und Textzusätze ------------------------------------------------------------------------



class _KantenView:
    """Ansicht ohne sichtbare Kreiskanten; jeder Zugriff auf die Zeichnung wäre ein Fehler."""

    def __init__(self):
        self.ModelToViewTransform, self.ScaleDecimal = object(), 1.0

    def GetVisibleEntities2(self, leer, typ):
        return ()


def _angabe(achse):
    return Mass("g1:angabe", "angabe", "angabe", 0.0, "g1", text="5 × M6 – 10 tief", achse=achse, modus="flach")


def test_angabe_ohne_passende_ansicht_gemeldet():
    """Review Focus 1: keine Ansicht blickt entlang der Achse der Angabe → Meldung, kein Absturz, kein Hinweis."""
    views = {"haupt": _KantenView(), "seite": _KantenView()}
    hinweise = []
    meld = z._angaben_setzen(object(), None, views, [_angabe(2)], {"haupt": 1, "seite": 0}, hinweise=hinweise)
    assert meld == ["ANGABE_OHNE_ANSICHT: g1"] and hinweise == []


def test_angabe_ohne_kreiskante_gemeldet():
    views = {"haupt": _KantenView()}
    meld = z._angaben_setzen(object(), None, views, [_angabe(1)], {"haupt": 1})
    assert meld == ["ANGABE_OHNE_ANSICHT: g1"]


def test_angabe_ohne_achse_gemeldet():
    meld = z._angaben_setzen(object(), None, {"haupt": _KantenView()}, [_angabe(None)], {"haupt": 1})
    assert meld == ["ANGABE_OHNE_ANSICHT: g1"]


class _ZusatzDim:
    def __init__(self, name):
        self.FullName, self.texte = f"{name}@Teil.Part", {}

    def GetDimension2(self, i):
        return self

    def SetText(self, teil, text):
        self.texte[teil] = text
        return True


def test_zusaetze_an_passenden_anzeigemassen():
    teilung, fase, andere = _ZusatzDim("D3@m1"), _ZusatzDim("D1@fa1"), _ZusatzDim("D1@t1_skizze")
    view = type("V", (), {"GetDisplayDimensions": lambda s: (teilung, fase, andere)})()
    plan = [Mass("D3@m1", "modell", "abstand", 30.0, "m1", name="D3@m1", praefix="4 × ", suffix=" (= 120)"),
            Mass("D1@fa1", "modell", "fase", 1.0, "fa1", name="D1@fa1", suffix=" × 45°"),
            Mass("D1@t1_skizze", "modell", "laenge", 20.0, "t1", name="D1@t1_skizze"),
            _angabe(1)]
    assert anf.zusaetze_setzen({"haupt": view}, plan) == []
    assert teilung.texte == {1: "4 × ", 2: " (= 120)"}
    assert fase.texte == {2: " × 45°"}            # kein leeres Präfix (würde z. B. <MOD-DIAM> löschen)
    assert andere.texte == {}


def test_planzahlen_trennen_masse_und_angaben():
    """Ruling A: `masse.plan` zählt nur Maße (modell/neu), Angaben getrennt."""
    plan = [Mass("a", "modell", "laenge", 1.0, "f1", name="a"), Mass("b", "neu", "durchmesser", 2.0, "f1"),
            _angabe(1)]
    assert z._planzahlen(plan) == (2, 1)


class _Ann:
    def __init__(self, x_mm, y_mm):
        self.GetPosition = (x_mm / 1000, y_mm / 1000, 0.0)


def _hinweis(lage=(150.0, 260.0)):
    h = z._Hinweis("g1", ("5 × M6 – 10 tief", "Senkung Ø6 × 90°"), _Ann(168.0, 255.2), "haupt",
                   [(None, ((146.0, 240.0), 1.5))], 0,
                   (111.0, 190.0, 211.0, 250.0), (40.0, 11.0), (20.0, -4.1), lage=lage)
    h.verworfen.append((1.0, 2.0))
    return h


def test_hinweis_am_pdf_vermessen():
    """Live 19.11.: INote.GetExtent taugte nicht – Größe und Versatz aus den Zeilen im PDF."""
    h = _hinweis()
    pdf = [("5 × M6 – 10 tief", (168.0, 250.2, 201.3, 256.6)), ("Senkung Ø6 × 90°", (168.0, 245.7, 207.8, 252.1)),
           ("5 × M6 – 10 tief", (20.0, 20.0, 50.0, 25.0))]
    assert z._hinweise_vermessen([h], pdf) == [h]
    assert h.groesse == pytest.approx((39.8, 10.9)) and h.versatz == pytest.approx((19.9, -4.05))
    assert h.vermessen and h.verworfen == []
    assert z._hinweise_vermessen([h], pdf) == []  # nur einmal


def test_hinweis_ohne_zeile_im_pdf_behaelt_schaetzung():
    h = _hinweis()
    assert z._hinweise_vermessen([h], [("5 × M6 – 10 tief", (168.0, 250.2, 201.3, 256.6))]) == []
    assert h.groesse == (40.0, 11.0) and h.vermessen


def test_befund_gehoert_zum_hinweis():
    h = _hinweis()
    assert z._hinweis_zu(z.Befund("linie_durch_text", "Senkung Ø6 × 90°", (168, 246, 208, 252)), [h]) is h
    assert z._hinweis_zu(z.Befund("text_ueber_text", "30,00", (160, 250, 170, 255), "5 × M6 – 10 tief"), [h]) is h
    assert z._hinweis_zu(z.Befund("linie_durch_text", "30,00", (160, 250, 170, 255)), [h]) is None
    assert z._hinweis_zu(z.Befund("text_ueber_text", "5 × M6 – 10 tief", (168, 250, 201, 256), "Senkung Ø6 × 90°"),
                         [h]) is None  # zwei Zeilen desselben Hinweises


class _NotizAnn:
    def __init__(self, drw, hinweislinien=1):
        self.drw, self.lage, self.GetLeaderCount = drw, None, hinweislinien

    def SetPosition2(self, x, y, z):
        self.lage = (x * 1000, y * 1000)
        return True

    def Select2(self, append, mark):
        self.drw.gewaehlt = self
        return True


class _NotizDrw:
    """Zeichnung mit Kreispunkt-Wahl (SelectByID2 → Ansicht und Kreiskante), InsertNote und Löschen. `loescht`: False →
    DeleteSelection2 meldet Erfolg, die Notiz bleibt aber stehen; `hinweislinien` der neu eingefügten Notizen."""

    def __init__(self, loescht=True, hinweislinien=1):
        self.notizen, self.gewaehlt, self.punkte, self.hinweislinien = [], None, [], hinweislinien
        drw = self
        kreis = type("K", (), {"IsCircle": True})()
        kante = type("Ka", (), {"GetCurve": kreis})()
        self.SelectionManager = type("SM", (), {"GetSelectedObjectCount2": lambda s, m: 2,
                                                "GetSelectedObjectType3": lambda s, i, m: (12, 1)[i - 1],
                                                "GetSelectedObject6": lambda s, i, m: kante})()

        def loeschen(s, o):
            if loescht:
                drw.notizen.remove(drw.gewaehlt)
            return True

        self.Extension = type("E", (), {
            "SelectByID2": lambda s, n, typ, x, y, *a: drw.punkte.append((x * 1000, y * 1000)) or True,
            "DeleteSelection2": loeschen})()
        self.view = type("V", (), {"GetName2": "Zeichenansicht1",
                                   "GetNoteCount": property(lambda s: len(drw.notizen))})()

    def ActivateView(self, name):
        return True

    def ClearSelection2(self, alle):
        self.gewaehlt = None

    def InsertNote(self, text):
        ann = _NotizAnn(self, self.hinweislinien)
        self.notizen.append(ann)
        return type("N", (), {"GetAnnotation": ann})()


def _wechselnder_hinweis(drw):
    alt = _NotizAnn(drw)
    drw.notizen.append(alt)
    kreise = [("k0", ((146.0, 240.0), 1.5)), ("k1", ((191.0, 240.0), 1.5))]
    h = z._Hinweis("g1", ("5 × M6 – 10 tief", "Senkung Ø6 × 90°"), alt, "haupt", kreise, 0,
                   (111.0, 190.0, 211.0, 250.0), (40.0, 11.0), (20.0, -4.1), text="5 × M6 – 10 tief\nSenkung Ø6 × 90°",
                   view=drw.view, winkel=225.0)
    sperre = z._rechteck_strecken((100.0, 180.0, 175.0, 300.0))  # alles um die erste Bohrung belegt
    return alt, h, sperre


def test_hinweis_wechselt_auf_freie_bohrung_und_setzt_am_kreis_zum_text_an():
    """Live 19.11. (Spannplatte): an der zuerst gewählten Bohrung keine freie Lage, an einer anderen der Reihe schon;
    Hinweislinie setzt am Kreis zum Text hin an (nicht quer durch die Bohrung)."""
    drw = _NotizDrw()
    alt, h, sperre = _wechselnder_hinweis(drw)
    meldungen = []
    gelegt = z._hinweise_legen(drw, [h], {}, sperre, meldungen)
    assert h.instanz == 1 and drw.notizen == [h.ann] and h.ann is not alt and meldungen == []
    assert h.lage[0] > 191 and h.lage[1] > 240 and gelegt
    (px, py), = drw.punkte
    assert math.dist((px, py), (191.0, 240.0)) == pytest.approx(1.5) and px > 191 and py > 240
    assert h.ann.lage == pytest.approx((h.lage[0] - 20.0, h.lage[1] + 4.1))


def test_alter_hinweis_nicht_geloescht_gemeldet():
    """Review b7c4446: bleibt der alte Hinweis beim Wechsel stehen (Wirkung geprüft, nicht der Rückgabewert), steht
    die Angabe doppelt auf dem Blatt → ANGABE_DOPPELT, einmal auch über mehrere Runden."""
    drw = _NotizDrw(loescht=False)
    alt, h, sperre = _wechselnder_hinweis(drw)
    meldungen = []
    z._hinweise_legen(drw, [h], {}, sperre, meldungen)
    assert alt in drw.notizen and h.ann in drw.notizen and h.instanz == 1
    assert meldungen == ["ANGABE_DOPPELT: g1 in haupt – alter Hinweis nicht gelöscht"]
    h.winkel = 225.0  # nächste Runde: Ansatz wieder gedreht → erneuter Wechsel, Meldung nicht doppelt
    h.instanz = 0
    z._hinweise_legen(drw, [h], {}, sperre, meldungen)
    assert meldungen == ["ANGABE_DOPPELT: g1 in haupt – alter Hinweis nicht gelöscht"]


def test_neuer_hinweis_ohne_hinweislinie_gemeldet():
    drw = _NotizDrw(hinweislinien=0)
    _, h, sperre = _wechselnder_hinweis(drw)
    meldungen = []
    z._hinweise_legen(drw, [h], {}, sperre, meldungen)
    assert meldungen == ["ANGABE_OHNE_HINWEISLINIE: g1 in haupt"]


def test_uebergabe_json_mit_toleranz_und_form_lage():
    import json
    from swki.zeichnung.toleranzangaben import FormLage, Toleranz
    plan = [Mass(id="m1", quelle="modell", art="durchmesser", wert=20.0, merkmal="welle",
                 toleranz=Toleranz("h7", 0.0, -0.021, True), treiber="d"),
            Mass(id="f1", quelle="form_lage", art="form_lage", wert=0.0, merkmal="welle",
                 form_lage=FormLage("welle", "rundlauf", "↗", "0,02", ("A",), False))]
    u = z.uebergabe(plan, {"plan": 1, "gesetzt": 1}, "ab" * 32, ["X: y"])
    u2 = json.loads(json.dumps(u))
    assert u2["plan"][0]["toleranz"]["passung"] == "h7" and u2["plan"][0]["toleranz"]["unten"] == -0.021
    assert u2["plan"][1]["form_lage"]["bezug"] == ["A"]
    assert u2["gesetzt"] == {"plan": 1, "gesetzt": 1} and u2["sha256_slddrw"] == "ab" * 32 and u2["meldungen"] == ["X: y"]
    assert set(u2) == {"schema", "format", "massstab", "lauf", "plan", "gesetzt", "sha256_slddrw", "meldungen"}


def test_sammelhoehe_aus_spec():
    """Task 5, Nutzer 28.11.2026: das Rauheitsfeld steht rechts neben den ersten Zeilen, das Band bleibt so hoch wie die
    Zeilen."""
    from swki.zeichnung.toleranzangaben import sammelangaben
    spec = {}
    assert z.sammelhoehe_mm(spec) == len(sammelangaben(spec)) * z.SAMMEL_ZEILE_MM


def test_uebergabe_kopf_und_ansichten():
    u = z.uebergabe([], {}, "x", [], "A3quer", (1, 2), 7, {"haupt": "Zeichnungsansicht1"})
    assert (u["schema"], u["format"], u["massstab"], u["lauf"]) == (1, "A3quer", "1:2", 7)
    assert u["ansichten"] == {"haupt": "Zeichnungsansicht1"}
    assert "ansichten" not in z.uebergabe([], {}, "x", [])


def test_uebergabe_tupel_anker_und_leere_toleranz():
    import json
    from swki.zeichnung.toleranzangaben import FormLage, Toleranz
    plan = [Mass(id="m", quelle="modell", art="laenge", wert=5.0, merkmal="a", treiber_alle=("p", "q"),
                 toleranz=Toleranz(None, None, None, False)),
            Mass(id="b", quelle="bezug", art="bezug", wert=0.0, merkmal="a", anker={"feature": "a", "flaeche": "+y"}),
            Mass(id="f", quelle="form_lage", art="form_lage", wert=0.0, merkmal="a",
                 form_lage=FormLage("a", "ebenheit", "⏥", "0,05", ("A", "B"), False))]
    u = json.loads(json.dumps(z.uebergabe(plan, {}, "x", [])))
    assert u["plan"][0]["treiber_alle"] == ["p", "q"] and u["plan"][0]["toleranz"]["passung"] is None
    assert u["plan"][1]["anker"] == {"feature": "a", "flaeche": "+y"}
    assert u["plan"][2]["form_lage"]["bezug"] == ["A", "B"]


def test_schreibe_uebergabe_atomar_utf8(tmp_path):
    import json
    ziel = tmp_path / "zeichnung.json"
    ziel.write_text("alt", encoding="utf-8")
    assert z.schreibe_uebergabe(ziel, {"text": "Hülle Ⓔ, Größe", "n": 1}) == ziel
    roh = ziel.read_text(encoding="utf-8")
    assert "Hülle Ⓔ, Größe" in roh and json.loads(roh)["n"] == 1
    assert not (tmp_path / "zeichnung.json.tmp").exists()


def test_sammelhoehe_ohne_und_mit_behandlung_halbzeug():
    from pathlib import Path
    from swki.spec.laden import lade_spec
    assert z.sammelhoehe_mm({}) >= 20.0
    spec = lade_spec(Path(__file__).resolve().parents[1] / "referenz" / "zeichnung" / "buchse_z.yaml")
    n = len(spec["behandlung"])
    # 4 feste Zeilen, Behandlung, Halbzeug: die Kurzform „Einsatzhärten, 60 ± 2 HRC, CHD 0,8 +0,4“ (Nutzer 28.11.2026)
    # passt in eine Zeile (bis dahin 77 Zeichen, auf zwei umgebrochen, Task 5)
    assert z.sammelhoehe_mm(spec) == (4 + n + 1) * 5


def test_eigenschaften_mit_dokumentart():
    """Nachbesserung A: Z1.4 Entscheidung 3 – Dokumentart im Schriftfeld."""
    gesetzt = {}
    cpm = type("CPM", (), {"Add3": lambda s, n, t, w, o: gesetzt.__setitem__(n, w) or 1})()
    ext = type("E", (), {"CustomPropertyManager": lambda s, k: cpm})()
    drw = type("D", (), {"Extension": ext})()
    werte = z._eigenschaften(drw, {"name": "Platte"}, "A3quer", (1, 2))
    assert werte["Dokumentart"] == gesetzt["Dokumentart"] == "Einzelteilzeichnung"


def test_zeichnen_loescht_alten_zeichnungspruefbericht(monkeypatch, tmp_path):
    """Nachbesserung A: Nach dem Neuzeichnen gilt ein alter Zeichnungs-Prüfbericht nicht mehr – er wird gelöscht,
    bevor SolidWorks gebraucht wird."""
    ordner = tmp_path / "lauf-1"
    ordner.mkdir()
    (ordner / "teil.sldprt").write_bytes(b"x")
    bericht = tmp_path / "s.lauf-1.zeichnung.pruefbericht.json"
    bericht.write_text("{}", encoding="utf-8")
    rechner = type("R", (), {"zeichnung": {"A3quer": "v"}, "sw_jahr": 2025, "zeichnung_formatsatz": None,
                             "zeichnung_formatsaetze": {}})()
    monkeypatch.setattr(z, "lade_yaml", lambda p: {"name": "s", "features": [], "verfahren": "fraesen"})
    monkeypatch.setattr(z, "lade_spec", lambda p: {"name": "s", "features": []})
    monkeypatch.setattr(z, "pruefe_freigabe", lambda p, s: None)
    monkeypatch.setattr(z, "funktionen_veraltet", lambda p: None)
    monkeypatch.setattr(z, "lade_rechner", lambda: rechner)
    monkeypatch.setattr(z, "lade_standard", lambda: {})
    monkeypatch.setattr(z, "auftrag_name", lambda p: "A")
    monkeypatch.setattr(z, "lauf_waehlen", lambda p, lauf: (1, [], None))
    monkeypatch.setattr(z, "lauf_ordner", lambda r, a, lauf: ordner)
    monkeypatch.setattr(z, "dateiname", lambda s, a, st: "teil")
    monkeypatch.setattr(z, "lauf_datei", lambda p, lauf, art: tmp_path / f"s.lauf-{lauf}.{art}.json")

    def halt(jahr):
        raise RuntimeError("kein SolidWorks im Test")
    monkeypatch.setattr(z, "verbinde", halt)
    with pytest.raises(RuntimeError):
        z.zeichnen(tmp_path / "s.yaml", 1)
    assert not bericht.exists()


# --- Nachbesserung B (Review Task 5) -----------------------------------------------------------------------------------


def test_dreizeilige_form_der_bohrungsangabe():
    # Runde D: der Umbruch trennt, der Strich entfällt (im PDF stand „… Ⓔ –“ vor „16,00“ und las sich als „–16,00“)
    assert z._dreizeilig("2 × Ø8 H7 Ⓔ – 15 tief\nFase 0,5 × 45°") == "2 × Ø8 H7 Ⓔ\n15 tief\nFase 0,5 × 45°"
    assert z._dreizeilig("Ø6 durch") is None


def test_dreizeilig_nur_wenn_zweizeilig_nicht_frei():
    """I1: Die dreizeilige Form gewinnt nur, wenn die zweizeilige keine freie Lage hat (Stift der SpannplatteZ: 48,9 mm
    Text, 46 mm Platz zwischen Hilfslinie und Seitenansicht)."""
    drw = _NotizDrw()
    alt = _NotizAnn(drw)
    drw.notizen.append(alt)
    text = "2 × Ø8 H7 Ⓔ – 15 tief\nFase 0,5 × 45°"
    zwei, drei = z._notiztext(text), z._notiztext(z._dreizeilig(text))
    h = z._Hinweis("st", zwei[1], alt, "haupt", [("k0", ((146.0, 240.0), 1.5))], 0, (111.0, 190.0, 211.0, 250.0),
                   (60.0, 11.0), (30.0, -4.1), text=zwei[0], view=drw.view, winkel=45.0, varianten=[zwei, drei])
    sperre = [((199.5, 0.0), (199.5, 400.0)), ((100.0, 0.0), (100.0, 400.0))]
    z._hinweise_legen(drw, [h], {}, sperre, [])
    assert h.variante == 1 and len(h.zeilen) == 3 and h.zeilen[0] == "2 × Ø8 H7 E" and not h.vermessen
    assert drw.notizen == [h.ann]                                   # neu eingefügt, alter gelöscht
    ohne = "2 × Ø8 H7 – 15 tief\nFase 0,5 × 45°"   # ohne Hülle (mit Hülle: `test_huellring_stoesst_an_die_nachbarzeile`)
    zwei_o, drei_o = z._notiztext(ohne), z._notiztext(z._dreizeilig(ohne))
    frei = z._Hinweis("st", zwei_o[1], _NotizAnn(drw), "haupt", [("k0", ((146.0, 240.0), 1.5))], 0,
                      (111.0, 190.0, 211.0, 250.0), (60.0, 11.0), (30.0, -4.1), text=zwei_o[0], view=drw.view,
                      winkel=45.0, varianten=[zwei_o, drei_o])
    z._hinweise_legen(drw, [frei], {}, [], [])
    assert frei.variante == 0                                       # Stufe-3-Fälle bleiben zweizeilig
    drw.notizen.append(alt_h := _NotizAnn(drw))
    huelle = z._Hinweis("st", zwei[1], alt_h, "haupt", [("k0", ((146.0, 240.0), 1.5))], 0,
                        (111.0, 190.0, 211.0, 250.0), (60.0, 11.0), (30.0, -4.1), text=zwei[0], view=drw.view,
                        winkel=45.0, varianten=[zwei, drei])
    z._hinweise_legen(drw, [huelle], {}, [], [])
    assert huelle.variante == 1      # Live 04.12.: der Hüllring der zweizeiligen Form reicht in „Fase …“


def test_zusaetze_nur_an_dauerhaften_massen():
    """I5: Ein Modellmaß, das nicht umgewandelt werden konnte, bekommt keinen Zusatz (PDF wie SLDDRW)."""
    a, b = _ZusatzDim("RD1@Zeichenansicht1"), _ZusatzDim("D1@f2")
    view = type("V", (), {"GetDisplayDimensions": lambda s: (a, b)})()
    plan = [Mass("D3@m1", "modell", "abstand", 30.0, "m1", name="D3@m1", praefix="4 × "),
            Mass("D1@f2", "modell", "fase", 1.0, "f2", name="D1@f2", suffix=" × 45°")]
    assert anf.zusaetze_setzen({"haupt": view}, plan, {"D3@m1": "RD1@Zeichenansicht1"}, nur={"D3@m1"}) == []
    assert a.texte == {1: "4 × "} and b.texte == {}


# --- Runde D: Einzelheit-Buchstaben ab Z rückwärts (recherche.md, TUM, Beleg B) ---------------------------------------


def test_einzelheit_buchstabe_ab_z_rueckwaerts():
    assert [z.einzelheit_buchstabe(i) for i in range(4)] == ["Z", "Y", "X", "W"]
    # ohne I, O, Q und ohne Buchstaben, die schon vergeben sind (Bezüge, Schnitte)
    assert [z.einzelheit_buchstabe(i, {"Y", "W"}) for i in range(3)] == ["Z", "X", "V"]
    alle = [z.einzelheit_buchstabe(i) for i in range(23)]
    assert not {"I", "O", "Q"} & set(alle) and len(set(alle)) == 23 and alle[-1] == "A"


def test_einzelheit_buchstabe_nach_wirkung_geprueft():
    class _Kreis:
        def __init__(self, label):
            self.label = label

        def GetLabel(self):
            return self.label

    eltern = type("V", (), {"GetDetailCircles": lambda s: (_Kreis("B"),)})()
    assert z._buchstabe_pruefen(eltern, "Z") == ["EINZELHEIT_BUCHSTABE: „Z“ verlangt, Einzelheitenkreis trägt „B“"]
    eltern = type("V", (), {"GetDetailCircles": lambda s: (_Kreis("Z"),)})()
    assert z._buchstabe_pruefen(eltern, "Z") == []


def test_zeichnen_bricht_bei_funktionen_veraltet_ab(monkeypatch, tmp_path):
    """Gesamtreview C1: geänderte Werte in funktionen.yaml nach der Freigabe – nie still mit den neuen Werten zeichnen."""
    monkeypatch.setattr(z, "lade_yaml", lambda p: {"name": "s", "features": [], "verfahren": "fraesen"})
    monkeypatch.setattr(z, "lade_spec", lambda p: {"name": "s", "features": []})
    monkeypatch.setattr(z, "pruefe_freigabe", lambda p, s: None)
    monkeypatch.setattr(z, "funktionen_veraltet", lambda p: "FUNKTIONEN_VERALTET: H7 → H8")

    def halt(*a):
        raise AssertionError("darf nicht bis zu SolidWorks kommen")
    monkeypatch.setattr(z, "lade_rechner", halt)
    with pytest.raises(z.ZeichnungFehler) as e:
        z.zeichnen(tmp_path / "s.yaml", 1)
    assert e.value.daten["code"] == "FUNKTIONEN_VERALTET"


# --- Gesamtreview (a), I4 ----------------------------------------------------------------------------------------------

def test_zwei_schnitte_bekommen_verschiedene_buchstaben(monkeypatch):
    """(a): Längsschnitt und Frässchnitt in einer Zeichnung – je Schnitt der nächste freie Buchstabe, ohne Bezüge."""
    gesehen = []

    def fraes(drw, mu, haupt, durch, buchstabe):
        gesehen.append(("fraes", buchstabe))
        return drw.CreateSectionViewAt5(0, 0, 0, buchstabe)

    monkeypatch.setattr(z, "_fraesschnitt", fraes)
    ansichten = [Ansicht("seite", "*Oben"), Ansicht("haupt", None, schnitt=True),
                 Ansicht("drauf", None, schnitt=True, durch=("st",))]
    views, _, meldungen, buchstaben = z._erzeuge(_Drw(), None, z.Path("t.sldprt"), ansichten, {"A"})
    assert meldungen == [] and buchstaben == {"B", "C"} and gesehen == [("fraes", "C")]
    assert views["haupt"].GetName2 == "Schnittansicht B-B" and views["drauf"].GetName2 == "Schnittansicht C-C"


def test_sammelangaben_ohne_pymupdf_gemeldet(monkeypatch, tmp_path):
    """I4: ohne Extra pdf kein roher ImportError, sondern SAMMELANGABE_FEHLT (ungeprüft, Z-SAM-1)."""
    from swki.zeichnung.pruefen import soll_luecken

    def ohne(pdf):
        raise ImportError("pymupdf")
    monkeypatch.setattr(z, "texte", ohne)
    meldungen = z._sammel_im_pdf(tmp_path / "z.pdf", ["Allgemeintoleranzen"], (230, 65, 410, 90))
    assert [m.split(":")[0] for m in meldungen] == ["SAMMELANGABE_FEHLT"] and "pymupdf" in meldungen[0]
    assert [(m["pruefung"], m["regel"]) for m in soll_luecken(meldungen)] == [("sammelangaben", "Z-SAM-1")]


def test_radiuszahl_meidet_den_rahmen_der_einzelheit():
    """Nutzer 28.11.2026: In der Einzelheit Z brach der Rahmen der Einzelheit das „R“ von „R4,00“ – Hindernis war nur der
    Rahmen in der Elternansicht. Jetzt gilt der eigene Rahmen in der Einzelheit mit (`_radius_rahmen`); Zahlen wie live
    (SpannplatteZ: Bogen um (352,85; 213,43), r = 4, Rahmen bis x = 360,86)."""
    from swki.zeichnung.reihen import radius_zahl_frei

    fest = {"rahmen": (60.0, 180.0, 90.0, 200.0), "einzelheit": (302.86, 205.42, 360.86, 243.42)}
    assert z._radius_rahmen(fest, "haupt") == {"haupt": fest["rahmen"], "einzelheit": fest["einzelheit"]}
    assert z._radius_rahmen({}, "haupt") is None
    mitte, a, e = (352.85, 213.43), (352.85, 209.41), (356.87, 213.43)
    kanten = [((310.87, 209.41), (352.85, 209.41)), ((356.87, 213.43), (356.87, 235.41)),
              ((356.87, 208.42), (356.87, 193.43))]           # Taschenkanten, Hilfslinie des Maßes 50
    hindernisse = kanten + z._rechteck_strecken(z._radius_rahmen(fest, "haupt")["einzelheit"])
    laenge = z.ZEICHENBREITE_MM * len("R4,00")
    x, y = radius_zahl_frei(mitte, a, e, z.RADIUS_ABSTAND_MM, hindernisse, laenge)
    d = ((x - mitte[0]) / math.dist((x, y), mitte), (y - mitte[1]) / math.dist((x, y), mitte))
    anfang = (x - d[0] * laenge / 2, y - d[1] * laenge / 2)
    assert anfang[0] > 360.86 + 1.0, (x, y)                    # die ganze Zahl außerhalb des Rahmens


# --- Z1.5 vorgezogen: Formatsatz Krampe ---------------------------------------------------------------------------------

def _r(**kw):
    from dataclasses import replace

    from swki.konfig import Rechner
    r = Rechner(sw_jahr=2025, installationsordner=Path("C:/SW"), vorlage_teil=Path("C:/t.prtdot"),
                vorlage_baugruppe=None, materialdatenbank=None, arbeitsordner=Path("C:/arbeit"),
                zeichnung={"A4": Path("a4.slddrt"), "A3quer": Path("a3.slddrt")})
    return replace(r, **kw)


def test_formatsatz_waehlen_rueckfall_und_krampe():
    satz, dateien = z.formatsatz_waehlen(_r())
    assert satz.name == "sw" and satz.formate == ("A4", "A3quer") and dateien["A4"] == Path("a4.slddrt")
    k = {"krampe": {"A3quer": Path("k.slddrt")}}
    satz, dateien = z.formatsatz_waehlen(_r(zeichnung_formatsatz="krampe", zeichnung_formatsaetze=k))
    assert satz.name == "krampe" and satz.formate == ("A3quer",) and dateien == {"A3quer": Path("k.slddrt")}
    assert satz.schriftfeld_mm == (180, 63)
    with pytest.raises(z.ZeichnungFehler) as e:
        z.formatsatz_waehlen(_r(zeichnung_formatsatz="firma_x"))
    assert e.value.daten["code"] == "ZEICHNUNG_FORMATSATZ_UNBEKANNT"
    with pytest.raises(z.ZeichnungFehler) as e:
        z.formatsatz_waehlen(_r(zeichnung_formatsatz="krampe"))
    assert e.value.daten["code"] == "ZEICHNUNG_VORLAGE_FEHLT"
    with pytest.raises(z.ZeichnungFehler):
        z.formatsatz_waehlen(_r(zeichnung={}))


def test_schriftfeld_eigenschaft_fehlt_nie_still():
    from swki.compiler.eigenschaften import schriftfeld_eigenschaften
    spec = {"name": "BuchseZ", "eigenschaften": {"Benennung": "Führungsbuchse"},
            "halbzeug": {"art": "rund", "norm": "EN 10060", "masse": "55"}}
    voll = schriftfeld_eigenschaften(spec, "28.11.2026")
    assert z.schriftfeld_eigenschaften_fehlen(voll, spec) == []
    alt = {"Benennung": "Führungsbuchse", "Material": "1.7131", "Rohmaß": " "}   # Lauf vor Z1.5
    m = z.schriftfeld_eigenschaften_fehlen(alt, spec)
    namen = {x.split(":")[1].split(" – ")[0].strip() for x in m}
    assert all(x.startswith("SCHRIFTFELD_EIGENSCHAFT_FEHLT: ") for x in m)
    assert {"Allgemeintoleranz", "Bemerkung", "Rohmaß", "Halbzeug"} <= namen and "Benennung" not in namen
    # Plan 2026-12-04: Zeichnungsnummer und Ausgabedatum setzt die Zeichnung selbst (ZEICHNUNG_FELDER)
    assert not {"DateCompleted", "Zeichnungsnummer", "Material"} & namen


def test_uebergabe_nennt_formatsatz():
    assert z.uebergabe([], {}, "x", [], "A3quer", (1, 1), 1, formatsatz="krampe")["formatsatz"] == "krampe"
    assert "formatsatz" not in z.uebergabe([], {}, "x", [])


def test_ausschluss_mit_logo():
    from swki.zeichnung.formatsatz import KRAMPE
    assert (359, 73, 410, 96) in z._ausschluss("A3quer", KRAMPE)
    assert (230, 10, 410, 73) in z._ausschluss("A3quer", KRAMPE)


def test_beschriftung_der_einzelheit_nach_massstab():
    """Nutzer 28.11.2026: „Sobald wir etwas vergrößern, würde es Detail genannt. Wenn wir den gleichen Maßstab
    beibehalten, dann ist es ein Ausschnitt.“ – nie „EINZELHEIT“; interne Namen (Rolle `einzelheit`) bleiben."""
    from swki.zeichnung.blatt import einzelheit_wort
    assert einzelheit_wort((1, 2), (1, 1)) == "DETAIL"        # SpannplatteZ: Blatt 1:2, Einzelheit 1:1
    assert einzelheit_wort((1, 1), (2, 1)) == "DETAIL"
    assert einzelheit_wort((1, 1), (1, 1)) == "AUSSCHNITT"    # gleicher Maßstab
    assert einzelheit_wort((1, 2), (2, 4)) == "AUSSCHNITT"    # gekürzt gleich
    assert einzelheit_wort("1:2", "1 : 1") == "DETAIL" and einzelheit_wort("2:1", "2:1") == "AUSSCHNITT"


def test_bezug_ohne_kante_langlochmitte_oder_umhaengen():
    """Plan 2026-12-04, Nachbesserung A: Ein Bezugspunkt ohne Kante in der Mitte eines Langlochs bekommt die
    Mittellinie des Langlochs quer zur Messrichtung (kein BEZUG_OHNE_KANTE); jeder andere wird im Schnitt umgehängt,
    in einer ungeschnittenen Ansicht gemeldet (dort liegt er meist verdeckt, z. B. Taschenboden)."""
    from swki.zeichnung.zeichnen import _ohne_kante_einordnen
    boegen = {"f2": [((187.0, 214.12), 2.75), ((187.0, 184.12), 2.75)], "f3": [((88.65, 222.08), 3.75)]}
    loecher, linien, umhaengen, melden = _ohne_kante_einordnen("v", [(0, (187.0, 199.12))], boegen, 3.0)
    assert loecher == {0: ((187.0, 184.12), (187.0, 214.12), 2.75)} and not umhaengen and not melden
    assert linien == [((181.25, 199.12), (192.75, 199.12))]
    loecher, linien, umhaengen, melden = _ohne_kante_einordnen("v", [(0, (155.0, 70.0))], boegen, 3.0)
    assert loecher == {} and linien == [] and umhaengen and not melden
    assert _ohne_kante_einordnen("v", [(0, (155.0, 70.0))], boegen, 3.0, schnitt=False)[2:] == (False, True)
    assert _ohne_kante_einordnen("h", [], boegen, 3.0) == ({}, [], False, False)


def test_hilfslinie_durch_ansichtsbeschriftung_wechselt_die_seite():
    """Plan 2026-12-04, Nachbesserung A (Kamerahalter, Schnitt A-A): die Hilfslinien des Maßes unter dem Schnitt laufen
    durch „SCHNITT A-A“ – Rücken nach außen hilft nie, das Maß wechselt die Seite. Eine gekreuzte Maßzahl ist kein
    Grund zum Wechsel (die Reihenanlage regelt sie)."""
    from swki.zeichnung.zeichnen import _ist_masszahl, _seitenwechsel
    linien = {("drauf", "D1@f4"): [((177.5, 79.0), (177.5, 32.56)), ((167.5, 79.0), (167.5, 32.56))],
              ("drauf", "D1@f1"): [((156.0, 70.0), (206.94, 70.0)), ((156.0, 80.0), (206.94, 80.0))]}
    schnitt = (153.5, 51.4, 196.5, 62.9)
    assert _seitenwechsel([schnitt], linien) == {("drauf", "D1@f4")}
    assert _seitenwechsel([(300.0, 51.4, 310.0, 62.9)], linien) == set()
    platz = [(("drauf", "h", "-"), (158.9, 36.3), 14.2), (("haupt", "v", "+"), (225.6, 177.0), 11.4)]
    assert not _ist_masszahl(schnitt, platz)
    assert _ist_masszahl((222.7, 171.3, 228.5, 182.7), platz)      # „30,00“ senkrecht


def test_blickrichtung_ohne_tabelle_gemeldet(monkeypatch):
    """Review 04.12. (10): gedrehte Hauptansicht – leere Tabelle: nie still, wenn eine Angabe eine Eintrittsseite hat
    (Drehteil ohne solche Angabe, z. B. BuchseZ: keine Meldung, live 04.12.)."""
    monkeypatch.setattr(z, "_blickrichtung", lambda mu, v: None)
    meld = []
    assert z._blickrichtungen(None, {"haupt": object()}, {}, meld, {"f3": "-x"}) == {}
    assert len(meld) == 1 and meld[0].startswith("ANSICHT_RICHTUNG:")
    meld = []
    assert z._blickrichtungen(None, {"haupt": object()}, {}, meld, {}) == {} and meld == []


def test_neues_lagemass_zur_mitte_ueber_die_kreiskante(monkeypatch):
    """Review 04.12. (5): ein neues Lagemaß zur Mitte einer Bohrung fand keine gerade Kante (MASS_NICHT_GESETZT); jetzt
    die Kreiskante, die die Ansicht als Kreis zeigt (Achse entlang der Blickachse), mit der Mitte auf der Lage.
    Review 04.12. (7): die Ansicht dafür bleibt, auch ohne Modellmaß."""
    from swki.zeichnung import bemassen

    m = Mass("b:lage:D1@b", "neu", "lage", 15.0, "b", geometrie={"modellachse": 0, "von": -170.0, "bis": -155.0},
             achse=0, modus="quer")
    linien = {"haupt": [("kante_x170", (-170.0, 0.0, 0.0), (0.0, 1.0, 0.0))],
              "seite": [("kante_x170_seite", (-170.0, 0.0, 0.0), (0.0, 1.0, 0.0))]}
    kreise = {"haupt": [("kreis_b", (-155.0, 20.0, 5.0), (0.0, 0.0, 1.0)),       # als Kreis gesehen (Blick z)
                        ("kreis_falsch", (-150.0, 20.0, 5.0), (0.0, 0.0, 1.0))],
              "seite": [("kreis_b_kante", (-155.0, 20.0, 5.0), (0.0, 0.0, 1.0))]}  # Blick y: Kreis von der Seite
    views = {"seite": "seite", "haupt": "haupt"}
    monkeypatch.setattr(bemassen, "_linien", lambda v: linien[v])
    monkeypatch.setattr(z, "_kreise_modell", lambda v: kreise[v])
    wahl = z._kantenmass_ansicht(views, m, {"seite": 1, "haupt": 2}, {}, {})
    assert wahl[0] == "haupt" and wahl[1][0] == "kante_x170" and wahl[2][0] == "kreis_b" and wahl[2][2]
    assert z._kantenmass_rollen(views, [m], {"seite": 1, "haupt": 2}) == {"haupt"}
    assert z._kreis_quer(kreise["haupt"], 0, 1, -155.0) is None             # Blick y: kein Kreis in Ansicht


def test_seitenwechsel_bleibt_ueber_die_runden():
    """Live 04.12. (UrsprungZ): der Wechsel relativ zur heutigen Lage pendelte das Maß jede Runde zwischen den Seiten.
    Die Zielseite wird beim ersten Mal festgehalten."""
    from swki.zeichnung.reihen import LinMass, seite

    umriss = (145.0, 163.0, 197.0, 225.0)
    gewechselt = {("haupt", "D2@f4_skizze"): None}
    masse = [("ann", LinMass(0, "v", 186.5, 202.5, 203.8, 14.2), 0.0)]
    eins = z.gewechselte_masse(masse, ["D2@f4_skizze"], "haupt", umriss, gewechselt)
    assert seite(eins[0][1], umriss) == "-" and gewechselt[("haupt", "D2@f4_skizze")] == "-"
    zwei = z.gewechselte_masse([("ann", replace(m, lage=140.0), v) for _, m, v in masse], ["D2@f4_skizze"], "haupt",
                               umriss, gewechselt)          # nächste Runde: Maß steht schon links
    assert seite(zwei[0][1], umriss) == "-"


def test_huellring_stoesst_an_die_nachbarzeile():
    """Live 04.12.2026 (Kamerasäule, Angabe links der Hauptansicht): in „2 × Ø4 H7 Ⓔ – 9 tief“ / „Fase 0,5 × 45°“
    reichte der Ring um das E in die Zeile darunter (LESBARKEIT „Fase 0,5 × 45°“, an jeder Lage). Die dreizeilige Form
    hat unter dem E nur „9 tief“."""
    zwei = ("2 × Ø4 H7 E – 9 tief", "Fase 0,5 × 45°")
    drei = ("2 × Ø4 H7 E", "9 tief", "Fase 0,5 × 45°")
    assert z.huellring_stoesst(zwei) and not z.huellring_stoesst(drei)
    assert z.huellring_stoesst(("Fase 0,5 × 45° lang", "2 × Ø4 H7 E"))    # auch die Zeile darüber
    assert not z.huellring_stoesst(("M5 – 12 tief", "Kernloch 14 tief"))     # ohne Hülle


def test_vorwahl_legt_seite_fest_seitenwechsel_geht_vor():
    """Nutzer 04.12.2026 (Kamerasäule): Maße außen an der eigenen Ansicht. Die Vorwahl (`seiten.vorwahl`) setzt die
    Seite; ein Seitenwechsel an einer Beschriftung (Nachbesserung A) geht ihr vor."""
    from swki.zeichnung.reihen import LinMass, seite

    umriss = (150.2, 127.3, 174.1, 244.1)
    masse = [("ann", LinMass(0, "v", 133.2, 238.2, 119.0, 16.8), 0.0)]
    eins = z.gewechselte_masse(masse, ["D1@f1"], "haupt", umriss, {}, {("haupt", "D1@f1"): "+"})
    assert seite(eins[0][1], umriss) == "+"
    gewechselt = {("haupt", "D1@f1"): None}
    zwei = z.gewechselte_masse(eins, ["D1@f1"], "haupt", umriss, gewechselt, {("haupt", "D1@f1"): "+"})
    assert seite(zwei[0][1], umriss) == "-" and gewechselt[("haupt", "D1@f1")] == "-"


def test_kantenmass_abgelehnt_naechste_ansicht(monkeypatch):
    """Review-Nachfrage 04.12.: lehnt SolidWorks das Kantenmaß in der ersten passenden Ansicht ab, kommt die nächste
    (wie vor der Umstellung auf `_kantenmass_ansichten`)."""
    m = Mass("a:lage:D1", "neu", "lage", 15.0, "a", geometrie={"modellachse": 0, "von": -170.0, "bis": -155.0},
             achse=0, modus="quer")

    class _P:
        ArrayData = (0.1, 0.1, 0.0)

        def MultiplyTransform(self, t):
            return self

    class _Mu:
        def CreatePoint(self, a):
            return _P()

    class _V:
        def __init__(self, name):
            self.name, self.ModelToViewTransform = name, None

        def GetOutline(self):
            return (0.0, 0.0, 0.2, 0.2)

        def SelectEntity(self, k, anhaengen):
            return True

    class _Drw:
        def __init__(self):
            self.aufrufe = 0

        def ClearSelection2(self, alle):
            return True

        def AddDimension2(self, x, y, zz):
            self.aufrufe += 1
            return None if self.aufrufe == 1 else "dd"

    views = {"haupt": _V("haupt"), "seite": _V("seite")}
    kante = ("k", (-170.0, 0.0, 0.0), False)
    monkeypatch.setattr(z, "_kantenmass_ansichten",
                        lambda *a: iter([("haupt", kante, kante), ("seite", kante, kante)]))
    monkeypatch.setattr(z.anf, "wert_mm", lambda dd: 15.0)
    monkeypatch.setattr(z.anf, "toleranz_setzen", lambda dd, t: True)
    meld = []
    drw = _Drw()
    assert z._kantenmasse_setzen(drw, _Mu(), views, [m], {"haupt": 2, "seite": 1}, meld) == {"seite": 1}
    assert meld == [] and drw.aufrufe == 2


def test_schnittlinie_neben_der_langlochmitte():
    """Zeichnungsprüfer lauf-6 Kamerahalter (05.12.2026): die Schnittlinie A-A lag auf der Langlochmitte, die
    Hilfslinie des Lagemaßes zur Mitte (30,00) genau darauf. Jetzt 3 mm daneben, im geraden Teil des Langlochs – zur
    Schnittansicht hin (darunter): Pfeile und Kennbuchstaben stehen auf der anderen Seite der Linie, eine Pfeillänge weit;
    3 mm darüber stand das „A“ auf der Hilfslinie der oberen Bogenmitte (lauf-6, 05.12.2026)."""
    s, r = 184.12, 2.75   # senkrechtes Langloch: Bögen um y 184,12 und 214,12
    kanten = [((185.37, s), (185.37, s + 30), None), ((190.87, s), (190.87, s + 30), None),
              ((185.37, s), (190.87, s), ((188.12, s), r)), ((185.37, s + 30), (190.87, s + 30), ((188.12, s + 30), r))]
    y = z.schnitthoehe(kanten)
    assert y == pytest.approx(199.12 - 3.0) and s < y < s + 30


class _BAnn:
    def __init__(self, name, lage):
        self.name, self.lage, self.gesetzt = name, lage, None

    def GetName(self):
        return self.name

    def GetPosition(self):
        return (self.lage[0] / 1000, self.lage[1] / 1000, 0.0)

    def SetPosition2(self, x, y, _z):
        self.gesetzt = (round(x * 1000, 3), round(y * 1000, 3))
        return True


class _BNotiz:
    def __init__(self, ann, weiter=None):
        self.ann, self.weiter = ann, weiter

    def GetAnnotation(self):
        return self.ann

    def GetNext(self):
        return self.weiter


class _BView:
    def __init__(self, typ, notiz):
        self.Type, self.notiz = typ, notiz

    def GetFirstNote(self):
        return self.notiz


def test_beschriftung_des_schnitts_rueckt_unter_die_masse(monkeypatch):
    """Organizer 05.12.2026 (lauf-6 Kamerahalter): die eine fremde Notiz der Schnittansicht („SCHNITT A-A“) rückt unter
    das unterste Maß; eigene Notizen (Bohrungsangaben) und andere Ansichten bleiben, zwei fremde Notizen auch."""
    from swki.zeichnung.blatt import belegt, zeichenfeld
    from swki.zeichnung.formatsatz import satz

    monkeypatch.setattr(z, "_masslinien", lambda views: [((170.0, 67.5), (170.0, 40.56))])
    koerper = {"drauf": (155.0, 68.5, 195.0, 118.5)}
    label, eigen = _BAnn("Detailelement58", (175.0, 60.32)), _BAnn("Detailelement70", (175.0, 30.0))
    schnitt = _BView(anf.SCHNITTANSICHT, _BNotiz(eigen, _BNotiz(label)))
    args = ({"drauf": (149.0, 62.6, 201.0, 124.4)}, belegt("A3quer", satz("krampe")), zeichenfeld("A3quer"))
    z._beschriftungen_setzen({"drauf": schnitt}, koerper, *args, {"Detailelement70"})
    assert label.gesetzt == pytest.approx((175.0, 38.56)) and eigen.gesetzt is None
    zwei = _BAnn("X", (175.0, 60.32))
    andere = _BView(anf.SCHNITTANSICHT, _BNotiz(zwei, _BNotiz(_BAnn("Y", (175.0, 50.0)))))
    ungeschnitten = _BView(1, _BNotiz(lose := _BAnn("Z", (175.0, 60.32))))
    z._beschriftungen_setzen({"drauf": andere, "haupt": ungeschnitten}, koerper, *args, set())
    assert zwei.gesetzt is None and lose.gesetzt is None


def test_schnittlinie_durch_kreis_bleibt_auf_der_mitte():
    kanten = [((10.0, 5.0), (10.0, 5.0), ((7.0, 5.0), 3.0))]
    assert z.schnitthoehe(kanten) == pytest.approx(5.0)


def test_schnittlinie_kurzes_gerades_stueck_bleibt_im_geraden_teil():
    kanten = [((0.0, 9.0), (0.0, 11.0), None), ((4.0, 9.0), (4.0, 11.0), None)]
    assert 9.0 < z.schnitthoehe(kanten) < 10.0


def test_hilfsmass_bekommt_klammern():
    """Gesamtmaß als Hilfsmaß (Zeichnungsprüfer lauf-6 Kamerahalter, 05.12.2026): `IDisplayDimension.ShowParenthesis`
    setzen und zurücklesen; andere Kantenmaße bleiben ohne Klammern."""
    class _DD:
        ShowParenthesis = False

    m = Mass("gesamt:z", "neu", "laenge", 50.0, "f4", geometrie={"modellachse": 2, "von": -258.3, "bis": -208.3},
             achse=2, modus="quer", hilfsmass=True)
    dd = _DD()
    assert z._klammer_setzen(dd, m) is True and dd.ShowParenthesis is True
    dd = _DD()
    assert z._klammer_setzen(dd, replace(m, hilfsmass=False)) is True and dd.ShowParenthesis is False

    class _Stur:
        @property
        def ShowParenthesis(self):
            return False

        @ShowParenthesis.setter
        def ShowParenthesis(self, wert):
            pass

    assert z._klammer_setzen(_Stur(), m) is False


def test_stummel_meidet_hilfslinien_quer_auf_beiden_seiten():
    """Live-Suite 05.12.2026 (UrsprungZ, Schnitt A-A): die Seite der waagrechten Maße (5,00 bei x 161…166, 8,00 bei
    153…161) stand vor der Reihenanlage noch oben; die 5,00 kam nach unten, ihre Hilfslinie bei x 166 lief durch die
    Zahl des Stummels „2,00“ (Maßlinie bei x 169, Zahl unter der Spanne). Vor der Reihenanlage ist die Seite nicht
    endgültig: die Hilfslinien quer zum Stummel zählen auf beiden Seiten."""
    from swki.zeichnung.reihen import LinMass

    h5 = LinMass(1, "h", 166.0, 161.0, 0.0, 11.6, (80.5, 120.5))
    h8 = LinMass(0, "h", 161.0, 153.0, 0.0, 11.6, (90.5, 90.5))
    v2 = LinMass(3, "v", 79.5, 77.5, 0.0, 11.6, (192.0, 167.0))
    fremd = z._stummel_fremd(v2, [h8, h5, v2])
    assert set(fremd) == {"-", "+"} and all(sorted(f) == [153.0, 161.0, 161.0, 166.0] for f in fremd.values())

class _GetrennteKante:
    """Gewählte Kante, deren Kurve nicht lesbar ist (live: RPC_E_DISCONNECTED „von den Clients getrennt“)."""

    def GetCurve(self):
        raise RuntimeError("Das aufgerufene Objekt wurde von den Clients getrennt.")


class _Kurve:
    def __init__(self, kreis):
        self.kreis = kreis

    def IsCircle(self):
        return self.kreis


class _Kante:
    def __init__(self, kreis):
        self.kurve = _Kurve(kreis)

    def GetCurve(self):
        return self.kurve


class _Auswahl:
    def __init__(self, objekte):
        self.objekte = objekte   # [(Typ, Objekt)]

    def GetSelectedObjectCount2(self, _):
        return len(self.objekte)

    def GetSelectedObjectType3(self, i, _):
        return self.objekte[i - 1][0]

    def GetSelectedObject6(self, i, _):
        return self.objekte[i - 1][1]


class _Ext:
    def SelectByID2(self, *a):
        return True


class _PunktDrw:
    def __init__(self, objekte):
        self.SelectionManager = _Auswahl(objekte)
        self.Extension = _Ext()

    def ClearSelection2(self, _):
        return True


@pytest.mark.parametrize("objekte, erwartet", [
    ([(12, object()), (1, _GetrennteKante())], True),    # lauf-6 Kamerahalter 06.12.2026
    ([(12, object()), (1, _Kante(True))], True),
    ([(12, object()), (1, _Kante(False))], False),       # andere Kante (Linie) am Punkt
    ([(12, object())], False),                           # nur die Ansicht gewählt
])
def test_kreis_am_punkt_auch_mit_getrennter_kante(objekte, erwartet):
    """Die Punktwahl trifft eine Kante, deren Kurve COM nicht mehr liefert: gewählt ist sie trotzdem, der Punkt liegt
    auf dem Kreis – sonst hängt die Hinweislinie über `SelectEntity` auf der Gegenseite quer durch die Bohrung."""
    assert z._kreis_am_punkt(_PunktDrw(objekte), ((88.65, 222.085), 3.75), 41.3) is erwartet
