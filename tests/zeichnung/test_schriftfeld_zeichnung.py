"""Plan 2026-12-04 Aufgabe B, Punkte 6–8 (ohne SolidWorks): kurze Zeichnungsnummer (`zeichnungsnummer`, Rückfall ohne
Auftragspräfix), Werkstoffname aus der Spec (`werkstoff`, Rückfall `material` mit Meldung bei Bibliothekszusatz), beide
als Anforderung in der Prüfsumme nur wenn vorhanden; im Krampe-Format zeigt die Zeichnung Zeichnungsnummer, Werkstoff und
Ausgabedatum selbst (Feldnotiz auf die Zeichnungseigenschaft umgehängt, das Teil bleibt unverändert); Vorlagenreste der
Krampe-Vorlage („Zeichnungsstatus = Freigegeben“, „Brennfläche“, „Kunde“ …) entfallen, ein Status „Freigegeben“ ist ein
Mangel Z-SCH-2."""

import re
import time
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from swki.konfig import lade_standard
from swki.spec.freigabe import pruefsumme
from swki.spec.laden import schema_befunde
from swki.zeichnung import formatsatz as fs
from swki.zeichnung import zeichnen as z
from swki.zeichnung.pruefen import NUR_BERICHT, pruefe_sammelangaben, pruefe_schriftfeld, soll_luecken
from swki.zeichnung.regeln import lade_regeln
from swki.zeichnung.toleranzangaben import (ZEICHNUNG_FELDER, ohne_auftragspraefix, schriftfeld_soll,
                                            schriftfeld_werte, werkstoff, werkstoff_meldungen, zeichnungsnummer)
from tests.zeichnung.ist_bau import ideal_ist, plan_buchse_z
from tests.zeichnung.test_pruefen_krampe import _ist_bu, _spec_bu, _zeile_im_feld, krampe_pdf
from tests.zeichnung.test_zeichnungshinweise import BUCHSE_Z_HASH

REF = Path(__file__).parents[1] / "referenz"
REGELN = lade_regeln()
STANDARD = lade_standard()
HALTER = "AP68-Pruefstation_Kamerahalter_Rev2"


def _buchse() -> dict:
    return yaml.safe_load((REF / "zeichnung" / "buchse_z.yaml").read_text(encoding="utf-8"))


# --- 6: Zeichnungsnummer --------------------------------------------------------------------------------------------


def test_zeichnungsnummer_vorrang():
    """Spec-Feld vor der Eigenschaft `Zeichnungsnummer` (alter Weg) vor dem kurzen Namen."""
    spec = {"name": HALTER, "eigenschaften": {"Zeichnungsnummer": "Z-1"}}
    assert zeichnungsnummer({**spec, "zeichnungsnummer": "AP68-KH-R2"}, "AP68-Pruefstation-Rev2") == "AP68-KH-R2"
    assert zeichnungsnummer(spec, "AP68-Pruefstation-Rev2") == "Z-1"
    assert zeichnungsnummer({"name": HALTER}, "AP68-Pruefstation-Rev2") == "Kamerahalter_Rev2"
    assert zeichnungsnummer({"name": "BuchseZ"}) == "BuchseZ"


