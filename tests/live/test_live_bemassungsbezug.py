"""Live: Bemaßungsbezug – Maße zu Rand und Mitte statt Gleichungen, Handänderung an Maßen (Spec Bemaßungsbezug §3,
§8, §10.5) und die Rechteckfälle mit Eckradius, Kreis in der Tasche und Gleichungen bei mitte (SolidWorks muss laufen)."""

import json
import math
import shutil

import pythoncom
import pytest
import yaml

from swki.auftrag import lauf_ordner
from swki.cli import main
from swki.compiler import sw
from swki.compiler.topologie import flaechen
from swki.konfig import lade_rechner
from swki.pruefung.messen import gleichungen_anzahl, oeffne, skizzenstatus
from swki.verbindung import verbinde

from .bauhilfe import gebautes_teil, volumen_mm3

pytestmark = pytest.mark.sw
AUFTRAG = "SWKI-LIVE-BEZUG"
SW_IN_DIESER_KONFIGURATION = 1  # swSetValueInConfiguration_e.swSetValue_InThisConfiguration
BREITE = "features[0].skizze.elemente[0].rechteck.breite"
RANDMASS = "features[1].positionen[0][0]"
PAARABSTAND = "features[1].positionen[0][1]"
PLATTE = {
    "art": "teil", "name": "Platte", "material": "1.0038", "eigenschaften": {"Benennung": "Testplatte Bezug"},
    "parameter": {"L": 160, "B": 100, "H": 12, "RA": 10, "ZG": 20},
    "features": [
        {"id": "f1", "typ": "extrusion",
         "skizze": {"ebene": "oben", "elemente": [
             {"rechteck": {"mitte": [0, 0], "breite": "=L", "hoehe": "=B", "bezug": {"u": "mitte", "v": "mitte"}}}]},
         "ende": {"typ": "blind", "tiefe": "=H"}},
        {"id": "f2", "typ": "normbohrung", "art": "gewinde", "groesse": "M6", "flaeche": {"feature": "f1", "flaeche": "+y"},
         "positionen": [["=-L/2+RA", "=ZG"], ["=-L/2+RA", "=-ZG"]], "bezug": {"u": "-rand", "v": "mitte"}, "tiefe": 10,
         "gewindetiefe": 8},
    ],
    "pruefung": {
        "huellquader": ["=L", "=H", "=B"],
        "masse_pruefen": [{"was": "Abstand Gewinde", "von": {"feature": "f2", "instanz": 1, "achse": True},
                           "zu": {"feature": "f2", "instanz": 2, "achse": True}, "soll": "=2*ZG"}],
    },
}
KLOTZ = {
    "id": "f1", "typ": "extrusion",
    "skizze": {"ebene": "oben", "elemente": [{"rechteck": {"mitte": [0, 0], "breite": 100, "hoehe": 60}}]},
    "ende": {"typ": "blind", "tiefe": 20},
}
VOLL = 100 * 60 * 20
DECKFLAECHE = {"feature": "f1", "flaeche": "+y"}


def _lauf(capsys, *argv):
    code = main(list(argv))
    return code, json.loads(capsys.readouterr().out)


@pytest.fixture
def spec_pfad(tmp_path):
    ordner = tmp_path / AUFTRAG
    ordner.mkdir()
    pfad = ordner / "platte.yaml"
    pfad.write_text(yaml.safe_dump(PLATTE, allow_unicode=True), encoding="utf-8")
    yield pfad
    shutil.rmtree(lade_rechner().arbeitsordner / AUFTRAG, ignore_errors=True)


def _gebaut(capsys, spec_pfad):
    """Freigeben und bauen (Lauf 1); liefert den Pfad der Teiledatei und das Maßprotokoll (Pfad → Maß) des Laufs."""
    assert _lauf(capsys, "freigeben", str(spec_pfad))[0] == 0
    code, bau = _lauf(capsys, "bauen", str(spec_pfad))
    assert code == 0, bau
    protokoll = json.loads((spec_pfad.parent / "protokolle" / "platte.lauf-1.protokoll.json").read_text(encoding="utf-8"))
    masse = {m["pfad"]: m for k in protokoll["knoten"] for m in k.get("masse") or []}
    return lauf_ordner(lade_rechner(), AUFTRAG, 1) / f"{AUFTRAG}_Platte.sldprt", masse


