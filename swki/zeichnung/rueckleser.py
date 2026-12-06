"""Rückleser der Zeichnungsprüfung (Plan Z1.4 Task 4b, Design §8.1): eine von `swki zeichnen` gespeicherte SLDDRW
schreibgeschützt öffnen, als Ist-Modell (`ist.py`) lesen und ohne Speichern wieder schließen. Geschlossen wird nur, was
dieses Öffnen neu geladen hat (die Zeichnung und das mitgeladene Teil); vorher offene Dokumente bleiben unberührt.

Leselogik wie beim Zeichnen (nicht kopiert): Hilfslinien und Bezugspunkte linearer Maße `anforderungen_setzen.
hilfslinien`, sichtbare Kanten `sichtbare_kanten`, Kante am Bezugspunkt `kante_am_punkt` (dieselbe Streckenregel samt
verlängerter Kante an einer virtuellen Fasenecke), Wert `wert_mm`, Maßname `bemassen.kurzname`, Eigenschaften
`compiler.eigenschaften.lies_eigenschaften`. Spike: `docs/zeichnungsableitung/spike-z1.md` (Stufe 4, g–i), Sonde
Task 4b (28.11.2026, SpannplatteZ/BuchseZ/Spannplatte): Anmerkungen hängen an Kanten (Typ 1), deren Nachbarflächen die
Feature-Namen liefern (im Schnitt zusätzlich „Schnitt1“); Mittellinien sind Konstruktionslinien der Ansichtsskizze;
Ø an Linearmaßen des Längsschnitts kommt als Präfix `<MOD-DIAM>`, Ⓔ als Suffix `<MOD-EP>`.

API (swki api methode, SW 2025): ISldWorks.OpenDoc6 (6, 2001; swDocDRAWING = 3, swOpenDocOptions_Silent | _ReadOnly),
GetDocuments (0, 2009), CloseDoc (1); IModelDoc2.GetPathName (0, 2001), GetTitle (0, 2001); IDrawingDoc.GetFirstView,
GetCurrentSheet, GetSheetNames; ISheet.GetName, GetProperties2 (0, 2016: Papier, Vorlage, Maßstab n, m, Winkel, Breite,
Höhe in m); IView.GetNextView, GetName2 (0, 2005), Type (swDrawingViewTypes_e: Blatt 1, Schnitt 2, Einzelheit 3),
ScaleRatio, ScaleDecimal, Position, GetSection (0, 2000) → IDrSection.GetLabel (0, 2000), GetDetail (0, 2001) →
IDetailCircle.GetLabel (0, 2001), GetDisplayDimensions (0, 2009), GetNotes (0, 2009), GetFirstGTOL → IGtol.GetNextGTOL,
GetFirstDatumTag → IDatumTag.GetNext, GetFirstSFSymbol → ISFSymbol.GetNext, GetSketch → ISketch.GetSketchSegments,
ISketchSegment.GetType (swSketchLINE = 0), ConstructionGeometry, ISketchLine.GetStartPoint2/GetEndPoint2 (0, 2000) →
ISketchPoint.X/Y; IDisplayDimension.Type2 (2004), GetText (1; Präfix 1, Suffix 2), ShowParenthesis, GetDisplayData →
IDisplayData.GetTextCount, GetTextAtIndex (1), GetDimension2 (1, 2008) → IDimension.Tolerance (2006) →
IDimensionTolerance.Type, GetMinValue, GetMaxValue, GetHoleFitValue, GetShaftFitValue (0, 2006); INote.GetText,
GetAnnotation; IGtol.GetFrameValues (1), GetFrameSymbols2 (1), GetText (1, 2018; swGTolTextCalloutAbove = 3);
IDatumTag.GetLabel (0, 2000); ISFSymbol.GetText (1, 2000; swSFSymbolRoughnessValue1 = 8 Feld a,
swSFSymbolProductionMethod = 2 Feld c); IAnnotation.GetAttachedEntities3 (0, 2008), GetAttachedEntityTypes (0);
IEdge.GetTwoAdjacentFaces2 (0, 2001) → IFace2.GetFeature (0, 2001) → Name.

Geometrie für die Lesbarkeit (Plan 2026-12-05 Task 8; Spike 05.12.2026, `spikes/zps_rueckleser_geometrie.py`,
`docs/zeichnungsableitung/ergebnisse.md` „Spike Rückleser-Geometrie“; alles m Blatt absolut, z verworfen):
IDisplayDimension.GetDisplayData (0) → IDisplayData.GetLineCount (0), GetLineAtIndex3 (1; Start 4–6, Ende 7–9),
GetArrowHeadCount (0), GetArrowHeadAtIndex2 (1, 2015; Spitze 0–2, Richtung 3–5), GetTextPositionAtIndex (1; Ecke
unten links in Leserichtung), GetTextHeightAtIndex (1), GetTextAngleAtIndex (1; rad); INote/IGtol/IDatumTag/ISFSymbol.
GetAnnotation (0) → IAnnotation.GetLeaderCount (0), GetLeaderPointsAtIndex (1; [x, y, z, …]), GetDisplayData (0),
GetType (0; swAnnotationType_e.swNote = 6); IView.GetOutline (0), GetAnnotations (0, 2005), GetSectionLineCount2
(1 aus, 2003), GetSectionLineInfo2 (0, 2003; Segmente relativ zur Ansichtsposition), GetSectionLineStrings (0).
Kreislage (Kreise in Kantenansicht als Strecke): IEdge.GetCurve (0) → ICurve.CircleParams (0; [Mitte[3], Achse[3],
Radius]) → IMathUtility.CreateVector (1, 2001) → IMathVector.MultiplyTransform (1, 2001; IView.ModelToViewTransform
(0, 2001)) → IMathVector.ArrayData (0, 2001).
Breite der Texte gibt es nicht (`GetTextBoxAtIndex` nicht im Index): Rechtecke aus dem PDF (`lesbarkeit.texte`).
Blattformat (Messlauf Z-LES-2, Task 11): IAnnotation.OwnerType (0, 2005; swAnnotationOwner_e.
swAnnotationOwner_DrawingTemplate = 2) – Notizen der Vorlage im Rahmenband (Zonenbeschriftung) sind keine Angaben;
live ungeprüft (Lauf B).
"""

import math
import os
import re
from dataclasses import replace
from pathlib import Path

from swki.compiler import sw
from swki.compiler.eigenschaften import lies_eigenschaften
from swki.compiler.sw import mathutil
from swki.konfig import lade_rechner
from swki.verbindung import byref_long, r8_array, verbinde
from swki.zeichnung import anforderungen_setzen as anf
from swki.zeichnung.bemassen import _anzeige, _ruf, kurzname
from swki.zeichnung.blatt import FORMATE, zeichenfeld
from swki.zeichnung.geometrie_pruefen import TOL_MM, abstand
from swki.zeichnung.ist import Ist, IstAngabe, IstAnsicht, IstMass, IstToleranz
from swki.zeichnung.lesbarkeit import texte
from swki.zeichnung.mittellinien import ECKE_MM
from swki.zeichnung.zeichnen import ZeichnungFehler

DOC_ZEICHNUNG = 3                       # swDocumentTypes_e.swDocDRAWING
OEFFNEN_LESEN = 1 | 2                   # swOpenDocOptions_Silent | swOpenDocOptions_ReadOnly
BLATT, SCHNITT, EINZELHEIT = 1, 2, 3    # swDrawingViewTypes_e
LINEAR = anf.LINEAR                     # swDimensionType_e: Linear, HorLinear, VertLinear
WINKEL = 3                              # swAngularDimension
RADIUS, RADIUS_LINEAR = 5, 14           # swRadialDimension, swRadialLinearDimension
DURCHMESSER, DURCHMESSER_LINEAR = 6, 15  # swDiameterDimension, swDiametricLinearDimension
PRAEFIX, SUFFIX = 1, 2                  # swDimensionTextParts_e
KANTE = 1                               # swSelectType_e.swSelEDGES (angehängte Entität)
SKIZZE_LINIE = 0                        # swSketchSegments_e.swSketchLINE
SF_FELD_A, SF_FELD_C = 8, 2             # swSurfaceFinishSymbolText_e: RoughnessValue1, ProductionMethod
RAHMEN_OBEN = 3                         # swGTolTextParts_e.swGTolTextCalloutAbove
# swTolType_e → Ist-Typ; was hier fehlt (BASIC 1, MIN 5, MAX 6, FITTOLONLY 9, BLOCK 10, General 11), heißt
# „swTolType <n>“ und ist nie „keine“ (sonst ginge eine Toleranz ohne Funktion, Z-TOL-3, verloren)
TOL_TYP = {0: "keine", 2: "bilateral", 3: "grenz", 4: "symmetrisch", 7: "passung", 8: "passung"}
FORMAT_TOL_MM = 1.0


# --- reine Teile -----------------------------------------------------------------------------------------------------

def toleranz(typ: int, minimum: float, maximum: float, bohrung: str, welle: str) -> IstToleranz:
    """IDimensionTolerance → IstToleranz: Abmaße in mm, `unten` mit Vorzeichen (negativ unter dem Nennmaß; ±0,02 ergibt
    symmetrisch 0,02 / −0,02, Review Task 3 M2). Passung: Bohrung (groß) oder Welle (klein); sind beide gesetzt, ist
    die Passung „Bohrung/Welle“ (Gesamtreview M3: sonst gälte „H7/g6“ an einer Bohrung still als „H7“)."""
    art = TOL_TYP.get(typ, f"swTolType {typ}")
    if art == "keine":
        return IstToleranz("keine", None, None, None)
    oben, unten = maximum * 1000, minimum * 1000
    if art == "passung":
        werte = [w.strip() for w in (bohrung or "", welle or "") if w and w.strip()]
        return IstToleranz("passung", "/".join(werte) or None, oben, unten)
    return IstToleranz(art, None, oben, unten)


def _hat_durchmesser(text: str | None) -> bool:
    return "<MOD-DIAM>" in (text or "") or "Ø" in (text or "")


