from pathlib import Path

import pytest

from swki import konfig
from swki.konfig import KonfigFehler, Rechner, lade_rechner, lade_standard, rechner_als_dict, schreibe_rechner


def _rechner(tmp_path):
    return Rechner(
        sw_jahr=2025,
        installationsordner=Path(r"C:\Program Files\SOLIDWORKS Corp\SOLIDWORKS"),
        vorlage_teil=Path(r"C:\ProgramData\SolidWorks\SOLIDWORKS 2025\templates\Teil.prtdot"),
        vorlage_baugruppe=None,
        materialdatenbank=None,
        arbeitsordner=tmp_path / "arbeit",
    )


def test_rechner_fehlt_nennt_befehl(tmp_path):
    with pytest.raises(KonfigFehler, match="rechner init"):
        lade_rechner(tmp_path / "rechner.yaml")


def test_rechner_rundreise(tmp_path):
    pfad = tmp_path / "rechner.yaml"
    r = _rechner(tmp_path)
    schreibe_rechner(r, pfad)
    assert lade_rechner(pfad) == r


def test_rechner_als_dict_hat_strings(tmp_path):
    d = rechner_als_dict(_rechner(tmp_path))
    assert d["sw_jahr"] == 2025
    assert isinstance(d["vorlage_teil"], str)
    assert d["vorlage_baugruppe"] is None


def test_standard_projektdatei():
    daten = lade_standard()
    assert daten["max_nachbesserungen"] == 3
    assert daten["api"]["max_jahr_compiler"] == 2025
    assert daten["bohrungsnorm"] == "ISO"


def test_swki_home_aus_umgebung(swki_home):
    assert konfig.swki_home() == swki_home


def test_normteilbibliothek_optional(tmp_path):
    pfad = tmp_path / "rechner.yaml"
    grund = "sw_jahr: 2025\ninstallationsordner: C:/SW\nvorlage_teil: C:/t.prtdot\narbeitsordner: C:/arbeit\n"
    pfad.write_text(grund, encoding="utf-8")
    assert lade_rechner(pfad).normteilbibliothek is None
    pfad.write_text(grund + "normteilbibliothek: C:/bib\n", encoding="utf-8")
    assert lade_rechner(pfad).normteilbibliothek == Path("C:/bib")


def test_kaufteilbibliothek_optional(tmp_path):
    pfad = tmp_path / "rechner.yaml"
    grund = "sw_jahr: 2025\ninstallationsordner: C:/SW\nvorlage_teil: C:/t.prtdot\narbeitsordner: C:/arbeit\n"
    pfad.write_text(grund, encoding="utf-8")
    assert lade_rechner(pfad).kaufteilbibliothek is None
    pfad.write_text(grund + "kaufteilbibliothek: C:/kauf\n", encoding="utf-8")
    assert lade_rechner(pfad).kaufteilbibliothek == Path("C:/kauf")


def test_blender_optional(tmp_path):
    pfad = tmp_path / "rechner.yaml"
    grund = "sw_jahr: 2025\ninstallationsordner: C:/SW\nvorlage_teil: C:/t.prtdot\narbeitsordner: C:/arbeit\n"
    pfad.write_text(grund, encoding="utf-8")
    assert lade_rechner(pfad).blender is None
    pfad.write_text(grund + "blender: C:/Blender/blender.exe\n", encoding="utf-8")
    assert lade_rechner(pfad).blender == Path("C:/Blender/blender.exe")


def test_dateien_optional_und_rundreise(tmp_path):
    pfad = tmp_path / "rechner.yaml"
    grund = "sw_jahr: 2025\ninstallationsordner: C:/SW\nvorlage_teil: C:/t.prtdot\narbeitsordner: C:/arbeit\n"
    pfad.write_text(grund, encoding="utf-8")
    assert lade_rechner(pfad).dateien == {}
    pfad.write_text(grund + "dateien:\n  szene: C:/x/szene.blend\n", encoding="utf-8")
    r = lade_rechner(pfad)
    assert r.dateien == {"szene": Path("C:/x/szene.blend")}
    assert rechner_als_dict(r)["dateien"] == {"szene": str(Path("C:/x/szene.blend"))}
    schreibe_rechner(r, pfad)
    assert lade_rechner(pfad) == r


def test_zeichnung_blattformate(tmp_path):
    """Zeichnungsableitung Z1.3 Stufe 1: Blattformate je Format (Plan 2026-11-17 Task 1)."""
    pfad = tmp_path / "rechner.yaml"
    grund = "sw_jahr: 2025\ninstallationsordner: C:/SW\nvorlage_teil: C:/t.prtdot\narbeitsordner: C:/arbeit\n"
    pfad.write_text(grund, encoding="utf-8")
    assert lade_rechner(pfad).zeichnung == {}
    pfad.write_text(grund + "zeichnung:\n  A4: C:/x/a4.slddrt\n", encoding="utf-8")
    r = lade_rechner(pfad)
    assert r.zeichnung == {"A4": Path("C:/x/a4.slddrt")}
    schreibe_rechner(r, pfad)
    assert lade_rechner(pfad) == r


def test_zeichnung_formatsatz(tmp_path):
    """Z1.5 vorgezogen (Nutzer 28.11.2026): Firmen-Formatsatz neben den SW-Standardformaten (Rückfall)."""
    pfad = tmp_path / "rechner.yaml"
    grund = ("sw_jahr: 2025\ninstallationsordner: C:/SW\nvorlage_teil: C:/t.prtdot\narbeitsordner: C:/arbeit\n"
             "zeichnung:\n  A4: C:/x/a4.slddrt\n")
    pfad.write_text(grund, encoding="utf-8")
    r = lade_rechner(pfad)
    assert r.zeichnung_formatsatz is None and r.zeichnung_formatsaetze == {}
    pfad.write_text(grund + "zeichnung_formatsatz: krampe\nzeichnung_formatsaetze:\n  krampe:\n"
                    "    A3quer: C:/k/Krampe Blatt1 420x297.slddrt\n", encoding="utf-8")
    r = lade_rechner(pfad)
    assert r.zeichnung_formatsatz == "krampe"
    assert r.zeichnung_formatsaetze == {"krampe": {"A3quer": Path("C:/k/Krampe Blatt1 420x297.slddrt")}}
    schreibe_rechner(r, pfad)
    assert lade_rechner(pfad) == r
    assert "zeichnung_formatsaetze" not in rechner_als_dict(_rechner(tmp_path)) or \
        rechner_als_dict(_rechner(tmp_path))["zeichnung_formatsaetze"] == {}
