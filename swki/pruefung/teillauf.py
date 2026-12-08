"""Lauf eines Teils, das in einem Baugruppen- oder Änderungs-Auftrag gebaut wird (Zeichnungsableitung Design §5).

Eine Teil-Spec in einem solchen Auftrag hat keine eigenen Lauf-Dateien: Gebaut und geprüft wird sie im Lauf der
Baugruppen- bzw. Änderungs-Spec im selben Ordner. Deren Protokoll `protokolle/<baugruppe>.lauf-<n>.protokoll.json` trägt
das Teilprotokoll unter `teile["<teil>.yaml"]` (Maßprotokoll für den Maßplan), die Teildatei liegt im Lauf-Ordner:
  - Baugruppe: `<dateiname(teil)>.sldprt` (`swki.baugruppe.modell.dokument_name`); die Teilprüfung steht im Prüfbericht
    unter der ersten Komponente mit `quelle.teil: <teil>.yaml` (`swki.baugruppe.bewertung`);
  - Änderung: `<name>.sldprt` flach neben der Hauptbaugruppe, Schreibweise aus `neue_dateien`
    (`swki.bestand.punkte_baugruppe._teil`); die Teilprüfung steht unter diesem Dateinamen.
Für das Teil bestanden ist ein Lauf, wenn der Lauf der Baugruppe bestanden ist (Bau, `swki pruefen`, Prüfer – wie
`lies_laeufe`), das Teil gebaut ist (`status: ok`) und seine Teilprüfung bestanden ist; fehlt sie: nicht bestanden.

Bindung an die Teil-Spec (Review Teillauf I1, 29.11.2026): Der Lauf gilt für das Teil nur, solange er zu ihr passt
(sonst `TeilLauf.veraltet`, nie bestanden; `swki zeichnen` bricht auch mit --lauf ab). Das Teilprotokoll trägt seit dem
29.11.2026 den `baustand` (`swki.spec.freigabe.baustand`): SHA-256 der Freigabe-Kopie und der gebauten Spec. Veraltet
ist der Lauf, wenn die Freigabe-Kopie heute eine andere ist (Teil nach dem Lauf neu freigegeben) oder die Spec, aus der
heute gezeichnet würde (Baugruppe: Arbeitsdatei, Änderung: Freigabe-Kopie), nicht die gebaute ist (z. B. Bauweg
geändert). Ausnahme (Organizer 04.12.2026): Unterscheiden sich heutige und gebaute Spec nur in reinen Zeichnungsfeldern
(`freigabe.ZEICHNUNGSFELDER`: zeichnungsnummer, werkstoff, zeichnungshinweise), gilt der Lauf weiter, auch nach einer
Neufreigabe (`freigabe.gleicher_bau`; Stand mit `geometrie_sha256`, ältere Stände: Felder nur ergänzt). Läufe ohne
`baustand`: Freigabezeitpunkt des Teils nach dem Laufbeginn = neu freigegeben (eine Neufreigabe
der Baugruppe stempelt alle Teile neu; dann gelten alle alten Läufe als veraltet). Ebenso veraltet: Die Baugruppe bzw.
Änderung nennt das Teil nicht mehr.

Vorrang: Hat die Teil-Spec eigene Läufe (`<teil>.lauf-<n>.protokoll.json`), gilt nur der Einzelteil-Weg (`None`).
Zeichnungs-Dateien des Teils (`<teil>.lauf-<n>.zeichnung.pruefbericht.json`, `.zeichnungspruefer.json`) tragen den Namen
der Teil-Spec und die Laufnummer der Baugruppe; sie zählen nicht als eigene Läufe.
"""

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from swki.auftrag import auftrag_name, dateiname, lauf_datei, lauf_ordner, protokoll_ordner
from swki.cli import SwkiFehler
from swki.konfig import lade_rechner, lade_standard
from swki.pruefung import schleife
from swki.spec.freigabe import (FreigabeFehler, freigabe_eintrag, freigegebene_spec, gleicher_bau, pruefe_freigabe,
                                spec_sha256)
