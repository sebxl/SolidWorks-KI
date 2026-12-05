"""Ausnahmeliste der Zeichnungsprüfung und Lizenz in der Übergabe (Design 2026-12-05 §5.2)."""

from swki.zeichnung.ausnahmen import lade_ausnahmen, geltende
from swki.zeichnung.zeichnen import uebergabe


def test_katalog_laedt_vier_eintraege():
    assert [a.id for a in lade_ausnahmen()] == ["A-WASSERZEICHEN", "A-SCHRIFTFELD-EINGEPASST",
                                                "A-PROJEKTIONSSYMBOL", "A-SCHNITT-NICHT-UNTERSTUETZT"]


def test_wasserzeichen_nur_ohne_vollversion():
    a = lade_ausnahmen()
    ids = lambda u: {x.id for x in geltende(a, u)}
    assert "A-WASSERZEICHEN" in ids({"lizenz": "swLicenseType_Student"})
    assert "A-WASSERZEICHEN" not in ids({"lizenz": "swLicenseType_Full_Premium"})
    assert "A-WASSERZEICHEN" not in ids({})
    assert "A-WASSERZEICHEN" not in ids(None)
    assert "A-SCHRIFTFELD-EINGEPASST" in ids({})


def test_projektionssymbol_offen():
    assert next(x for x in lade_ausnahmen() if x.id == "A-PROJEKTIONSSYMBOL").offen is True


def test_erkennen_ohne_gross_klein():
    a = {x.id: x for x in lade_ausnahmen()}
    assert a["A-WASSERZEICHEN"].erkannt("SOLIDWORKS EDUCATIONAL PRODUCT sichtbar")
    assert a["A-SCHNITT-NICHT-UNTERSTUETZT"].erkannt("Ansicht Ungeschnitten")
    assert not a["A-PROJEKTIONSSYMBOL"].erkannt("Maß fehlt")


def test_uebergabe_traegt_lizenz():
    assert uebergabe([], {}, "sha", [], lizenz="swLicenseType_Student")["lizenz"] == "swLicenseType_Student"
    assert "lizenz" not in uebergabe([], {}, "sha", [])
