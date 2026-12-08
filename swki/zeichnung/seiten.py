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

import math
from dataclasses import replace

from swki.zeichnung.lesbarkeit import _schneidet
from swki.zeichnung.reihen import ERSTE_MM, LinMass, reihen, seite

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


SCHRAFFUR_SCHRITT_MM = 0.25   # Abtastung einer Hilfslinie für die Länge in der Schraffur
SCHRAFFUR_VORTEIL_MM = 0.5    # so viel weniger Schraffur muss die Gegenseite haben


def _in_flaeche(p, strecken: list[tuple]) -> bool:
    """Gerade/ungerade Zahl der Schnitte eines Strahls nach rechts (wie `anforderungen_setzen._in_flaeche`)."""
    x, y = p
    innen = False
    for (ax, ay), (bx, by) in strecken:
        if (ay > y) != (by > y) and ax + (y - ay) * (bx - ax) / (by - ay) > x:
            innen = not innen
    return innen


RAND_MM = 0.05                # so nah an einem Rand der Schraffur liegt ein Punkt auf der Kante, nicht in der Fläche


def _auf_rand(p, strecken: list[tuple]) -> bool:
    x, y = p
    for (ax, ay), (bx, by) in strecken:
        dx, dy = bx - ax, by - ay
        t = 0.0 if dx == dy == 0 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
        if math.dist(p, (ax + t * dx, ay + t * dy)) < RAND_MM:
            return True
    return False


def strecke_in_schraffur(a, e, schraffur: list[tuple]) -> float:
    """Länge der Strecke a–e (Blatt-mm) in den schraffierten Flächen (Ränder `schraffur`, gerade/ungerade). Stücke auf
    einem Rand zählen nicht: eine Hilfslinie auf der Kante der geschnittenen Fläche läuft nicht durch die Schraffur
    (Rückleser lauf-6 Kamerahalter, 05.12.2026: gerade/ungerade auf dem Rand zählte zufällig 37,4 mm für die 10,00)."""
    laenge = math.dist(a, e)
    n = max(1, int(laenge / SCHRAFFUR_SCHRITT_MM))
    punkte = [(a[0] + (e[0] - a[0]) * (i + 0.5) / n, a[1] + (e[1] - a[1]) * (i + 0.5) / n) for i in range(n)]
    innen = sum(_in_flaeche(p, schraffur) and not _auf_rand(p, schraffur) for p in punkte)
    return laenge * innen / n


def _fuss(lage: float, richtung: str, s: str, kanten: list[tuple], vorgabe: float | None) -> float | None:
    """Anfang einer Hilfslinie (quer zur Messrichtung) an der Lage `lage` für die Seite `s`: das äußerste Ende der
    sichtbaren Kanten, die dort in Richtung der Hilfslinie liegen (SolidWorks setzt die Hilfslinie am Kantenende zur
    Maßlinie hin an); ohne solche Kante `vorgabe`."""
    q = 1 if richtung == "h" else 0       # Hilfslinie läuft entlang y (h) bzw. x (v)
    enden = [p[q] for a, e in kanten if abs(a[1 - q] - lage) < 0.05 and abs(e[1 - q] - lage) < 0.05
             and abs(a[q] - e[q]) > 0.05 for p in (a, e)]
    if not enden:
        return vorgabe
    return max(enden) if s == "+" else min(enden)


def schraffur_laenge(m: LinMass, umriss: Rechteck, s: str, schraffur: list[tuple], kanten: list[tuple]) -> float:
    """Wie lang laufen die Hilfslinien von `m` auf der Seite `s` durch schraffierte Flächen (Zeichnungsprüfer lauf-6
    Kamerahalter: die Hilfslinie der 7,50 lief durch den ganzen T-Querschnitt)?"""
    kante = _seitenmass(umriss, m.richtung, s)[0]
    summe = 0.0
    for i, lage in enumerate((m.von, m.bis)):
        f = _fuss(lage, m.richtung, s, kanten, m.fuss[i] if m.fuss else None)
        if f is None:
            continue
        a, e = ((lage, f), (lage, kante)) if m.richtung == "h" else ((f, lage), (kante, lage))
        summe += strecke_in_schraffur(a, e, schraffur)
    return summe


