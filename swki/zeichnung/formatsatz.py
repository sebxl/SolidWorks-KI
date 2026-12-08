"""Formatsätze der Zeichnungsableitung (Z1.5, vorgezogen; Nutzer 28.11.2026 „Ja, in die Felder“): Geometrie des
Schriftfelds, belegte Flächen (Firmenlogo) und die Felder des Firmen-Schriftfelds, ohne SolidWorks.

- `sw`: SW-Standardformate (ISO 7200, 180 × 55 mm) – Rückfall; die Sammelangaben stehen im Band über dem Schriftfeld
  und im Rauheitsfeld (`sammelfeld`).
- `krampe`: Firmenformat Krampe (A3 quer). Herkunft: `Krampe Blatt1 420x297.slddrt`, aus einer Kopie der
  Nutzerzeichnung `Auspresscheibe.SLDDRW` per `ISheet.SaveFormat` (SW 2025) herausgespeichert. Maße am PDF der Vorschau
  vermessen (Linien und Bild über pymupdf, 28.11.2026): Zeichenfeld wie ISO 5457 (links 20 mm, sonst 10 mm),
  Schriftfeld 180 × 63 mm rechts unten, Logo (Bild) 50 × 21,9 mm über dem rechten Rand des Schriftfelds (x 359–409,
  y 73,9–95,8 auf A3 quer). Die Felder sind `$PRPSHEET`-Verknüpfungen, zeigen also Eigenschaften des Teils in der
  Ansicht; „Dokumentenart: Einzelteilzeichnung“ und „Krampe Werkzeuge“ sind fest eingedruckt. Die Sammelangaben stehen
  in den Feldern (`toleranzangaben.schriftfeld_werte`); Band und Rauheitsfeld entfallen.

Koordinaten der Felder: relativ zur rechten unteren Ecke des Zeichenfelds (dx ≤ 0, dy ≥ 0), in mm.
"""

import math
from dataclasses import dataclass, replace


@dataclass(frozen=True)
class Feld:
    eigenschaft: str | None   # Eigenschaft des Teils, die das Feld zeigt ($PRPSHEET); None: fester Aufdruck / SolidWorks
    beschriftung: str         # Aufdruck des Felds (steht als eigene Zeile im PDF)
    zelle: tuple[float, float, float, float]   # relativ zur rechten unteren Ecke des Zeichenfelds
    fest: str | None = None   # fester Aufdruck im Feld (Dokumentenart, Eigentümer)


@dataclass(frozen=True)
class Formatsatz:
    name: str
    schriftfeld_mm: tuple[float, float]
    logo: tuple[float, float, float, float] | None = None   # belegt, relativ wie die Felder
    felder: tuple[Feld, ...] = ()
    formate: tuple[str, ...] | None = None   # vorhandene Blattformate (aus config/rechner.yaml); None: alle
    vorlagenreste: tuple[str, ...] = ()      # Zeichnungseigenschaften aus der .slddrt, die `swki zeichnen` entfernt

    @property
    def sammel_in_feldern(self) -> bool:
        return bool(self.felder)

    def feld(self, eigenschaft: str) -> Feld | None:
        return next((f for f in self.felder if f.eigenschaft == eigenschaft), None)


SW_STANDARD = Formatsatz("sw", (180, 55))