def massart(typ2: int, praefix: str, anzeige: str) -> str | None:
    """Maßart aus `IDisplayDimension.Type2`: linear (mit Ø im Präfix: Durchmesser, wie im Längsschnitt der Buchse),
    Durchmesser, Radius, Winkel; None für alles andere (Koordinaten-, Fasen-, Bogenmaß: nicht prüfbar, Meldung)."""
    if typ2 in LINEAR:
        return "durchmesser" if _hat_durchmesser(praefix) else "laenge"
    if typ2 in (DURCHMESSER, DURCHMESSER_LINEAR):
        return "durchmesser"
    if typ2 in (RADIUS, RADIUS_LINEAR):
        return "radius"
    if typ2 == WINKEL:
        return "winkel"
    return None


def praefix(art: str, text: str, anzeige: str) -> str:
    """Präfix laut Rücklesen. Ein Ø-Maß zeigt das Zeichen auch ohne Präfixtext (Typ Durchmesser): steht es in der
    angezeigten Zahl, kommt es ans Präfix (Plan Task 2: „Präfix oder Teil des Werts laut Rücklesen“)."""
    text = text or ""
    if art == "durchmesser" and not _hat_durchmesser(text) and _hat_durchmesser(anzeige):
        return text + "Ø"
    return text


def anzahl(text: str | None) -> int | None:
    """„n ד über dem Toleranzrahmen (`IGtol.GetText(3)`) → n; sonst None."""
    t = re.match(r"\s*(\d+)\s*[×x]", text or "")
    return int(t.group(1)) if t else None


def format_name(breite_mm: float, hoehe_mm: float) -> str:
    """Blattformat aus der Blattgröße (`blatt.FORMATE`); unbekannt: „B×H“ (die Lesbarkeit meldet es als unbekannt)."""
    for name, (b, h) in FORMATE.items():
        if abs(b - breite_mm) <= FORMAT_TOL_MM and abs(h - hoehe_mm) <= FORMAT_TOL_MM:
            return name
    return f"{breite_mm:.0f}×{hoehe_mm:.0f}"


def massstab_text(zaehler: float, nenner: float) -> str:
    def z(x: float) -> str:
        return f"{x:g}".replace(".", ",")
    return f"{z(zaehler)}:{z(nenner)}"


def rauheitstext(feld_a: str | None, feld_c: str | None) -> str:
    """Anforderung steht im Feld a (`ISFSymbol.GetText(8)`); Text im Feld c (Fertigungsverfahren, `GetText(2)`) macht
    den Text abweichend – Nachtrag Task 4b: „weicht ab“, nie still."""
    a, c = (feld_a or "").strip(), (feld_c or "").strip()
    return " ".join(t for t in (a, f"(Feld c: {c})" if c else "") if t)


def _naechstes_ende(p, k: anf.Kante) -> tuple[float, float]:
    return min((k.a, k.e), key=lambda q: math.dist(p, q))


FASE_VERHAELTNIS = 1.5   # Fasenkante höchstens so lang wie 1,5 × Abstand Ecke–Kantenende (45° an 90°: √2 ≈ 1,41)


def virtuelle_ecke(p: tuple[float, float], kanten: list[anf.Kante]) -> bool:
    """Gedachte scharfe Ecke einer gerundeten oder gefasten Ecke (Live 28.11.: Tasche 50 × 30 mit R4 der SpannplatteZ,
    die geraden Kanten enden 4 mm × Maßstab vor dem Punkt): p liegt auf den Geraden zweier nicht paralleler sichtbarer
    gerader Kanten (`PUNKT_TOL_MM`), hinter ihren zu p nächsten Enden, und eine sichtbare Kante bricht die Ecke
    zwischen diesen Enden (`_bricht_ecke`: tangentialer Bogen oder kurze Fasenkante nahe der Ecke). Wie
    `mittellinien.ohne_kante` („gedachte scharfe Ecke“), aber nur, wo die Ecke wirklich gezeichnet ist – nicht an der
    Spitze eines Trapezes, dessen Deckkante die Seiten verbindet (Review 4b, M1)."""
    tol = anf.PUNKT_TOL_MM
    geraden = [k for k in kanten if not k.kreis and not k.punkt and k.laenge() > 1e-6
               and anf._abstand_gerade(p, k.a, k.e) <= tol]
    for i, k1 in enumerate(geraden):
        for k2 in geraden[i + 1:]:
            d1 = ((k1.e[0] - k1.a[0]) / k1.laenge(), (k1.e[1] - k1.a[1]) / k1.laenge())
            d2 = ((k2.e[0] - k2.a[0]) / k2.laenge(), (k2.e[1] - k2.a[1]) / k2.laenge())
            if abs(d1[0] * d2[1] - d1[1] * d2[0]) < 0.1:      # parallel: kein Schnittpunkt
                continue
            e1, e2 = _naechstes_ende(p, k1), _naechstes_ende(p, k2)
            if not (_hinter_ende(p, k1, e1, tol) and _hinter_ende(p, k2, e2, tol)):
                continue
            if any(b is not k1 and b is not k2 and not b.punkt and _bricht_ecke(b, p, e1, e2, k1, k2, tol)
                   for b in kanten):
                return True
    return False


def _hinter_ende(p, k: anf.Kante, ende, tol: float) -> bool:
    """p liegt auf der Verlängerung der Kante hinter `ende`, nicht auf der Kante selbst."""
    fern = k.e if ende == k.a else k.a
    lang = math.dist(ende, fern)
    return ((p[0] - ende[0]) * (ende[0] - fern[0]) + (p[1] - ende[1]) * (ende[1] - fern[1])) / lang >= -tol


def _bricht_ecke(b: anf.Kante, p, e1, e2, k1: anf.Kante, k2: anf.Kante, tol: float) -> bool:
    """Bricht die Kante b die Ecke p zwischen den Kantenenden e1, e2? Eine Verrundung ist ein Bogen, der beide Geraden
    berührt (Mitte im Abstand r von beiden, `tol`), gleich welcher Größe. Eine Fase ist eine gerade Verbindung nahe
    der Ecke: beide Enden höchstens `mittellinien.ECKE_MM` von p (dieselbe Grenze, mit der das Zeichnen eine gedachte
    scharfe Ecke annimmt) und die Kante höchstens `FASE_VERHAELTNIS` × diesen Abstand lang. Ein Bogen, der nicht
    berührt, bricht keine Ecke. Sonst wäre jede Fläche zwischen zwei Seiten eine „Fase“ (Trapez: Deckkante 80 mm,
    Spitze 89 mm von ihren Enden)."""
    if not _verbindet(b, e1, e2, tol):
        return False
    if b.kreis:
        m, r = b.kreis
        return (abs(anf._abstand_gerade(m, k1.a, k1.e) - r) <= tol
                and abs(anf._abstand_gerade(m, k2.a, k2.e) - r) <= tol)
    weit = max(math.dist(p, e1), math.dist(p, e2))
    return weit <= ECKE_MM + tol and b.laenge() <= FASE_VERHAELTNIS * weit + tol


def _verbindet(b: anf.Kante, e1, e2, tol: float) -> bool:
    return ((math.dist(b.a, e1) <= tol and math.dist(b.e, e2) <= tol)
            or (math.dist(b.a, e2) <= tol and math.dist(b.e, e1) <= tol))


def verdeckt(punkte: list[tuple[float, float]], richtung: str, linien: list[tuple], kanten: list[anf.Kante],
             mittellinien: list[tuple], massstab: float) -> bool:
    """Wahr, wenn ein Bezugspunkt des Maßes weder an einer sichtbaren Kante (`anforderungen_setzen.kante_am_punkt`,
    dieselbe Streckenregel wie beim Umwandeln, mit verlängerter Kante bei einer virtuellen Fasenecke) noch an einer
    gedachten scharfen Ecke (`virtuelle_ecke`) noch auf einer Mittellinie (`PUNKT_TOL_MM`) liegt – Maß an verdeckter
    Kante oder ohne sichtbaren Bezug (Z-ANS-1). Nutzer 05.12.2026 (Kamerahalter, Bogenabstand des Langlochs): die Mitte
    eines Bogens (kein Vollkreis um dieselbe Mitte) ist nur mit gezeichnetem Mittelpunktkreuz (`kreuz_linien`) oder
    Mittellinie durch den Punkt ein Bezug – die Bogenmitte selbst ist leer."""
    def auf_mittellinie(p):
        return any(anf._abstand_strecke(p, a, e) <= anf.PUNKT_TOL_MM for a, e in mittellinien)

    for p, h in zip(punkte, linien):
        k = anf.kante_am_punkt(p, richtung, kanten, h, massstab)
        if k is not None and anf.leere_bogenmitte(p, k, kanten):
            if auf_mittellinie(p):
                continue
            return True
        if k is not None or virtuelle_ecke(p, kanten):
            continue
        if auf_mittellinie(p):
            continue
        return True
    return False


KREUZ_ARM_MM = 1.5    # halbe Armlänge, mit der ein gelesenes Mittelpunktkreuz als Mittellinie zählt


def kreuz_linien(mitten: list[tuple[float, float]]) -> list[tuple]:
    """Mittelpunktkreuze (Blatt-mm) als zwei kurze Linien je Kreuz – `verdeckt` zählt Punkte auf ihnen als Bezug."""
    a = KREUZ_ARM_MM
    return [s for x, y in mitten for s in (((x - a, y), (x + a, y)), ((x, y - a), (x, y + a)))]


# --- Geometrie für die Lesbarkeit (Plan 2026-12-05 Task 8, Spike 05.12.2026, `ergebnisse.md`) -------------------------
# Alles in Blatt-mm, z-Werte verworfen (z ist ein Ansichtsversatz ohne Bedeutung).

PARALLEL_SIN = 0.02    # Linie parallel zur Pfeilrichtung, wenn |sin| des Zwischenwinkels darunter liegt
PDF_RAND_MM = 1.0      # Textanker liegt höchstens so weit außerhalb des PDF-Textrechtecks
ANKER_VERSATZ_MM = 0.42   # Spike: waagerecht Anker = (PDF-x0, PDF-y0 + 0,42), senkrecht = (PDF-x1 − 0,42, PDF-y0)
WINKEL_TOL = 0.02      # rad: so nah an 0 bzw. π/2 gilt ein Text als waagerecht bzw. senkrecht
KREIS_ECKEN = 24       # Vollkreis als 24-Eck; Bögen anteilig
VOLLKREIS_MM = 0.01    # Kreis mit Anfang ≈ Ende ist ein Vollkreis
KANTENANSICHT_Z = 0.5  # Kreisachse mit |z| darunter (normiert) liegt in der Blattebene: der Kreis steht auf der Kante
_STEUERTEXT = re.compile(r"<[A-Z]+-[^<>]*>")   # SolidWorks-Steuertexte: <MOD-DIAM>, <MOD-EP>, <IGTOL-FLAT> …

