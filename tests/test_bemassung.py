import pytest

from swki.bemassung import (Auftrag, Kennpunkt, bezug_der_position, bezug_von, ist_punktbezug, ist_rand_oder_flaeche,
                            massplan, paare_mitte, rechteck_kennkoordinate)

TOL = 1e-3
LOCH = "kreis 8"


def punkt(u, v, bezug_u="ursprung", bezug_v="ursprung", gruppe=LOCH):
    return Kennpunkt(uv=(u, v), bezug={0: bezug_u, 1: bezug_v}, gruppe=gruppe)


def plan(punkte, lagen=None):
    lagen = lagen or {}
    return massplan(punkte, lambda p, a: lagen[(p, a)], TOL)


def gleich(ist, soll):
    """Aufträge als Liste vergleichen, Reihenfolge egal."""
    assert len(ist) == len(soll), ist
    for a in soll:
        assert a in ist, f"{a} fehlt in {ist}"


def test_bezug_von_vorgabe_ursprung():
    assert bezug_von({}) == {0: "ursprung", 1: "ursprung"}
    assert bezug_von({"bezug": {"u": "-rand"}}) == {0: "-rand", 1: "ursprung"}
    assert bezug_von({"bezug": {"v": {"flaeche": "+x"}}}) == {0: "ursprung", 1: {"flaeche": "+x"}}


def test_mitte_zwei_bohrungen_rand_und_symmetrie():
    punkte = [punkt(-70, 20, "-rand", "mitte"), punkt(-70, -20, "-rand", "mitte")]
    ist = plan(punkte, {(0, 0): -80.0})
    gleich(ist, [
        Auftrag("symmetrie", 0, 1, partner=1),
        Auftrag("paarabstand", 0, 1, partner=1, wert=40),
        Auftrag("bezug", 0, 0, bezug="-rand", wert=10),
    ])


def test_mitte_2x2_ohne_ueberbestimmung():
    punkte = [punkt(30, 20, "mitte", "mitte"), punkt(-30, 20, "mitte", "mitte"),
              punkt(30, -20, "mitte", "mitte"), punkt(-30, -20, "mitte", "mitte")]
    ist = plan(punkte)
    assert len(ist) == 5
    assert [a for a in ist if a.art == "symmetrie"].__len__() == 3
    assert sorted((a.punkt, a.partner) for a in ist if a.art == "symmetrie") == [(0, 1), (0, 2), (1, 3)]
    assert Auftrag("paarabstand", 0, 0, partner=1, wert=60) in ist
    assert Auftrag("paarabstand", 0, 1, partner=2, wert=40) in ist
    assert not [a for a in ist if a.art in ("ursprung", "ausrichtung", "deckung", "bezug")]


def test_mitte_drei_punkte_paar_und_mittelpunkt():
    punkte = [punkt(-20, 5, "mitte"), punkt(0, 5, "mitte"), punkt(20, 5, "mitte")]
    ist = plan(punkte)
    gleich(ist, [
        Auftrag("symmetrie", 0, 0, partner=2),
        Auftrag("paarabstand", 0, 0, partner=2, wert=40),
        Auftrag("ausrichtung", 1, 0),
        Auftrag("ursprung", 0, 1, wert=5),
        Auftrag("ursprung", 1, 1, wert=5),
    ])


def test_mitte_alle_auf_null_nur_ausrichtung():
    punkte = [punkt(-10, 0, "mitte", "mitte"), punkt(10, 0, "mitte", "mitte")]
    ist = plan(punkte)
    gleich(ist, [
        Auftrag("symmetrie", 0, 0, partner=1),
        Auftrag("paarabstand", 0, 0, partner=1, wert=20),
        Auftrag("ausrichtung", 0, 1),
    ])


def test_paare_nur_in_gleicher_gruppe():
    punkte = [punkt(-30, 0, "mitte", gruppe="kreis 8"), punkt(30, 0, "mitte", gruppe="kreis 10")]
    assert paare_mitte(punkte, 0, TOL) == []
    ist = plan(punkte)
    assert not [a for a in ist if a.art in ("symmetrie", "paarabstand")]
    gleich(ist, [Auftrag("ursprung", 0, 0, wert=30), Auftrag("ursprung", 1, 0, wert=30),
                 Auftrag("ausrichtung", 0, 1), Auftrag("ausrichtung", 1, 1)])