@pytest.mark.parametrize(("name", "auftrag", "kurz"), [
    (HALTER, "AP68-Pruefstation-Rev2", "Kamerahalter_Rev2"),   # Teil aus dem Lauf des alten Auftrags übernommen
    (HALTER, "AP68-Pruefstation", "Kamerahalter_Rev2"),
    (HALTER, "Z1-URSPRUNG-PRUEFSTATION", HALTER),              # anderer Auftrag: nichts abschneiden
    (HALTER, "ap68-pruefstation-rev2", HALTER),                # dateiname schreibt den Auftrag wörtlich
    (HALTER, "AP68-PruefstationX", HALTER),                    # Präfix nur an einer Wortgrenze
    (HALTER, "", HALTER),
    ("Formplatte_DS", "Formplatte", "Formplatte_DS"),          # Präfix ohne Bindestrich ist ein Namensteil
    ("Formplatte_DS", "formplatte", "Formplatte_DS"),
    ("Anschlag_Neu", "bestand", "Anschlag_Neu"),
    ("Lagerdeckel_Rev", "bestand", "Lagerdeckel_Rev"),
    ("BuchseZ", "zeichnung", "BuchseZ"),
    ("AP68-Pruefstation", "AP68-Pruefstation-Rev2", "AP68-Pruefstation"),   # nie leer
])
def test_name_ohne_auftragspraefix(name, auftrag, kurz):
    assert ohne_auftragspraefix(name, auftrag) == kurz


def test_zeichnungsname_ist_die_zeichnungsnummer():
    """Datei und PDF heißen wie die Zeichnungsnummer (Nutzer 17.11.2026)."""
    assert z.zeichnungsname({"name": HALTER, "zeichnungsnummer": "AP68-KH-R2"}) == "AP68-KH-R2"
    assert z.zeichnungsname({"name": HALTER}, "AP68-Pruefstation-Rev2") == "Kamerahalter_Rev2"
    assert z.zeichnungsname({"name": "Buchse"}) == "Buchse"


def test_soll_zeichnungsnummer_mit_auftrag():
    soll = {e: t for r, e, t in schriftfeld_soll({"name": HALTER}, "AP68-Pruefstation-Rev2") if r == "Z-SCH-1"}
    assert soll["Zeichnungsnummer"] == "Kamerahalter_Rev2"
    assert schriftfeld_werte({"name": HALTER, "zeichnungsnummer": "AP68-KH-R2"})["Zeichnungsnummer"] == "AP68-KH-R2"


def test_zeichnungsnummer_lang_gemeldet():
    assert z.zeichnungsnummer_meldungen({"name": HALTER, "zeichnungsnummer": "AP68-KH-R2"}, "", fs.KRAMPE) == []
    m = z.zeichnungsnummer_meldungen({"name": HALTER}, "AP68-Pruefstation-Rev2", fs.KRAMPE)
    assert len(m) == 1 and m[0].startswith("ZEICHNUNGSNUMMER_LANG: „Kamerahalter_Rev2“") and "zeichnungsnummer" in m[0]
    assert z.zeichnungsnummer_meldungen({"name": HALTER}, "", fs.SW_STANDARD) == []   # Rückfall: kein Feld


# --- 7: Werkstoff ---------------------------------------------------------------------------------------------------


def test_werkstoff_aus_spec_sonst_material():
    assert werkstoff({"material": "6061-T6 (SS)", "werkstoff": "EN AW-6061-T6"}) == "EN AW-6061-T6"
    assert werkstoff({"material": "1.7131"}) == "1.7131"
    assert werkstoff({}) == ""


def test_werkstoff_mit_bibliothekszusatz_gemeldet():
    m = werkstoff_meldungen({"material": "6061-T6 (SS)"})
    assert len(m) == 1 and m[0].startswith("WERKSTOFF_BIBLIOTHEKSNAME: ") and "6061-T6 (SS)" in m[0] and "werkstoff" in m[0]
    assert werkstoff_meldungen({"material": "6061-T6 (SS)", "werkstoff": "EN AW-6061-T6"}) == []
    assert werkstoff_meldungen({"material": "1.7131"}) == [] and werkstoff_meldungen({}) == []
    assert "WERKSTOFF_BIBLIOTHEKSNAME" in NUR_BERICHT and "ZEICHNUNGSNUMMER_LANG" in NUR_BERICHT


