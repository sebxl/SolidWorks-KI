"""Zeichnungshinweise (Fertigungsanforderung, Nutzer 29.11.2026): Spec-Feld `zeichnungshinweise`, Prüfsumme, Platz in der
Bemerkung des Firmen-Schriftfelds, Notiz über dem Schriftfeld, Zeile im Band (SW-Rückfall), Prüfung Z-SAM-8 – ohne
SolidWorks."""

from pathlib import Path

import pytest
import yaml

from swki.spec.freigabe import pruefsumme
from swki.spec.laden import schema_befunde
from swki.zeichnung import formatsatz as fs
from swki.zeichnung import sammelfeld
from swki.zeichnung.ist import Ist
from swki.zeichnung.pruefen import MELDUNG_REGEL, pruefe_sammelangaben, soll_luecken
from swki.zeichnung.regeln import lade_regeln, regel
from swki.zeichnung.toleranzangaben import (hinweise_als_notiz, hinweise_in_bemerkung, sammel_regeln, sammelangaben,
                                            schriftfeld_soll, schriftfeld_werte, zeichnungshinweise)

REF = Path(__file__).parents[1] / "referenz"
REGELN = lade_regeln()
ECKE = (410, 10)
HINWEIS = "Innenkanten R ≤ 1"
_GOTHIC = Path(r"C:\Windows\Fonts\Gothic.ttf")


def _lochbild() -> dict:
    return yaml.safe_load((REF / "zeichnung" / "lochbild_z.yaml").read_text(encoding="utf-8"))


def _buchse() -> dict:
    return yaml.safe_load((REF / "zeichnung" / "buchse_z.yaml").read_text(encoding="utf-8"))


# --- Spec und Freigabe ----------------------------------------------------------------------------------------------


def test_schema_nimmt_hinweise():
    assert schema_befunde(_lochbild()) == []


@pytest.mark.parametrize("wert", [[], [""], ["   "], ["zwei\nZeilen"], [1], "Innenkanten R ≤ 1"])
def test_schema_lehnt_ungueltige_hinweise_ab(wert):
    assert schema_befunde({**_lochbild(), "zeichnungshinweise": wert})


BUCHSE_Z_HASH = "18c6969f92bc3bd6416046489eb08d8eba54cea0f9cd46cfe209835ceeb8930b"  # wie test_freigabe_anforderungen


def test_pruefsumme_nur_wenn_vorhanden():
    """Anforderung: ein Hinweis ändert die Summe; ohne Feld bleibt jede alte Freigabe gültig (fester Hash)."""
    spec = _buchse()
    assert pruefsumme(spec) == BUCHSE_Z_HASH
    assert pruefsumme({**spec, "zeichnungshinweise": [HINWEIS]}) != BUCHSE_Z_HASH
    assert pruefsumme({**spec, "zeichnungshinweise": [HINWEIS]}) != pruefsumme({**spec, "zeichnungshinweise": ["R ≤ 2"]})


# --- Breite und Platz -----------------------------------------------------------------------------------------------


def test_textbreite_wie_live_gemessen():
    """Kalibrierung: die Bemerkung „ISO 8015:2011; Zeichnung maßgebend“ maß live 62,1 mm (2,5 mm Schrift)."""
    assert fs.textbreite_mm("ISO 8015:2011; Zeichnung maßgebend", 2.5) == pytest.approx(62.1, abs=0.1)
    assert fs.textbreite_mm("…", 3) == fs.textbreite_mm("⌀", 3) == pytest.approx(4.0)   # unbekannt: 1 em


@pytest.mark.skipif(not _GOTHIC.exists(), reason="Century Gothic (Schrift des Krampe-Formats) fehlt")
@pytest.mark.parametrize("text", ["ISO 8015:2011; Zeichnung maßgebend; Innenkanten R ≤ 1", "Einsatzhärten (930 °C, 4 h)",
                                  "Rund EN 10060, blank", "Ø55 h11 ±0,02 × 45°"])
def test_textbreite_wie_pymupdf(text):
    import pymupdf
    pt = 25.4 / 72
    soll = pymupdf.Font(fontfile=str(_GOTHIC)).text_length(text, fontsize=2.5 * 4 / 3 / pt) * pt
    assert fs.textbreite_mm(text, 2.5) == pytest.approx(soll, abs=0.05)


def test_hinweis_passt_nicht_in_die_bemerkung():
    """„falls Platz“ heißt ohne Verkleinerung: die Bemerkung belegt 62,1 von 67,5 mm, „Innenkanten R ≤ 1“ kommt als
    Notiz über das Schriftfeld."""
    spec = _lochbild()
    assert zeichnungshinweise(spec) == [HINWEIS]
    assert not hinweise_in_bemerkung(spec) and hinweise_als_notiz(spec) == [HINWEIS]
    assert schriftfeld_werte(spec)["Bemerkung"] == "ISO 8015:2011; Zeichnung maßgebend"
    assert not [x for x in schriftfeld_soll(spec) if x[0] == "Z-SAM-8"]


def test_kurzer_hinweis_steht_in_der_bemerkung():
    spec = {**_lochbild(), "zeichnungshinweise": ["X"]}
    assert hinweise_in_bemerkung(spec) and hinweise_als_notiz(spec) == []
    assert schriftfeld_werte(spec)["Bemerkung"] == "ISO 8015:2011; Zeichnung maßgebend; X"
    assert ("Z-SAM-8", "Bemerkung", "X") in schriftfeld_soll(spec)


