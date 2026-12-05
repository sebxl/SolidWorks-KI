"""Ausnahmeliste der Zeichnungsprüfung (Design 2026-12-05 §5.2): swki/wissen/zeichnung_ausnahmen.yaml als Daten.
Bekannte, hingenommene Hinweise; Prüfer und Code lesen dieselbe Liste."""

from dataclasses import dataclass
from pathlib import Path

import yaml

from swki.konfig import PROJEKT

TABELLE = PROJEKT / "swki" / "wissen" / "zeichnung_ausnahmen.yaml"
VOLLVERSION = "swLicenseType_Full"  # Vollversion wie swki/bestand/ausgabe.py


@dataclass(frozen=True)
class Ausnahme:
    id: str
    text: str
    grund: str
    gilt: str | dict
    erkennen: tuple[str, ...]
    offen: bool = False

    def erkannt(self, hinweis: str) -> bool:
        """Gehört der Hinweistext zu dieser Ausnahme (Stichwort, Groß-/Kleinschreibung egal)?"""
        klein = hinweis.lower()
        return any(s.lower() in klein for s in self.erkennen)


def lade_ausnahmen(pfad: Path | None = None) -> list[Ausnahme]:
    daten = yaml.safe_load((pfad or TABELLE).read_text(encoding="utf-8")) or []
    return [Ausnahme(d["id"], d["text"], d["grund"], d["gilt"], tuple(d.get("erkennen") or ()), bool(d.get("offen", False)))
            for d in daten]


def _gilt(a: Ausnahme, uebergabe: dict | None) -> bool:
    if a.gilt == "immer":
        return True
    if isinstance(a.gilt, dict) and a.gilt.get("lizenz") == "nicht_voll":
        lizenz = (uebergabe or {}).get("lizenz")  # fehlt: ältere Übergabe, der Prüfer meldet wie bisher
        return bool(lizenz) and not str(lizenz).startswith(VOLLVERSION)
    return False


def geltende(ausnahmen: list[Ausnahme], uebergabe: dict | None) -> list[Ausnahme]:
    return [a for a in ausnahmen if _gilt(a, uebergabe)]


def lizenz_name(app, model) -> str | None:
    """Name der Sitzungslizenz (`swLicenseType_…`) für die Übergabe; nicht lesbar oder unbekannt: `None`, das Feld fehlt."""
    from swki.bestand import sw_bestand  # erst hier: ausnahmen.py bleibt ohne SolidWorks-Importe ladbar
    name = ((sw_bestand.lizenz(app, model) or {}).get("sitzung") or {}).get("name")
    return name if name and name != "unbekannt" else None
