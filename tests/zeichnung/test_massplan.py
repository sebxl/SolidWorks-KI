"""Zeichnungsableitung Z1.3 Stufe 2 (Plan 2026-11-17 Stufe 2, Task 1–2): Maßplan aus Maßprotokoll und Drehprofil."""

import json
from pathlib import Path

import pytest
import yaml

from swki.zeichnung.massplan import (Mass, kantenmass, massplan, massplan_drehteil, massplan_fraesteil,
                                     massplan_meldungen)
from swki.zeichnung.toleranzangaben import Toleranz

DATEN = Path(__file__).parent / "daten"
REF = Path(__file__).parents[1] / "referenz"


def _spannplatte():
    spec = yaml.safe_load((REF / "stil" / "spannplatte.yaml").read_text(encoding="utf-8"))
    protokoll = json.loads((DATEN / "spannplatte.protokoll.json").read_text(encoding="utf-8"))
    return spec, protokoll


def _nach_name(plan):
    return {m.name: m for m in plan}


def test_fraesteil_anforderungsmasse():
    plan = _nach_name(massplan_fraesteil(*_spannplatte()))
    erwartet = {"D1@f1_skizze": 200, "D2@f1_skizze": 120, "D1@f1": 20, "D3@t1_skizze": 20, "D1@t1": 12, "D1@r1": 4,
                "D1@g1_positionen": 40, "D2@g1_positionen": 20, "D3@m1": 30, "D1@st_positionen": 150,
                "D2@st_positionen": 20}
    for name, wert in erwartet.items():
        assert plan[name].wert == wert and plan[name].quelle == "modell", name
    assert plan["D3@t1_skizze"].art == "lage" and plan["D1@f1_skizze"].art == "laenge" and plan["D1@r1"].art == "radius"
    assert plan["D3@t1_skizze"].merkmal == "t1" and plan["D1@g1_positionen"].merkmal == "g1"


def test_fraesteil_ohne_hilfs_und_fasenmasse():
    plan = _nach_name(massplan_fraesteil(*_spannplatte()))
    assert "D1@Ebene1" not in plan and "D1@Ebene2" not in plan and "D1@st_fase" not in plan


def test_ids_eindeutig():
    plan = massplan_fraesteil(*_spannplatte())
    assert len({m.id for m in plan}) == len(plan)


def test_konstruktion_und_mittellinie_weg():
    protokoll = {"knoten": [{"id": "f1", "masse": [
        {"name": "D1@f1_skizze", "art": "konstruktion", "pfad": "features[0].x", "wert": 5, "bezug": None},
        {"name": "D2@f1_skizze", "art": "lage", "pfad": "features[0].skizze.elemente[1].mittellinie.von[1]", "wert": 5,
         "bezug": "ursprung"},
        {"name": "D3@f1_skizze", "art": "groesse", "pfad": "features[0].skizze.elemente[0].rechteck.breite", "wert": 9,
         "bezug": None}]}]}
    assert [m.name for m in massplan_fraesteil({"features": []}, protokoll)] == ["D3@f1_skizze"]


def _buchse():
    return yaml.safe_load((REF / "buchse" / "buchse.yaml").read_text(encoding="utf-8"))


def test_drehteil_durchmesser_je_einmal():
    plan = massplan_drehteil(_buchse())
    d = sorted(m.wert for m in plan if m.art == "durchmesser")
    assert d == [20, 30, 32, 50]
    assert all(m.quelle == "neu" and m.geometrie for m in plan if m.art == "durchmesser")


def test_drehteil_laengen_von_einem_bezug():
    plan = massplan_drehteil(_buchse())
    laengen = [m for m in plan if m.art == "laenge"]
    assert sorted(m.wert for m in laengen) == [8, 40, 43, 60]
    assert {m.geometrie["von"] for m in laengen} == {0}  # Bundanlage, keine Kette


def test_drehteil_ohne_skizzenmasse():
    plan = massplan(_buchse(), {"knoten": [{"id": "f1", "masse": [
        {"name": "D1@f1_skizze", "art": "lage", "pfad": "features[0].skizze.elemente[0].polygon.punkte[0][0]",
         "wert": 10, "bezug": "ursprung"}]}, {"id": "f2", "masse": [
        {"name": "D1@f2", "art": "abstand", "pfad": "features[1].abstand", "wert": 1, "bezug": None}]}]})
    namen = {m.name for m in plan if m.quelle == "modell"}
    assert namen == {"D1@f2"} and next(m for m in plan if m.name == "D1@f2").art == "fase"


def test_mass_ist_wertobjekt():
    m = Mass("x", "neu", "laenge", 5.0, "f1")
    assert m.name is None and m.geometrie is None


# --- Review Stufe 2: C1 (Profilarten, Nutgrund, Bohrung auf der Achse), I1 (Doppel nach Lage) -------------------------

def _rot(fid, elemente, schnitt=False):
    f = {"id": fid, "typ": "rotation", "skizze": {"ebene": "vorne", "elemente": [
        *elemente, {"mittellinie": {"von": [0, -5], "bis": [0, 105]}}]}}
    return {**f, "schnitt": True} if schnitt else f


def _poly(*p):
    return {"polygon": {"punkte": [list(x) for x in p]}}


def _welle(*features):
    return {"parameter": {}, "features": list(features)}


def _d(plan):
    return sorted(m.wert for m in plan if m.art == "durchmesser")


def test_kontur_profil_ohne_absturz():
    kontur = {"kontur": {"start": [0, 0], "segmente": [{"linie": [10, 0]}, {"linie": [10, 50]}, {"linie": [0, 50]},
                                                      {"linie": [0, 0]}]}}
    plan = massplan_drehteil(_welle(_rot("f1", [kontur])))
    assert _d(plan) == [20] and [m.wert for m in plan if m.art == "laenge"] == [50]


def test_bohrung_auf_der_achse():
    plan = massplan_drehteil(_welle(_rot("f1", [_poly((0, 0), (15, 0), (15, 60), (0, 60))]),
                                    _rot("f2", [_poly((0, 0), (6, 0), (6, 20), (0, 20))], schnitt=True)))
    assert 12 in _d(plan)


def test_innennut_grund_ist_groesster_radius():
    plan = massplan_drehteil(_welle(_rot("f1", [_poly((10, 0), (20, 0), (20, 60), (10, 60))]),
                                    _rot("f2", [_poly((10, 30), (12, 30), (12, 35), (10, 35))], schnitt=True)))
    assert 24 in _d(plan)


def test_rechteck_einstich():
    plan = massplan_drehteil(_welle(_rot("f1", [_poly((0, 0), (16, 0), (16, 60), (0, 60))]),
                                    _rot("f2", [{"rechteck": {"mitte": [16, 41.5], "breite": 2, "hoehe": 3}}],
                                         schnitt=True)))
    assert 30 in _d(plan)


def test_unbekanntes_element_gemeldet():
    from swki.zeichnung.massplan import massplan_meldungen

    spec = _welle(_rot("f1", [_poly((0, 0), (15, 0), (15, 60), (0, 60))]),
                  _rot("f2", [{"kreis": {"mitte": [15, 30], "durchmesser": 4}}], schnitt=True))
    assert any(m.startswith("MASS_NICHT_GEPLANT") and "f2" in m for m in massplan_meldungen(spec))


def test_doppel_nach_lage_nicht_nach_wert():
    plan = massplan_drehteil(_welle(_rot("f1", [_poly((0, 0), (15, 0), (15, 20), (16, 20), (16, 60), (0, 60))]),
                                    _rot("f2", [_poly((15, 40), (17, 40), (17, 43), (15, 43))], schnitt=True)))
    assert {m.geometrie["bis"] for m in plan if m.art == "laenge"} == {0, 40, 43, 60}
    assert _d(plan).count(30) == 2  # Absatz und Einstichgrund


def test_gleiche_punktmasse_eines_merkmals_nur_einmal():
    """Nutzer 18.11.2026: 47 und 27 (und 10) doppelt – Punkte des Nutpfads auf gleicher Höhe ergeben gleiche Lagemaße."""
    plan = _nach_name(massplan_fraesteil(*_spannplatte()))
    k1 = sorted((n, m.wert) for n, m in plan.items() if m.merkmal == "k1" and "_pfad" in n)
    werte = [w for _, w in k1]
    assert werte.count(27) == 1 and werte.count(47) == 1 and werte.count(10) == 1, k1