Punkt = tuple[float, float]
Strecke = tuple[Punkt, Punkt]
Anker = tuple[str, Punkt, float, float]    # Text, Anker (Ecke unten links in Leserichtung), Höhe mm, Winkel rad


def _p(x_m: float, y_m: float) -> Punkt:
    return (round(x_m * 1000, 3), round(y_m * 1000, 3))


def strecke_aus_linie(roh) -> Strecke:
    """`IDisplayData.GetLineAtIndex3`: [Farbe, Linientyp, Linienstil, Stärke, Start[3], Ende[3]] in m, Blatt absolut."""
    w = list(roh)
    return (_p(w[4], w[5]), _p(w[7], w[8]))


def pfeil_aus_roh(roh) -> tuple[Punkt, tuple[float, float]]:
    """`IDisplayData.GetArrowHeadAtIndex2`: [Spitze[3] m, Richtung[3], Breite, Höhe, Stil, Normale[3]] → (Spitze mm,
    Richtung)."""
    w = list(roh)
    return _p(w[0], w[1]), (float(w[3]), float(w[4]))


def _einheit(v) -> tuple[float, float] | None:
    n = math.hypot(v[0], v[1])
    return None if n < 1e-9 else (v[0] / n, v[1] / n)


def _abstand_gerade(p: Punkt, s: Strecke) -> float:
    (ax, ay), (bx, by) = s
    n = math.hypot(bx - ax, by - ay)
    return abs((p[0] - ax) * (by - ay) - (p[1] - ay) * (bx - ax)) / n


def zerlege_linien(linien: list[Strecke], pfeile: list[tuple[Punkt, tuple[float, float]]]
                   ) -> tuple[tuple[Strecke, ...], tuple[Strecke, ...]] | None:
    """Linien der Maßanzeige in (Maßlinie, übrige) teilen: Maßlinie ist jede Linie parallel zu einer Pfeilrichtung
    (|sin| < `PARALLEL_SIN`), auf deren Gerade die Spitze dieses Pfeils liegt (≤ `geometrie_pruefen.TOL_MM`); übrige
    sind Hilfs- und Mittellinien. Linien der Länge null zählen nicht. Ohne Pfeil oder ohne Maßlinie: None.

    Ordnung: die Maßlinienstücke werden entlang der Richtung des ersten passenden Pfeils gleich orientiert und nach
    ihrem Anfang sortiert – `masslinie[0][0]` und `masslinie[-1][1]` sind die äußersten Enden (`pruefen._pfeilspitzen`,
    `_mittelpunkte`; Stücke einer Maßlinie stoßen aneinander, sie überdecken sich nicht)."""
    richtungen = [(p, r) for p, roh in pfeile if (r := _einheit(roh)) is not None]
    if not richtungen:
        return None
    masslinie, uebrige, bezug = [], [], None
    for s in linien:
        d = _einheit((s[1][0] - s[0][0], s[1][1] - s[0][1]))
        if d is None:
            continue
        treffer = next((r for p, r in richtungen
                        if abs(d[0] * r[1] - d[1] * r[0]) < PARALLEL_SIN and _abstand_gerade(p, s) <= TOL_MM), None)
        if treffer is None:
            uebrige.append(s)
            continue
        bezug = bezug or treffer
        masslinie.append(s)
    if not masslinie:
        return None

    def t(q: Punkt) -> float:
        return q[0] * bezug[0] + q[1] * bezug[1]

    gerichtet = [s if t(s[0]) <= t(s[1]) else (s[1], s[0]) for s in masslinie]
    return tuple(sorted(gerichtet, key=lambda s: (t(s[0]), t(s[1])))), tuple(uebrige)


def anker_aus_roh(text, pos, hoehe, winkel) -> Anker:
    """`IDisplayData.GetTextAtIndex`, `GetTextPositionAtIndex` (m, Blatt absolut), `GetTextHeightAtIndex` (m),
    `GetTextAngleAtIndex` (rad) → Anker in mm."""
    w = list(pos)
    return str(text or ""), _p(w[0], w[1]), round(float(hoehe) * 1000, 3), float(winkel)


def ist_steuertext(text: str) -> bool:
    """Nur SolidWorks-Steuertexte (`<MOD-DIAM>`, `<MOD-EP>`, `<IGTOL-FLAT>` …) und Leerraum: im PDF ein Zeichen oder
    Symbol, oft ohne eigene Textzeile."""
    return bool(text.strip()) and not _STEUERTEXT.sub("", text).strip()


def _quadrat(p: Punkt, h: float, w: float) -> tuple[float, float, float, float]:
    """Quadrat der Texthöhe ab dem Anker in Leserichtung (Kopf links davon), achsparallel umschlossen."""
    d, n = (math.cos(w), math.sin(w)), (-math.sin(w), math.cos(w))
    ecken = [(p[0] + u * h * d[0] + v * h * n[0], p[1] + u * h * d[1] + v * h * n[1]) for u in (0, 1) for v in (0, 1)]
    return (min(x for x, _ in ecken), min(y for _, y in ecken), max(x for x, _ in ecken), max(y for _, y in ecken))


def _querversatz(p: Punkt, r, w: float) -> float | None:
    """Versatz des Ankers p quer zur Leserichtung gegen die erwartete Lage im PDF-Rechteck r (Spike): waagerecht
    |p.y − (y0 + 0,42)|, senkrecht (π/2) |p.x − (x1 − 0,42)|; liegt der Anker in Leserichtung vor dem Zeilenanfang
    (mehr als `PDF_RAND_MM`), ist r keine Zeile dieses Texts: inf. Andere Winkel: None (unbekannt). Wie weit der Anker
    in Leserichtung hinter dem Zeilenanfang steht, zählt nicht (Review M1: ein Text mitten in einer langen Zeile)."""
    if abs(math.sin(w)) < WINKEL_TOL and math.cos(w) > 0:
        return abs(p[1] - (r[1] + ANKER_VERSATZ_MM)) if p[0] >= r[0] - PDF_RAND_MM else math.inf
    if abs(math.cos(w)) < WINKEL_TOL and math.sin(w) > 0:
        return abs(p[0] - (r[2] - ANKER_VERSATZ_MM)) if p[1] >= r[1] - PDF_RAND_MM else math.inf
    return None


def _vereinige(rechtecke) -> tuple[float, float, float, float] | None:
    rs = [r for r in rechtecke if r is not None]
    if not rs:
        return None
    return (round(min(r[0] for r in rs), 3), round(min(r[1] for r in rs), 3), round(max(r[2] for r in rs), 3),
            round(max(r[3] for r in rs), 3))


def rechteck_aus_pdf(anker: list[Anker], pdf_texte) -> tuple[float, float, float, float] | None:
    """Kasten der Texte einer Anzeige aus dem PDF (`lesbarkeit.texte`; SolidWorks liefert keine Textbreite). Je nicht
    leerem Text das PDF-Textrechteck, das den Anker mit `PDF_RAND_MM` Rand enthält; liegen mehrere darum (PDF-Zeilen
    überlappen sich, 6,4 mm hoch bei 4,5 mm Abstand), das mit dem kleinsten Versatz quer zur Leserichtung
    (`_querversatz`), dann das kleinste; bei schrägem Text das kleinste. Steuertexte (`ist_steuertext`) ohne Treffer werden ein Quadrat der Texthöhe in
    Leserichtung; ein echter Text ohne Treffer macht das Ganze None (Breite unbekannt). Ergebnis: Vereinigung; None,
    wenn kein Text lesbar ist."""
    teile = []
    for text, p, h, w in anker:
        if not text.strip():
            continue
        kandidaten = [r for _, r in pdf_texte or () if r[0] - PDF_RAND_MM <= p[0] <= r[2] + PDF_RAND_MM
                      and r[1] - PDF_RAND_MM <= p[1] <= r[3] + PDF_RAND_MM]
        if kandidaten:
            def rang(r):
                q = _querversatz(p, r, w)
                return (0.0 if q is None else q, (r[2] - r[0]) * (r[3] - r[1]))
            teile.append(tuple(min(kandidaten, key=rang)))
        elif ist_steuertext(text):
            teile.append(_quadrat(p, h, w))
        else:
            return None
    return _vereinige(teile)


def polylinie_aus_feld(feld) -> tuple[Punkt, ...]:
    """`IAnnotation.GetLeaderPointsAtIndex`: flaches Feld [x, y, z, …] in m, Blatt absolut → Polylinie in mm."""
    w = list(feld or ())
    return tuple(_p(w[i], w[i + 1]) for i in range(0, len(w) - 2, 3))


def kasten_der_angabe(text: tuple | None, linien: list[Strecke], hinweislinien) -> tuple[float, float, float, float] | None:
    """Kasten einer Angabe: Texte (`rechteck_aus_pdf`) vereinigt mit der Hüllbox der DisplayData-Linien (Rahmen,
    Rauheitshaken, Bezugsdreieck) ohne die Strecken der Hinweislinien (beide Enden ≤ `TOL_MM` auf einer Hinweislinie).
    None ohne beides."""
    zuege = [(z[i], z[i + 1]) for z in hinweislinien or () for i in range(len(z) - 1)]
    eigen = [s for s in linien if not any(all(abstand(q, h) <= TOL_MM for q in s) for h in zuege)]
    box = None
    if eigen:
        xs, ys = [q[0] for s in eigen for q in s], [q[1] for s in eigen for q in s]
        box = (min(xs), min(ys), max(xs), max(ys))
    return _vereinige([text, box])


