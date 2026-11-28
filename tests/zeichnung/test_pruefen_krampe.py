"""Zeichnungsprüfung Z1.4 mit dem Formatsatz Krampe (Z1.5 vorgezogen, Nutzer 28.11.2026 „Ja, in die Felder“): die
Sammelangaben und Pflichtfelder stehen in den Feldern des Schriftfelds (PDF-Text je Zelle), kein Band, kein
Rauheitsfeld. Kein Fehlalarm, kein falsches „bestanden“."""

from dataclasses import replace

from swki.zeichnung import pruefen
from swki.zeichnung.formatsatz import KRAMPE, absolut
from swki.zeichnung.ist import IstAngabe
from swki.zeichnung.pruefen import (bewerte, pruefe_sammelangaben, pruefe_schriftfeld, sammelrauheit_symbole,
                                    soll_luecken)
from swki.zeichnung.regeln import lade_regeln
from swki.zeichnung.toleranzangaben import schriftfeld_werte
from tests.zeichnung.ist_bau import ideal_ist, plan_buchse_z, plan_spannplatte_z
from tests.zeichnung.test_massplan import _lade_ref
from swki.konfig import lade_standard

REGELN = lade_regeln()
STANDARD = lade_standard()
ECKE = (410, 10)


def _spec_bu():
    return _lade_ref("zeichnung/buchse_z.yaml")


def _spec_sp():
    return _lade_ref("zeichnung/spannplatte_z.yaml")


def _ohne_band(ist):
    """Ist einer Krampe-Zeichnung: keine Sammelnotizen und kein Rauheitsfeld auf dem Blatt."""
    return replace(ist, angaben=tuple(a for a in ist.angaben if a.lage is None))


def _zeile_im_feld(eigenschaft, text):
    x0, y0, _, _ = absolut(KRAMPE.feld(eigenschaft).zelle, ECKE)
    return (text, (x0 + 1.5, y0 + 1.0, x0 + 1.5 + 0.9 * len(text), y0 + 4.5))


def krampe_pdf(spec, ohne=(), anders=None, datum="28.11.2026", genehmigt=""):
    """PDF-Zeilen des Schriftfelds: Beschriftungen, Aufdrucke und die Werte aus `schriftfeld_werte`."""
    zeilen = []
    for f in KRAMPE.felder:
        x0, y0, x1, y1 = absolut(f.zelle, ECKE)
        if f.beschriftung:
            zeilen.append((f.beschriftung, (x0 + 1.0, y1 - 3.8, x0 + 1.0 + 1.2 * len(f.beschriftung), y1 - 0.5)))
        if f.fest:
            zeilen.append((f.fest, (x0 + 1.5, y0 + 1.0, x0 + 1.5 + len(f.fest), y0 + 4.5)))
    zeilen.append(("1/1", (395.5, 10.0, 402.7, 16.4)))
    werte = {**schriftfeld_werte(spec), "DateCompleted": datum, **(anders or {})}
    if genehmigt:
        werte["Geprüft von"] = genehmigt
    zeilen += [_zeile_im_feld(e, w) for e, w in werte.items() if e not in ohne and w]
    return zeilen


def _ist_bu():
    return _ohne_band(ideal_ist(plan_buchse_z(), spec=_spec_bu()))


def test_krampe_sammelangaben_in_den_feldern_bestanden():
    p = pruefe_sammelangaben(_ist_bu(), _spec_bu(), REGELN, KRAMPE, krampe_pdf(_spec_bu()))
    assert p["ok"] is True, p["maengel"]


def test_krampe_ohne_pdf_nicht_geprueft():
    p = pruefe_sammelangaben(_ist_bu(), _spec_bu(), REGELN, KRAMPE, None)
    assert p["ok"] is None and "kein PDF" in p["hinweis"]


def test_krampe_feld_leer_oder_falsch_ist_mangel_der_regel():
    spec = _spec_bu()
    p = pruefe_sammelangaben(_ist_bu(), spec, REGELN, KRAMPE,
                             krampe_pdf(spec, ohne=("Allgemeintoleranz", "Härtetiefe"),
                                        anders={"Bemerkung": "ISO 8015:2011"}))
    assert p["ok"] is False
    assert {m["regel"] for m in p["maengel"]} == {"Z-SAM-1", "Z-SAM-4", "Z-SAM-5"}, p["maengel"]


def test_krampe_wert_im_falschen_feld_zaehlt_nicht():
    spec = _spec_bu()
    zeilen = krampe_pdf(spec, ohne=("Allgemeintoleranz",)) + [_zeile_im_feld("Werkstückkanten", "ISO 2768-m:1989")]
    p = pruefe_sammelangaben(_ist_bu(), spec, REGELN, KRAMPE, zeilen)
    assert "Z-SAM-1" in {m["regel"] for m in p["maengel"]}


def test_krampe_verbotenes_2768_k_im_feld():
    spec = _spec_bu()
    p = pruefe_sammelangaben(_ist_bu(), spec, REGELN, KRAMPE,
                             krampe_pdf(spec, anders={"Allgemeintoleranz": "ISO 2768-mK"}))
    assert {"Z-SAM-1", "Z-SAM-3"} <= {m["regel"] for m in p["maengel"]}
    p = pruefe_sammelangaben(_ist_bu(), spec, REGELN, KRAMPE,
                             krampe_pdf(spec, anders={"Allgemeintoleranz": "ISO 2768-mK:1989"}))
    assert {"Z-SAM-1", "Z-SAM-3"} <= {m["regel"] for m in p["maengel"]}


