"""Sammel-Schalter SWKI_PLATZIERUNG_SAMMELN (Plan Task 10a): Referenzblätter für den Nachlauf."""
from swki.zeichnung import aufzeichnung as aufz


def _dateien(tmp_path):
    a, b = tmp_path / "a.json", tmp_path / "b.pdf"
    a.write_text("A", encoding="utf-8")
    b.write_bytes(b"B")
    return a, b


def test_ohne_variable_nichts(tmp_path, monkeypatch):
    monkeypatch.delenv(aufz.SAMMELN, raising=False)
    assert aufz.sammle(list(_dateien(tmp_path)), "x__y__lauf1") is None


def test_mit_variable_kopiert_unter_schluessel(tmp_path, monkeypatch):
    sammel = tmp_path / "sammlung"
    monkeypatch.setenv(aufz.SAMMELN, str(sammel))
    ziel = aufz.sammle(list(_dateien(tmp_path)), "x__y__lauf1")
    assert ziel == sammel / "x__y__lauf1"
    assert (ziel / "a.json").read_text(encoding="utf-8") == "A"
    assert (ziel / "b.pdf").read_bytes() == b"B"


def test_fehlende_datei_uebersprungen(tmp_path, monkeypatch):
    monkeypatch.setenv(aufz.SAMMELN, str(tmp_path / "s"))
    a, _ = _dateien(tmp_path)
    ziel = aufz.sammle([a, tmp_path / "fehlt.png"], "k")
    assert sorted(p.name for p in ziel.iterdir()) == ["a.json"]


def test_kopierfehler_bricht_nicht_ab(tmp_path, monkeypatch, capsys):
    blockiert = tmp_path / "datei"
    blockiert.write_text("x", encoding="utf-8")  # Datei statt Ordner: mkdir scheitert
    monkeypatch.setenv(aufz.SAMMELN, str(blockiert))
    assert aufz.sammle(list(_dateien(tmp_path)), "k") is None
    assert "SWKI_PLATZIERUNG_SAMMELN" in capsys.readouterr().err
