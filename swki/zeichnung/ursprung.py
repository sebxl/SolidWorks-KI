"""Lagemaße von Teilen in Maschinenkoordinaten (Plan 2026-12-04, Aufgabe A, Punkte 1 und 2).

Punkt 1 – Lagen nie zum Skizzen-/Maschinenursprung: Liegt der Ursprung auf der Messachse außerhalb des Teils (Quader-
modell, `quader.py`), entfällt jedes Lagemaß zum Ursprung (Maßprotokoll `bezug: ursprung`) und jeder Ebenenversatz
(`art: versatz`, bisher still weggelassen):
- am Grundkörper (erstes Feature), wenn er ein einzelnes Rechteck oder ein Kreis ist: er bekommt nur seine Größe
  (Review 04.12.: ein Polygon oder mehrere Elemente bekommen Lagen zu den Hüllflächen, sonst blieben Ecken unbemaßt);
- an einem Element, dessen Kante auf der Messachse bündig mit einer Fläche eines anderen Aufsatzes liegt: die Lage
  folgt aus der Größe ab dieser Fläche;
- sonst wird es ein neues Maß (Quelle `neu`, `geometrie.modellachse`) von einer Teilfläche zum Merkmal: zum nächsten
  Bezug aus `bezuege`, ohne solche zur nächsten Anlagefläche (Flächenanker eines `bezug` der Spec) oder Außenfläche
  (Hülle des Teils). Bei einem Rechteck zielt es auf dessen nähere Kante (die Mitte hat keine), bei Kreis, Langloch
  und Bohrung auf die Mitte (gesetzt über die Kreiskante). Funktionsmaß direkt (05.12.): Ist eine Kante des Rechtecks
  bzw. des versetzten Aufsatzes eine Funktionsfläche (`masse_pruefen` gegen Punkt oder anderes Feature, oder Anker
  eines Bezugs), zielt das Maß auf sie statt auf die Skizzenebene bzw. die nähere Kante. Die Toleranz des Treibers
  geht mit, wenn das neue Maß sich mit ihm um ±1 ändert (`steigung`; bei −1 mit getauschten Abmaßen), sonst nicht (Meldung).
Liegt der Ursprung im Teil oder auf einer Außenfläche, bleibt alles wie bisher (Mittellinien der Spannplatte).

Punkt 2 – doppelte Maße über Features: Größen und Tiefen, die dieselbe Strecke messen (gleiche Modellachse, gleiche
Endlagen), nur einmal; die Tiefe eines Schnitts, der durch das Material geht, gar nicht.
"""

import re
from dataclasses import dataclass

from swki.spec.ausdruck import AusdruckFehler, auswerten
from swki.zeichnung.quader import EPS, Modell, _uv_grenzen, uv_modell

_INDEX = re.compile(r"\[(\d+)\]$")
_FEATURE = re.compile(r"^features\[(\d+)\]")


@dataclass(frozen=True)
class Entscheidung:
    art: str                        # behalten | weg | neu
    grund: str = ""
    achse: int | None = None        # Modellachse des neuen Maßes
    von: float | None = None        # Teilfläche (Bezug)
    bis: float | None = None        # Merkmal


BEHALTEN = Entscheidung("behalten")


def _parameter(spec: dict) -> dict:
    roh = spec.get("parameter") or {}
    try:
        return {k: auswerten(v, roh) for k, v in roh.items()}
    except AusdruckFehler:
        return dict(roh)


def _element(spec: dict, pfad: str) -> dict | None:
    """Skizzenelement eines Pfads `features[i].skizze.elemente[j].…`."""
    m = re.match(r"^features\[(\d+)\]\.skizze\.elemente\[(\d+)\]", pfad)
    if not m:
        return None
    try:
        return spec["features"][int(m.group(1))]["skizze"]["elemente"][int(m.group(2))]
    except (KeyError, IndexError, TypeError):
        return None


def _wert(x, p: dict) -> float | None:
    try:
        return float(auswerten(x, p))
    except (AusdruckFehler, TypeError, ValueError):
        return None


def _flaechenlage(modell: Modell, achse: int, anker) -> float | None:
    """Lage eines Flächenankers `{feature, flaeche}` quer zur Achse im Quadermodell; None sonst."""
    if not isinstance(anker, dict) or not isinstance(anker.get("flaeche"), str) or "feature" not in anker:
        return None
    if anker["flaeche"][1:] not in ("x", "y", "z") or "xyz".index(anker["flaeche"][1]) != achse \
            or anker["feature"] not in modell.quader:
        return None
    return modell.quader[anker["feature"]].flaeche(anker["flaeche"])


