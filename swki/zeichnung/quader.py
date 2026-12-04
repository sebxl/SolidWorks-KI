"""Quadermodell eines Frästeils aus der Spec, ohne SolidWorks und ohne Schnellbau (Plan 2026-12-04, Aufgabe A).

Für den Maßplan von Teilen in Maschinenkoordinaten (Ursprung weit außerhalb) braucht es die Lage der Flächen längs der
Modellachsen: Ebenen der Skizzen, achsparallele Hüllen der Extrusionen und Schnitte, den Hüllquader des Teils. Das Modell
kennt nur, was es sicher rechnen kann – Skizzen auf Standard-, Versatz- und Flächenebenen ({feature, flaeche}),
Elemente rechteck/polygon/kontur/kreis/langloch, Endbedingungen blind und mittig (mit `umkehren`), durch_alles bei
Schnitten. Alles andere steht in `Modell.fehlt`; Aufrufer fallen dort auf das bisherige Verhalten zurück.

Abbildung (u, v, Lage) → Modell wie `swki.compiler.skizze.modellpunkt`: vorne (u, v, lage), oben (u, lage, −v),
rechts (lage, v, −u). Richtung wie im Schnellbau: Extrusion entlang der Ebenennormale, Schnitt dagegen, `umkehren`
dreht beides. Die Normale einer Flächenebene ist die Flächenrichtung (`+x` …), die einer Standard- oder Versatzebene
die positive Achse.
"""

import math
from dataclasses import dataclass, field

from swki.spec.ausdruck import AusdruckFehler, auswerten
from swki.spec.konturen import kontur_punkte

ACHSE = {"rechts": 0, "oben": 1, "vorne": 2}
ORIENTIERUNG = {0: "rechts", 1: "oben", 2: "vorne"}
# Modellachse und Vorzeichen der Skizzenachsen u, v je Orientierung (modellpunkt)
SKIZZENACHSEN = {"vorne": ((0, 1), (1, 1)), "oben": ((0, 1), (2, -1)), "rechts": ((2, -1), (1, 1))}
EPS = 1e-6


@dataclass(frozen=True)
class Ebene:
    orientierung: str     # vorne | oben | rechts
    lage: float           # Koordinate auf der Normalenachse (mm)
    normale: int          # +1 / −1: Richtung der Normalen auf ihrer Achse

    @property
    def achse(self) -> int:
        return ACHSE[self.orientierung]


@dataclass(frozen=True)
class Quader:
    fid: str
    op: str                                # plus | minus
    lo: tuple[float, float, float]
    hi: tuple[float, float, float]
    ebene: Ebene
    richtung: int                          # +1/−1 entlang der Normalenachse, in die das Feature wächst bzw. schneidet
    durch_alles: bool = False

    def flaeche(self, richtung: str) -> float:
        """Lage der Fläche `richtung` ("+x" …) wie ein Flächenanker sie meint (Schnellbau `flaechenebene`): beim Aufsatz
        die äußere Fläche in dieser Richtung, beim Schnitt die Werkzeugfläche mit der Gegennormalen (Boden, Wand)."""
        a, s = "xyz".index(richtung[1]), richtung[0]
        if self.op == "plus":
            return self.hi[a] if s == "+" else self.lo[a]
        return self.lo[a] if s == "+" else self.hi[a]


@dataclass
class Modell:
    quader: dict[str, Quader] = field(default_factory=dict)
    ebenen: dict[str, Ebene] = field(default_factory=dict)   # Skizzenebene je Feature (auch ohne Quader, z. B. Bohrung)
    fehlt: dict[str, str] = field(default_factory=dict)      # Feature → Grund, warum es nicht im Modell ist
    aufsaetze: set[str] = field(default_factory=set)          # Features, die Material hinzufügen (auch ungerechnete)

    @property
    def vollstaendig(self) -> bool:
        """Alle Aufsätze sind als Quader im Modell (Hülle und Durchgang sind dann verlässlich)."""
        return not any(fid in self.fehlt for fid in self.aufsaetze)

    def huelle(self, achse: int) -> tuple[float, float] | None:
        """Ausdehnung des Teils auf der Achse: Vereinigung der Aufsätze; None ohne Aufsatz oder wenn einer fehlt."""
        plus = [q for q in self.quader.values() if q.op == "plus"]
        if not plus or not self.vollstaendig:
            return None
        return min(q.lo[achse] for q in plus), max(q.hi[achse] for q in plus)

    def flaechen(self, achse: int, ohne: str | None = None) -> list[float]:
        """Lagen aller Quaderflächen quer zur Achse (ohne die des Features `ohne`), aufsteigend, ohne Doppelte."""
        lagen = sorted({round(c, 6) for q in self.quader.values() if q.fid != ohne for c in (q.lo[achse], q.hi[achse])
                        if not (q.durch_alles and q.op == "minus" and achse == q.ebene.achse)})
        return lagen