def test_achse_und_modus_je_mass():
    """Nutzer 18.11.2026: Maße an Merkmalen, die in der Ansicht nicht vorhanden sind. Skizzenmaße gehören in die Ansicht
    senkrecht zur Skizzenebene (flach), Tiefenmaße in eine Ansicht quer dazu. Achse 0 = x, 1 = y, 2 = z."""
    plan = _nach_name(massplan_fraesteil(*_spannplatte()))
    erwartet = {"D3@t1_skizze": (1, "flach"), "D1@t1": (1, "quer"), "D1@k1_pfad": (1, "flach"),
                "D1@k1_skizze": (0, "flach"), "D1@g1_positionen": (1, "flach"), "D1@r1": (1, "flach"),
                "D3@m1": (1, "flach"), "D1@f1_skizze": (1, "flach"), "D1@f1": (1, "quer")}
    for name, (achse, modus) in erwartet.items():
        assert (plan[name].achse, plan[name].modus) == (achse, modus), name


def test_bezug_je_mass():
    """Nutzer 18.11.2026: Mittellinien nur für Maße mit Mittenbezug – der Bezug kommt aus dem Maßprotokoll."""
    plan = _nach_name(massplan_fraesteil(*_spannplatte()))
    assert plan["D2@k1_pfad"].bezug == "ursprung" and plan["D3@t1_skizze"].bezug == "-rand"
    assert plan["D1@f1_skizze"].bezug is None


# --- Stufe 3: Angaben und Textzusätze ---------------------------------------------------------------------------------

def _buchse_protokoll():
    return json.loads((DATEN / "buchse.protokoll.json").read_text(encoding="utf-8"))


def test_angaben_spannplatte():
    plan = massplan_fraesteil(*_spannplatte())
    angaben = {m.merkmal: m for m in plan if m.quelle == "angabe"}
    assert set(angaben) == {"g1", "st"} and angaben["g1"].text.startswith("5 × M6")
    assert (angaben["g1"].achse, angaben["g1"].modus) == (1, "flach")
    teilung = _nach_name(plan)["D3@m1"]
    assert (teilung.praefix, teilung.suffix) == ("4 × ", " (= 120)")


def test_buchse_lochkreis_ersetzt_lage_und_durchmesser():
    plan = massplan(_buchse(), _buchse_protokoll())
    assert [m.text for m in plan if m.quelle == "angabe"] == ["4 × Ø6 – durch\nTK Ø40"]
    assert not [m for m in plan if m.merkmal == "f5" and m.quelle == "modell"]   # Ø6 und Radius 20 entfallen


def test_fase_mit_45_grad():
    plan = massplan(_buchse(), _buchse_protokoll())
    assert {m.suffix for m in plan if m.art == "fase"} == {" × 45°"}


def test_buchse_angabe_achse_aus_kreismuster():
    """Ruling B: Fläche {nahe: …} hat keine Achse – dann die Achse des Kreismusters (y = 1), Ansicht flach."""
    angabe = next(m for m in massplan(_buchse(), _buchse_protokoll()) if m.quelle == "angabe")
    assert (angabe.achse, angabe.modus, angabe.merkmal, angabe.art) == (1, "flach", "f5", "angabe")


def test_angabe_ohne_achse_gemeldet():
    from swki.zeichnung.massplan import massplan_meldungen

    spec = {"parameter": {}, "features": [{"id": "b1", "typ": "bohrung", "flaeche": {"nahe": [0, 0, 0]},
                                           "positionen": [[1, 2]], "durchmesser": 5, "durch": True}]}
    assert "ANGABE_OHNE_ACHSE: b1" in massplan_meldungen(spec)
    assert next(m for m in massplan_fraesteil(spec, {"knoten": []}) if m.quelle == "angabe").achse is None


def test_angabe_meldungen_aus_bohrungsangabe():
    from swki.zeichnung.massplan import massplan_meldungen

    spec = {"parameter": {}, "features": [{"id": "b1", "typ": "bohrung", "flaeche": "oben",
                                           "positionen": [[1, 2]], "durchmesser": 5}]}
    assert any(m.startswith("ANGABE_UNVOLLSTAENDIG: b1") for m in massplan_meldungen(spec))


def test_bohrung_tiefe_und_senkung_nur_in_der_angabe():
    spec = {"parameter": {}, "features": [
        {"id": "b1", "typ": "bohrung", "durchmesser": 6, "tiefe": 8, "flaeche": {"feature": "f1", "flaeche": "+y"},
         "positionen": [[0, 0]], "senkung": {"durchmesser": 11, "tiefe": 3}}]}
    protokoll = {"knoten": [{"id": "b1", "masse": [
        {"name": "D1@b1_skizze", "art": "durchmesser", "pfad": "features[0].durchmesser", "wert": 6, "bezug": None},
        {"name": "D1@b1", "art": "tiefe", "pfad": "features[0].tiefe", "wert": 8, "bezug": None},
        {"name": "D1@b1_senkung_skizze", "art": "durchmesser", "pfad": "features[0].senkung.durchmesser", "wert": 11,
         "bezug": None},
        {"name": "D1@b1_senkung", "art": "tiefe", "pfad": "features[0].senkung.tiefe", "wert": 3, "bezug": None}]}]}
    plan = massplan_fraesteil(spec, protokoll)
    assert [m.quelle for m in plan] == ["angabe"]
    assert "Senkung Ø11 × 3 tief" in plan[0].text and plan[0].text.startswith("Ø6 – 8 tief")


def test_fase_mit_winkel_suffix_nur_am_abstand():
    spec = {"parameter": {}, "features": [{"id": "fa", "typ": "fase", "abstand": 1, "winkel": 30}]}
    protokoll = {"knoten": [{"id": "fa", "masse": [
        {"name": "D1@fa", "art": "abstand", "pfad": "features[0].abstand", "wert": 1, "bezug": None},
        {"name": "D2@fa", "art": "winkel", "pfad": "features[0].winkel", "wert": 30, "bezug": None}]}]}
    plan = massplan_fraesteil(spec, protokoll)
    assert [(m.name, m.suffix) for m in plan] == [("D1@fa", " × 30°")]
    spec["features"][0].pop("winkel")
    assert massplan_fraesteil(spec, {"knoten": [{"id": "fa", "masse": protokoll["knoten"][0]["masse"][:1]}]})[0].suffix \
        == " × 45°"


# --- Stufe 4 Task 2: Anforderungen im Maßplan ---------------------------------------------------------------------------

def _lade_ref(pfad: str) -> dict:
    return yaml.safe_load((REF / pfad).read_text(encoding="utf-8"))


def _spannplatte_protokoll():
    return _spannplatte()[1]


def test_spannplatte_z_anforderungen():
    spec = _lade_ref("zeichnung/spannplatte_z.yaml")
    plan = massplan(spec, _spannplatte_protokoll())
    stift = next(m for m in plan if m.quelle == "angabe" and m.merkmal == "st")
    assert stift.text.startswith("2 × Ø8 H7 Ⓔ – 15 tief")
    # Nutzer 28.11.2026: Stiftbohrung ohne eigene Rauheit (Sammelrauheit gilt)
    assert {(m.merkmal, m.text) for m in plan if m.quelle == "rauheit"} == {("t1", "Ra 1,6")}
    assert {(m.merkmal, m.form_lage.symbol, m.text) for m in plan if m.quelle == "form_lage"} == {
        ("f1", "<IGTOL-FLAT>", "0,02"), ("t1", "<IGTOL-PARA>", "0,05")}
    assert sorted(m.text for m in plan if m.quelle == "bezug") == ["A", "B"]
    assert {m.anker["flaeche"] for m in plan if m.quelle == "bezug"} == {"-y", "-x"}
    abstand = _nach_name(plan)["D1@st_positionen"]          # Paarabstand 150 aus "=2 * (-A/2)", Parameter A ±0,02
    assert abstand.toleranz == Toleranz(None, 0.02, -0.02, False)
    assert len({m.id for m in plan}) == len(plan)


def test_anforderungseintraege_sind_keine_masse():
    plan = massplan(_lade_ref("zeichnung/spannplatte_z.yaml"), _spannplatte_protokoll())
    for m in plan:
        if m.quelle in ("rauheit", "form_lage", "bezug"):
            assert m.wert == 0.0 and m.name is None and m.art == m.quelle


def test_achse_der_anforderungseintraege():
    spec = _lade_ref("zeichnung/spannplatte_z.yaml")
    next(f for f in spec["features"] if f["id"] == "st")["rauheit"] = {"Ra": 0.8}  # eigene Rauheit an der Bohrung
    plan = massplan(spec, _spannplatte_protokoll())
    ra = {m.merkmal: (m.achse, m.modus) for m in plan if m.quelle == "rauheit"}
    assert ra["st"] == (1, "flach")                         # Bohrung: Achse ihrer Angabe
    assert ra["t1"] == (1, "quer")                          # Schnitt mit Tiefe: Achse der Skizze, Ansicht quer
    fl = {m.merkmal: (m.achse, m.modus) for m in plan if m.quelle == "form_lage"}
    assert fl["f1"] == (1, "quer")                          # Extrusion: Achse der Skizze, Modus quer