def _beschneide(s: Strecke, r) -> Strecke | None:
    """Strecke auf das Rechteck r beschneiden (Liang-Barsky); ganz außerhalb: None."""
    (x0, y0), (x1, y1) = s
    dx, dy = x1 - x0, y1 - y0
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, x0 - r[0]), (dx, r[2] - x0), (-dy, y0 - r[1]), (dy, r[3] - y0)):
        if abs(p) < 1e-12:
            if q < 0:
                return None
            continue
        t = q / p
        if p < 0:
            t0 = max(t0, t)
        else:
            t1 = min(t1, t)
        if t0 > t1:
            return None
    return ((round(x0 + t0 * dx, 3), round(y0 + t0 * dy, 3)), (round(x0 + t1 * dx, 3), round(y0 + t1 * dy, 3)))


def _gerundet(p: Punkt) -> Punkt:
    return (round(p[0], 3), round(p[1], 3))


def _in_kantenansicht(achse: tuple | None) -> bool:
    """Steht die Kreisachse (Ansichtskoordinaten, Länge beliebig) in der Blattebene (|z| < `KANTENANSICHT_Z` nach
    Normierung)? Dann sieht man den Kreis von der Kante, er erscheint als Strecke. None (Lage unbekannt) gilt als
    Draufsicht."""
    if achse is None:
        return False
    n3 = math.sqrt(sum(x * x for x in achse[:3]))
    return n3 > 1e-12 and abs(achse[2] / n3) < KANTENANSICHT_Z


def kreis_strecken(m: Punkt, r: float, a: Punkt, e: Punkt, achse: tuple | None = None) -> tuple[Strecke, ...]:
    """Kreiskante (Mitte m, Radius r in Blatt-mm, Enden a, e) als Strecken. `achse`: Kreisachse in Ansichtskoordinaten
    (`_kreisachsen`; Länge beliebig) oder None (unbekannt → wie senkrecht zum Blatt).
    - Achse in der Blattebene (|z| < `KANTENANSICHT_Z` nach Normierung): der Kreis steht auf der Kante und erscheint als
      Strecke – Bogen mit a ≠ e zwischen a und e, sonst m ± r·d mit d ⟂ (ax, ay) in der Blattebene (Länge 2r).
    - Sonst a ≈ e (`VOLLKREIS_MM`) → Vollkreis als `KREIS_ECKEN`-Eck; Bogen als Polygon über den kürzeren Weg von a
      nach e (Festlegung: Bögen ≤ 180°, wie `zeichnen._strecken`; ein Bogen von genau 180° kann so auf der falschen
      Seite der Sehne liegen – bekannt, bewusst nicht geändert)."""
    if _in_kantenansicht(achse):
        if math.dist(a, e) > VOLLKREIS_MM:
            return ((_gerundet(a), _gerundet(e)),)
        d = _einheit((-achse[1], achse[0]))
        if d is not None:
            return ((_gerundet((m[0] - r * d[0], m[1] - r * d[1])), _gerundet((m[0] + r * d[0], m[1] + r * d[1]))),)
    w0 = math.atan2(a[1] - m[1], a[0] - m[0])
    if math.dist(a, e) <= VOLLKREIS_MM:
        spanne, n = 2 * math.pi, KREIS_ECKEN
    else:
        spanne = (math.atan2(e[1] - m[1], e[0] - m[0]) - w0 + math.pi) % (2 * math.pi) - math.pi
        n = max(1, math.ceil(KREIS_ECKEN * abs(spanne) / (2 * math.pi) - 1e-9))
    punkte = [(m[0] + r * math.cos(w0 + spanne * i / n), m[1] + r * math.sin(w0 + spanne * i / n)) for i in range(n + 1)]
    if spanne < 2 * math.pi:     # Bogen: genau an den gelesenen Enden
        punkte[0], punkte[-1] = tuple(a), tuple(e)
    return tuple((_gerundet(p), _gerundet(q)) for p, q in zip(punkte, punkte[1:]))


def kanten_strecken(kanten: list[anf.Kante], rahmen: tuple | None = None, achsen=None) -> tuple[Strecke, ...]:
    """Sichtbare Kanten (`anforderungen_setzen.sichtbare_kanten`) als Strecken: Gerade → (a, e); Kreis über
    `kreis_strecken` mit der Achse aus `achsen` (parallel zu `kanten`, None = unbekannt; Kreise in Kantenansicht – z. B.
    Bohrungen im Längsschnitt – werden Strecken statt Phantomkreisen). Punkte (`punkt`) und Kanten der Länge null
    entfallen. `rahmen` (Einzelheit: `IView.GetOutline` in mm): die ganzen Modellkanten werden darauf beschnitten
    (Liang-Barsky), ganz außerhalb entfallen sie."""
    aus: list[Strecke] = []
    for i, k in enumerate(kanten):
        if k.punkt:
            continue
        if not k.kreis:
            if math.dist(k.a, k.e) > 1e-6:
                aus.append((tuple(k.a), tuple(k.e)))
            continue
        m, r = k.kreis
        aus += kreis_strecken(m, r, k.a, k.e, achsen[i] if achsen is not None else None)
    if rahmen is not None:
        aus = [b for s in aus if (b := _beschneide(s, rahmen)) is not None]
    return tuple(aus)


def _auf_zug(p: Punkt, zug: tuple[Punkt, ...]) -> float:
    return min(abstand(p, (zug[i], zug[i + 1])) for i in range(len(zug) - 1))


def schnittlinien_aus_info(info, position_mm: Punkt, massstab: float, buchstaben=()) -> list[
        tuple[str | None, tuple[Punkt, ...] | None, tuple[Punkt, ...]]]:
    """`IView.GetSectionLineInfo2` der Elternansicht zerlegen: [Anzahl, je Linie: Ebene, nSeg, nSeg × (Typ, Start[3],
    Ende[3]), Pfeil1 Start[3], Ende[3], Breite, Höhe, Stil, Pfeil2 dito, Text1[3], Text2[3], Texthöhe] (m). Segmente
    sind relativ zur Ansichtsposition, Pfeile absolut. Ob die Segmente mit dem Ansichtsmaßstab skaliert sind, sagt der
    Spike nicht: Faktor 1 und `massstab` werden versucht; es gilt ein Faktor, bei dem beide Pfeilenden (Ende des
    Pfeils) ≤ `TOL_MM` auf der Polylinie liegen, unter mehreren der, bei dem die Pfeile den Linienenden am nächsten sind
    (SpannplatteZ 1:2: beide Lesarten enthalten die Pfeile, nur mit dem Maßstab sitzen sie 2 mm vor den Enden).
    Keiner passt: Polylinie None. Zurück je Linie (Buchstabe aus `buchstaben` oder None, Polylinie, Pfeilenden)."""
    w = [float(x) for x in info]
    aus, i = [], 1
    for nr in range(int(w[0])):
        n_seg = int(w[i + 1])
        i += 2
        segmente = []
        for _ in range(n_seg):
            segmente.append(((w[i + 1], w[i + 2]), (w[i + 4], w[i + 5])))
            i += 7
        pfeilenden = (_p(w[i + 3], w[i + 4]), _p(w[i + 12], w[i + 13]))
        i += 18 + 7
        lesarten = []
        for f in dict.fromkeys((1.0, float(massstab))):
            zug: list[Punkt] = []
            for a, e in segmente:
                pa = (round(position_mm[0] + f * a[0] * 1000, 3), round(position_mm[1] + f * a[1] * 1000, 3))
                pe = (round(position_mm[0] + f * e[0] * 1000, 3), round(position_mm[1] + f * e[1] * 1000, 3))
                if not zug or math.dist(zug[-1], pa) > TOL_MM:
                    zug.append(pa)
                zug.append(pe)
            if len(zug) >= 2 and all(_auf_zug(q, tuple(zug)) <= TOL_MM for q in pfeilenden):
                naehe = sum(min(math.dist(q, zug[0]), math.dist(q, zug[-1])) for q in pfeilenden)
                lesarten.append((naehe, tuple(zug)))
        linie = min(lesarten)[1] if lesarten else None
        aus.append((str(buchstaben[nr]) if nr < len(buchstaben) else None, linie, pfeilenden))
    return aus


def ist_beschriftung(texte: list[str], beschriftung: str) -> bool:
    """Ist das die Notiz der Ansichtsbeschriftung? Ihr Text, an einer Textgrenze abgeschnitten (Leerraum
    normalisiert), endet mit der Beschriftung als ganzes Wort: „SCHNITT “ + „A-A“, auch „EINZELHEIT “ + „Z“ vor der
    Zeile „MAßSTAB 1 : 1“ (Spike SpannplatteZ)."""
    for k in range(1, len(texte) + 1):
        s = " ".join("".join(texte[:k]).split())
        if s == beschriftung or s.endswith(" " + beschriftung):
            return True
    return False


# --- COM ------------------------------------------------------------------------------------------------------------

def _melde(meldungen: list[str], text: str) -> None:
    if text not in meldungen:
        meldungen.append(text)


def _features(ann) -> tuple[str, ...]:
    """Feature-Namen der Flächen an den angehängten Kanten einer Anmerkung (roh, sortiert); () ohne Kante."""
    namen = set()
    try:
        typen = list(_ruf(ann, "GetAttachedEntityTypes") or ())
        objekte = list(_ruf(ann, "GetAttachedEntities3") or ())
    except Exception:  # noqa: BLE001 – COM: Anmerkung ohne angehängte Entität
        return ()
    for typ, obj in zip(typen, objekte):
        if typ != KANTE or obj is None:
            continue
        try:
            namen |= {_ruf(_ruf(fl, "GetFeature"), "Name") for fl in list(_ruf(obj, "GetTwoAdjacentFaces2") or ())
                      if fl is not None}
        except Exception:  # noqa: BLE001 – COM: Kante ohne Flächen
            continue
    return tuple(sorted(namen))


