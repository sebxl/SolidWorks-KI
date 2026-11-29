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

Vorrang: Hat die Teil-Spec eigene Läufe (`<teil>.lauf-<n>.protokoll.json`), gilt nur der Einzelteil-Weg (`None`).
Zeichnungs-Dateien des Teils (`<teil>.lauf-<n>.zeichnung.pruefbericht.json`, `.zeichnungspruefer.json`) tragen den Namen
der Teil-Spec und die Laufnummer der Baugruppe; sie zählen nicht als eigene Läufe.
"""

import json
import re
from dataclasses import dataclass, field
from pathlib import Path

from swki.auftrag import auftrag_name, dateiname, lauf_datei, lauf_ordner, protokoll_ordner
from swki.cli import SwkiFehler
from swki.konfig import lade_rechner, lade_standard
from swki.pruefung import schleife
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


def baugruppen_specs(spec_pfad: Path) -> list[tuple[Path, str]]:
    """Baugruppen- und Änderungs-Specs im Ordner der Spec (Art aus der YAML), ohne Freigabe-Kopien."""
    specs = []
    for p in sorted(spec_pfad.parent.glob("*.yaml")):
        if p.name.endswith(".freigegeben.yaml") or p.resolve() == spec_pfad.resolve():
            continue
        try:
            art = lade_yaml(p).get("art")
        except SpecFehler:
            continue
        if art in ARTEN:
            specs.append((p, art))
    return specs


def _protokolle(bg: Path) -> dict[int, dict]:
    return {n: json.loads(lauf_datei(bg, n, "protokoll").read_text(encoding="utf-8")) for n in eigene_laeufe(bg)}


def _teil_datei(art: str, teil: dict, protokoll: dict, auftrag: str, standard: dict) -> str:
    if art == "baugruppe":
        return f"{dateiname(teil, auftrag, standard)}.sldprt"
    return next((n for n in protokoll.get("neue_dateien") or () if Path(n).stem.casefold() == teil["name"].casefold()),
                f"{teil['name']}.sldprt")


def _teilpruefung(art: str, bg_spec: dict, teil_name: str, datei: str, bericht: dict) -> tuple[str, dict | None]:
    """(Schlüssel, Eintrag) der Teilprüfung im Prüfbericht der Baugruppe; Eintrag None, wenn sie fehlt."""
    tp = bericht.get("teilpruefungen") or {}
    if art == "baugruppe":
        schluessel = next((k["id"] for k in bg_spec.get("komponenten") or () if (k.get("quelle") or {}).get("teil")
                           == teil_name), teil_name)
        return schluessel, tp.get(schluessel)
    return datei, next((v for k, v in tp.items() if k.casefold() == datei.casefold()), None)


def _grund(eintrag: dict, protokoll: dict, teilpruefung: tuple[str, dict | None], bericht: dict | None) -> str | None:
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
        return f"keine Teilprüfung für {schluessel} im Prüfbericht"
    if not tp.get("bestanden"):
        return f"Teilprüfung {schluessel} nicht bestanden ({tp.get('maengel')} Mängel)"
    return None


def teil_laeufe(spec_pfad: Path, standard: dict | None = None) -> list[TeilLauf] | None:
    """Läufe der Teil-Spec aus dem Lauf der Baugruppe bzw. Änderung im selben Ordner, aufsteigend; None = Einzelteil-Weg
    (eigene Läufe oder keine Baugruppen-/Änderungs-Spec im Ordner), [] = keine der Specs hat einen Lauf. Wirft
    TeilLaufFehler: TEIL_NICHT_IM_LAUF (Läufe vorhanden, aber keiner baut das Teil), TEIL_LAUF_MEHRDEUTIG (mehrere Specs
    bauen es)."""
    spec_pfad = spec_pfad.resolve()
    if eigene_laeufe(spec_pfad) or art_der_datei(spec_pfad) in ARTEN:
        return None
    kandidaten = baugruppen_specs(spec_pfad)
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
    eintraege = {e["lauf"]: e for e in schleife.lies_laeufe(bg)}
    laeufe = []
    for n, p in sorted(ps.items()):
        if name not in (p.get("teile") or {}):
            continue
        tp = p["teile"][name]
        datei = _teil_datei(art, teil, p, auftrag_name(bg), standard)
        bericht = json.loads(b.read_text(encoding="utf-8")) if (b := lauf_datei(bg, n, "pruefbericht")).exists() else None
        grund = _grund(eintraege[n], tp, _teilpruefung(art, bg_spec, name, datei, bericht or {}), bericht)
        laeufe.append(TeilLauf(n, eintraege[n]["bestanden"] and grund is None, bg, art, tp, datei, eintraege[n], grund,
                               tuple(sorted(d for d in p["teile"] if d != name))))
    return laeufe


def teil_lauf(spec_pfad: Path, lauf: int, standard: dict | None = None) -> TeilLauf | None:
    """Lauf `lauf` des Teils aus der Baugruppe; None = Einzelteil-Weg (wie `teil_laeufe`). Wirft TEIL_NICHT_IM_LAUF, wenn
    der Lauf das Teil nicht baut."""
    laeufe = teil_laeufe(spec_pfad, standard)
    if laeufe is None:
        return None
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
