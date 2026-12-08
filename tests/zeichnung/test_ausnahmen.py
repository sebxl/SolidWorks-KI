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


class _Ext:
    GetLicenseType = 0


class _Modell:
    Extension = _Ext()


class _App:
    def __init__(self, typ):
        self._typ = typ

    @property
    def GetCurrentLicenseType(self):
        if isinstance(self._typ, Exception):
            raise self._typ
        return self._typ


def test_lizenz_name_ist_text_und_steuert_ausnahme():
    from swki.bestand import sw_bestand
    from swki.zeichnung.ausnahmen import lizenz_name
    student = next(t for t, n in sw_bestand.LIZENZEN.items() if n == "swLicenseType_Student")
    premium = next(t for t, n in sw_bestand.LIZENZEN.items() if n == "swLicenseType_Full_Premium")
    assert lizenz_name(_App(student), _Modell()) == "swLicenseType_Student"
    assert lizenz_name(_App(premium), _Modell()) == "swLicenseType_Full_Premium"
    a = lade_ausnahmen()
    ids = lambda n: {x.id for x in geltende(a, {"lizenz": n})}
    assert "A-WASSERZEICHEN" in ids(lizenz_name(_App(student), _Modell()))
    assert "A-WASSERZEICHEN" not in ids(lizenz_name(_App(premium), _Modell()))


def test_lizenz_name_nicht_lesbar_ist_none():
    from swki.zeichnung.ausnahmen import lizenz_name
    assert lizenz_name(_App(RuntimeError("x")), _Modell()) is None
    assert lizenz_name(_App(9999), _Modell()) is None
