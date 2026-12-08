"""Quadermodell (Plan 2026-12-04, Aufgabe A): Flächenlagen eines Frästeils aus der Spec, an Teilen in
Maschinenkoordinaten (Ursprung weit außerhalb): Referenz `zeichnung/ursprung_z.yaml` (Winkel) und die synthetische
Säule `daten/saeule_z.yaml` (Review 04.12.: keine Nutzer-Specs in den Testdaten)."""

from pathlib import Path

import pytest
import yaml

from swki.zeichnung.quader import quadermodell, schnitt_geht_durch

DATEN = Path(__file__).parent / "daten"
REF = Path(__file__).parents[1] / "referenz"


def _winkel() -> dict:
    return yaml.safe_load((REF / "zeichnung" / "ursprung_z.yaml").read_text(encoding="utf-8"))


def _saeule() -> dict:
    return yaml.safe_load((DATEN / "saeule_z.yaml").read_text(encoding="utf-8"))


def _nah(a, b):
    return all(x == pytest.approx(y) for x, y in zip(a, b))


def test_winkel_quader_in_maschinenkoordinaten():
    m = quadermodell(_winkel())
    assert not m.fehlt and m.vollstaendig
    q = m.quader
    assert _nah(q["f1"].lo, (-150, 20, -200)) and _nah(q["f1"].hi, (-110, 70, -188))
    assert _nah(q["f2"].lo, (-125, 20, -202)) and _nah(q["f2"].hi, (-110, 70, -200))     # umkehren
    assert _nah(q["f3"].lo, (-120, 20, -188)) and _nah(q["f3"].hi, (-112, 70, -160))     # rechts: z = −u
    # Langloch auf f1 −z (Ebene z = −200, Normale −z): Schnitt gegen die Normale, also nach +z
    assert q["f4"].op == "minus" and _nah((q["f4"].lo[2], q["f4"].hi[2]), (-200, -188))
    assert m.ebenen["f6"].orientierung == "rechts" and m.ebenen["f6"].lage == pytest.approx(-120)
    assert _nah(m.huelle(0), (-150, -110)) and _nah(m.huelle(2), (-202, -160))


def test_langloch_so_tief_wie_der_schenkel_geht_durch():
    m = quadermodell(_winkel())
    assert schnitt_geht_durch(m, "f4")
    spec = _winkel()
    spec["features"][2]["ende"]["tiefe"] = 6           # Sackloch
    assert not schnitt_geht_durch(quadermodell(spec), "f4")


def test_saeule_quader():
    m = quadermodell(_saeule())
    q = m.quader["f1"]
    # oben: (u, lage, −v) mit u = Maschine X, v = Maschine Y
    assert _nah(q.lo, (-320, -90, -165)) and _nah(q.hi, (-290, 80, -140))
    assert m.ebenen["f4"].orientierung == "vorne" and m.ebenen["f4"].lage == pytest.approx(-140)


def test_unbekanntes_feature_macht_hülle_unsicher():
    spec = _saeule()
    spec["features"].insert(1, {"id": "x1", "typ": "extrusion", "skizze": {"ebene": {"nahe": [0, 0, 0]},
                                                                            "elemente": []},
                                "ende": {"typ": "blind", "tiefe": 1}})
    m = quadermodell(spec)
    assert "x1" in m.fehlt and m.huelle(0) is None and not m.vollstaendig
