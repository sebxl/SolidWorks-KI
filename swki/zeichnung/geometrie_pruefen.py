"""Reine Geometrie für die Zeichnungsprüfung (ohne SolidWorks). Alle Koordinaten in Blatt-mm.

Strecke = ((x0, y0), (x1, y1)), Rechteck = (x0, y0, x1, y1).
"""
from __future__ import annotations

import math

# Rechteck-Tests teilen die Semantik mit der Lesbarkeitsprüfung (Liang-Barsky bzw. echte Überlappung).
from swki.zeichnung.lesbarkeit import _schneidet, _ueberlappt

TOL_MM = 0.2
KOLLINEAR_MIN_MM = 1.0

Strecke = tuple[tuple[float, float], tuple[float, float]]
Rechteck = tuple[float, float, float, float]


def _laenge(s: Strecke) -> float:
    return math.hypot(s[1][0] - s[0][0], s[1][1] - s[0][1])


def kreuzen(a: Strecke, b: Strecke, tol: float = TOL_MM) -> bool:
    """Echter Schnitt im Inneren beider Strecken. Berührung an einem Ende (Abstand <= tol) zählt nicht.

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
    return (tol < t * la < la - tol) and (tol < u * lb < lb - tol)


def deckungsgleich(a: Strecke, b: Strecke, tol: float = TOL_MM) -> float:
    """Überlappungslänge kollinearer Strecken in mm (0, wenn nicht kollinear oder nur Endpunkt gemeinsam)."""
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
    return bool(_schneidet(s[0], s[1], r))


def rechtecke_ueberlappen(a: Rechteck, b: Rechteck) -> bool:
    return bool(_ueberlappt(a, b))


def kreuzungen_mit(s: Strecke, kanten: list[Strecke]) -> int:
    return sum(1 for k in kanten if kreuzen(s, k))