from swki.spec.laden import SpecFehler, art_der_datei, lade_yaml

ARTEN = ("baugruppe", "aenderung")


class TeilLaufFehler(SwkiFehler):
    def __init__(self, code: str, meldung: str):
        super().__init__(meldung)
        self.daten = {"code": code}


@dataclass(frozen=True)
class TeilLauf:
    lauf: int
    bestanden: bool
    baugruppe: Path            # Baugruppen- bzw. Änderungs-Spec, deren Lauf es ist
    art: str                   # "baugruppe" | "aenderung"
    protokoll: dict            # Teilprotokoll `teile["<teil>.yaml"]`
    datei: str                 # Teildatei im Lauf-Ordner der Baugruppe
    eintrag: dict              # Eintrag von `lies_laeufe(baugruppe)` für diesen Lauf
    grund: str | None = None   # warum der Lauf für das Teil nicht bestanden ist
    andere_teile: tuple[str, ...] = field(default=())  # weitere Teil-Specs desselben Laufs
    veraltet: str | None = None  # Lauf passt nicht mehr zur Teil-Spec (neu freigegeben, geändert, entfernt): nie zeichnen

    def teil(self, r=None) -> Path:
        """Pfad der Teildatei (Arbeitsordner aus config/rechner.yaml, wenn `r` fehlt)."""
        return lauf_ordner(r or lade_rechner(), auftrag_name(self.baugruppe), self.lauf) / self.datei

    def als_lauf(self) -> dict:
        """Eintrag wie `lies_laeufe` (für `empfehlung` und `bericht_markdown`), „bestanden“ für das Teil."""
        return {**self.eintrag, "bestanden": self.bestanden, "baugruppe": self.baugruppe.name}


def eigene_laeufe(spec_pfad: Path) -> list[int]:
    """Nummern der eigenen Lauf-Protokolle der Spec (wie `lies_laeufe`, ohne Prüfbericht und Urteil zu lesen)."""
    muster = re.compile(rf"^{re.escape(spec_pfad.stem)}\.lauf-(\d+)\.protokoll\.json$")
    ordner = protokoll_ordner(spec_pfad)
    return sorted(int(m.group(1)) for p in (ordner.iterdir() if ordner.is_dir() else ()) if (m := muster.match(p.name)))


def baugruppen_specs(spec_pfad: Path, unlesbar: list[str] | None = None) -> list[tuple[Path, str]]:
    """Baugruppen- und Änderungs-Specs im Ordner der Spec (Art aus der YAML), ohne Freigabe-Kopien. Unlesbare YAML-Dateien
    (sie könnten die Baugruppe sein) kommen als „<datei>: <Ursache>“ in `unlesbar`, wenn angegeben."""
    specs = []
    for p in sorted(spec_pfad.parent.glob("*.yaml")):
        if p.name.endswith(".freigegeben.yaml") or p.resolve() == spec_pfad.resolve():
            continue
        try:
            art = lade_yaml(p).get("art")
        except SpecFehler as e:
            if unlesbar is not None:
                unlesbar.append(f"{p.name}: {'; '.join(b['meldung'] for b in e.daten['befunde'])}")
            continue
        if art in ARTEN:
            specs.append((p, art))
    return specs


def _lies_json(pfad: Path) -> dict:
    try:
        return json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise TeilLaufFehler("TEIL_LAUF_PROTOKOLL_UNLESBAR", f"{pfad.name} unlesbar ({type(e).__name__}: {e}) – "
                                                             "Lauf-Datei prüfen oder den Lauf neu bauen") from None


def _protokolle(bg: Path) -> dict[int, dict]:
    return {n: _lies_json(lauf_datei(bg, n, "protokoll")) for n in eigene_laeufe(bg)}