def test_buchse_z_passungen():
    plan = massplan(_lade_ref("zeichnung/buchse_z.yaml"), _buchse_protokoll())
    d = {m.wert: m.toleranz for m in plan if m.art == "durchmesser"}
    assert d[20] == Toleranz("H7", None, None, True) and d[32] == Toleranz("k6", None, None, True)
    assert d[50] is None and d[30] is None


def test_toleranz_ohne_mass_gemeldet():
    spec = {**_lade_ref("zeichnung/buchse_z.yaml")}
    spec["toleranzen"] = {**spec["toleranzen"], "L_bund": {"oben": 0.1, "unten": 0}, "GIBTSNICHT": {"passung": "h9"}}
    meld = massplan_meldungen(spec)
    assert "TOLERANZ_OHNE_MASS: GIBTSNICHT" in meld
    assert "TOLERANZ_OHNE_MASS: L_bund" not in meld and "TOLERANZ_OHNE_MASS: D_innen" not in meld
    plan = massplan(spec, _buchse_protokoll())
    assert next(m for m in plan if m.art == "laenge" and m.wert == 8).toleranz == Toleranz(None, 0.1, 0, False)


def test_toleranz_ohne_mass_mit_protokoll():
    spec = _lade_ref("zeichnung/spannplatte_z.yaml")
    spec["toleranzen"] = {**spec["toleranzen"], "GR": {"oben": 0.1, "unten": -0.1}}   # GR steckt im Lagemaß der Gewinde
    assert "TOLERANZ_OHNE_MASS: GR" not in massplan_meldungen(spec, _spannplatte_protokoll())
    spec["toleranzen"] = {**spec["toleranzen"], "NB": {"oben": 0.1, "unten": 0}, "ZZ": {"oben": 0.1, "unten": 0}}
    assert "TOLERANZ_OHNE_MASS: ZZ" in massplan_meldungen(spec, _spannplatte_protokoll())


def test_feature_toleranz_an_schnitt_ohne_mass():
    spec = _lade_ref("zeichnung/spannplatte_z.yaml")
    spec["features"][1]["passung"] = "H8"                    # t1 (schnitt): kein eindeutiges Maß
    assert "TOLERANZ_OHNE_MASS: t1" in massplan_meldungen(spec)


def test_ohne_anforderungen_wie_bisher():
    plan = massplan(*_spannplatte())
    assert all(m.toleranz is None for m in plan) and not [m for m in plan if m.quelle in ("rauheit", "form_lage", "bezug")]
    spec, protokoll = _spannplatte()
    assert not [m for m in massplan_meldungen(spec, protokoll) if m.split(":")[0] in
                ("TOLERANZ_OHNE_MASS", "FORM_LAGE_IT_OHNE_TABELLE", "FUNKTION_UNBESTAETIGT")]


def test_funktion_unbestaetigt_gemeldet():
    spec = _lade_ref("zeichnung/spannplatte_z.yaml")
    assert not any(m.startswith("FUNKTION_UNBESTAETIGT") for m in massplan_meldungen(spec))   # H7 bestätigt 29.11.
    spec["features"][0]["funktion"] = "lagersitz_welle"
    assert any(m.startswith("FUNKTION_UNBESTAETIGT: f1") for m in massplan_meldungen(spec))


def test_form_lage_it_ohne_tabelle_gemeldet():
    spec = {"parameter": {}, "features": [{"id": "w1", "typ": "extrusion", "funktion": "lagersitz_welle"}]}
    plan = massplan(spec, {"knoten": []})
    assert "FORM_LAGE_IT_OHNE_TABELLE: w1 rundheit IT4 – keine ISO-286-Tabelle" in massplan_meldungen(spec)
    assert not [m for m in plan if m.quelle == "form_lage"] and [m.text for m in plan if m.quelle == "rauheit"] == ["Ra 0,8"]


def test_parameter_treibt_zwei_masse():
    spec = {"parameter": {"A": 10}, "toleranzen": {"A": {"oben": 0.1, "unten": -0.1}}, "features": [{"id": "f1"}]}
    protokoll = {"knoten": [{"id": "f1", "masse": [
        {"name": "D1@f1_skizze", "art": "lage", "pfad": "features[0].skizze.elemente[0].kreis.mitte[0]", "wert": 5,
         "bezug": None, "roh": "=A/2"},
        {"name": "D2@f1_skizze", "art": "groesse", "pfad": "features[0].skizze.elemente[0].kreis.durchmesser",
         "wert": 10, "bezug": None, "roh": "=A"}]}]}
    plan = massplan(spec, protokoll)
    assert [m.toleranz for m in plan] == [Toleranz(None, 0.1, -0.1, False)] * 2
    assert len(plan) == 2


# --- Nachbesserung Review Task 2 ----------------------------------------------------------------------------------------

def test_unbekannte_funktion_an_bohrung_stuerzt_nicht_ab():
    spec = _lade_ref("zeichnung/spannplatte_z.yaml")
    next(f for f in spec["features"] if f["id"] == "st")["funktion"] = "gibtsnicht"
    plan = massplan(spec, _spannplatte_protokoll())
    assert any(m.quelle == "angabe" and m.merkmal == "st" for m in plan)
    assert any(m.startswith("FUNKTION_UNBEKANNT: st") for m in massplan_meldungen(spec))


def test_toleranz_mehrdeutig_gemeldet():
    spec = {"parameter": {"A": 10, "AB": 4}, "toleranzen": {"A": {"oben": 0.1, "unten": -0.1},
                                                             "AB": {"oben": 0.2, "unten": -0.2}},
            "features": [{"id": "f1"}]}
    protokoll = {"knoten": [{"id": "f1", "masse": [
        {"name": "D1@f1_skizze", "art": "groesse", "pfad": "features[0].skizze.elemente[0].kreis.durchmesser",
         "wert": 14, "bezug": None, "roh": "=A+AB"}]}]}
    plan = massplan(spec, protokoll)
    assert plan[0].toleranz == Toleranz(None, 0.1, -0.1, False)                 # erster gewinnt
    assert "TOLERANZ_MEHRDEUTIG: D1@f1_skizze: A, AB" in massplan_meldungen(spec, protokoll)
    assert "TOLERANZ_OHNE_MASS: A" not in massplan_meldungen(spec, protokoll)       # AB verliert (erster gewinnt)


def test_toleranz_an_gewinde_ohne_aufnahme_gemeldet():
    spec = {"parameter": {}, "features": [
        {"id": "g1", "typ": "normbohrung", "art": "gewinde", "groesse": "M6", "positionen": [[0, 0]], "tiefe": 10,
         "flaeche": "oben", "toleranz": {"oben": 0.1, "unten": 0}}]}
    assert "TOLERANZ_OHNE_MASS: g1" in massplan_meldungen(spec)


def test_treibender_parameter_nur_ganze_namen():
    from swki.zeichnung.toleranzangaben import treibender_parameter

    tol = {"A": Toleranz(None, 0.1, -0.1, False)}
    assert [treibender_parameter(r, tol) for r in ("=AB*2", "=TA+1", "=A2", 5, "=A/2")] == [None, None, None, None, "A"]


def test_drehteil_fasenmass_quer_zur_drehachse():
    """Review Task 5 (I5): Das Fasenmaß eines Drehteils gehört in die Ansicht quer zur Drehachse (Längsschnitt); in
    der Stirnansicht setzte D1@f2 an zwei konzentrischen Kreisen an und ließ sich nicht als Zeichnungsmaß setzen."""
    plan = massplan(_lade_ref("zeichnung/buchse_z.yaml"), _buchse_protokoll())
    fasen = [m for m in plan if m.art == "fase"]
    assert fasen and all((m.achse, m.modus) == (1, "quer") for m in fasen)
    platte = massplan(*_spannplatte())
    assert all(m.modus != "quer" or m.art != "fase" for m in platte)