def test_werkstoff_im_soll_und_in_den_feldwerten():
    spec = {"name": "X", "material": "6061-T6 (SS)", "werkstoff": "EN AW-6061-T6"}
    assert ("Z-SAM-5", "Material", "EN AW-6061-T6") in schriftfeld_soll(spec)
    assert schriftfeld_werte(spec)["Material"] == "EN AW-6061-T6"
    assert schriftfeld_werte({"name": "X", "material": "1.0503"})["Material"] == "1.0503"
    assert "Material" not in schriftfeld_werte({"name": "X"})
    assert fs.KRAMPE.feld("Material").beschriftung == "Werkstoff"


def test_werkstoff_falsch_im_feld_ist_mangel():
    spec = {**_spec_bu(), "werkstoff": "16MnCr5"}
    p = pruefe_sammelangaben(_ist_bu(), spec, REGELN, fs.KRAMPE, krampe_pdf(spec))
    assert p["ok"] is True, p["maengel"]
    p = pruefe_sammelangaben(_ist_bu(), spec, REGELN, fs.KRAMPE, krampe_pdf(spec, anders={"Material": "1.7131"}))
    assert [(m["regel"], m["merkmal"]) for m in p["maengel"]] == [("Z-SAM-5", "Material")], p["maengel"]


# --- Schema und Prüfsumme (wie zeichnungshinweise) -------------------------------------------------------------------


def test_schema_nimmt_die_felder():
    assert schema_befunde({**_buchse(), "zeichnungsnummer": "AP68-KH-R2", "werkstoff": "EN AW-6061-T6"}) == []


@pytest.mark.parametrize(("feld", "wert"), [
    ("zeichnungsnummer", ""), ("zeichnungsnummer", "A/B"), ("zeichnungsnummer", "zwei Worte"),
    ("zeichnungsnummer", "x" * 41), ("zeichnungsnummer", 12), ("werkstoff", ""), ("werkstoff", " "),
    ("werkstoff", "a\nb"), ("werkstoff", "x" * 61)])
def test_schema_lehnt_ungueltige_werte_ab(feld, wert):
    assert schema_befunde({**_buchse(), feld: wert})


def test_pruefsumme_nur_wenn_vorhanden():
    spec = _buchse()
    assert pruefsumme(spec) == BUCHSE_Z_HASH
    for feld, wert in (("zeichnungsnummer", "Z-1"), ("werkstoff", "16MnCr5")):
        assert pruefsumme({**spec, feld: wert}) != BUCHSE_Z_HASH
    assert pruefsumme({**spec, "werkstoff": "A"}) != pruefsumme({**spec, "werkstoff": "B"})


# --- Zeichnung zeigt die Felder selbst (Teil bleibt unverändert) -----------------------------------------------------


class _Note:
    def __init__(self, link, haelt=True):
        self._link, self.haelt, self.nxt = link, haelt, None

    @property
    def PropertyLinkedText(self):
        return self._link

    @PropertyLinkedText.setter
    def PropertyLinkedText(self, wert):
        if self.haelt:
            self._link = wert

    @property
    def GetNext(self):
        return self.nxt


class _CPM:
    def __init__(self, werte):
        self.werte = dict(werte)

    def Delete2(self, name):
        return 0 if self.werte.pop(name, None) is not None else 1

    @property
    def GetNames(self):
        return tuple(self.werte)


class _Drw:
    """Blattformat mit Notizen wie im Krampe-Format (Sonde 04.12.2026) und den Eigenschaften, die `SetupSheet5` aus
    der .slddrt mitbringt."""

    def __init__(self, links, eigenschaften=None, haelt=True):
        self.notizen = [_Note(t, haelt) for t in links]
        for a, b in zip(self.notizen, self.notizen[1:]):
            a.nxt = b
        self.modus = []
        self.cpm = _CPM(eigenschaften or {})
        cpm = self.cpm
        self.Extension = type("E", (), {"CustomPropertyManager": lambda s, k: cpm})()
        self.view = type("V", (), {"GetFirstNote": self.notizen[0] if self.notizen else None})()

    @property
    def GetFirstView(self):
        return self.view

    @property
    def EditTemplate(self):
        self.modus.append("template")

    @property
    def EditSheet(self):
        self.modus.append("sheet")


