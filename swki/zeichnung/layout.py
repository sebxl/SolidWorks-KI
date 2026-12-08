"""Anordnung der Ansichten auf dem Blatt (Z1.3 Stufe 1; Recherche Kap. 3: Projektionsmethode 1).

Hauptansicht in der Mitte, Seitenansicht (von links gesehen) rechts daneben, von rechts gesehen links daneben, jeweils
auf gleicher Höhe; Draufsicht darunter, Ansicht von unten darüber, jeweils auf gleicher Achse. Um jede Ansicht
bleibt ein Rand für die Maße der Stufe 2 (`MASSRAND_MM`, auf dem Papier, unabhängig vom Maßstab). Format und
Maßstab: der erste Kandidat aus `blatt.kandidaten`, bei dem der Block in eine Freifläche passt; die Ansichten liegen dann nie im Schriftfeld (Review Focus 5).
"""

from dataclasses import dataclass

from swki.zeichnung.blatt import FORMATE, MASSSTAEBE, ersatz, freiflaechen, kandidaten
from swki.zeichnung.formatsatz import SW_STANDARD, Formatsatz

MASSRAND_MM = 25


@dataclass(frozen=True)
class Platz:
    rolle: str
    mitte_mm: tuple[float, float]       # Blattkoordinaten, Ursprung links unten
    groesse_mm: tuple[float, float]     # Umriss im Blattmaßstab, ohne Rand
    massstab: tuple[int, int] | None = None  # eigener Maßstab (nur Einzelheit), sonst der des Blatts


def _zelle(groesse: tuple[float, float] | None, f: float) -> tuple[float, float]:
    if groesse is None:
        return (0.0, 0.0)
    return (groesse[0] * f + 2 * MASSRAND_MM, groesse[1] * f + 2 * MASSRAND_MM)


def _einzelheit_massstaebe(massstab: tuple[int, int]) -> list[tuple[int, int]]:
    """Normmaßstab der Einzelheit: der kleinste mit mindestens doppelter Vergrößerung (Nutzer 18.11.2026: „Details
    werden in der Regel vergrößert, sonst braucht man kein Detail.“)."""
    f = massstab[0] / massstab[1]
    groesser = [m for m in MASSSTAEBE if m[0] / m[1] >= 2 * f - 1e-9]
    return [min(groesser, key=lambda m: m[0] / m[1])] if groesser else []


def einzelheit_passt(groessen_1zu1: dict[str, tuple[float, float]], einzelheit: tuple[float, float],
                     sammel_mm: float = 0.0, satz: Formatsatz = SW_STANDARD) -> bool:
    """Lohnt die Einzelheit? Nur wenn sie vergrößert aufs Blatt passt, ohne Format oder Blattmaßstab zu ändern."""
    try:
        ohne = anordnen(groessen_1zu1, sammel_mm, satz)[:2]
        format_, massstab, plaetze = anordnen({**groessen_1zu1, "einzelheit": einzelheit}, sammel_mm, satz)
    except ValueError:
        return False
    detail = next((p for p in plaetze if p.rolle == "einzelheit"), None)
    return (format_, massstab) == ohne and detail is not None and detail.massstab != massstab


def gewolltes_format(groessen_1zu1: dict[str, tuple[float, float]], sammel_mm: float = 0.0,
                     satz: Formatsatz = SW_STANDARD) -> tuple[str, tuple[int, int]]:
    """Format und Maßstab, die die Layoutwahl ohne Rücksicht auf die vorhandenen Blattformate des Satzes nähme."""
    return _anordnen(groessen_1zu1, sammel_mm, satz, kandidaten())[:2]


def anordnen(groessen_1zu1: dict[str, tuple[float, float]], sammel_mm: float = 0.0,
             satz: Formatsatz = SW_STANDARD) -> tuple[str, tuple[int, int], list[Platz]]:
    """`_anordnen` über alle Kandidaten; fehlt das gewollte Format im Satz (`satz.formate`, Z1.5: Krampe ohne A4), mit
    gleichem Maßstab auf dem nächstgrößeren vorhandenen (`blatt.ersatz`; `swki zeichnen` meldet FORMAT_ERSATZ)."""
    gewollt = _anordnen(groessen_1zu1, sammel_mm, satz, kandidaten())
    ziel = ersatz(gewollt[0], satz.formate)
    if ziel == gewollt[0]:
        return gewollt
    if ziel is None:
        raise ValueError(f"kein Blattformat im Satz {satz.name} für {gewollt[0]} (vorhanden: {satz.formate})")
    try:
        return _anordnen(groessen_1zu1, sammel_mm, satz, [(ziel, gewollt[1])])
    except ValueError:
        return _anordnen(groessen_1zu1, sammel_mm, satz,
                         [(z, m) for f, m in kandidaten() if (z := ersatz(f, satz.formate))])


