"""Zeichnungsableitung Z1.3 Stufe 3: Angabetexte (Bohrungsangaben) und Bohrbilder aus der Spec, ohne SolidWorks."""

import math
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

from swki.spec.ausdruck import auswerten
from swki.zeichnung.lesbarkeit import _schneidet, _ueberlappt

FASE_SUFFIX = " × 45°"
_NORMEN = Path(__file__).parents[1] / "wissen" / "bohrungsnormen.yaml"


@dataclass(frozen=True)
class Bohrbild:
    merkmal: str
    anzahl: int
    teilkreis: float | None
    teilung: float | None
    reihe: str | None
    reihe_anzahl: int | None = None


def zahl(x: float) -> str:
    """Dezimalkomma, ohne nachgestellte Nullen."""
    text = f"{round(float(x), 4):.4f}".rstrip("0").rstrip(".")
    return (text or "0").replace(".", ",")


@lru_cache(maxsize=1)
def _normen() -> dict:
    return yaml.safe_load(_NORMEN.read_text(encoding="utf-8"))["normen"]["ISO"]


def _enthalten(spec: dict, fid: str) -> list[dict]:
    """Alle muster_*/spiegeln, die das Feature direkt oder über ein anderes Muster enthalten (innen nach außen)."""
    gefunden: list[dict] = []
    ids = {fid}
    neu = True
    while neu:
        neu = False
        for f in spec.get("features", []):
            if f.get("typ") in ("muster_linear", "muster_kreis", "spiegeln") and f not in gefunden \
                    and ids & set(f.get("features", [])):
                gefunden.append(f)
                ids.add(f["id"])
                neu = True
    return gefunden


def bohrbilder(spec: dict) -> dict[str, Bohrbild]:
    param = spec.get("parameter", {})
    bilder = {}
    for f in spec.get("features", []):
        if f.get("typ") not in ("bohrung", "normbohrung"):
            continue
        positionen = f.get("positionen") or [[0, 0]]
        anzahl, teilkreis, teilung, reihe, reihe_n = len(positionen), None, None, None, None
        for m in _enthalten(spec, f["id"]):
            if m["typ"] == "spiegeln":
                anzahl *= 2
            elif m["typ"] == "muster_kreis":
                anzahl *= int(auswerten(m["anzahl"], param))
                if teilkreis is None and f.get("positionen"):
                    try:
                        u, v = (auswerten(c, param) for c in positionen[0][:2])
                        teilkreis = round(2 * math.hypot(u, v), 6)
                    except (ValueError, TypeError, KeyError):
                        teilkreis = None
            else:
                r1, r2 = m["richtung1"], m.get("richtung2")
                anzahl *= int(auswerten(r1["anzahl"], param)) * (int(auswerten(r2["anzahl"], param)) if r2 else 1)
                if r2 is None and teilung is None and len(positionen) == 1:
                    teilung, reihe = float(auswerten(r1["abstand"], param)), m["id"]
                    reihe_n = int(auswerten(r1["anzahl"], param))
        bilder[f["id"]] = Bohrbild(f["id"], anzahl, teilkreis, teilung, reihe, reihe_n)
    return bilder


def reihenzusatz(bild: Bohrbild) -> tuple[str, str]:
    """Präfix und Suffix für das Teilungsmaß einer Reihe, z. B. ("4 × ", " (= 120)")."""
    n = (bild.reihe_anzahl or bild.anzahl) - 1
    return f"{n} × ", f" (= {zahl(abs(n * (bild.teilung or 0)))})"


def _gewindekopf(groesse: str) -> str:
    """Gewindegröße nach ISO: „M12x1.5“ wird „M12 × 1,5“ (Dezimalkomma), „M6“ bleibt."""
    m = re.fullmatch(r"M(\d+(?:\.\d+)?)\s*[xX×]\s*(\d+(?:\.\d+)?)", groesse)
    return f"M{zahl(float(m.group(1)))} × {zahl(float(m.group(2)))}" if m else groesse


def _nenn(groesse: str) -> str:
    m = re.match(r"M(\d+(?:\.\d+)?)", groesse)
    return zahl(float(m.group(1))) if m else groesse


