"""Freigabe einer Spezifikation: Prüfsumme über die Anforderungen, gespeichert in freigabe.json.

Die Prüfsumme deckt nur die Anforderungen ab (Parameter, Material, Eigenschaften, Prüfwerte),
nicht den Bauweg (Features, Anker, Reihenfolge) – den darf Claude beim Nachbessern ändern.
Zusätzlich wird die ganze Spezifikation als <spec>.freigegeben.yaml abgelegt: Sie ist das Soll für den
Prüfer-Agenten und für das analytische Sollvolumen, auch wenn der Bauweg später nachgebessert wird.
Baugruppen: zusätzlich die Prüfsummen der Teil-Specs (Spec 3b §6). Kaufteile: der ganze Eintrag (Spec 3c §4.6; ein
Kaufteil hat keinen Bauweg). Änderungs-Specs: Anforderungen ohne Anker, Bezüge, Einfügestelle und Skriptdateien.
Die Kopie ist der Rohtext der Spezifikationsdatei (Kommentare bleiben erhalten); nur wenn die Datei
fehlt oder inhaltlich nicht mehr zum übergebenen spec passt, dient yaml.safe_dump als Rückfall.
"""

import hashlib
import json
from datetime import datetime
from itertools import combinations
from pathlib import Path

import yaml

from swki.cli import SwkiFehler
from swki.spec.anforderungen import anforderungs_tupel, aufgeloeste_anforderungen
from swki.spec.funktionen import FunktionFehler

PRUEF_FELDER = ("art", "name", "parameter", "material", "eigenschaften", "pruefung")
PRUEF_FELDER_BAUGRUPPE = ("art", "name", "parameter", "eigenschaften", "komponenten", "freiheitsgrade", "pruefung")
OPTIONAL_BAUGRUPPE = ("bewegungen",)  # nur in der Prüfsumme, wenn vorhanden: Freigaben ohne Bewegungen bleiben gültig
OPTIONAL_TEIL = ("verfahren", "toleranzen", "behandlung", "halbzeug",  # ebenso (Zeichnungsableitung §4.2)
                 "zeichnungshinweise",  # Fertigungsanforderung auf der Zeichnung (Nutzer 29.11.2026)
                 "zeichnungsnummer", "werkstoff")  # Schriftfeld (Plan 2026-12-04 Punkte 6, 7)
# Reine Zeichnungsfelder: ändern das gebaute Teil nicht (Organizer 04.12.2026). Der Baustand eines Laufs vergleicht die
# Spec ohne sie (`geometrie_sha256`, `swki.pruefung.teillauf`): eine Neufreigabe, die nur sie ändert, braucht keinen Neubau.
ZEICHNUNGSFELDER = ("zeichnungshinweise", "zeichnungsnummer", "werkstoff")


class FreigabeFehler(SwkiFehler):
    def __init__(self, code: str, meldung: str):
        super().__init__(meldung)
        self.daten = {"code": code}