def anordnen_mit_umriss(kanten_1zu1: dict[str, tuple[float, float]], umriss_1zu1: dict[str, tuple[float, float]],
                        sammel_mm: float = 0.0, satz: Formatsatz = SW_STANDARD
                        ) -> tuple[str, tuple[int, int], list[Platz]]:
    """Plan 2026-12-04 Punkt 5: der Maßstab nach der Teilgröße (sichtbare Kanten je Ansicht); Format und Plätze nach
    dem Umriss mit den eingefügten Maßen (wie bis 03.12.), wenn er bei diesem Maßstab auf ein Format des Satzes passt
    (kleinstes zuerst, erste passende Freifläche) – sonst Format und Plätze nach den Kanten (Freifläche mit dem meisten
    Spielraum). Live 04.12.: der Umriss allein kam beim Kamerahalter bis zum Maschinenursprung (1:2) und bei kleinen
    Teilen nie auf 1:1; die Kanten allein rückten die Ansichten der Spannplatte zu eng (Stiftangabe auf Maßlinien) und
    legten die LochbildZ im SW-Rückfall auf A4 statt A3 (Bohrungsangabe gekreuzt)."""
    format_, massstab, plaetze = anordnen(kanten_1zu1, sammel_mm, satz)
    formate = list(dict.fromkeys(z for f in FORMATE if (z := ersatz(f, satz.formate))))
    try:
        return _anordnen(umriss_1zu1, sammel_mm, satz, [(f, massstab) for f in formate], geraeumig=False)
    except ValueError:
        return format_, massstab, plaetze


def _anordnen(groessen_1zu1: dict[str, tuple[float, float]], sammel_mm: float, satz: Formatsatz,
              kandidaten_, geraeumig: bool = True) -> tuple[str, tuple[int, int], list[Platz]]:
    """groessen_1zu1: Umriss je Rolle (haupt, seite, drauf, seite_rechts, unter, einzelheit) in mm bei 1:1. Liefert
    Format, Maßstab und Plätze. Die Einzelheit (Nutzer 18.11.2026) bekommt einen eigenen, vergrößerten Maßstab und
    liegt in der Ecke unter der Seitenansicht oder rechts neben ihr; sie verbreitert dort Spalte und Reihe, ohne die
    Projektionen aus der Flucht zu bringen. Ob sie das Blatt verkleinern würde, prüft `einzelheit_passt` vorher.
    `sammel_mm`: Höhe der Sammelangaben über dem Schriftfeld, die keine Ansicht belegen darf."""
    detail = groessen_1zu1.get("einzelheit")
    for format_, massstab in kandidaten_:
        f = massstab[0] / massstab[1]
        z = {r: _zelle(groessen_1zu1.get(r), f) for r in ("haupt", "seite", "drauf", "seite_rechts", "unter")}
        lagen = [(md, ort) for md in _einzelheit_massstaebe(massstab) for ort in ("ecke", "rechts")] if detail else [(None, "")]
        for md, ort in lagen:
            zd = _zelle(detail, md[0] / md[1]) if md else (0.0, 0.0)
            ecke, daneben = (zd, (0.0, 0.0)) if ort == "ecke" else ((0.0, 0.0), zd)
            spalte = max(z["haupt"][0], z["drauf"][0], z["unter"][0])     # Mittelspalte: unter / haupt / drauf
            reihe = max(z["haupt"][1], z["seite"][1], z["seite_rechts"][1], daneben[1])  # Mittelreihe
            rechts, unten = max(z["seite"][0], ecke[0]), max(z["drauf"][1], ecke[1])
            breite = z["seite_rechts"][0] + spalte + rechts + daneben[0]
            hoehe = z["unter"][1] + reihe + unten
            # Plan 2026-12-04 Punkt 5: unter den passenden Freiflächen die mit dem meisten Spielraum (kleinerer der
            # beiden Überstände); Live 04.12. (UrsprungZ 1:1): in der ersten passenden Fläche blieben 11 mm, die
            # oberste Maßreihe über der Hauptansicht lag außerhalb des Rahmens
            passend = [(min(x1 - x0 - breite, y1 - y0 - hoehe), -i, (x0, y0, x1, y1))
                       for i, (x0, y0, x1, y1) in enumerate(freiflaechen(format_, sammel_mm, satz))
                       if breite <= x1 - x0 and hoehe <= y1 - y0]
            for _, _, (x0, y0, x1, y1) in (sorted(passend, reverse=True) if geraeumig else passend)[:1]:
                links = x0 + (x1 - x0 - breite) / 2
                oben = y1 - (y1 - y0 - hoehe) / 2
                mx = links + z["seite_rechts"][0] + spalte / 2
                my = oben - z["unter"][1] - reihe / 2
                mitten = {"haupt": (mx, my), "seite": (mx + spalte / 2 + z["seite"][0] / 2, my),
                          "seite_rechts": (mx - spalte / 2 - z["seite_rechts"][0] / 2, my),
                          "drauf": (mx, my - reihe / 2 - z["drauf"][1] / 2),
                          "unter": (mx, my + reihe / 2 + z["unter"][1] / 2),
                          "einzelheit": ((mx + spalte / 2 + rechts / 2, my - reihe / 2 - unten / 2) if ort == "ecke"
                                         else (mx + spalte / 2 + rechts + daneben[0] / 2, my))}
                plaetze = [Platz(r, mitten[r], _skaliert(g, f)) for r, g in groessen_1zu1.items() if r != "einzelheit"]
                if md:
                    plaetze.append(Platz("einzelheit", mitten["einzelheit"], _skaliert(detail, md[0] / md[1]), md))
                return format_, massstab, plaetze
    raise ValueError(f"Ansichten passen auf kein Format: {groessen_1zu1}")


def _skaliert(groesse: tuple[float, float], f: float) -> tuple[float, float]:
    return (groesse[0] * f, groesse[1] * f)