def _teil_datei(art: str, teil: dict, protokoll: dict, auftrag: str, standard: dict) -> str:
    if art == "baugruppe":
        return f"{dateiname(teil, auftrag, standard)}.sldprt"
    return next((n for n in protokoll.get("neue_dateien") or () if Path(n).stem.casefold() == teil["name"].casefold()),
                f"{teil['name']}.sldprt")


def _teilpruefung(art: str, bg_spec: dict, teil_name: str, datei: str,
                  bericht: dict) -> tuple[str | None, dict | None]:
    """(Schlüssel, Eintrag) der Teilprüfung im Prüfbericht der Baugruppe; Eintrag None, wenn sie fehlt. Baugruppe: unter
    der ersten Komponente mit `quelle.teil` (`swki.baugruppe.bewertung`); nennt keine Komponente das Teil: (None, None)."""
    tp = bericht.get("teilpruefungen") or {}
    if art == "baugruppe":
        schluessel = next((k["id"] for k in bg_spec.get("komponenten") or () if (k.get("quelle") or {}).get("teil")
                           == teil_name), None)
        return schluessel, (tp.get(schluessel) if schluessel is not None else None)
    return datei, next((v for k, v in tp.items() if k.casefold() == datei.casefold()), None)


def _teile_der_spec(art: str, bg_spec: dict) -> set[str]:
    """Teil-Specs, die die Baugruppe (Komponenten) bzw. Änderung (Punkte) heute als `quelle.teil` nennt."""
    eintraege = bg_spec.get("komponenten" if art == "baugruppe" else "punkte") or ()
    return {(e.get("quelle") or {}).get("teil") for e in eintraege if isinstance(e, dict)} - {None}


def _veraltet(art: str, spec_pfad: Path, bg: Path, bg_spec: dict, tp: dict, protokoll: dict) -> str | None:
    """Warum Lauf und heutige Teil-Spec nicht mehr zusammenpassen (None: sie passen), siehe Moduldoku."""
    name = spec_pfad.name
    if name not in _teile_der_spec(art, bg_spec):
        return f"{bg.name} nennt {name} nicht mehr (quelle.teil) – der Lauf gehört zu einem früheren Stand des Auftrags"
    neu = f"– neu bauen: swki durchlauf {bg.name}"
    eintrag = freigabe_eintrag(spec_pfad)
    if eintrag is None:
        return f"{name} ist nicht freigegeben"
    try:  # Anforderungen der Arbeitsdatei nach der Freigabe geändert (nicht neu freigegeben)
        pruefe_freigabe(spec_pfad, lade_yaml(spec_pfad))
    except (FreigabeFehler, SpecFehler) as e:
        return f"{name}: Freigabe gilt nicht mehr ({e}) {neu}"
    stand = tp.get("baustand")
    if stand:
        try:
            heute = freigegebene_spec(spec_pfad) if art == "aenderung" else lade_yaml(spec_pfad)
        except (OSError, SpecFehler) as e:
            return f"{name}: Spec für den Vergleich mit dem Bau unlesbar ({e})"
        if gleicher_bau(stand, heute):   # nur reine Zeichnungsfelder geändert (Organizer 04.12.2026): Lauf gilt
            return None
        if stand.get("freigabe_kopie_sha256") != eintrag.get("kopie_sha256"):
            return f"{name} nach dem Lauf neu freigegeben (Freigabe-Kopie ≠ Stand des Baus) {neu}"
        if stand.get("spec_sha256") != spec_sha256(heute):
            wo = "Freigabe-Kopie" if art == "aenderung" else "Arbeitsdatei, z. B. Bauweg"
            return f"{name} nach dem Lauf geändert ({wo} ≠ gebaute Spec) {neu}"
        return None
    try:  # Lauf von vor dem 29.11.2026 ohne baustand
        frei, start = datetime.fromisoformat(eintrag["freigegeben"]), datetime.fromisoformat(protokoll["gestartet"])
    except (KeyError, TypeError, ValueError):
        return (f"Lauf ohne baustand und ohne lesbaren Freigabe- bzw. Startzeitpunkt – Bindung an die Freigabe von "
                f"{name} nicht prüfbar {neu}")
    if frei > start:
        return (f"{name} nach dem Lauf neu freigegeben ({eintrag['freigegeben']} nach Laufbeginn "
                f"{protokoll['gestartet']}; Lauf ohne baustand) {neu}")
    return None