STUMMEL_MM = 3.0          # Maßlinie eines Stummelmaßes so weit hinter dem Kantenende
KANTE_NAH_MM = 2.5        # eine Hilfslinie so nah parallel an einer Kante …
KANTE_LANG_MM = 10.0      # … über so viel Länge täuscht eine Kante vor
STUMMEL_WEITER = 5        # so viele mm (je 1 mm) darf die Maßlinie weiter weg, wenn die Zahl sonst eine Linie trifft
# Lage der Zahl quer zur Maßlinie (Live lauf-6: „1,50“ bei x 168,1–172,0, Maßlinie bei x 173,2)
ZAHL_ABSTAND_MM, ZAHL_HOEHE_MM = 1.2, 3.9
STUMMEL_FREI_MM = 1.5     # die erste Reihe der Gegenrichtung beginnt so weit hinter der Zahl eines Stummels


def stummel_vorlauf(m: LinMass, quer: float, t: float, umriss: Rechteck) -> tuple[tuple[str, str], float] | None:
    """Reihen der Maße quer zum Stummel `m` (Maßlinie bei `quer`, Zahlmitte `t` entlang) auf der Seite seiner Zahl
    beginnen hinter ihr (lauf-6: die Maßlinie der 2,50 lief durch „1,50“): ((Richtung, Seite), zusätzlicher Abstand
    der ersten Reihe in mm wie `reihen.reihen(vorlauf=…)`) oder None, wenn die Zahl die erste Reihe nicht erreicht."""
    andere ="h" if m.richtung == "v" else "v"
    q = 1 if m.richtung == "v" else 0                  # Achse entlang des Stummels = Achse der Reihen von `andere`
    mitte = (umriss[q] + umriss[q + 2]) / 2
    if t < mitte:
        reihe, weit = umriss[q] - ERSTE_MM, t - m.text / 2 - STUMMEL_FREI_MM
        mehr, s = reihe - weit, "-"
    else:
        reihe, weit = umriss[q + 2] + ERSTE_MM, t + m.text / 2 + STUMMEL_FREI_MM
        mehr, s = weit - reihe, "+"
    return ((andere, s), round(mehr, 3)) if mehr > EPS else None


def _parallel_nah(a, e, kanten: list[tuple]) -> bool:
    """Läuft die Strecke a–e (waagrecht oder senkrecht) über `KANTE_LANG_MM` in weniger als `KANTE_NAH_MM` Abstand
    parallel zu einer Kante (Zeichnungsprüfer lauf-6: Hilfslinie 1,5 mm unter Schenkel A täuschte die Stufe vor)?"""
    q = 0 if abs(a[1] - e[1]) < 1e-6 else 1          # 0: waagrecht (entlang x)
    lo, hi = sorted((a[q], e[q]))
    for ka, ke in kanten:
        if abs(ka[1 - q] - ke[1 - q]) > 1e-6:
            continue
        d = abs(ka[1 - q] - a[1 - q])
        if 0.05 < d < KANTE_NAH_MM and min(hi, max(ka[q], ke[q])) - max(lo, min(ka[q], ke[q])) > KANTE_LANG_MM:
            return True
    return False


def _hilfslinien_seite(m: LinMass, umriss: Rechteck, s: str, kanten: list[tuple]) -> list[tuple]:
    kante = _seitenmass(umriss, m.richtung, s)[0]
    aus = []
    for i, lage in enumerate((m.von, m.bis)):
        f = _fuss(lage, m.richtung, s, kanten, m.fuss[i] if m.fuss else None)
        if f is not None:
            aus.append(((lage, f), (lage, kante)) if m.richtung == "h" else ((f, lage), (kante, lage)))
    return aus


