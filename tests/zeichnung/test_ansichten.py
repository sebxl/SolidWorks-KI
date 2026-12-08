"""Zeichnungsableitung Z1.3 Stufe 1 (Plan 2026-11-17 Task 3): Ansichtswahl aus der Spec (R-Kap. 3)."""

from pathlib import Path

import yaml

from swki.zeichnung.ansichten import Ansicht, ist_drehteil, waehle_ansichten

REF = Path(__file__).parents[1] / "referenz"


def _lade(pfad: str) -> dict:
    return yaml.safe_load((REF / pfad).read_text(encoding="utf-8"))


def _welle(innen: float = 0) -> dict:
    return {"parameter": {}, "features": [{"id": "f1", "typ": "rotation", "skizze": {"ebene": "vorne", "elemente": [
        {"polygon": {"punkte": [[innen, 0], [10, 0], [10, 100], [innen, 100]]}},
        {"mittellinie": {"von": [0, -5], "bis": [0, 105]}}]}}]}


def _platte(*bohrungen) -> dict:
    platte = {"id": "f1", "typ": "extrusion", "skizze": {"ebene": "oben", "elemente": [
        {"rechteck": {"mitte": [0, 0], "breite": 100, "hoehe": 60}}]}, "ende": {"typ": "blind", "tiefe": 20}}
    return {"parameter": {}, "features": [platte, *bohrungen]}


def _bohrung(fid, flaeche, durch=True):
    return {"id": fid, "typ": "bohrung", "flaeche": {"feature": "f1", "flaeche": flaeche}, "positionen": [[0, 0]],
            "durchmesser": 6, **({"durch": True} if durch else {"tiefe": 8})}


def test_drehteil_erkannt():
    assert ist_drehteil(_lade("buchse/buchse.yaml")) and ist_drehteil(_welle())
    assert not ist_drehteil(_lade("stil/spannplatte.yaml"))
    assert ist_drehteil({**_platte(), "verfahren": "drehen"})


def test_buchse_hohl_vollschnitt_aus_stirnansicht():
    """Hohles Drehteil: Stirnansicht (Blick entlang der Achse) als Modellansicht, Hauptansicht = Längsschnitt A-A
    daraus (Live Z1.3: Skizzen in gedrehten Ansichten landen nicht in Blattkoordinaten)."""
    a = waehle_ansichten(_lade("buchse/buchse.yaml"))
    assert a == [Ansicht("seite", "*Oben"), Ansicht("haupt", None, schnitt=True)]


def test_hohle_welle_ohne_bohrungen_auch_aus_stirnansicht():
    assert waehle_ansichten(_welle(innen=4)) == [Ansicht("seite", "*Oben"), Ansicht("haupt", None, schnitt=True)]


def test_volle_welle_nur_hauptansicht_ohne_schnitt():
    assert waehle_ansichten(_welle()) == [Ansicht("haupt", "*Vorderseite", schnitt=False, winkel_grad=90)]




def test_spannplatte_drei_ansichten():
    """Nutzer 17.11.2026: meist 3–4 Ansichten; Frästeil-Grundsatz haupt + drauf + seite (Stufe 2, Task 4)."""
    a = waehle_ansichten(_lade("stil/spannplatte.yaml"))
    assert a[0] == Ansicht("haupt", "*Oben") and [x.rolle for x in a] == ["haupt", "drauf", "seite"]


def test_tasche_in_der_hauptflaeche_untere_ansicht_als_schnitt():
    """Nutzer 19.11.2026: Taschentiefe 12 in der unteren Ansicht ohne sichtbaren Bezug – „Ggf. solltest du die untere
    Seitenansicht zu einer Schnittansicht anpassen“. Blinde Tasche (typ schnitt) in der Hauptfläche → drauf als Schnitt
    durch sie; blinde Bohrungen nicht (Tiefe steht in der Bohrungsangabe)."""
    a = {x.rolle: x for x in waehle_ansichten(_lade("stil/spannplatte.yaml"))}
    assert a["drauf"].schnitt and a["drauf"].durch == ("t1",)
    assert not a["seite"].schnitt and a["haupt"].durch == ()
    b = {x.rolle: x for x in waehle_ansichten(_platte(_bohrung("b1", "+y", durch=False), _bohrung("b2", "+y")))}
    assert not b["drauf"].schnitt


