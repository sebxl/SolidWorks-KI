"""Fixture-Bausteine: Teil-Specs in einem Baugruppen- oder Änderungs-Auftrag (ohne SolidWorks).

Baugruppe `vorrichtung.yaml` (Auftrag BG-AUF): Spannplatte Z (`spannplatte_z.yaml`, fixiert, Komponente `platte`) und Deckel
(`deckel.yaml`, Komponente `deckel`), echte Freigabe über `freigeben_baugruppe`. `lauf(n, …)` legt Protokoll mit `teile`,
Prüfbericht mit `teilpruefungen`, Prüfer-Urteil und die Teildateien im Lauf-Ordner an; jedes Teilprotokoll trägt wie
`swki bauen` den `baustand` (Freigabe-Kopie und gebaute Spec zum Bauzeitpunkt), `baustand=False` bildet einen Lauf von
vor dem 29.11.2026 nach (dann zählt `gestartet` gegen den Freigabezeitpunkt).

Änderung `aenderung.yaml` (Auftrag AE-AUF): ein `komponente_neu` aus `Deckel2.yaml`, echte Freigabe über
`swki.bestand.spec.freigeben` (Aufnahme 1 aus `tests.bestand.beispiel_baugruppe`); die neue Teildatei heißt wie der Name der
Teil-Spec und steht mit großer Endung in `neue_dateien`.
"""

import json
from pathlib import Path
from types import SimpleNamespace

import yaml

from swki.auftrag import dateiname, lauf_datei, lauf_ordner
from swki.konfig import Rechner, lade_standard
from swki.spec.freigabe import baustand as freigabe_baustand
from swki.spec.freigabe import freigegebene_spec
from tests.baugruppe.beispiel import DECKEL
from tests.zeichnung.test_massplan import _lade_ref, _spannplatte_protokoll

VERKNUEPFUNGEN = [
    {"id": f"v{i}", "typ": "deckungsgleich", "a": {"komponente": "deckel", "feature": "f1", "flaeche": a},
     "b": {"komponente": "platte", "feature": "f1", "flaeche": b}, "ausrichtung": r}
    for i, (a, b, r) in enumerate((("-y", "+y", "entgegengesetzt"), ("-x", "-x", "gleich"), ("-z", "-z", "gleich")), 1)
]


def _schreibe(pfad: Path, spec: dict) -> Path:
    pfad.write_text(yaml.safe_dump(spec, allow_unicode=True, sort_keys=False), encoding="utf-8")
    return pfad


def rechner(tmp_path: Path) -> Rechner:
    return Rechner(2025, Path("C:/SW"), Path("C:/t.prtdot"), None, None, tmp_path / "arbeit")


def baugruppen_auftrag(tmp_path: Path, deckel: dict | None = None) -> SimpleNamespace:
    from swki.baugruppe.freigabe import freigeben_baugruppe
    from swki.baugruppe.laden import lade_baugruppe

    ordner = tmp_path / "auftraege" / "BG-AUF"
    (ordner / "protokolle").mkdir(parents=True)
    platte = _lade_ref("zeichnung/spannplatte_z.yaml")
    deckel = deckel or DECKEL
    teil = _schreibe(ordner / "spannplatte_z.yaml", platte)
    deckel_pfad = _schreibe(ordner / "deckel.yaml", deckel)
    bg = _schreibe(ordner / "vorrichtung.yaml", {
        "art": "baugruppe", "name": "Vorrichtung",
        "komponenten": [{"id": "platte", "quelle": {"teil": "spannplatte_z.yaml"}, "fixiert": True},
                        {"id": "deckel", "quelle": {"teil": "deckel.yaml"}}],
        "verknuepfungen": VERKNUEPFUNGEN})
    freigeben_baugruppe(lade_baugruppe(bg))
    r = rechner(tmp_path)
    standard = lade_standard()
    a = SimpleNamespace(ordner=ordner, bg=bg, teil=teil, deckel=deckel_pfad, platte_spec=platte, deckel_spec=deckel,
                        r=r, auftrag="BG-AUF", protokoll_platte=_spannplatte_protokoll())

    def datei(spec: dict) -> str:
        return f"{dateiname(spec, 'BG-AUF', standard)}.sldprt"

    def lauf(n: int, bau: str = "ok", bericht: bool | None = True, pruefer: bool | None = True,
             teilpruefungen: dict | None = None, teile: tuple[str, ...] = ("spannplatte_z.yaml", "deckel.yaml"),
             teil_status: str = "ok", baustand: bool = True, gestartet: str = "2026-11-29T10:00:00") -> Path:
        """Lauf n der Baugruppe; bericht/pruefer: True/False = bestanden/nicht, None = fehlt."""
        geladen = lade_baugruppe(bg).teile  # wie swki bauen (`_baue_teile`)
        stand = {d: {"baustand": freigabe_baustand(ordner / d, geladen[d])} if baustand else {}
                 for d in ("spannplatte_z.yaml", "deckel.yaml")}
        protokolle = {"spannplatte_z.yaml": {**a.protokoll_platte, "status": teil_status, "schluessel": "s1",
                                             **stand["spannplatte_z.yaml"]},
                      "deckel.yaml": {"status": "ok", "dauer_s": 1.0, "knoten": [], "schluessel": "s2",
                                      **stand["deckel.yaml"]}}
        lauf_datei(bg, n, "protokoll").write_text(json.dumps(
            {"status": bau, "dauer_s": 9.0, "gestartet": gestartet,
             "teile": {k: v for k, v in protokolle.items() if k in teile}}), encoding="utf-8")
        if bericht is not None:
            tp = {"platte": {"bestanden": True, "maengel": 0}, "deckel": {"bestanden": True, "maengel": 0}}
            tp = tp if teilpruefungen is None else teilpruefungen
            lauf_datei(bg, n, "pruefbericht").write_text(json.dumps(
                {"bestanden": bericht, "maengel": [] if bericht else [{"pruefung": "x", "knoten": [], "beschreibung": "x"}],
                 "pruefungen": [], "teilpruefungen": tp}), encoding="utf-8")
        if pruefer is not None:
            lauf_datei(bg, n, "pruefer").write_text(json.dumps({"bestanden": pruefer, "maengel": []}), encoding="utf-8")
        o = lauf_ordner(r, "BG-AUF", n)
        o.mkdir(parents=True, exist_ok=True)
        (o / datei(platte)).write_bytes(b"teil platte")
        (o / datei(deckel)).write_bytes(b"teil deckel")
        return o

    a.lauf, a.datei = lauf, datei
    return a


