"""Maße außen an der eigenen Ansicht (Nutzer 04.12.2026, Kamerasäule AP68-KS-R2, A3 1:2): Die senkrechten Maße der
Hauptansicht standen in der Lücke zur Seitenansicht, ihre Hilfslinien liefen bis in die Seitenansicht, 162,9 der
Seitenansicht und 55 der Hauptansicht lagen auf derselben Linie; oben und unten verbanden Hilfslinien beide Ansichten zu
einem Rechteck. Die Reihenanlage (`reihen.py`) behielt die Seite, die SolidWorks gewählt hatte, und kannte die
Nachbaransicht nicht.

- `vorwahl`: Maße einer Richtung kommen auf die Seite der Ansicht, die nicht zu einer Nachbaransicht zeigt, solange
  dort Platz ist (Tiefe der Reihen bis zur nächsten Ansicht, zum Zeichenfeld oder Schriftfeld). Ein Maß wechselt nur,
  wenn seine Hilfslinien dadurch höchstens `UMWEG_MM` länger werden (DIN 406-11: Hilfslinien kurz, Maß nahe am
  Formelement; die Lagemaße der Bohrungen am unteren Ende der Säule liefen oben über 100 mm durch das Teil).
  Zeigen beide oder keine Seite zu einer Nachbaransicht, bleibt die Seite.
- `abstaende`: Bleiben danach Maße zweier Ansichten in ihrer gemeinsamen Lücke und reicht sie nicht, rückt die
  Nachbaransicht (nie die Hauptansicht) entlang ihrer Flucht weg, soweit ihr eigener Platz reicht; sonst
  ANSICHTEN_ENG.
- `hilfslinien_fremd`: Hilfslinien eines Maßes, die in den Körper einer anderen Ansicht reichen (samt `FREMD_RAND_MM`),
  für die Zeichnungsprüfung (Z-LES-1) und die Meldung von `swki zeichnen`.

Alle Werte in Blatt-mm. Richtung wie `reihen.LinMass`: „h“ = Maßlinie waagrecht (Maße über/unter der Ansicht), „v“ =
Maßlinie senkrecht (Maße links/rechts).
"""

from dataclasses import replace

from swki.zeichnung.lesbarkeit import _schneidet
from swki.zeichnung.reihen import LinMass, reihen, seite

ZAHL_MM = 5.0         # Maßzahl samt Abstand jenseits der äußersten Maßlinie
UMWEG_MM = 30.0       # Seitenwechsel nur, wenn die Hilfslinien dadurch höchstens so viel länger werden
FREMD_RAND_MM = 3.0   # so nah am Körper einer anderen Ansicht gilt eine Hilfslinie als hineinreichend
LUECKE_MM = 4.0       # Abstand zwischen den Maßen zweier Nachbaransichten in ihrer Lücke
EPS = 0.05

Rechteck = tuple[float, float, float, float]


def _seitenmass(umriss: Rechteck, richtung: str, s: str):
    """(Kante der Seite, Band entlang (lo, hi), Index quer, Index entlang) einer Ansichtsseite."""
    x0, y0, x1, y1 = umriss
    if richtung == "h":
        return (y1 if s == "+" else y0), (x0, x1), 1, 0
    return (x1 if s == "+" else x0), (y0, y1), 0, 1


def platz(umriss: Rechteck, richtung: str, s: str, hindernisse: list[tuple[Rechteck, bool]],
          feld: Rechteck) -> tuple[float, bool]:
    """Freie Tiefe vor der Seite `s` („+“/„-“) der Ansicht bis zum nächsten Hindernis im Band der Ansicht und ob dort
    eine Ansicht steht. `hindernisse`: (Rechteck, ist Ansicht) – andere Ansichten (Umriss) und Sperrflächen
    (Schriftfeld, Logo, Band der Sammelangaben)."""
    kante, (lo, hi), q, e = _seitenmass(umriss, richtung, s)
    grenze = feld[q + 2] if s == "+" else feld[q]
    frei, nachbar = abs(grenze - kante), False
    for r, ansicht in hindernisse:
        if not (r[e] < hi - EPS and r[e + 2] > lo + EPS):
            continue
        d = r[q] - kante if s == "+" else kante - r[q + 2]
        if d < -EPS:
            continue
        frei = min(frei, max(d, 0.0))
        nachbar = nachbar or ansicht
    return frei, nachbar