def _mittellinien(view) -> list[tuple]:
    """Konstruktionslinien der Ansichtsskizze (`zeichnen._mittellinien`: `CreateCenterLine`) in Blatt-mm: Skizze im
    Modellmaßstab relativ zum Ansichtsursprung (Umkehrung von `zeichnen._in_ansicht`)."""
    skizze = _ruf(view, "GetSketch")
    if skizze is None:
        return []
    px, py = list(_ruf(view, "Position"))[:2]
    s = _ruf(view, "ScaleDecimal")
    aus = []
    for sg in list(_ruf(skizze, "GetSketchSegments") or ()):
        try:
            if _ruf(sg, "GetType") != SKIZZE_LINIE or not _ruf(sg, "ConstructionGeometry"):
                continue
            a, e = _ruf(sg, "GetStartPoint2"), _ruf(sg, "GetEndPoint2")
            aus.append((((px + s * a.X) * 1000, (py + s * a.Y) * 1000), ((px + s * e.X) * 1000, (py + s * e.Y) * 1000)))
        except Exception:  # noqa: BLE001 – COM: Segment ohne Punkte
            continue
    return aus


MITTELPUNKTKREUZ = 13   # swAnnotationType_e.swCenterMarkSym


def _kreuze(view) -> list[tuple[float, float]]:
    """Mittelpunktkreuze der Ansicht in Blatt-mm (`IView.GetAnnotations`, `IAnnotation.GetType` = swCenterMarkSym,
    `IAnnotation.GetPosition` in Blatt-m; `IView.GetCenterMarks` kennt nur Kreuze aus Features)."""
    aus = []
    for ann in list(_ruf(view, "GetAnnotations") or ()):
        try:
            if _ruf(ann, "GetType") == MITTELPUNKTKREUZ:
                x, y = list(_ruf(ann, "GetPosition"))[:2]
                aus.append((x * 1000, y * 1000))
        except Exception:  # noqa: BLE001 – COM: Anmerkung ohne Lage
            continue
    return aus


def _beschriftung(view, typ: int) -> str | None:
    """Schnitt: „C-C“ (`IView.GetSection` → `IDrSection.GetLabel`); Einzelheit: der Buchstabe (`IView.GetDetail` →
    `IDetailCircle.GetLabel`); sonst None. Unlesbar: None (Z-ANS-2 meldet den Schnitt ohne Bezeichnung)."""
    try:
        if typ == SCHNITT:
            b = str(_ruf(_ruf(view, "GetSection"), "GetLabel") or "").strip()
            return f"{b}-{b}" if b else None
        if typ == EINZELHEIT:
            return str(_ruf(_ruf(view, "GetDetail"), "GetLabel") or "").strip() or None
    except Exception:  # noqa: BLE001 – COM
        return None
    return None


def _anzeige_text(dd) -> str:
    daten = _ruf(dd, "GetDisplayData")
    return "".join(str(daten.GetTextAtIndex(i)) for i in range(_ruf(daten, "GetTextCount")))


def _anker_der_daten(daten) -> list[Anker]:
    """Texte einer `IDisplayData` als Anker (Text, Ecke unten links mm, Höhe mm, Winkel rad)."""
    return [anker_aus_roh(daten.GetTextAtIndex(i), daten.GetTextPositionAtIndex(i), daten.GetTextHeightAtIndex(i),
                          daten.GetTextAngleAtIndex(i)) for i in range(int(_ruf(daten, "GetTextCount") or 0))]


def _linien_der_daten(daten) -> list[Strecke]:
    return [strecke_aus_linie(daten.GetLineAtIndex3(i)) for i in range(int(_ruf(daten, "GetLineCount") or 0))]


def _mass_geometrie(dd, art: str, mname: str, name: str, pdf_texte, meldungen: list[str]) -> tuple:
    """(zahl, masslinie, pfeile) eines Maßes aus `IDisplayDimension.GetDisplayData` (Festlegungen 1–3). Was nicht
    lesbar ist, bleibt None mit Meldung GEOMETRIE_UNGELESEN, der Rest wird gelesen. Winkelmaße: Maßlinie ist ein Bogen,
    None ohne Meldung (Ruling R4). Ohne PDF-Texte (`pdf_texte` None) bleibt `zahl` None ohne eigene Meldung – die
    Meldung „kein PDF“ steht einmal am Blatt (`_lies`). Pfeile: () ohne Pfeil."""
    wo = f"GEOMETRIE_UNGELESEN: {name} – "
    try:
        daten = _ruf(dd, "GetDisplayData")
    except Exception as e:  # noqa: BLE001 – COM: nur die Geometrie dieses Maßes fehlt
        _melde(meldungen, f"{wo}Maß {mname}: Anzeigedaten nicht lesbar ({type(e).__name__})")
        return None, None, None
    masslinie = pfeile = None
    try:
        linien = _linien_der_daten(daten)
        roh = [pfeil_aus_roh(daten.GetArrowHeadAtIndex2(i)) for i in range(int(_ruf(daten, "GetArrowHeadCount") or 0))]
        pfeile = tuple(spitze for spitze, _ in roh)
        if art != "winkel":
            teile = zerlege_linien(linien, roh)
            if teile is None:
                _melde(meldungen, f"{wo}Maßlinie {mname}: " + ("kein Pfeil" if not roh else
                                                              "keine Linie durch eine Pfeilspitze"))
            else:
                masslinie = teile[0]
    except Exception as e:  # noqa: BLE001 – COM
        masslinie = pfeile = None
        _melde(meldungen, f"{wo}Maßlinie {mname}: Linien oder Pfeile nicht lesbar ({type(e).__name__})")
    zahl = None
    if pdf_texte is not None:
        try:
            zahl = rechteck_aus_pdf(_anker_der_daten(daten), pdf_texte)
            if zahl is None:
                _melde(meldungen, f"{wo}Maßzahl {mname}: kein Text im PDF am Anker")
        except Exception as e:  # noqa: BLE001 – COM
            _melde(meldungen, f"{wo}Maßzahl {mname}: Texte nicht lesbar ({type(e).__name__})")
    return zahl, masslinie, pfeile


def _masse(view, name: str, kanten: list[anf.Kante], mittel: list[tuple], meldungen: list[str],
           pdf_texte=None) -> list[IstMass]:
    aus = []
    massstab = float(_ruf(view, "ScaleDecimal"))
    for dd in _anzeige(view):
        try:
            mname = kurzname(dd)
        except Exception:  # noqa: BLE001 – COM
            mname = "?"
        try:
            typ2 = _ruf(dd, "Type2")
            text_p, text_s = dd.GetText(PRAEFIX) or "", dd.GetText(SUFFIX) or ""
            anzeige = _anzeige_text(dd)
            art = massart(typ2, text_p, anzeige)
            if art is None:
                _melde(meldungen, f"RUECKLESEN_UNVOLLSTAENDIG: {name} – Maß {mname} (Typ {typ2}) nicht prüfbar")
                continue
            wert = anf.wert_mm(dd)
            if wert is None:
                _melde(meldungen, f"RUECKLESEN_UNVOLLSTAENDIG: {name} – Maß {mname} ohne Wert")
                continue
            if art == "winkel":
                wert = math.degrees(wert / 1000)
            tol = _ruf(dd.GetDimension2(0), "Tolerance")
            t = toleranz(int(_ruf(tol, "Type")), float(_ruf(tol, "GetMinValue") or 0.0),
                         float(_ruf(tol, "GetMaxValue") or 0.0), str(_ruf(tol, "GetHoleFitValue") or ""),
                         str(_ruf(tol, "GetShaftFitValue") or ""))
            klammer = bool(_ruf(dd, "ShowParenthesis"))
        except Exception as e:  # noqa: BLE001 – COM: nie still weglassen
            _melde(meldungen, f"RUECKLESEN_UNVOLLSTAENDIG: {name} – Maß {mname} nicht lesbar ({type(e).__name__})")
            continue
        try:
            h = anf.hilfslinien(dd) if typ2 in LINEAR else None
        except Exception:  # noqa: BLE001 – COM: unlesbare Hilfslinien meldet `lage_des_masses`
            h = None
        richtung, punkte, sicht, unlesbar = lage_des_masses(typ2, art, h, kanten, mittel, massstab)
        if unlesbar:
            _melde(meldungen, f"RUECKLESEN_UNVOLLSTAENDIG: {name} – Hilfslinien des Maßes {mname} nicht lesbar")
        linien = tuple((tuple(a), tuple(e)) for a, e in h[1]) if h is not None and len(h[1]) == 2 else None
        zahl, masslinie, pfeile = _mass_geometrie(dd, art, mname, name, pdf_texte, meldungen)
        aus.append(IstMass(mname, name, art, wert, praefix(art, text_p, anzeige), text_s, klammer, t, richtung, punkte,
                           sicht, linien, zahl=zahl, masslinie=masslinie, pfeile=pfeile))
    return aus


def _mit_schraffur(mu, view, masse: list[IstMass], kanten: list[anf.Kante], name: str = "",
                   meldungen: list[str] | None = None) -> list[IstMass]:
    """Schnittansicht: je lineares Maß (Länge der Hilfslinien in der Schraffur, auf der Gegenseite) – Z-LES-1
    `pruefen.hilfslinien_durch_schraffur` (Kamerahalter 05.12.2026). Unlesbare Schraffur: Maße unverändert und je Grund
    `SCHRAFFUR_UNGELESEN: <Ansicht> – <Grund>` (wie `anforderungen_setzen._schraffur`; Plan 2026-12-05 Task 8)."""
    from swki.zeichnung.seiten import schraffur_paar

    meldungen = meldungen if meldungen is not None else []
    try:
        schraffur, gruende = anf.schraffur_strecken(mu, view)
        x0, y0, x1, y1 = (c * 1000 for c in list(_ruf(view, "GetOutline"))[:4])
    except Exception as e:  # noqa: BLE001 – COM
        _melde(meldungen, f"SCHRAFFUR_UNGELESEN: {name} – nicht lesbar ({type(e).__name__})")
        return masse
    for g in gruende:
        _melde(meldungen, f"SCHRAFFUR_UNGELESEN: {name} – {g}")
    if not schraffur or gruende:
        return masse
    strecken = [(k.a, k.e) for k in kanten if not k.kreis and not k.punkt]
    return [replace(m, schraffur=schraffur_paar(m.richtung, m.hilfslinien, (x0, y0, x1, y1), schraffur, strecken))
            if m.hilfslinien and m.richtung in ("h", "v") else m for m in masse]