def test_krampe_kurzform_im_feld_kein_z_sam_3():
    """Die Kurzform „ISO 2768-m:1989“ im Feld (Nutzer 28.11.2026) schlägt Z-SAM-3 nicht an."""
    spec = _spec_bu()
    zeilen = krampe_pdf(spec)
    assert any(t == "ISO 2768-m:1989" for t, _ in zeilen), zeilen
    p = pruefe_sammelangaben(_ist_bu(), spec, REGELN, KRAMPE, zeilen)
    assert "Z-SAM-3" not in {m["regel"] for m in p["maengel"]} and p["ok"] is True, p["maengel"]


def test_krampe_freies_rauheitssymbol_ist_keine_sammelrauheit():
    ist = replace(_ist_bu(), angaben=_ist_bu().angaben + (
        IstAngabe("rauheit", "Blatt1", "Ra 3,2", None, None, (), lage=(380.0, 80.0)),))
    assert sammelrauheit_symbole(ist, _spec_bu(), KRAMPE) == []


def test_krampe_schriftfeld_pflichtfelder():
    spec = _spec_bu()
    p = pruefe_schriftfeld(_ist_bu(), STANDARD, REGELN, krampe_pdf(spec), KRAMPE, spec)
    assert p["maengel"] == [] and p["ok"] is True, p
    p = pruefe_schriftfeld(_ist_bu(), STANDARD, REGELN, krampe_pdf(spec, ohne=("Benennung",), datum=""), KRAMPE, spec)
    assert [(m["regel"], m["merkmal"]) for m in p["maengel"]] == [("Z-SCH-1", "Benennung"),
                                                                  ("Z-SCH-1", "Ausgabedatum")]
    p = pruefe_schriftfeld(_ist_bu(), STANDARD, REGELN, krampe_pdf(spec, genehmigt="Meier"), KRAMPE, spec)
    assert [m["regel"] for m in p["maengel"]] == ["Z-SCH-2"]
    assert pruefe_schriftfeld(_ist_bu(), STANDARD, REGELN, None, KRAMPE, spec)["ok"] is None


def test_krampe_benennung_als_teil_der_zeichnungsnummer_zaehlt_nicht():
    spec = _spec_sp()   # Benennung „Spannplatte“, Zeichnungsnummer „SpannplatteZ“
    zeilen = krampe_pdf(spec, ohne=("Benennung",))
    ist = _ohne_band(ideal_ist(plan_spannplatte_z(), spec=spec))
    p = pruefe_schriftfeld(ist, STANDARD, REGELN, zeilen, KRAMPE, spec)
    assert [m["merkmal"] for m in p["maengel"]] == ["Benennung"]


def test_bewerte_mit_formatsatz_krampe(monkeypatch, tmp_path):
    spec = _spec_bu()
    monkeypatch.setattr(pruefen, "pruefe_pdf", lambda pdf, ausschluss=None, **kw: [])
    monkeypatch.setattr(pruefen, "texte", lambda pdf: krampe_pdf(spec))
    pdf = tmp_path / "z.pdf"
    pdf.write_bytes(b"%PDF")
    u = bewerte(_ist_bu(), plan_buchse_z(), spec, STANDARD, REGELN, pdf=pdf, formatsatz="krampe")
    p = {x["id"]: x for x in u["pruefungen"]}
    assert p["sammelangaben"]["ok"] is True and p["schriftfeld"]["ok"] is True, u["maengel"]
    # dieselbe Zeichnung gegen den SW-Rückfall: Band fehlt → kein falsches „bestanden“
    assert bewerte(_ist_bu(), plan_buchse_z(), spec, STANDARD, REGELN, pdf=pdf)["bestanden"] is False


def test_meldungen_des_schriftfelds_nach_regel():
    m = soll_luecken([
        "SCHRIFTFELD_WERT_FEHLT: Allgemeintoleranz – „ISO 2768-1:1989 – m“ nicht im Feld „Allgemeintoleranz“, das "
        "Feld ist leer (Z-SAM-1)",
        "SCHRIFTFELD_UEBERLAUF: Härtetiefe – „CHD …“ ragt aus dem Feld (Z-SAM-5)",
        "SCHRIFTFELD_EIGENSCHAFT_FEHLT: Benennung – Lauf vor dem 28.11.2026 gebaut",
        "SCHRIFTFELD_WERT_FEHLT: Benennung – „X“ nicht im Feld (Z-SCH-1)",
        "FORMAT_ERSATZ: A4 → A3quer", "SCHRIFTFELD_EINGEPASST: Bemerkung 2,5 → 2 mm"])
    assert [(x["pruefung"], x["regel"], x["merkmal"]) for x in m] == [
        ("sammelangaben", "Z-SAM-1", "Allgemeintoleranz"), ("sammelangaben", "Z-SAM-5", "Härtetiefe"),
        ("schriftfeld", "Z-SCH-1", "Benennung"), ("schriftfeld", "Z-SCH-1", "Benennung")]


def test_krampe_zusatztext_im_feld_ist_mangel():
    spec = _spec_bu()
    p = pruefe_sammelangaben(_ist_bu(), spec, REGELN, KRAMPE, krampe_pdf(spec, anders={"Rohmaß": "Ø550"}))
    assert p["ok"] is False and [m["merkmal"] for m in p["maengel"]] == ["Rohmaß"], p["maengel"]
