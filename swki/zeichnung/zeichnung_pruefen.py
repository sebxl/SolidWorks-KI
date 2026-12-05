"""`swki zeichnung pruefen`: Zeichnung zurücklesen und maschinell prüfen (Plan Z1.4 Task 4a/4b, Design §8).

Die Orchestrierung ist rein: Der Leser (`slddrw, rollen -> Ist`) kommt von außen. Vorgabe ist der COM-Rückleser aus
Task 4b (`swki.zeichnung.rueckleser`), spät importiert; Tests übergeben einen Fake-Leser. Kein COM in diesem Modul.
Nach dem Lesen: Zeichnungsmaße bekommen über `zeichnungsmasse` der Übergabe den Plan-Namen, Angaben ihr Merkmal über
die Features der angehängten Kante (`pruefen.merkmale_zuordnen`).
"""

import json
from dataclasses import asdict, replace
from functools import partial
from pathlib import Path
from typing import Callable

from swki.auftrag import auftrag_name, dateiname, lauf_datei, lauf_ordner
from swki.konfig import lade_rechner, lade_standard
from swki.spec.freigabe import funktionen_veraltet, pruefe_freigabe
from swki.spec.laden import lade_spec, lade_yaml
from swki.zeichnung import aufzeichnung as aufz
from swki.zeichnung.ist import Ist, ist_zu_dict
from swki.zeichnung.massplan import Mass, _rund, massplan, massplan_meldungen
from swki.zeichnung.pruefen import bewerte, masse_umbenennen, merkmale_zuordnen
from swki.zeichnung.regeln import lade_regeln
from swki.zeichnung.pflicht import zeichnungspflicht
from swki.zeichnung.zeichnen import (ZeichnungFehler, _sha, entfaellt_ergebnis, lauf_waehlen, schreibe_uebergabe,
                                    spec_aus_baugruppe, uebergabe_datei, zeichnungsname)

Leser = Callable[[Path, dict[str, str]], Ist]


def kopf_pruefung(sha_ist: str, uebergabe: dict | None, datei: str = "zeichnung/zeichnung.json") -> list[str]:
    """Stimmt die Zeichnung noch mit der Übergabe von `swki zeichnen` überein? Eine Handänderung ist eine Meldung, kein
    Abbruch; ohne Übergabe gibt es keinen Soll-Stand und der Befehl bricht ab."""
    if not uebergabe:
        raise ZeichnungFehler("ZEICHNUNG_UEBERGABE_FEHLT", f"{datei} fehlt – zuerst swki zeichnen")
    if sha_ist != uebergabe.get("sha256_slddrw"):
        return ["ZEICHNUNG_GEAENDERT: die Zeichnung weicht von der Übergabe ab (Handänderung?) – swki aenderungen"]
    return []