def feature_masse(feature) -> list[float]:
    """Werte (mm) der Maße eines Features bzw. einer Skizze (IFeature.GetFirstDisplayDimension, wie Spike S9a)."""
    werte, dd = [], feature.GetFirstDisplayDimension
    while dd is not None:
        werte.append(round(dd.GetDimension2(0).SystemValue * 1000, 6))
        dd = feature.GetNextDisplayDimension(dd)
    return werte


def _unterfeature(feature, name: str):
    """Unterfeature nach Namen (die Positionsskizze f2_positionen trägt nach dem Bau die Symmetrielinie, ist also nicht
    mehr die Unterskizze ohne Segmente, die skizze.positionsskizze sucht)."""
    unter = feature.GetFirstSubFeature
    while unter is not None and unter.Name != name:
        unter = unter.GetNextSubFeature
    assert unter is not None, name
    return unter


def _achsen_x(feature) -> list[float]:
    return sorted({round(z.punkt[0], 4) for z in flaechen(feature) if z.art == "zylinder"})


def _aendere_mass(pfad, name: str, wert_mm: float) -> list[float]:
    """Wie ein Anwender: Teil öffnen, Maß ändern (IDimension.SetSystemValue3, Spike S17 Fall 5), neu aufbauen,
    speichern, schließen. Liefert die x-Lagen der Bohrungsachsen von f2 nach dem Neuaufbau."""
    app = verbinde(lade_rechner().sw_jahr)
    model = oeffne(app, pfad)
    try:
        model.Parameter(name).SetSystemValue3(wert_mm / 1000, SW_IN_DIESER_KONFIGURATION, None)
        sw.rebuild(model)
        assert set(skizzenstatus(model).values()) == {sw.SW_FULLY_CONSTRAINED}
        achsen = _achsen_x(model.FeatureByName("f2"))
        sw.speichere(model, pfad)
    finally:
        sw.schliesse(app, model)
    return achsen


def test_platte_mit_bezuegen_ohne_gleichungen(capsys, spec_pfad):
    datei, masse = _gebaut(capsys, spec_pfad)
    assert masse[RANDMASS]["bezug"] == "-rand" and masse[RANDMASS]["wert"] == pytest.approx(10)
    app = verbinde(lade_rechner().sw_jahr)
    model = oeffne(app, datei)
    try:
        assert gleichungen_anzahl(model) == 0
        status = skizzenstatus(model)
        assert status and set(status.values()) == {sw.SW_FULLY_CONSTRAINED}, status
        f2 = model.FeatureByName("f2")
        werte = feature_masse(_unterfeature(f2, "f2_positionen"))
        assert 10 in werte and 40 in werte, werte  # 10 mm zum linken Rand, 40 mm zwischen den Gewinden
        assert _achsen_x(f2) == [-70.0]
    finally:
        sw.schliesse(app, model)
    code, bericht = _lauf(capsys, "pruefen", str(spec_pfad))
    assert code == 0 and bericht["maengel"] == [], bericht["maengel"]


def test_handaenderung_erhaelt_randabstand(capsys, spec_pfad):
    datei, masse = _gebaut(capsys, spec_pfad)
    # Platte 160 → 150, symmetrisch: linker Rand bei −75, die Gewinde bleiben 10 mm davon
    assert _aendere_mass(datei, masse[BREITE]["name"], 150) == [pytest.approx(-65, abs=0.01)]
    code, daten = _lauf(capsys, "aenderungen", str(spec_pfad))
    assert code == 0, daten
    [eintrag] = daten["geaendert"]
    assert eintrag["vorschlaege"] == [{"parameter": "L", "neu": pytest.approx(150)}]
    assert [d for d in eintrag["masse"] if d["art"] == "lage"] == []


