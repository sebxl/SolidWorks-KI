"""Spike Task 8 (Zeichnungsprüfung schärfen, Spec §5.4, 05.12.2026): Geometrie der Maße, Angaben, Kanten, Schnittlinie
und Ansichtsbeschriftung aus einer eigenen Testzeichnung lesen und mit dem PDF vergleichen. Wegwerf.

Aufruf: .venv\\Scripts\\python.exe spikes\\zps_rueckleser_geometrie.py <zeichnung.SLDDRW> <zeichnung.pdf> <aus.json>
Öffnet die Zeichnung schreibgeschützt (Wege des Rücklesers: `_oeffne`/`_schliesse`, schließt nur Selbstgeladenes).

API (swki api methode, SW 2025):
- IDisplayDimension.GetDisplayData (0) → IDisplayData; IAnnotation.GetDisplayData (0).
- IDisplayData.GetTextCount (0), GetTextAtIndex (1), GetTextPositionAtIndex (1; [x, y, z] „Versatz vom Ursprung dieser
  Anzeigedaten“), GetTextHeightAtIndex (1; m), GetTextAngleAtIndex (1), GetTextRefPositionAtIndex (1; swTextPosition_e).
- IDisplayData.GetLineCount (0), GetLineAtIndex3 (1; [Farbe, Linientyp, Linienstil, Stärke, Start[3], Ende[3]]).
- IDisplayData.GetArrowHeadCount (0), GetArrowHeadAtIndex2 (1, 2015; [Spitze[3], Richtung[3], Breite, Höhe, Stil,
  Normale[3]]).
- IDisplayData.GetPolyLineCount (0), GetPolylineAtIndex2 (1; [Typ, Datengröße, Farbe, Font, -, -, n, [x, y, z]…]);
  GetArcCount (0).
- IAnnotation.GetType (0), GetPosition (0; Blatt-m), GetLeaderCount (0), GetLeaderPointsAtIndex (1; Feld).
- IView.GetSectionLineCount2 (1, aus: Size; 2003), GetSectionLineInfo2 (0, 2003; [n, Ebene, [nSeg, [Typ, Start[3],
  Ende[3]]…, Pfeil1 …, Text1[3], Text2[3], Texthöhe]…]), GetSectionLines (0, 2000), GetSectionLineStrings (0).
- IView.GetVisibleEntities2 (2, 2014) über `anforderungen_setzen.sichtbare_kanten`; IView.GetAnnotations (0).
Nicht im Index: IDisplayData.GetTextBoxAtIndex, IAnnotation.GetTextExtent, IDrSection.GetLineInf.
"""

import json
import math
import sys
from pathlib import Path

from swki.compiler.sw import mathutil
from swki.konfig import lade_rechner
from swki.verbindung import byref_long, verbinde
from swki.zeichnung import anforderungen_setzen as anf
from swki.zeichnung import rueckleser as rl
from swki.zeichnung.bemassen import _anzeige, _ruf, kurzname
from swki.zeichnung.lesbarkeit import PT_MM, texte


def _l(x):
    try:
        return [float(v) if isinstance(v, (int, float)) else str(v) for v in list(x or ())]
    except TypeError:
        return x


def _sicher(fn, *a):
    try:
        return fn(*a)
    except Exception as e:  # noqa: BLE001 – Spike: Fehler gehören ins Ergebnis
        return {"fehler": f"{type(e).__name__}: {e}"[:200]}