def test_weitere_rollen():
    from swki.zeichnung.ansichten import weitere_rollen

    assert weitere_rollen(_lade("stil/spannplatte.yaml")) == ["seite_rechts", "unter"]
    assert weitere_rollen(_lade("buchse/buchse.yaml")) == []


def test_platte_bohrungen_unten():
    assert waehle_ansichten(_platte(_bohrung("b1", "-y"), _bohrung("b2", "-y")))[0].modellansicht == "*Unten"


def test_platte_ohne_innenkontur_kein_schnitt():
    assert not any(x.schnitt for x in waehle_ansichten(_platte(_bohrung("b1", "+y"))))


def test_platte_sackbohrung_von_der_seite_braucht_schnitt():
    a = waehle_ansichten(_platte(_bohrung("b1", "+y"), _bohrung("b2", "+y"), _bohrung("b3", "+x", durch=False)))
    assert a[0].modellansicht == "*Oben" and any(x.schnitt for x in a)


def _welle_quer(innen: float = 0) -> dict:
    """Welle mit Mittellinie entlang u (Achse X): Radius ist |v| (Review I2)."""
    return {"parameter": {}, "features": [{"id": "f1", "typ": "rotation", "skizze": {"ebene": "vorne", "elemente": [
        {"polygon": {"punkte": [[5, innen], [105, innen], [105, 10], [5, 10]]}},
        {"mittellinie": {"von": [0, 0], "bis": [110, 0]}}]}}]}


def test_welle_achse_u_voll_ohne_schnitt():
    assert waehle_ansichten(_welle_quer()) == [Ansicht("haupt", "*Vorderseite", schnitt=False, winkel_grad=0)]


def test_welle_achse_u_hohl_schnitt_aus_stirn():
    assert waehle_ansichten(_welle_quer(innen=4)) == [Ansicht("seite", "*Rechts"), Ansicht("haupt", None, schnitt=True)]


def test_drehen_ohne_rotation_wie_fraesteil_mit_hinweis():
    from swki.zeichnung.ansichten import hinweise

    spec = {"verfahren": "drehen", "parameter": {}, "features": [{"id": "f1", "typ": "extrusion", "skizze": {
        "ebene": "oben", "elemente": [{"kreis": {"mitte": [0, 0], "durchmesser": 8}}]}, "ende": {"typ": "blind", "tiefe": 20}}]}
    assert waehle_ansichten(spec)[0].rolle == "haupt"
    assert any("Rotation" in h for h in hinweise(spec))
    assert waehle_ansichten({"verfahren": "drehen", "features": []})  # kein IndexError


def test_platte_sackbohrung_von_gegenseite_braucht_schnitt():
    a = waehle_ansichten(_platte(_bohrung("b1", "+y"), _bohrung("b2", "+y"), _bohrung("b3", "+y"),
                                 _bohrung("b4", "-y", durch=False)))
    assert a[0].modellansicht == "*Oben" and any(x.schnitt for x in a)


def test_vorzug_hauptansicht_fuer_merkmale_der_hauptseite():
    from swki.zeichnung.ansichten import vorzugsansichten
    from swki.zeichnung.massplan import Mass

    spec = _lade("stil/spannplatte.yaml")
    plan = [Mass(n, "modell", "lage", 1.0, f, name=n) for n, f in
            (("D1@g1_positionen", "g1"), ("D1@st_positionen", "st"), ("D3@t1_skizze", "t1"), ("D1@f1_skizze", "f1"),
             ("D3@k1_skizze", "k1"))]
    v = vorzugsansichten(spec, plan)
    assert v == {"D1@g1_positionen": "haupt", "D1@st_positionen": "haupt", "D3@t1_skizze": "haupt",
                 "D1@f1_skizze": "haupt"}