def bohrungstoleranz(feature: dict, spec: dict):
    """Toleranz des Ø einer Bohrung/Normbohrung: eigene Anforderung des Features (Funktion, Passung, Abmaße), sonst die
    Toleranz eines Parameters aus `toleranzen`, der im Ausdruck des Ø steht (nur `bohrung`); sonst None."""
    from swki.spec.funktionen import FunktionFehler, aufloesen
    from swki.zeichnung.toleranzangaben import parameter_toleranzen, toleranz_aus, treibender_parameter

    param = spec.get("parameter", {})
    try:
        a = aufloesen(feature)
    except FunktionFehler:
        return None                                   # FUNKTION_UNBEKANNT meldet der Maßplan
    eigene = toleranz_aus(a["passung"], a["toleranz"], a["huelle"], param)
    if eigene is not None or feature.get("typ") != "bohrung":
        return eigene
    tol = parameter_toleranzen(spec)
    p = treibender_parameter(feature.get("durchmesser"), tol)
    return tol[p] if p else None


KERNLOCH = "Kernloch {} tief"   # Plan 2026-12-04 Punkt 3; Wortlaut nach dem Plan, Nutzer entscheidet (recherche.md Kap. 5)


def kernlochzeile(feature: dict, param: dict) -> str | None:
    """Zeile mit der Bohrtiefe eines Gewindes, wenn sie von der Gewindetiefe abweicht (Z-GEW-1: „die Bohrtiefe steht
    getrennt“): „Kernloch 16 tief“. None bei Durchgang, ohne `tiefe` oder `gewindetiefe` oder bei gleichen Tiefen."""
    if (feature.get("typ") != "normbohrung" or feature.get("art") != "gewinde" or feature.get("durch")
            or feature.get("tiefe") is None or feature.get("gewindetiefe") is None):
        return None
    try:
        tiefe, gewinde = auswerten(feature["tiefe"], param), auswerten(feature["gewindetiefe"], param)
    except (ValueError, TypeError, KeyError):
        return None
    return KERNLOCH.format(zahl(tiefe)) if abs(tiefe - gewinde) > 1e-9 else None


def bohrungsangabe(feature: dict, spec: dict, bild: Bohrbild) -> tuple[str, list[str]]:
    """(Text mit Zeilenumbrüchen, Meldungen) der Bohrungsangabe; die Toleranz des Ø steht hinter dem Ø
    („2 × Ø8 H7 Ⓔ – 15 tief“, Stufe 4)."""
    from swki.zeichnung.toleranzangaben import toleranztext

    param = spec.get("parameter", {})
    meld: list[str] = []
    fid, art, groesse = feature["id"], feature.get("art"), str(feature.get("groesse", ""))
    zeilen: list[str] = []
    if feature["typ"] == "normbohrung":
        tab = _normen().get(art, {}).get(groesse)
        if tab is None:
            meld.append(f"ANGABE_UNBEKANNT: {fid} {art} {groesse} nicht in bohrungsnormen.yaml")
        if art == "gewinde":
            kopf = _gewindekopf(groesse)
            tiefe = feature.get("gewindetiefe", feature.get("tiefe"))
        elif art == "stift":
            kopf = f"Ø{zahl(float(groesse))}" if re.fullmatch(r"[\d.]+", groesse) else groesse
            tiefe = feature.get("tiefe")
        else:
            kopf = f"Ø{zahl(tab['durchgang'])}" if tab else groesse
            tiefe = feature.get("tiefe")
            if tab and art == "zylinderschraube":
                zeilen.append(f"Senkung Ø{zahl(tab['senkung_d'])} × {zahl(tab['senkung_t'])} tief")
            elif tab and art == "senkschraube":
                zeilen.append(f"Senkung Ø{zahl(tab['senkung_d'])} × {zahl(tab.get('senkwinkel', 90))}°")
    else:
        kopf, tiefe = f"Ø{zahl(auswerten(feature['durchmesser'], param))}", feature.get("tiefe")
        if senkung := feature.get("senkung"):
            zeilen.append(f"Senkung Ø{zahl(auswerten(senkung['durchmesser'], param))} × "
                          f"{zahl(auswerten(senkung['tiefe'], param))} tief")
    if feature.get("durch"):
        tief = "durch"
    elif tiefe is not None:
        tief = f"{zahl(auswerten(tiefe, param))} tief"
    else:
        tief = ""
        meld.append(f"ANGABE_UNVOLLSTAENDIG: {fid} Tiefe fehlt (weder durch noch tiefe/gewindetiefe)")
    if (toleranz := bohrungstoleranz(feature, spec)) is not None:
        if not (feature["typ"] == "normbohrung" and art == "gewinde") and kopf.startswith("Ø"):
            kopf += " " + toleranztext(toleranz)
        else:
            meld.append(f"TOLERANZ_OHNE_MASS: {fid}")   # die Angabe hat kein Ø, an das die Toleranz gehört
    kopfzeile = (f"{bild.anzahl} × " if bild.anzahl > 1 else "") + kopf + (f" – {tief}" if tief else "")
    if (kernloch := kernlochzeile(feature, param)) is not None:
        zeilen.insert(0, kernloch)
    fase = feature.get("fase")
    if fase == "nenn" and art == "gewinde":
        zeilen.append(f"Senkung Ø{_nenn(groesse)} × 90°")
    elif fase == "nenn":
        meld.append(f"ANGABE_UNVOLLSTAENDIG: {fid} fase nenn bei Art {art} nicht ausgegeben")
    elif fase is not None:
        zeilen.append(f"Fase {zahl(auswerten(fase, param))}{FASE_SUFFIX}")
    if bild.teilkreis is not None:
        zeilen.append(f"TK Ø{zahl(bild.teilkreis)}")
        try:
            u, v = (auswerten(c, param) for c in (feature.get("positionen") or [[0, 0]])[0][:2])
            if abs(u) > 1e-9 and abs(v) > 1e-9:
                meld.append(f"ANGABE_UNVOLLSTAENDIG: {fid} Winkellage der Bohrung im Lochkreis nicht angegeben "
                            f"(Position mit zwei Komponenten ungleich 0)")
        except (ValueError, TypeError, KeyError):
            pass
    elif any(m["typ"] == "muster_kreis" for m in _enthalten(spec, fid)):
        meld.append(f"ANGABE_UNVOLLSTAENDIG: {fid} Teilkreis nicht bestimmbar (Position fehlt oder unlesbar)")
    return "\n".join([kopfzeile, *zeilen]), meld