def auf_seite(m: LinMass, umriss: Rechteck, ziel: str) -> LinMass:
    """Dasselbe Maß auf der Seite `ziel` (`reihen.seite` liest die Seite aus der Lage der Maßlinie)."""
    lo, hi = (umriss[1], umriss[3]) if m.richtung == "h" else (umriss[0], umriss[2])
    return replace(m, lage=hi + 1.0 if ziel == "+" else lo - 1.0)


def tiefen(masse: list[LinMass], umriss: Rechteck,
           vorlauf: dict[tuple[str, str], float] | None = None) -> dict[tuple[str, str], float]:
    """Tiefe je (Richtung, Seite) vom Umriss bis hinter die Zahl des äußersten Maßes, nach der Reihenanlage."""
    lage = reihen(masse, umriss, vorlauf)
    aus: dict[tuple[str, str], float] = {}
    for m in masse:
        s = seite(m, umriss)
        kante = _seitenmass(umriss, m.richtung, s)[0]
        t = abs(lage[m.schluessel][1] - kante) + ZAHL_MM
        aus[(m.richtung, s)] = max(aus.get((m.richtung, s), 0.0), t)
    return aus


def _laenge(m: LinMass, umriss: Rechteck, s: str) -> float:
    """Längste Hilfslinie bis zur Kante der Seite `s` (ohne Fußpunkte: 0)."""
    if m.fuss is None:
        return 0.0
    kante = _seitenmass(umriss, m.richtung, s)[0]
    return max(abs(kante - f) for f in m.fuss)


def umweg(m: LinMass, umriss: Rechteck, ziel: str) -> float:
    """Um so viel werden die Hilfslinien länger, wenn das Maß von seiner heutigen Seite auf `ziel` wechselt."""
    return _laenge(m, umriss, ziel) - _laenge(m, umriss, seite(m, umriss))


def vorwahl(masse: list[LinMass], umriss: Rechteck, hindernisse: list[tuple[Rechteck, bool]],
            feld: Rechteck) -> dict[object, str]:
    """Zielseite je Maß, das wechseln soll (Schlüssel → „+“/„-“); Maße ohne Eintrag bleiben, wo sie sind. Je Richtung:
    zeigt genau eine Seite zu einer Nachbaransicht, kommen die Maße auf die andere, wenn ihre Hilfslinien dabei
    höchstens `UMWEG_MM` länger werden – kurze Spannen zuerst, nur so viele, wie die Tiefe dort zulässt."""
    aus: dict[object, str] = {}
    for richtung in ("h", "v"):
        gruppe = [m for m in masse if m.richtung == richtung]
        if not gruppe:
            continue
        p = {s: platz(umriss, richtung, s, hindernisse, feld) for s in ("+", "-")}
        if p["+"][1] == p["-"][1]:
            continue
        fern = "-" if p["+"][1] else "+"
        kandidaten = sorted((m for m in gruppe if seite(m, umriss) != fern and umweg(m, umriss, fern) <= UMWEG_MM),
                            key=lambda m: (abs(m.bis - m.von), str(m.schluessel)))
        bleibt_fern = [m for m in gruppe if seite(m, umriss) == fern]
        gewaehlt: list[LinMass] = []
        for m in kandidaten:
            versuch = bleibt_fern + [auf_seite(n, umriss, fern) for n in gewaehlt + [m]]
            if tiefen(versuch, umriss).get((richtung, fern), 0.0) <= p[fern][0]:
                gewaehlt.append(m)
        aus.update({m.schluessel: fern for m in gewaehlt})
    return aus


def gewaehlt(masse: list[LinMass], umriss: Rechteck, wahl: dict[object, str]) -> list[LinMass]:
    return [auf_seite(m, umriss, wahl[m.schluessel]) if m.schluessel in wahl else m for m in masse]