def _w(x, p: dict) -> float:
    return float(auswerten(x, p))


def _uv_grenzen(e: dict, p: dict) -> tuple[float, float, float, float] | None:
    """(u0, v0, u1, v1) eines Skizzenelements; None = nicht lesbar (Mittellinie liefert None und wird übergangen)."""
    try:
        if "rechteck" in e:
            r = e["rechteck"]
            mu, mv, b, h = _w(r["mitte"][0], p), _w(r["mitte"][1], p), _w(r["breite"], p), _w(r["hoehe"], p)
            return mu - b / 2, mv - h / 2, mu + b / 2, mv + h / 2
        if "polygon" in e:
            pts = [(_w(q[0], p), _w(q[1], p)) for q in e["polygon"]["punkte"]]
        elif "kontur" in e:
            pts = kontur_punkte(e["kontur"], p)
            if not pts:
                return None
        elif "kreis" in e:
            k = e["kreis"]
            mu, mv, r = _w(k["mitte"][0], p), _w(k["mitte"][1], p), _w(k["durchmesser"], p) / 2
            return mu - r, mv - r, mu + r, mv + r
        elif "langloch" in e:
            lo = e["langloch"]
            mu, mv, ln, br = _w(lo["mitte"][0], p), _w(lo["mitte"][1], p), _w(lo["laenge"], p), _w(lo["breite"], p)
            a = math.radians(_w(lo.get("winkel", 0), p))
            du, dv = abs(math.cos(a)) * ln / 2, abs(math.sin(a)) * ln / 2
            return mu - du - br / 2, mv - dv - br / 2, mu + du + br / 2, mv + dv + br / 2
        else:
            return None
    except (AusdruckFehler, KeyError, TypeError, ValueError, IndexError):
        return None
    us, vs = [q[0] for q in pts], [q[1] for q in pts]
    return min(us), min(vs), max(us), max(vs)


def uv_modell(orientierung: str, i: int) -> tuple[int, int]:
    """Modellachse und Vorzeichen der Skizzenachse i (0 = u, 1 = v)."""
    return SKIZZENACHSEN[orientierung][i]


def ebene_von(e, modell: Modell, p: dict) -> Ebene | None:
    """Skizzen- bzw. Bohrungsebene einer Spec-Angabe; None, wenn das Modell sie nicht kennt."""
    try:
        if isinstance(e, str):
            return Ebene(e, 0.0, 1) if e in ACHSE else None
        if isinstance(e, dict) and isinstance(e.get("versatz"), dict):
            basis = e["versatz"].get("ebene")
            return Ebene(basis, _w(e["versatz"]["abstand"], p), 1) if basis in ACHSE else None
        if isinstance(e, dict) and isinstance(e.get("flaeche"), str) and "feature" in e:
            q = modell.quader.get(e["feature"])
            if q is None:
                return None
            r = e["flaeche"]
            return Ebene(ORIENTIERUNG["xyz".index(r[1])], q.flaeche(r), 1 if r[0] == "+" else -1)
    except (AusdruckFehler, KeyError, TypeError, ValueError):
        return None
    return None


