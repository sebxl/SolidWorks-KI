"""Prüfer-Auftrag der Zeichnung (Design 2026-12-05 §5.3): maschinell entschieden nur bei Stand True/False und
abdeckung voll, Rest offen (teil mit Lücke), geltende Ausnahmen."""

import json

from swki.durchlauf import zeichnungspruefer_auftrag
from swki.zeichnung.pruefen import maschinell_entschieden
from swki.zeichnung.regeln import lade_regeln


def test_entschieden_nur_voll_und_gelaufen():
    """Z-LES-2 ist seit Task 8 `teil` (Winkelmaße, Ruling R4): auch gelaufen offen, mit der Lücke; als Beispiel einer
    vollen Regel dient Z-TOL-1."""
    bericht = {"pruefungen": [
        {"id": "lesbarkeit", "regeln": ["Z-LES-1", "Z-LES-2"], "ok": None, "stand": {"Z-LES-1": None, "Z-LES-2": True}},
        {"id": "toleranzen", "regeln": ["Z-TOL-1"], "ok": True, "stand": {"Z-TOL-1": True}},
        {"id": "ansichten", "regeln": ["Z-ANS-1"], "ok": True, "stand": {"Z-ANS-1": True}}]}
    entschieden, offen = maschinell_entschieden(bericht, lade_regeln())
    assert "Z-TOL-1" in entschieden and "Z-LES-1" not in entschieden and "Z-ANS-1" not in entschieden
    assert "Z-LES-2" not in entschieden and any(o.startswith("Z-LES-2 (teilweise") for o in offen)
    assert any(o.startswith("Z-ANS-1 (teilweise") for o in offen)
    assert any(o.startswith("Z-LES-1") for o in offen)


def test_z_les_2_nicht_gelaufen_ist_offen():
    bericht = {"pruefungen": [{"id": "lesbarkeit", "regeln": ["Z-LES-1", "Z-LES-2"], "ok": None,
                               "stand": {"Z-LES-1": None, "Z-LES-2": None}, "hinweis": "kein PDF: …"}]}
    entschieden, offen = maschinell_entschieden(bericht, lade_regeln())
    assert "Z-LES-2" not in entschieden
    les2 = [o for o in offen if o.startswith("Z-LES-2")]
    # `teil` (Task 8): offen mit der Lücke und, bei Stand None, dem `hinweis` der Prüfung (Review I3)
    assert les2 and "teilweise" in les2[0] and "kein PDF" in les2[0]


def test_alter_bericht_ohne_stand_alles_offen():
    entschieden, offen = maschinell_entschieden(
        {"pruefungen": [{"id": "lesbarkeit", "regeln": ["Z-LES-1"], "ok": True}]}, lade_regeln())
    assert entschieden == [] and any("Z-LES-1" in o for o in offen)


def test_harter_mangel_zaehlt_als_entschieden():
    bericht = {"pruefungen": [{"id": "toleranzen", "regeln": ["Z-TOL-1"], "ok": False, "stand": {"Z-TOL-1": False}}]}
    entschieden, _ = maschinell_entschieden(bericht, lade_regeln())
    assert entschieden == ["Z-TOL-1"]


def test_auftrag_nennt_entschieden_offen_und_ausnahmen(tmp_path):
    zeichnung = tmp_path / "lauf-1" / "zeichnung"
    zeichnung.mkdir(parents=True)
    (zeichnung / "zeichnung.json").write_text(json.dumps({"lizenz": "swLicenseType_Full"}), encoding="utf-8")
    bericht = {"pdf": str(zeichnung / "a.pdf"), "png": str(zeichnung / "a.png"), "ist": {"sha256_slddrw": "abc"},
               "pruefungen": [{"id": "lesbarkeit", "regeln": ["Z-LES-1", "Z-LES-2"], "ok": None,
                               "stand": {"Z-LES-1": None, "Z-LES-2": True}},
                              {"id": "toleranzen", "regeln": ["Z-TOL-1"], "ok": True, "stand": {"Z-TOL-1": True}}]}
    text = zeichnungspruefer_auftrag(tmp_path / "a.yaml", 1, bericht)
    assert "Maschinell entschieden" in text and "Z-TOL-1" in text and "Z-LES-2 (teilweise" in text
    assert "Nicht oder nur teilweise maschinell geprüft" in text
    assert "Bekannte Ausnahmen (nie melden)" in text and "A-SCHRIFTFELD-EINGEPASST" in text
    assert "A-WASSERZEICHEN" not in text   # Vollversion: Wasserzeichen gilt nicht
    assert text.endswith("Antworte nur mit dem JSON-Urteil.")


def test_auftrag_ohne_uebergabe_ohne_wasserzeichen(tmp_path):
    bericht = {"pdf": str(tmp_path / "a.pdf"), "ist": {"sha256_slddrw": "abc"}, "pruefungen": []}
    text = zeichnungspruefer_auftrag(tmp_path / "a.yaml", 1, bericht)
    assert "A-WASSERZEICHEN" not in text and "A-SCHRIFTFELD-EINGEPASST" in text


def test_auftrag_nicht_vollversion_nennt_wasserzeichen(tmp_path):
    (tmp_path / "zeichnung.json").write_text(json.dumps({"lizenz": "swLicenseType_Educational"}), encoding="utf-8")
    bericht = {"pdf": str(tmp_path / "a.pdf"), "ist": {"sha256_slddrw": "abc"}, "pruefungen": []}
    assert "A-WASSERZEICHEN" in zeichnungspruefer_auftrag(tmp_path / "a.yaml", 1, bericht)


def test_pruefung_fehlt_im_bericht_ist_offen():
    entschieden, offen = maschinell_entschieden({"pruefungen": []}, lade_regeln())
    assert entschieden == []
    assert any(o.startswith("Z-TOL-1") and "Prüfung fehlt im Bericht" in o for o in offen)


def test_jede_katalogregel_genau_einmal():
    regeln = lade_regeln()
    bericht = {"pruefungen": [{"id": "lesbarkeit", "regeln": ["Z-LES-2"], "stand": {"Z-LES-2": True}}]}
    entschieden, offen = maschinell_entschieden(bericht, regeln)
    ids = entschieden + [o.split(" ")[0] for o in offen]
    assert sorted(ids) == sorted(r.id for r in regeln)


def test_hinweis_nur_bei_stand_none():
    bericht = {"pruefungen": [{"id": "ansichten", "regeln": ["Z-ANS-1"], "stand": {"Z-ANS-1": True}, "hinweis": "XYZ"}]}
    _, offen = maschinell_entschieden(bericht, lade_regeln())
    assert not any(o.startswith("Z-ANS-1") and "XYZ" in o for o in offen)


def test_lies_uebergabe_nur_ein_dict_sonst_none(tmp_path):
    """Abschluss-Review Minor 8: JSON, das kein Objekt ist (Liste, Zahl, null), ist keine Übergabe – `None`, kein Wurf."""
    from swki.durchlauf import lies_uebergabe

    pdf, spec = tmp_path / "t.pdf", tmp_path / "t.yaml"
    for inhalt, soll in (('{"meldungen": []}', {"meldungen": []}), ("[1, 2]", None), ("42", None), ("null", None),
                         ('"text"', None), ("{kaputt", None)):
        (tmp_path / "zeichnung.json").write_text(inhalt, encoding="utf-8")
        assert lies_uebergabe(pdf, spec, False) == soll, inhalt
    (tmp_path / "zeichnung.json").unlink()
    assert lies_uebergabe(pdf, spec, False) is None