def _grund(eintrag: dict, protokoll: dict, teilpruefung: tuple[str | None, dict | None],
           bericht: dict | None) -> str | None:
    if eintrag["bau"] != "ok":
        return "Bau der Baugruppe abgebrochen"
    if protokoll.get("status") != "ok":
        return "Teil nicht gebaut"
    if bericht is None:
        return "ohne Prüfbericht (swki pruefen)"
    if not bericht.get("bestanden"):
        return "Prüfbericht der Baugruppe nicht bestanden"
    if eintrag["pruefer"] != "bestanden":
        return "Prüfer-Urteil fehlt" if eintrag["pruefer"] == "ausstehend" else "Prüfer-Urteil mit Mängeln"
    schluessel, tp = teilpruefung
    if tp is None:
        return f"keine Teilprüfung für {schluessel or 'das Teil'} im Prüfbericht"
    if not tp.get("bestanden"):
        return f"Teilprüfung {schluessel} nicht bestanden ({tp.get('maengel')} Mängel)"
    return None


def teil_laeufe(spec_pfad: Path, standard: dict | None = None) -> list[TeilLauf] | None:
    """Läufe der Teil-Spec aus dem Lauf der Baugruppe bzw. Änderung im selben Ordner, aufsteigend; None = Einzelteil-Weg
    (eigene Läufe oder keine Baugruppen-/Änderungs-Spec im Ordner), [] = keine der Specs hat einen Lauf. Wirft
    TeilLaufFehler: TEIL_NICHT_IM_LAUF (Läufe vorhanden, aber keiner baut das Teil), TEIL_LAUF_MEHRDEUTIG (mehrere Specs
    bauen es), TEIL_LAUF_SPEC_UNLESBAR (eine YAML im Ordner ist unlesbar – sie könnte die Baugruppe sein),
    TEIL_LAUF_PROTOKOLL_UNLESBAR (Protokoll oder Prüfbericht eines Laufs kein JSON)."""
    spec_pfad = spec_pfad.resolve()
    if eigene_laeufe(spec_pfad) or art_der_datei(spec_pfad) in ARTEN:
        return None
    unlesbar: list[str] = []
    kandidaten = baugruppen_specs(spec_pfad, unlesbar)
    if unlesbar:
        raise TeilLaufFehler("TEIL_LAUF_SPEC_UNLESBAR", f"{spec_pfad.name} hat keine eigenen Läufe; im Ordner unlesbar "
                                                        f"(Baugruppe?): {' | '.join(unlesbar)}")
    if not kandidaten:
        return None
    name = spec_pfad.name
    protokolle = {bg: (art, _protokolle(bg)) for bg, art in kandidaten}
    mit_teil = [bg for bg, (_, ps) in protokolle.items() if any(name in (p.get("teile") or {}) for p in ps.values())]
    if len(mit_teil) > 1:
        raise TeilLaufFehler("TEIL_LAUF_MEHRDEUTIG", f"{name} wird in Läufen von {', '.join(p.name for p in mit_teil)} "
                                                     "gebaut – welcher Lauf gilt, ist nicht eindeutig")
    if not mit_teil:
        if any(ps for _, ps in protokolle.values()):
            raise TeilLaufFehler("TEIL_NICHT_IM_LAUF", f"{name} hat keine eigenen Läufe und steht in keinem Lauf-Protokoll "
                                                       f"von {', '.join(p.name for p, _ in kandidaten)} (teile)")
        return []
    bg = mit_teil[0]
    art, ps = protokolle[bg]
    teil, bg_spec = lade_yaml(spec_pfad), lade_yaml(bg)
    standard = standard or lade_standard()
    for n in ps:  # vor `lies_laeufe`: eine beschädigte Datei nennt ihren Namen statt eines rohen JSONDecodeError
        for endung in ("pruefbericht", "pruefer"):
            if (datei := lauf_datei(bg, n, endung)).exists():
                _lies_json(datei)
    eintraege = {e["lauf"]: e for e in schleife.lies_laeufe(bg)}
    laeufe = []
    for n, p in sorted(ps.items()):
        if name not in (p.get("teile") or {}):
            continue
        tp = p["teile"][name]
        datei = _teil_datei(art, teil, p, auftrag_name(bg), standard)
        bericht = _lies_json(b) if (b := lauf_datei(bg, n, "pruefbericht")).exists() else None
        veraltet = _veraltet(art, spec_pfad, bg, bg_spec, tp, p)
        grund = veraltet or _grund(eintraege[n], tp, _teilpruefung(art, bg_spec, name, datei, bericht or {}), bericht)
        laeufe.append(TeilLauf(n, eintraege[n]["bestanden"] and grund is None, bg, art, tp, datei, eintraege[n], grund,
                               tuple(sorted(d for d in p["teile"] if d != name)), veraltet))
    return laeufe