LINKS = ['$PRPSHEET:"Zeichnungsnummer"', '$PRPSHEET:"SW-Material"$PRPSHEET:"Material"', '$PRPSHEET:"Benennung"',
         '$PRPSHEET:"DateCompleted"', '$PRP:"SW-Sheet Scale"', "Zeichnungsnummer"]


def test_feldnotizen_auf_die_zeichnung_umgehaengt():
    drw = _Drw(LINKS)
    assert ZEICHNUNG_FELDER == ("Zeichnungsnummer", "Material", "DateCompleted")
    assert z._zeichnungsfelder_umhaengen(drw, fs.KRAMPE) == []
    assert [n.PropertyLinkedText for n in drw.notizen] == [
        '$PRP:"Zeichnungsnummer"', '$PRP:"Material"', '$PRPSHEET:"Benennung"', '$PRP:"DateCompleted"',
        '$PRP:"SW-Sheet Scale"', "Zeichnungsnummer"]
    assert drw.modus == ["template", "sheet"]
    rueckfall = _Drw(LINKS)
    assert z._zeichnungsfelder_umhaengen(rueckfall, fs.SW_STANDARD) == [] and rueckfall.modus == []


def test_feldnotiz_fehlt_oder_haelt_nicht_gemeldet():
    m = z._zeichnungsfelder_umhaengen(_Drw(['$PRPSHEET:"Benennung"']), fs.KRAMPE)
    assert [x.split(":")[0] for x in m] == ["SCHRIFTFELD_VERKNUEPFUNG"] * 3, m
    assert all(x.endswith("(Z-SCH-1)") for x in m)
    m = z._zeichnungsfelder_umhaengen(_Drw(LINKS, haelt=False), fs.KRAMPE)
    assert len(m) == 3 and all("SCHRIFTFELD_VERKNUEPFUNG: " in x for x in m), m


def test_vorlagenreste_entfallen():
    reste = {"Zeichnungsstatus": "Freigegeben", "Brennfläche": '$PRPSMODEL:"Brennfläche"', "Kunde": "KW",
             "Punch-ID": "01", "Auslenktyp": "3D Orbital", "Firmenname": "Krampe Werkzeuge GmbH & Co KG"}
    drw = _Drw([], reste)
    assert set(z._vorlagenreste_entfernen(drw, fs.KRAMPE)) == {"Zeichnungsstatus", "Brennfläche", "Kunde",
                                                                "Punch-ID", "Auslenktyp"}
    assert drw.cpm.werte == {"Firmenname": "Krampe Werkzeuge GmbH & Co KG"}
    assert z._vorlagenreste_entfernen(_Drw([], reste), fs.SW_STANDARD) == []


def test_zeichnungseigenschaften_nummer_werkstoff_datum():
    gesetzt = {}
    cpm = type("CPM", (), {"Add3": lambda s, n, t, w, o: gesetzt.__setitem__(n, w) or 1})()
    drw = type("D", (), {"Extension": type("E", (), {"CustomPropertyManager": lambda s, k: cpm})()})()
    z._eigenschaften(drw, {"name": HALTER, "material": "6061-T6 (SS)", "werkstoff": "EN AW-6061-T6"}, "A3quer", (1, 1),
                     "AP68-Pruefstation-Rev2")
    assert gesetzt["Zeichnungsnummer"] == "Kamerahalter_Rev2" and gesetzt["Material"] == "EN AW-6061-T6"
    assert gesetzt["DateCompleted"] == time.strftime("%d.%m.%Y")   # Ausgabedatum = Zeichnungsdatum (Design §7)
    assert re.match(r"^\d{2}\.\d{2}\.\d{4}$", gesetzt["DateCompleted"])