def _sha256(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def pruefsumme(spec: dict, teile: dict[str, str] | None = None) -> str:
    """Prüfsumme der Anforderungen; bei Baugruppen zusätzlich über die Prüfsummen der Teil-Specs (Dateiname → Summe)."""
    felder = PRUEF_FELDER_BAUGRUPPE if spec.get("art") == "baugruppe" else PRUEF_FELDER
    kern = dict(spec) if spec.get("art") == "kaufteil" else {feld: spec.get(feld) for feld in felder}
    if spec.get("art") == "teil":  # Zeichnungsableitung §4.2: nur wenn vorhanden, alte Freigaben bleiben gültig
        kern |= {feld: spec[feld] for feld in OPTIONAL_TEIL if feld in spec}
        if tupel := anforderungs_tupel(spec):
            kern["anforderungen"] = tupel
    if spec.get("art") == "aenderung":  # Anforderung ohne Bauweg (Spec Bestandsdateien §4.5)
        from swki.bestand.spec import bauweg_frei  # spät importiert (Kreisimport)

        kern = bauweg_frei(spec)
    if spec.get("art") == "baugruppe":
        kern |= {feld: spec[feld] for feld in OPTIONAL_BAUGRUPPE if feld in spec}
    if "optimierung" in spec and spec.get("art") != "kaufteil":  # Raum ändern = neu freigeben (Spec C2 §6)
        from swki.optimierung.auftrag import raum_felder  # spät importiert (Kreisimport)

        kern["optimierung"] = raum_felder(spec)
    if teile is not None:
        kern["teile"] = teile
    text = json.dumps(kern, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return _sha256(text)


def freigabe_pfad(spec_pfad: Path) -> Path:
    return spec_pfad.parent / "freigabe.json"


def kopie_pfad(spec_pfad: Path) -> Path:
    return spec_pfad.with_name(f"{spec_pfad.stem}.freigegeben.yaml")


def _lies(pfad: Path) -> dict:
    return json.loads(pfad.read_text(encoding="utf-8")) if pfad.exists() else {}


def _rohtext_oder_dump(spec_pfad: Path, spec: dict) -> str:
    """Rohtext der Spezifikationsdatei, wenn er inhaltlich zu spec passt – sonst yaml.safe_dump als Rückfall."""
    if spec_pfad.exists():
        text = spec_pfad.read_text(encoding="utf-8")
        if yaml.safe_load(text) == spec:
            return text
    return yaml.safe_dump(spec, allow_unicode=True, sort_keys=False)


def freigeben(spec_pfad: Path, spec: dict, zeitpunkt: str | None = None, teile: dict[str, str] | None = None,
              zusatz: dict | None = None) -> dict:
    """zusatz: weitere Angaben im Eintrag von freigabe.json (Baugruppe: Prüfsummen der Kaufteile, Spec 3c §8.3)."""
    pfad = freigabe_pfad(spec_pfad)
    daten = _lies(pfad)
    if spec.get("art") == "teil" and (anforderungen := aufgeloeste_anforderungen(spec)):
        zusatz = {**(zusatz or {}), "anforderungen": anforderungen}  # Tabellenstand der Freigabe (Zeichnungsabl. §4.2)
    kopie = _rohtext_oder_dump(spec_pfad, spec)
    kopie_pfad(spec_pfad).write_text(kopie, encoding="utf-8")
    eintrag = {
        "pruefsumme": pruefsumme(spec, teile),
        "freigegeben": zeitpunkt or datetime.now().isoformat(timespec="seconds"),
        "kopie_sha256": _sha256(kopie),
        **(zusatz or {}),
    }
    daten[spec_pfad.name] = eintrag
    pfad.write_text(json.dumps(daten, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return eintrag


def freigabe_eintrag(spec_pfad: Path) -> dict | None:
    """Eintrag der Spezifikation in freigabe.json (None, wenn nicht freigegeben)."""
    return _lies(freigabe_pfad(spec_pfad)).get(spec_pfad.name)


def pruefe_freigabe(spec_pfad: Path, spec: dict, teile: dict[str, str] | None = None) -> dict:
    """Wirft FreigabeFehler, wenn die Spezifikation nicht (mehr) freigegeben ist."""
    eintrag = _lies(freigabe_pfad(spec_pfad)).get(spec_pfad.name)
    if eintrag is None:
        raise FreigabeFehler("FREIGABE_FEHLT", f"{spec_pfad.name} ist nicht freigegeben. Zuerst: swki freigeben")
    if eintrag["pruefsumme"] != pruefsumme(spec, teile):
        raise FreigabeFehler(
            "FREIGABE_VERALTET",
            f"Anforderungen in {spec_pfad.name} wurden nach der Freigabe geändert. Nutzer fragen und neu freigeben.",
        )
    kopie = kopie_pfad(spec_pfad)
    if not kopie.exists():
        raise FreigabeFehler("FREIGABE_FEHLT", f"{kopie.name} fehlt. Nutzer fragen und neu freigeben.")
    if _sha256(kopie.read_text(encoding="utf-8")) != eintrag.get("kopie_sha256"):
        raise FreigabeFehler(
            "FREIGABE_VERALTET", f"{kopie.name} wurde nach der Freigabe geändert. Nutzer fragen und neu freigeben.",
        )
    return eintrag


def spec_sha256(spec: dict) -> str:
    """SHA-256 der Spec als Daten (Schlüssel sortiert): gleich für dieselbe Spec, unabhängig von Kommentaren und Layout."""
    return _sha256(json.dumps(spec, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str))


def baustand(spec_pfad: Path, spec: dict) -> dict:
    """Stand, aus dem ein Teil im Lauf einer Baugruppe/Änderung gebaut wird (Teilprotokoll `baustand`): SHA-256 der
    Freigabe-Kopie laut freigabe.json und der gebauten Spec. `swki.pruefung.teillauf` vergleicht beides mit dem heutigen
    Stand – ein nach dem Lauf neu freigegebenes oder geändertes Teil gilt dort nie als bestanden."""
    return {"freigabe_kopie_sha256": (freigabe_eintrag(spec_pfad) or {}).get("kopie_sha256"),
            "spec_sha256": spec_sha256(spec), "geometrie_sha256": geometrie_sha256(spec)}


def geometrie_sha256(spec: dict) -> str:
    """`spec_sha256` ohne die reinen Zeichnungsfelder (`ZEICHNUNGSFELDER`, Organizer 04.12.2026)."""
    return spec_sha256({k: v for k, v in spec.items() if k not in ZEICHNUNGSFELDER})


def gleicher_bau(stand: dict, heute: dict) -> bool:
    """Ist `heute` dieselbe Spec wie die gebaute (`baustand`), bis auf reine Zeichnungsfelder? Ein Stand vor dem
    04.12.2026 trägt nur `spec_sha256`: dann gilt er, wenn die heutige Spec ohne einige ihrer Zeichnungsfelder genau
    die gebaute ist (Felder nur ergänzt; eine geänderte Zeichnungsangabe ist dort nicht von einer anderen Spec zu
    unterscheiden und gilt als geändert)."""
    if stand.get("spec_sha256") == spec_sha256(heute):
        return True
    if "geometrie_sha256" in stand:
        return stand["geometrie_sha256"] == geometrie_sha256(heute)
    felder = [f for f in ZEICHNUNGSFELDER if f in heute]
    for n in range(1, len(felder) + 1):
        for weg in combinations(felder, n):
            if stand.get("spec_sha256") == spec_sha256({k: v for k, v in heute.items() if k not in weg}):
                return True
    return False


def freigegebene_spec(spec_pfad: Path) -> dict:
    """Die Spezifikation im Stand der Freigabe (Soll für Prüfer und Sollvolumen)."""
    return yaml.safe_load(kopie_pfad(spec_pfad).read_text(encoding="utf-8"))


def _anforderungs_menge(liste: list[dict]) -> list[str]:
    """Aufgelöste Anforderungen nach Wirkung: ohne Feature-ID und `unbestaetigt`, als sortierte JSON-Zeilen
    (Mehrfachmenge; Tupel und Listen sind gleich)."""
    return sorted(json.dumps({k: v for k, v in e.items() if k not in ("feature", "unbestaetigt")}, sort_keys=True,
                             ensure_ascii=False) for e in liste)


def funktionen_veraltet(spec_pfad: Path) -> str | None:
    """Zeichnungsableitung §4.2 (Gesamtreview C1): Gelten die Werte aus funktionen.yaml noch, die bei der Freigabe galten?
    Die Prüfsumme schützt nur den Funktionsnamen; `freigeben` legt die aufgelösten Werte in freigabe.json ab
    (`anforderungen`, fehlt der Schlüssel: keine). Verglichen wird mit der heutigen Auflösung der freigegebenen Kopie –
    dieselben Features wie bei der Freigabe, Bauweg-Änderungen der Arbeitsdatei (Umbenennen, Zusammenfassen, Muster)
    zählen nicht. Liefert die Meldung FUNKTIONEN_VERALTET oder None."""
    alt = (freigabe_eintrag(spec_pfad) or {}).get("anforderungen") or []
    try:
        neu = aufgeloeste_anforderungen(freigegebene_spec(spec_pfad))
    except FunktionFehler as e:
        return f"FUNKTIONEN_VERALTET: {e} – funktionen.yaml hat sich seit der Freigabe geändert; Nutzer fragen und neu freigeben"
    if _anforderungs_menge(alt) == _anforderungs_menge(neu):
        return None
    weg = sorted(set(_anforderungs_menge(alt)) - set(_anforderungs_menge(neu)))
    dazu = sorted(set(_anforderungs_menge(neu)) - set(_anforderungs_menge(alt)))
    return ("FUNKTIONEN_VERALTET: die Werte aus funktionen.yaml weichen vom Stand der Freigabe ab "
            f"(Freigabe: {'; '.join(weg) or '–'}; heute: {'; '.join(dazu) or '–'}) – Nutzer fragen und neu freigeben")
