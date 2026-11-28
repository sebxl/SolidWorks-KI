import pytest

from swki.compiler.eigenschaften import (
    eigenschaften_fuer, finde_material, gleichungen_an, material_passt, materialien,
)
from swki.compiler.fehler import MATERIAL_UNBEKANNT, BauFehler

XML = """<?xml version="1.0" encoding="UTF-16"?>
<mstns:materials xmlns:mstns="http://www.solidworks.com/sldmaterials" version="2008.03">
  <classification name="DIN Stahl (Kaltarbeitsstahl)">
    <material name="1.2312 (40CrMnMoS8-6)" matid="90"/>
    <material name="1.2379 (X153CrMoV12)" matid="91"/>
  </classification>
  <classification name="Sonstiges"><material name="1.2312" matid="1"/></classification>
</mstns:materials>
"""


def _db(tmp_path, name, text=XML):
    pfad = tmp_path / name
    pfad.write_bytes(text.encode("utf-16"))  # wie die echten *.sldmat: UTF-16 mit BOM
    return str(pfad)


def test_material_passt():
    assert material_passt("1.2312 (40CrMnMoS8-6)", "1.2312")
    assert material_passt("1.2312", "1.2312")
    assert not material_passt("1.23120", "1.2312")


def test_materialien_lesen(tmp_path):
    assert materialien(tmp_path.joinpath(_db(tmp_path, "din.sldmat"))) == [
        "1.2312 (40CrMnMoS8-6)", "1.2379 (X153CrMoV12)", "1.2312",
    ]


def test_exakter_name_gewinnt(tmp_path):
    db = _db(tmp_path, "din.sldmat")
    assert finde_material([db], "1.2312") == (db, "1.2312")


def test_eindeutiger_praefix(tmp_path):
    db = _db(tmp_path, "din.sldmat")
    assert finde_material([str(tmp_path / "fehlt.sldmat"), db], "1.2379") == (db, "1.2379 (X153CrMoV12)")


def test_unbekannt_und_mehrdeutig(tmp_path):
    db = _db(tmp_path, "din.sldmat")
    with pytest.raises(BauFehler) as e:
        finde_material([db], "1.4301")
    assert e.value.code == MATERIAL_UNBEKANNT
    zweite = _db(tmp_path, "zwei.sldmat", XML.replace('name="1.2312" matid="1"', 'name="1.2379 (anders)" matid="1"'))
    with pytest.raises(BauFehler, match="mehrdeutig"):
        finde_material([zweite], "1.2379")


def test_eigenschaften_fuer():
    spec = {"material": "1.2312", "eigenschaften": {"Benennung": "Platte", "Ersteller": "Konstrukteur"}}
    assert eigenschaften_fuer(spec, "A-1") == {
        "Ersteller": "Konstrukteur", "Auftrag": "A-1", "Material": "1.2312", "Benennung": "Platte",
    }


def test_gleichungen_an_spec_vor_standard():
    assert gleichungen_an({"gleichungen": True}, {"gleichungen": False}) is True
    assert gleichungen_an({}, {"gleichungen": True}) is True
    assert gleichungen_an({"gleichungen": False}, {"gleichungen": True}) is False


def test_gleichungen_an_ohne_schluessel_ist_aus():
    assert gleichungen_an({}, {}) is False


def test_schriftfeld_eigenschaften_aus_der_spec():
    """Z1.5 (Nutzer 28.11.2026): Werte der Felder des Firmen-Schriftfelds als Teil-Eigenschaften; Ausgabedatum =
    Baudatum (das Feld zeigt eine Eigenschaft des Teils, `swki zeichnen` ändert das Teil nicht)."""
    from swki.compiler.eigenschaften import schriftfeld_eigenschaften
    spec = {"name": "BuchseZ", "material": "1.7131", "eigenschaften": {"Benennung": "Führungsbuchse"},
            "halbzeug": {"art": "rund", "norm": "EN 10060", "masse": "55"}}
    w = schriftfeld_eigenschaften(spec, "28.11.2026")
    assert w["DateCompleted"] == "28.11.2026" and w["Konstrukteur"] == "swki"
    assert w["Allgemeintoleranz"] == "ISO 2768-1:1989 – m" and w["Rohmaß"] == "Ø55"
    assert w["Benennung"] == "Führungsbuchse" and w["Zeichnungsnummer"] == "BuchseZ"
    assert "Material" not in w   # zeigt das Feld Werkstoff aus `eigenschaften_fuer`