def test_teil_braucht_die_zeichnungsfelder_nicht():
    """Zeichnungsnummer, Werkstoff und Ausgabedatum setzt die Zeichnung selbst: fehlen sie im Teil, ist das kein
    Befund."""
    from swki.compiler.eigenschaften import schriftfeld_eigenschaften
    spec = {"name": HALTER, "material": "6061-T6 (SS)", "werkstoff": "EN AW-6061-T6"}
    teil = {k: v for k, v in schriftfeld_eigenschaften(spec, "29.11.2026").items() if k not in ZEICHNUNG_FELDER}
    assert z.schriftfeld_eigenschaften_fehlen(teil, spec) == []


# --- 8: Status „Freigegeben“ ist ein Mangel Z-SCH-2 -----------------------------------------------------------------


def _mit_eig(ist, **werte):
    return replace(ist, eigenschaften={**ist.eigenschaften, **werte})


def test_zeichnungsstatus_freigegeben_ist_mangel_krampe():
    spec = _spec_bu()
    ist = _mit_eig(_ist_bu(), Zeichnungsstatus="Freigegeben")
    p = pruefe_schriftfeld(ist, STANDARD, REGELN, krampe_pdf(spec), fs.KRAMPE, spec)
    assert [(m["regel"], m["merkmal"]) for m in p["maengel"]] == [("Z-SCH-2", "Zeichnungsstatus")], p["maengel"]
    assert p["ok"] is False
    leer = _mit_eig(_ist_bu(), Zeichnungsstatus="", Freigegeben="")
    assert pruefe_schriftfeld(leer, STANDARD, REGELN, krampe_pdf(spec), fs.KRAMPE, spec)["maengel"] == []


def test_dokumentenstatus_freigegeben_im_feld_ist_mangel():
    spec = _spec_bu()
    zeilen = krampe_pdf(spec) + [_zeile_im_feld("Status", "freigegeben")]
    p = pruefe_schriftfeld(_ist_bu(), STANDARD, REGELN, zeilen, fs.KRAMPE, spec)
    assert [(m["regel"], m["merkmal"]) for m in p["maengel"]] == [("Z-SCH-2", "Dokumentenstatus")], p["maengel"]


def test_zeichnungsstatus_freigegeben_ist_mangel_sw_rueckfall():
    ist = _mit_eig(ideal_ist(plan_buchse_z(), spec=_spec_bu()), Zeichnungsstatus=" Freigegeben ")
    p = pruefe_schriftfeld(ist, STANDARD, REGELN)
    assert ("Z-SCH-2", "Zeichnungsstatus") in [(m["regel"], m["merkmal"]) for m in p["maengel"]], p["maengel"]


def test_schriftfeld_mit_auftrag_kurze_nummer():
    spec = {**_spec_bu(), "name": HALTER, "eigenschaften": {"Benennung": "Halter"}}
    zeilen = krampe_pdf(spec, anders={"Zeichnungsnummer": "Kamerahalter_Rev2"})
    p = pruefe_schriftfeld(_ist_bu(), STANDARD, REGELN, zeilen, fs.KRAMPE, spec, auftrag="AP68-Pruefstation-Rev2")
    assert p["maengel"] == [], p["maengel"]
    p = pruefe_schriftfeld(_ist_bu(), STANDARD, REGELN, zeilen, fs.KRAMPE, spec)
    assert [m["merkmal"] for m in p["maengel"]] == ["Sachnummer"]


def test_meldungen_nur_bericht_und_verknuepfung_als_mangel():
    m = ["WERKSTOFF_BIBLIOTHEKSNAME: „6061-T6 (SS)“ …", "ZEICHNUNGSNUMMER_LANG: „Kamerahalter_Rev2“ …"]
    assert soll_luecken(m) == []
    assert [x["regel"] for x in soll_luecken(["SCHRIFTFELD_VERKNUEPFUNG: Material – … (Z-SCH-1)"])] == ["Z-SCH-1"]
