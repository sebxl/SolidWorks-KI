"""Mittellinien für Maße mit Mittenbezug (Z1.3 Stufe 2, Nachtrag; Nutzer 18.11.2026: Maße ab Teilmitte ohne gezeichnete
Mittellinie). Reine Geometrie in Blatt-mm; gezeichnet wird in `zeichnen` mit `ISketchManager.CreateCenterLine`
(erscheint im PDF als dünne Strichpunktlinie, spikes/z1_diag_mittellinie.py).

Ein Maß mit `bezug: ursprung`/`mitte` (Maßprotokoll) setzt mit einer Hilfslinie an einem Punkt an, der weder auf einer
sichtbaren Kante noch auf einem Kreismittelpunkt liegt – dort fehlt die Mittellinie. Waagrechte Maße (Hilfslinie
senkrecht) bekommen eine senkrechte Mittellinie durch diesen Punkt, senkrechte Maße eine waagrechte; jede Linie läuft
über den ganzen Körper und `ueberstand` darüber hinaus (ISO 128-2: Mittellinien wenig über den Umriss).
"""

import math

TOLERANZ_MM = 0.4
RADIUS_TOL_MM = 0.05  # zwei Bögen eines Langlochs: gleicher Radius
ECKE_MM = 6.0  # gedachte scharfe Ecke einer gerundeten Kante: so weit hinter dem Kantenende (Blatt-mm)


def bezugspunkt(anfang: tuple[float, float], ende: tuple[float, float], luecke: float) -> tuple[float, float]:
    """Hilfslinie von `anfang` (am Bezug) bis `ende` (über die Maßlinie): der Bezug liegt `luecke` vor dem Anfang."""
    d = math.dist(anfang, ende)
    if d < 1e-9:
        return anfang
    return (round(anfang[0] - (ende[0] - anfang[0]) / d * luecke, 6),
            round(anfang[1] - (ende[1] - anfang[1]) / d * luecke, 6))


def _abstand(p, a, b) -> float:
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = dx * dx + dy * dy
    t = 0.0 if n < 1e-12 else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n))
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