def teil_lauf(spec_pfad: Path, lauf: int, standard: dict | None = None) -> TeilLauf | None:
    """Lauf `lauf` des Teils aus der Baugruppe; None = Einzelteil-Weg (wie `teil_laeufe`). Wirft TEIL_NICHT_IM_LAUF, wenn
    der Lauf das Teil nicht baut."""
    laeufe = teil_laeufe(spec_pfad, standard)
    return None if laeufe is None else lauf_aus(laeufe, spec_pfad, lauf)


def lauf_aus(laeufe: list[TeilLauf], spec_pfad: Path, lauf: int) -> TeilLauf:
    """Lauf `lauf` aus dem Ergebnis von `teil_laeufe` (einmal ausgewertet und durchgereicht); TEIL_NICHT_IM_LAUF, wenn
    er das Teil nicht baut."""
    if (t := next((x for x in laeufe if x.lauf == lauf), None)) is None:
        bgs = sorted({x.baugruppe.name for x in laeufe}) or [p.name for p, _ in baugruppen_specs(spec_pfad.resolve())]
        raise TeilLaufFehler("TEIL_NICHT_IM_LAUF", f"Lauf {lauf} von {', '.join(bgs)} baut {spec_pfad.name} nicht "
                                                   f"(Läufe mit dem Teil: {', '.join(str(x.lauf) for x in laeufe) or 'keine'})")
    return t


def pruefe_freigabe_auftrag(t: TeilLauf) -> None:
    """Die eine Freigabe des Auftrags (Baugruppe samt Teil-Prüfsummen bzw. Änderung samt Teil-Quellen) muss gelten: Der Lauf
    ist unter ihr gebaut und geprüft. Wirft FreigabeFehler (z. B. ein Teil am Baugruppen-Weg vorbei neu freigegeben)."""
    if t.art == "baugruppe":
        from swki.baugruppe.freigabe import pruefe_freigabe_baugruppe  # spät importiert (Kreisimport)
        from swki.baugruppe.laden import lade_baugruppe

        pruefe_freigabe_baugruppe(lade_baugruppe(t.baugruppe))
    else:
        from swki.bestand.spec import lade_aenderung, pruefe_freigabe_aenderung  # spät importiert (Kreisimport)

        pruefe_freigabe_aenderung(t.baugruppe, lade_aenderung(t.baugruppe))