KRAMPE = Formatsatz("krampe", (180, 63), logo=(-51, 63, 0, 86), felder=(
    Feld("Allgemeintoleranz", "Allgemeintoleranz", (-180, 54, -140, 63)),
    Feld("Oberflächengüte", "Oberfläche (allg.)", (-140, 54, -110, 63)),
    Feld("Werkstückkanten", "Werkstückkanten ISO 13715", (-110, 54, -70, 63)),
    Feld("Bemerkung", "Bemerkung", (-70, 54, 0, 63)),
    Feld("Wärmebehandlung", "Wärmebehandlung", (-180, 45, -130, 54)),
    Feld("Härte", "Härte", (-130, 45, -100, 54)),
    Feld("Härtetiefe", "Härtetiefe CHD/ NHD", (-100, 45, -70, 54)),
    Feld("Oberflächenbehandlung", "Oberflächenbehandlung", (-70, 45, 0, 54)),
    Feld("Material", "Werkstoff", (-180, 36, -110, 45)),
    Feld("Halbzeug", "Halbzeug", (-110, 36, -70, 45)),
    Feld("Rohmaß", "Rohmaß", (-70, 36, 0, 45)),
    Feld("Werkzeugnummer/ Artikelnummer", "Techn. Ref. (Wz-Nr.) Art. Nr.", (-180, 27, -140, 36)),
    Feld("Konstrukteur", "Erstellt durch", (-140, 27, -100, 36)),
    Feld(None, "", (-100, 27, 0, 36), fest="Krampe Werkzeuge"),
    Feld(None, "Dokumentenart", (-180, 18, -140, 27), fest="Einzelteilzeichnung"),
    Feld("Geprüft von", "Genehmigt von", (-140, 18, -100, 27)),
    Feld("Benennung", "Titel/ Benennung", (-100, 9, 0, 27)),
    Feld("Status", "Dokumentenstatus", (-180, 9, -140, 18)),
    Feld("Projekt", "Kunde/ Projekt", (-140, 9, -100, 18)),
    Feld("Positionsnummer", "Pos.", (-180, 0, -165, 9)),
    Feld("Stückzahl", "Stück", (-165, 0, -150, 9)),
    Feld(None, "Maßstab", (-150, 0, -130, 9)),
    Feld("Gewicht", "Masse", (-130, 0, -100, 9)),
    Feld("Zeichnungsnummer", "Zeichnungsnummer", (-100, 0, -60, 9)),
    Feld("Änderungsindex", "Änd.", (-60, 0, -52, 9)),
    Feld("DateCompleted", "Ausgabedatum", (-52, 0, -24, 9)),
    Feld(None, "Spr.", (-24, 0, -16, 9), fest="de"),
    Feld(None, "Blatt", (-16, 0, 0, 9)),
),
    # Sonde 04.12.2026: `SetupSheet5` mit der .slddrt bringt Eigenschaften der Nutzerzeichnung (Auspresscheibe) mit –
    # „Zeichnungsstatus = Freigegeben“ (Plan 2026-12-04 Punkt 8, Z-SCH-2), dazu Werte eines Messers. Entfernt werden die,
    # die zu keiner swki-Zeichnung passen; Firmenname und Abteilung bleiben, Material und Description überschreibt
    # `zeichnen._eigenschaften`.
    vorlagenreste=("Zeichnungsstatus", "Brennfläche", "Kunde", "Punch-ID", "Auslenktyp"))


def zeichnungs_link(eigenschaft: str) -> str:
    """Verknüpfung einer Feldnotiz, die eine Eigenschaft der Zeichnung zeigt (statt `$PRPSHEET`, Eigenschaft des
    Teils; Sonde 04.12.2026: bleibt nach dem Wiederöffnen)."""
    return f'$PRP:"{eigenschaft}"'

SAETZE: dict[str, Formatsatz] = {"sw": SW_STANDARD, "krampe": KRAMPE}

# Pflichtfelder (Z-SCH-1) je Formatsatz `krampe`: Feld → Eigenschaft des Teils; Dokumentart, Eigentümer und Blatt sind
# Aufdruck bzw. SolidWorks (Blattzähler). „Genehmigt von“ zeigt `Geprüft von`: bleibt leer bis zur Abnahme (Z-SCH-2).
KRAMPE_PFLICHT = {"sachnummer": "Zeichnungsnummer", "titel": "Benennung", "ersteller": "Konstrukteur",
                  "ausgabedatum": "DateCompleted", "freigegeben": "Geprüft von"}