def display_data(dd) -> dict:
    """Alles, was IDisplayData hergibt (Rohwerte, Längen in m)."""
    if dd is None:
        return {"fehler": "kein DisplayData"}
    aus = {"texte": [], "linien": [], "pfeile": [], "polylinien": [], "boegen": None}
    for i in range(int(_sicher(_ruf, dd, "GetTextCount") or 0)):
        aus["texte"].append({
            "text": _sicher(dd.GetTextAtIndex, i),
            "pos": _l(_sicher(dd.GetTextPositionAtIndex, i)),
            "hoehe": _sicher(dd.GetTextHeightAtIndex, i),
            "winkel": _sicher(dd.GetTextAngleAtIndex, i),
            "bezug": _sicher(dd.GetTextRefPositionAtIndex, i),
        })
    for i in range(int(_sicher(_ruf, dd, "GetLineCount") or 0)):
        aus["linien"].append(_l(_sicher(dd.GetLineAtIndex3, i)))
    for i in range(int(_sicher(_ruf, dd, "GetArrowHeadCount") or 0)):
        aus["pfeile"].append(_l(_sicher(dd.GetArrowHeadAtIndex2, i)))
    for i in range(int(_sicher(_ruf, dd, "GetPolyLineCount") or 0)):
        aus["polylinien"].append(_l(_sicher(dd.GetPolylineAtIndex2, i)))
    aus["boegen"] = _sicher(_ruf, dd, "GetArcCount")
    return aus


def annotation(ann) -> dict:
    aus = {"typ": _sicher(_ruf, ann, "GetType"), "pos": _l(_sicher(_ruf, ann, "GetPosition")), "hinweislinien": []}
    n = _sicher(_ruf, ann, "GetLeaderCount")
    aus["anzahl_hinweislinien"] = n
    for i in range(n if isinstance(n, int) else 0):
        aus["hinweislinien"].append(_l(_sicher(ann.GetLeaderPointsAtIndex, i)))
    aus["anzeige"] = display_data(_sicher(_ruf, ann, "GetDisplayData"))
    return aus


def schnittlinien(view) -> dict:
    aus = {}
    groesse = byref_long()
    aus["anzahl"] = _sicher(view.GetSectionLineCount2, groesse)
    aus["groesse"] = _sicher(lambda: groesse.value)
    aus["info2"] = _l(_sicher(_ruf, view, "GetSectionLineInfo2"))
    aus["strings"] = _l(_sicher(_ruf, view, "GetSectionLineStrings"))
    lines = _sicher(_ruf, view, "GetSectionLines")
    aus["objekte"] = len(list(lines)) if isinstance(lines, (list, tuple)) else repr(lines)[:100]
    return aus


def pdf_linien(pdf: Path) -> list:
    import pymupdf

    with pymupdf.open(pdf) as doc:
        page = doc[0]
        h = page.rect.height * PT_MM
        aus = []
        for d in page.get_drawings():
            for it in d["items"]:
                if it[0] == "l":
                    a, e = it[1], it[2]
                    aus.append(((a.x * PT_MM, h - a.y * PT_MM), (e.x * PT_MM, h - e.y * PT_MM), d.get("dashes")))
    return aus


def _naechster_text(texte_pdf, wort: str, p):
    kand = [(t, r) for t, r in texte_pdf if wort and (wort in t or t in wort)]
    if not kand:
        return None
    t, r = min(kand, key=lambda x: math.dist(p, ((x[1][0] + x[1][2]) / 2, (x[1][1] + x[1][3]) / 2)))
    return {"pdf_text": t, "pdf_rechteck": [round(v, 2) for v in r]}


def _naechste_linie(linien, a, e):
    def d(l):
        return min(math.dist(a, l[0]) + math.dist(e, l[1]), math.dist(a, l[1]) + math.dist(e, l[0]))
    if not linien:
        return None
    best = min(linien, key=d)
    return {"pdf": [[round(v, 2) for v in best[0]], [round(v, 2) for v in best[1]]], "summe_abstand_mm": round(d(best), 3),
            "strich": str(best[2])}