def test_fasenmass_nur_an_rotationskanten_quer(monkeypatch):
    """Nachbesserung C: Nur Fasen an Rotationskanten wandern in die Ansicht quer zur Drehachse – mit bekannter Ansicht
    die Blickrichtung entlang der Drehachse (flach); ohne (Fasen des Drehteils) Kanten eines Rotationsprofils. Eine Fase
    mit anderer Achse, schon quer oder an der Bohrung im Bund bleibt."""
    import swki.zeichnung.massplan as mp

    spec = _lade_ref("zeichnung/buchse_z.yaml")
    spec["features"].append({"id": "fx", "typ": "fase", "kanten": [{"feature": "f5"}], "abstand": 0.5})
    spec["features"].append({"id": "fy", "typ": "fase", "kanten": [{"nahe": [20, 8, 3]}], "abstand": 0.5})
    achse = next(i for i, c in enumerate(mp.achsvektor(spec)) if c)
    andere = (achse + 1) % 3
    fasen = [Mass("D1@fa", "modell", "fase", 0.5, "fa", name="D1@fa", achse=achse, modus="flach"),
             Mass("D1@fb", "modell", "fase", 0.5, "fb", name="D1@fb", achse=andere, modus="flach"),
             Mass("D1@fc", "modell", "fase", 0.5, "fc", name="D1@fc", achse=andere, modus="quer"),
             Mass("D1@fx", "modell", "fase", 0.5, "fx", name="D1@fx"),
             Mass("D1@fy", "modell", "fase", 0.5, "fy", name="D1@fy"),
             Mass("D1@f2", "modell", "fase", 1.0, "f2", name="D1@f2")]
    monkeypatch.setattr(mp, "massplan_fraesteil", lambda s, p, ohne=frozenset(): list(fasen))
    plan = {m.name: (m.achse, m.modus) for m in mp.massplan(spec, _buchse_protokoll()) if m.art == "fase"}
    assert plan == {"D1@fa": (achse, "quer"), "D1@fb": (andere, "flach"), "D1@fc": (andere, "quer"),
                    "D1@fx": (None, None), "D1@fy": (None, None), "D1@f2": (achse, "quer")}


def test_position_nicht_unterstuetzt_in_den_meldungen():
    """Gesamtreview M2: die Meldung geht über `massplan_meldungen` in die Prüfung (Z-TOL-5)."""
    from swki.zeichnung.pruefen import MELDUNG_REGEL

    spec = {"parameter": {}, "features": [{"id": "f1", "typ": "extrusion",
                                           "form_lage": [{"art": "koaxialitaet", "wert": 0.02, "bezug": ["A"]}]}]}
    meldung = next(m for m in massplan_meldungen(spec) if m.startswith("FORM_LAGE_NICHT_UNTERSTUETZT: f1"))
    assert MELDUNG_REGEL[meldung.split(":")[0]] == ("toleranzen", "Z-TOL-5")
    assert [m.form_lage.art for m in massplan(spec, {"knoten": []}) if m.quelle == "form_lage"] == ["koaxialitaet"]


# --- Bohrungsbezug: Lochbild-Maße mit Toleranz (Nutzer 29.11.2026) ----------------------------------------------------


def _mass(name, pfad, bezug, roh, wert, art="lage", vorzeichen=1):
    return {"name": name, "pfad": pfad, "art": art, "bezug": bezug, "roh": roh, "vorzeichen": vorzeichen, "wert": wert,
            "einheit": "mm"}


def _lochbild_protokoll():
    """Maßprotokoll der Referenz LochbildZ, wie der Compiler es schreibt (Bohrungsbezug: roh = Unterschied der
    Koordinaten, Abstand 0 ist eine Ausrichtung ohne Maß)."""
    return {"knoten": [
        {"id": "f1", "masse": [_mass("D1@f1_skizze", "features[0].skizze.elemente[0].rechteck.breite", None, "=L", 90,
                                     "groesse"),
                               _mass("D2@f1_skizze", "features[0].skizze.elemente[0].rechteck.hoehe", None, "=B", 70,
                                     "groesse"),
                               _mass("D1@f1", "features[0].ende.tiefe", None, "=H", 10, "tiefe")]},
        {"id": "f2", "masse": [_mass("D1@f2_positionen", "features[1].positionen[0][0]", "-rand", "=SX", 12),
                               _mass("D2@f2_positionen", "features[1].positionen[0][1]", "-rand", "=SZ1", 10),
                               _mass("D3@f2_positionen", "features[1].positionen[1][0]", "-rand", "=SX", 12),
                               _mass("D4@f2_positionen", "features[1].positionen[1][1]", {"bohrung": 1},
                                     "=(SZ1+SA) - (SZ1)", 15)]},
        {"id": "f3", "masse": [_mass("D1@f3_positionen", "features[2].positionen[0][0]", {"bohrung": 2},
                                     "=(KX+T3/2) - (KX-T3/2)", 21),
                               _mass("D2@f3_positionen", "features[2].positionen[0][1]", "-rand", "=A1", 8.82),
                               _mass("D3@f3_positionen", "features[2].positionen[1][0]", {"bohrung": 3},
                                     "=(KX-T3/2) - (KX)", 10.5, vorzeichen=-1),
                               _mass("D4@f3_positionen", "features[2].positionen[2][0]", "-rand", "=KX", 55),
                               _mass("D5@f3_positionen", "features[2].positionen[2][1]", {"bohrung": 1},
                                     "=(A1+A2) - (A1)", 44.14)]},
    ]}


def test_lochbild_toleranz_nur_an_den_lochbildmassen():
    """Säule: Stiftabstand 15 ±0,02; Halter: 21 und 10,5 (T3) und 44,14 (A2) ±0,1 – Randmaße und 8,82 ohne Toleranz,
    keine Meldung TOLERANZ_OHNE_MASS oder TOLERANZ_MEHRDEUTIG."""
    spec, protokoll = _lade_ref("zeichnung/lochbild_z.yaml"), _lochbild_protokoll()
    plan = _nach_name(massplan(spec, protokoll))
    tol = {n: (m.treiber, m.toleranz) for n, m in plan.items() if n and n.split("@")[1] in ("f2_positionen",
                                                                                          "f3_positionen")}
    pm = lambda a: Toleranz(None, a, -a, False)  # noqa: E731
    assert tol == {"D1@f2_positionen": (None, None), "D2@f2_positionen": (None, None),
                   "D4@f2_positionen": ("SA", pm(0.02)),
                   "D1@f3_positionen": ("T3", pm(0.1)), "D2@f3_positionen": (None, None),
                   "D3@f3_positionen": ("T3", pm(0.1)), "D4@f3_positionen": (None, None),
                   "D5@f3_positionen": ("A2", pm(0.1))}   # D3@f2 fällt als gleiche Lage wie D1@f2 weg (18.11.2026)
    assert plan["D4@f2_positionen"].bezug == {"bohrung": 1} and plan["D4@f2_positionen"].art == "lage"
    meldungen = massplan_meldungen(spec, protokoll)
    assert not [m for m in meldungen if m.startswith(("TOLERANZ_OHNE_MASS", "TOLERANZ_MEHRDEUTIG"))], meldungen


# --- Ursprung außerhalb (Plan 2026-12-04, Aufgabe A, Punkte 1 und 2) ---------------------------------------------------

def _winkel():
    """Referenz `zeichnung/ursprung_z.yaml` (Winkel in Maschinenkoordinaten) mit dem Maßprotokoll ihres Live-Baus
    (`test_live_zeichnen.test_zeichnen_ursprung_aussen`, 04.12.2026)."""
    spec = _lade_ref("zeichnung/ursprung_z.yaml")
    protokoll = json.loads((DATEN / "ursprung_z.protokoll.json").read_text(encoding="utf-8"))
    return spec, protokoll


def _saeule():
    """Synthetische Säule (`daten/saeule_z.yaml`) mit einem Protokoll nur der nötigen Einträge."""
    spec = yaml.safe_load((DATEN / "saeule_z.yaml").read_text(encoding="utf-8"))
    protokoll = json.loads((DATEN / "saeule_z.protokoll.json").read_text(encoding="utf-8"))
    return spec, protokoll


def test_winkel_keine_lage_zum_maschinenursprung():
    """Zeichnungsprüfer lauf-6 (Prüfstation): Lagen maßen zum Maschinenursprung. Der Grundkörper f1 (ein Rechteck)
    bekommt nur seine Größe; f2 und f3 liegen bündig an f1 (Lage folgt aus ihrer Größe)."""
    plan = massplan_fraesteil(*_winkel())
    namen = {m.name for m in plan if m.quelle == "modell"}
    for weg in ("D3@f1_skizze", "D4@f1_skizze", "D3@f2_skizze", "D4@f2_skizze", "D3@f3_skizze", "D4@f3_skizze"):
        assert weg not in namen, weg
    assert not [m for m in plan if m.bezug == "ursprung"]
    assert {"D1@f1_skizze", "D2@f1_skizze", "D1@f1", "D1@f2_skizze", "D1@f2", "D3@f4_skizze", "D4@f4_skizze",
            "D1@f3_skizze", "D1@f3", "D1@f6_positionen", "D4@f6_positionen"} <= namen