def _quader(f: dict, se: Ebene, p: dict) -> tuple[Quader | None, str | None]:
    elemente = [e for e in f.get("skizze", {}).get("elemente", []) if "mittellinie" not in e]
    grenzen = [_uv_grenzen(e, p) for e in elemente]
    if not grenzen or any(g is None for g in grenzen):
        return None, "Skizzenelement nicht im Quadermodell"
    if f.get("ende", {}).get("formschraege"):
        return None, "Formschräge"
    u0, v0 = min(g[0] for g in grenzen), min(g[1] for g in grenzen)
    u1, v1 = max(g[2] for g in grenzen), max(g[3] for g in grenzen)
    ende = f.get("ende") or {}
    schnitt = f["typ"] == "schnitt"
    richtung = se.normale if schnitt == bool(ende.get("umkehren", False)) else -se.normale
    durch = False
    try:
        if ende.get("typ") == "blind":
            a, b = sorted((se.lage, se.lage + richtung * _w(ende["tiefe"], p)))
        elif ende.get("typ") == "mittig":
            t = _w(ende["tiefe"], p) / 2
            a, b = se.lage - t, se.lage + t
        elif ende.get("typ") == "durch_alles" and schnitt:
            a, b = sorted((se.lage, se.lage + richtung * 1e6))
            durch = True
        else:
            return None, f"Endbedingung {ende.get('typ')}"
    except (AusdruckFehler, KeyError, TypeError, ValueError):
        return None, "Tiefe nicht lesbar"
    lo, hi = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
    for (achse, s), (x0, x1) in zip(SKIZZENACHSEN[se.orientierung], ((u0, u1), (v0, v1))):
        lo[achse], hi[achse] = sorted((s * x0, s * x1))
    lo[se.achse], hi[se.achse] = a, b
    return Quader(f["id"], "minus" if schnitt else "plus", tuple(lo), tuple(hi), se, richtung, durch), None


def quadermodell(spec: dict) -> Modell:
    """Quader je Extrusion/Schnitt in Spec-Reihenfolge, Ebenen auch für Bohrungen und Normbohrungen."""
    try:
        p = {k: auswerten(v, spec.get("parameter", {})) for k, v in (spec.get("parameter") or {}).items()}
    except AusdruckFehler:
        p = dict(spec.get("parameter") or {})
    m = Modell()
    for f in spec.get("features", []):
        fid, typ = f.get("id"), f.get("typ")
        if typ in ("extrusion", "rotation", "verzahnung", "skript") or (typ == "austragung" and not f.get("schnitt")) \
                or (typ in ("muster_linear", "muster_kreis", "spiegeln")  # nur Muster/Spiegel eines Aufsatzes
                    and any(q in m.aufsaetze for q in f.get("features", []))):
            m.aufsaetze.add(fid)
        if typ in ("extrusion", "schnitt"):
            se = ebene_von(f.get("skizze", {}).get("ebene"), m, p)
            if se is None:
                m.fehlt[fid] = "Skizzenebene nicht im Quadermodell"
                continue
            m.ebenen[fid] = se
            q, grund = _quader(f, se, p)
            if q is None:
                m.fehlt[fid] = grund or "?"
            else:
                m.quader[fid] = q
        elif typ in ("bohrung", "normbohrung"):
            se = ebene_von(f.get("flaeche"), m, p)
            if se is not None:
                m.ebenen[fid] = se
        elif fid is not None:
            m.fehlt[fid] = f"Typ {typ} nicht im Quadermodell"
    return m


def material_entlang(modell: Modell, q: Quader) -> tuple[float, float] | None:
    """Ausdehnung des Materials (Aufsätze) entlang der Normalenachse eines Schnitts, soweit es seine Grundfläche
    überdeckt; None, wenn kein Aufsatz sie überdeckt."""
    a = q.ebene.achse
    andere = [i for i in range(3) if i != a]
    lagen = [(x.lo[a], x.hi[a]) for x in modell.quader.values() if x.op == "plus"
             and all(x.lo[i] < q.hi[i] - EPS and q.lo[i] < x.hi[i] - EPS for i in andere)]
    if not lagen:
        return None
    return min(x for x, _ in lagen), max(y for _, y in lagen)


def schnitt_geht_durch(modell: Modell, fid: str) -> bool:
    """Geht ein blinder Schnitt durch das Material, das seine Grundfläche überdeckt (Langloch so tief wie der
    Schenkel)? Nur wenn alle Aufsätze im Modell sind (sonst False: lieber ein Maß zu viel)."""
    q = modell.quader.get(fid)
    if q is None or q.op != "minus" or not modell.vollstaendig:
        return False
    m = material_entlang(modell, q)
    a = q.ebene.achse
    return m is not None and q.lo[a] <= m[0] + EPS and q.hi[a] >= m[1] - EPS