def test_handaenderung_randmass_ergibt_delta(capsys, spec_pfad):
    datei, masse = _gebaut(capsys, spec_pfad)
    assert masse[PAARABSTAND]["art"] == "paarabstand" and masse[PAARABSTAND]["wert"] == pytest.approx(40)
    assert _aendere_mass(datei, masse[RANDMASS]["name"], 12) == [pytest.approx(-68, abs=0.01)]
    code, daten = _lauf(capsys, "aenderungen", str(spec_pfad))
    assert code == 0, daten
    [eintrag] = daten["geaendert"]
    # Randmaß 10 → 12 vom linken Rand weg: die Spec-Koordinate u wird um 2 größer (−70 → −68, Ruling 11)
    assert eintrag["vorschlaege"] == [{"pfad": RANDMASS, "bezug": "-rand", "delta": pytest.approx(2), "vorzeichen": 1,
                                       "koordinate_delta": pytest.approx(2)}]


def test_flaechenbezug_zur_absatzwand():
    """{flaeche} live (Ruling 2, 12): Gewinde auf der Deckfläche der Platte, 15 mm vor der linken Wand eines Absatzes
    (Seitenfläche eines anderen Features, ihre untere Kante liegt in der Skizzenfläche). Rückt der Absatz von Hand nach
    rechts, rückt das Gewinde mit."""
    absatz = {"id": "f2", "typ": "extrusion", "skizze": {"ebene": DECKFLAECHE, "elemente": [
        {"rechteck": {"mitte": [20, 0], "breite": 30, "hoehe": 40}}]}, "ende": {"typ": "blind", "tiefe": 10}}
    gewinde = {"id": "f3", "typ": "normbohrung", "art": "gewinde", "groesse": "M6", "flaeche": DECKFLAECHE,
               "positionen": [[-10, 0]], "bezug": {"u": {"flaeche": {"feature": "f2", "flaeche": "-x"}}}, "tiefe": 10,
               "gewindetiefe": 8}
    with gebautes_teil({"art": "teil", "name": "T", "features": [KLOTZ, absatz, gewinde]}) as (ctx, fehler, protokoll):
        assert fehler is None, fehler
        assert set(skizzenstatus(ctx.model).values()) == {sw.SW_FULLY_CONSTRAINED}
        f3 = ctx.ergebnis("f3").features[0]
        assert 15 in feature_masse(_unterfeature(f3, "f3_positionen"))
        [mass] = [m for k in protokoll.knoten for m in k.masse or [] if m["pfad"] == "features[2].positionen[0][0]"]
        assert (mass["bezug"], mass["wert"], mass["vorzeichen"]) == (gewinde["bezug"]["u"], pytest.approx(15), -1)
        assert _achsen_x(f3) == [pytest.approx(-10, abs=0.01)]
        # Absatzwand 5 → 10 mm vom Ursprung (Mittelpunkt der linken Seite, Fall b): das Gewinde bleibt 15 mm davor
        wand = _mass_name(protokoll, "features[1].skizze.elemente[0].rechteck.mitte[0]")
        ctx.model.Parameter(wand).SetSystemValue3(0.010, SW_IN_DIESER_KONFIGURATION, None)
        sw.rebuild(ctx.model)
        assert set(skizzenstatus(ctx.model).values()) == {sw.SW_FULLY_CONSTRAINED}
        assert _achsen_x(f3) == [pytest.approx(-5, abs=0.01)]


def test_nahe_anker_genau_auf_einer_bohrung():
    """Anker {nahe} genau auf Position 1 mit Randbezug: In der offenen Positionsskizze ist die Bohrung zurückgerollt, die Fläche
    wird wiedergefunden (Task 10a), das Randmaß geht zur Plattenkante."""
    gewinde = {"id": "f2", "typ": "normbohrung", "art": "gewinde", "groesse": "M6", "flaeche": {"nahe": [-40, 20, -20]},
               "positionen": [[-40, 20], [-40, -20]], "bezug": {"u": "-rand", "v": "mitte"}, "tiefe": 10, "gewindetiefe": 8}
    with gebautes_teil({"art": "teil", "name": "T", "features": [KLOTZ, gewinde]}) as (ctx, fehler, protokoll):
        assert fehler is None, fehler
        assert set(skizzenstatus(ctx.model).values()) == {sw.SW_FULLY_CONSTRAINED}
        [mass] = [m for k in protokoll.knoten for m in k.masse or [] if m["pfad"] == "features[1].positionen[0][0]"]
        assert (mass["bezug"], mass["wert"]) == ("-rand", pytest.approx(10))
        assert _achsen_x(ctx.ergebnis("f2").features[0]) == [pytest.approx(-40, abs=0.01)]