def test_paare_mitte_bedingungen():
    # andere Achse verschieden, Koordinate nicht entgegengesetzt gleich, Bezug nicht mitte: kein Paar
    assert paare_mitte([punkt(-10, 1, "mitte"), punkt(10, 2, "mitte")], 0, TOL) == []
    assert paare_mitte([punkt(-10, 1, "mitte"), punkt(12, 1, "mitte")], 0, TOL) == []
    assert paare_mitte([punkt(-10, 1, "mitte"), punkt(10, 1, "ursprung")], 0, TOL) == []
    assert paare_mitte([punkt(-10, 1, "mitte"), punkt(10, 1, "mitte")], 0, TOL) == [(0, 1)]
    # Toleranz
    assert paare_mitte([punkt(-10, 1, "mitte"), punkt(10.0005, 1.0005, "mitte")], 0, TOL) == [(0, 1)]


def test_paare_mitte_nur_mit_beiden_achsen():
    # Ein Kennpunkt nur einer Achse (Rechteckmitte in u, Seite in v) bildet kein Paar (Review Task 3)
    halb = Kennpunkt(uv=(-10, 1), achsen=(0,), bezug={0: "mitte", 1: "ursprung"}, gruppe=LOCH)
    assert paare_mitte([halb, punkt(10, 1, "mitte")], 0, TOL) == []
    assert paare_mitte([punkt(10, 1, "mitte"), halb], 0, TOL) == []


def test_ursprung_beide_null_ist_deckung():
    ist = plan([punkt(0, 0)])
    assert ist == [Auftrag("deckung", 0, 0)]
    # mit Rand auf einer Achse keine Deckung
    ist = plan([punkt(0, 0, "-rand")], {(0, 0): -50.0})
    gleich(ist, [Auftrag("bezug", 0, 0, bezug="-rand", wert=50), Auftrag("ausrichtung", 0, 1)])


def test_ursprung_lage_und_ausrichtung():
    ist = plan([punkt(12, 0)])
    gleich(ist, [Auftrag("ursprung", 0, 0, wert=12), Auftrag("ausrichtung", 0, 1)])
    ist = plan([punkt(-12, 7)])
    gleich(ist, [Auftrag("ursprung", 0, 0, wert=12), Auftrag("ursprung", 0, 1, wert=7)])


def test_flaechenbezug_traegt_spec_wert():
    flaeche = {"flaeche": "+x"}
    ist = plan([punkt(5, 3, flaeche)], {(0, 0): 20.0})
    gleich(ist, [Auftrag("bezug", 0, 0, bezug=flaeche, wert=15), Auftrag("ursprung", 0, 1, wert=3)])


def test_kennpunkt_vorgaben():
    k = Kennpunkt(uv=(1.0, 2.0))
    assert k.achsen == (0, 1)
    assert k.bezug == {0: "ursprung", 1: "ursprung"}
    assert k.pfad == "" and k.roh == (None, None) and k.gruppe == ""
    # Vorgaben sind je Instanz eigen
    k.bezug[0] = "mitte"
    assert Kennpunkt(uv=(0.0, 0.0)).bezug[0] == "ursprung"


def test_nur_eine_achse():
    k = Kennpunkt(uv=(4.0, 9.0), achsen=(0,))
    assert plan([k]) == [Auftrag("ursprung", 0, 0, wert=4)]


@pytest.mark.parametrize("mitte, groesse, bezug, lage, soll", [
    (0, 100, "mitte", None, 0),
    (50, 100, "ursprung", None, 0),    # linke Seite auf 0
    (0, 100, "ursprung", None, 0),     # Mitte auf 0
    (-60, 20, "-rand", -80, -70),
    (-60, 20, "+rand", 80, -50),
    (-60, 20, "ursprung", None, -50),  # dem Ursprung nächste Seite
    (30, 20, {"flaeche": "+x"}, 80, 40),
    (30, 20, {"flaeche": "-x"}, -80, 20),
])
def test_rechteck_kennkoordinate(mitte, groesse, bezug, lage, soll):
    assert rechteck_kennkoordinate(mitte, groesse, bezug, lage) == pytest.approx(soll)


def test_rechteck_kennkoordinate_mitte_mit_versatz():
    assert rechteck_kennkoordinate(15, 40, "mitte", None) == pytest.approx(15)


# --- Bezug auf eine andere Bohrung (Lochbild-Maße, Nutzer 29.11.2026) -------------------------------------------------