# --- Lage des Hinweistexts in der Zeichnung (Task 4) -----------------------------------------------------------------

HINWEIS_RICHTUNGEN_GRAD = (45, 135, 315, 225)
HINWEIS_ABSTAENDE_MM = (12.0, 18.0, 25.0, 35.0)
# Weitere Lagen (Plan 2026-12-04, Nachbesserung A: Winkel zwischen Rahmen, Nachbaransicht und Maßen – keine der 16 frei):
# steilere Richtungen, ein weiterer Abstand, Text auch auf der anderen Seite des Hinweislinienendes
# und flachere (lauf-6 Kamerahalter, 06.12.2026: die Hinweislinie zur ersten von drei Zeilen läuft unter 45° steiler
# und kreuzte die Maßlinie der 16,35 über der Bohrung in jedem Abstand; unter 35° kommt sie an ihrem Ende vorbei)
HINWEIS_WEITERE_RICHTUNGEN_GRAD = (60, 120, 300, 240, 35, 145, 325, 215)
HINWEIS_WEITERE_ABSTAENDE_MM = (45.0,)
HINWEIS_LAGEN_ANZAHL = (len(HINWEIS_ABSTAENDE_MM) + len(HINWEIS_WEITERE_ABSTAENDE_MM)) \
    * (len(HINWEIS_RICHTUNGEN_GRAD) + len(HINWEIS_WEITERE_RICHTUNGEN_GRAD)) * 2
# Mindestabstand des Hinweistexts zu fremdem Text und Maß-/Hilfslinien (Nachbesserung C: „2 × Ø8 H7 Ⓔ –“ endete
# 0,6 mm vor „16,00“ und las sich wie „– 16,00“): in Zeilenrichtung eine Schrifthöhe, quer dazu 1 mm
HINWEIS_ABSTAND_ZEILE_MM, HINWEIS_ABSTAND_QUER_MM = 3.5, 1.0
# Die Hinweislinie endet am Rand des eigenen Texts; erst weiter innen läuft sie durch ihn (LochbildZ 05.12.2026)
EIGEN_RAND_MM = 0.3


def hinweis_lagen(kreis: tuple[tuple[float, float], float], umriss: tuple[float, float, float, float],
                  hindernisse: list[tuple], groesse: tuple[float, float], nah: list[tuple] = ()) -> list[tuple[float, float]]:
    """Alle Lagen des Hinweistexts, beste zuerst (`hinweis_lagen_bewertet` ohne Bewertung)."""
    return [lage for _, lage in hinweis_lagen_bewertet(kreis, umriss, hindernisse, groesse, nah)]