def _mass_name(protokoll, pfad: str) -> str:
    [name] = [m["name"] for k in protokoll.knoten for m in k.masse or [] if m["pfad"] == pfad]
    return name


@pytest.mark.parametrize(("mitte", "bezug", "box", "box_breiter"), [
    # Fall c: um den Ursprung, zwei Seitenmitten
    ([0, 0], {"u": "mitte", "v": "mitte"}, [-50, 0, -30, 50, 10, 30], [-60, 0, -30, 60, 10, 30]),
    # Fall b: Mitte (0, −20), Höhe 60 (v −50 … 10), v über die dem Ursprung nächste Seite (v = 10) und ihren
    # Mittelpunkt; oben: Z = −v
    ([0, -20], None, [-50, 0, -10, 50, 10, 50], [-60, 0, -10, 60, 10, 50]),
])
def test_rechteck_mit_eckradius_und_seitenmittelpunkt(mitte, bezug, box, box_breiter):
    """Fälle b und c mit Radius: Seitenmittelpunkt (sgATMIDDLE), danach die Eckverrundungen über die Linienpaare
    (Ruling 10); Lage wie in der Spec, Breite per Maß änderbar und symmetrisch zu u = 0."""
    r = {"mitte": mitte, "breite": "=L", "hoehe": 60, "radius": 8} | ({"bezug": bezug} if bezug else {})
    spec = {"art": "teil", "name": "T", "parameter": {"L": 100}, "features": [{
        "id": "f1", "typ": "extrusion", "skizze": {"ebene": "oben", "elemente": [{"rechteck": r}]},
        "ende": {"typ": "blind", "tiefe": 10}}]}
    with gebautes_teil(spec) as (ctx, fehler, protokoll):
        assert fehler is None
        assert set(skizzenstatus(ctx.model).values()) == {sw.SW_FULLY_CONSTRAINED}
        assert sw.teilebox_mm(ctx.model) == pytest.approx(box, abs=1e-6)
        assert volumen_mm3(ctx.model) == pytest.approx((6000 - (4 - math.pi) * 64) * 10, abs=1e-3)
        ctx.model.Parameter(_mass_name(protokoll, BREITE)).SetSystemValue3(0.12, SW_IN_DIESER_KONFIGURATION, None)
        sw.rebuild(ctx.model)
        assert set(skizzenstatus(ctx.model).values()) == {sw.SW_FULLY_CONSTRAINED}
        assert sw.teilebox_mm(ctx.model) == pytest.approx(box_breiter, abs=1e-6)
        assert volumen_mm3(ctx.model) == pytest.approx((7200 - (4 - math.pi) * 64) * 10, abs=1e-3)


def test_rechteck_mit_eckradius_versetzt_mit_mitte():
    """Fall d mit Radius: Tasche um (20, 10) über die Diagonale, danach die Eckverrundung."""
    tasche = {"id": "f2", "typ": "schnitt", "skizze": {"ebene": DECKFLAECHE, "elemente": [{"rechteck": {
        "mitte": [20, 10], "breite": 30, "hoehe": 20, "radius": 4, "bezug": {"u": "mitte", "v": "mitte"}}}]},
        "ende": {"typ": "blind", "tiefe": 5}}
    with gebautes_teil({"art": "teil", "name": "T", "features": [KLOTZ, tasche]}) as (ctx, fehler, _):
        assert fehler is None
        assert set(skizzenstatus(ctx.model).values()) == {sw.SW_FULLY_CONSTRAINED}
        assert volumen_mm3(ctx.model) == pytest.approx(VOLL - (600 - (4 - math.pi) * 16) * 5, abs=1e-3)
        boden = [f for f in flaechen(ctx.ergebnis("f2").features[0]) if f.art == "ebene" and f.normale[1] > 0.5]
        assert len(boden) == 1