def test_winkel_lage_von_schenkel_b_zur_anlagekante():
    """Die X-Lage von Schenkel B steckt im Ebenenversatz (120 zum Ursprung, bisher still weg): jetzt ein neues Maß
    von der nächsten Anlagefläche (f2 −x, X −125, Bezug des Langlochs) zur Skizzenebene von f3 (X −120)."""
    plan = massplan_fraesteil(*_winkel())
    neu = [m for m in plan if m.quelle == "neu" and not m.hilfsmass]   # dazu das Gesamtmaß z (eigener Test)
    assert len(neu) == 1, neu
    m = neu[0]
    assert m.merkmal == "f3" and m.art == "lage" and m.wert == pytest.approx(5.0) and m.name is None
    assert m.geometrie == {"modellachse": 0, "von": -125.0, "bis": -120.0}
    assert (m.achse, m.modus) == (0, "quer") and m.bezug is None


def test_gesamtmass_je_achse_als_hilfsmass():
    """Zeichnungsprüfer lauf-6 Kamerahalter (05.12.2026, Z-VOLL-1): die Tiefe des Winkels (Teil z, Y 208,3…258,3) stand
    nur als Kette der Features 38,50 + 10,00 + 1,50 auf dem Blatt; der Fertiger braucht das Gesamtmaß zum Abrichten des
    Rohlings. Jede Achse des Hüllquaders bekommt ein Gesamtmaß; fehlt es, weil die Kette es schon festlegt, als Hilfsmaß
    in Klammern (Kantenmaß zwischen den Außenflächen, keine geschlossene Kette Z-UEB-1). UrsprungZ (Winkel nach dem
    Kamerahalter): z 42 (−202…−160) fehlt; x 40 und y 50 stehen als Größe von f1."""
    spec, protokoll = _winkel()
    gesamt = [m for m in massplan_fraesteil(spec, protokoll) if m.hilfsmass]
    assert len(gesamt) == 1, gesamt
    m = gesamt[0]
    assert m.quelle == "neu" and m.art == "laenge" and m.wert == pytest.approx(42.0) and m.toleranz is None
    assert m.geometrie == {"modellachse": 2, "von": -202.0, "bis": -160.0} and (m.achse, m.modus) == (2, "quer")
    assert kantenmass(m) and m.id == "gesamt:z" and m.merkmal in {f["id"] for f in spec["features"]}
    assert "GESAMTMASS_HILFSMASS: Achse z 42 (Kette der Features) – als Hilfsmaß in Klammern" \
        in massplan_meldungen(spec, protokoll)


def test_gesamtmass_steht_schon_nichts_neu():
    """Steht das Gesamtmaß als Maß eines Features (Säule, Spannplatte: Grundkörper), kommt nichts dazu; ohne Hülle
    (Drehteil, Quadermodell unvollständig) ebenso nicht."""
    for spec, protokoll in (_saeule(), _spannplatte()):
        assert not [m for m in massplan_fraesteil(spec, protokoll) if m.hilfsmass]
    spec, protokoll = _winkel()
    spec["features"][3]["skizze"]["ebene"] = {"nahe": [-120, 40, -170]}     # Quadermodell unvollständig
    assert not [m for m in massplan_fraesteil(spec, protokoll) if m.hilfsmass]


def test_gesamtmass_nicht_doppelt_bei_polygon():
    """Grundkörper aus einem Polygon: die Strecke seiner Längen kennt das Quadermodell nicht. Hat ein Längenmaß den Wert
    der Hülle (x 40), kommt kein Hilfsmaß dazu – lieber kein Doppel als eine Klammer neben dem Maß."""
    spec = {"parameter": {}, "features": [
        {"id": "f1", "typ": "extrusion", "skizze": {"ebene": "vorne", "elemente": [{"polygon": {"punkte": [
            [-170, 10], [-130, 10], [-130, 20], [-150, 20], [-150, 35], [-170, 35]]}}]},
         "ende": {"typ": "blind", "tiefe": 10}}]}
    prot = {"knoten": [{"id": "f1", "masse": [
        {"name": "D1@f1_skizze", "pfad": "features[0].skizze.elemente[0].polygon.punkte[1][0]", "art": "groesse",
         "roh": 40, "wert": 40}]}]}
    ids = {m.id for m in massplan_fraesteil(spec, prot) if m.hilfsmass}
    assert "gesamt:x" not in ids and {"gesamt:y", "gesamt:z"} <= ids   # y 25 und z 10: kein Maß dieser Länge


def test_winkel_doppelte_masse_nur_einmal():
    """Höhe 50 aus f1, f2 und f3 (gleiche Strecke, die Aufsätze berühren sich) einmal; die Tiefe des Langlochs (12,
    geht durch den Schenkel) gar nicht – beides gemeldet (MASS_ENTFAELLT)."""
    spec, protokoll = _winkel()
    plan = massplan_fraesteil(spec, protokoll)
    namen = [m.name for m in plan if m.quelle == "modell"]
    assert namen.count("D2@f1_skizze") == 1 and "D2@f2_skizze" not in namen and "D2@f3_skizze" not in namen
    assert "D1@f4" not in namen
    assert [m.wert for m in plan if m.quelle == "modell"].count(50) == 1
    meld = massplan_meldungen(spec, protokoll)
    assert "MASS_ENTFAELLT: D2@f2_skizze (f2) – gleiche Strecke wie D2@f1_skizze" in meld, meld
    assert "MASS_ENTFAELLT: D1@f4 (f4) – Tiefe eines durchgehenden Schnitts (geht durch)" in meld, meld


def test_doppeltes_mass_gibt_seine_toleranz_weiter():
    spec, protokoll = _winkel()
    spec["toleranzen"]["H"] = {"oben": 0.05, "unten": -0.05}
    protokoll = json.loads(json.dumps(protokoll))
    for kn in protokoll["knoten"]:          # nur die Höhe von f2 trägt H im Ausdruck
        for m in kn["masse"]:
            if m["name"] in ("D2@f1_skizze", "D2@f3_skizze"):
                m["roh"] = 50
    plan = {m.name: m for m in massplan_fraesteil(spec, protokoll)}
    assert "D2@f2_skizze" not in plan
    assert plan["D2@f1_skizze"].treiber == "H" and plan["D2@f1_skizze"].toleranz.oben == pytest.approx(0.05)


def test_saeule_grundkoerper_nur_groesse():
    """Säule weit vom Ursprung: die Lage des Grundkörpers (ein Rechteck) zum Ursprung entfällt, die Größe bleibt."""
    plan = massplan_fraesteil(*_saeule())
    namen = {m.name for m in plan if m.quelle == "modell"}
    assert "D3@f1_skizze" not in namen and "D4@f1_skizze" not in namen
    assert {"D1@f1_skizze", "D2@f1_skizze", "D1@f1", "D1@f4_positionen", "D2@f4_positionen"} <= namen
    assert not [m for m in plan if m.quelle == "neu"]


def test_ursprung_im_teil_wie_bisher():
    """Spannplatte: Ursprung in der Plattenmitte – Lagemaße ab Mitte/Ursprung bleiben (Mittellinien, Nutzer 19.11.)."""
    spec, protokoll = _spannplatte()
    vorher = [m.name for m in massplan_fraesteil(spec, protokoll)]
    assert "D3@t1_skizze" in vorher and not [m for m in massplan_fraesteil(spec, protokoll) if m.quelle == "neu"]


def test_ursprung_aussen_ohne_quadermodell_wie_bisher():
    """Kennt das Quadermodell einen Aufsatz nicht (hier eine Skizze auf einer `nahe`-Fläche), bleibt alles beim Alten."""
    spec, protokoll = _winkel()
    spec["features"][3]["skizze"]["ebene"] = {"nahe": [-120, 40, -170]}
    namen = {m.name for m in massplan_fraesteil(spec, protokoll)}
    assert "D3@f1_skizze" in namen and "D3@f3_skizze" in namen


def test_ursprung_z_versatz_von_schenkel_b_und_angaben():
    """Referenz `zeichnung/ursprung_z.yaml` (Live-Test): Ebenenversatz X −120 von Schenkel B → 5 ab der Anlagekante
    X −125 (Bezug des Langlochs); das Langloch geht durch, die M4 bekommt die Kernloch-Zeile."""
    from swki.zeichnung.quader import quadermodell, schnitt_geht_durch
    from swki.zeichnung.ursprung import entscheide

    spec = _lade_ref("zeichnung/ursprung_z.yaml")
    m = quadermodell(spec)
    assert m.vollstaendig and schnitt_geht_durch(m, "f4")
    versatz = {"name": "D1@Ebene3", "pfad": "features[3].skizze.ebene.versatz.abstand", "art": "versatz", "roh": "=XB",
               "wert": 120}
    e = entscheide(spec, m, "f3", versatz, "f1")
    assert (e.art, e.achse, e.von, e.bis) == ("neu", 0, -125.0, -120.0)
    lage_b = {"name": "D3@f3_skizze", "pfad": "features[3].skizze.elemente[0].rechteck.mitte[0]", "art": "lage",
              "bezug": "ursprung", "roh": "=-(ZP+TA+ZE)/2 - (ZE-ZP-TA)/2", "wert": 160}
    assert entscheide(spec, m, "f3", lage_b, "f1").art == "weg"     # bündig an der Vorderseite von Schenkel A
    angabe = next(x for x in massplan_fraesteil(spec, {"knoten": []}) if x.merkmal == "f5")
    assert angabe.text == "M4 – 8 tief\nKernloch 10 tief\nSenkung Ø4 × 90°"


