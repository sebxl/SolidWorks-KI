"""Reine Geometrie für die Zeichnungsprüfung (ohne SolidWorks). Alle Koordinaten in Blatt-mm.

Strecke = ((x0, y0), (x1, y1)), Rechteck = (x0, y0, x1, y1).
"""
from __future__ import annotations

import math
from collections.abc import Sequence

# Rechteck-Tests teilen die Semantik mit der Lesbarkeitsprüfung (Liang-Barsky bzw. echte Überlappung).
from swki.zeichnung.lesbarkeit import _schneidet, _ueberlappt

TOL_MM = 0.2
KOLLINEAR_MIN_MM = 1.0

Strecke = tuple[tuple[float, float], tuple[float, float]]
Rechteck = tuple[float, float, float, float]


def _laenge(s: Strecke) -> float:
    return math.hypot(s[1][0] - s[0][0], s[1][1] - s[0][1])


def abstand(p: tuple[float, float], s: Strecke) -> float:
    """Kürzester Abstand des Punkts p zur Strecke s (nicht zur Geraden)."""
    (ax, ay), (bx, by) = s
    dx, dy = bx - ax, by - ay
    nn = dx * dx + dy * dy
    t = 0.0 if nn < 1e-18 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / nn))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def _seite(p: tuple[float, float], s: Strecke, tol: float) -> int:
    """+1/-1: p liegt links/rechts der Geraden durch s (weiter als tol), 0: auf ihr."""
    (ax, ay), (bx, by) = s
    la = _laenge(s)
    d = ((bx - ax) * (p[1] - ay) - (by - ay) * (p[0] - ax)) / la
    return 0 if abs(d) <= tol else (1 if d > 0 else -1)


def kreuzen(a: Strecke, b: Strecke, tol: float = TOL_MM) -> bool:
    """Echter Schnitt im Inneren beider Strecken. Berührung zählt nicht: liegt ein Endpunkt einer Strecke höchstens tol
    (kürzester Abstand, quer gemessen) neben der anderen Strecke, ist das ein Stoß (Hilfslinie endet an der Maßlinie,
    Hinweislinie endet an der Kante), auch bei schräger Lage. Parallele und fast kollineare Strecken, die sich im
    Rahmen von tol decken (`deckungsgleich` > 0 in einer der beiden Richtungen), kreuzen nicht: dort gilt die Deckung.

    Eigene Funktion statt reihen._kreuzt: dort zählt Endpunkt-Berührung mit; hier nicht.
    """
    (ax, ay), (bx, by) = a
    (cx, cy), (dx, dy) = b
    r = (bx - ax, by - ay)
    s = (dx - cx, dy - cy)
    nenner = r[0] * s[1] - r[1] * s[0]
    la, lb = _laenge(a), _laenge(b)
    if la < 1e-9 or lb < 1e-9 or abs(nenner) < 1e-9 * la * lb:
        return False                                  # Punkt oder parallel (Deckung: deckungsgleich)
    t = ((cx - ax) * s[1] - (cy - ay) * s[0]) / nenner
    u = ((cx - ax) * r[1] - (cy - ay) * r[0]) / nenner
    if not (0.0 <= t <= 1.0 and 0.0 <= u <= 1.0):
        return False
    if any(abstand(p, b) <= tol for p in a) or any(abstand(p, a) <= tol for p in b):
        return False                                  # Stoß an einem Ende
    return deckungsgleich(a, b, tol) == 0.0 and deckungsgleich(b, a, tol) == 0.0