def koerper(kanten: list[anf.Kante],
            achsen: list[tuple | None] | None = None) -> tuple[float, float, float, float] | None:
    """Rechteck der sichtbaren Kanten einer Ansicht in Blatt-mm, Z-LES-2: Hilfslinie in einer fremden Ansicht. Kreise
    zählen nur in Draufsicht mit ihrem Radius (±r in x und y); ein Kreis in Kantenansicht (Bohrung von der Seite
    gesehen, Abschluss-Review I1) liegt als Strecke vor und bläht das Rechteck nicht quer zur Blickrichtung auf – es zählen
    nur die Enden seiner Strecke (`kreis_strecken`). `achsen`: Kreisachse je Kante wie in `kanten_strecken`
    (`_kreisachsen`); None oder Achse None (Lage unbekannt) heißt Draufsicht, wie dort. Die Einzelheit bekommt kein
    Rechteck: ihre Kanten sind die ganzen Modellkanten, nicht der Ausschnitt."""
    punkte = []
    for i, k in enumerate(kanten):
        achse = achsen[i] if achsen is not None and i < len(achsen) else None
        if k.kreis and not k.punkt and _in_kantenansicht(achse):
            m, r = k.kreis
            punkte += [p for s in kreis_strecken(m, r, k.a, k.e, achse) for p in s]
            continue
        punkte += [k.a, k.e]
        if k.kreis:
            (cx, cy), r = k.kreis
            punkte += [(cx - r, cy - r), (cx + r, cy + r)]
    if not punkte:
        return None
    xs, ys = [p[0] for p in punkte], [p[1] for p in punkte]
    return (round(min(xs), 3), round(min(ys), 3), round(max(xs), 3), round(max(ys), 3))


def lage_des_masses(typ2: int, art: str, h, kanten: list[anf.Kante], mittel: list[tuple],
                    massstab: float) -> tuple[str | None, tuple | None, bool | None, bool]:
    """Richtung, Bezugspunkte (nur Längen, für Z-UEB-1), `verdeckt` und „unlesbar“ eines Maßes. `verdeckt` gibt es für
    jedes lineare Maß (`LINEAR`, auch Ø im Längsschnitt); sind seine Hilfslinien unlesbar (`h` None), ist es None und
    unlesbar wahr – der Aufrufer meldet es (Review 4b, M3: sonst bliebe ein lineares Ø-Maß still ungeprüft). Ø-, R- und
    Winkelmaße haben keine Hilfslinien zweier Kanten: None, nicht unlesbar."""
    if typ2 not in LINEAR:
        return None, None, None, False
    if h is None or len(h[2]) != 2:
        return None, None, None, True
    sicht = verdeckt(h[2], h[0], h[1], kanten, mittel, massstab)
    if art == "laenge":
        return h[0], (tuple(h[2][0]), tuple(h[2][1])), sicht, False
    return None, None, sicht, False


def _lage(ann) -> tuple[float, float] | None:
    """`IAnnotation.GetPosition` in Blatt-mm (Notiz: linke obere Ecke des Textkastens); None, wenn nicht lesbar – die
    Prüfung der Sammelangaben nennt die Lage dann „nicht geprüft“ (Gesamtreview c)."""
    try:
        p = list(_ruf(ann, "GetPosition") or ())
    except Exception:  # noqa: BLE001 – COM
        return None
    return (round(p[0] * 1000, 3), round(p[1] * 1000, 3)) if len(p) >= 2 else None


VORLAGE = 2   # swAnnotationOwner_e.swAnnotationOwner_DrawingTemplate (Blattformat)


def rahmenbeschriftung(besitzer: int | None, lage: tuple[float, float] | None, format_: str) -> bool:
    """Ist die Notiz Beschriftung des Blattrahmens (Zonen A–F, 1–8 im Rand; Messlauf Z-LES-2, Task 11)? Sie gehört zum
    Blattformat (`IAnnotation.OwnerType` = `VORLAGE`) und steht im Rahmenband, dem Blatt ohne Zeichenfeld
    (`blatt.zeichenfeld`). Notizen der Vorlage im Zeichenfeld (Schriftfeld) und Notizen des Blatts im Rand bleiben
    Angaben, ebenso alles mit unlesbarem Besitzer oder unlesbarer Lage und bei unbekanntem Format."""
    if besitzer != VORLAGE or lage is None or format_ not in FORMATE:
        return False
    b, h = FORMATE[format_]
    x0, y0, x1, y1 = zeichenfeld(format_)
    x, y = lage
    return 0 <= x <= b and 0 <= y <= h and not (x0 <= x <= x1 and y0 <= y <= y1)


def _besitzer(ann) -> int | None:
    """`IAnnotation.OwnerType` (swAnnotationOwner_e); None, wenn nicht lesbar – die Notiz bleibt dann eine Angabe."""
    try:
        return int(_ruf(ann, "OwnerType"))
    except Exception:  # noqa: BLE001 – COM
        return None


def _notiz(n, name: str, format_: str | None = None) -> IstAngabe | None:
    """Notiz als Angabe `hinweis`; leer oder (mit `format_`, nur auf dem Blatt) Beschriftung des Blattrahmens
    (`rahmenbeschriftung`): None. Die Rahmenbeschriftung ist Blattformat wie Rand und Schriftfeld, keine Angabe der
    Zeichnung – live ungeprüft (Lauf B)."""
    text = str(_ruf(n, "GetText") or "")
    if not text.strip():
        return None
    ann = _ruf(n, "GetAnnotation")
    lage = _lage(ann)
    if format_ is not None and rahmenbeschriftung(_besitzer(ann), lage, format_):
        return None
    return IstAngabe("hinweis", name, text, None, None, (), None, None, _features(ann), lage)


def _rahmen(g, name: str) -> IstAngabe:
    werte = [str(w or "") for w in list(g.GetFrameValues(1) or ())] + ["", "", "", "", ""]
    symbol = (list(g.GetFrameSymbols2(1) or ()) or [""])[0] or None
    bezug = tuple(w.strip() for w in werte[2:5] if w.strip())
    return IstAngabe("form_lage", name, f"{symbol or ''} {werte[0]}".strip(), symbol, werte[0], bezug, None,
                     anzahl(g.GetText(RAHMEN_OBEN)), _features(_ruf(g, "GetAnnotation")))


def _bezugsdreieck(d, name: str) -> IstAngabe:
    label = str(_ruf(d, "GetLabel") or "")
    return IstAngabe("bezug", name, label, None, None, (label,) if label else (), None, None,
                     _features(_ruf(d, "GetAnnotation")))


def _rauheitssymbol(s, name: str) -> IstAngabe:
    """Rauheit mit Features der angehängten Kante und Lage (Spitze; Rauheitsfeld, Nutzer 28.11.2026)."""
    ann = _ruf(s, "GetAnnotation")
    return IstAngabe("rauheit", name, rauheitstext(s.GetText(SF_FELD_A), s.GetText(SF_FELD_C)), None, None, (),
                     None, None, _features(ann), _lage(ann))


def _angabe_geometrie(ann, a: IstAngabe, name: str, pdf_texte, meldungen: list[str]) -> IstAngabe:
    """Hinweislinien (Festlegung 5: `IAnnotation.GetLeaderCount`, `GetLeaderPointsAtIndex`; keine → ()) und Kasten
    (Festlegung 6: Texte aus `IAnnotation.GetDisplayData` über das PDF, dazu die Linien ohne die Hinweislinien) einer
    Angabe. Unlesbares bleibt None mit Meldung GEOMETRIE_UNGELESEN; ohne lesbare Hinweislinien auch der Kasten (die
    Hinweislinie wäre nicht von Rahmen und Symbol zu trennen). Ohne PDF-Texte ist der Kasten None ohne eigene Meldung."""
    wo = f"GEOMETRIE_UNGELESEN: {name} – "
    was = f"„{(a.text.strip().splitlines() or [''])[0]}“"
    try:
        hl = tuple(polylinie_aus_feld(ann.GetLeaderPointsAtIndex(i)) for i in range(int(_ruf(ann, "GetLeaderCount") or 0)))
    except Exception as e:  # noqa: BLE001 – COM: nur dieses Datum fehlt
        _melde(meldungen, f"{wo}Hinweislinien {was}: nicht lesbar ({type(e).__name__})")
        return replace(a, hinweislinien=None, rechteck=None)
    kasten = None
    if pdf_texte is not None:
        try:
            daten = _ruf(ann, "GetDisplayData")
            anker = _anker_der_daten(daten)
            text = rechteck_aus_pdf(anker, pdf_texte)
            if text is None and any(t.strip() for t, *_ in anker):
                _melde(meldungen, f"{wo}Kasten {was}: kein Text im PDF am Anker")
            else:
                kasten = kasten_der_angabe(text, _linien_der_daten(daten), hl)
                if kasten is None:
                    _melde(meldungen, f"{wo}Kasten {was}: weder Text noch Linien angezeigt")
        except Exception as e:  # noqa: BLE001 – COM
            kasten = None
            _melde(meldungen, f"{wo}Kasten {was}: nicht lesbar ({type(e).__name__})")
    return replace(a, hinweislinien=hl, rechteck=kasten)


# (Wort für Meldungen, erstes, nächstes, Leser) je verketteter Anmerkungsart der Ansicht
_KETTEN = (("Toleranzrahmen", "GetFirstGTOL", "GetNextGTOL", _rahmen),
           ("Bezugsdreieck", "GetFirstDatumTag", "GetNext", _bezugsdreieck),
           ("Rauheitssymbol", "GetFirstSFSymbol", "GetNext", _rauheitssymbol))
_ANFORDERUNG = ("rauheit", "form_lage", "bezug")   # Anforderungen hängen an einer Kante (Merkmal über ihre Flächen)