def _bezugsanker(spec: dict) -> list[dict]:
    """Flächenanker aller `bezug: {flaeche: …}` der Features (an Bohrungen und Skizzenelementen, beliebig tief)."""
    def bezuege_in(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k == "bezug" and isinstance(v, dict):
                    yield from (e for b in v.values() for e in (b if isinstance(b, list) else [b]))
                else:
                    yield from bezuege_in(v)
        elif isinstance(x, list):
            for v in x:
                yield from bezuege_in(v)

    return [e["flaeche"] for e in bezuege_in(spec.get("features", [])) if isinstance(e, dict)
            and isinstance(e.get("flaeche"), dict)]


def _anker_flaechen(spec: dict, modell: Modell, achse: int) -> tuple[list[float], list[float]]:
    """(Bezüge aus `bezuege`, Anlageflächen aus `bezug: {flaeche: …}` der Features) quer zur Achse."""
    bezuege = [x for a in (spec.get("bezuege") or {}).values() if (x := _flaechenlage(modell, achse, a)) is not None]
    anlagen = [x for a in _bezugsanker(spec) if (x := _flaechenlage(modell, achse, a)) is not None]
    return bezuege, anlagen


def _funktionsflaechen(spec: dict, modell: Modell, fid: str, achse: int) -> list[float]:
    """Flächen des Features quer zur Achse, die eine Funktion tragen (Zeichnungsprüfer lauf-6 Kamerahalter, 05.12.):
    in `pruefung.masse_pruefen` gegen einen Punkt oder ein anderes Feature gemessen (eine Dicke am selben Feature
    zählt nicht), oder Anker eines Bezugs (`bezuege`, `bezug: {flaeche: …}`)."""
    aus = []
    for mp in (spec.get("pruefung") or {}).get("masse_pruefen") or []:
        for a, b in ((mp.get("von"), mp.get("zu")), (mp.get("zu"), mp.get("von"))):
            if isinstance(a, dict) and a.get("feature") == fid and isinstance(b, dict) \
                    and ("punkt" in b or b.get("feature") not in (None, fid)):
                aus.append(_flaechenlage(modell, achse, a))
    for a in list((spec.get("bezuege") or {}).values()) + _bezugsanker(spec):
        if isinstance(a, dict) and a.get("feature") == fid:
            aus.append(_flaechenlage(modell, achse, a))
    return [x for x in aus if x is not None]


def _ursprung_aussen(modell: Modell, achse: int) -> bool:
    h = modell.huelle(achse)
    return h is not None and (0.0 < h[0] - EPS or 0.0 > h[1] + EPS)


def _ursprung_sicher_innen(modell: Modell) -> bool:
    """Liegt der Ursprung in der Hülle der bekannten Aufsätze (Review 04.12., 8)? Fehlende Aufsätze können sie nur
    vergrößern – der Ursprung liegt dann sicher im Teil (keine Meldung MASSBEZUG_UNGEPRUEFT)."""
    plus = [q for q in modell.quader.values() if q.op == "plus"]
    return bool(plus) and all(min(q.lo[a] for q in plus) - EPS <= 0.0 <= max(q.hi[a] for q in plus) + EPS
                              for a in range(3))


def _einfacher_grundkoerper(spec: dict, fid: str) -> bool:
    """Grundkörper aus genau einem Rechteck oder Kreis: seine Größe legt alle Kanten fest (Review 04.12., 1)."""
    f = next((f for f in spec.get("features", []) if f.get("id") == fid), {})
    elemente = (f.get("skizze") or {}).get("elemente") or []
    return len(elemente) == 1 and isinstance(elemente[0], dict) and ("rechteck" in elemente[0] or "kreis" in elemente[0])


def _buendig(spec: dict, modell: Modell, fid: str, achse: int, lagen: list[float]) -> bool:
    """Liegt eine der Lagen auf einer Fläche eines Aufsatzes, der in der Spec vor dem Feature steht (quer zur Achse)?
    Nur frühere: zwei Aufsätze, die nur aneinander liegen, verlören sonst beide ihre Lage."""
    reihe = {f.get("id"): i for i, f in enumerate(spec.get("features", []))}
    vorher = [c for q in modell.quader.values() if q.op == "plus" and reihe.get(q.fid, 1 << 30) < reihe.get(fid, -1)
              for c in (q.lo[achse], q.hi[achse])]
    return any(abs(x - c) < EPS for x in lagen for c in vorher)


def _bezugsflaeche(spec: dict, modell: Modell, achse: int, c: float, ohne: tuple = ()) -> float | None:
    """Nächste Bezugs-, sonst Anlage- oder Hüllfläche quer zur Achse; nie c selbst und nie die eigenen Kanten `ohne`
    (Review-Nachfrage 04.12.: ein überstehender Aufsatz bildet selbst die Hüllfläche)."""
    bezuege, anlagen = _anker_flaechen(spec, modell, achse)
    h = modell.huelle(achse)
    for gruppe in (bezuege, anlagen + (list(h) if h else [])):
        kandidaten = [x for x in gruppe if abs(x - c) > EPS and all(abs(x - k) > EPS for k in ohne)]
        if kandidaten:
            return min(kandidaten, key=lambda x: (abs(x - c), x))
    return None


def _ort(spec: dict, modell: Modell, fid: str, m: dict, p: dict) -> tuple[int, float, list[float]] | None:
    """(Modellachse, Lage des gemessenen Punkts, Lagen der Elementkanten auf dieser Achse) eines Lagemaßes zum Ursprung
    oder eines Ebenenversatzes; None, wenn das Modell es nicht kennt."""
    pfad = m.get("pfad", "")
    if m.get("art") == "versatz":
        q = modell.quader.get(fid)
        if q is None or not pfad.endswith("skizze.ebene.versatz.abstand"):
            return None
        a = q.ebene.achse
        return a, q.ebene.lage, [q.lo[a], q.hi[a]]
    se = modell.ebenen.get(fid)
    i = _INDEX.search(pfad)
    if se is None or i is None or int(i.group(1)) > 1 or not isinstance(m.get("roh"), (str, int, float)):
        return None
    w = _wert(m["roh"], p)
    if w is None:
        return None
    achse, s = uv_modell(se.orientierung, int(i.group(1)))
    kanten = [s * w]
    e = _element(spec, pfad)
    # Kanten aus der Größe nur, wo die Mitte sie festlegt (Review 04.12., 2: bei Polygon/Kontur zählte über die Hülle
    # auch eine innere Ecke als bündig)
    if e is not None and any(k in e for k in ("rechteck", "kreis", "langloch")) and (g := _uv_grenzen(e, p)) is not None:
        j = int(i.group(1))
        kanten = [s * g[j], s * g[j + 2]]
    return achse, s * w, kanten


def entscheide(spec: dict, modell: Modell, fid: str, m: dict, basis: str | None) -> Entscheidung:
    """Was aus einem Maß des Protokolls wird (Punkt 1). Nur Lagemaße zum Ursprung und Ebenenversätze von Features im
    Quadermodell werden umgestellt, und nur wenn der Ursprung auf ihrer Achse außerhalb des Teils liegt."""
    if not (m.get("art") == "versatz" or (m.get("art") == "lage" and m.get("bezug") == "ursprung")):
        return BEHALTEN
    p = _parameter(spec)
    ort = _ort(spec, modell, fid, m, p)
    if ort is None or modell.huelle(ort[0]) is None:
        # Rückfall (wie bisher): nur still, wenn der Ursprung sicher im Teil liegt (Hülle auf allen Achsen bekannt, oder
        # in der Hülle der bekannten Aufsätze – Review 04.12., 8)
        if all((h := modell.huelle(a)) is not None and not _ursprung_aussen(modell, a) for a in range(3)) \
                or _ursprung_sicher_innen(modell):
            return BEHALTEN
        fehlt = ", ".join(f"{k} ({v})" for k, v in modell.fehlt.items() if k in modell.aufsaetze or k == fid) \
            or "Ebene des Maßes"
        return Entscheidung("behalten", f"ungeprueft: Quadermodell ohne {fehlt}")
    achse, c, kanten = ort
    if not _ursprung_aussen(modell, achse):
        return BEHALTEN
    if fid == basis and _einfacher_grundkoerper(spec, fid):
        return Entscheidung("weg", "Grundkörper: nur Größe")
    if _buendig(spec, modell, fid, achse, kanten):
        return Entscheidung("weg", "bündig mit einem anderen Aufsatz")
    r = _bezugsflaeche(spec, modell, achse, c, tuple(kanten))
    if r is None:
        return BEHALTEN
    ziel = c
    e = _element(spec, m.get("pfad", ""))
    rechteck = e is not None and "rechteck" in e and len(kanten) == 2 and m.get("art") == "lage"
    if rechteck:
        ziel = min(kanten, key=lambda x: (abs(x - r), x))   # Rechteckmitte hat keine Kante: die nähere Rechteckkante
    if rechteck or m.get("art") == "versatz":
        # Funktionsmaß direkt (05.12.): eine Kante, die eine Funktionsfläche ist, geht vor der Skizzenebene bzw. der
        # näheren Kante (Kamerahalter: Montagefläche 2,50 ab der Anlagekante statt Skizzenebene 7,50)
        funktion = [k for k in kanten if any(abs(k - f) < EPS for f in _funktionsflaechen(spec, modell, fid, achse))]
        if funktion:
            ziel = min(funktion, key=lambda x: (abs(x - r), x))
    if rechteck and abs(ziel - r) < EPS:
        return Entscheidung("weg", "bündig mit der Bezugsfläche")
    return Entscheidung("neu", "Lage zur Teilfläche", achse, round(r, 6), round(ziel, 6))


def steigung(spec: dict, fid: str, m: dict, basis: str | None, treiber: str, h: float = 1e-3) -> float | None:
    """Wie ändert sich das neue Maß (Betrag von bis − von), wenn der Treiber um `h` wächst (Review 04.12., 4)? +1: die
    Toleranz des Treibers gilt unverändert, −1: mit getauschten Abmaßen, sonst (0: Bezug und Merkmal wandern mit) trägt
    das Maß sie nicht. None, wenn es sich nicht rechnen lässt."""
    from swki.zeichnung.quader import quadermodell

    p = _parameter(spec)
    if not isinstance(p.get(treiber), (int, float)):
        return None
    vorher = entscheide(spec, quadermodell(spec), fid, m, basis)
    neu_spec = dict(spec, parameter={**(spec.get("parameter") or {}), treiber: p[treiber] + h})
    nachher = entscheide(neu_spec, quadermodell(neu_spec), fid, m, basis)
    if vorher.art != "neu" or nachher.art != "neu":
        return None
    return (abs(nachher.bis - nachher.von) - abs(vorher.bis - vorher.von)) / h


def strecke(spec: dict, modell: Modell, fid: str, m: dict) -> tuple[int, float, float] | None:
    """(Modellachse, von, bis) einer Größe (Rechteckbreite/-höhe) oder Tiefe (`ende.tiefe`) im Quadermodell (Punkt 2)."""
    pfad = m.get("pfad", "")
    q = modell.quader.get(fid)
    if q is None:
        return None
    if pfad.endswith(".ende.tiefe"):
        a = q.ebene.achse
        return a, round(q.lo[a], 4), round(q.hi[a], 4)
    if m.get("art") != "groesse" or not (pfad.endswith("rechteck.breite") or pfad.endswith("rechteck.hoehe")):
        return None
    e = _element(spec, pfad)
    g = _uv_grenzen(e, _parameter(spec)) if e else None
    if g is None:
        return None
    j = 0 if pfad.endswith("breite") else 1
    achse, s = uv_modell(q.ebene.orientierung, j)
    lo, hi = sorted((s * g[j], s * g[j + 2]))
    return achse, round(lo, 4), round(hi, 4)


def ungepruefte(spec: dict, protokoll: dict, modell: Modell) -> list[str]:
    """Meldungen MASSBEZUG_UNGEPRUEFT: Lagemaße zum Ursprung und Ebenenversätze, die das Quadermodell nicht entscheiden
    kann, obwohl der Ursprung außerhalb liegen könnte (Rückfall auf das bisherige Verhalten, nie still)."""
    from swki.zeichnung.ansichten import ist_drehteil

    if ist_drehteil(spec) and any(f.get("typ") == "rotation" for f in spec.get("features", [])):
        return []   # Drehteil: Längen ab der Bezugsplanfläche aus dem Profil, Ursprung auf der Achse (massplan_drehteil)
    basis = spec["features"][0]["id"] if spec.get("features") else None
    aus = []
    for knoten in protokoll.get("knoten", []):
        for m in knoten.get("masse") or []:
            e = entscheide(spec, modell, knoten.get("id"), m, basis)
            if e.art == "behalten" and e.grund.startswith("ungeprueft"):
                folge = ("Ebenenversatz entfällt wie bisher" if m.get("art") == "versatz"   # Review 04.12., 9
                         else "Lage zum Ursprung wie bisher")
                aus.append(f"MASSBEZUG_UNGEPRUEFT: {m.get('name')} ({knoten.get('id')}) – {e.grund[len('ungeprueft: '):]}; "
                           f"{folge}")
    return aus