def test_buendig_nur_an_frueheren_aufsaetzen():
    """Review 04.12.: Zwei Aufsätze, die nur aneinander liegen, verlieren nicht beide ihre Lage – bündig zählt nur zu
    einem Feature, das in der Spec davor steht."""
    from swki.zeichnung.quader import quadermodell
    from swki.zeichnung.ursprung import entscheide

    spec = {"parameter": {}, "features": [
        {"id": "f1", "typ": "extrusion", "skizze": {"ebene": "vorne", "elemente": [
            {"rechteck": {"mitte": [-150, 20], "breite": 40, "hoehe": 20}}]}, "ende": {"typ": "blind", "tiefe": 10}},
        {"id": "a", "typ": "extrusion", "skizze": {"ebene": "vorne", "elemente": [
            {"rechteck": {"mitte": [-150, 50], "breite": 10, "hoehe": 10}}]}, "ende": {"typ": "blind", "tiefe": 10}},
        {"id": "b", "typ": "extrusion", "skizze": {"ebene": "vorne", "elemente": [
            {"rechteck": {"mitte": [-140, 50], "breite": 10, "hoehe": 10}}]}, "ende": {"typ": "blind", "tiefe": 10}}]}
    m = quadermodell(spec)

    def lage(fid, i):
        return {"name": f"D3@{fid}", "pfad": f"features[{i}].skizze.elemente[0].rechteck.mitte[0]", "art": "lage",
                "bezug": "ursprung", "roh": -155 if fid == "a" else -145, "wert": 1}

    assert entscheide(spec, m, "a", lage("a", 1), "f1").art == "neu"     # a liegt an keinem früheren Aufsatz (x)
    assert entscheide(spec, m, "b", lage("b", 2), "f1").art == "weg"     # b liegt bündig an a (x = −145)


def test_bohrmuster_macht_das_quadermodell_nicht_unvollstaendig():
    """Review 04.12.: ein Muster nur aus Bohrungen ist kein Aufsatz (sonst fiele jedes Teil mit Lochreihe still auf das
    alte Verhalten zurück)."""
    from swki.zeichnung.quader import quadermodell

    spec = _lade_ref("zeichnung/spannplatte_z.yaml")
    m = quadermodell(spec)
    assert "m1" not in m.aufsaetze and "s1" not in m.aufsaetze and m.vollstaendig


def test_rueckfall_auf_ursprung_wird_gemeldet():
    spec, protokoll = _winkel()
    spec["features"][3]["skizze"]["ebene"] = {"nahe": [-120, 40, -170]}
    meld = [x for x in massplan_meldungen(spec, protokoll) if x.startswith("MASSBEZUG_UNGEPRUEFT")]
    assert meld and any("D3@f1_skizze" in x for x in meld), meld
    assert not [x for x in massplan_meldungen(*_spannplatte()) if x.startswith("MASSBEZUG_UNGEPRUEFT")]
    assert not [x for x in massplan_meldungen(*_winkel()) if x.startswith("MASSBEZUG_UNGEPRUEFT")]


# --- Review 04.12. zu Aufgabe A (Ursprung außerhalb) -------------------------------------------------------------------

def _lage(name, pfad, roh, wert=1.0, art="lage", bezug="ursprung"):
    return {"name": name, "pfad": pfad, "art": art, "bezug": bezug, "roh": roh, "wert": wert}


def _rechteck_feature(fid, mitte, breite, hoehe, ebene="vorne", tiefe=10, typ="extrusion", ende=None):
    return {"id": fid, "typ": typ, "skizze": {"ebene": ebene, "elemente": [
        {"rechteck": {"mitte": mitte, "breite": breite, "hoehe": hoehe}}]},
        "ende": ende or {"typ": "blind", "tiefe": tiefe}}


_L_PROFIL = {"parameter": {"X0": 200}, "toleranzen": {}, "features": [
    {"id": "f1", "typ": "extrusion", "skizze": {"ebene": "vorne", "elemente": [{"polygon": {"punkte": [
        ["=X0", 100], ["=X0+50", 100], ["=X0+50", 110], ["=X0+10", 110], ["=X0+10", 140], ["=X0", 140]]}}]},
     "ende": {"typ": "blind", "tiefe": 20}}]}
_L_PROTOKOLL = {"knoten": [{"id": "f1", "masse": [
    _lage("D1@f1_skizze", "features[0].skizze.elemente[0].polygon.punkte[0][0]", "=X0", 200),
    _lage("D2@f1_skizze", "features[0].skizze.elemente[0].polygon.punkte[1][0]", "=X0+50", 250),
    _lage("D3@f1_skizze", "features[0].skizze.elemente[0].polygon.punkte[2][1]", 110, 110),
    _lage("D4@f1_skizze", "features[0].skizze.elemente[0].polygon.punkte[3][0]", "=X0+10", 210),
    _lage("D5@f1_skizze", "features[0].skizze.elemente[0].polygon.punkte[4][1]", 140, 140),
    _lage("D6@f1_skizze", "features[0].skizze.elemente[0].polygon.punkte[0][1]", 100, 100),
    {"name": "D1@f1", "pfad": "features[0].ende.tiefe", "art": "tiefe", "roh": 20, "wert": 20}]}]}


def test_polygon_grundkoerper_bekommt_lagen_zu_den_huellflaechen():
    """Review 04.12. (1): „nur Größe“ gilt nur für ein einzelnes Rechteck oder einen Kreis. Ein L-Profil weit vom
    Ursprung blieb sonst ohne Lage seiner Ecken (nur die Tiefe 20). Jetzt je Achse und Strecke ein neues Maß, ohne
    Doppelte: x 50 (Breite) und 10 (Steg), y 40 (Höhe) und 10 (Fuß)."""
    plan = massplan_fraesteil(_L_PROFIL, _L_PROTOKOLL)
    neu = sorted((m.geometrie["modellachse"], m.wert) for m in plan if m.quelle == "neu")
    assert neu == [(0, 10.0), (0, 50.0), (1, 10.0), (1, 40.0)], neu
    assert not [m for m in plan if m.quelle == "modell" and m.bezug == "ursprung"]


def test_rechteck_grundkoerper_weiter_nur_groesse():
    spec = {"parameter": {}, "features": [_rechteck_feature("f1", [-150, 20], 40, 20)]}
    prot = {"knoten": [{"id": "f1", "masse": [
        _lage("D3@f1_skizze", "features[0].skizze.elemente[0].rechteck.mitte[0]", -150, 150),
        _lage("D4@f1_skizze", "features[0].skizze.elemente[0].rechteck.mitte[1]", 20, 20)]}]}
    # das Teilprotokoll hat keine Größen: die Hülle bekommt Gesamtmaße (eigener Test), sonst bleibt nichts
    assert [m for m in massplan_fraesteil(spec, prot) if not m.hilfsmass] == []


def test_polygon_buendig_nur_am_gemessenen_punkt():
    """Review 04.12. (2): Bündigkeit eines Polygons über seinen Hüllquader verwarf auch eine innere Ecke. Der Aufsatz a
    (Polygon, Ecken bei x −130, −115, −100) liegt mit x −130 bündig an f1 (x −170 … −130); die innere Ecke −115
    braucht ihr Maß."""
    from swki.zeichnung.quader import quadermodell
    from swki.zeichnung.ursprung import entscheide

    spec = {"parameter": {}, "features": [
        _rechteck_feature("f1", [-150, 20], 40, 20),
        {"id": "a", "typ": "extrusion", "skizze": {"ebene": "vorne", "elemente": [{"polygon": {"punkte": [
            [-130, 30], [-100, 30], [-100, 40], [-115, 40], [-115, 50], [-130, 50]]}}]},
         "ende": {"typ": "blind", "tiefe": 10}}]}
    m = quadermodell(spec)
    innen = _lage("D4@a_skizze", "features[1].skizze.elemente[0].polygon.punkte[3][0]", -115, 115)
    aussen = _lage("D1@a_skizze", "features[1].skizze.elemente[0].polygon.punkte[0][0]", -130, 130)
    assert entscheide(spec, m, "a", aussen, "f1").art == "weg"
    e = entscheide(spec, m, "a", innen, "f1")
    assert e.art == "neu" and abs(e.bis - e.von) == pytest.approx(15.0)


