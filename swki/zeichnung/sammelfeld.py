"""Sammelangaben über dem Schriftfeld, ohne SolidWorks (Zeichnen, PDF-Prüfung und Zeichnungsprüfung rechnen dieselbe
Lage): Band, Umbruch der Zeilen und das Rauheitsfeld.

Rauheitsfeld (Nutzer 28.11.2026): kleiner Kasten rechts oben im Band, darin das Rauheitssymbol nach ISO 1302:2002
(Grundsymbol, Feld a „Ra 3,2“, ohne Hinweislinie) und der Hinweis „Alle Flächen ohne andere Angabe“ – ersetzt die
Textzeile „Oberflächen ohne Angabe: Ra 3,2“. Maße live vermessen (spikes/z1_diag_rauheitsfeld.py, 28.11.2026,
Hinweistext 3,5 mm): Lage des Symbols (`SetPosition2`/`GetPosition`) ist seine Spitze; das Symbol reicht 3,0 mm nach
links, 10,0 mm nach oben, der Strich über „Ra 3,2“ 20,8 mm nach rechts; der zweizeilige Hinweis ist 40,8 × 10,9 mm, seine
Lage die linke obere Ecke (Text 1,4 mm darüber). Eine Blattskizze folgt dem Blattmaßstab (bei 1:2 halb so groß).
"""

import math
from dataclasses import dataclass

from swki.zeichnung.blatt import SCHRIFTFELD_MM, zeichenfeld
from swki.zeichnung.formatsatz import Formatsatz, absolut

SAMMEL_ZEICHEN = 72                 # Zeichen je Zeile im Band (180 mm, live 2,36 mm je Zeichen)
SAMMEL_ZEICHEN_MM = 180 / SAMMEL_ZEICHEN   # Breite je Zeichen mit Reserve (2,5 mm)
SAMMEL_ZEILENABSTAND_MM = 4.55      # Hinweistext 3,5 mm, live 27.11. vermessen
SAMMEL_OBERKANTE_MM = 1.4           # Textoberkante über `IAnnotation.GetPosition` (Live 19.11.)
SAMMEL_LINKS_MM = 1.0               # Sammelhinweis: Abstand vom linken Rand des Bands
SAMMEL_SPALT_MM = 3.0               # Abstand Sammelzeile – Rauheitsfeld
ZEILE_MM = 5.0                      # = blatt.SAMMEL_ZEILE_MM (Höhe einer Zeile im Band)

RAUHEITSFELD_MM = (71.0, 14.0)      # Breite, Höhe des Kastens
FELD_RAND_MM = 1.5                  # Innenabstand
SYMBOL_LINKS_MM, SYMBOL_HOEHE_MM, SYMBOL_RECHTS_MM = 3.0, 10.0, 20.8   # um die Spitze, live 28.11.
SYMBOL_HINWEIS_SPALT_MM = 2.5
HINWEIS_HOEHE_MM = 10.9             # zwei Zeilen, live 28.11.
HINWEIS_UNTER_LAGE_MM = 9.47        # Unterkante des Texts unter `GetPosition` (live 28.11.)


@dataclass(frozen=True)
class Rauheitsfeld:
    rahmen: tuple[float, float, float, float]   # Kasten (x0, y0, x1, y1) in Blatt-mm
    symbol: tuple[float, float]                 # Spitze des Rauheitssymbols
    hinweis: tuple[float, float]                # linke obere Ecke des Hinweises (`SetPosition2`)
    zeile: int                                  # erste Zeile des Sammelhinweises neben dem Kasten


def umbrechen(zeilen: list[str], zeichen: int = SAMMEL_ZEICHEN) -> list[str]:
    """Zeilen, die breiter als das Band wären, nach „, “ bzw. am letzten Leerzeichen umbrechen (Härteangabe der
    Buchse: 77 Zeichen ≈ 182 mm gegen 180 mm Schriftfeldbreite). Zusammengefügt mit Leerzeichen ergibt sich die
    Zeile wieder (Prüfung Z1.4 vergleicht whitespace-normalisiert)."""
    aus = []
    for z in zeilen:
        while len(z) > zeichen:
            schnitt = z.rfind(", ", 0, zeichen)
            if schnitt > 0:
                aus.append(z[:schnitt + 1])
                z = z[schnitt + 2:]
                continue
            schnitt = z.rfind(" ", 0, zeichen)
            if schnitt <= 0:
                break
            aus.append(z[:schnitt])
            z = z[schnitt + 1:]
        aus.append(z)
    return aus


