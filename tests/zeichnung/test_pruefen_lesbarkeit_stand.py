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
    monkeypatch.setattr(pruefen, "Z_LES_2_SCHARF", False)   # Task 12: Berichtsmodus ausdrücklich
    monkeypatch.setattr(pruefen, "pruefe_pdf", lambda pdf, ausschluss=None, **kw: [])
    pdf = tmp_path / "z.pdf"
    pdf.write_bytes(b"%PDF")
    assert les_regel() == "Z-LES-1"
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
    # Task 7: Z-LES-2 ist nur True, wenn auch die Geometrie lief – hier ein leeres, vollständig gelesenes Blatt
    from swki.zeichnung.ist import Ist
    p = pruefe_lesbarkeit(pdf, "A3quer", REGELN, ist=Ist("A3quer", "1:1", (), (), ()))
    assert p["ok"] is True and p["stand"] == {"Z-LES-1": True, "Z-LES-2": True}
    p = pruefe_lesbarkeit(pdf, "A3quer", REGELN)                       # ohne Ist: Geometrie nicht gelaufen
    assert p["ok"] is None and p["stand"]["Z-LES-2"] is None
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


# --- Grundsatz: eine Regel ist nur True, wenn ihr ganzer Prüfweg lief (Fix-Runde 1) ---------------------------------

def test_ansichten_einzelheit_ohne_pdf_z_ans_3_nicht_gelaufen():
    from swki.zeichnung.ist import Ist, IstAnsicht
    from swki.zeichnung.pruefen import pruefe_ansichten

    ist = Ist("A3", "1:1", (IstAnsicht("E", None, "einzelheit", "2:1", "B"),), (), ())
    p = pruefe_ansichten(ist, REGELN, None)
    assert p["stand"] == {"Z-ANS-1": True, "Z-ANS-2": True, "Z-ANS-3": None} and p["ok"] is None


def test_ansichten_einzelheit_ohne_daten_z_ans_3_nicht_gelaufen():
    from swki.zeichnung.ist import Ist, IstAnsicht
    from swki.zeichnung.pruefen import pruefe_ansichten

    ist = Ist("A3", "1:1", (IstAnsicht("E", None, "einzelheit", "2:1", None),), (), ())
    p = pruefe_ansichten(ist, REGELN, [("x", (0, 0, 1, 1))])
    assert p["stand"]["Z-ANS-3"] is None and p["stand"]["Z-ANS-1"] is True


def test_ansichten_ohne_einzelheit_alles_true():
    from swki.zeichnung.ist import Ist, IstAnsicht
    from swki.zeichnung.pruefen import pruefe_ansichten

    p = pruefe_ansichten(Ist("A3", "1:1", (IstAnsicht("h", None, "ansicht", "1:1", None),), (), ()), REGELN, None)
    assert p["stand"] == {"Z-ANS-1": True, "Z-ANS-2": True, "Z-ANS-3": True}


def test_sammelangaben_krampe_ohne_pdf_z_sam_8_nicht_gelaufen():
    from swki.zeichnung.ist import Ist
    from swki.zeichnung.pruefen import pruefe_sammelangaben
    from swki.zeichnung import formatsatz as fs

    spec = {"zeichnungshinweise": ["Innenkanten R ≤ 1"]}
    p = pruefe_sammelangaben(Ist("A3quer", "1:1", (), (), ()), spec, REGELN, fs.satz("krampe"), None)
    assert p["ok"] is None and p["stand"]["Z-SAM-8"] is None and "kein PDF" in p["hinweis"]


def test_hinweise_im_pdf_ohne_pdf_nur_z_sam_8_nicht_gelaufen():
    """Das Hinweis-Teilstück allein (ohne Felder-Pfad): Grund steht im `hinweis`, nur Z-SAM-8 ist None."""
    from swki.zeichnung.ist import Ist
    from swki.zeichnung.pruefen import _hinweise_im_pdf

    maengel, grund = _hinweise_im_pdf({"zeichnungshinweise": ["x"]}, REGELN, None, pruefen.fs.SW_STANDARD, "A3quer")
    assert maengel == [] and "kein PDF" in grund


def test_katalog_teil_bei_dre_1_und_tol_3():
    from swki.zeichnung.regeln import regel

    for i in ("Z-DRE-1", "Z-TOL-3"):
        assert regel(REGELN, i).abdeckung == "teil" and regel(REGELN, i).abdeckung_luecke
