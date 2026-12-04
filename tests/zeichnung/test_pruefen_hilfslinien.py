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


def test_hilfslinie_in_fremder_ansicht_ist_hinweis():
    p = pruefe_lesbarkeit(None, "A3quer", REGELN, ist=_ist(VORHER))
    assert p["ok"] is None
    treffer = [m for m in p["maengel"] if m["merkmal"] == "hilfslinie_in_fremder_ansicht"]
    assert len(treffer) == 1 and treffer[0]["regel"] == "Z-LES-1"
    assert "D1@f1" in treffer[0]["text"] and "Zeichenansicht3" in treffer[0]["text"]


def test_hilfslinien_aussen_kein_befund():
    p = pruefe_lesbarkeit(None, "A3quer", REGELN, ist=_ist(NACHHER))
    assert not [m for m in p["maengel"] if m["merkmal"] == "hilfslinie_in_fremder_ansicht"]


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