def _teil_deckel2() -> dict:
    return {"art": "teil", "name": "Deckel2", "material": "1.0038", "parameter": {"L": 100, "B": 60, "H": 15},
            "features": [{"id": "f1", "typ": "extrusion",
                          "skizze": {"ebene": "oben", "elemente": [{"rechteck": {"mitte": [0, 0], "breite": "=L",
                                                                                 "hoehe": "=B"}}]},
                          "ende": {"typ": "blind", "tiefe": "=H"}}],
            "pruefung": {"huellquader": ["=L", "=H", "=B"]}}


def aenderungs_auftrag(tmp_path: Path, monkeypatch) -> SimpleNamespace:
    from swki.bestand.ablage import schreibe_aufnahme
    from swki.bestand.spec import freigeben
    from tests.bestand.beispiel_baugruppe import baugruppen_aufnahme
    from tests.bestand.test_spec_baugruppe import BAUGRUPPE

    r = rechner(tmp_path)
    monkeypatch.setattr("swki.bestand.spec.lade_rechner", lambda: r)
    schreibe_aufnahme(r, "AE-AUF", 1, baugruppen_aufnahme())
    ordner = tmp_path / "auftraege" / "AE-AUF"
    (ordner / "protokolle").mkdir(parents=True)
    teil = _schreibe(ordner / "Deckel2.yaml", _teil_deckel2())
    spec = _schreibe(ordner / "aenderung.yaml", {
        "art": "aenderung", "name": "Haupt_Rev", "bestand": BAUGRUPPE["bestand"],
        "punkte": [{"id": "k3", "typ": "komponente_neu", "quelle": {"teil": "Deckel2.yaml"}},
                   {"id": "v1", "typ": "verknuepfung_neu", "art": "deckungsgleich",
                    "a": {"komponente": "k3", "ebene": "oben"}, "b": {"komponente": "Gehaeuse-1", "ebene": "oben"}}],
        "bereiche": []})
    freigeben(spec)

    def lauf(n: int, teilpruefung: dict | None = None, baustand: bool = True,
             gestartet: str = "2026-11-29T10:00:00") -> Path:
        stand = {"baustand": freigabe_baustand(teil, freigegebene_spec(teil))} if baustand else {}
        lauf_datei(spec, n, "protokoll").write_text(json.dumps(
            {"status": "ok", "dauer_s": 9.0, "gestartet": gestartet,
             "teile": {"Deckel2.yaml": {"status": "ok", "dauer_s": 1.0, "knoten": [], **stand}},
             "neue_dateien": ["Deckel2.SLDPRT", "ISO4762_M6x16_8_8.sldprt"]}), encoding="utf-8")
        tp = {"Deckel2.SLDPRT": {"bestanden": True, "maengel": 0}} if teilpruefung is None else teilpruefung
        lauf_datei(spec, n, "pruefbericht").write_text(json.dumps(
            {"bestanden": True, "maengel": [], "pruefungen": [], "teilpruefungen": tp}), encoding="utf-8")
        lauf_datei(spec, n, "pruefer").write_text(json.dumps({"bestanden": True, "maengel": []}), encoding="utf-8")
        o = lauf_ordner(r, "AE-AUF", n)
        o.mkdir(parents=True, exist_ok=True)
        (o / "Deckel2.SLDPRT").write_bytes(b"neues teil")
        return o

    return SimpleNamespace(ordner=ordner, spec=spec, teil=teil, r=r, lauf=lauf)