def _strecken_kreuzen(p, q, a, b) -> bool:
    """Schneiden sich die Strecken p–q und a–b (echt oder in einem Endpunkt der einen auf der anderen)?"""
    def kreuz(o, u, v):
        return (u[0] - o[0]) * (v[1] - o[1]) - (u[1] - o[1]) * (v[0] - o[0])

    d1, d2, d3, d4 = kreuz(a, b, p), kreuz(a, b, q), kreuz(p, q, a), kreuz(p, q, b)
    return d1 * d2 <= 0 and d3 * d4 <= 0 and not (d1 == d2 == 0)


def _strecke(s) -> tuple:
    """Strecke als Tupel von Tupeln (aufgezeichnete Blätter liefern Listen), zum Vergleich in einer Menge."""
    return tuple(tuple(float(c) for c in p) for p in s)


def hinweis_lagen_bewertet(kreis: tuple[tuple[float, float], float], umriss: tuple[float, float, float, float],
                           hindernisse: list[tuple], groesse: tuple[float, float],
                           nah: list[tuple] = (), linien: list[tuple] = (), zeilen: int = 1,
                           hilfslinien: list[tuple] = ()) -> list[tuple[tuple, tuple]]:
    """Alle Lagen des Hinweistexts einer Bohrungsangabe (Blatt-mm, Mitte des Texts), beste zuerst. Zeichnungsprüfer
    lauf-6 Kamerahalter (05.12.2026): kreuzt die Hinweislinie (vom Kreis bis zum Textanfang) eine Strecke aus `linien`
    (Maß-, Hilfslinien, Pfeile), ist `kreuzt` 1,5 – schlechter als Nähe, besser als ein gekreuzter Text; liegt der Text
    dazu zu nah (`nah`), 1,75 (ANGABE_ZU_NAH f3: sonst gewann nach Reihenfolge die Lage 25 mm mit dem Text 1,3 mm
    neben der Hilfslinie der 38,50; jetzt 35 mm).
    Die Hinweislinie läuft wie bei SolidWorks radial zur Mitte der ersten von `zeilen` Zeilen (`zeichnen._hinweislinie`;
    Vorschau 05.12.: zur Textmitte gerechnet verfehlte sie den Maßpfeil der 16,35, den sie traf). Läuft sie durch den
    eigenen Text (weiter als `EIGEN_RAND_MM` innen; LochbildZ „2 × Ø4 H7“: Text rechts vom Linienende über der
    Bohrung, Linie von unten an „8 tief“ und „Fase“ vorbei zur ersten Zeile), ist `kreuzt` 1,9 – schlechter als jede
    gekreuzte Hinweislinie, besser als ein Text auf einer fremden Linie (2).
    Paket „Prüfung schärfen“ (Nutzer 06.12.2026): eine Hinweislinie über einer Hilfslinie ist nur ein Hinweis
    (Z-LES-1), über einer Maßlinie ein Mangel (Z-LES-2). Kreuzt sie nur Strecken aus `hilfslinien` (Teilmenge von
    `linien`, die Hilfslinien der linearen Maße), ist `kreuzt` 1,2, mit nahem Text 1,3 – besser als jede gekreuzte
    Maßlinie, schlechter als ein naher Text allein (lauf-6 Kamerahalter: „3 × Ø3,4 – durch“ über der Maßlinie der 16,35).

    Die Hinweislinie endet in Richtung 45°/135°/315°/225° im Abstand 12/18/25/35 mm von der Kreismitte; dort beginnt
    der Text (rechts davon bei 45°/315°, links bei 135°/225°), mittig in der Höhe. „Von der Ansichtsmitte weg zuerst“
    gilt in der Höhe: liegt die Bohrung über der Mitte des Umrisses, kommen 45°/135° vor 315°/225°, sonst umgekehrt;
    innerhalb eines Paars rechts vor links (Lesefluss; Plan Task 4 Step 1: Bohrung links oben → Text rechts oben).
    Reihenfolge: Abstand vor Richtung; zuerst Lagen, deren Textrechteck keine Strecke aus `hindernisse` kreuzt und
    außerhalb des Umrisses liegt, dann die ohne Kreuzung im Umriss, zuletzt die übrigen. Bewertung je Lage:
    (kreuzt, im Umriss, Rang) – kleiner ist besser (Wahl unter mehreren Bohrungen eines Bohrbilds). `kreuzt`: 2, wenn
    das Rechteck eine Strecke aus `hindernisse` kreuzt; 1, wenn es eine Strecke aus `nah` (fremder Text, Maß- und
    Hilfslinien) näher als `HINWEIS_ABSTAND_ZEILE_MM` in Zeilenrichtung bzw. `HINWEIS_ABSTAND_QUER_MM` quer dazu
    berührt (Nachbesserung C); sonst 0.
    Plan 2026-12-04, Nachbesserung A: dahinter weitere Lagen (`HINWEIS_WEITERE_*`, Text auch auf der anderen Seite des
    Hinweislinienendes); Bewertung (kreuzt, weitere, im Umriss, Rang) – eine weitere Lage gewinnt nur, wenn keine der
    ersten 16 frei ist (sonst wechselten Lagen, die heute frei sind)."""
    (mx, my), radius = kreis
    breite, hoehe = groesse
    oben = my >= (umriss[1] + umriss[3]) / 2
    paare = [(45, 135), (315, 225)] if oben else [(315, 225), (45, 135)]
    richtungen = [w for paar in paare for w in paar]
    weitere_paare = [(60, 120), (300, 240)] if oben else [(300, 240), (60, 120)]
    weitere = [w for paar in weitere_paare for w in paar]
    flache_paare = [(35, 145), (325, 215)] if oben else [(325, 215), (35, 145)]
    flache = [w for paar in flache_paare for w in paar]
    erste = [(d, w, 1) for d in HINWEIS_ABSTAENDE_MM for w in richtungen]
    abstaende = HINWEIS_ABSTAENDE_MM + HINWEIS_WEITERE_ABSTAENDE_MM
    dazu = [(d, w, s) for d in abstaende for w in richtungen + weitere for s in (1, -1) if (d, w, s) not in erste]
    # die flachen zuletzt: sie gewinnen nur mit besserer Bewertung, nie über den Rang (Nachlauf LochbildZ 06.12.2026)
    dazu += [(d, w, s) for d in abstaende for w in flache for s in (1, -1)]
    gx, gy = HINWEIS_ABSTAND_ZEILE_MM, HINWEIS_ABSTAND_QUER_MM
    hilfs = {_strecke(s) for s in hilfslinien}
    hart = [s for s in linien if _strecke(s) not in hilfs]
    weich = [s for s in linien if _strecke(s) in hilfs]
    lagen = []
    for i, (d, w, s) in enumerate(erste + dazu):
        ex, ey = mx + d * math.cos(math.radians(w)), my + d * math.sin(math.radians(w))
        rechts = (math.cos(math.radians(w)) > 0) == (s > 0)      # Text rechts vom Ende der Hinweislinie
        cx = ex + breite / 2 if rechts else ex - breite / 2
        r = (cx - breite / 2, ey - hoehe / 2, cx + breite / 2, ey + hoehe / 2)
        weit = (r[0] - gx, r[1] - gy, r[2] + gx, r[3] + gy)
        ziel = (ex, ey + hoehe / 2 - hoehe / zeilen / 2)   # SolidWorks führt die Hinweislinie zur ersten Zeile
        dz = math.dist(ziel, (mx, my)) or 1.0
        ansatz = (mx + (ziel[0] - mx) * radius / dz, my + (ziel[1] - my) * radius / dz)
        nahe = any(_schneidet(a, b, weit) for a, b in nah)
        innen = (r[0] + EIGEN_RAND_MM, r[1] + EIGEN_RAND_MM, r[2] - EIGEN_RAND_MM, r[3] - EIGEN_RAND_MM)
        kreuzt = (2 if any(_schneidet(a, b, r) for a, b in hindernisse)
                  else 1.9 if _schneidet(ansatz, ziel, innen)
                  else 1.5 + 0.25 * nahe if any(_strecken_kreuzen(ansatz, ziel, a, b) for a, b in hart)
                  else 1.2 + 0.1 * nahe if any(_strecken_kreuzen(ansatz, ziel, a, b) for a, b in weich)
                  else 1 if nahe else 0)
        lagen.append(((kreuzt, int(i >= len(erste)), _ueberlappt(r, umriss), i), (round(cx, 3), round(ey, 3))))
    return sorted(lagen)


def hinweis_lage(kreis: tuple[tuple[float, float], float], umriss: tuple[float, float, float, float],
                 hindernisse: list[tuple], groesse: tuple[float, float]) -> tuple[float, float]:
    """Beste Lage aus `hinweis_lagen`."""
    return hinweis_lagen(kreis, umriss, hindernisse, groesse)[0]