def test_kreis_mittig_in_tasche_gleicher_mitte():
    """Kreis und Rechteck (Fall d) um dieselbe Mitte: der Mittelpunkt der Diagonale entsteht dort, wo schon der
    Kreismittelpunkt liegt (CreatePoint an belegter Stelle) – keine Überbestimmung. Der Schnitt lässt einen Zapfen stehen."""
    tasche = {"id": "f2", "typ": "schnitt", "skizze": {"ebene": DECKFLAECHE, "elemente": [
        {"rechteck": {"mitte": [20, 10], "breite": 30, "hoehe": 20, "bezug": {"u": "mitte", "v": "mitte"}}},
        {"kreis": {"mitte": [20, 10], "durchmesser": 8, "bezug": {"u": "mitte", "v": "mitte"}}}]},
        "ende": {"typ": "blind", "tiefe": 5}}
    with gebautes_teil({"art": "teil", "name": "T", "features": [KLOTZ, tasche]}) as (ctx, fehler, _):
        assert fehler is None
        assert set(skizzenstatus(ctx.model).values()) == {sw.SW_FULLY_CONSTRAINED}
        assert volumen_mm3(ctx.model) == pytest.approx(VOLL - (600 - 16 * math.pi) * 5, abs=1e-3)


def test_gleichung_des_paarabstands_mit_negativer_koordinate():
    """gleichungen: true, mitte-Paar, dessen erster Punkt auf der Achse negativ ist: der Paarabstand bekommt die
    Gleichung -(2 * -"ZG"); SolidWorks muss sie annehmen und ZG muss den Abstand treiben."""
    nb = {"id": "f2", "typ": "normbohrung", "art": "gewinde", "groesse": "M6", "flaeche": DECKFLAECHE,
          "positionen": [["=-L/2+RA", "=-ZG"], ["=-L/2+RA", "=ZG"]], "bezug": {"u": "-rand", "v": "mitte"}, "tiefe": 10,
          "gewindetiefe": 8}
    klotz = {**KLOTZ, "skizze": {"ebene": "oben", "elemente": [{"rechteck": {"mitte": [0, 0], "breite": "=L",
                                                                             "hoehe": 60}}]}}
    spec = {"art": "teil", "name": "T", "parameter": {"L": 100, "RA": 10, "ZG": 20}, "gleichungen": True,
            "features": [klotz, nb]}
    with gebautes_teil(spec) as (ctx, fehler, _):
        assert fehler is None, fehler  # Kontext.mass meldet eine abgelehnte Gleichung als GLEICHUNG_FEHLER
        g = ctx.model.GetEquationMgr
        texte = [g.Equation(i) for i in range(g.GetCount)]
        [paar] = [t for t in texte if "@f2_positionen" in t]  # Randmaß ohne Gleichung, nur der Paarabstand
        assert '2 * -"ZG"' in paar, texte
        f2 = ctx.ergebnis("f2").features[0]
        assert sorted({round(z.punkt[2], 4) for z in flaechen(f2) if z.art == "zylinder"}) == [-20.0, 20.0]
        dispid = g._oleobj_.GetIDsOfNames("Equation")
        g._oleobj_.Invoke(dispid, 0, pythoncom.DISPATCH_PROPERTYPUT, False, texte.index('"ZG" = 20'), '"ZG" = 25')
        g.EvaluateAll
        sw.rebuild(ctx.model)
        assert sorted({round(z.punkt[2], 4) for z in flaechen(f2) if z.art == "zylinder"}) == [-25.0, 25.0]


# --- Bohrungsbezug (Lochbild-Maße, Nutzer 29.11.2026) -----------------------------------------------------------------

LOCHBILD = {"SA": 15, "KX": 10, "T3": 21, "A1": -22, "A2": 44.14}
STIFTE = {"id": "f2", "typ": "normbohrung", "art": "stift", "groesse": "4", "flaeche": DECKFLAECHE,
          "positionen": [[-40, -20], [-40, "=-20+SA"]], "tiefe": 8, "bezug": {"u": "-rand", "v": ["-rand", {"bohrung": 1}]}}
KAMERA = {"id": "f3", "typ": "normbohrung", "art": "zylinderschraube", "groesse": "M3", "flaeche": DECKFLAECHE,
          "positionen": [["=KX+T3/2", "=A1"], ["=KX-T3/2", "=A1"], ["=KX", "=A1+A2"]], "durch": True,
          "bezug": {"u": [{"bohrung": 2}, {"bohrung": 3}, "-rand"], "v": ["-rand", {"bohrung": 1}, {"bohrung": 1}]}}