def test_rechteckmitte_neu_zielt_auf_die_naehere_kante():
    """Review 04.12. (5): ein neues Maß zur Mitte fand keine Kante (MASS_NICHT_GESETZT). Beim Rechteck zielt es auf
    die nähere Rechteckkante; die Lage der Mitte folgt mit der Größe."""
    from swki.zeichnung.quader import quadermodell
    from swki.zeichnung.ursprung import entscheide

    spec = {"parameter": {}, "features": [_rechteck_feature("f1", [-150, 20], 40, 20),
                                         _rechteck_feature("a", [-140, 40], 10, 10)]}
    lage = _lage("D3@a_skizze", "features[1].skizze.elemente[0].rechteck.mitte[0]", -140, 140)
    e = entscheide(spec, quadermodell(spec), "a", lage, "f1")
    assert (e.art, e.von, e.bis) == ("neu", -130.0, -135.0)     # Außenfläche x −130, Rechteck x −145 … −135


def test_toleranz_geht_nur_mit_wenn_der_treiber_das_neue_mass_treibt():
    """Review 04.12. (4): Toleranz nur übertragen, wenn das neue Maß sich mit dem Treiber um ±1 ändert; bei −1 mit
    getauschten Abmaßen, sonst nicht (TOLERANZ_NICHT_UEBERTRAGEN)."""
    def spec(lage_x, p=15):
        return {"parameter": {"P": p, "B": 10}, "toleranzen": {"P": {"oben": 0.05, "unten": -0.01}},
                "features": [_rechteck_feature("f1", [-150, 20], 40, 20),
                             {"id": "b", "typ": "bohrung", "durchmesser": 5, "durch": True,
                              "flaeche": {"feature": "f1", "flaeche": "+z"}, "positionen": [[lage_x, 20]]}]}

    def prot(roh):
        return {"knoten": [{"id": "b", "masse": [_lage("D1@b_positionen", "features[1].positionen[0][0]", roh, 1)]}]}

    plus = {m.id: m for m in massplan_fraesteil(spec("=-170+P"), prot("=-170+P"))}["b:lage:D1@b_positionen"]
    assert plus.toleranz == Toleranz(None, 0.05, -0.01, False) and plus.wert == pytest.approx(15)
    # x −130 − P = −160 liegt näher an −170: das Maß ist 40 − P, wächst also mit −P
    minus = {m.id: m for m in massplan_fraesteil(spec("=-130-P", 30), prot("=-130-P"))}["b:lage:D1@b_positionen"]
    assert minus.toleranz == Toleranz(None, 0.01, -0.05, False) and minus.wert == pytest.approx(10)  # Abmaße getauscht
    # Bezug und Merkmal wandern beide mit P: das Maß trägt die Toleranz nicht
    s = spec("=-160+P")
    s["features"][0]["skizze"]["elemente"][0]["rechteck"]["mitte"] = ["=-150+P", 20]
    p = prot("=-160+P")
    ohne = {m.id: m for m in massplan_fraesteil(s, p)}["b:lage:D1@b_positionen"]
    assert ohne.toleranz is None
    assert any(x.startswith("TOLERANZ_NICHT_UEBERTRAGEN: D1@b_positionen") for x in massplan_meldungen(s, p))


def test_doppelmass_nur_bei_beruehrenden_aufsaetzen_und_gleicher_toleranz():
    """Review 04.12. (3): zwei getrennte Aufsätze gleicher Höhe bleiben beide bemaßt; berühren sie sich, zählt die
    Strecke einmal – mit abweichender Toleranz nicht (sonst ginge die engere verloren)."""
    def spec(x2, tol2):
        return {"parameter": {"H1": 20, "H2": 20}, "toleranzen": {"H1": {"oben": 0.1, "unten": -0.1}, **tol2},
                "features": [_rechteck_feature("f1", [0, 10], 40, "=H1"), _rechteck_feature("f2", [x2, 10], 10, "=H2")]}
    prot = {"knoten": [
        {"id": "f1", "masse": [_lage("D2@f1_skizze", "features[0].skizze.elemente[0].rechteck.hoehe", "=H1", 20,
                                     art="groesse", bezug=None)]},
        {"id": "f2", "masse": [_lage("D2@f2_skizze", "features[1].skizze.elemente[0].rechteck.hoehe", "=H2", 20,
                                     art="groesse", bezug=None)]}]}
    def namen(s):   # ohne die Gesamtmaße der Hülle (das Teilprotokoll hat nur die Höhen)
        return {m.name for m in massplan_fraesteil(s, prot) if not m.hilfsmass}

    getrennt = namen(spec(100, {}))
    assert getrennt == {"D2@f1_skizze", "D2@f2_skizze"}
    anliegend = namen(spec(25, {}))
    assert anliegend == {"D2@f1_skizze"}
    konflikt = namen(spec(25, {"H2": {"oben": 0.01, "unten": 0}}))
    assert konflikt == {"D2@f1_skizze", "D2@f2_skizze"}
    assert not [x for x in massplan_meldungen(spec(25, {"H2": {"oben": 0.01, "unten": 0}}), prot)
                if x.startswith("TOLERANZ_OHNE_MASS")]


def test_weglassen_wird_gemeldet():
    """Review 04.12. (6): Tiefe eines durchgehenden Schnitts und Doppelmaße entfallen nie still."""
    spec = {"parameter": {}, "features": [_rechteck_feature("f1", [0, 10], 40, 20),
                                         _rechteck_feature("f2", [25, 10], 10, 20),
                                         {"id": "s", "typ": "schnitt", "skizze": {
                                             "ebene": {"feature": "f1", "flaeche": "+z"},
                                             "elemente": [{"kreis": {"mitte": [0, 10], "durchmesser": 5}}]},
                                          "ende": {"typ": "blind", "tiefe": 10}}]}
    prot = {"knoten": [
        {"id": "f1", "masse": [_lage("D2@f1_skizze", "features[0].skizze.elemente[0].rechteck.hoehe", 20, 20,
                                     art="groesse", bezug=None)]},
        {"id": "f2", "masse": [_lage("D2@f2_skizze", "features[1].skizze.elemente[0].rechteck.hoehe", 20, 20,
                                     art="groesse", bezug=None)]},
        {"id": "s", "masse": [{"name": "D1@s", "pfad": "features[2].ende.tiefe", "art": "tiefe", "roh": 10,
                               "wert": 10}]}]}
    meld = massplan_meldungen(spec, prot)
    assert "MASS_ENTFAELLT: D2@f2_skizze (f2) – gleiche Strecke wie D2@f1_skizze" in meld, meld
    assert "MASS_ENTFAELLT: D1@s (s) – Tiefe eines durchgehenden Schnitts (geht durch)" in meld, meld


def test_ursprung_nur_auf_einer_achse_aussen():
    """Nur die Achse mit dem Ursprung außerhalb wird umgestellt; auf der anderen bleibt die Lage zum Ursprung."""
    from swki.zeichnung.quader import quadermodell
    from swki.zeichnung.ursprung import entscheide

    spec = {"parameter": {}, "features": [_rechteck_feature("f1", [-150, 0], 40, 20),
                                         _rechteck_feature("a", [-140, 5], 10, 4)]}
    m = quadermodell(spec)
    x = _lage("D3@a_skizze", "features[1].skizze.elemente[0].rechteck.mitte[0]", -140, 140)
    y = _lage("D4@a_skizze", "features[1].skizze.elemente[0].rechteck.mitte[1]", 5, 5)
    assert entscheide(spec, m, "a", x, "f1").art == "neu"
    assert entscheide(spec, m, "a", y, "f1").art == "behalten"


def test_mittig_und_umkehren_im_quadermodell():
    """Endbedingung mittig und `umkehren` (Schnitt gegen, Extrusion entlang der Normalen)."""
    from swki.zeichnung.quader import quadermodell

    spec = {"parameter": {}, "features": [
        _rechteck_feature("f1", [0, 0], 40, 20, ende={"typ": "mittig", "tiefe": 10}),
        _rechteck_feature("f2", [0, 0], 10, 10, ende={"typ": "blind", "tiefe": 3, "umkehren": True})]}
    m = quadermodell(spec)
    assert (m.quader["f1"].lo[2], m.quader["f1"].hi[2]) == (-5.0, 5.0)
    assert (m.quader["f2"].lo[2], m.quader["f2"].hi[2]) == (-3.0, 0.0)