def main(slddrw: Path, pdf: Path, aus_pfad: Path) -> None:
    app = verbinde(lade_rechner().sw_jahr)
    vorher = {p for p, _, _ in rl._offen(app)}
    print("offen vorher:", sorted(vorher))
    texte_pdf = texte(pdf)
    linien_pdf = pdf_linien(pdf)
    eigene: list = []
    ergebnis = {"zeichnung": str(slddrw), "ansichten": []}
    try:
        drw = rl._oeffne(app, slddrw, vorher, eigene)
        mu = mathutil(app)
        v = _ruf(drw, "GetFirstView")
        while v is not None:
            name, typ = str(_ruf(v, "GetName2")), int(_ruf(v, "Type"))
            a = {"name": name, "typ": typ, "position": _l(_ruf(v, "Position")), "outline": _l(_ruf(v, "GetOutline")),
                 "massstab": _sicher(_ruf, v, "ScaleDecimal"), "masse": [], "annotationen": [],
                 "schnittlinien": schnittlinien(v)}
            if typ != rl.BLATT:
                kanten = _sicher(anf.sichtbare_kanten, mu, v)
                if isinstance(kanten, list):
                    a["kanten"] = {"anzahl": len(kanten), "kreise": sum(1 for k in kanten if k.kreis),
                                   "beispiele": [[k.a, k.e, k.kreis] for k in kanten[:5]],
                                   "pdf_abgleich": [_naechste_linie(linien_pdf, k.a, k.e) for k in kanten[:8]
                                                    if not k.kreis]}
                else:
                    a["kanten"] = kanten
                for dd in _anzeige(v):
                    m = {"name": _sicher(kurzname, dd), "typ2": _sicher(_ruf, dd, "Type2")}
                    m["anzeige"] = display_data(_sicher(_ruf, dd, "GetDisplayData"))
                    ann = _sicher(_ruf, dd, "GetAnnotation")
                    m["ann"] = annotation(ann) if not isinstance(ann, dict) else ann
                    h = _sicher(anf.hilfslinien, dd)
                    m["hilfslinien"] = h if isinstance(h, dict) else [str(x)[:200] for x in (h or ())]
                    # Abgleich: Text an Position (roh und + Annotationslage) gegen PDF
                    for t in m["anzeige"].get("texte", []):
                        p = t.get("pos")
                        if isinstance(p, list) and len(p) >= 2:
                            p_mm = (p[0] * 1000, p[1] * 1000)
                            t["pos_mm"] = [round(x, 2) for x in p_mm]
                            t["pdf"] = _naechster_text(texte_pdf, str(t.get("text") or "").replace("<MOD-DIAM>", "Ø"),
                                                       p_mm)
                    for li in m["anzeige"].get("linien", []):
                        if isinstance(li, list) and len(li) >= 10:
                            s, e = (li[4] * 1000, li[5] * 1000), (li[7] * 1000, li[8] * 1000)
                            li.append({"mm": [[round(x, 2) for x in s], [round(x, 2) for x in e]],
                                       "pdf": _naechste_linie(linien_pdf, s, e)})
                    a["masse"].append(m)
            for ann in list(_sicher(_ruf, v, "GetAnnotations") or ()) if not isinstance(
                    _sicher(_ruf, v, "GetAnnotations"), dict) else []:
                aa = annotation(ann)
                if aa["typ"] == 4:   # Maße stehen oben
                    continue
                for t in aa["anzeige"].get("texte", []) if isinstance(aa["anzeige"], dict) else []:
                    p = t.get("pos")
                    if isinstance(p, list) and len(p) >= 2:
                        t["pdf"] = _naechster_text(texte_pdf, str(t.get("text") or "")[:6], (p[0] * 1000, p[1] * 1000))
                a["annotationen"].append(aa)
            ergebnis["ansichten"].append(a)
            v = _ruf(v, "GetNextView")
    finally:
        ergebnis["geblieben"] = rl._schliesse(app, eigene, vorher)
    ergebnis["pdf_texte"] = [[t, [round(x, 2) for x in r]] for t, r in texte_pdf]
    aus_pfad.write_text(json.dumps(ergebnis, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print("geschrieben:", aus_pfad, "geblieben:", ergebnis["geblieben"])


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]))