def _beziehung(a: Rechteck, b: Rechteck) -> tuple[str, str, float] | None:
    """Liegt b neben a (Richtung der Maße, die in die Lücke zeigen; Seite von a, auf der b liegt; Lücke)?"""
    if b[1] < a[3] - EPS and b[3] > a[1] + EPS:          # gleiche Höhe: links oder rechts
        if b[2] <= a[0] + EPS:
            return "v", "-", a[0] - b[2]
        if b[0] >= a[2] - EPS:
            return "v", "+", b[0] - a[2]
    if b[0] < a[2] - EPS and b[2] > a[0] + EPS:          # gleiche Flucht: darunter oder darüber
        if b[3] <= a[1] + EPS:
            return "h", "-", a[1] - b[3]
        if b[1] >= a[3] - EPS:
            return "h", "+", b[1] - a[3]
    return None


def abstaende(umrisse: dict[str, Rechteck], masse: dict[str, list[LinMass]], fest: set[str], feld: Rechteck,
              sperren: list[Rechteck], anker: str = "haupt") -> tuple[dict[str, tuple[float, float]], list[str]]:
    """Verschiebung (dx, dy) je Nachbaransicht des Ankers, damit die Maße beider (nach `vorwahl`) samt `LUECKE_MM` in
    die Lücke passen. Gerückt wird nur weg vom Anker und nur so weit, wie vor der abgewandten Seite Platz für die
    Ansicht samt ihren Maßen dort bleibt; fehlt Platz: ANSICHTEN_ENG. Ansichten in `fest` (Anker, Einzelheit und ihre
    Elternansicht) rücken nie."""
    if anker not in umrisse:
        return {}, []

    def hindernisse(rolle: str) -> list[tuple[Rechteck, bool]]:
        return [(u, True) for r, u in umrisse.items() if r != rolle] + [(s, False) for s in sperren]

    def gesetzt(rolle: str) -> dict[tuple[str, str], float]:
        u = umrisse[rolle]
        return tiefen(gewaehlt(masse.get(rolle, []), u, vorwahl(masse.get(rolle, []), u, hindernisse(rolle), feld)), u)

    a = umrisse[anker]
    t_anker = gesetzt(anker)
    aus, meldungen = {}, []
    for rolle, b in umrisse.items():
        if rolle == anker or rolle in fest:
            continue
        bez = _beziehung(a, b)
        if bez is None:
            continue
        richtung, s, luecke = bez
        gegen = "-" if s == "+" else "+"
        t_b = gesetzt(rolle)
        ta, tb = t_anker.get((richtung, s), 0.0), t_b.get((richtung, gegen), 0.0)
        if not (ta or tb):
            continue
        fehlt = ta + tb + LUECKE_MM - luecke
        if fehlt <= EPS:
            continue
        frei = platz(b, richtung, s, hindernisse(rolle), feld)[0] - t_b.get((richtung, s), 0.0)
        weg = max(0.0, min(fehlt, frei))
        if weg > EPS:
            d = weg if s == "+" else -weg
            aus[rolle] = (d, 0.0) if richtung == "v" else (0.0, d)
        if weg < fehlt - EPS:
            meldungen.append(f"ANSICHTEN_ENG: {rolle} – Lücke zu {anker} {luecke + weg:.1f} mm, Maße beider brauchen "
                             f"{ta + tb + LUECKE_MM:.1f} mm (kein Platz auf dem Blatt)")
    return aus, meldungen


def hilfslinien_fremd(masse: list[tuple[str, str, tuple]], koerper: dict[str, Rechteck | None],
                      rand: float = FREMD_RAND_MM) -> list[tuple[str, str, str]]:
    """(Ansicht, Maß, fremde Ansicht) je Maß, dessen Hilfslinie in den Körper einer anderen Ansicht reicht (Rechteck
    der sichtbaren Kanten um `rand` vergrößert). `masse`: (Ansicht, Maß, Hilfslinien als ((x, y), (x, y)) …).
    Ansichten ohne Körper (None, etwa die Einzelheit im Rückleser) werden übergangen."""
    aus = []
    for ansicht, name, linien in masse:
        for fremd, k in koerper.items():
            if fremd == ansicht or k is None:
                continue
            r = (k[0] - rand, k[1] - rand, k[2] + rand, k[3] + rand)
            if any(_schneidet(a, e, r) for a, e in linien):
                aus.append((ansicht, name, fremd))
    return aus