def _angaben(view, name: str, meldungen: list[str], blatt: bool = False, pdf_texte=None,
             format_: str | None = None) -> list[IstAngabe]:
    """Notizen, Toleranzrahmen, Bezugsdreiecke, Rauheitssymbole der Ansicht (auch des Blatts: Sammelangaben). Auf dem
    Blatt (`blatt`) mit bekanntem `format_` bleibt die Beschriftung des Blattrahmens weg (`rahmenbeschriftung`).
    Nie still (Review 4b): eine Anforderung ohne angehängte Kante – Ausnahme beim Lesen, Fläche, Ecke oder Silhouette
    statt Kante – meldet RUECKLESEN_UNVOLLSTAENDIG (ohne Kante kein Merkmal, I2); ein Hinweis ohne Anhängung
    (Sammelangabe) bleibt still, ebenso ein Rauheitssymbol ohne Anhängung auf dem Blatt (`blatt`; Rauheitsfeld, Nutzer
    28.11.2026: ob es im Feld steht, entscheidet `pruefen.sammelrauheit_symbole`, sonst ist es ein Mangel Z-TOL-4).
    Ein COM-Fehler an einer Anmerkung ist eine Meldung, die übrigen werden gelesen (M4). Geometrie je Angabe über ihre
    Annotation (`_angabe_geometrie`; `pdf_texte` für den Kasten)."""
    aus = []

    def eins(lies, x, wort: str) -> None:
        try:
            a = lies(x, name)
        except Exception as e:  # noqa: BLE001 – COM: nie still weglassen
            _melde(meldungen, f"RUECKLESEN_UNVOLLSTAENDIG: {name} – {wort} nicht lesbar ({type(e).__name__})")
            return
        if a is None:
            return
        if a.art in _ANFORDERUNG and not a.features and not (blatt and a.art == "rauheit"):
            _melde(meldungen, f"RUECKLESEN_UNVOLLSTAENDIG: {name} – {a.art} „{a.text}“ ohne angehängte Kante")
        try:
            ann = _ruf(x, "GetAnnotation")
        except Exception as e:  # noqa: BLE001 – COM: die Angabe bleibt, ihre Geometrie fehlt
            _melde(meldungen, f"GEOMETRIE_UNGELESEN: {name} – Hinweislinien „{a.text.strip()}“: Annotation nicht "
                              f"lesbar ({type(e).__name__})")
            aus.append(a)
            return
        aus.append(_angabe_geometrie(ann, a, name, pdf_texte, meldungen))

    try:
        notizen = list(_ruf(view, "GetNotes") or ())
    except Exception as e:  # noqa: BLE001 – COM
        _melde(meldungen, f"RUECKLESEN_UNVOLLSTAENDIG: {name} – Notizen nicht lesbar ({type(e).__name__})")
        notizen = []
    rahmen_format = format_ if blatt else None
    for n in notizen:
        eins(lambda x, nm: _notiz(x, nm, rahmen_format), n, "Notiz")
    for wort, erstes, naechstes, lies in _KETTEN:
        try:
            x = _ruf(view, erstes)
        except Exception as e:  # noqa: BLE001 – COM
            _melde(meldungen, f"RUECKLESEN_UNVOLLSTAENDIG: {name} – {wort} nicht lesbar ({type(e).__name__})")
            continue
        while x is not None:
            eins(lies, x, wort)
            try:
                x = _ruf(x, naechstes)
            except Exception as e:  # noqa: BLE001 – COM: die Kette bricht ab, gemeldet
                _melde(meldungen, f"RUECKLESEN_UNVOLLSTAENDIG: {name} – {wort} nicht lesbar ({type(e).__name__})")
                break
    return aus


NOTIZ = 6   # swAnnotationType_e.swNote


def _kreisachsen(mu, view, kanten: list[anf.Kante], name: str, meldungen: list[str]) -> list[tuple | None] | None:
    """Achse je Kreiskante in Ansichtskoordinaten (parallel zu `kanten`, Geraden None): `IEdge.GetCurve` →
    `ICurve.CircleParams` (Achse = Index 3–5) → `IMathUtility.CreateVector` → `IMathVector.MultiplyTransform`
    (`IView.ModelToViewTransform`, nur Drehung und Maßstab) → `ArrayData`. Ist die Lage eines Kreises unlesbar: None
    für die ganze Ansicht (ein Phantomkreis wäre schlimmer als keine Kanten; Review I1, Spec §5.4) und einmal je Ansicht
    `GEOMETRIE_UNGELESEN: <Ansicht> – Kanten: Kreislage unbekannt`."""
    aus: list[tuple | None] = [None] * len(kanten)
    kreise = [i for i, k in enumerate(kanten) if k.kreis and not k.punkt]
    if not kreise:
        return aus
    try:
        t = _ruf(view, "ModelToViewTransform")
        for i in kreise:
            achse = list(_ruf(_ruf(kanten[i].obj, "GetCurve"), "CircleParams"))[3:6]
            v = mu.CreateVector(r8_array(achse)).MultiplyTransform(t)
            aus[i] = tuple(float(x) for x in list(_ruf(v, "ArrayData"))[:3])
            if len(aus[i]) != 3:
                raise ValueError("Achse unvollständig")
    except Exception:  # noqa: BLE001 – COM: Kanten der Ansicht nicht gelesen
        _melde(meldungen, f"GEOMETRIE_UNGELESEN: {name} – Kanten: Kreislage unbekannt")
        return None
    return aus


_LESEN = object()   # `_kanten_der_ansicht`: Kreisachsen selbst lesen


def _kanten_der_ansicht(view, name: str, typ: int, kanten: list[anf.Kante], meldungen: list[str], mu=None,
                        achsen=_LESEN):
    """Kanten als Strecken (`kanten_strecken`, Kreislage aus `_kreisachsen`); Einzelheit auf ihren Rahmen
    (`IView.GetOutline`) beschnitten. Rahmen oder Lage eines Kreises unlesbar: None mit Meldung."""
    rahmen = None
    if typ == EINZELHEIT:
        try:
            rahmen = tuple(c * 1000 for c in list(_ruf(view, "GetOutline"))[:4])
            if len(rahmen) != 4:
                raise ValueError("Rahmen unvollständig")
        except Exception as e:  # noqa: BLE001 – COM
            _melde(meldungen, f"GEOMETRIE_UNGELESEN: {name} – Kanten: Rahmen der Einzelheit nicht lesbar "
                              f"({type(e).__name__})")
            return None
    if achsen is _LESEN:
        achsen = _kreisachsen(mu, view, kanten, name, meldungen)
    return None if achsen is None else kanten_strecken(kanten, rahmen, achsen)


def _schnittlinien(view, name: str, meldungen: list[str]) -> dict[str, tuple | None]:
    """Schnittlinien an einer Nicht-Schnittansicht (`IView.GetSectionLineCount2`, `GetSectionLineInfo2`,
    `GetSectionLineStrings`, Position und `ScaleDecimal`) je Buchstabe: Polylinie in Blatt-mm oder None (Pfeile in
    keiner Lesart auf der Linie, gemeldet). Unlesbar: {} mit Meldung."""
    try:
        if not view.GetSectionLineCount2(byref_long()):
            return {}
        info = list(_ruf(view, "GetSectionLineInfo2") or ())
        buchstaben = [str(b).strip() for b in list(_ruf(view, "GetSectionLineStrings") or ())]
        x, y = list(_ruf(view, "Position"))[:2]
        linien = schnittlinien_aus_info(info, (x * 1000, y * 1000), float(_ruf(view, "ScaleDecimal")), buchstaben)
    except Exception as e:  # noqa: BLE001 – COM
        _melde(meldungen, f"GEOMETRIE_UNGELESEN: {name} – Schnittlinie: nicht lesbar ({type(e).__name__})")
        return {}
    aus = {}
    for b, zug, _ in linien:
        if zug is None:
            _melde(meldungen, f"GEOMETRIE_UNGELESEN: {name} – Schnittlinie {b or '?'}: Pfeile in keiner Lesart auf "
                              "der Linie")
        if b:
            aus[b] = zug
    return aus


def _schnittlinien_zuordnen(ansichten: list[IstAnsicht], schnitte: dict[str, tuple | None],
                            meldungen: list[str]) -> list[IstAnsicht]:
    """Schnittlinie an die Schnittansicht mit `beschriftung == f"{b}-{b}"` (nach allen Ansichten: die Elternansicht
    kann nach dem Schnitt kommen). Nicht gefunden: None mit Meldung; unlesbar an der Elternansicht: dort gemeldet."""
    aus = []
    for a in ansichten:
        if a.art == "schnitt":
            b = next((b for b in schnitte if a.beschriftung == f"{b}-{b}"), None)
            if b is None:
                _melde(meldungen, f"GEOMETRIE_UNGELESEN: {a.name} – Schnittlinie {a.beschriftung or 'ohne Bezeichnung'}"
                                  ": in keiner Ansicht gelesen")
            else:
                a = replace(a, schnittlinie=schnitte[b])
        aus.append(a)
    return aus


def _beschriftung_lage(view, beschriftung: str | None, pdf_texte, name: str = "",
                       meldungen: list[str] | None = None):
    """Kasten der Ansichtsbeschriftung (Festlegung 9): die Notiz der Ansicht (`IView.GetAnnotations`, Typ Notiz), deren
    Texte an einer Textgrenze mit der Beschriftung enden (`ist_beschriftung`), Rechteck über das PDF. Nicht gefunden
    oder ohne PDF: None (`pruefen._beschriftungen` sucht dann im PDF, `_datenluecken` nennt den Rest); war dabei eine
    Anmerkung nicht lesbar, einmal je Ansicht `GEOMETRIE_UNGELESEN: <Ansicht> – Lage der Beschriftung: Anmerkungen
    nicht lesbar` (Review M3)."""
    if not beschriftung or pdf_texte is None:
        return None
    meldungen = meldungen if meldungen is not None else []
    grund = f"GEOMETRIE_UNGELESEN: {name} – Lage der Beschriftung: Anmerkungen nicht lesbar"
    try:
        annotationen = list(_ruf(view, "GetAnnotations") or ())
    except Exception:  # noqa: BLE001 – COM
        _melde(meldungen, grund)
        return None
    fehler = False
    for ann in annotationen:
        try:
            if _ruf(ann, "GetType") != NOTIZ:
                continue
            anker = _anker_der_daten(_ruf(ann, "GetDisplayData"))
        except Exception:  # noqa: BLE001 – COM: andere Notiz versuchen
            fehler = True
            continue
        if ist_beschriftung([t for t, *_ in anker], beschriftung):
            return rechteck_aus_pdf(anker, pdf_texte)
    if fehler:
        _melde(meldungen, grund)
    return None


