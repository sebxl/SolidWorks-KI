"""Ist-Modell der zurückgelesenen Zeichnung."""

import json

from swki.zeichnung.ist import Ist, IstAngabe, IstAnsicht, IstMass, IstToleranz, ist_aus_dict, ist_zu_dict


def _ist() -> Ist:
    masse = (
        IstMass("D1@Skizze1", "haupt", "durchmesser", 20.0, "Ø", " Ⓔ", False,
                IstToleranz("passung", "H7", 0.021, 0.0), None, None, False),
        IstMass("D2@Skizze2", "oben", "laenge", 80.0, "", "", True,
                IstToleranz("keine", None, None, None), "h", ((10.0, 20.0), (90.0, 20.0)), None),
    )
    angaben = (
        IstAngabe("hinweis", "haupt", "M6 tief 12", None, None, ()),
        IstAngabe("rauheit", "haupt", "Ra 1,6", "Ra", "1,6", ()),
        IstAngabe("form_lage", "haupt", "Ebenheit 0,02", "ebenheit", "0,02", ("A",)),
        IstAngabe("bezug", "haupt", "A", None, None, ("A",)),
    )
    ansichten = (
        IstAnsicht("haupt", "vorn", "ansicht", "1:1", None),
        IstAnsicht("Schnitt A-A", None, "schnitt", "1:1", "A-A"),
    )
    return Ist("A4", "1:1", ansichten, masse, angaben, {"Benennung": "Platte"}, "ab" * 32)


def test_ist_rundreise():
    ist = _ist()
    d = json.loads(json.dumps(ist_zu_dict(ist)))
    assert ist_aus_dict(d) == ist
    assert isinstance(ist_aus_dict(d).masse[1].punkte[0], tuple)


def test_ist_rundreise_mit_rueckleserfeldern():
    """Task 4b: Instanzzahl über dem Rahmen, Feature-Namen der angehängten Kante, Meldungen des Rücklesers."""
    ist = _ist()
    angaben = ist.angaben + (IstAngabe("form_lage", "Schnitt C-C", "<IGTOL-PARA> 0,05", "<IGTOL-PARA>", "0,05", ("A",),
                                       None, 2, ("Schnitt1", "s1")),)
    ist = Ist(ist.format_, ist.massstab, ist.ansichten, ist.masse, angaben, ist.eigenschaften, ist.sha256_slddrw,
              ("RUECKLESEN_UNVOLLSTAENDIG: Maß D9 ohne Wert",))
    d = json.loads(json.dumps(ist_zu_dict(ist)))
    zurueck = ist_aus_dict(d)
    assert zurueck == ist
    assert zurueck.angaben[-1].features == ("Schnitt1", "s1") and zurueck.angaben[-1].anzahl == 2


def test_ist_aus_altem_dict():
    """Ein Bericht von vor Task 4b (ohne die neuen Felder) bleibt lesbar."""
    d = json.loads(json.dumps(ist_zu_dict(_ist())))
    for a in d["angaben"]:
        a.pop("anzahl"), a.pop("features")
    d.pop("meldungen")
    assert ist_aus_dict(d) == _ist()


def test_lage_ueberlebt_json():
    """Gesamtreview (c): `lage` der Notiz geht durch den Prüfbericht (JSON macht Listen daraus)."""
    import json

    from swki.zeichnung.ist import ist_aus_dict, ist_zu_dict
    from tests.zeichnung.ist_bau import ideal_ist, plan_spannplatte_z
    from tests.zeichnung.test_massplan import _lade_ref

    ist = ideal_ist(plan_spannplatte_z(), spec=_lade_ref("zeichnung/spannplatte_z.yaml"))
    assert any(a.lage for a in ist.angaben)
    assert ist_aus_dict(json.loads(json.dumps(ist_zu_dict(ist)))) == ist
    alt = json.loads(json.dumps(ist_zu_dict(ist)))
    for a in alt["angaben"]:
        a.pop("lage")                                                # Bericht von vor dem Gesamtreview
    assert all(a.lage is None for a in ist_aus_dict(alt).angaben)


def test_neue_geometriefelder_rundreise_und_alter_bericht():
    """Task 6: Maßzahl, Maßlinie, Pfeile, Hinweislinien, Kanten, Schnittlinie, Beschriftung: JSON-Rundreise; alte Berichte -> None."""
    ist = _ist()
    m = ist.masse[1]
    m = IstMass(*[getattr(m, f) for f in ("name", "ansicht", "art", "wert", "praefix", "suffix", "klammer", "toleranz",
                                          "richtung", "punkte", "verdeckt")],
                zahl=(40.0, 18.0, 50.0, 21.0), masslinie=(((10.0, 20.0), (90.0, 20.0)),),
                pfeile=((10.0, 20.0), (90.0, 20.0)))
    a = IstAngabe("hinweis", "haupt", "M6", None, None, (), hinweislinien=(((1.0, 2.0), (3.0, 4.0), (5.0, 6.0)),),
                  rechteck=(1.0, 2.0, 9.0, 8.0))
    v = IstAnsicht("haupt", "vorn", "ansicht", "1:1", None, kanten=(((0.0, 0.0), (10.0, 0.0)),),
                   schnittlinie=((0.0, 5.0), (10.0, 5.0)), beschriftung_lage=(0.0, 6.0, 4.0, 9.0))
    ist = Ist(ist.format_, ist.massstab, (v,) + ist.ansichten[1:], (ist.masse[0], m), ist.angaben + (a,),
              ist.eigenschaften, ist.sha256_slddrw)
    zurueck = ist_aus_dict(json.loads(json.dumps(ist_zu_dict(ist))))
    assert zurueck == ist
    assert isinstance(zurueck.masse[1].masslinie[0][0], tuple) and isinstance(zurueck.masse[1].pfeile[0], tuple)
    assert isinstance(zurueck.angaben[-1].hinweislinien[0][0], tuple)
    assert isinstance(zurueck.ansichten[0].kanten[0][0], tuple) and isinstance(zurueck.ansichten[0].schnittlinie[0], tuple)
    alt = ist_aus_dict(json.loads(json.dumps(ist_zu_dict(_ist()))))
    assert alt.masse[0].zahl is None and alt.masse[0].masslinie is None and alt.masse[0].pfeile is None
    assert alt.angaben[0].hinweislinien is None and alt.angaben[0].rechteck is None
    assert alt.ansichten[0].kanten is None and alt.ansichten[0].schnittlinie is None
    assert alt.ansichten[0].beschriftung_lage is None
    d = json.loads(json.dumps(ist_zu_dict(_ist())))
    for m_ in d["masse"]:
        for k in ("zahl", "masslinie", "pfeile"):
            m_.pop(k)
    for a_ in d["angaben"]:
        a_.pop("hinweislinien"), a_.pop("rechteck")
    for v_ in d["ansichten"]:
        for k in ("kanten", "schnittlinie", "beschriftung_lage"):
            v_.pop(k)
    assert ist_aus_dict(d) == _ist()
