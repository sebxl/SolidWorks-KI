"""Z-LES-2 im Berichtsmodus, Stand je Regel (`stand`) im Prüfbericht (Plan 2026-12-05 Task 1)."""

from swki.zeichnung import pruefen
from swki.zeichnung.pruefen import _pruefung, les_regel, pruefe_lesbarkeit, soll_luecken
from swki.zeichnung.regeln import lade_regeln

REGELN = lade_regeln()


def test_stand_je_regel():
    p = _pruefung("lesbarkeit", REGELN, ("Z-LES-1", "Z-LES-2"),
                  [{"regel": "Z-LES-2", "merkmal": "x", "text": "t"}])
    assert p["ok"] is False and p["stand"] == {"Z-LES-1": True, "Z-LES-2": False}
    p = _pruefung("lesbarkeit", REGELN, ("Z-LES-1", "Z-LES-2"), [], nicht_gelaufen=("Z-LES-2",))
    assert p["ok"] is None and p["stand"] == {"Z-LES-1": True, "Z-LES-2": None}


def test_stand_hinweisbefund_und_unpruefbar():
    p = _pruefung("lesbarkeit", REGELN, ("Z-LES-1", "Z-LES-2"), [{"regel": "Z-LES-1", "merkmal": "x", "text": "t"}])
    assert p["ok"] is None and p["stand"] == {"Z-LES-1": None, "Z-LES-2": True}
    p = _pruefung("lesbarkeit", REGELN, ("Z-LES-1", "Z-LES-2"), [], unpruefbar="kein PDF")
    assert p["stand"] == {"Z-LES-1": None, "Z-LES-2": None}


def test_lesbarkeit_meldung_nach_befundart():
    l = soll_luecken(["LESBARKEIT: text_ueber_text „2,00“ / „5,00“ bei 10/20 mm",
                      "LESBARKEIT: ausserhalb „12,00“ bei 300/5 mm"])
    assert [x["regel"] for x in l] == [les_regel()]          # nur ausserhalb bleibt
    assert "ausserhalb" in l[0]["text"]


def test_lesbarkeit_meldung_andere_art_bleibt_z_les_1():
    l = soll_luecken(["LESBARKEIT: linie_durch_text „A“", "LESBARKEIT: hilfslinie_in_fremder_ansicht „D1“ (x) reicht in y",
                      "LESBARKEIT: sonstwas „A“"])
    assert [x["regel"] for x in l] == ["Z-LES-1"] and "sonstwas" in l[0]["text"]


def test_berichtsmodus_z_les_2_nie_gelaufen(monkeypatch, tmp_path):
    monkeypatch.setattr(pruefen, "pruefe_pdf", lambda pdf, ausschluss=None, **kw: [])
    pdf = tmp_path / "z.pdf"
    pdf.write_bytes(b"%PDF")
    assert pruefen.Z_LES_2_SCHARF is False and les_regel() == "Z-LES-1"
    p = pruefe_lesbarkeit(pdf, "A3quer", REGELN)
    assert p["ok"] is True and p["stand"] == {"Z-LES-1": True, "Z-LES-2": None}
    p = pruefe_lesbarkeit(None, "A3quer", REGELN)
    assert p["ok"] is None and p["stand"] == {"Z-LES-1": None, "Z-LES-2": None}


def test_scharf_ohne_befund_stand_true(monkeypatch, tmp_path):
    monkeypatch.setattr(pruefen, "Z_LES_2_SCHARF", True)
    monkeypatch.setattr(pruefen, "pruefe_pdf", lambda pdf, ausschluss=None, **kw: [])
    pdf = tmp_path / "z.pdf"
    pdf.write_bytes(b"%PDF")
    assert les_regel() == "Z-LES-2"
    p = pruefe_lesbarkeit(pdf, "A3quer", REGELN)
    assert p["ok"] is True and p["stand"] == {"Z-LES-1": True, "Z-LES-2": True}
    p = pruefe_lesbarkeit(None, "A3quer", REGELN)
    assert p["ok"] is None and p["stand"]["Z-LES-2"] is None


def test_scharf_befund_ist_z_les_2_hart(monkeypatch, tmp_path):
    from swki.zeichnung.lesbarkeit import Befund

    monkeypatch.setattr(pruefen, "Z_LES_2_SCHARF", True)
    monkeypatch.setattr(pruefen, "pruefe_pdf", lambda pdf, ausschluss=None, **kw:
                        [Befund("text_ueber_text", "40", (1.0, 2.0, 3.0, 4.0), "50")])
    pdf = tmp_path / "z.pdf"
    pdf.write_bytes(b"%PDF")
    p = pruefe_lesbarkeit(pdf, "A3quer", REGELN)
    assert p["ok"] is False and p["stand"] == {"Z-LES-1": True, "Z-LES-2": False}
    assert p["maengel"][0]["regel"] == "Z-LES-2"