def test_ohne_hinweise_wie_bisher():
    spec = _buchse()
    assert zeichnungshinweise(spec) == [] and hinweise_als_notiz(spec) == [] and not hinweise_in_bemerkung(spec)
    assert sammelangaben(spec)[-1].startswith("Halbzeug") and "Z-SAM-8" not in sammel_regeln(spec)


def test_band_im_sw_rueckfall_mit_regel_je_zeile():
    spec = _lochbild()
    assert sammelangaben(spec)[-1] == HINWEIS
    assert sammel_regeln(spec) == ["Z-SAM-1", "Z-SAM-2", "Z-SAM-6", "Z-SAM-4", "Z-SAM-5", "Z-SAM-8"]
    assert len(sammel_regeln(spec)) == len(sammelangaben(spec))


def test_hinweisband_links_vom_logo():
    zeilen = sammelfeld.hinweis_zeilen([HINWEIS], fs.KRAMPE)
    assert zeilen == [HINWEIS]
    band = sammelfeld.hinweisband("A3quer", fs.KRAMPE, zeilen)
    assert band == (230, 73, 359, 80)              # über dem Schriftfeld (y 73), rechts bis zum Logo (x 359)
    assert sammelfeld.hinweisband_hoehe(2) == pytest.approx(11.55)
    assert sammelfeld.hinweisband("A3quer", fs.KRAMPE, []) is None
    lang = sammelfeld.hinweis_zeilen(["Wort " * 20], fs.KRAMPE)
    assert len(lang) == 2 and all(len(z) <= 51 for z in lang)


def test_hinweise_pruefen_am_pdf():
    band = (230, 73, 359, 80)
    assert sammelfeld.hinweise_pruefen([(HINWEIS, (231, 74, 271, 80))], [HINWEIS], band) == []
    [m] = sammelfeld.hinweise_pruefen([], [HINWEIS], band)
    assert m.startswith("ZEICHNUNGSHINWEIS_FEHLT")
    [m] = sammelfeld.hinweise_pruefen([(HINWEIS, (231, 100, 262, 103))], [HINWEIS], band)
    assert m.startswith("ZEICHNUNGSHINWEIS_UEBERLAUF")


# --- Prüfung Z-SAM-8 ------------------------------------------------------------------------------------------------


def _ist(format_="A3quer") -> Ist:
    return Ist(format_=format_, massstab=None, ansichten=(), masse=(), angaben=(), meldungen=())


def _felder_pdf(spec: dict, mit_hinweis: bool, lage=(231, 74, 271, 80)) -> list[tuple[str, tuple]]:
    """PDF-Texte: alle Soll-Felder im eigenen Feld, dazu (oder nicht) die Hinweisnotiz."""
    texte = []
    for eigenschaft, text in schriftfeld_werte(spec).items():
        x0, y0, _, _ = fs.absolut(fs.KRAMPE.feld(eigenschaft).zelle, ECKE)
        texte.append((text, (x0 + 1.5, y0 + 1, x0 + 2 + fs.textbreite_mm(text, 2.5), y0 + 4)))
    return texte + ([(HINWEIS, lage)] if mit_hinweis else [])


def _z_sam_8(p: dict) -> list[dict]:
    return [m for m in p["maengel"] if m["regel"] == "Z-SAM-8"]


def test_regel_z_sam_8_ist_projektregel():
    r = regel(REGELN, "Z-SAM-8")
    assert r.pruefung == "sammelangaben" and r.herkunft == "projekt" and "Nutzer 29.11.2026" in r.quelle
    assert r.art == "hart"


def test_pruefung_hinweis_im_pdf_krampe():
    spec = _lochbild()
    p = pruefe_sammelangaben(_ist(), spec, REGELN, fs.KRAMPE, _felder_pdf(spec, True))
    assert "Z-SAM-8" in p["regeln"] and _z_sam_8(p) == [], p["maengel"]
    p = pruefe_sammelangaben(_ist(), spec, REGELN, fs.KRAMPE, _felder_pdf(spec, False))
    [m] = _z_sam_8(p)
    assert "fehlt im PDF: Innenkanten R ≤ 1" in m["text"] and p["ok"] is False
    p = pruefe_sammelangaben(_ist(), spec, REGELN, fs.KRAMPE, _felder_pdf(spec, True, (100, 200, 131, 203)))
    [m] = _z_sam_8(p)
    assert "außerhalb des Bands" in m["text"]


def test_pruefung_ohne_pdf_nie_bestanden():
    p = pruefe_sammelangaben(_ist(), _lochbild(), REGELN, fs.KRAMPE, None)
    assert p["ok"] is None and "nicht geprüft" in p["hinweis"]


def test_meldungen_haben_regel():
    assert MELDUNG_REGEL["ZEICHNUNGSHINWEIS_FEHLT"] == ("sammelangaben", "Z-SAM-8")
    [l] = soll_luecken(["ZEICHNUNGSHINWEIS_NICHT_GESETZT: Innenkanten R ≤ 1 – InsertNote abgelehnt"])
    assert l["regel"] == "Z-SAM-8"