def lochpunkt(u, v, bu="ursprung", bv="ursprung", partner=None):
    return Kennpunkt(uv=(u, v), bezug={0: bu, 1: bv}, gruppe="position", partner=dict(partner or {}))


def test_bezug_der_position_waehlt_den_eintrag_der_liste():
    bezug = {"u": "-rand", "v": ["-rand", {"bohrung": 1}]}
    assert bezug_der_position(bezug, 0) == {"u": "-rand", "v": "-rand"}
    assert bezug_der_position(bezug, 1) == {"u": "-rand", "v": {"bohrung": 1}}
    assert bezug_der_position(None, 3) == {}
    assert ist_punktbezug({"bohrung": 2}) and not ist_punktbezug({"flaeche": {"nahe": [0, 0, 0]}})
    assert not ist_punktbezug("-rand") and ist_rand_oder_flaeche({"flaeche": "+x"})
    assert not ist_rand_oder_flaeche({"bohrung": 1}) and ist_rand_oder_flaeche("+rand")


def test_saeule_stiftabstand_zur_ersten_bohrung():
    """Kamerasäule: Bohrung 2 in v zu Bohrung 1 (Abstand 15), Bohrung 1 zum Rand."""
    punkte = [lochpunkt(268.8, -110, "-rand", "-rand"),
              lochpunkt(268.8, -95, "-rand", {"bohrung": 1}, partner={1: 0})]
    ist = plan(punkte, {(0, 0): 256.8, (0, 1): -115.0, (1, 0): 256.8})
    gleich(ist, [Auftrag("bezug", 0, 0, bezug="-rand", wert=12), Auftrag("bezug", 0, 1, bezug="-rand", wert=5),
                 Auftrag("bezug", 1, 0, bezug="-rand", wert=12), Auftrag("punktabstand", 1, 1, partner=0, wert=15)])


def test_halter_lochbild_kette_und_ausrichtung():
    """Kamerahalter: 1 → 2 in u (21), 2 → 3 in u (10,5), 3 zum Rand; v: 1 zum Rand, 2 fluchtet mit 1, 3 → 1 (44,14).
    Gleiche Lage auf der Achse wird eine Ausrichtung zwischen den Punkten, kein Maß 0."""
    punkte = [lochpunkt(235.15, 26.72, {"bohrung": 2}, "-rand", partner={0: 1}),
              lochpunkt(214.15, 26.72, {"bohrung": 3}, {"bohrung": 1}, partner={0: 2, 1: 0}),
              lochpunkt(224.65, 70.86, "-rand", {"bohrung": 1}, partner={1: 0})]
    ist = plan(punkte, {(0, 1): 17.9, (2, 0): 208.3})
    gleich(ist, [Auftrag("punktabstand", 0, 0, partner=1, wert=pytest.approx(21)),
                 Auftrag("bezug", 0, 1, bezug="-rand", wert=pytest.approx(8.82)),
                 Auftrag("punktabstand", 1, 0, partner=2, wert=pytest.approx(10.5)),
                 Auftrag("ausrichtung", 1, 1, partner=0),
                 Auftrag("bezug", 2, 0, bezug="-rand", wert=pytest.approx(16.35)),
                 Auftrag("punktabstand", 2, 1, partner=0, wert=pytest.approx(44.14))])


def test_punktbezug_nimmt_nicht_an_mitte_paaren_teil():
    """Ein Punkt mit Bohrungsbezug wird nie Partner einer Symmetrie (die legte ihn ganz fest, sein Maß wäre zu viel)."""
    punkte = [lochpunkt(-20, 10, "mitte", "mitte"), lochpunkt(20, 10, "mitte", {"bohrung": 1}, partner={1: 0})]
    ist = plan(punkte)
    assert not [a for a in ist if a.art == "symmetrie"]
    assert Auftrag("ausrichtung", 1, 1, partner=0) in ist


def test_zwei_ausrichtungen_zu_punkten_sind_keine_deckung():
    punkte = [lochpunkt(0, 0), lochpunkt(0, 0, {"bohrung": 1}, {"bohrung": 1}, partner={0: 0, 1: 0})]
    ist = plan(punkte)
    assert Auftrag("ausrichtung", 1, 0, partner=0) in ist and Auftrag("ausrichtung", 1, 1, partner=0) in ist
    assert Auftrag("deckung", 0, 0) in ist and len(ist) == 3
