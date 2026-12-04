"""Quadermodell (Plan 2026-12-04, Aufgabe A): Flächenlagen eines Frästeils aus der Spec, an den Rev2-Teilen der
Prüfstation (Maschinenkoordinaten, Ursprung weit außerhalb)."""

from pathlib import Path

import pytest
import yaml

from swki.zeichnung.quader import quadermodell, schnitt_geht_durch

DATEN = Path(__file__).parent / "daten"


def _spec(name: str) -> dict:
    return yaml.safe_load((DATEN / f"{name}.yaml").read_text(encoding="utf-8"))


def _nah(a, b):
    return all(x == pytest.approx(y) for x, y in zip(a, b))


def test_kamerahalter_quader_in_maschinenkoordinaten():
    m = quadermodell(_spec("kamerahalter_rev2"))
    assert not m.fehlt and m.vollstaendig
    q = m.quader
    # Teil x = Maschine X, y = Maschine Z, z = −Maschine Y (Kommentar der Spec)
    assert _nah(q["f1"].lo, (-212, 17.9, -256.8)) and _nah(q["f1"].hi, (-172, 77.9, -246.8))
    assert _nah(q["f5"].lo, (-187, 17.9, -258.3)) and _nah(q["f5"].hi, (-172, 77.9, -256.8))   # umkehren
    assert _nah(q["f4"].lo, (-194.5, 17.9, -246.8)) and _nah(q["f4"].hi, (-184.5, 77.9, -208.3))  # rechts: z = −u
    # Langloch auf f1 −z (Ebene z = −256,8, Normale −z): Schnitt gegen die Normale, also nach +z
    assert q["f2"].op == "minus" and _nah((q["f2"].lo[2], q["f2"].hi[2]), (-256.8, -246.8))
    assert m.ebenen["f3"].orientierung == "rechts" and m.ebenen["f3"].lage == pytest.approx(-194.5)
    assert _nah(m.huelle(0), (-212, -172)) and _nah(m.huelle(2), (-258.3, -208.3))


def test_langloch_so_tief_wie_der_schenkel_geht_durch():
    m = quadermodell(_spec("kamerahalter_rev2"))
    assert schnitt_geht_durch(m, "f2")
    spec = _spec("kamerahalter_rev2")
    spec["features"][2]["ende"]["tiefe"] = 6           # Sackloch
    assert not schnitt_geht_durch(quadermodell(spec), "f2")


def test_kamerasaeule_quader():
    m = quadermodell(_spec("kamerasaeule_rev2"))
    q = m.quader["f1"]
    # oben: (u, lage, −v) mit u = Maschine X, v = Maschine Y
    assert _nah(q.lo, (-212, -115, -280.8)) and _nah(q.hi, (-187, 95, -256.8))
    assert m.ebenen["f4"].orientierung == "vorne" and m.ebenen["f4"].lage == pytest.approx(-256.8)


def test_unbekanntes_feature_macht_hülle_unsicher():
    spec = _spec("kamerasaeule_rev2")
    spec["features"].insert(1, {"id": "x1", "typ": "extrusion", "skizze": {"ebene": {"nahe": [0, 0, 0]},
                                                                            "elemente": []},
                                "ende": {"typ": "blind", "tiefe": 1}})
    m = quadermodell(spec)
    assert "x1" in m.fehlt and m.huelle(0) is None and not m.vollstaendig