def test_vorzug_muster_erbt_richtung_der_quelle():
    from swki.zeichnung.ansichten import vorzugsansichten
    from swki.zeichnung.massplan import Mass

    v = vorzugsansichten(_lade("stil/spannplatte.yaml"), [Mass("D3@m1", "modell", "abstand", 30.0, "m1", name="D3@m1")])
    assert v == {"D3@m1": "haupt"}


def test_vorzug_verrundung_erbt_richtung_des_kantenfeatures():
    """Review I4: r1 (Eckradien der Tasche t1) gehört wie t1 in die Hauptansicht."""
    from swki.zeichnung.ansichten import vorzugsansichten
    from swki.zeichnung.massplan import Mass

    v = vorzugsansichten(_lade("stil/spannplatte.yaml"), [Mass("D1@r1", "modell", "radius", 4.0, "r1", name="D1@r1")])
    assert v == {"D1@r1": "haupt"}


def test_blickachsen_der_ansichten():
    from swki.zeichnung.ansichten import blickachsen

    platte = waehle_ansichten(_lade("stil/spannplatte.yaml"))
    assert blickachsen(platte, ["seite_rechts", "unter"]) == {"haupt": 1, "drauf": 2, "seite": 0, "seite_rechts": 0,
                                                              "unter": 2}
    buchse = waehle_ansichten(_lade("buchse/buchse.yaml"))
    assert blickachsen(buchse, []) == {"seite": 1, "haupt": 0}
    welle = waehle_ansichten({"parameter": {}, "features": [{"id": "f1", "typ": "rotation", "skizze": {"ebene": "vorne",
        "elemente": [{"polygon": {"punkte": [[0, 0], [10, 0], [10, 100], [0, 100]]}},
                     {"mittellinie": {"von": [0, -5], "bis": [0, 105]}}]}},
        {"id": "b1", "typ": "bohrung", "flaeche": {"feature": "f1", "flaeche": "+y"}, "positionen": [[3, 0]],
         "durchmesser": 2, "durch": True}]})
    assert blickachsen(welle, []) == {"haupt": 2, "seite": 1}  # *Vorderseite um 90° gedreht: Seite schaut entlang y


# --- Eintrittsseite der Bohrungen (Plan 2026-12-04, Aufgabe A, Punkt 4) ------------------------------------------------

DATEN = Path(__file__).parent / "daten"


def _rev2(name: str) -> dict:
    return yaml.safe_load((DATEN / f"{name}.yaml").read_text(encoding="utf-8"))


def test_blickrichtungen_methode_1():
    """Betrachterseite je Rolle (Projektionsmethode 1): Seitenansicht rechts der Hauptansicht = Blick von links, links
    daneben = von rechts; Draufsicht darunter = von oben, darüber = von unten."""
    from swki.zeichnung.ansichten import blickrichtungen

    rollen = ["seite", "seite_rechts", "drauf", "unter"]
    vorn = [Ansicht("haupt", "*Vorderseite")]
    assert blickrichtungen(vorn, rollen) == {"haupt": "+z", "seite": "-x", "seite_rechts": "+x", "drauf": "+y",
                                              "unter": "-y"}
    assert blickrichtungen([Ansicht("haupt", "*Oben")], rollen) == {
        "haupt": "+y", "seite": "-x", "seite_rechts": "+x", "drauf": "-z", "unter": "+z"}
    assert blickrichtungen([Ansicht("haupt", "*Rückseite")], ["seite"]) == {"haupt": "-z", "seite": "+x"}
    assert blickrichtungen([Ansicht("haupt", "*Links")], ["seite", "seite_rechts"]) == {
        "haupt": "-x", "seite": "-z", "seite_rechts": "+z"}
    assert blickrichtungen([Ansicht("haupt", "*Oben", winkel_grad=90)], rollen) == {}   # gedreht: unbekannt