# Einpassen eines Feldwerts (Nutzer 28.11.2026: „nichts überläuft“): erst die Schrifthöhe verkleinern, nicht unter
# `MIN_HOEHE_MM` (das Format selbst nutzt 1,8 mm im Feld „Kunde/ Projekt“), dann die Breite der Zeichen, nicht unter
# `MIN_BREITE`. `LUFT_MM`: Abstand zum rechten Feldrand.
MIN_HOEHE_MM = 1.8
MIN_BREITE = 0.7
LUFT_MM = 1.0
_TOL_MM = 0.3   # Überlauf erst ab so viel über dem Feldrand (Strichstärke, PDF-Rundung)


# Breite eines Feldwerts ohne SolidWorks (Zeichnungshinweise, Nutzer 29.11.2026: in die Bemerkung nur, wenn Platz ist –
# `swki bauen` schreibt die Bemerkung ins Teil, bevor eine Zeichnung da ist). Vorschub je Zeichen in 1/1000 em der Schrift
# des Krampe-Formats (Century Gothic, `C:\Windows\Fonts\Gothic.ttf`, mit pymupdf `Font.glyph_advance` ausgelesen
# 29.11.2026); PDF-Schriftgröße = 4/3 der Schrifthöhe. Kalibrierung: „ISO 8015:2011; Zeichnung maßgebend“ bei 2,5 mm
# 62,08 mm (live 28.11.2026: 62,1 mm, ergebnisse.md). Unbekannte Zeichen zählen wie das breiteste (1 em).
_VORSCHUB = {
    '0': 554, '1': 554, '2': 554, '3': 554, '4': 554, '5': 554, '6': 554, '7': 554, '8': 554, '9': 554, 'a': 683,
    'b': 682, 'c': 647, 'd': 685, 'e': 650, 'f': 314, 'g': 673, 'h': 610, 'i': 200, 'j': 203, 'k': 502, 'l': 200,
    'm': 938, 'n': 610, 'o': 655, 'p': 682, 'q': 682, 'r': 301, 's': 388, 't': 339, 'u': 608, 'v': 554, 'w': 831,
    'x': 480, 'y': 536, 'z': 425, 'A': 740, 'B': 574, 'C': 813, 'D': 744, 'E': 536, 'F': 485, 'G': 872, 'H': 683,
    'I': 226, 'J': 482, 'K': 591, 'L': 462, 'M': 919, 'N': 740, 'O': 869, 'P': 592, 'Q': 871, 'R': 607, 'S': 498,
    'T': 426, 'U': 655, 'V': 702, 'W': 960, 'X': 609, 'Y': 592, 'Z': 480, '!': 295, '"': 309, '#': 720, '$': 554,
    '%': 775, '&': 757, "'": 198, '(': 369, ')': 369, '*': 425, '+': 606, ',': 277, '-': 332, '.': 277, '/': 437,
    ':': 277, ';': 277, '<': 606, '=': 606, '>': 606, '?': 591, '@': 867, '[': 351, '\\': 605, ']': 351, '^': 672,
    '_': 500, '`': 378, '{': 351, '|': 672, '}': 351, '~': 606, ' ': 277, 'Ä': 740, 'Ö': 869, 'Ü': 655, 'ä': 683,
    'ö': 655, 'ü': 608, 'ß': 554, '°': 400, '±': 549, '×': 606, '≤': 549, '≥': 549, 'Ø': 868, '–': 500, '−': 606,
    '…': 1000, '·': 333, '„': 502, '“': 502, '”': 484, '’': 351, 'µ': 576, '²': 332, '³': 344,
}
# Schrifthöhe der Feldnotizen im Krampe-Format (Live-PDF 28.11.2026), sonst 2,5 mm; die Notiz beginnt 1,5 mm rechts der
# Feldkante (`LUFT_MM` ist der Abstand rechts)
FELD_HOEHE_MM = {"Allgemeintoleranz": 3.5, "Oberflächengüte": 3.5, "Werkstückkanten": 3.5, "Material": 3.5,
                 "Rohmaß": 3.5, "Konstrukteur": 3.5, "Zeichnungsnummer": 3.5, "DateCompleted": 3.5, "Benennung": 5.0}