def deckungsgleich(a: Strecke, b: Strecke, tol: float = TOL_MM) -> float:
    """Überlappungslänge kollinearer Strecken in mm (0, wenn nicht kollinear oder nur Endpunkt gemeinsam). Geprüft wird,
    ob beide Endpunkte von b höchstens tol neben der Geraden durch a liegen (nicht symmetrisch). Den Mindestwert für
    einen Befund (`KOLLINEAR_MIN_MM`) setzt der Aufrufer."""
    la = _laenge(a)
    if la < 1e-9 or _laenge(b) < 1e-9:
        return 0.0
    ex, ey = (a[1][0] - a[0][0]) / la, (a[1][1] - a[0][1]) / la
    # Abstand beider Endpunkte von b zur Geraden a
    for p in b:
        if abs((p[0] - a[0][0]) * ey - (p[1] - a[0][1]) * ex) > tol:
            return 0.0
    t = sorted((((p[0] - a[0][0]) * ex + (p[1] - a[0][1]) * ey) for p in b))
    return max(0.0, min(la, t[1]) - max(0.0, t[0]))


def rechteck_trifft(r: Rechteck, s: Strecke) -> bool:
    """Trifft die Strecke das Rechteck? Berührung des Rands zählt mit (Liang-Barsky, abgeschlossenes Rechteck); wer nur
    das Innere meint, verkleinert r vorher um die Toleranz."""
    return bool(_schneidet(s[0], s[1], r))


def rechtecke_ueberlappen(a: Rechteck, b: Rechteck) -> bool:
    """Echte Überlappung mit Fläche; Rechtecke, die sich nur an einer Kante oder Ecke berühren, überlappen nicht."""
    return bool(_ueberlappt(a, b))


def kreuzungen_mit(s: Strecke, kanten: Sequence[Strecke], tol: float = TOL_MM) -> int:
    """Wie oft quert s die Kanten (Kantenzug oder lose Strecken)? Jede echte Kreuzung (`kreuzen`) zählt einmal. Läuft s
    genau durch einen Eckpunkt, an dem Kanten enden, zählt das einmal, wenn die anderen Enden dieser Kanten auf beiden
    Seiten von s liegen (s tritt hindurch); liegen sie auf einer Seite, berührt s die Ecke nur. Endet s selbst an der
    Ecke, ist es ein Stoß."""
    n = 0
    ecken: list[tuple[tuple[float, float], int]] = []   # (Eckpunkt auf s, Seite des anderen Kantenendes)
    if _laenge(s) < 1e-9:
        return 0
    for k in kanten:
        if kreuzen(s, k, tol):
            n += 1
            continue
        for i, p in enumerate(k):
            if abstand(p, s) <= tol and math.dist(p, s[0]) > tol and math.dist(p, s[1]) > tol:
                ecken.append((p, _seite(k[1 - i], s, tol)))
    gruppen: list[tuple[tuple[float, float], set[int]]] = []
    for p, seite in ecken:
        for q, seiten in gruppen:
            if math.dist(p, q) <= 2 * tol:
                seiten.add(seite)
                break
        else:
            gruppen.append((p, {seite}))
    return n + sum(1 for _, seiten in gruppen if {1, -1} <= seiten)


def zuege_kreuzen(a: Sequence[Strecke], b: Sequence[Strecke], tol: float = TOL_MM) -> bool:
    """Kreuzen sich zwei Linienzüge (Hinweislinie mit Knick, gebrochene Maßlinie)? Auch der Durchgang durch einen Knick
    des anderen Zugs zählt (`kreuzungen_mit` von beiden Seiten)."""
    return any(kreuzungen_mit(s, b, tol) for s in a) or any(kreuzungen_mit(s, a, tol) for s in b)


def schnittpunkt(a: Strecke, b: Strecke) -> tuple[float, float] | None:
    """Schnittpunkt zweier Strecken, wenn sie sich kreuzen (`kreuzen`), sonst None."""
    if not kreuzen(a, b):
        return None
    (ax, ay), (bx, by) = a
    (cx, cy), (dx, dy) = b
    r, s = (bx - ax, by - ay), (dx - cx, dy - cy)
    t = ((cx - ax) * s[1] - (cy - ay) * s[0]) / (r[0] * s[1] - r[1] * s[0])
    return (ax + t * r[0], ay + t * r[1])