def _zeilen_neben_feld() -> int:
    """So viele Zeilen des Sammelhinweises stehen neben dem Kasten (0,5 mm Überlappung zählt nicht)."""
    return math.ceil((RAUHEITSFELD_MM[1] - 0.5) / SAMMEL_ZEILENABSTAND_MM)


def frei_zeichen() -> int:
    """Zeichen, die links neben dem Rauheitsfeld Platz haben."""
    breite = SCHRIFTFELD_MM[0] - SAMMEL_LINKS_MM - RAUHEITSFELD_MM[0] - SAMMEL_SPALT_MM
    return int(breite / SAMMEL_ZEICHEN_MM)


def sammel_aufteilung(zeilen: list[str]) -> tuple[list[str], int]:
    """Zeilen des Sammelhinweises (umgebrochen auf die Bandbreite) und die Zeile, an deren Oberkante das Rauheitsfeld
    rechts beginnt: die erste, ab der alle Zeilen neben dem Kasten kurz genug sind (`frei_zeichen`); passt es nirgends,
    unter der letzten Zeile (Index = Zeilenzahl). Live 27.11.: eine eigene Zeile hob das Band der Spannplatte um 5 mm,
    die Ansichten passten nicht mehr auf A3 1:2 (A4 1:5) – deshalb steht der Kasten neben den Zeilen."""
    umbrochen = umbrechen(zeilen)
    n, frei = _zeilen_neben_feld(), frei_zeichen()
    zeile = next(i for i in range(len(umbrochen) + 1) if all(len(z) <= frei for z in umbrochen[i:i + n]))
    return umbrochen, zeile


def sammel_zeilenzahl(zeilen: list[str]) -> int:
    """Zeilen, die das Band über dem Schriftfeld braucht (Höhe = Zahl × `SAMMEL_ZEILE_MM`): Sammelhinweis und
    Rauheitsfeld."""
    umbrochen, zeile = sammel_aufteilung(zeilen)
    return max(len(umbrochen), math.ceil((zeile * SAMMEL_ZEILENABSTAND_MM + RAUHEITSFELD_MM[1]) / ZEILE_MM - 1e-9))


def sammelband(format_: str, hoehe_mm: float) -> tuple[float, float, float, float]:
    """Reserviertes Band über dem Schriftfeld (Blatt-mm), so breit wie das Schriftfeld, rechtsbündig."""
    x0, y0, x1, _ = zeichenfeld(format_)
    sb, sh = SCHRIFTFELD_MM
    return (x1 - sb, y0 + sh, x1, y0 + sh + hoehe_mm)


def rauheitsfeld(band: tuple[float, float, float, float], zeilen: list[str]) -> Rauheitsfeld:
    """Kasten rechtsbündig im Band, Oberkante an der Zeile `sammel_aufteilung`; Symbol links, Hinweis rechts daneben,
    beide mittig in der Höhe."""
    _, zeile = sammel_aufteilung(zeilen)
    b, h = RAUHEITSFELD_MM
    x1, y1 = band[2], band[3] - zeile * SAMMEL_ZEILENABSTAND_MM
    x0, y0 = x1 - b, y1 - h
    symbol = (x0 + FELD_RAND_MM + SYMBOL_LINKS_MM, y0 + (h - SYMBOL_HOEHE_MM) / 2)
    hinweis_x = symbol[0] + SYMBOL_RECHTS_MM + SYMBOL_HINWEIS_SPALT_MM
    hinweis_y = (y0 + y1) / 2 + HINWEIS_HOEHE_MM / 2 - (HINWEIS_HOEHE_MM - HINWEIS_UNTER_LAGE_MM)
    return Rauheitsfeld((x0, y0, x1, y1), symbol, (hinweis_x, hinweis_y), zeile)