def stummel(m: LinMass, umriss: Rechteck, schraffur: list[tuple], kanten: list[tuple],
            fremd: dict[str, list[float]] | None = None) -> tuple[float, float] | None:
    """Kurzes Maß direkt an der Kante, an der es hängt (Organizer 05.12.2026, Kamerahalter 1,50: „an die Stufe“), statt
    in einer Reihe außen: nur in einer Schnittansicht, wenn auf beiden Seiten eine Hilfslinie durch die Schraffur liefe
    oder eine Kante vortäuschte. Maßlinie `STUMMEL_MM` (bis `STUMMEL_WEITER` mm mehr) hinter einem Ende einer Kante, an
    der das Maß hängt; beide Hilfslinien (vom nächsten Kantenende) und die Maßlinie außerhalb der Schraffur, die
    Hilfslinien so kurz wie möglich. Zahl außen neben der Spanne, auf der Seite ohne Schraffur und ohne eine fremde
    Hilfslinie durch die Zahl (`fremd`: je Seite entlang („-“/„+“) die Lagen quer der Hilfslinien der Maße, deren Reihe
    dort liegt – lauf-6: die Hilfslinie der 2,50 bei x 170 lief durch „1,50“). Liefert (Lage der Maßlinie quer, Zahlmitte
    entlang) oder None (dann wie bisher in Reihen)."""
    if not schraffur or m.fuss is None:
        return None
    for s in ("+", "-"):
        linien = _hilfslinien_seite(m, umriss, s, kanten)
        if not any(strecke_in_schraffur(a, e, schraffur) > SCHRAFFUR_VORTEIL_MM or _parallel_nah(a, e, kanten)
                   for a, e in linien):
            return None                    # eine Seite ist sauber: Reihe wie bisher
    q = 1 if m.richtung == "h" else 0      # Achse, entlang der die Hilfslinien laufen
    enden = {}                             # je Maßende: Kantenstücke (lo, hi) auf seiner Geraden
    for lage in (m.von, m.bis):
        enden[lage] = [tuple(sorted((a[q], e[q]))) for a, e in kanten
                       if abs(a[1 - q] - lage) < 0.05 and abs(e[1 - q] - lage) < 0.05 and abs(a[q] - e[q]) > 0.05]
    if not all(enden.values()):
        return None

    def punkt(entlang, quer):
        return (entlang, quer) if m.richtung == "h" else (quer, entlang)

    lo_m, hi_m = sorted((m.von, m.bis))
    zahl = ((-ZAHL_ABSTAND_MM - ZAHL_HOEHE_MM, -ZAHL_ABSTAND_MM) if m.richtung == "v"     # Zahl links der Maßlinie
            else (ZAHL_ABSTAND_MM, ZAHL_ABSTAND_MM + ZAHL_HOEHE_MM))                      # … bzw. darüber
    beste = None
    for kandidat in sorted({c + d * (STUMMEL_MM + k) for stuecke in enden.values() for lo, hi in stuecke
                            for c, d in ((lo, -1), (hi, 1)) for k in range(STUMMEL_WEITER + 1)}):
        laenge, sauber = 0.0, True
        for lage, stuecke in enden.items():
            fuss = min((min(max(kandidat, lo), hi) for lo, hi in stuecke), key=lambda f: abs(f - kandidat))
            a, e = punkt(lage, fuss), punkt(lage, kandidat)
            if strecke_in_schraffur(a, e, schraffur) > 0.05:
                sauber = False
            laenge += abs(kandidat - fuss)
        mitte = punkt((m.von + m.bis) / 2, kandidat)
        if not sauber or _in_flaeche(mitte, schraffur):
            continue
        for s, t in (("-", lo_m - 1.5 - m.text / 2), ("+", hi_m + 1.5 + m.text / 2)):  # Zahl außen …
            a, e = punkt(t - m.text / 2, kandidat), punkt(t + m.text / 2, kandidat)
            frei = all(not kandidat + zahl[0] - 0.5 < f < kandidat + zahl[1] + 0.5 for f in (fremd or {}).get(s, ()))
            if strecke_in_schraffur(a, e, schraffur) == 0.0 and frei:   # … ohne Schraffur, keine fremde Hilfslinie
                if beste is None or laenge < beste[0]:
                    beste = (laenge, kandidat, t)
                break
    return None if beste is None else (beste[1], beste[2])