def test_saeule_seitenansicht_von_der_eintrittsseite_der_m5():
    """Zeichnungsprüfer lauf-6 (Prüfstation, Säule): die M5 auf der Vorderseite (+z) hatte keine Ansicht
    (ANGABE_OHNE_ANSICHT), die Seitenansicht rechts blickte von −z. Jetzt die Ansicht links der Hauptansicht (Blick von
    +z). Synthetische Säule `daten/saeule_z.yaml`."""
    from swki.zeichnung.ansichten import weitere_rollen

    spec = _rev2("saeule_z")
    a = waehle_ansichten(spec)
    assert a[0] == Ansicht("haupt", "*Links") and [x.rolle for x in a] == ["haupt", "drauf", "seite_rechts"]
    assert weitere_rollen(spec) == ["seite", "unter"]


def test_winkel_seitenansicht_von_der_senkung():
    """Zeichnungsprüfer lauf-6 (Prüfstation, Winkel): M3 mit Senkung auf −x, angegeben in der Ansicht von +x (Senkung
    verdeckt). Referenz `zeichnung/ursprung_z.yaml` (2 × M3 auf f3 −x)."""
    a = waehle_ansichten(yaml.safe_load((Path(__file__).parents[1] / "referenz" / "zeichnung" / "ursprung_z.yaml")
                                        .read_text(encoding="utf-8")))
    assert a[0].modellansicht == "*Rückseite" and "seite_rechts" in [x.rolle for x in a] and "seite" not in [
        x.rolle for x in a]


def test_eintritt_beidseitig_bleibt_seite():
    a = waehle_ansichten(_platte(_bohrung("b1", "+y"), _bohrung("b2", "+x"), _bohrung("b3", "-x")))
    assert [x.rolle for x in a] == ["haupt", "drauf", "seite"]


def test_bohrung_von_unten_draufsicht_wird_unteransicht():
    a = waehle_ansichten(_platte(_bohrung("b1", "+z"), _bohrung("b2", "+z"), _bohrung("b3", "+y", durch=False)))
    # Hauptansicht *Vorderseite, Bild oben = +y: Draufsicht (darunter) blickt von +y – bleibt
    assert a[0].modellansicht == "*Vorderseite" and "drauf" in [x.rolle for x in a]
    a = waehle_ansichten(_platte(_bohrung("b1", "+z"), _bohrung("b2", "+z"), _bohrung("b3", "-y", durch=False)))
    assert "unter" in [x.rolle for x in a] and "drauf" not in [x.rolle for x in a]


def test_weitere_rollen_spannplatte_unveraendert():
    from swki.zeichnung.ansichten import weitere_rollen

    assert weitere_rollen(_lade("zeichnung/spannplatte_z.yaml")) == ["seite_rechts", "unter"]
    assert [x.rolle for x in waehle_ansichten(_lade("zeichnung/spannplatte_z.yaml"))] == ["haupt", "drauf", "seite"]


def test_ansichten_fuer_angabe_eintrittsseite_zuerst():
    from swki.zeichnung.ansichten import ansichten_fuer_angabe

    achsen = {"haupt": 2, "seite": 0, "seite_rechts": 0, "drauf": 1}
    richt = {"haupt": "-z", "seite": "+x", "seite_rechts": "-x", "drauf": "+y"}
    rollen = ["haupt", "drauf", "seite", "seite_rechts"]
    assert ansichten_fuer_angabe(rollen, achsen, richt, 0, "-x") == [("seite_rechts", False), ("seite", True)]
    assert ansichten_fuer_angabe(["haupt", "seite"], achsen, richt, 0, "-x") == [("seite", True)]
    assert ansichten_fuer_angabe(rollen, achsen, {}, 0, "-x") == [("seite", False), ("seite_rechts", False)]
    assert ansichten_fuer_angabe(rollen, achsen, richt, 0, None) == [("seite", False), ("seite_rechts", False)]
    assert ansichten_fuer_angabe(rollen, achsen, richt, None, "-x") == []


def test_ursprung_z_seitenansicht_von_minus_x():
    assert [x.rolle for x in waehle_ansichten(_lade("zeichnung/ursprung_z.yaml"))] == ["haupt", "drauf", "seite_rechts"]