def test_bohrung_auf_einer_taschenflaeche_lage_zur_teilflaeche():
    """Bohrung im Taschenboden eines Teils weit vom Ursprung: ihre Lage wird ein neues Maß zur nächsten Teilfläche
    (Mitte über die Kreiskante gesetzt), nicht zum Ursprung."""
    from swki.zeichnung.quader import quadermodell
    from swki.zeichnung.ursprung import entscheide

    spec = {"parameter": {}, "features": [
        _rechteck_feature("f1", [-150, 20], 40, 20),
        {"id": "t", "typ": "schnitt", "skizze": {"ebene": {"feature": "f1", "flaeche": "+z"},
                                                "elemente": [{"rechteck": {"mitte": [-150, 20], "breite": 20,
                                                                           "hoehe": 10}}]},
         "ende": {"typ": "blind", "tiefe": 4}},
        {"id": "b", "typ": "bohrung", "durchmesser": 3, "durch": True, "flaeche": {"feature": "t", "flaeche": "-z"},
         "positionen": [[-155, 20]]}]}
    m = quadermodell(spec)
    e = entscheide(spec, m, "b", _lage("D1@b_positionen", "features[2].positionen[0][0]", -155, 155), "f1")
    assert e.art == "neu" and e.bis == pytest.approx(-155.0) and e.von == pytest.approx(-170.0)


def test_kein_ungeprueft_wenn_der_ursprung_in_den_bekannten_aufsaetzen_liegt():
    """Review 04.12. (8): unbekannter Aufsatz, Ursprung aber in der Hülle der bekannten – keine Meldung."""
    spec = {"parameter": {}, "features": [
        _rechteck_feature("f1", [0, 0], 40, 20),
        {"id": "a", "typ": "extrusion", "skizze": {"ebene": {"nahe": [0, 0, 10]}, "elemente": [
            {"rechteck": {"mitte": [5, 5], "breite": 4, "hoehe": 4}}]}, "ende": {"typ": "blind", "tiefe": 3}}]}
    prot = {"knoten": [{"id": "a", "masse": [
        _lage("D3@a_skizze", "features[1].skizze.elemente[0].rechteck.mitte[0]", 5, 5)]}]}
    spec["features"][0]["ende"] = {"typ": "mittig", "tiefe": 10}
    assert not [x for x in massplan_meldungen(spec, prot) if x.startswith("MASSBEZUG_UNGEPRUEFT")]


def test_ungeprueft_versatz_sagt_entfaellt():
    """Review 04.12. (9): ein ungeprüfter Ebenenversatz fällt (wie bisher) weg – die Meldung sagt das."""
    spec = {"parameter": {}, "features": [
        _rechteck_feature("f1", [-150, 20], 40, 20),
        {"id": "a", "typ": "extrusion", "skizze": {"ebene": {"nahe": [-150, 20, 10]}, "elemente": [
            {"rechteck": {"mitte": [-150, 20], "breite": 4, "hoehe": 4}}]}, "ende": {"typ": "blind", "tiefe": 3}},
        _rechteck_feature("c", [-150, 20], 4, 4, ebene={"versatz": {"ebene": "vorne", "abstand": 30}})]}
    prot = {"knoten": [{"id": "c", "masse": [{"name": "D1@Ebene9", "pfad": "features[2].skizze.ebene.versatz.abstand",
                                              "art": "versatz", "roh": 30, "wert": 30}]}]}
    meld = [x for x in massplan_meldungen(spec, prot) if x.startswith("MASSBEZUG_UNGEPRUEFT")]
    assert meld and all("Ebenenversatz entfällt wie bisher" in x for x in meld), meld


def test_ueberstehender_aufsatz_nicht_buendig_mit_sich_selbst():
    """Review-Nachfrage 04.12.: ein Aufsatz, der über f1 hinausragt, bildet selbst die Hüllfläche – sie ist kein Bezug
    für seine eigene Lage (sonst „bündig mit der Bezugsfläche“ und die Lage entfiel still)."""
    from swki.zeichnung.quader import quadermodell
    from swki.zeichnung.ursprung import entscheide

    spec = {"parameter": {}, "features": [_rechteck_feature("f1", [-150, 20], 40, 20),
                                         _rechteck_feature("a", [-172.5, 40], 15, 10)]}
    lage = _lage("D3@a_skizze", "features[1].skizze.elemente[0].rechteck.mitte[0]", -172.5, 172.5)
    e = entscheide(spec, quadermodell(spec), "a", lage, "f1")
    assert e.art == "neu" and e.von == pytest.approx(-130.0) and e.bis == pytest.approx(-165.0), e


def test_ursprung_im_teil_ganzer_plan_wie_vor_aufgabe_a():
    """Review 04.12.: der ganze Maßplan der Teile mit Ursprung im Teil bleibt, wie er vor Aufgabe A war (Stand 4c8952c,
    `daten/plan_vor_aufgabe_a.json`) – einzige gewollte Änderung: die Kernloch-Zeile (Punkt 3) an der M6 der
    Spannplatte (Bohrtiefe 12 ≠ Gewindetiefe 10)."""
    soll = json.loads((DATEN / "plan_vor_aufgabe_a.json").read_text(encoding="utf-8"))
    faelle = {"spannplatte": _spannplatte(),
              "buchse": (_lade_ref("buchse/buchse.yaml"),
                         json.loads((DATEN / "buchse.protokoll.json").read_text(encoding="utf-8")))}
    for name, (spec, protokoll) in faelle.items():
        ist = sorted([m.id, m.quelle, m.art, m.wert, m.name, None if m.toleranz is None else str(m.toleranz), m.text]
                     for m in massplan(spec, protokoll))
        erwartet = [[*z[:6], "5 × M6 – 10 tief\nKernloch 12 tief\nSenkung Ø6 × 90°"]
                    if z[6] == "5 × M6 – 10 tief\nSenkung Ø6 × 90°" else z for z in soll[name]]
        assert ist == sorted(erwartet), name


# --- Funktionsmaß direkt (Zeichnungsprüfer lauf-6 Kamerahalter, 05.12.2026) --------------------------------------------

def _versatz_schenkel_b():
    return {"name": "D1@Ebene3", "pfad": "features[3].skizze.ebene.versatz.abstand",
            "art": "versatz", "roh": "=XB", "wert": 120}


def test_neues_lagemass_misst_zur_funktionsflaeche():
    """Kamerahalter: die Montagefläche der Kamera (Schenkel B +x) steht in `masse_pruefen` (vom Ursprung); das neue
    Lagemaß misst von der Anlagekante direkt zu ihr (2,50) statt zur Skizzenebene (7,50). Im Winkel: f3 +x statt
    der Skizzenebene X −120 → 13 ab der Anlagekante X −125."""
    from swki.zeichnung.quader import quadermodell
    from swki.zeichnung.ursprung import entscheide

    spec = _lade_ref("zeichnung/ursprung_z.yaml")
    mp = spec["pruefung"]["masse_pruefen"]
    mp[1] = {"was": "Montagefläche", "von": {"punkt": [0, 0, 0]}, "zu": {"feature": "f3", "flaeche": "+x"},
             "soll": "=-XB-TB"}
    e = entscheide(spec, quadermodell(spec), "f3", _versatz_schenkel_b(), "f1")
    assert (e.art, e.achse, e.von, e.bis) == ("neu", 0, -125.0, -112.0)


def test_funktionsflaeche_nicht_aus_dem_eigenen_dickenmass():
    """Eine Dicke (beide Enden am selben Feature) macht keine Fläche zur Funktionsfläche: ohne andere Angabe bleibt
    das Maß an der Skizzenebene."""
    from swki.zeichnung.quader import quadermodell
    from swki.zeichnung.ursprung import entscheide

    spec = _lade_ref("zeichnung/ursprung_z.yaml")
    spec["pruefung"]["masse_pruefen"] = [spec["pruefung"]["masse_pruefen"][2]]   # nur Schenkel B Dicke
    e = entscheide(spec, quadermodell(spec), "f3", _versatz_schenkel_b(), "f1")
    assert (e.von, e.bis) == (-125.0, -120.0)


def test_funktionsflaeche_aus_einem_bezug():
    """Ist eine Fläche des Features Anker eines `bezug`, ist sie Funktionsfläche (hier f3 +x als Bezug der M3)."""
    from swki.zeichnung.quader import quadermodell
    from swki.zeichnung.ursprung import entscheide

    spec = _lade_ref("zeichnung/ursprung_z.yaml")
    spec["pruefung"]["masse_pruefen"] = []
    spec["features"][5]["bezug"]["u"] = {"flaeche": {"feature": "f3", "flaeche": "+x"}}
    e = entscheide(spec, quadermodell(spec), "f3", _versatz_schenkel_b(), "f1")
    assert (e.von, e.bis) == (-125.0, -112.0)