LOECHER = {"id": "f4", "typ": "bohrung", "flaeche": DECKFLAECHE, "durchmesser": 5, "tiefe": 6,
           "positionen": [[35, 15], [35, 25]], "bezug": {"u": "+rand", "v": ["+rand", {"bohrung": 1}]}}


def _achsen_uv(feature) -> list[tuple[float, float]]:
    """Achsen der Zylinder als (u, v) auf der Deckfläche (u = X, v = −Z), gerundet."""
    return sorted({(round(z.punkt[0], 3), round(-z.punkt[2], 3)) for z in flaechen(feature) if z.art == "zylinder"})


def test_bohrungsbezug_lochbild_voll_bestimmt():
    """Stiftpaar (Säule), Dreieck der Kamera (Halter, Vorwärtsverweis 1 → 2, Kette 2 → 3, Ausrichtung 2 ↔ 1) und eine
    einfache Bohrung (Kreisskizze): voll bestimmt, die Lochbild-Maße stehen als Maß zwischen den Punkten im
    Maßprotokoll (roh = Unterschied der Koordinaten), die Bohrungen liegen, wo die Spec sie hat."""
    spec = {"art": "teil", "name": "T", "parameter": LOCHBILD, "features": [KLOTZ, STIFTE, KAMERA, LOECHER]}
    with gebautes_teil(spec) as (ctx, fehler, protokoll):
        assert fehler is None, fehler
        assert set(skizzenstatus(ctx.model).values()) == {sw.SW_FULLY_CONSTRAINED}
        lagen = {m["pfad"]: m for k in protokoll.knoten if k.id in ("f2", "f3", "f4") for m in k.masse or ()
                 if m["art"] == "lage"}
        bezug = {p: (m["roh"], round(m["wert"], 6)) for p, m in lagen.items() if isinstance(m["bezug"], dict)}
        assert bezug == {"features[1].positionen[1][1]": ("=(-20+SA) - (-20)", 15.0),
                         "features[2].positionen[0][0]": ("=(KX+T3/2) - (KX-T3/2)", 21.0),
                         "features[2].positionen[1][0]": ("=(KX-T3/2) - (KX)", 10.5),
                         "features[2].positionen[2][1]": ("=(A1+A2) - (A1)", 44.14),
                         "features[3].positionen[1][1]": (25 - 15, 10.0)}, bezug
        assert "features[2].positionen[1][1]" not in lagen   # fluchtet mit Bohrung 1: Ausrichtung, kein Maß
        f2 = ctx.model.FeatureByName("f2")
        assert 15 in feature_masse(_unterfeature(f2, "f2_positionen"))
        f3 = ctx.model.FeatureByName("f3")
        werte = feature_masse(_unterfeature(f3, "f3_positionen"))
        assert {21, 10.5, 44.14} <= set(werte), werte
        assert _achsen_uv(f2) == [(-40, -20), (-40, -5)]
        assert _achsen_uv(f3) == [(-0.5, -22), (10, 22.14), (20.5, -22)]
        assert _achsen_uv(ctx.model.FeatureByName("f4")) == [(35, 15), (35, 25)]


def test_bohrungsbezug_mit_gleichung_treibt_den_abstand():
    """gleichungen: true – der Abstand zum Partner hängt allein am Ausdruck und bekommt eine Gleichung; SA ändern
    verschiebt nur Bohrung 2."""
    spec = {"art": "teil", "name": "T", "parameter": LOCHBILD, "gleichungen": True, "features": [KLOTZ, STIFTE]}
    with gebautes_teil(spec) as (ctx, fehler, _):
        assert fehler is None, fehler
        g = ctx.model.GetEquationMgr
        texte = [g.Equation(i) for i in range(g.GetCount)]
        [abstand] = [t for t in texte if "@f2_positionen" in t]
        assert '"SA"' in abstand, texte
        dispid = g._oleobj_.GetIDsOfNames("Equation")
        g._oleobj_.Invoke(dispid, 0, pythoncom.DISPATCH_PROPERTYPUT, False, texte.index('"SA" = 15'), '"SA" = 18')
        g.EvaluateAll
        sw.rebuild(ctx.model)
        assert _achsen_uv(ctx.model.FeatureByName("f2")) == [(-40, -20), (-40, -2)]