FELD_HOEHE_STANDARD_MM = 2.5
FELD_EINZUG_MM = 1.5


def textbreite_mm(text: str, hoehe_mm: float) -> float:
    """Breite einer Zeile in der Schrift des Krampe-Formats bei Schrifthöhe `hoehe_mm` (ohne SolidWorks)."""
    return sum(_VORSCHUB.get(c, 1000) for c in text) / 1000 * hoehe_mm * 4 / 3


def passt_ins_feld(s: "Formatsatz", eigenschaft: str, text: str) -> bool:
    """Passt `text` in der Schrift des Formats (ohne `einpassen`) in das Feld der Eigenschaft?"""
    f = s.feld(eigenschaft)
    if f is None:
        return False
    verfuegbar = f.zelle[2] - f.zelle[0] - FELD_EINZUG_MM - LUFT_MM
    return textbreite_mm(text, FELD_HOEHE_MM.get(eigenschaft, FELD_HOEHE_STANDARD_MM)) <= verfuegbar


def satz(name: str | None, formate: tuple[str, ...] | None = None) -> Formatsatz:
    """Formatsatz nach Namen (None: SW-Standard), mit den vorhandenen Blattformaten. Unbekannt: KeyError."""
    s = SAETZE[name or "sw"]
    return replace(s, formate=tuple(formate)) if formate is not None else s


def absolut(rel: tuple[float, float, float, float], ecke: tuple[float, float]) -> tuple[float, float, float, float]:
    """Relatives Rechteck an der rechten unteren Ecke des Zeichenfelds `ecke` = (x1, y0) → Blatt-mm."""
    return (ecke[0] + rel[0], ecke[1] + rel[1], ecke[0] + rel[2], ecke[1] + rel[3])


def einpassen(breite_mm: float, hoehe_mm: float, breitenfaktor: float,
              verfuegbar_mm: float) -> tuple[float, float, bool]:
    """(Schrifthöhe, Breitenfaktor, passt) für einen Feldtext, der bei `hoehe_mm`/`breitenfaktor` `breite_mm` breit ist.
    Die Breite ist proportional zu Höhe und Breitenfaktor. Höhe auf 0,05 mm, Faktor auf 0,01 abgerundet."""
    if breite_mm <= verfuegbar_mm:
        return hoehe_mm, breitenfaktor, True
    hoehe = math.floor(hoehe_mm * verfuegbar_mm / breite_mm / 0.05 + 1e-9) * 0.05
    if hoehe >= MIN_HOEHE_MM - 1e-9:
        return round(hoehe, 2), breitenfaktor, True
    breite_min = breite_mm * MIN_HOEHE_MM / hoehe_mm
    faktor = math.floor(breitenfaktor * verfuegbar_mm / breite_min / 0.01 + 1e-9) * 0.01
    if faktor >= MIN_BREITE - 1e-9:
        return MIN_HOEHE_MM, round(faktor, 2), True
    return MIN_HOEHE_MM, MIN_BREITE, False


def _norm(text: str) -> str:
    return " ".join((text or "").split())


def feldzeilen(pdf_texte: list[tuple[str, tuple]], s: Formatsatz,
               ecke: tuple[float, float]) -> dict[Feld, list[tuple[str, tuple]]]:
    """Zeilen des PDFs je Feld: Anfang der Zeile (linke Kante + 0,5 mm, mittlere Höhe) in der Zelle, ohne die
    Beschriftung des Felds."""
    aus: dict[Feld, list[tuple[str, tuple]]] = {f: [] for f in s.felder}
    for text, r in pdf_texte:
        x, y = r[0] + 0.5, (r[1] + r[3]) / 2
        for f in s.felder:
            x0, y0, x1, y1 = absolut(f.zelle, ecke)
            if x0 <= x <= x1 and y0 <= y <= y1:
                if _norm(text) != _norm(f.beschriftung):
                    aus[f].append((text, r))
                break
    return aus


