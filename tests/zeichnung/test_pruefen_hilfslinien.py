"""Z-LES-1: Hilfslinien, die in eine fremde Ansicht reichen (Nutzer 04.12.2026, Kamerasäule AP68-KS-R2: Hilfslinien
der Hauptansicht liefen quer durch die Lücke bis in die Seitenansicht und verbanden beide zu einem Rechteck)."""

import json

from swki.zeichnung.ist import Ist, IstAnsicht, IstMass, IstToleranz, ist_aus_dict, ist_zu_dict
from swki.zeichnung.pruefen import pruefe_lesbarkeit
from swki.zeichnung.regeln import lade_regeln

REGELN = lade_regeln()
KEINE = IstToleranz("keine", None, None, None)


def _ist(linien_210):
    ansichten = (IstAnsicht("Zeichenansicht1", "haupt", "ansicht", "1:2", None, (156.2, 133.2, 168.2, 238.2)),
                 IstAnsicht("Zeichenansicht3", "seite_rechts", "ansicht", "1:2", None, (81.8, 133.2, 94.3, 238.2)),
                 IstAnsicht("Zeichenansicht4", None, "einzelheit", "1:1", "Z"))
    masse = (IstMass("D1@f1", "Zeichenansicht1", "laenge", 210.0, "", "", False, KEINE, "v",
                     ((167.2, 133.2), (167.2, 238.2)), False, linien_210),
             IstMass("D2@f4_positionen", "Zeichenansicht3", "laenge", 162.9, "", "", False, KEINE, "v",
                     ((86.8, 214.6), (95.3, 133.2)), False, (((86.8, 214.6), (70.0, 214.6)),
                                                             ((95.3, 133.2), (70.0, 133.2)))))
    return Ist("A3quer", "1:2", ansichten, masse, ())


VORHER = (((167.2, 133.2), (88.2, 133.2)), ((167.2, 238.2), (88.2, 238.2)))
NACHHER = (((167.2, 133.2), (190.0, 133.2)), ((167.2, 238.2), (190.0, 238.2)))


def test_hilfslinie_in_fremder_ansicht_ist_z_les_2():
    """Befundart laut Design §5.1 Z-LES-2 (Task 12: scharf, `ok` False statt Hinweis)."""
    p = pruefe_lesbarkeit(None, "A3quer", REGELN, ist=_ist(VORHER))
    assert p["ok"] is False
    treffer = [m for m in p["maengel"] if m["merkmal"] == "hilfslinie_in_fremder_ansicht"]
    assert len(treffer) == 1 and treffer[0]["regel"] == "Z-LES-2"
    assert "D1@f1" in treffer[0]["text"] and "Zeichenansicht3" in treffer[0]["text"]


def test_hilfslinien_aussen_kein_befund():
    p = pruefe_lesbarkeit(None, "A3quer", REGELN, ist=_ist(NACHHER))
    assert not [m for m in p["maengel"] if m["merkmal"] == "hilfslinie_in_fremder_ansicht"]


def _schnitt_ist(schraffur):
    from dataclasses import replace
    ist = _ist(NACHHER)
    m = replace(ist.masse[0], name="RD1@Schnitt", schraffur=schraffur)
    return replace(ist, masse=(m,))


def test_hilfslinie_durch_schraffur_nur_wenn_die_gegenseite_freier_ist():
    """Zeichnungsprüfer lauf-6 Kamerahalter (05.12.2026): die Hilfslinie der 7,50 lief 59 mm durch den Querschnitt.
    Z-LES-2 (Task 12: scharf) nur, wenn die Gegenseite weniger Schraffur hätte; unvermeidbar (2,50 unten 11,5 mm, oben 48,5 mm,
    Organizer 05.12.: Funktionsmaß, kürzere Seite) kein Befund."""
    p = pruefe_lesbarkeit(None, "A3quer", REGELN, ist=_schnitt_ist((48.5, 11.5)))
    treffer = [m for m in p["maengel"] if m["merkmal"] == "hilfslinie_durch_schraffur"]
    assert len(treffer) == 1 and treffer[0]["regel"] == "Z-LES-2" and "RD1@Schnitt" in treffer[0]["text"]
    assert p["ok"] is False
    for frei in ((11.5, 48.5), (0.0, 0.0), None):
        p = pruefe_lesbarkeit(None, "A3quer", REGELN, ist=_schnitt_ist(frei))
        assert not [m for m in p["maengel"] if m["merkmal"] == "hilfslinie_durch_schraffur"], frei


