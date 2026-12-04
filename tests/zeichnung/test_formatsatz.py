"""Z1.5 vorgezogen (Nutzer 28.11.2026 „Ja, in die Felder“): Krampe-Formatsatz, Feldabbildung, Einpassen, Feldprüfung
am PDF – ohne SolidWorks."""

import re
from collections import Counter
from pathlib import Path

import pytest
import yaml

from swki.zeichnung import formatsatz as fs
from swki.zeichnung.blatt import zeichenfeld
from swki.zeichnung.toleranzangaben import (SAMMEL_RAUHEIT, behandlungstext, halbzeugtext, sammelangaben,
                                            schriftfeld_soll, schriftfeld_werte)

BUCHSE_Z = {
    "name": "BuchseZ", "material": "1.7131", "eigenschaften": {"Benennung": "Führungsbuchse"},
    "behandlung": [{"art": "einsatzhaerten", "haerte": {"wert": 60, "plus": 2, "minus": 2, "verfahren": "HRC"},
                    "tiefe": {"art": "CHD", "wert": 0.8, "plus": 0.4, "minus": 0, "grenzhaerte": "550 HV1"},
                    "zustand": "fertigteil"}],
    "halbzeug": {"art": "rund", "norm": "EN 10060", "masse": "55"},
}
SPANNPLATTE_Z = {"name": "SpannplatteZ", "material": "1.0503", "eigenschaften": {"Benennung": "Spannplatte"},
                 "halbzeug": {"art": "flach", "norm": "EN 10058", "masse": "120 x 20"}}
ECKE = (410, 10)   # rechte untere Ecke des Zeichenfelds A3 quer


def test_krampe_geometrie_am_pdf_vermessen():
    assert fs.KRAMPE.schriftfeld_mm == (180, 63)
    assert zeichenfeld("A3quer") == (20, 10, 410, 287)   # Krampe-Rahmen wie ISO 5457 (Vorschau-PDF)
    assert fs.absolut(fs.KRAMPE.logo, ECKE) == (359, 73, 410, 96)   # Bild 359–409 × 73,9–95,8
    assert fs.absolut(fs.KRAMPE.feld("Allgemeintoleranz").zelle, ECKE) == (230, 64, 270, 73)
    assert fs.absolut(fs.KRAMPE.feld("Benennung").zelle, ECKE) == (310, 19, 410, 37)
    assert fs.KRAMPE.sammel_in_feldern and not fs.SW_STANDARD.sammel_in_feldern
    assert fs.satz(None) is fs.SW_STANDARD and fs.satz("krampe", ("A3quer",)).formate == ("A3quer",)
    with pytest.raises(KeyError):
        fs.satz("unbekannt")


def test_feldabbildung_buchse():
    w = schriftfeld_werte(BUCHSE_Z)
    assert w == {
        "Benennung": "Führungsbuchse", "Zeichnungsnummer": "BuchseZ", "Konstrukteur": "swki",
        "Allgemeintoleranz": "ISO 2768-m", "Oberflächengüte": "Ra 3,2", "Werkstückkanten": "−0,1 … −0,3",
        "Bemerkung": "ISO 8015:2011; Zeichnung maßgebend",
        "Wärmebehandlung": "Einsatzhärten", "Härte": "60 ± 2 HRC",
        "Härtetiefe": "CHD 0,8 +0,4",
        "Halbzeug": "Rund EN 10060", "Rohmaß": "Ø55",
        "Material": "1.7131",   # Werkstoff (Plan 2026-12-04 Punkt 7): `material`, kein `werkstoff`
    }
    assert w["Oberflächengüte"] == SAMMEL_RAUHEIT


def test_feldabbildung_spannplatte_ohne_behandlung():
    w = schriftfeld_werte(SPANNPLATTE_Z)
    assert w["Halbzeug"] == "Flach EN 10058" and w["Rohmaß"] == "120 × 20"
    assert not {"Wärmebehandlung", "Härte", "Härtetiefe", "Oberflächenbehandlung"} & set(w)
    assert schriftfeld_werte({"name": "X", "eigenschaften": {"Zeichnungsnummer": "Z-1"}})["Zeichnungsnummer"] == "Z-1"


def _woerter(text: str) -> Counter:
    return Counter(w for w in re.split(r"[\s,;]+", text) if w)