def _runde(x):
    if isinstance(x, float):
        return _rund(x)
    if isinstance(x, dict):
        return {k: _runde(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_runde(v) for v in x]
    return x


def _wirkung(plan: list[Mass] | list[dict]) -> list[str]:
    """Plan nach Wirkung: ohne Id und Maßname, Geometrie gerundet, als sortierte JSON-Zeilen (Tupel und Listen sind gleich)."""
    zeilen = []
    for m in plan:
        d = asdict(m) if isinstance(m, Mass) else dict(m)
        for schluessel in ("id", "name"):
            d.pop(schluessel, None)
        if d.get("geometrie"):
            d["geometrie"] = _runde(d["geometrie"])
        zeilen.append(json.dumps(d, sort_keys=True, ensure_ascii=False, default=str))
    return sorted(zeilen)


def _standardleser(pdf: Path | None = None) -> Leser:
    """COM-Rückleser mit dem PDF der Zeichnung (Plan 2026-12-05 Task 8, Ruling R5: Breite der Texte aus dem PDF); bleibt
    wie fremde Leser mit `(slddrw, rollen)` aufrufbar."""
    try:
        from swki.zeichnung.rueckleser import lies_zeichnung  # spät: COM erst beim Aufruf
    except ImportError as e:
        raise ZeichnungFehler("ZEICHNUNG_RUECKLESER_FEHLT", "Rückleser fehlt (Task 4b): swki.zeichnung.rueckleser") from e
    return partial(lies_zeichnung, pdf=pdf)


def zeichnung_pruefen(spec_pfad: Path, lauf: int | None = None, leser: Leser | None = None) -> dict:
    spec_pfad = spec_pfad.resolve()
    if entfaellt := zeichnungspflicht(lade_yaml(spec_pfad), spec_pfad.name)[0]:  # Nutzer 29.11.2026: keine Zeichnung
        return entfaellt_ergebnis(spec_pfad, entfaellt)
    r, standard = lade_rechner(), lade_standard()
    auftrag = auftrag_name(spec_pfad)
    lauf, meldungen, aus_bg = lauf_waehlen(spec_pfad, lauf)  # aus_bg: Teil aus dem Lauf einer Baugruppe/Änderung
    lauf_datei(spec_pfad, lauf, "zeichnung.pruefbericht").unlink(missing_ok=True)  # nie ein alter Bericht nach Abbruch
    # Gesamtreview I1: wie `swki zeichnen` die Arbeitsdatei (Bauweg des Laufs) nach geprüfter Freigabe; das Soll der
    # Anforderungen schützt die Prüfsumme, den Tabellenstand von funktionen.yaml die Kopfprüfung (C1)
    spec = lade_spec(spec_pfad)
    pruefe_freigabe(spec_pfad, spec)
    if aus_bg is not None:  # Meldungen wie beim Zeichnen (gleicher Text zählt einmal), heutiger Stand der Freigabe
        spec, auftrag_meldungen = spec_aus_baugruppe(spec_pfad, spec, aus_bg)
        meldungen += auftrag_meldungen
    ordner = lauf_ordner(r, auftrag, lauf)
    ausgabe = ordner / "zeichnung"
    teil = ordner / (aus_bg.datei if aus_bg else f"{dateiname(spec, auftrag, standard)}.sldprt")
    zeichnung = ausgabe / f"{zeichnungsname(spec, auftrag)}.slddrw"
    pdf, png = zeichnung.with_suffix(".pdf"), zeichnung.with_suffix(".png")
    uebergabe_pfad = uebergabe_datei(ausgabe, spec_pfad, aus_baugruppe=aus_bg is not None)
    daten = json.loads(uebergabe_pfad.read_text(encoding="utf-8")) if uebergabe_pfad.exists() else None
    if not zeichnung.exists():
        raise ZeichnungFehler("ZEICHNUNG_FEHLT", f"{zeichnung} fehlt – zuerst swki zeichnen (Lauf {lauf})")
    if not teil.exists():
        raise ZeichnungFehler("ZEICHNUNG_TEIL_FEHLT", f"{teil} fehlt (Lauf {lauf})")
    sha_drw = _sha(zeichnung)
    kopf = kopf_pruefung(sha_drw, daten, f"zeichnung/{uebergabe_pfad.name}")
    if veraltet := funktionen_veraltet(spec_pfad):
        kopf.append(veraltet)
    meldungen += daten.get("meldungen") or []
    protokoll = (aus_bg.protokoll if aus_bg else
                 json.loads(lauf_datei(spec_pfad, lauf, "protokoll").read_text(encoding="utf-8")))
    plan = massplan(spec, protokoll)
    meldungen_soll = massplan_meldungen(spec, protokoll)
    if _wirkung(plan) != _wirkung(daten.get("plan") or []):
        kopf.append("ZEICHNUNG_PLAN_VERALTET: der Maßplan der Spec weicht vom Plan der Zeichnung ab "
                    "– swki zeichnen neu ausführen")
    meldungen += kopf
    # das PDF nur, wenn es da ist und sicher zur Zeichnung gehört (Kopf ohne Meldung; sonst wird es unten verworfen)
    leser = leser or _standardleser(pdf if pdf.exists() and not kopf else None)
    sha_teil = _sha(teil)
    ist = leser(zeichnung, dict(daten.get("ansichten") or {}))
    if _sha(zeichnung) != sha_drw or _sha(teil) != sha_teil:
        raise ZeichnungFehler("ZEICHNUNG_PRUEFUNG_AENDERT", "das Rücklesen hat Zeichnung oder Teil verändert")
    # Task 4b: umgewandelte Modellmaße tragen wieder den Plan-Namen; Merkmal je Angabe über die angehängte Kante
    ist = merkmale_zuordnen(masse_umbenennen(replace(ist, sha256_slddrw=sha_drw), daten.get("zeichnungsmasse")),
                            spec, plan)
    pdf_ok = pdf.exists() and not kopf
    if kopf and pdf.exists():
        meldungen.append("PDF_VERWORFEN: das PDF gehört nicht sicher zur geprüften Zeichnung")
    bericht = bewerte(ist, plan, spec, standard, lade_regeln(), pdf if pdf_ok else None, meldungen=meldungen,
                      meldungen_soll=meldungen_soll, formatsatz=daten.get("formatsatz"),  # Z1.5: wie gezeichnet
                      auftrag=auftrag)
    if kopf:  # Handänderung, veralteter Plan oder Tabellenstand: nie still „bestanden“, die Prüfungen bleiben sichtbar
        bericht["bestanden"] = False
    bericht.update({"lauf": lauf, "kopf": {"ok": not kopf, "meldungen": kopf}, "ist": ist_zu_dict(ist),
                    "pdf": str(pdf) if pdf_ok else None,
                    "png": str(png) if png.exists() else None, "zeichnung": str(zeichnung)})
    pruefbericht = schreibe_uebergabe(lauf_datei(spec_pfad, lauf, "zeichnung.pruefbericht"), bericht)
    aufz.sammle([pruefbericht], f"{auftrag}__{zeichnung.stem}__lauf{lauf}")  # Referenzblätter (nur mit Schalter)
    return bericht