def test_schraffur_paar_aus_den_hilfslinien():
    """Rückleser: Länge der gelesenen Hilfslinien in der Schraffur und die auf der Gegenseite."""
    from swki.zeichnung.seiten import schraffur_paar

    p = [(155.0, 68.5), (170.0, 68.5), (170.0, 70.0), (195.0, 70.0), (195.0, 80.0), (177.5, 80.0), (177.5, 118.5),
         (167.5, 118.5), (167.5, 80.0), (155.0, 80.0)]
    T_SCHNITT = [(p[i], p[(i + 1) % len(p)]) for i in range(len(p))]     # T-Querschnitt des Kamerahalters
    T_UMRISS = (149.06, 62.56, 200.94, 124.44)
    oben = (((167.5, 119.5), (167.5, 130.0)), ((170.0, 71.0), (170.0, 130.0)))
    ist_, gegen = schraffur_paar("h", oben, T_UMRISS, T_SCHNITT, T_SCHNITT)
    assert abs(ist_ - 47.5) < 0.5 and abs(gegen - 11.5) < 0.5


def test_hilfslinie_auf_der_kante_laeuft_nicht_durch_die_schraffur():
    """Rückleser lauf-6 Kamerahalter (05.12.2026, gelesene Hilfslinien): die 10,00 (Dicke von Schenkel B) setzt am
    Skizzenpunkt y 80 an, ihre Hilfslinien liegen bis y 118,5 auf den Kanten von Schenkel B; die obere Hilfslinie des
    Stummels 1,50 liegt auf der Kante von Schenkel A (y 70). Auf der Kante ist keine Strecke durch die Schraffur
    (gemeldet waren 37,4 und 10,8 mm)."""
    from swki.zeichnung.seiten import schraffur_paar

    p = [(155.0, 68.5), (170.0, 68.5), (170.0, 70.0), (195.0, 70.0), (195.0, 80.0), (177.5, 80.0), (177.5, 118.5),
         (167.5, 118.5), (167.5, 80.0), (155.0, 80.0)]
    T_SCHNITT = [(p[i], p[(i + 1) % len(p)]) for i in range(len(p))]
    T_UMRISS = (149.06, 62.56, 200.94, 124.44)
    dicke = (((177.5, 81.0), (177.5, 130.44)), ((167.5, 81.0), (167.5, 130.44)))
    assert schraffur_paar("h", dicke, T_UMRISS, T_SCHNITT, T_SCHNITT)[0] == 0.0
    stummel = (((188.75, 70.0), (172.0, 70.0)), ((171.0, 68.5), (174.0, 68.5)))
    assert schraffur_paar("v", stummel, T_UMRISS, T_SCHNITT, T_SCHNITT)[0] == 0.0


def test_koerper_aus_sichtbaren_kanten():
    from swki.zeichnung.anforderungen_setzen import Kante
    from swki.zeichnung.rueckleser import koerper

    kanten = [Kante(None, (81.8, 133.2), (94.3, 133.2), (0, 0, 0), (0, 0, 0)),
              Kante(None, (94.3, 133.2), (94.3, 238.2), (0, 0, 0), (0, 0, 0)),
              Kante(None, (88.0, 240.0), (88.0, 240.0), (0, 0, 0), (0, 0, 0), ((86.0, 238.0), 2.5))]
    assert koerper(kanten) == (81.8, 133.2, 94.3, 240.5)
    assert koerper([]) is None


def test_ist_traegt_koerper_und_hilfslinien():
    ist = _ist(VORHER)
    zurueck = ist_aus_dict(json.loads(json.dumps(ist_zu_dict(ist))))
    assert zurueck == ist
    alt = ist_zu_dict(ist)
    for a in alt["ansichten"]:
        a.pop("koerper")
    for m in alt["masse"]:
        m.pop("hilfslinien")
    alt = ist_aus_dict(json.loads(json.dumps(alt)))   # Prüfberichte vor dem 04.12. haben die Felder nicht
    assert alt.ansichten[0].koerper is None and alt.masse[0].hilfslinien is None