def sammelzeilen_lage(band: tuple[float, float, float, float]) -> tuple[float, float]:
    """Linke obere Ecke des Sammelhinweises (`SetPosition2`)."""
    return band[0] + SAMMEL_LINKS_MM, band[3] - SAMMEL_OBERKANTE_MM


# --- Zeichnungshinweise im Firmen-Schriftfeld (Nutzer 29.11.2026) ------------------------------------------------------
# Passen die Hinweise nicht in die Bemerkung (`toleranzangaben.hinweise_als_notiz`), stehen sie als Notiz in einem Band
# über dem Schriftfeld, links vom Logo – wie die Sammelangaben im SW-Rückfall (Zeilen, Lage der Notiz, Prüfung am PDF).


def hinweisband(format_: str, satz: Formatsatz, zeilen: list[str]) -> tuple[float, float, float, float] | None:
    """Band der Hinweisnotiz (Blatt-mm): so breit wie das Schriftfeld bis zum Logo, eine Zeile `ZEILE_MM` je Zeile nach
    `hinweis_zeilen`; None ohne Zeilen."""
    if not zeilen:
        return None
    _, y0, x1, _ = zeichenfeld(format_)
    sb, sh = satz.schriftfeld_mm
    rechts = absolut(satz.logo, (x1, y0))[0] if satz.logo else x1
    return (x1 - sb, y0 + sh, rechts, y0 + sh + hinweisband_hoehe(len(zeilen)))


HINWEIS_ERSTE_ZEILE_MM = 6.0   # PDF-Rechteck der ersten Zeile bei 3,5 mm Schrift (live 29.11.2026: 72–78 mm)
HINWEIS_LUFT_MM = 1.0          # Abstand der untersten Zeile zur Oberkante des Schriftfelds


def hinweisband_hoehe(zeilen: int) -> float:
    """Höhe des Hinweisbands für `zeilen` Zeilen: erste Zeile, weitere im Zeilenabstand des Bands, Luft zum Schriftfeld
    (live 29.11.2026: mit 5 mm je Zeile lag „Innenkanten R ≤ 1“ auf der Schriftfeldlinie)."""
    return 0.0 if zeilen <= 0 else HINWEIS_ERSTE_ZEILE_MM + (zeilen - 1) * SAMMEL_ZEILENABSTAND_MM + HINWEIS_LUFT_MM


def hinweis_zeilen(hinweise: list[str], satz: Formatsatz) -> list[str]:
    """Hinweise umgebrochen auf die Breite des Hinweisbands (`SAMMEL_ZEICHEN_MM` je Zeichen wie im Band)."""
    breite = satz.schriftfeld_mm[0] - (-satz.logo[0] if satz.logo else 0)
    return umbrechen(hinweise, int((breite - SAMMEL_LINKS_MM) / SAMMEL_ZEICHEN_MM))


def hinweise_pruefen(pdf_texte: list[tuple[str, tuple]], zeilen: list[str],
                     band: tuple[float, float, float, float] | None) -> list[str]:
    """Steht jede Zeile der Hinweisnotiz im PDF, innerhalb des Bands (±0,5 mm)? Meldungen ZEICHNUNGSHINWEIS_FEHLT und
    ZEICHNUNGSHINWEIS_UEBERLAUF (nächster Treffer zur linken oberen Ecke des Bands)."""
    meldungen = []
    for z in zeilen:
        treffer = [r for t, r in pdf_texte if " ".join(t.split()) == " ".join(z.split())]
        if not treffer:
            meldungen.append(f"ZEICHNUNGSHINWEIS_FEHLT: „{z}“ nicht im PDF")
            continue
        if band is None:
            continue
        r = min(treffer, key=lambda r: math.dist((r[0], r[1]), (band[0], band[3])))
        if r[0] < band[0] - 0.5 or r[1] < band[1] - 0.5 or r[2] > band[2] + 0.5 or r[3] > band[3] + 0.5:
            meldungen.append(f"ZEICHNUNGSHINWEIS_UEBERLAUF: „{z}“ bei ({r[0]:.0f}, {r[1]:.0f})–({r[2]:.0f}, {r[3]:.0f}) mm "
                             f"außerhalb des Bands ({band[0]:.0f}, {band[1]:.0f})–({band[2]:.0f}, {band[3]:.0f}) mm")
    return meldungen