def _pdf_texte(pdf: Path | None) -> tuple[list | None, str | None]:
    """Textzeilen des PDFs (`lesbarkeit.texte`), einmal je Zeichnung; sonst (None, Grund)."""
    if pdf is None:
        return None, "kein PDF"
    pdf = Path(pdf)
    if not pdf.exists():
        return None, f"PDF fehlt ({pdf.name})"
    try:
        return texte(pdf), None
    except ImportError:
        return None, "pymupdf fehlt (Extra pdf)"
    except Exception as e:  # noqa: BLE001 – Datei: die Geometrie der Texte fehlt, der Rest wird gelesen
        return None, f"PDF nicht lesbar ({type(e).__name__})"


def _lies(app, drw, rollen: dict[str, str], pdf_texte=None, texte_grund: str | None = None) -> Ist:
    mu = mathutil(app)
    meldungen: list[str] = []
    if texte_grund:
        _melde(meldungen, f"GEOMETRIE_UNGELESEN: Blatt – Texte: {texte_grund}")
    blatt = _ruf(drw, "GetCurrentSheet")
    eig = list(_ruf(blatt, "GetProperties2"))
    format_ = format_name(eig[5] * 1000, eig[6] * 1000)
    massstab = massstab_text(eig[2], eig[3])
    namen = [str(n) for n in list(_ruf(drw, "GetSheetNames") or ())]
    aktuell = str(_ruf(blatt, "GetName"))
    if len(namen) > 1:   # `GetFirstView` liefert nur die Ansichten des aktuellen Blatts (Review 4b, M4)
        _melde(meldungen, f"RUECKLESEN_UNVOLLSTAENDIG: {aktuell} – Zeichnung hat {len(namen)} Blätter, gelesen nur "
                          "das aktuelle")
    # Eigenschaften nur aus der Zeichnung (Get6). „Blatt“ setzt der Rückleser nicht selbst (Review 4b, M5): den
    # Blattzähler füllt SolidWorks; fehlt die Eigenschaft, prüft `pruefe_schriftfeld` das Feld nicht
    eigenschaften = {k: str(v) for k, v in lies_eigenschaften(drw).items()}
    rolle_von = {name: rolle for rolle, name in rollen.items()}
    ansichten, masse, angaben, schnitte = [], [], [], {}
    v = _ruf(drw, "GetFirstView")
    while v is not None:
        name, typ = str(_ruf(v, "GetName2")), int(_ruf(v, "Type"))
        angaben += _angaben(v, name, meldungen, blatt=typ == BLATT, pdf_texte=pdf_texte, format_=format_)
        if typ != BLATT:
            zaehler, nenner = list(_ruf(v, "ScaleRatio"))[:2]
            art = {SCHNITT: "schnitt", EINZELHEIT: "einzelheit"}.get(typ, "ansicht")
            kanten = anf.sichtbare_kanten(mu, v)
            beschriftung = _beschriftung(v, typ)
            achsen = _kreisachsen(mu, v, kanten, name, meldungen)   # einmal: Körperrechteck und Kanten
            if typ != SCHNITT:
                schnitte.update(_schnittlinien(v, name, meldungen))
            ansichten.append(IstAnsicht(name, rolle_von.get(name), art, massstab_text(zaehler, nenner), beschriftung,
                                        None if typ == EINZELHEIT else koerper(kanten, achsen),
                                        kanten=_kanten_der_ansicht(v, name, typ, kanten, meldungen, mu, achsen),
                                        beschriftung_lage=_beschriftung_lage(v, beschriftung, pdf_texte, name,
                                                                              meldungen)))
            neu = _masse(v, name, kanten, _mittellinien(v) + kreuz_linien(_kreuze(v)), meldungen, pdf_texte)
            masse += _mit_schraffur(mu, v, neu, kanten, name, meldungen) if typ == SCHNITT else neu
        v = _ruf(v, "GetNextView")
    ansichten = _schnittlinien_zuordnen(ansichten, schnitte, meldungen)
    for rolle, name in rollen.items():
        if not any(a.name == name for a in ansichten):
            _melde(meldungen, f"RUECKLESEN_UNVOLLSTAENDIG: Ansicht {rolle} ({name}) aus der Übergabe nicht in der Zeichnung")
    return Ist(format_, massstab, tuple(ansichten), tuple(masse), tuple(angaben), eigenschaften, "", tuple(meldungen))


def _pfad(p) -> str:
    """Vergleichsform eines Dokumentpfads: absolut, Groß-/Kleinschreibung und Trenner wie Windows (`normcase`); ein
    ungespeichertes Dokument (leerer Pfad) bleibt leer."""
    p = str(p or "")
    return os.path.normcase(os.path.abspath(p)) if p else ""


def _offen(app) -> list[tuple[str, str, object]]:
    """Offene Dokumente als (Vergleichspfad, Pfad, Dokument)."""
    aus = []
    for d in list(app.GetDocuments or ()):
        roh = str(d.GetPathName or "")
        aus.append((_pfad(roh), roh, d))
    return aus


def _oeffne(app, slddrw: Path, vorher: set[str], eigene: list) -> object:
    """`OpenDoc6` schreibgeschützt; `eigene` bekommt, was dieses Öffnen neu geladen hat (Zeichnung und Teil) – auch wenn
    das Öffnen scheitert, damit `_schliesse` es wieder schließt."""
    fehler, warnungen = byref_long(), byref_long()
    try:
        drw = app.OpenDoc6(str(slddrw), DOC_ZEICHNUNG, OEFFNEN_LESEN, "", fehler, warnungen)
    except Exception as e:  # noqa: BLE001 – COM
        raise ZeichnungFehler("ZEICHNUNG_NICHT_GEOEFFNET",
                              f"{slddrw.name} ließ sich nicht öffnen ({type(e).__name__}: {e})") from e
    finally:
        eigene += [(p, roh, d) for p, roh, d in _offen(app) if p and p not in vorher]
    if drw is None:
        raise ZeichnungFehler("ZEICHNUNG_NICHT_GEOEFFNET", f"{slddrw.name} ließ sich nicht öffnen (Fehler {fehler.value})")
    return drw


def _schliesse(app, eigene: list, vorher: set[str]) -> list[str]:
    """Schließt die selbst geladenen Dokumente ohne Speichern, die Zeichnung zuerst (das Teil schließt SolidWorks oft
    mit ihr). Danach wird nachgesehen, nie still: was davon noch offen ist, und was erst während des Lesens dazukam
    (etwa ein Teil, das SolidWorks spät nachlädt, oder ein Dokument eines anderen) – das bleibt offen, weil es nicht
    sicher selbst geladen ist, und kommt als Meldung zurück."""
    fehler = {}
    for p, roh, d in sorted(eigene, key=lambda x: not x[0].endswith(".slddrw")):
        try:
            sw.schliesse(app, d)
        except Exception as e:  # noqa: BLE001 – COM: geprüft wird unten, ob es noch offen ist
            fehler[p] = type(e).__name__
    try:
        offen = _offen(app)
    except Exception as e:  # noqa: BLE001 – COM
        return [f"RUECKLESEN_NICHT_GESCHLOSSEN: offene Dokumente nicht lesbar ({type(e).__name__})"]
    pfade, selbst = {p for p, _, _ in offen}, {p for p, _, _ in eigene}
    aus = [f"RUECKLESEN_NICHT_GESCHLOSSEN: {Path(roh).name} blieb in SolidWorks offen"
           + (f" ({fehler[p]})" if p in fehler else "") for p, roh, _ in eigene if p in pfade]
    aus += [f"RUECKLESEN_NICHT_GESCHLOSSEN: {Path(roh).name} kam während des Lesens dazu – offen gelassen (nicht "
            "sicher selbst geladen)" for p, roh, _ in offen if p and p not in vorher and p not in selbst]
    return aus


def lies_zeichnung(slddrw: Path, rollen: dict[str, str], app=None, pdf: Path | None = None) -> Ist:
    """Zeichnung schreibgeschützt öffnen, als Ist lesen, ohne Speichern schließen. `rollen`: Rolle → Ansichtsname aus
    der Übergabe (`zeichnung.json`, `ansichten`). Ist die Zeichnung schon offen (beim Nutzer), bricht der Rückleser ab,
    statt sie anzufassen. Geschlossen wird nur, was `OpenDoc6` neu geladen hat (Review 4b, M4: kein Dokument, das
    während des Lesens jemand anderes geöffnet hat), auch wenn Öffnen oder Lesen scheitert; was offen bleibt, meldet
    RUECKLESEN_NICHT_GESCHLOSSEN. Ein COM-Fehler beim Lesen wird `ZeichnungFehler` RUECKLESEN_FEHLER. Pfade werden
    nach `_pfad` verglichen. `sha256_slddrw` setzt der Aufrufer. `pdf` (Ruling R5): das PDF der Zeichnung, aus dem
    die Breite der Texte kommt (`rechteck_aus_pdf`); einmal gelesen, ohne PDF bleiben Maßzahl, Kasten der Angaben und
    Lage der Beschriftung None (eine Meldung GEOMETRIE_UNGELESEN am Blatt)."""
    pdf_texte, texte_grund = _pdf_texte(pdf)
    app = app or verbinde(lade_rechner().sw_jahr)
    vorher = {p for p, _, _ in _offen(app)}
    if _pfad(slddrw) in vorher:
        raise ZeichnungFehler("ZEICHNUNG_SCHON_OFFEN", f"{slddrw.name} ist in SolidWorks offen – bitte schließen")
    eigene: list = []
    try:
        drw = _oeffne(app, slddrw, vorher, eigene)
        try:
            ist = _lies(app, drw, rollen, pdf_texte, texte_grund)
        except ZeichnungFehler:
            raise
        except Exception as e:  # noqa: BLE001 – COM: nie roh nach oben
            raise ZeichnungFehler("RUECKLESEN_FEHLER",
                                  f"{slddrw.name}: Rücklesen abgebrochen ({type(e).__name__}: {e})") from e
    finally:
        geblieben = _schliesse(app, eigene, vorher)
    return replace(ist, meldungen=ist.meldungen + tuple(geblieben)) if geblieben else ist