def _auf_verlaengerung(p, a, b, toleranz: float) -> bool:
    """Liegt p auf der Geraden durch a–b, höchstens `ECKE_MM` hinter einem Ende (gedachte scharfe Ecke)?"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = (dx * dx + dy * dy) ** 0.5
    if n < 1e-9:
        return False
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / n
    quer = abs((p[0] - a[0]) * dy - (p[1] - a[1]) * dx) / n
    return quer <= toleranz and -ECKE_MM <= t <= n + ECKE_MM


def _legt_fest(p, a, b, richtung: str | None, toleranz: float) -> bool:
    """Legt die gerade Kante a–b die gemessene Koordinate von p fest? Nicht, wenn sie parallel zur Messrichtung läuft
    (h misst x, v misst y) und p nicht auf einem ihrer Endpunkte liegt (Live 19.11.: „24,00“ in halber Höhe der
    senkrechten Plattenkante)."""
    if not _auf_verlaengerung(p, a, b, toleranz):
        return False
    dx, dy = abs(b[0] - a[0]), abs(b[1] - a[1])
    parallel = (richtung == "h" and dy < 0.1 * dx) or (richtung == "v" and dx < 0.1 * dy)
    return not parallel or min(math.dist(p, a), math.dist(p, b)) <= toleranz


def _kreisbezug(p, mitte, r: float, richtung: str | None, toleranz: float) -> bool:
    """Bezug auf einen Kreismittelpunkt: SolidWorks beginnt die Hilfslinie außen am Kreis (Live 19.11.), der Punkt
    liegt also auf der Achse durch die Mitte (gemessene Koordinate gleich), höchstens Radius + Lücke + Toleranz weg."""
    if math.dist(p, mitte) <= toleranz:
        return True
    gemessen, quer = (0, 1) if richtung == "h" else (1, 0)
    return (richtung in ("h", "v") and abs(p[gemessen] - mitte[gemessen]) <= toleranz
            and abs(p[quer] - mitte[quer]) <= r + 1.0 + toleranz)


def ohne_kante(p: tuple[float, float], strecken: list[tuple], kreise: list[tuple[tuple[float, float], float]],
               gebogen: list[tuple] = (), richtung: str | None = None, toleranz: float = TOLERANZ_MM) -> bool:
    """Liegt der Bezugspunkt frei – keine gerade Kante (oder ihre gedachte scharfe Ecke, Live 19.11.: 50/30 der
    gerundeten Tasche) legt die gemessene Koordinate fest (`richtung` h/v des Maßes), kein Bogen (`gebogen`: Stücke,
    ohne Verlängerung) und kein Kreismittelpunkt (`kreise`: Mitte, Radius in Blatt-mm) trägt ihn?"""
    return (not any(_legt_fest(p, a, b, richtung, toleranz) for a, b in strecken)
            and not any(_abstand(p, a, b) <= toleranz for a, b in gebogen)
            and not any(_kreisbezug(p, m, r, richtung, toleranz) for m, r in kreise))


def langloch(p: tuple[float, float], boegen: list[tuple[tuple[float, float], float]],
             toleranz: float = TOLERANZ_MM) -> tuple[tuple[float, float], tuple[float, float], float] | None:
    """Liegt der Bezugspunkt p in der Mitte eines Langlochs? `boegen`: Bögen eines Merkmals (Mitte, Radius in Blatt-mm).
    Ein Langloch sind zwei Bögen gleichen Radius mit getrennten Mitten, p liegt mittig zwischen ihnen (Plan 2026-12-04,
    Nachbesserung A: Lage der Langlochmitte ab Anlagekante). Liefert (Mitte 1, Mitte 2, Radius), Mitten sortiert; unter
    mehreren Paaren das kürzeste; sonst None."""
    treffer = []
    for i, (m1, r1) in enumerate(boegen):
        for m2, r2 in boegen[i + 1:]:
            if abs(r1 - r2) > RADIUS_TOL_MM or math.dist(m1, m2) <= toleranz:
                continue
            if math.dist(p, ((m1[0] + m2[0]) / 2, (m1[1] + m2[1]) / 2)) <= toleranz:
                treffer.append((math.dist(m1, m2), tuple(sorted((tuple(m1), tuple(m2)))), r1))
    if not treffer:
        return None
    _, (a, b), r = min(treffer)
    return a, b, r


def langloch_linie(p: tuple[float, float], richtung: str, loch: tuple, ueberstand: float
                   ) -> tuple[tuple[float, float], tuple[float, float]]:
    """Mittellinie eines Langlochs durch seine Mitte p quer zur Messrichtung: waagrechtes Maß („h“) → senkrechte Linie,
    senkrechtes Maß → waagrechte; Länge über das Langloch (Hüllrechteck der Bögen) und `ueberstand` hinaus (ISO 128-2:
    Mittellinien wenig über den Umriss des Merkmals, nicht über den ganzen Körper)."""
    (ax, ay), (bx, by), r = loch
    if richtung == "h":
        return (p[0], min(ay, by) - r - ueberstand), (p[0], max(ay, by) + r + ueberstand)
    return (min(ax, bx) - r - ueberstand, p[1]), (max(ax, bx) + r + ueberstand, p[1])


def linien(bezuege: list[tuple[str, tuple[float, float]]], box: tuple[float, float, float, float],
           ueberstand: float) -> list[tuple[tuple[float, float], tuple[float, float]]]:
    """Je Richtung und Koordinate eine Linie über den Körper (`box` = x0, y0, x1, y1). `bezuege`: (h|v, Punkt);
    h = waagrechtes Maß → senkrechte Linie bei x, v = senkrechtes Maß → waagrechte Linie bei y."""
    x0, y0, x1, y1 = box
    senkrecht, waagrecht = [], []
    for richtung, (x, y) in bezuege:
        ziel, wert = (senkrecht, x) if richtung == "h" else (waagrecht, y)
        if not any(abs(wert - w) <= TOLERANZ_MM for w in ziel):
            ziel.append(wert)
    return ([((x, y0 - ueberstand), (x, y1 + ueberstand)) for x in senkrecht]
            + [((x0 - ueberstand, y), (x1 + ueberstand, y)) for y in waagrecht])
