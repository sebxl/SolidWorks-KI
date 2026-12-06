"""Nachlauf der Regressionsblätter (Spec 2026-12-05 §5.5): rechnet die aufgezeichneten Platzierungsaufrufe
(`zeichnung/platzierung.json`, `swki.zeichnung.aufzeichnung`) ohne SolidWorks mit dem aktuellen Code nach, meldet je
Blatt die abweichenden Aufrufe und einen Score aus einem eigenen geometrischen Maßstab (`geometrie_pruefen`; kleiner ist
besser) und vergleicht ihn mit `tests/zeichnung/daten/blaetter/baseline.json` (Schlüssel: Dateiname ohne
`.platzierung.json`, nicht `blatt["name"]` – zwei Blätter desselben Teils aus verschiedenen Läufen bleiben getrennt).

    .venv\\Scripts\\python.exe -m werkzeuge.zeichnung_nachlauf [--blatt NAME] [--baseline-erneuern] [--ordner DIR]

Exit 1, wenn ein Blatt schlechter als die Baseline ist, keine Baseline hat oder nicht nachrechenbar ist (`fehler`:
alte `schema`, unbekannter Aufruf, Fehler beim Aufzeichnen oder Nachrechnen) – nie still übersprungen. Abweichende
Aufrufe allein sind kein Fehler (die Wahl darf sich ändern, schlechter werden darf sie nicht). Baseline erneuern nur mit
`--baseline-erneuern`, im selben Commit wie die Codeänderung, mit Grund im Commit-Text.

Score: nicht die Bewertung der Funktion selbst (`hinweis_lagen_bewertet`, `reihen.kreuzungen`) – zurückgenommener Code
hielte seine eigene Wahl sonst für gleich gut. Gezählt werden aus den nachgerechneten Ergebnissen: Kreuzungen
(Hilfslinie durch Maßlinie in den Reihen, Hinweislinie durch Maß- und Hilfslinien, Hinweislinie der Radiuszahl durch
Kanten), Linie durch Text (Maßzahl, Stummelzahl gegen Hilfslinien quer auf beiden Seiten, Hinweistext samt der eigenen
Hinweislinie, Radiuszahl, Beschriftung des Schnitts), Schraffurstrecke der Hilfslinien und Hilfslinien in fremder
Ansicht oder Sperrfläche.

Grenze:
- Jeder Aufruf wird einzeln nachgerechnet; ändert eine frühe Wahl die Eingaben späterer Aufrufe, sieht der Nachlauf das
  nicht (die PDF-Schleife bleibt live).
- Nachgebaut wird, was über `roh` und reine Helfer aus `zeichnen.py` läuft (`_stummel_fremd`, `_hindernisse`,
  `gewechselte_masse`, `seiten.stummel_vorlauf`). Was direkt in der Aufrufzeile zusammengesetzt wird, sieht er nicht:
  etwa `[u for u, _ in _hindernisse(…)]` vor `beschriftung_lage`, `fremd` inline statt über `_stummel_fremd`, die
  Filterung der Stummelmaße und `eigen` vor `reihen`, `strecken + masslinien` und `_koerper(strecken)` in
  `_angaben_setzen` bzw. `hindernisse + gelegt` in `_hinweise_legen` (Teile aus COM, wie übergeben aufgezeichnet).
- `gewechselte_masse` wird mit Platzhaltern statt der COM-Annotation nachgebaut; die Annotation reicht die Funktion nur
  durch.
- Von den Lagen eines Hinweises (`hinweis_lagen_bewertet`) werden nur die ersten `aufzeichnung.ERGEBNIS_MAX` und die
  Anzahl verglichen.
- Der Maßstab wertet jeden aufgezeichneten Hinweisaufruf (alle Bohrungen eines Bohrbilds, beide Formen, alle Runden),
  nicht nur die gewählte Bohrung und Form: eine Verbesserung bei einem nicht gewählten Kandidaten kann eine
  Verschlechterung beim gewählten aufwiegen.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

from swki.zeichnung import angaben, aufzeichnung, reihen, seiten, zeichnen
from swki.zeichnung.geometrie_pruefen import (
    TOL_MM, _seite, abstand, kreuzen, kreuzungen_mit, rechteck_trifft, rechtecke_ueberlappen, schnittpunkt)

BLAETTER = Path(__file__).resolve().parents[1] / "tests" / "zeichnung" / "daten" / "blaetter"
BASELINE = "baseline.json"

# Eigener Maßstab (Gewichte: Spec §7 dem Builder überlassen, solange die Abnahme §5.5 gelingt)
GEWICHT_KREUZUNG = 1.0      # zwei Linien kreuzen sich
GEWICHT_TEXT = 2.0          # eine Linie läuft durch einen Text, zwei Texte überdecken sich (schlechter lesbar)
GEWICHT_SCHRAFFUR_MM = 0.1  # je mm Hilfslinie in der Schraffur
GEWICHT_FREMD = 2.0         # Hilfslinie reicht in eine fremde Ansicht oder Sperrfläche
# Lage der Maßzahl neben ihrer Maßlinie (Live lauf-6: „1,50“ bei x 168,1–172,0, Maßlinie bei x 173,2): über der
# waagrechten, links der senkrechten Maßlinie
ZAHL_ABSTAND_MM, ZAHL_HOEHE_MM = 1.2, 3.9
REIHE_ERSTE_MM, REIHE_ABSTAND_MM, ZAHL_TIEFE_MM = 5.0, 8.0, 5.0   # Tiefe der Reihen einer Seite für die Hilfslinien
QUER_REICHWEITE_MM = 100.0  # Hilfslinien quer zum Stummel: auf beiden Seiten so weit über den Umriss hinaus
SCHRAFFUR_SCHRITT_MM = 0.25
RAND_MM = 0.05
BESCHRIFTUNG_MM = (46.0, 10.0)
RADIUS_BREITE_MM = 4.0
GEMEINSAM_MM = 0.5          # zwei Maße teilen eine Hilfslinie
VERGLEICH_TOL = 1e-6


# --- Nachbau der Aufrufe (aktueller Code, Helfer aus zeichnen.py über das Modul, damit eine Änderung sichtbar wird) ----

def _hindernisse(roh: dict) -> list:
    return zeichnen._hindernisse(roh["umrisse"], roh["rolle"], roh["sperren"])


def _n_vorwahl(args, kw, roh):
    if roh is not None:
        args = [args[0], args[1], _hindernisse(roh), *args[3:]]
    return seiten.vorwahl(*args, **kw)


def _n_beschriftung(args, kw, roh):
    if roh is not None:
        args = [*args[:4], [u for u, _ in _hindernisse(roh)], *args[5:]]
    return seiten.beschriftung_lage(*args, **kw)


def _n_stummel(args, kw, roh):
    assert not kw, "stummel wird ohne Schlüsselwortargumente aufgezeichnet (zeichnen.py)"
    m, umriss, schraffur, kanten = args[:4]
    return seiten.stummel(m, umriss, schraffur, kanten, zeichnen._stummel_fremd(m, roh["masse"]))


def _n_gewechselte_masse(args, kw, roh):
    masse = [(None, m, versatz) for m, versatz in roh["masse"]]
    erg = zeichnen.gewechselte_masse(masse, roh["namen"], roh["rolle"], roh["umriss"], dict(roh["gewechselt"]),
                                     roh["vorwahl"])
    return aufzeichnung.NUR_ROH["gewechselte_masse"](erg)


NACHBAU = {
    "gewechselte_masse": _n_gewechselte_masse,
    "stummel_vorlauf": lambda a, k, r: seiten.stummel_vorlauf(*a, **k),
    "vorwahl": _n_vorwahl,
    "stummel": _n_stummel,
    "schraffur_seiten": lambda a, k, r: seiten.schraffur_seiten(*a, **k),
    "beschriftung_lage": _n_beschriftung,
    "reihen": lambda a, k, r: reihen.reihen(*a, **k),
    "radius_zahl_frei": lambda a, k, r: reihen.radius_zahl_frei(*a, **k),
    "hinweis_lagen_bewertet": lambda a, k, r: angaben.hinweis_lagen_bewertet(*a, **k),
}


# --- eigener geometrischer Maßstab -----------------------------------------------------------------------------------

def _innen(r, d: float = TOL_MM):
    return (r[0] + d, r[1] + d, r[2] - d, r[3] - d)


def _punkt(richtung: str, entlang: float, quer: float):
    return (entlang, quer) if richtung == "h" else (quer, entlang)


def _quer_band(richtung: str, umriss):
    return (umriss[1], umriss[3]) if richtung == "h" else (umriss[0], umriss[2])


def _entlang_band(richtung: str, umriss):
    return (umriss[0], umriss[2]) if richtung == "h" else (umriss[1], umriss[3])


def _zahl(richtung: str, t: float, q: float, text: float):
    """Rechteck der Maßzahl (Mitte `t` entlang, Maßlinie bei `q`)."""
    if richtung == "h":
        return (t - text / 2, q + ZAHL_ABSTAND_MM, t + text / 2, q + ZAHL_ABSTAND_MM + ZAHL_HOEHE_MM)
    return (q - ZAHL_ABSTAND_MM - ZAHL_HOEHE_MM, t - text / 2, q - ZAHL_ABSTAND_MM, t + text / 2)


def _seite_von(m, umriss, q: float | None = None) -> str:
    lo, hi = _quer_band(m.richtung, umriss)
    q = m.lage if q is None else q
    return "+" if q > (lo + hi) / 2 else "-"


def _text_getroffen(rechteck, strecken) -> int:
    innen = _innen(rechteck)
    if innen[0] >= innen[2] or innen[1] >= innen[3]:
        return 0
    return sum(1 for s in strecken if rechteck_trifft(innen, s))


def _in_flaeche(p, raender) -> bool:
    x, y = p
    drin = False
    for (ax, ay), (bx, by) in raender:
        if (ay > y) != (by > y) and ax + (y - ay) * (bx - ax) / (by - ay) > x:
            drin = not drin
    return drin


def _laenge_in_schraffur(a, e, raender) -> float:
    laenge = math.dist(a, e)
    if not raender or laenge < 1e-9:
        return 0.0
    n = max(1, int(laenge / SCHRAFFUR_SCHRITT_MM))
    innen = 0
    for i in range(n):
        p = (a[0] + (e[0] - a[0]) * (i + 0.5) / n, a[1] + (e[1] - a[1]) * (i + 0.5) / n)
        if _in_flaeche(p, raender) and all(abstand(p, s) >= RAND_MM for s in raender):
            innen += 1
    return laenge * innen / n


def _fuss(m, i: int, s: str, kanten) -> float | None:
    """Anfang der Hilfslinie am Teil: das äußerste Ende einer Kante auf ihrer Geraden zur Seite `s` hin (dort setzt
    SolidWorks sie an), sonst der gelesene Fuß."""
    lage = (m.von, m.bis)[i]
    q = 1 if m.richtung == "h" else 0
    enden = [p[q] for a, e in kanten if abs(a[1 - q] - lage) < RAND_MM and abs(e[1 - q] - lage) < RAND_MM
             and abs(a[q] - e[q]) > RAND_MM for p in (a, e)]
    if not enden:
        return m.fuss[i] if m.fuss else None
    return max(enden) if s == "+" else min(enden)



def _kreuzungspunkte(s, linien) -> int:
    """Zahl der verschiedenen Kreuzungsstellen der Strecke s mit den Linien. Grund: Die aufgezeichneten Listen enthalten
    dieselbe Strecke mehrfach oder kollineare, überlappende Stücke; `kreuzungen_mit` zählt jede Strecke und macht eine
    Lage mit solchen Listen schlechter, als sie ist (LochbildZ Aufruf 1: 5 gezählt, 3 Stellen; Abnahme Spec §5.5).
    Punkte näher als TOL_MM zählen einmal. Regeln wie `kreuzungen_mit`: echte Kreuzung je Strecke; Durchgang durch
    einen Eckpunkt zählt, wenn die anderen Enden der dort endenden Kanten auf beiden Seiten von s liegen."""
    if math.dist(*s) < 1e-9:
        return 0
    punkte: list[tuple[float, float]] = []
    ecken: list[tuple[tuple[float, float], int]] = []
    for k in linien:
        if kreuzen(s, k):
            p = schnittpunkt(s, k)
            if p is not None:
                punkte.append(p)
            continue
        for i, p in enumerate(k):
            if abstand(p, s) <= TOL_MM and math.dist(p, s[0]) > TOL_MM and math.dist(p, s[1]) > TOL_MM:
                ecken.append((p, _seite(k[1 - i], s, TOL_MM)))
    gruppen: list[tuple[tuple[float, float], set[int]]] = []
    for p, seite in ecken:
        for q, seiten in gruppen:
            if math.dist(p, q) <= 2 * TOL_MM:
                seiten.add(seite)
                break
        else:
            gruppen.append((p, {seite}))
    punkte += [q for q, seiten in gruppen if {1, -1} <= seiten]
    stellen: list[tuple[float, float]] = []
    for p in punkte:
        if all(math.dist(p, q) > TOL_MM for q in stellen):
            stellen.append(p)
    return len(stellen)

def _s_reihen(args, kw, roh, erg) -> dict:
    """Maßlinie (bis zur außen stehenden Zahl), Hilfslinien vom Umriss bis zur Maßlinie und Zahl je Maß: Hilfslinie
    durch eine fremde Maßlinie, Linie durch eine Zahl, Zahlen übereinander. Eine gemeinsame Hilfslinie (gleiche Lage
    ±`GEMEINSAM_MM`, gleiche Richtung) ist dieselbe Linie und zählt nicht als Kreuzung."""
    masse, umriss = args[0], args[1]
    geo = {}
    for m in masse:
        if m.schluessel not in erg:
            continue
        t, q = erg[m.schluessel]
        lo, hi = _quer_band(m.richtung, umriss)
        kante = hi if _seite_von(m, umriss, q) == "+" else lo
        a, b = min(m.von, m.bis, t - m.text / 2), max(m.von, m.bis, t + m.text / 2)
        geo[m.schluessel] = (m, (_punkt(m.richtung, a, q), _punkt(m.richtung, b, q)),
                             [(x, (_punkt(m.richtung, x, kante), _punkt(m.richtung, x, q))) for x in (m.von, m.bis)],
                             _zahl(m.richtung, t, q, m.text))
    kreuz = text = 0.0
    schluessel = list(geo)
    for i, k in enumerate(schluessel):
        m, masslinie, hilfs, zahl = geo[k]
        text += _text_getroffen(zahl, [h for _, h in hilfs])
        for j, n in enumerate(schluessel):
            if n == k:
                continue
            m2, l2, h2, z2 = geo[n]
            fremd = [h for x, h in h2 if m2.richtung != m.richtung
                     or all(abs(x - e) > GEMEINSAM_MM for e in (m.von, m.bis))]
            kreuz += sum(_kreuzungspunkte(h, [masslinie]) for h in fremd)
            text += _text_getroffen(zahl, fremd + [l2])
            if j > i and rechtecke_ueberlappen(zahl, z2):
                text += 1
    return {"kreuzung": kreuz * GEWICHT_KREUZUNG, "text": text * GEWICHT_TEXT}


def _s_stummel(args, kw, roh, erg) -> dict:
    if erg is None:
        return {}
    m, umriss, schraffur = args[0], args[1], args[2]
    quer, t = erg
    lo, hi = _entlang_band(m.richtung, umriss)
    fremd = [(_punkt(m.richtung, lo - QUER_REICHWEITE_MM, x), _punkt(m.richtung, hi + QUER_REICHWEITE_MM, x))
             for n in roh["masse"] if n.richtung != m.richtung for x in (n.von, n.bis)]
    a, b = min(m.von, m.bis), max(m.von, m.bis)
    masslinie = (_punkt(m.richtung, a, quer), _punkt(m.richtung, b, quer))
    return {"text": _text_getroffen(_zahl(m.richtung, t, quer, m.text), fremd) * GEWICHT_TEXT,
            "schraffur": _laenge_in_schraffur(*masslinie, schraffur) * GEWICHT_SCHRAFFUR_MM}


def _s_schraffur_seiten(args, kw, roh, erg) -> dict:
    masse, umriss, schraffur, kanten = args[:4]
    summe = 0.0
    for m in masse:
        s = erg[m.schluessel][0] if m.schluessel in erg else _seite_von(m, umriss)
        lo, hi = _quer_band(m.richtung, umriss)
        kante = hi if s == "+" else lo
        for i, x in enumerate((m.von, m.bis)):
            f = _fuss(m, i, s, kanten)
            if f is not None:
                summe += _laenge_in_schraffur(_punkt(m.richtung, x, f), _punkt(m.richtung, x, kante), schraffur)
    return {"schraffur": summe * GEWICHT_SCHRAFFUR_MM}


def _s_vorwahl(args, kw, roh, erg) -> dict:
    masse, umriss = args[0], args[1]
    if roh is not None:
        hindernisse = [u for r, u in roh["umrisse"].items() if r != roh["rolle"]] + list(roh["sperren"])
    else:
        hindernisse = [u for u, _ in args[2]]
    seite_je = {m.schluessel: erg.get(m.schluessel) or _seite_von(m, umriss) for m in masse}
    anzahl: dict = {}
    for m in masse:
        anzahl[(m.richtung, seite_je[m.schluessel])] = anzahl.get((m.richtung, seite_je[m.schluessel]), 0) + 1
    fremd = 0
    for m in masse:
        s = seite_je[m.schluessel]
        lo, hi = _quer_band(m.richtung, umriss)
        tiefe = REIHE_ERSTE_MM + REIHE_ABSTAND_MM * (anzahl[(m.richtung, s)] - 1) + ZAHL_TIEFE_MM
        kante, ende = (hi, hi + tiefe) if s == "+" else (lo, lo - tiefe)
        linien = [(_punkt(m.richtung, x, kante), _punkt(m.richtung, x, ende)) for x in (m.von, m.bis)]
        fremd += sum(1 for r in hindernisse if any(rechteck_trifft(_innen(r), s_) for s_ in linien))
    return {"fremd": fremd * GEWICHT_FREMD}


def _s_beschriftung(args, kw, roh, erg) -> dict:
    strecken, heute = args[1], args[2]
    groesse = kw.get("groesse") or (args[5] if len(args) > 5 else BESCHRIFTUNG_MM)
    if roh is not None:
        hindernisse = [u for r, u in roh["umrisse"].items() if r != roh["rolle"]] + list(roh["sperren"])
    else:
        hindernisse = list(args[4])
    x, y = erg if erg is not None else heute
    r = (x - groesse[0] / 2, y - groesse[1], x + groesse[0] / 2, y)
    return {"text": (_text_getroffen(r, strecken) + sum(1 for h in hindernisse if rechtecke_ueberlappen(r, h)))
            * GEWICHT_TEXT}


def _s_radius(args, kw, roh, erg) -> dict:
    if erg is None:
        return {"kreuzung": GEWICHT_KREUZUNG}     # Zahl bleibt, wo SolidWorks sie setzt
    mitte, anfang, hindernisse = args[0], args[1], args[4]
    laenge = args[5] if len(args) > 5 else kw["laenge"]
    breite = args[6] if len(args) > 6 else kw.get("breite", RADIUS_BREITE_MM)
    dist = math.dist(erg, mitte) or 1.0
    d = ((erg[0] - mitte[0]) / dist, (erg[1] - mitte[1]) / dist)
    n = (-d[1], d[0])
    a = (erg[0] - d[0] * laenge / 2, erg[1] - d[1] * laenge / 2)
    e = (erg[0] + d[0] * laenge / 2, erg[1] + d[1] * laenge / 2)
    seiten_ = [((a[0] + n[0] * k, a[1] + n[1] * k), (e[0] + n[0] * k, e[1] + n[1] * k))
               for k in (-breite / 2 + TOL_MM, 0.0, breite / 2 - TOL_MM)]
    text = sum(1 for h in hindernisse if any(kreuzungen_mit(s, [h]) for s in seiten_))
    r = math.dist(anfang, mitte)
    bogen = (mitte[0] + d[0] * r, mitte[1] + d[1] * r)
    return {"text": text * GEWICHT_TEXT, "kreuzung": _kreuzungspunkte((bogen, a), hindernisse) * GEWICHT_KREUZUNG}


def _s_hinweis(args, kw, roh, erg) -> dict:
    if not erg:
        return {}
    (mx, my), radius = args[0]
    hindernisse, (b, h) = args[2], args[3]
    linien = list(kw.get("linien", args[5] if len(args) > 5 else ()))
    zeilen = kw.get("zeilen", args[6] if len(args) > 6 else 1)
    cx, cy = erg[0][1]
    r = (cx - b / 2, cy - h / 2, cx + b / 2, cy + h / 2)
    y1 = cy + h / 2 - h / zeilen / 2                       # Mitte der ersten Zeile
    ziel = min(((r[0], y1), (r[2], y1)), key=lambda p: math.dist(p, (mx, my)))   # nächstes Ende der ersten Zeile
    dz = math.dist(ziel, (mx, my)) or 1.0
    ansatz = (mx + (ziel[0] - mx) * radius / dz, my + (ziel[1] - my) * radius / dz)
    hinweislinie = (ansatz, ziel)
    eigen = 1 if rechteck_trifft(_innen(r), hinweislinie) else 0
    return {"kreuzung": _kreuzungspunkte(hinweislinie, linien) * GEWICHT_KREUZUNG,
            "text": (eigen + _text_getroffen(r, list(hindernisse) + linien)) * GEWICHT_TEXT}


MASSSTAB = {
    "vorwahl": _s_vorwahl, "stummel": _s_stummel, "schraffur_seiten": _s_schraffur_seiten,
    "beschriftung_lage": _s_beschriftung, "reihen": _s_reihen, "radius_zahl_frei": _s_radius,
    "hinweis_lagen_bewertet": _s_hinweis,
    # Vorstufen ohne eigene Geometrie: nur der Vergleich (abweichend), Wirkung zeigt sich in reihen
    "gewechselte_masse": lambda a, k, r, e: {}, "stummel_vorlauf": lambda a, k, r, e: {},
}


def _gleich(a, b) -> bool:
    if isinstance(a, bool) or isinstance(b, bool) or a is None or b is None or isinstance(a, str):
        return a == b
    if isinstance(a, (int, float)) and isinstance(b, (int, float)):
        return math.isclose(a, b, rel_tol=VERGLEICH_TOL, abs_tol=VERGLEICH_TOL) or (a != a and b != b)
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_gleich(a[k], b[k]) for k in a)
    if isinstance(a, (list, tuple)) and isinstance(b, (list, tuple)):
        return type(a) is type(b) and len(a) == len(b) and all(_gleich(x, y) for x, y in zip(a, b))
    return a == b


def score(ergebnisse: list[dict]) -> float:
    """Summe des Maßstabs über die nachgerechneten Aufrufe (`{"name", "args", "kw", "roh", "ergebnis"}`, dekodiert)."""
    return round(sum(sum(MASSSTAB[e["name"]](e["args"], e["kw"], e["roh"], e["ergebnis"]).values())
                     for e in ergebnisse), 6)


def nachrechnen(aufz: dict) -> dict:
    """Ein Blatt nachrechnen: `{"blatt", "abweichend": [<Index>], "score", "je_art", "fehler"}`; `fehler` (str) heißt
    nicht nachrechenbar."""
    if not isinstance(aufz, dict):
        return {"blatt": {}, "abweichend": [], "score": None, "je_art": {},
                "fehler": f"nicht nachrechenbar: Aufzeichnung ist {type(aufz).__name__}, kein Objekt"}
    blatt = aufz.get("blatt") or {}
    aus = {"blatt": blatt, "abweichend": [], "score": None, "je_art": {}, "fehler": None}
    if not isinstance(blatt, dict):
        aus["blatt"] = {}
        aus["fehler"] = f"nicht nachrechenbar: blatt ist {type(blatt).__name__}, kein Objekt"
        return aus
    if not isinstance(aufz.get("aufrufe") or [], list):
        aus["fehler"] = "nicht nachrechenbar: aufrufe ist keine Liste"
        return aus
    if aufz.get("schema") != aufzeichnung.SCHEMA:
        aus["fehler"] = f"nicht nachrechenbar: schema {aufz.get('schema')!r}, erwartet {aufzeichnung.SCHEMA}"
        return aus
    strecken = aufz.get("strecken") or []
    ergebnisse, je_art = [], {}
    for i, e in enumerate(aufz.get("aufrufe") or []):
        if not isinstance(e, dict):
            aus["fehler"] = f"nicht nachrechenbar: Aufruf Nr. {i} ist kein Objekt"
            return aus
        name = e.get("name")
        if name not in NACHBAU:
            aus["fehler"] = f"nicht nachrechenbar: unbekannter Aufruf {name!r} (Nr. {i})"
            return aus
        if e.get("fehler"):
            aus["fehler"] = f"nicht nachrechenbar: Aufruf {name} (Nr. {i}) unvollständig aufgezeichnet – {e['fehler']}"
            return aus
        try:
            args = aufzeichnung.dekodiere(e["args"], strecken)
            kw = aufzeichnung.dekodiere(e.get("kw") or {}, strecken)
            roh = aufzeichnung.dekodiere(e.get("roh"), strecken)
            neu = NACHBAU[name](args, kw, roh)
            alt = aufzeichnung.dekodiere(e["ergebnis"], strecken)
            if "ergebnis_anzahl" in e:   # gekürzte Ergebnisliste: Anfang und Anzahl
                gleich = len(neu) == e["ergebnis_anzahl"] and _gleich(neu[:len(alt)], alt)
            else:
                gleich = _gleich(neu, alt)
            if not gleich:
                aus["abweichend"].append(i)
            teile = MASSSTAB[name](args, kw, roh, neu)
        except Exception as fehler:  # noqa: BLE001 – Blatt nicht nachrechenbar, mit Grund
            aus["fehler"] = f"nicht nachrechenbar: Aufruf {name} (Nr. {i}) – {type(fehler).__name__}: {fehler}"
            return aus
        for art, wert in teile.items():
            je_art[art] = je_art.get(art, 0.0) + wert
        ergebnisse.append({"name": name, "args": args, "kw": kw, "roh": roh, "ergebnis": neu})
    aus["score"] = score(ergebnisse)
    aus["je_art"] = {k: round(v, 6) for k, v in sorted(je_art.items())}
    return aus


def _name(datei: Path) -> str:
    """Schlüssel eines Blatts in der Baseline und für `--blatt`: Dateiname ohne `.platzierung.json`."""
    return datei.name.removesuffix(".platzierung.json")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="werkzeuge.zeichnung_nachlauf", description=__doc__.split("\n\n")[0])
    p.add_argument("--blatt", help="nur dieses Blatt (Dateiname ohne .platzierung.json)")
    p.add_argument("--baseline-erneuern", action="store_true", help="Score der Blätter als neue Baseline schreiben")
    p.add_argument("--ordner", type=Path, default=BLAETTER, help="Ordner der *.platzierung.json und baseline.json")
    a = p.parse_args(argv)
    base_pfad = a.ordner / BASELINE
    baseline = json.loads(base_pfad.read_text(encoding="utf-8")) if base_pfad.exists() else {}
    berichte, exit_code = [], 0
    for datei in sorted(a.ordner.glob("*.platzierung.json")):
        name = _name(datei)
        if a.blatt and a.blatt != name:
            continue
        try:
            r = nachrechnen(json.loads(datei.read_text(encoding="utf-8")))
        except (OSError, ValueError) as fehler:
            r = {"blatt": {}, "abweichend": [], "score": None, "je_art": {},
                 "fehler": f"nicht lesbar: {type(fehler).__name__}: {fehler}"}
        urteil = "fehler" if r["fehler"] else None
        if urteil is None and not a.baseline_erneuern:
            if name not in baseline:
                urteil = "keine_baseline"
            elif r["score"] > baseline[name] + 1e-9:
                urteil = "schlechter"
            else:
                urteil = "besser" if r["score"] < baseline[name] - 1e-9 else "gleich"
        elif urteil is None:
            baseline[name] = r["score"]
            urteil = "baseline_erneuert"
        if urteil in ("fehler", "keine_baseline", "schlechter"):
            exit_code = 1
        berichte.append({"blatt": name, "datei": datei.name, "urteil": urteil, "score": r["score"],
                         "baseline": baseline.get(name), "abweichend": r["abweichend"], "je_art": r["je_art"],
                         "fehler": r["fehler"]})
    if a.blatt and not berichte:
        berichte.append({"blatt": a.blatt, "urteil": "fehler", "fehler": "kein solches Blatt"})
        exit_code = 1
    if a.baseline_erneuern and exit_code == 0:
        base_pfad.write_text(json.dumps(dict(sorted(baseline.items())), ensure_ascii=False, indent=1) + "\n",
                             encoding="utf-8")
    print(json.dumps({"blaetter": berichte, "exit": exit_code}, ensure_ascii=False, indent=1))
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