@pytest.mark.parametrize("b", [
    BUCHSE_Z["behandlung"][0],
    {"art": "haerten_anlassen", "haerte": {"wert": 58, "plus": 2, "minus": 1, "verfahren": "HRC"},
     "kernhaerte": {"wert": 30, "verfahren": "HRC"}, "zustand": "vor_schleifen"},
    {"art": "nitrieren", "haerte": {"wert": 800, "verfahren": "HV3"},
     "tiefe": {"art": "NHD", "wert": 0.2, "grenzhaerte": "HV0,5"}},
    {"art": "verzinken", "schicht": {"norm": "ISO 19598", "bezeichnung": "Fe//Zn8//Cn//T0"}},
    {"art": "hartanodisieren", "haerte": {"wert": 400, "verfahren": "HV0,05"}},
])
def test_behandlung_vollstaendig_in_feldern(b):
    """Jeder Bestandteil der Sammelzeile landet in genau einem Feld (Advisor: Kernhärte, vor dem Schleifen, Schicht)."""
    spec = {"name": "T", "behandlung": [b]}
    felder = {k: v for k, v in schriftfeld_werte(spec).items()
              if k in ("Wärmebehandlung", "Härte", "Härtetiefe", "Oberflächenbehandlung")}
    zusammen = sum((_woerter(v) for v in felder.values()), Counter())
    assert zusammen == _woerter(behandlungstext(b)), (felder, behandlungstext(b))


def test_zwei_behandlungen_je_feld_mit_semikolon():
    spec = {"name": "T", "behandlung": [{"art": "haerten_anlassen", "haerte": {"wert": 58, "verfahren": "HRC"}},
                                        {"art": "bruenieren"}]}
    w = schriftfeld_werte(spec)
    assert w["Wärmebehandlung"] == "Härten + Anlassen" and w["Oberflächenbehandlung"] == "Brünieren"
    assert w["Härte"] == "≥ 58 HRC"


def test_halbzeug_vollstaendig_in_feldern():
    h = {"art": "rund", "norm": "EN 10060", "masse": "55", "toleranz": "h11", "zustand": "blank"}
    w = schriftfeld_werte({"name": "T", "halbzeug": h})
    assert w["Halbzeug"] == "Rund EN 10060, blank" and w["Rohmaß"] == "Ø55 h11"
    ohne = halbzeugtext(h).removeprefix("Halbzeug: ").replace("–", "")
    assert _woerter(w["Halbzeug"] + " " + w["Rohmaß"].removeprefix("Ø")) == _woerter(ohne)


def test_soll_deckt_alle_sammelangaben():
    """Jede Sammelzeile (Band im Rückfall) hat im Formatsatz Krampe ihr Feld; Regeln wie im Band."""
    soll = schriftfeld_soll(BUCHSE_Z)
    regeln = {r for r, _, _ in soll}
    assert {"Z-SAM-1", "Z-SAM-2", "Z-SAM-4", "Z-SAM-5", "Z-SAM-6", "Z-SAM-7", "Z-SCH-1"} <= regeln
    assert all(fs.KRAMPE.feld(e) for _, e, _ in soll), soll
    assert len(sammelangaben(BUCHSE_Z)) == 6   # 4 feste Zeilen, Behandlung, Halbzeug
    texte = [t for _, _, t in soll]
    assert "ISO 8015:2011" in texte and "Zeichnung maßgebend" in texte
    # im Band dieselben Werte, mit Vorsatz (dort fehlt die Feldbeschriftung)
    assert "Tolerierung ISO 8015:2011" in sammelangaben(BUCHSE_Z) and "Zeichnung maßgebend" in sammelangaben(BUCHSE_Z)


def test_einpassen():
    assert fs.einpassen(40, 3.5, 1.0, 50) == (3.5, 1.0, True)
    assert fs.einpassen(44.1, 3.5, 1.0, 37.8) == (3.0, 1.0, True)        # Allgemeintoleranz
    h, f, ok = fs.einpassen(90.7, 2.5, 1.0, 67.8)                           # Bemerkung (GetExtent)
    assert ok and f == 1.0 and h == 1.85
    h, f, ok = fs.einpassen(52.8, 2.5, 1.0, 27.8)                           # Härtetiefe: auch schmaler
    assert ok and h == fs.MIN_HOEHE_MM and fs.MIN_BREITE <= f < 1.0
    assert 52.8 * h / 2.5 * f <= 27.8
    assert fs.einpassen(200, 2.5, 1.0, 27.8) == (fs.MIN_HOEHE_MM, fs.MIN_BREITE, False)


def _zeile(text, x0, y0, x1, y1):
    return (text, (x0, y0, x1, y1))


def test_felder_pruefen_findet_wert_im_eigenen_feld():
    texte = [_zeile("Allgemeintoleranz", 231, 69.2, 252, 72.5), _zeile("ISO 2768-1:1989 – m", 231.5, 65, 263, 69.7),
             _zeile("Bemerkung", 341, 69.2, 354, 72.5),
             _zeile("Tolerierung ISO 8015:2011; Maßgebend ist die Zeichnung", 341.5, 65, 405, 68.9)]
    soll = [("Z-SAM-1", "Allgemeintoleranz", "ISO 2768-1:1989 – m"), ("Z-SAM-2", "Bemerkung", "Tolerierung ISO 8015:2011"),
            ("Z-SAM-4", "Bemerkung", "Maßgebend ist die Zeichnung")]
    assert fs.felder_pruefen(texte, soll, fs.KRAMPE, ECKE) == []