def feldtext(zeilen: list[tuple[str, tuple]]) -> str:
    """Wert eines Felds aus seinen Zeilen (von oben nach unten), Leerraum zusammengefasst."""
    return _norm(" ".join(t for t, _ in sorted(zeilen, key=lambda z: (-z[1][3], z[1][0]))))


def ueberlauf(zeilen: list[tuple[str, tuple]], zelle: tuple[float, float, float, float]) -> list[tuple[str, tuple]]:
    """Zeilen, die über die Zelle hinausragen (rechts, unten oder oben)."""
    x0, y0, x1, y1 = zelle
    return [(t, r) for t, r in zeilen if r[2] > x1 + _TOL_MM or r[1] < y0 - _TOL_MM or r[3] > y1 + _TOL_MM
            or r[0] < x0 - _TOL_MM]


def _mm(r: tuple) -> str:
    return f"({r[0]:.1f}, {r[1]:.1f})–({r[2]:.1f}, {r[3]:.1f}) mm"


def felder_pruefen(pdf_texte: list[tuple[str, tuple]], soll: list[tuple[str, str, str]], s: Formatsatz,
                   ecke: tuple[float, float], werte: dict[str, str] | None = None) -> list[str]:
    """Stehen die Soll-Texte (Regel, Eigenschaft, Text) im PDF im Feld ihrer Eigenschaft (`feldzeilen`, Teiltext,
    Leerraum normalisiert), ohne dass eine Zeile des Felds über die Zelle hinausragt? Mit `werte` (ganzer Feldtext je
    Eigenschaft, `toleranzangaben.schriftfeld_werte`) muss das Feld genau diesen Text tragen – „Ø55“ steckt auch in
    „Ø550“. Meldungen `SCHRIFTFELD_WERT_FEHLT` und `SCHRIFTFELD_UEBERLAUF`, mit der Regel in Klammern am Ende."""
    zeilen = feldzeilen(pdf_texte, s, ecke)
    meldungen, geprueft, fehlt, erste = [], set(), set(), {}
    for regel, eigenschaft, text in soll:
        f = s.feld(eigenschaft)
        if f is None:
            meldungen.append(f"SCHRIFTFELD_WERT_FEHLT: {eigenschaft} – kein Feld im Formatsatz {s.name} ({regel})")
            continue
        ist = feldtext(zeilen[f])
        if _norm(text) not in ist:
            wo = f"im Feld steht „{ist}“" if ist else "das Feld ist leer"
            meldungen.append(f"SCHRIFTFELD_WERT_FEHLT: {eigenschaft} – „{text}“ nicht im Feld „{f.beschriftung}“, "
                             f"{wo} ({regel})")
            fehlt.add(f)
        if f not in geprueft:
            geprueft.add(f)
            zelle = absolut(f.zelle, ecke)
            for t, r in ueberlauf(zeilen[f], zelle):
                meldungen.append(f"SCHRIFTFELD_UEBERLAUF: {eigenschaft} – „{t}“ bei {_mm(r)} ragt aus dem Feld "
                                 f"„{f.beschriftung}“ {_mm(zelle)} ({regel})")
        erste.setdefault(f, (regel, eigenschaft))
    for f, (regel, eigenschaft) in erste.items():   # alle Teile da: der ganze Feldtext muss stimmen
        ist = feldtext(zeilen[f])
        if f not in fehlt and werte and eigenschaft in werte and ist != _norm(werte[eigenschaft]):
            meldungen.append(f"SCHRIFTFELD_WERT_FEHLT: {eigenschaft} – im Feld „{f.beschriftung}“ steht „{ist}“ statt "
                             f"„{werte[eigenschaft]}“ ({regel})")
    return meldungen