BESCHRIFTUNG_ABSTAND_MM = 2.0      # Oberkante der Beschriftungsnotiz unter dem untersten Maß (die Notiz beginnt mit
#                                    einer Leerzeile, ~3,3 mm: sichtbarer Abstand ~5 mm)
BESCHRIFTUNG_MM = (46.0, 10.0)     # „SCHNITT A-A“ samt Leerzeile (Live lauf-6 Kamerahalter: 43,6 × 9,3 mm)


def beschriftung_lage(koerper: Rechteck, strecken: list[tuple], heute: tuple[float, float], feld: Rechteck,
                      hindernisse: list[Rechteck], groesse: tuple[float, float] = BESCHRIFTUNG_MM
                      ) -> tuple[float, float] | None:
    """Ansichtsbeschriftung eines Schnitts unter das unterste Maß der Ansicht (Zeichnungsprüfer lauf-6 Kamerahalter,
    Organizer 05.12.2026: die Zahl des Stummels 1,50 lag auf „SCHNITT A-A“, die Hilfslinie der 2,50 lief hindurch;
    die Beschriftung gehört uns, also rückt sie statt der Maße). `strecken`: Maß-, Hilfslinien und Zahlrechtecke der
    Ansicht; `heute`: Anker der Notiz (Mitte oben, Blatt-mm). Liefert den neuen Anker – nur nach unten, nur im
    Zeichenfeld und ohne ein Hindernis (andere Ansichten, Schriftfeld) – oder None (bleibt, wo sie ist)."""
    unten = min([koerper[1]] + [p[1] for a, e in strecken for p in (a, e)])
    oben = unten - BESCHRIFTUNG_ABSTAND_MM
    if oben >= heute[1] - EPS:
        return None
    b, h = groesse
    r = (heute[0] - b / 2, oben - h, heute[0] + b / 2, oben)
    if r[0] < feld[0] or r[1] < feld[1] or r[2] > feld[2]:
        return None
    if any(r[0] < s[2] and s[0] < r[2] and r[1] < s[3] and s[1] < r[3] for s in hindernisse):
        return None
    return heute[0], oben


def schraffur_paar(richtung: str, linien, umriss: Rechteck, schraffur: list[tuple],
                   kanten: list[tuple]) -> tuple[float, float]:
    """(Länge der gelesenen Hilfslinien `linien` ((Anfang, Ende) je Linie, Blatt-mm) in der Schraffur, Länge auf der
    Gegenseite der Ansicht) – für die Zeichnungsprüfung (Rückleser, Z-LES-1)."""
    (a1, e1), (a2, _) = linien
    q = 1 if richtung == "h" else 0
    m = LinMass(None, richtung, a1[1 - q], a2[1 - q], e1[q], 0.0, (a1[q], a2[q]))
    hier = sum(strecke_in_schraffur(a, e, schraffur) for a, e in linien)
    gegen = "+" if seite(m, umriss) == "-" else "-"
    return round(hier, 2), round(schraffur_laenge(m, umriss, gegen, schraffur, kanten), 2)


def schraffur_seiten(masse: list[LinMass], umriss: Rechteck, schraffur: list[tuple],
                     kanten: list[tuple]) -> dict[object, tuple[str, float, float]]:
    """Maße einer Schnittansicht, deren Hilfslinien auf der Gegenseite kürzer durch die Schraffur laufen: Schlüssel →
    (Zielseite, Länge in der Schraffur dort, Länge auf der heutigen Seite). Funktionsmaß vor freier Seite
    (Organizer 05.12.2026): ist keine Seite frei, die mit der kürzeren Strecke."""
    aus = {}
    if not schraffur:
        return aus
    for m in masse:
        heute = seite(m, umriss)
        gegen = "+" if heute == "-" else "-"
        l_heute, l_gegen = (schraffur_laenge(m, umriss, x, schraffur, kanten) for x in (heute, gegen))
        if l_gegen + SCHRAFFUR_VORTEIL_MM < l_heute:
            aus[m.schluessel] = (gegen, l_gegen, l_heute)
    return aus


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