def test_felder_pruefen_kein_falsches_bestanden():
    # Wert im falschen Feld (Werkstückkanten statt Allgemeintoleranz), leeres Feld, Überlauf in das Nachbarfeld
    texte = [_zeile("ISO 2768-1:1989 – m", 301.5, 65, 330, 69.7),
             _zeile("Tolerierung ISO 8015:2011; Maßgebend ist die Zeichnung", 341.5, 65, 421.7, 68.9)]
    soll = [("Z-SAM-1", "Allgemeintoleranz", "ISO 2768-1:1989 – m"), ("Z-SAM-6", "Werkstückkanten", "−0,1 … −0,3"),
            ("Z-SAM-2", "Bemerkung", "Tolerierung ISO 8015:2011")]
    m = fs.felder_pruefen(texte, soll, fs.KRAMPE, ECKE)
    assert any(x.startswith("SCHRIFTFELD_WERT_FEHLT: Allgemeintoleranz") and x.endswith("(Z-SAM-1)") for x in m), m
    assert any(x.startswith("SCHRIFTFELD_WERT_FEHLT: Werkstückkanten") and "ISO 2768" in x for x in m), m
    assert any(x.startswith("SCHRIFTFELD_UEBERLAUF: Bemerkung") and x.endswith("(Z-SAM-2)") for x in m), m


def test_felder_pruefen_ganzer_feldtext():
    """Advisor: „Ø55“ steckt auch in „Ø550“ – mit `werte` muss der ganze Feldtext stimmen."""
    texte = [_zeile("Ø550", 341.5, 46.6, 352, 51)]
    soll = [("Z-SAM-5", "Rohmaß", "Ø55")]
    assert fs.felder_pruefen(texte, soll, fs.KRAMPE, ECKE) == []           # Teiltext allein: kein Befund
    m = fs.felder_pruefen(texte, soll, fs.KRAMPE, ECKE, {"Rohmaß": "Ø55"})
    assert len(m) == 1 and m[0].startswith("SCHRIFTFELD_WERT_FEHLT: Rohmaß") and "Ø550" in m[0], m
    assert m[0].endswith("(Z-SAM-5)")
    assert fs.felder_pruefen([_zeile("Ø55", 341.5, 46.6, 352, 51)], soll, fs.KRAMPE, ECKE, {"Rohmaß": "Ø55"}) == []


# Schrift der Feldnotizen im Krampe-Format (Live-PDF 28.11.2026, Century Gothic): Höhe in mm je Eigenschaft, sonst
# 2,5 mm; die Notiz beginnt 1,5 mm rechts der Feldkante (`fs.LUFT_MM` Abstand rechts)
_FELD_HOEHE_MM = {"Allgemeintoleranz": 3.5, "Oberflächengüte": 3.5, "Werkstückkanten": 3.5, "Material": 3.5,
                  "Rohmaß": 3.5, "Konstrukteur": 3.5, "Zeichnungsnummer": 3.5, "DateCompleted": 3.5, "Benennung": 5.0}
_GOTHIC = Path(r"C:\Windows\Fonts\Gothic.ttf")
_REF = Path(__file__).parents[1] / "referenz"


@pytest.mark.skipif(not _GOTHIC.exists(), reason="Century Gothic (Schrift des Krampe-Formats) fehlt")
@pytest.mark.parametrize("ref", ["zeichnung/buchse_z.yaml", "zeichnung/spannplatte_z.yaml", "buchse/buchse.yaml",
                                 "stil/spannplatte.yaml"])
def test_kurzform_passt_ohne_verkleinerung(ref):
    """Nutzer 28.11.2026 „Lieber kürzer schreiben“: bei den Referenzen braucht kein Feld das Einpassen. Breite mit der
    Schrift des Formats gemessen (pymupdf; am Live-PDF kalibriert: „ISO 2768-1:1989 – m“ 37,2 mm bei 2,95 mm Höhe)."""
    import pymupdf
    pt = 25.4 / 72
    schrift = pymupdf.Font(fontfile=str(_GOTHIC))
    spec = yaml.safe_load((_REF / ref).read_text(encoding="utf-8"))
    zu_breit = []
    for eigenschaft, text in schriftfeld_werte(spec).items():
        x0, _, x1, _ = fs.KRAMPE.feld(eigenschaft).zelle
        em_mm = _FELD_HOEHE_MM.get(eigenschaft, 2.5) * 4 / 3   # PDF-Schriftgröße = 4/3 der Höhe (3,5 → 4,67)
        breite = schrift.text_length(text, fontsize=em_mm / pt) * pt
        if breite > x1 - x0 - 1.5 - fs.LUFT_MM:
            zu_breit.append((eigenschaft, text, round(breite, 1), x1 - x0 - 1.5 - fs.LUFT_MM))
    assert not zu_breit, zu_breit
