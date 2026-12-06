"""Reine Prüfungen der zurückgelesenen Zeichnung (Plan Z1.4, Design §8.1): Ist-Modell gegen Maßplan und Regelkatalog.

Jede Prüfung gibt ein dict `{id, regeln, ok, maengel, hinweis?}` zurück, Mängel haben die Form
`{regel, merkmal, text}`. `ok` ist True, False (harter Mangel) oder None (Hinweisregel oder nicht prüfbar, immer mit
`hinweis` bzw. Mängeln als Begründung). „Nicht prüfbar“ ist nie „ok“."""

import math
import re
from dataclasses import replace
from pathlib import Path

from swki.zeichnung.angaben import _enthalten, kernlochzeile, zahl
from swki.zeichnung import formatsatz as fs
from swki.zeichnung.blatt import FORMATE, SAMMEL_ZEILE_MM, belegt, einzelheit_wort, schriftfeld, zeichenfeld
from swki.zeichnung.geometrie_pruefen import (KOLLINEAR_MIN_MM, TOL_MM, Rechteck, Strecke, abstand, deckungsgleich,
                                             kreuzungen_mit, rechteck_trifft, rechtecke_ueberlappen, schnittpunkt,
                                             zuege_kreuzen)
from swki.zeichnung.ist import Ist, IstAngabe, IstMass, IstToleranz
from swki.zeichnung.lesbarkeit import pruefe_pdf, texte
from swki.zeichnung.seiten import hilfslinien_fremd
from swki.zeichnung.massplan import Mass, kantenmass
from swki.zeichnung.regeln import Regel, regel
from swki.zeichnung.sammelfeld import hinweis_zeilen, hinweisband, hinweise_pruefen, sammel_zeilenzahl, sammelband
from swki.zeichnung.toleranzangaben import (KONSTRUKTEUR, SAMMEL_RAUHEIT, SAMMEL_RAUHEIT_FELD, SAMMEL_RAUHEIT_HINWEIS,
                                            Toleranz, hinweise_als_notiz, sammel_regeln, sammelangaben,
                                            schriftfeld_soll, schriftfeld_werte, zeichnungshinweise,
                                            toleranztext)

# ISO 5455 (Entscheidung 5): Vorzugsreihe für das Blatt und jede Einzelheit.
VORZUGSMASSSTAEBE: tuple[str, ...] = ("1:1", "1:2", "1:5", "1:10", "1:20", "1:50", "1:100",
                                      "2:1", "5:1", "10:1", "20:1", "50:1")

# Plan-Art → Ist-Art (Entscheidung 1). Eine Plan-Art, die hier fehlt, ist ein Mangel, kein stilles Weglassen.
IST_ART: dict[str, str] = {
    "laenge": "laenge", "lage": "laenge", "tiefe": "laenge", "abstand": "laenge", "paarabstand": "laenge",
    "fase": "laenge", "durchmesser": "durchmesser", "radius": "radius", "winkel": "winkel",
}
_MASSQUELLEN = ("modell", "neu")
_RASTER = 0.05  # mm, Knotenabstand des Maßgraphen (Entscheidung 2)


# SolidWorks-Symboltags, wie das Rücklesen sie an Maßen und Rahmen liefert (`bemassen.DURCHMESSER` = <MOD-DIAM>;
# Maximum-Material am Rahmen `<MOD-MMC>`, `anforderungen_setzen.form_lage_setzen`): Tag → Zeichen
_TAGS = {"<MOD-EP>": "Ⓔ", "<MOD-DIAM>": "Ø", "<MOD-MMC>": "Ⓜ"}


def normtext(text: str | None) -> str:
    """Vergleichstext: Symboltags (`<MOD-EP>` → Ⓔ, `<MOD-DIAM>` → Ø, `<MOD-MMC>` → Ⓜ) werden Zeichen, Leerraum wird
    zusammengefasst."""
    text = text or ""
    for tag, zeichen in _TAGS.items():
        text = text.replace(tag, zeichen)
    return " ".join(text.split())


_norm = normtext
_TRENNER = re.compile(r"(?:\s*(?:\r?\n|\s–(?=\s|$)))+\s*")
TRENNER = " – "


def angabentext(text: str | None) -> str:
    """Vergleichstext einer Bohrungsangabe (Runde D/E): Zeilenumbruch (auch CRLF), „ – “ und ein Strich am Zeilenende
    sind derselbe Trenner und werden `TRENNER` – die dreizeilige Form „2 × Ø8 H7 Ⓔ“ / „15 tief“ / „Fase …“ gleicht
    „2 × Ø8 H7 Ⓔ – 15 tief“ / „Fase …“; mehrere Trenner hintereinander sind einer. Ein fehlender Trenner („2 × Ø8 H7 Ⓔ
    15 tief“) ist ein Unterschied (Runde E: vorher galt jeder Trenner als Leerraum). Leerraum in den Abschnitten wird
    zusammengefasst, Symboltags werden Zeichen (`normtext`)."""
    return TRENNER.join(t for t in (normtext(a) for a in _TRENNER.split(" " + (text or "") + " ")) if t)


_WERT_TOL = 0.005 + 1e-9  # mm: Werte gelten als gleich, wenn sie auf 0,01 mm übereinstimmen
_TOL_GLEICH = 0.0005      # mm: Abmaße gleich


def _mangel(regeln: list[Regel], id_: str, merkmal: str, text: str) -> dict:
    regel(regeln, id_)                      # unbekannte ID sofort sichtbar (KeyError)
    return {"regel": id_, "merkmal": merkmal, "text": text}


def _pruefung(id_: str, regeln: list[Regel], ids: tuple[str, ...], maengel: list[dict], unpruefbar: str | None = None,
              hinweis: str | None = None, nicht_gelaufen: tuple[str, ...] = ()) -> dict:
    """Gemeinsame Form: harter Mangel → False; nur Hinweismängel oder nicht prüfbar → None; sonst True. `stand` je
    Regel in `ids`: True = gelaufen ohne Befund, False = harter Mangel dieser Regel, None = nicht gelaufen (`unpruefbar`
    betrifft alle, `nicht_gelaufen` nur die genannten IDs) oder nur Hinweisbefund. Eine nicht gelaufene Regel macht `ok`
    None, wenn kein harter Mangel vorliegt."""
    if any(regel(regeln, m["regel"]).art == "hart" for m in maengel):
        ok = False
    elif maengel or unpruefbar or nicht_gelaufen:
        ok = None
    else:
        ok = True
    stand = {}
    for i in ids:
        eigene = [m for m in maengel if m["regel"] == i]
        if eigene and regel(regeln, i).art == "hart":
            stand[i] = False
        elif eigene or unpruefbar or i in nicht_gelaufen:
            stand[i] = None
        else:
            stand[i] = True
    d = {"id": id_, "regeln": list(ids), "stand": stand, "ok": ok, "maengel": maengel}
    text = "; ".join(t for t in (unpruefbar, hinweis) if t)
    if text:
        d["hinweis"] = text
    return d


def _etikett(art: str, wert: float) -> str:
    return {"durchmesser": "Ø", "radius": "R"}.get(art, "") + zahl(wert) + ("°" if art == "winkel" else "")


def _ohne_huelle(text: str) -> str:
    return normtext(normtext(text).replace("Ⓔ", ""))


def _zusatz_ok(ist: IstMass, m: Mass) -> bool:
    """Textzusatz exakt nach `normtext`: Ist-Präfix = Plan-Präfix, Ist-Suffix = Plan-Suffix, leer passt nur zu leer.
    Ⓔ bleibt auf beiden Seiten unberücksichtigt, ebenso das Durchmesser- bzw. Radiuszeichen am Ist-Präfix. Die Hülle
    prüft `pruefe_toleranzen` (Z-TOL-2, Task 3)."""
    zeichen = {"durchmesser": "Ø", "radius": "R"}.get(ist.art, "")
    praefix = _ohne_huelle(ist.praefix)
    if zeichen and praefix.endswith(zeichen):
        praefix = praefix[:-len(zeichen)].rstrip()
    return praefix == _ohne_huelle(m.praefix) and _ohne_huelle(ist.suffix) == _ohne_huelle(m.suffix)


def _gleich(a: float | None, b: float | None) -> bool:
    return a is not None and b is not None and abs(a - b) <= _TOL_GLEICH + 1e-9


def _toleranz_ok(ist: IstMass, m: Mass) -> bool:
    t, i = m.toleranz, ist.toleranz
    if t is None:
        return i.typ == "keine"
    if t.passung is not None:
        return i.typ == "passung" and i.passung == t.passung
    return i.typ in ("bilateral", "symmetrisch", "grenz") and _gleich(i.oben, t.oben) and _gleich(i.unten, t.unten)


def _wert_gleich(ist: IstMass, m: Mass) -> bool:
    return abs(ist.wert - m.wert) <= _WERT_TOL


def _abgleich(ist: Ist, plan: list[Mass]) -> tuple[dict[str, IstMass | None], list[IstMass]]:
    """Multimenge je Ist-Art und Wert (auf 0,01 mm), unabhängig von der Ansicht (Entscheidung 1). Ist-Maße in Klammern
    zählen nicht. Die Ist-Maße sind fest nach (Ansicht, Name) sortiert. Je Plan-Maß, in Planreihenfolge, gilt der
    Vorrang: Toleranz und Textzusatz passen, nur Toleranz, nur Zusatz, irgendein freies. Die Plan-Maße kommen in fester
    Reihenfolge dran (zuerst mit Zusatz, dann mit Toleranz, dann der Rest, je nach id), das Ergebnis hängt also nicht
    von der Reihenfolge in Plan oder Ist ab. Die Hülle Ⓔ prüft `pruefe_toleranzen` (Z-TOL-2, Task 3). Ein Hilfsmaß des
    Plans (Gesamtmaß, `Mass.hilfsmass`) nimmt nur ein Ist-Maß in Klammern (Zeichnungsprüfer lauf-6 Kamerahalter,
    05.12.2026). Zweiter Wert: die nicht zugeordneten Ist-Maße ohne Klammern."""
    frei = sorted((m for m in ist.masse if not m.klammer), key=lambda m: (m.ansicht, m.name))
    klammern = sorted((m for m in ist.masse if m.klammer), key=lambda m: (m.ansicht, m.name))
    zuordnung: dict[str, IstMass | None] = {}
    offen = []
    for m in plan:
        if m.quelle in _MASSQUELLEN:
            zuordnung[m.id] = None
            if m.art in IST_ART:
                offen.append(m)
    offen.sort(key=lambda m: (0 if normtext(m.praefix) or normtext(m.suffix) else 1 if m.toleranz is not None else 2, m.id))
    vorrang = (lambda c, m: _toleranz_ok(c, m) and _zusatz_ok(c, m), _toleranz_ok, _zusatz_ok, lambda c, m: True)
    for passt in vorrang:
        for m in offen:
            if zuordnung[m.id] is not None:
                continue
            vorrat = klammern if m.hilfsmass else frei
            treffer = next((c for c in vorrat if c.art == IST_ART[m.art] and _wert_gleich(c, m) and passt(c, m)), None)
            if treffer is not None:
                zuordnung[m.id] = treffer
                vorrat.remove(treffer)
    return zuordnung, frei


def zuordnen(ist: Ist, plan: list[Mass]) -> dict[str, IstMass | None]:
    """Je Plan-ID (Quelle modell/neu) das zugeordnete Ist-Maß, None wenn keines gezeichnet ist (oder die Art unbekannt)."""
    return _abgleich(ist, plan)[0]


def _erste_zeile(text: str) -> str:
    return (text or "").strip().splitlines()[0].strip() if (text or "").strip() else ""


def pruefe_vollstaendig(ist: Ist, plan: list[Mass], regeln: list[Regel]) -> dict:
    """Z-VOLL-1 (fehlt, Zusatz fehlt, Art unbekannt), Z-VOLL-2 (doppelt, überzählig)."""
    maengel: list[dict] = []
    zuordnung, uebrig = _abgleich(ist, plan)
    geplant = [m for m in plan if m.quelle in _MASSQUELLEN and m.art in IST_ART]
    for m in plan:
        if m.quelle in _MASSQUELLEN:
            if m.art not in IST_ART:
                maengel.append(_mangel(regeln, "Z-VOLL-1", m.merkmal, f"Art {m.art} nicht prüfbar"))
                continue
            etikett = _etikett(IST_ART[m.art], m.wert)
            treffer = zuordnung[m.id]
            if treffer is None and m.hilfsmass:   # Gesamtmaß einer Achse (Zeichnungsprüfer lauf-6 Kamerahalter)
                achse = "xyz"[m.geometrie["modellachse"]] if m.geometrie else "?"
                maengel.append(_mangel(regeln, "Z-VOLL-1", m.merkmal,
                                       f"fehlt: Gesamtmaß {achse} {etikett} als Hilfsmaß in Klammern ({m.merkmal})"))
            elif treffer is None:
                maengel.append(_mangel(regeln, "Z-VOLL-1", m.merkmal, f"fehlt: {etikett} ({m.merkmal})"))
            elif not _zusatz_ok(treffer, m):
                maengel.append(_mangel(regeln, "Z-VOLL-1", m.merkmal,
                                       f"Zusatz fehlt: {m.praefix}{etikett}{m.suffix}".strip()))
        elif m.quelle not in ("angabe", "rauheit", "form_lage", "bezug"):
            maengel.append(_mangel(regeln, "Z-VOLL-1", m.merkmal, f"Quelle {m.quelle} nicht prüfbar"))
    for m in uebrig:
        wort = "doppelt" if any(IST_ART[g.art] == m.art and _wert_gleich(m, g) for g in geplant) else "überzählig"
        maengel.append(_mangel(regeln, "Z-VOLL-2", m.name, f"{wort}: {_etikett(m.art, m.wert)}"))
    maengel += [m for m in _angaben_abgleich(ist, plan, regeln) if m["regel"].startswith("Z-VOLL")]
    return _pruefung("vollstaendig", regeln, ("Z-VOLL-1", "Z-VOLL-2"), maengel)


_OE_ZAHL = re.compile(r"(.*?Ø\d+(?:,\d+)?)(.*)")


def _toleranz_teil(text: str) -> tuple[str, str]:
    """(Angabe ohne Toleranz, Toleranz) nach `angabentext`: die Toleranz steht im ersten Abschnitt hinter dem Ø
    („2 × Ø8 H7 Ⓔ – 15 tief“ → („2 × Ø8 – 15 tief“, „H7 Ⓔ“), `bohrungsangabe`); ohne Ø (Gewinde) ist sie leer."""
    kopf, _, rest = text.partition(TRENNER)
    t = _OE_ZAHL.fullmatch(kopf)
    if t is None:
        return text, ""
    return TRENNER.join(x for x in (t.group(1), rest) if x), t.group(2).strip()


def _angabe_abweichung(regeln: list[Regel], m: Mass, ist_text: str, soll_text: str) -> dict:
    """Eine Notiz am Merkmal mit anderem Text: nur die Toleranz anders → Regel der Toleranz (Z-TOL-1; ohne Toleranz im
    Plan Z-TOL-3 bzw. Z-TOL-2 für ein bloßes Ⓔ), sonst Z-VOLL-1 „weicht ab“ (auch ein Rest hinter dem Plantext, M4)."""
    (b_ist, t_ist), (b_soll, t_soll) = _toleranz_teil(ist_text), _toleranz_teil(soll_text)
    if b_ist != b_soll:
        return _mangel(regeln, "Z-VOLL-1", m.merkmal, f"weicht ab: Angabe {ist_text} statt {soll_text}")
    regel_id = "Z-TOL-1" if t_soll else "Z-TOL-2" if t_ist == "Ⓔ" else "Z-TOL-3"
    return _mangel(regeln, regel_id, m.merkmal, f"weicht ab: Angabe {b_ist.split(TRENNER)[0]} – Toleranz "
                                               f"{t_ist or 'keine'} statt {t_soll or 'keine'} ({m.merkmal})")


def _angaben_abgleich(ist: Ist, plan: list[Mass], regeln: list[Regel]) -> list[dict]:
    """Plan-Angaben (Bohrungen, Gewinde) gegen die Notizen, je Merkmal der Hinweislinie (Gesamtreview I3; wie
    `_angaben_je_art`): Text nach `angabentext` gleich (ein Rest dahinter zählt, M4). Pass 1: Notiz mit genau dem
    Merkmal, Pass 2: an einer Kante zwischen mehreren Merkmalen („st/g1“), Pass 3: Notiz ohne Merkmal mit gleichem
    Text – sie deckt den Eintrag, ist aber ein Mangel RUECKLESEN_UNVOLLSTAENDIG (ohne angehängte Kante nicht prüfbar,
    nie still passend). Danach: eine übrige Notiz am Merkmal ist „weicht ab“ (`_angabe_abweichung`: nur die Toleranz
    anders → Z-TOL-1), sonst fehlt die Angabe (Z-VOLL-1). Übrige Notizen mit dem Text einer Plan-Angabe sind doppelt
    bzw. stehen am falschen Merkmal (Z-VOLL-2). Liefert Mängel der Regeln Z-VOLL-1/2 und Z-TOL-1/2/3; die
    Prüfungen nehmen je ihre Regeln."""
    maengel = []
    notizen = [(a, angabentext(a.text)) for a in ist.angaben if a.art == "hinweis"]
    frei = list(range(len(notizen)))
    offen, texte = [], {}
    for m in plan:
        if m.quelle != "angabe":
            continue
        text = angabentext(m.text)
        if not text:
            maengel.append(_mangel(regeln, "Z-VOLL-1", m.merkmal, f"Angabe ohne Text: {m.merkmal}"))
            continue
        offen.append((m, text))
        texte.setdefault(text, []).append(m.merkmal)
    for durchgang in (lambda a, m: a.merkmal == m.merkmal, lambda a, m: m.merkmal in _kandidaten(a),
                      lambda a, m: a.merkmal is None):
        rest = []
        for m, text in offen:
            treffer = next((i for i in frei if notizen[i][1] == text and durchgang(notizen[i][0], m)), None)
            if treffer is None:
                rest.append((m, text))
                continue
            frei.remove(treffer)
            if notizen[treffer][0].merkmal is None:
                maengel.append(_mangel(regeln, "Z-VOLL-1", m.merkmal,
                                       f"RUECKLESEN_UNVOLLSTAENDIG: Angabe {_erste_zeile(m.text)} ohne angehängte Kante "
                                       f"– Merkmal {m.merkmal} nicht prüfbar"))
        offen = rest
    for m, text in offen:
        nah = next((i for i in frei if m.merkmal in _kandidaten(notizen[i][0])), None)
        if nah is None:
            maengel.append(_mangel(regeln, "Z-VOLL-1", m.merkmal, f"fehlt: Angabe {_erste_zeile(m.text)}"))
        else:
            frei.remove(nah)
            maengel.append(_angabe_abweichung(regeln, m, notizen[nah][1], text))
    for i in frei:
        a, text = notizen[i]
        if text not in texte:
            continue
        soll = texte[text]
        wo = "" if a.merkmal is None or set(_kandidaten(a)) & set(soll) else f" an {a.merkmal} statt {'/'.join(soll)}"
        wort = "überzählig" if wo else "doppelt"
        maengel.append(_mangel(regeln, "Z-VOLL-2", a.merkmal or "angabe",
                               wort + f": Angabe {text.split(TRENNER)[0]}{wo}"))
    return maengel


def _cluster(koordinaten: list[float]) -> list[tuple[float, float]]:
    """Sortierte Koordinaten zu Knoten (von, bis), Complete-Linkage: ein Knoten reicht höchstens 0,05 mm über seinen
    kleinsten Wert hinaus."""
    knoten: list[list[float]] = []
    for x in sorted(koordinaten):
        if knoten and x - knoten[-1][0] <= _RASTER + 1e-9:
            knoten[-1][1] = x
        else:
            knoten.append([x, x])
    return [(a, b) for a, b in knoten]


def _knoten(knoten: list[tuple[float, float]], x: float) -> int:
    return next(i for i, (a, b) in enumerate(knoten) if a <= x <= b)


def pruefe_ueberbestimmt(ist: Ist, regeln: list[Regel]) -> dict:
    """Z-UEB-1: je (Ansicht, Richtung) bilden die linearen Maße ohne Klammer einen Graphen über die Bezugskoordinaten
    (auf 0,05 mm gerundet). Eine Kante, die zwei schon verbundene Knoten verbindet, schließt einen Zyklus. Maße
    verschiedener Ansichten gelten als unabhängig (bekannte Grenze, Entscheidung 2)."""
    gruppen: dict[tuple, list[IstMass]] = {}
    ohne_punkte = 0
    for m in ist.masse:
        if m.art != "laenge" or m.klammer:
            continue
        if m.richtung not in ("h", "v") or m.punkte is None:
            ohne_punkte += 1
            continue
        gruppen.setdefault((m.ansicht, m.richtung), []).append(m)
    maengel = []
    for (ansicht, richtung), masse in gruppen.items():
        i = 0 if richtung == "h" else 1
        knoten = _cluster([p[i] for m in masse for p in m.punkte])
        vater: dict[int, int] = {}

        def wurzel(x):
            while vater.setdefault(x, x) != x:
                vater[x] = vater[vater[x]]
                x = vater[x]
            return x

        gesehen: set[frozenset] = set()
        for m in masse:
            a, b = (_knoten(knoten, p[i]) for p in m.punkte)
            kante = frozenset((a, b))
            if a == b or kante in gesehen:      # gleiches Knotenpaar: Doppelmaß, das meldet nur Z-VOLL-2
                continue
            gesehen.add(kante)
            wa, wb = wurzel(a), wurzel(b)
            if wa == wb:
                art = "waagrecht" if richtung == "h" else "senkrecht"
                maengel.append(_mangel(regeln, "Z-UEB-1", m.name,
                                       f"Maßkette geschlossen: {zahl(m.wert)} ({ansicht}, {art}) – Hilfsmaß in Klammern setzen"))
            else:
                vater[wa] = wb
    unpruefbar = f"{ohne_punkte} lineare Maße ohne Richtung oder Bezugspunkte nicht prüfbar" if ohne_punkte else None
    return _pruefung("ueberbestimmt", regeln, ("Z-UEB-1",), maengel, unpruefbar=unpruefbar,
                     hinweis="Maße verschiedener Ansichten gelten als unabhängig; zufällig zusammenfallende Koordinaten "
                             "verschiedener Merkmale (0–20, 20–50, 0–50) bleiben ein möglicher Fehlalarm")


def pruefe_ansichten(ist: Ist, regeln: list[Regel], pdf_texte: list[tuple[str, tuple]] | None = None) -> dict:
    """Z-ANS-1 (Maß an verdeckter Kante), Z-ANS-2 (Schnitt ohne oder mit doppelter Bezeichnung), Z-ANS-3 (Einzelheit: Maßstab fehlt oder
    nicht aus der Vorzugsreihe; Beschriftung im PDF „DETAIL Z“, wenn vergrößert, sonst „AUSSCHNITT Z“, Nutzer
    28.11.2026, `blatt.einzelheit_wort`). Lineare Maße mit `verdeckt None` sind nicht prüfbar; ohne PDF ist die
    Beschriftung nicht geprüft (Hinweis)."""
    maengel, unbekannt, ohne_pdf, ohne_daten = [], 0, False, []
    pdf_text = normtext(" ".join(t for t, _ in pdf_texte)) if pdf_texte is not None else None
    for m in ist.masse:
        if m.verdeckt is True:
            maengel.append(_mangel(regeln, "Z-ANS-1", m.name,
                                   f"Maß {zahl(m.wert)} an verdeckter Kante oder ohne sichtbaren Bezug ({m.ansicht})"))
        elif m.verdeckt is None and m.art == "laenge":
            unbekannt += 1
    bezeichnungen: dict[str, str] = {}
    for a in ist.ansichten:
        if a.art == "schnitt" and not _norm(a.beschriftung):
            maengel.append(_mangel(regeln, "Z-ANS-2", a.name, f"Schnittansicht {a.name} ohne Bezeichnung"))
        elif a.art == "schnitt":   # Gesamtreview (a): zwei Schnitte mit gleicher Bezeichnung sind nicht zu unterscheiden
            if (erste := bezeichnungen.setdefault(_norm(a.beschriftung), a.name)) != a.name:
                maengel.append(_mangel(regeln, "Z-ANS-2", a.name, f"Schnittbezeichnung doppelt: „{_norm(a.beschriftung)}“ "
                                                                  f"an {erste} und {a.name}"))
        if a.art == "einzelheit":
            massstab = re.sub(r"\s+", "", a.massstab or "")
            if not massstab:
                maengel.append(_mangel(regeln, "Z-ANS-3", a.name, f"Einzelheit {a.name} ohne Maßstab"))
            elif massstab not in VORZUGSMASSSTAEBE:
                maengel.append(_mangel(regeln, "Z-ANS-3", a.name,
                                       f"Einzelheit {a.name}: Maßstab {massstab} nicht aus der Vorzugsreihe"))
            if not (massstab and _norm(a.beschriftung) and re.sub(r"\s+", "", ist.massstab or "")):
                ohne_daten.append(a.name)   # Buchstabe oder Maßstab nicht gelesen: nicht still
            else:
                soll = f"{einzelheit_wort(ist.massstab, massstab)} {_norm(a.beschriftung)}"
                if pdf_text is None:
                    ohne_pdf = True
                elif normtext(soll) not in pdf_text:
                    maengel.append(_mangel(regeln, "Z-ANS-3", a.name,
                                           f"Einzelheit {a.name} ({massstab} auf Blatt {ist.massstab}): Beschriftung "
                                           f"„{soll}“ fehlt im PDF"))
    unpruefbar = f"{unbekannt} lineare Maße: Sichtbarkeit nicht ermittelt (verdeckt unbekannt)" if unbekannt else None
    hinweise = ["Beschriftung der Einzelheit (DETAIL/AUSSCHNITT) nicht geprüft – kein PDF"] if ohne_pdf else []
    hinweise += [f"Beschriftung der Einzelheit {n} nicht geprüft – Buchstabe oder Maßstab nicht gelesen"
                 for n in ohne_daten]
    hinweis = "; ".join(hinweise) or None
    # Z-ANS-3 ist nur True, wenn auch die Beschriftung geprüft wurde (kein PDF / Daten nicht gelesen: nicht gelaufen)
    return _pruefung("ansichten", regeln, ("Z-ANS-1", "Z-ANS-2", "Z-ANS-3"), maengel, unpruefbar=unpruefbar,
                     hinweis=hinweis, nicht_gelaufen=("Z-ANS-3",) if ohne_pdf or ohne_daten else ())


def pruefe_drehteil(ist: Ist, plan: list[Mass], regeln: list[Regel]) -> dict:
    """Z-DRE-1: An jedem Durchmessermaß eines Drehteils steht „Ø“ im Präfix. Drehteil = der Plan hat Maße aus dem
    Rotationsprofil (Quelle neu; Lagemaße eines Frästeils mit `geometrie.modellachse` zählen nicht, Plan 2026-12-04)."""
    if not any(m.quelle == "neu" and not kantenmass(m) for m in plan):
        return _pruefung("drehteil", regeln, ("Z-DRE-1",), [], unpruefbar="kein Drehteil")
    maengel = [_mangel(regeln, "Z-DRE-1", m.name, f"Ø-Zeichen fehlt am Durchmesser {zahl(m.wert)} ({m.ansicht})")
               for m in ist.masse if m.art == "durchmesser" and "Ø" not in normtext(m.praefix)]
    return _pruefung("drehteil", regeln, ("Z-DRE-1",), maengel)


_GEWINDE = re.compile(r"\bM\d+(?:[.,]\d+)?")


def pruefe_gewinde(ist: Ist, plan: list[Mass], regeln: list[Regel], spec: dict | None = None) -> dict:
    """Z-GEW-1: Jede Plan-Angabe eines Gewindes (Text beginnt mit M<Zahl> oder enthält „× M<Zahl>“) hat eine Notiz mit
    Bezeichnung und „tief“ (bei Durchgangsgewinde im Plan „durch“). Gesucht wird zuerst an der Hinweislinie des
    Merkmals (Gesamtreview I3), dann unter den Notizen ohne Merkmal (die fehlende Kante meldet „vollständig“).
    Mit `spec` (Plan 2026-12-04 Punkt 3): weicht die Bohrtiefe (`tiefe`) von der Gewindetiefe ab, muss die Notiz die
    Kernloch-Zeile tragen („Kernloch 16 tief“) – das Soll kommt aus der Spec, nicht aus dem Plantext."""
    angaben = [a for a in ist.angaben if a.art == "hinweis"]
    maengel, gefunden = [], False
    param = (spec or {}).get("parameter", {})
    features = {f.get("id"): f for f in (spec or {}).get("features", [])}
    for m in plan:
        text = angabentext(m.text) if m.quelle == "angabe" else ""
        treffer = _GEWINDE.search(text)
        if not treffer or not (text.startswith("M") or "× M" in text):
            continue
        gefunden = True
        bezeichnung, anfang = treffer.group(), text[:treffer.end()]
        wort = "durch" if "durch" in text and "tief" not in text else "tief"
        kandidaten = ([a for a in angaben if m.merkmal in _kandidaten(a)]
                      or [a for a in angaben if a.merkmal is None])
        notiz = next((n for n in (angabentext(a.text) for a in kandidaten) if n.startswith(anfang)), None)
        if notiz is None:
            maengel.append(_mangel(regeln, "Z-GEW-1", m.merkmal, f"Gewinde {bezeichnung}: keine Angabe gezeichnet"))
        elif wort not in notiz:
            maengel.append(_mangel(regeln, "Z-GEW-1", m.merkmal, f"Gewinde {bezeichnung}: Angabe ohne „{wort}“"))
        elif (kernloch := kernlochzeile(features.get(m.merkmal) or {}, param)) is not None \
                and angabentext(kernloch) not in notiz:
            maengel.append(_mangel(regeln, "Z-GEW-1", m.merkmal,
                                   f"Gewinde {bezeichnung}: Bohrtiefe fehlt („{kernloch}“)"))
    return _pruefung("gewinde", regeln, ("Z-GEW-1",), maengel, unpruefbar=None if gefunden else "kein Gewinde")


# --- Toleranzen und Anforderungen (Task 3) -----------------------------------------------------------------------------------

def _tol_text(i: IstToleranz) -> str:
    if i.typ == "keine":
        return "keine Toleranz"
    if i.typ == "passung":
        return i.passung or "Passung ohne Angabe"
    if i.oben is None or i.unten is None:
        return i.typ
    return toleranztext(Toleranz(None, i.oben, i.unten, False))


def _soll_text(m: Mass) -> str:
    t = m.toleranz
    return t.passung if t.passung else _tol_text(IstToleranz("bilateral", None, t.oben, t.unten))


def _traegt_huelle(c: IstMass) -> bool:
    return "Ⓔ" in normtext(f"{c.praefix} {c.suffix}")


def _huelle_plan(m: Mass) -> bool:
    return m.toleranz is not None and m.toleranz.huelle


def _fl_text(symbol: str, wert: str, bezug: tuple[str, ...]) -> str:
    return f"{symbol} {wert}" + (f" zu {'/'.join(bezug)}" if bezug else "")


_ANGABEN_REGEL = {"rauheit": "Z-TOL-4", "form_lage": "Z-TOL-5", "bezug": "Z-TOL-6"}   # Plan-Quelle → Regel


def _soll_anzahl(m: Mass, anzahl: dict[str, int] | None) -> int | None:
    """Instanzen des Merkmals (Form/Lage: „n ד über dem Rahmen, Task 4b); None: nicht verglichen."""
    return None if anzahl is None else int(anzahl.get(m.merkmal, 1))


def _inhalt_plan(m: Mass, anzahl: dict[str, int] | None = None) -> tuple:
    if m.quelle == "form_lage":
        wert = m.text + (" <MOD-MMC>" if m.form_lage.mmr else "")
        n = _soll_anzahl(m, anzahl)
        return (m.form_lage.symbol, normtext(wert), tuple(m.form_lage.bezug)) + (() if n is None else (n,))
    return (normtext(m.text),)


def _inhalt_ist(art: str, a, mit_anzahl: bool = False) -> tuple:
    if art == "form_lage":
        return (a.symbol or "", normtext(a.wert), tuple(a.bezug)) + ((a.anzahl or 1,) if mit_anzahl else ())
    return (normtext(a.text),)


def _mal(n: int | None) -> str:
    return f"{n} × " if n and n > 1 else ""


def _text_plan(m: Mass, anzahl: dict[str, int] | None = None) -> str:
    if m.quelle == "rauheit":
        return f"Rauheit {m.text}"
    if m.quelle == "form_lage":
        wert = m.text + (" Ⓜ" if m.form_lage.mmr else "")
        return "Form/Lage " + _mal(_soll_anzahl(m, anzahl)) + _fl_text(m.form_lage.art, wert, tuple(m.form_lage.bezug))
    return f"Bezug {m.text}"


def _text_ist(art: str, a) -> str:
    if art == "rauheit":
        return f"Rauheit {normtext(a.text)}"
    if art == "form_lage":
        return "Form/Lage " + _mal(a.anzahl) + _fl_text(a.symbol or "?", normtext(a.wert), tuple(a.bezug))
    return f"Bezug {normtext(a.text)}"


OHNE_MERKMAL = "ohne Merkmal"   # Feld `merkmal` eines Mangels an einer Angabe, deren Merkmal das Rücklesen nicht kennt


def _kandidaten(a: IstAngabe) -> tuple[str, ...]:
    """Merkmale, die eine Angabe decken darf: ihr Merkmal, bei einer Kante zwischen mehreren Merkmalen
    (`merkmale_zuordnen`: „st/t1“) jedes davon; ohne Merkmal keines (Review 4b, I1/I2: None ist nie ein Joker)."""
    return tuple(a.merkmal.split("/")) if a.merkmal else ()


def _angaben_je_art(ist: Ist, plan: list[Mass], regeln: list[Regel],
                    anzahl: dict[str, int] | None = None) -> list[dict]:
    """Rauheit, Form/Lage und Bezüge des Plans gegen `ist.angaben`, je Merkmal und Inhalt als Multimenge (Art, Text bzw.
    Symbol + Wert + Bezug). Pass 1: Angabe mit genau dem Merkmal des Plan-Eintrags; Pass 2: Angabe an einer Kante
    zwischen mehreren Merkmalen („st/t1“), deren eines das Merkmal ist – sie deckt genau einen Eintrag. Eine Angabe
    ohne Merkmal deckt keinen (Review 4b, I1/I2). Danach gilt ein übrig gebliebener Ist-Eintrag eines passenden
    Merkmals (Form/Lage: gleiches Symbol; Bezüge: nie) als „weicht ab“, sonst „fehlt“. Was dann noch übrig ist, ist
    überzählig, immer ein harter Mangel der Art (keine Anforderung ohne Funktion; ohne Merkmal: nicht zuordenbar).
    `anzahl` (Merkmal → Instanzen, `anforderungen_setzen.instanzen`; Task 4b): bei Form/Lage gehört „n ד über dem
    Rahmen zum Inhalt; None: nicht verglichen."""
    maengel = []
    for art, regel_id in _ANGABEN_REGEL.items():
        frei = [a for a in ist.angaben if a.art == art]
        offen = [m for m in plan if m.quelle == art]
        for genau in (True, False):
            rest = []
            for m in offen:
                treffer = next((a for a in frei if _inhalt_ist(art, a, anzahl is not None) == _inhalt_plan(m, anzahl)
                                and (a.merkmal == m.merkmal if genau else m.merkmal in _kandidaten(a))), None)
                if treffer is None:
                    rest.append(m)
                else:
                    frei.remove(treffer)
            offen = rest
        for m in offen:
            nah = None if art == "bezug" else next(
                (a for a in frei if m.merkmal in _kandidaten(a)
                 and (art != "form_lage" or (a.symbol or "") == m.form_lage.symbol)), None)
            if nah is None:
                maengel.append(_mangel(regeln, regel_id, m.merkmal, f"fehlt: {_text_plan(m, anzahl)} ({m.merkmal})"))
            else:
                frei.remove(nah)
                maengel.append(_mangel(regeln, regel_id, m.merkmal,
                                       f"weicht ab: {_text_ist(art, nah)} statt {_text_plan(m, anzahl)} ({m.merkmal})"))
        for a in frei:
            merkmal = a.merkmal or OHNE_MERKMAL
            zusatz = f"{OHNE_MERKMAL}, nicht zuordenbar" if a.merkmal is None else a.merkmal
            maengel.append(_mangel(regeln, regel_id, merkmal, f"überzählig: {_text_ist(art, a)} ({zusatz})"))
    return maengel


def pruefe_toleranzen(ist: Ist, plan: list[Mass], regeln: list[Regel], anzahl: dict[str, int] | None = None) -> dict:
    """Z-TOL-1 (Passung oder Abmaße weichen ab, Ⓔ fehlt am Passmaß), Z-TOL-2 (Ⓔ an einem Maß ohne Passung), Z-TOL-3
    (Toleranz ohne Funktion), Z-TOL-4/5/6 (Rauheit, Form/Lage, Bezüge). Maße ohne zugeordnetes Ist-Maß meldet
    `pruefe_vollstaendig`. `anzahl`: Instanzen je Merkmal für „n ד über dem Rahmen (Z-TOL-5; `bewerte` gibt sie
    immer mit)."""
    maengel = []
    zuordnung = zuordnen(ist, plan)
    for m in plan:
        c = zuordnung.get(m.id)
        if m.quelle not in _MASSQUELLEN or c is None:
            continue
        etikett = _etikett(c.art, m.wert)
        if m.toleranz is None:
            if c.toleranz.typ != "keine":
                maengel.append(_mangel(regeln, "Z-TOL-3", m.merkmal,
                                       f"{etikett}: Toleranz {_tol_text(c.toleranz)} ohne Funktion im Plan"))
        else:
            if not _toleranz_ok(c, m):
                maengel.append(_mangel(regeln, "Z-TOL-1", m.merkmal,
                                       f"{etikett}: Toleranz {_tol_text(c.toleranz)} statt {_soll_text(m)}"))
            if m.toleranz.huelle and not _traegt_huelle(c):
                maengel.append(_mangel(regeln, "Z-TOL-1", m.merkmal, f"{etikett}: Ⓔ fehlt an {_soll_text(m)}"))
        if _traegt_huelle(c) and not _huelle_plan(m):
            maengel.append(_mangel(regeln, "Z-TOL-2", m.merkmal, f"{etikett}: Ⓔ an einem Maß ohne Passung"))
    mehr = _angaben_je_art(ist, plan, regeln, anzahl)
    mehr += [m for m in _angaben_abgleich(ist, plan, regeln) if m["regel"].startswith("Z-TOL")]  # Bohrungsangaben
    return _pruefung("toleranzen", regeln, ("Z-TOL-1", "Z-TOL-2", "Z-TOL-3", "Z-TOL-4", "Z-TOL-5", "Z-TOL-6"),
                     maengel + mehr)


# --- Sammelangaben, Schriftfeld, Lesbarkeit -------------------------------------------------------------------------------

_SAM_IDS = tuple(f"Z-SAM-{i}" for i in range(1, 9))   # Regeln der Prüfung „sammelangaben“ (Z-SAM-8 seit 29.11.2026)
_BS = "[-–−‑]"   # Bindestrich, Gedankenstrich, Minus, geschützter Bindestrich
# „2768 mK“, „2768-mK“, „2768-m-K“, „2768-1 mK“, „2768 – mK“, „2768-1:1989 – mK“; nicht „2768-1:1989 – m“, nicht die
# Kurzform „2768-m“ (Nutzer 28.11.2026), nicht „… m Kanten“
_ISO_2768_K = re.compile(rf"2768(?:\s*{_BS}\s*\d?(?::\d{{4}})?)?\s*{_BS}?\s*[fmcv]?\s*{_BS}?\s*K\b", re.I)


_LAGE_TOL_MM = 1.0   # Lage einer Sammelnotiz: Ankerpunkt im Band, ±1 mm


def _hinweise_im_pdf(spec: dict, regeln: list[Regel], pdf_texte: list[tuple[str, tuple]] | None,
                     satz: fs.Formatsatz, format_: str) -> tuple[list[dict], str | None]:
    """Z-SAM-8 (Nutzer 29.11.2026): jeder Zeichnungshinweis steht im PDF (Text normalisiert, über Zeilen hinweg); als
    Notiz über dem Firmen-Schriftfeld zudem jede Zeile im Hinweisband (`sammelfeld.hinweise_pruefen`). Ohne PDF: nicht
    geprüft (Grund), nie bestanden."""
    hinweise = zeichnungshinweise(spec)
    if not hinweise:
        return [], None
    if pdf_texte is None:
        return [], "Zeichnungshinweise nicht geprüft – kein PDF"
    alle = normtext(" ".join(t for t, _ in pdf_texte))
    maengel = [_mangel(regeln, "Z-SAM-8", "zeichnungshinweis", f"fehlt im PDF: {h}") for h in hinweise
               if normtext(h) not in alle]
    if satz.sammel_in_feldern and format_ in FORMATE:
        notiz = hinweis_zeilen(hinweise_als_notiz(spec), satz)
        for m in hinweise_pruefen(pdf_texte, notiz, hinweisband(format_, satz, notiz)):
            if m.startswith("ZEICHNUNGSHINWEIS_UEBERLAUF"):
                maengel.append(_mangel(regeln, "Z-SAM-8", "zeichnungshinweis", m.partition(": ")[2]))
    return maengel, None


def sammelband_der_spec(format_: str, spec: dict) -> tuple[float, float, float, float] | None:
    """Band der Sammelangaben über dem Schriftfeld wie beim Zeichnen (`sammelfeld.sammelband`, Höhe wie
    `zeichnen.sammelhoehe_mm`); None bei unbekanntem Format."""
    if format_ not in FORMATE:
        return None
    return sammelband(format_, sammel_zeilenzahl(sammelangaben(spec)) * SAMMEL_ZEILE_MM)


def _im_band(lage: tuple[float, float], band: tuple[float, float, float, float]) -> bool:
    x, y = lage
    return (band[0] - _LAGE_TOL_MM <= x <= band[2] + _LAGE_TOL_MM
            and band[1] - _LAGE_TOL_MM <= y <= band[3] + _LAGE_TOL_MM)


def sammelrauheit_symbole(ist: Ist, spec: dict, satz: fs.Formatsatz = fs.SW_STANDARD) -> list[IstAngabe]:
    """Rauheitssymbole des Rauheitsfelds (Nutzer 28.11.2026): ohne angehängte Kante, ohne Merkmal, Lage (Spitze) im
    Band über dem Schriftfeld. Sie sind die Sammelrauheit (Z-SAM-7), keine Merkmalsrauheit; ein freies Symbol außerhalb
    des Bands oder ohne Lage bleibt eine Rauheit ohne Merkmal (Z-TOL-4). Formatsatz mit Feldern (krampe): kein Band,
    die Sammelrauheit steht im Feld „Oberfläche (allg.)“ – jedes freie Symbol ist eine Rauheit ohne Merkmal."""
    band = sammelband_der_spec(ist.format_, spec)
    if band is None or satz.sammel_in_feldern:
        return []
    return [a for a in ist.angaben if a.art == "rauheit" and not a.features and a.merkmal is None
            and a.lage is not None and _im_band(a.lage, band)]


def ohne_sammelrauheit(ist: Ist, spec: dict, satz: fs.Formatsatz = fs.SW_STANDARD) -> Ist:
    """Ist ohne die Symbole des Rauheitsfelds (`sammelrauheit_symbole`): Eingabe der Merkmalsprüfung Z-TOL-4."""
    sammel = {id(a) for a in sammelrauheit_symbole(ist, spec, satz)}
    return replace(ist, angaben=tuple(a for a in ist.angaben if id(a) not in sammel))


def _sammel_lage(ist: Ist, spec: dict, regeln: list[Regel]) -> tuple[list[dict], str | None]:
    """Gesamtreview (c): jede Notiz, die eine Zeile der Sammelangaben oder den Hinweis des Rauheitsfelds trägt, steht
    mit ihrem Ankerpunkt (`IstAngabe.lage`, linke obere Ecke) im Band über dem Schriftfeld (`sammelband_der_spec`).
    Sonst ein Mangel der Regel ihrer ersten Zeile (Z-SAM-1, …; der Hinweis der Sammelrauheit Z-SAM-7: nahe dem
    Schriftfeld). Ohne Lage oder ohne bekanntes Format: nicht geprüft (Grund)."""
    zeilen = [normtext(z) for z in sammelangaben(spec)]
    band = sammelband_der_spec(ist.format_, spec)
    maengel, ohne_lage = [], 0
    for a in ist.angaben:
        if a.art != "hinweis":
            continue
        text = normtext(a.text)
        treffer = [i for i, z in enumerate(zeilen) if z in text]
        rauheit = normtext(SAMMEL_RAUHEIT_HINWEIS) in text
        if not treffer and not rauheit:
            continue
        if band is None:
            return [], f"Format {ist.format_} unbekannt: Lage der Sammelangaben nicht geprüft"
        if a.lage is None:
            ohne_lage += 1
            continue
        if not _im_band(a.lage, band):
            regel_id = sammel_regeln(spec)[treffer[0]] if treffer else "Z-SAM-7"
            erste = (a.text or "").strip().splitlines()[0].strip()
            maengel.append(_mangel(regeln, regel_id, "sammelangabe",
                                   f"außerhalb des Bands: „{erste}“ bei ({a.lage[0]:.0f}, {a.lage[1]:.0f}) mm, Band "
                                   f"({band[0]:.0f}, {band[1]:.0f})–({band[2]:.0f}, {band[3]:.0f}) mm"))
    grund = f"Lage von {ohne_lage} Sammelnotiz(en) nicht gelesen: nicht geprüft" if ohne_lage else None
    return maengel, grund


def _sammelrauheit(ist: Ist, spec: dict, alle: str, regeln: list[Regel]) -> list[dict]:
    """Z-SAM-7 (Nutzer 28.11.2026): genau ein Rauheitssymbol im Rauheitsfeld (`sammelrauheit_symbole`) mit Feld a
    `SAMMEL_RAUHEIT`, dazu der Hinweis „Alle Flächen ohne andere Angabe“. Die Textzeile „Oberflächen ohne Angabe: Ra 3,2“
    (bis 28.11.) genügt nicht mehr."""
    maengel = []
    soll = normtext(SAMMEL_RAUHEIT)
    symbole = [normtext(a.text) for a in sammelrauheit_symbole(ist, spec)]
    if not symbole:
        maengel.append(_mangel(regeln, "Z-SAM-7", "sammelangabe",
                               f"fehlt: Rauheitssymbol {SAMMEL_RAUHEIT} im Rauheitsfeld über dem Schriftfeld"))
    elif soll not in symbole:
        maengel.append(_mangel(regeln, "Z-SAM-7", "sammelangabe",
                               f"weicht ab: Rauheitssymbol {symbole[0]} statt {SAMMEL_RAUHEIT} im Rauheitsfeld"))
    for s in symbole[1:]:
        maengel.append(_mangel(regeln, "Z-SAM-7", "sammelangabe", f"überzählig: Rauheitssymbol {s} im Rauheitsfeld"))
    if normtext(SAMMEL_RAUHEIT_HINWEIS) not in alle:
        maengel.append(_mangel(regeln, "Z-SAM-7", "sammelangabe", f"fehlt: {SAMMEL_RAUHEIT_HINWEIS}"))
    return maengel


def _ecke(format_: str) -> tuple[float, float] | None:
    """Rechte untere Ecke des Zeichenfelds (Bezug der Felder eines Formatsatzes); None bei unbekanntem Format."""
    if format_ not in FORMATE:
        return None
    _, y0, x1, _ = zeichenfeld(format_)
    return (x1, y0)


_REGEL_AM_ENDE = re.compile(r"\((Z-[A-Z]+-\d+)\)\s*$")


def _feld_maengel(meldungen: list[str], regeln: list[Regel]) -> list[dict]:
    """Meldungen von `formatsatz.felder_pruefen` als Mängel ihrer Regel (in Klammern am Ende), Merkmal = Feld."""
    aus = []
    for m in meldungen:
        rest = m.partition(": ")[2]
        aus.append(_mangel(regeln, _REGEL_AM_ENDE.search(m).group(1), rest.split(" – ")[0], rest))
    return aus


def _sammel_in_feldern(ist: Ist, spec: dict, regeln: list[Regel], satz: fs.Formatsatz,
                       pdf_texte: list[tuple[str, tuple]] | None) -> dict:
    """Formatsatz mit Feldern (krampe, Nutzer 28.11.2026 „Ja, in die Felder“): jede Sammelangabe steht im PDF im Feld
    ihrer Eigenschaft (`toleranzangaben.schriftfeld_soll`, Regel wie im Band), keine Zeile ragt aus ihrem Feld
    (`formatsatz.felder_pruefen`). Soll aus der Spec, Ist aus dem PDF – nie die Eigenschaft des Teils gegen sich selbst.
    Z-SAM-3 je Notiz und je Feld. Ohne PDF oder mit unbekanntem Format: nicht geprüft."""
    ids = _SAM_IDS
    maengel, h_grund = _hinweise_im_pdf(spec, regeln, pdf_texte, satz, ist.format_)
    for a in ist.angaben:
        n = normtext(a.text) if a.art == "hinweis" else ""
        if n and (_ISO_2768_K.search(n) or "DIN 7167" in n):
            maengel.append(_mangel(regeln, "Z-SAM-3", "sammelangabe", f"verboten: {n}"))
    ecke = _ecke(ist.format_)
    if pdf_texte is None or ecke is None:
        grund = "kein PDF" if pdf_texte is None else f"Format {ist.format_} unbekannt"
        return _pruefung("sammelangaben", regeln, ids, maengel,
                         unpruefbar=f"Felder des Schriftfelds ({satz.name}) nicht geprüft – {grund}")
    soll = [x for x in schriftfeld_soll(spec) if x[0].startswith("Z-SAM")]
    werte = {k: v for k, v in schriftfeld_werte(spec).items() if any(e == k for _, e, _ in soll)}
    maengel += _feld_maengel(fs.felder_pruefen(pdf_texte, soll, satz, ecke, werte), regeln)
    for f, zeilen in fs.feldzeilen(pdf_texte, satz, ecke).items():
        text = fs.feldtext(zeilen)
        if text and (_ISO_2768_K.search(text) or "DIN 7167" in text):
            maengel.append(_mangel(regeln, "Z-SAM-3", "sammelangabe", f"verboten im Feld {f.beschriftung}: {text}"))
    return _pruefung("sammelangaben", regeln, ids, maengel, hinweis=h_grund,
                     nicht_gelaufen=("Z-SAM-8",) if h_grund else ())


def pruefe_sammelangaben(ist: Ist, spec: dict, regeln: list[Regel], satz: fs.Formatsatz = fs.SW_STANDARD,
                         pdf_texte: list[tuple[str, tuple]] | None = None) -> dict:
    """Jede Zeile von `sammelangaben(spec)` steht (normalisiert) im Text aller Notizen, dazu die Sammelrauheit als
    Rauheitsfeld (Z-SAM-7, `_sammelrauheit`).
    Verboten (Z-SAM-3, je Notiz geprüft, damit „… 2768-1 m“ und eine Folgenotiz „K…“ kein „mK“ ergeben): „2768-…K“ und
    „DIN 7167“. Das Muster erlaubt Leerraum, verschiedene Striche, Jahr und Groß-/Kleinschreibung. Die Lage prüft
    `_sammel_lage` (Gesamtreview c: Ankerpunkt im Band; vorher erfüllte eine Notiz unter dem Blatt die Regeln); die
    Ausdehnung der Zeilen im PDF prüft `swki zeichnen` (SAMMELANGABE_FEHLT, SAMMELANGABE_UEBERLAUF; Mängel über
    `MELDUNG_REGEL`, Review 4b I3). Formatsatz mit Feldern: `_sammel_in_feldern` (PDF-Text je Feld)."""
    if satz.sammel_in_feldern:
        return _sammel_in_feldern(ist, spec, regeln, satz, pdf_texte)
    notizen = [normtext(a.text) for a in ist.angaben if a.art == "hinweis"]
    alle = " ".join(notizen)
    maengel, h_grund = _hinweise_im_pdf(spec, regeln, pdf_texte, satz, ist.format_)
    for zeile, regel_id in zip(sammelangaben(spec), sammel_regeln(spec)):
        if normtext(zeile) not in alle:
            maengel.append(_mangel(regeln, regel_id, "sammelangabe", f"fehlt: {zeile}"))
    maengel += _sammelrauheit(ist, spec, alle, regeln)
    for n in notizen:
        if _ISO_2768_K.search(n) or "DIN 7167" in n:
            maengel.append(_mangel(regeln, "Z-SAM-3", "sammelangabe", f"verboten: {n}"))
    lage, grund = _sammel_lage(ist, spec, regeln)
    return _pruefung("sammelangaben", regeln, _SAM_IDS, maengel + lage, unpruefbar=grund or None, hinweis=h_grund,
                     nicht_gelaufen=("Z-SAM-8",) if h_grund else ())


_PFLICHT = (("sachnummer", "Sachnummer"), ("titel", "Benennung"), ("ersteller", "Ersteller"),
            ("ausgabedatum", "Ausgabedatum"), ("dokumentart", "Dokumentart"), ("blatt", "Blatt"))


def _schriftfeld_rechteck(format_: str, satz: fs.Formatsatz = fs.SW_STANDARD) -> tuple[float, float, float, float] | None:
    if format_ not in FORMATE:
        return None
    return schriftfeld(format_, satz)


_DATUM = re.compile(r"^\d{2}\.\d{2}\.\d{4}$")
_BLATT = re.compile(r"^\d+\s*/\s*\d+$")


def _status_freigegeben(ist: Ist, regeln: list[Regel]) -> list[dict]:
    """Plan 2026-12-04 Punkt 8: eine Eigenschaft der Zeichnung mit dem Wert „Freigegeben“ (Vorlagenrest
    „Zeichnungsstatus = Freigegeben“ der Krampe-.slddrt) gibt die Zeichnung vor der Abnahme frei – Mangel Z-SCH-2."""
    return [_mangel(regeln, "Z-SCH-2", name, f"Eigenschaft {name} = „{wert}“ vor der Abnahme")
            for name, wert in ist.eigenschaften.items() if normtext(str(wert or "")).casefold() == "freigegeben"]


def _schriftfeld_felder(ist: Ist, regeln: list[Regel], pdf_texte: list[tuple[str, tuple]] | None,
                        satz: fs.Formatsatz, spec: dict | None, auftrag: str = "") -> dict:
    """Pflichtfelder im Firmen-Schriftfeld (krampe): Wert je Feld im PDF (Zelle, ganzer Feldtext). Soll aus der Spec
    (`schriftfeld_soll`: Benennung, Zeichnungsnummer, Konstrukteur), Ausgabedatum als Datum (seit 04.12.2026
    Zeichnungsdatum, Eigenschaft der Zeichnung), Dokumentart und Eigentümer als Aufdruck, Blatt als Zähler „n/m“.
    „Genehmigt von“ (Eigenschaft `Geprüft von`) bleibt leer, ebenso kein Status „Freigegeben“ (Eigenschaft der
    Zeichnung oder Feld Dokumentenstatus; Z-SCH-2). Maßstab wie im Rückfall (Z-SCH-3)."""
    ids = ("Z-SCH-1", "Z-SCH-2", "Z-SCH-3")
    maengel, ungeprueft = _status_freigegeben(ist, regeln), []
    ecke = _ecke(ist.format_)
    if pdf_texte is None or ecke is None:
        ungeprueft.append("kein PDF: Pflichtfelder nicht geprüft" if pdf_texte is None
                          else f"Format {ist.format_} unbekannt: Pflichtfelder nicht geprüft")
    else:
        zeilen = fs.feldzeilen(pdf_texte, satz, ecke)

        def im_feld(bedingung, feld: fs.Feld, bezeichnung: str, soll: str) -> None:
            ist_text = fs.feldtext(zeilen[feld])
            if not bedingung(ist_text):
                wo = f"im Feld steht „{ist_text}“" if ist_text else "das Feld ist leer"
                maengel.append(_mangel(regeln, "Z-SCH-1", bezeichnung,
                                       f"Pflichtfeld {bezeichnung} nicht auf dem Blatt: {soll} im Feld "
                                       f"„{feld.beschriftung}“ erwartet, {wo}"))

        soll = {e: t for r, e, t in schriftfeld_soll(spec or {}, auftrag) if r == "Z-SCH-1"}
        for eigenschaft, bezeichnung in (("Zeichnungsnummer", "Sachnummer"), ("Benennung", "Benennung"),
                                         ("Konstrukteur", "Ersteller")):
            w = normtext(soll.get(eigenschaft) or (KONSTRUKTEUR if eigenschaft == "Konstrukteur" else ""))
            im_feld(lambda t, w=w: bool(w) and t == w, satz.feld(eigenschaft), bezeichnung, f"„{w}“")
        im_feld(lambda t: bool(_DATUM.match(t)), satz.feld("DateCompleted"), "Ausgabedatum", "ein Datum")
        for f in satz.felder:
            if f.fest in ("Einzelteilzeichnung", "Krampe Werkzeuge"):
                bez = "Dokumentart" if f.fest == "Einzelteilzeichnung" else "Eigentümer"
                im_feld(lambda t, w=f.fest: t == w, f, bez, f"„{f.fest}“")
        blatt = next(f for f in satz.felder if f.beschriftung == "Blatt")
        im_feld(lambda t: bool(_BLATT.match(t)), blatt, "Blatt", "der Blattzähler")
        genehmigt = fs.feldtext(zeilen[satz.feld(fs.KRAMPE_PFLICHT["freigegeben"])])
        if genehmigt:
            maengel.append(_mangel(regeln, "Z-SCH-2", "Freigegeben", f"Feld Genehmigt von ist gefüllt: {genehmigt}"))
        status = fs.feldtext(zeilen[satz.feld("Status")]) if satz.feld("Status") else ""
        if status.casefold() == "freigegeben":
            maengel.append(_mangel(regeln, "Z-SCH-2", "Dokumentenstatus", f"Feld Dokumentenstatus: {status}"))
    massstab = re.sub(r"\s+", "", ist.massstab or "")
    if not massstab:
        maengel.append(_mangel(regeln, "Z-SCH-3", "Maßstab", "Maßstab des Blatts fehlt"))
    elif massstab not in VORZUGSMASSSTAEBE:
        maengel.append(_mangel(regeln, "Z-SCH-3", "Maßstab", f"Maßstab {massstab} nicht aus der Vorzugsreihe"))
    return _pruefung("schriftfeld", regeln, ids, maengel, unpruefbar="; ".join(ungeprueft) or None)


def _auf_dem_blatt(werte: list[tuple[str, str, str]], pdf_texte: list[tuple[str, tuple]],
                   rechteck: tuple[float, float, float, float]) -> list[tuple[str, str, str]]:
    """Die Werte (Feld, Bezeichnung, Wert), die keine Zeile im Schriftfeld des PDFs tragen: Zeilenmitte im Rechteck,
    der Wert als ganzes Wort (normalisiert; „Spannplatte“ steht nicht in „SpannplatteZ“), jede Zeile deckt einen Wert
    (Mehrfachmenge: zwei gleiche Werte brauchen zwei Zeilen)."""
    x0, y0, x1, y1 = rechteck
    frei = [normtext(t) for t, r in pdf_texte if x0 <= (r[0] + r[2]) / 2 <= x1 and y0 <= (r[1] + r[3]) / 2 <= y1]
    fehlt = []
    for feld, bezeichnung, w in werte:
        muster = re.compile(rf"(?<!\w){re.escape(normtext(w))}(?!\w)")
        i = next((i for i, z in enumerate(frei) if muster.search(z)), None)
        if i is None:
            fehlt.append((feld, bezeichnung, w))
        else:
            frei.pop(i)
    return fehlt


def pruefe_schriftfeld(ist: Ist, standard: dict, regeln: list[Regel],
                       pdf_texte: list[tuple[str, tuple]] | None = None, satz: fs.Formatsatz = fs.SW_STANDARD,
                       spec: dict | None = None, auftrag: str = "") -> dict:
    """Pflichtfelder (Z-SCH-1), „Freigegeben“ leer (Z-SCH-2), Blattmaßstab aus der Vorzugsreihe (Z-SCH-3). Die Werte
    stehen in `ist.eigenschaften` unter den Namen aus `standard["zeichnung"]["schriftfeld"]`. Eigentümer leer ist nur
    ein Hinweis (`ok` None) bis Z1.5. Blatt (Review 4b, M5): den Blattzähler füllt SolidWorks aus dem Blatt selbst
    (Systemeigenschaft), `swki zeichnen` schreibt keine Eigenschaft „Blatt“ und der Rückleser erfindet keine – fehlt
    sie in den Eigenschaften, ist das Feld nicht geprüft (bis Z1.5, Schriftfeld des Nutzers); ist sie da, aber leer,
    ein Mangel. Gesamtreview (Controller „Z“): eine gesetzte Eigenschaft ist erst ein Pflichtfeld, wenn ihr Wert im
    Schriftfeld des Blatts steht (`pdf_texte`: Zeilen von `lesbarkeit.texte`, `_auf_dem_blatt`; die Vorlage verknüpft
    nicht jedes Feld) – sonst Z-SCH-1 „nicht auf dem Blatt“; ohne PDF nicht geprüft (Grund). Formatsatz mit Feldern
    (krampe): `_schriftfeld_felder`."""
    if satz.sammel_in_feldern:
        return _schriftfeld_felder(ist, regeln, pdf_texte, satz, spec, auftrag)
    sf = (standard.get("zeichnung") or {}).get("schriftfeld") or {}

    def wert(feld: str) -> str:
        name = sf.get(feld, "")
        return (ist.eigenschaften.get(name) or "").strip() if name else ""

    maengel, ungeprueft, gesetzt = [], [], []
    for feld, bezeichnung in _PFLICHT:
        if feld == "blatt" and sf.get(feld) and sf[feld] not in ist.eigenschaften:
            ungeprueft.append(f"Blatt nicht gelesen (Eigenschaft {sf[feld]} fehlt, Blattzähler von SolidWorks; "
                              "bis Z1.5 nicht geprüft)")
            continue
        if not wert(feld):
            maengel.append(_mangel(regeln, "Z-SCH-1", bezeichnung,
                                   f"Pflichtfeld {bezeichnung} leer (Eigenschaft {sf.get(feld) or 'nicht zugeordnet'})"))
        else:
            gesetzt.append((feld, bezeichnung, wert(feld)))
    rechteck = _schriftfeld_rechteck(ist.format_)
    if pdf_texte is None:
        ungeprueft.append("kein PDF: Pflichtfelder auf dem Blatt nicht geprüft")
    elif rechteck is None:
        ungeprueft.append(f"Format {ist.format_} unbekannt: Pflichtfelder auf dem Blatt nicht geprüft")
    else:
        for feld, bezeichnung, w in _auf_dem_blatt(gesetzt, pdf_texte, rechteck):
            maengel.append(_mangel(regeln, "Z-SCH-1", bezeichnung,
                                   f"Pflichtfeld {bezeichnung} nicht auf dem Blatt (Eigenschaft {sf.get(feld)} = „{w}“ "
                                   "steht nicht im Schriftfeld des PDFs)"))
    if wert("freigegeben"):
        maengel.append(_mangel(regeln, "Z-SCH-2", "Freigegeben", f"Feld Freigegeben ist gefüllt: {wert('freigegeben')}"))
    maengel += [m for m in _status_freigegeben(ist, regeln) if m["merkmal"] != sf.get("freigegeben")]
    massstab = re.sub(r"\s+", "", ist.massstab or "")
    if not massstab:
        maengel.append(_mangel(regeln, "Z-SCH-3", "Maßstab", "Maßstab des Blatts fehlt"))
    elif massstab not in VORZUGSMASSSTAEBE:
        maengel.append(_mangel(regeln, "Z-SCH-3", "Maßstab", f"Maßstab {massstab} nicht aus der Vorzugsreihe"))
    if not wert("eigentuemer"):
        ungeprueft.insert(0, "Eigentümer leer (bis Z1.5 nur Hinweis)")
    return _pruefung("schriftfeld", regeln, ("Z-SCH-1", "Z-SCH-2", "Z-SCH-3"), maengel,
                     unpruefbar="; ".join(ungeprueft) or None)


def _ausschluss(format_: str, satz: fs.Formatsatz = fs.SW_STANDARD) -> list[tuple]:
    """Rand, Rahmen, Schriftfeld und Logo gehören nicht zur Lesbarkeitsprüfung (wie `zeichnen._ausschluss`)."""
    b, h = FORMATE[format_]
    x0, y0, x1, y1 = zeichenfeld(format_)
    return [(0, 0, b, y0), (0, y1, b, h), (0, 0, x0, h), (x1, 0, b, h)] + belegt(format_, satz)


def rahmen_texte(ist: Ist) -> tuple[str, ...]:
    """Text je Toleranzrahmen, wie er im PDF als eine Zeile steht: Wert ohne Symboltags und die Bezüge, mit Leerzeichen
    (wie `zeichnen` die Rahmen an `pruefe_pdf` gibt: `Anmerkung.zeilen[0]`)."""
    aus = []
    for a in ist.angaben:
        if a.art == "form_lage":
            wert = " ".join(re.sub(r"<[^>]*>", " ", a.wert or "").split())
            aus.append(" ".join((wert,) + tuple(a.bezug)))
    return tuple(aus)


# Z-LES-2 (harte Lesbarkeit, Design 2026-12-05 §5.1): scharf seit Task 12 (06.12.2026). Auf False: Berichtsmodus, Befunde gehen an Z-LES-1, `ok` ändert sich
# nicht, der Stand von Z-LES-2 ist None.
Z_LES_2_SCHARF = True
# Befundarten (PDF und Meldungen von `zeichnen`), die im Zielzustand Z-LES-2 sind; andere bleiben Z-LES-1
_LES_2_ARTEN = ("text_ueber_text", "linie_durch_text", "ausserhalb")
# Meldungen `LESBARKEIT: <art>`, die `zeichnung pruefen` selbst erhebt (PDF bzw. Rückleser): nur Bericht
_LES_SELBST_GEPRUEFT = ("text_ueber_text", "linie_durch_text", "hilfslinie_in_fremder_ansicht")


def les_regel() -> str:
    """Regel für Befunde, die im Zielzustand Z-LES-2 sind: im Berichtsmodus Z-LES-1."""
    return "Z-LES-2" if Z_LES_2_SCHARF else "Z-LES-1"


def hilfslinien_in_fremder_ansicht(ist: Ist, regeln: list[Regel]) -> list[dict]:
    """Z-LES-2 (Berichtsmodus Z-LES-1; Nutzer 04.12.2026, Kamerasäule: Hilfslinien der Hauptansicht liefen quer durch die Lücke bis in die
    Seitenansicht und verbanden beide zu einem Rechteck): je Maß, dessen Hilfslinie in den Körper einer anderen Ansicht
    reicht (`seiten.hilfslinien_fremd`). Ansichten ohne gelesenen Körper (Einzelheit, ältere Prüfberichte) zählen
    nicht."""
    koerper = {a.name: a.koerper for a in ist.ansichten}
    masse = [(m.ansicht, m.name, m.hilfslinien) for m in ist.masse if m.hilfslinien]
    return [_mangel(regeln, les_regel(), "hilfslinie_in_fremder_ansicht",
                    f"hilfslinie_in_fremder_ansicht: {name} ({ansicht}) reicht in {fremd}")
            for ansicht, name, fremd in hilfslinien_fremd(masse, koerper)]


def hilfslinien_durch_schraffur(ist: Ist, regeln: list[Regel]) -> list[dict]:
    """Z-LES-2 (Berichtsmodus Z-LES-1; Zeichnungsprüfer lauf-6 Kamerahalter, 05.12.2026: die Hilfslinie der 7,50 lief durch den ganzen
    Querschnitt und teilte ihn scheinbar): je Maß einer Schnittansicht, dessen Hilfslinien durch die Schraffur laufen,
    obwohl die Gegenseite weniger hätte (`IstMass.schraffur`). Ist es unvermeidbar, kein Befund (Organizer 05.12.:
    Funktionsmaß vor freier Seite, die kürzere Strecke)."""
    from swki.zeichnung.seiten import SCHRAFFUR_VORTEIL_MM

    return [_mangel(regeln, les_regel(), "hilfslinie_durch_schraffur",
                    f"hilfslinie_durch_schraffur: {m.name} ({m.ansicht}) {m.schraffur[0]:.1f} mm in der Schraffur, "
                    f"auf der Gegenseite {m.schraffur[1]:.1f} mm")
            for m in ist.masse if m.schraffur and m.schraffur[0] > SCHRAFFUR_VORTEIL_MM
            and m.schraffur[1] + SCHRAFFUR_VORTEIL_MM < m.schraffur[0]]


# --- Lesbarkeit aus der Rückleser-Geometrie (Design 2026-12-05 §5.1, §5.4; Plan Task 7) --------------------------------

PFEIL_MM = 0.5   # so nah an der Spitze eines Maßpfeils läuft eine Hinweislinie durch den Pfeil (halbe Pfeilbreite)
HILFSLINIE_LUECKE_MM = 1.0   # Lücke zwischen Messpunkt und Hilfslinie (wie zeichnen/anforderungen_setzen; die ziehen
#                              pywin32 nach und bleiben hier ungeladen)
# Teilprüfung (Befundart) → Rückleserdaten, ohne die sie nicht (vollständig) läuft. Die beiden Prüfungen aus dem
# Rückleser vom 04./05.12. (fremde Ansicht, Schraffur) stehen mit: auch sie sind Z-LES-2-Teilprüfungen.
_GEO_DATEN: dict[str, tuple[str, ...]] = {
    "masslinie_kreuzt_masslinie": ("masslinie",),
    "hinweislinie_kreuzt": ("hinweislinien", "masslinie"),
    "hinweislinie_kreuzt_hilfslinie": ("hinweislinien", "hilfslinien", "kanten"),   # Ausnahmen brauchen Kanten
    "linie_auf_schnittlinie": ("schnittlinie", "masslinie", "hilfslinien", "hinweislinien"),
    "hilfslinie_durch_koerper": ("hilfslinien", "kanten", "ansicht_des_masses"),
    "beschriftung_ueberdeckt": ("beschriftung_lage", "zahl", "rechteck", "masslinie", "hilfslinien", "hinweislinien",
                                "kanten", "schnittlinie"),
    "ausserhalb": ("format", "zahl", "rechteck"),
    "hilfslinie_in_fremder_ansicht": ("hilfslinien", "koerper"),
    "hilfslinie_durch_schraffur": ("schraffur",),
    "hilfslinie_kreuzt": ("hilfslinien", "masslinie"),
    "kreuzt_schnittlinie": ("schnittlinie", "masslinie", "hilfslinien", "hinweislinien"),
}
# Befundarten, die immer Z-LES-1 sind (DIN 406-11 „möglichst“: oft unvermeidbar); alle anderen über `les_regel`.
# Hinweislinie über Hilfslinie: Nutzer 06.12.2026 (LochbildZ, „Wir können mit dem auch leben“); SolidWorks könnte die
# Hilfslinie dort brechen, das Häkchen je Maß bietet die API von SW 2025 aber nicht (nur Lücke und „nur an Pfeilen“).
_GEO_LES_1 = ("hilfslinie_kreuzt", "kreuzt_schnittlinie", "hinweislinie_kreuzt_hilfslinie")
_BESCHRIFTUNG_PDF = re.compile(r"^(?:SCHNITT|DETAIL|AUSSCHNITT|EINZELHEIT|ANSICHT)\s+(\S+)", re.IGNORECASE)


def _zug(punkte) -> list[Strecke]:
    return [(punkte[i], punkte[i + 1]) for i in range(len(punkte) - 1)]


def _hinweis_strecken(a: IstAngabe) -> list[Strecke]:
    return [s for zug in a.hinweislinien or () for s in _zug(zug)]


def _bez_mass(m: IstMass) -> str:
    return f"{m.name} ({zahl(m.wert)}, {m.ansicht})"


def _bez_angabe(a: IstAngabe) -> str:
    return f"„{_erste_zeile(a.text)}“ ({a.ansicht})"


def _bez_ansicht(v) -> str:
    return f"{_norm(v.beschriftung)} ({v.name})" if _norm(v.beschriftung) else v.name


def _namen(was: str, namen: list[str]) -> str:
    return f"{was} ({len(namen)}: {', '.join(namen[:3])}{', …' if len(namen) > 3 else ''})"


def _beschriftungen(ist: Ist, pdf_texte: list[tuple[str, Rechteck]] | None) -> dict[str, Rechteck]:
    """Rechteck der Ansichts- und Schnittbeschriftung je Ansicht mit Beschriftung: vom Rückleser
    (`beschriftung_lage`), sonst aus dem PDF über ihren Text („SCHNITT A-A“, „DETAIL Z“; Rückfall §5.4), nur bei genau
    einem Treffer."""
    aus = {}
    for v in ist.ansichten:
        b = _norm(v.beschriftung)
        if not b:
            continue
        if v.beschriftung_lage is not None:
            aus[v.name] = v.beschriftung_lage
        elif pdf_texte is not None:
            treffer = [r for t, r in pdf_texte if (g := _BESCHRIFTUNG_PDF.match(normtext(t)))
                       and g.group(1) in (b, f"{b}-{b}")]
            if len(treffer) == 1:
                aus[v.name] = treffer[0]
    return aus


def _ist_ansichtsbeschriftung(a: IstAngabe, ist: Ist) -> bool:
    """Ist die Angabe die Notiz einer Ansichtsbeschriftung („SCHNITT A-A“, „EINZELHEIT Z MAßSTAB 1 : 1“)? Der Rückleser
    führt sie wie jede Notiz als `hinweis` (andere Prüfungen lesen die Notizen des Blatts); für die Überdeckung ist sie
    die Beschriftung selbst (Review I4). Erkannt wie im PDF-Rückfall (`_beschriftungen`): ohne Hinweislinie, Text
    „SCHNITT|DETAIL|… <b>“ mit der Beschriftung einer Ansicht."""
    if a.art != "hinweis" or a.hinweislinien:
        return False
    g = _BESCHRIFTUNG_PDF.match(normtext(a.text))
    return bool(g) and any(g.group(1) in (b, f"{b}-{b}") for v in ist.ansichten if (b := _norm(v.beschriftung)))


def _datenluecken(ist: Ist, beschriftungen: dict[str, Rechteck]) -> dict[str, str]:
    """Datum → was davon der Rückleser nicht geliefert hat (None). Leere Tupel sind gelesen. Nur, wo das Datum
    hingehört: Hilfslinien bei Längenmaßen, Schnittlinie bei Schnittansichten, Lage der Beschriftung bei Ansichten mit
    Beschriftung, Körper nicht bei Einzelheiten (wie `hilfslinien_in_fremder_ansicht`)."""
    luecken = {}
    for datum, was, namen in (
            ("format", "Format", [ist.format_] if ist.format_ not in FORMATE else []),
            # Winkelmaße: Maßlinie ist ein Bogen, nicht gelesen (Ruling R4, Z-LES-2 `abdeckung_luecke`)
            ("masslinie", "Maßlinie", [m.name for m in ist.masse if m.masslinie is None and m.art != "winkel"]),
            ("hilfslinien", "Hilfslinien", [m.name for m in ist.masse if m.art == "laenge" and m.hilfslinien is None]),
            ("zahl", "Maßzahl", [m.name for m in ist.masse if m.zahl is None]),
            ("hinweislinien", "Hinweislinien", [_erste_zeile(a.text) for a in ist.angaben if a.hinweislinien is None]),
            ("rechteck", "Kasten der Angabe", [_erste_zeile(a.text) for a in ist.angaben if a.rechteck is None]),
            ("kanten", "Kanten", [v.name for v in ist.ansichten if v.kanten is None]),
            ("ansicht_des_masses", "Ansicht des Maßes fehlt im Ist",
             [f"{m.name} in {m.ansicht}" for m in ist.masse
              if m.hilfslinien and m.ansicht not in {v.name for v in ist.ansichten}]),
            ("koerper", "Körper", [v.name for v in ist.ansichten if v.koerper is None and v.art != "einzelheit"]),
            ("schnittlinie", "Schnittlinie",
             [v.name for v in ist.ansichten if v.art == "schnitt" and v.schnittlinie is None]),
            ("beschriftung_lage", "Lage der Beschriftung",
             [v.name for v in ist.ansichten if _norm(v.beschriftung) and v.name not in beschriftungen]),
            ("schraffur", "Schraffur", [m.partition(": ")[2] for m in ist.meldungen
                                        if meldungscode(m) == "SCHRAFFUR_UNGELESEN"])):
        if namen:
            luecken[datum] = f"Format {namen[0]} unbekannt" if datum == "format" else _namen(was, namen)
    return luecken


def _durch_box(a, d, box) -> tuple[float, float] | None:
    """Parameterbereich [t0, t1] der Geraden a + t·d im Rechteck box; None, wenn sie es verfehlt."""
    t0, t1 = -math.inf, math.inf
    for i in (0, 1):
        if abs(d[i]) < 1e-12:
            if not box[i] <= a[i] <= box[i + 2]:
                return None
            continue
        u, v = (box[i] - a[i]) / d[i], (box[i + 2] - a[i]) / d[i]
        t0, t1 = max(t0, min(u, v)), min(t1, max(u, v))
    return (t0, t1) if t0 <= t1 else None


def _gegenseite(linie: Strecke, box: Rechteck) -> Strecke:
    """Hilfslinie an die andere Seite der Ansicht gespiegelt (wie `IstMass.schraffur`): Der Anfang a liegt die Lücke
    (`HILFSLINIE_LUECKE_MM`) vor dem Messpunkt; drüben begänne sie die Lücke hinter ihm und liefe entgegen der Richtung
    durch den Körper (Rechteck der Kanten) bis so weit hinter ihn, wie die Hilfslinie hier über ihn hinausragt. Ohne die
    Lücke kreuzte die Gegenseite die Kante am Messpunkt, die die Hilfslinie hier gar nicht berührt."""
    a, e = linie
    laenge = math.dist(a, e)
    if laenge < 1e-9:
        return (a, a)
    d = ((e[0] - a[0]) / laenge, (e[1] - a[1]) / laenge)
    t0, t1 = _durch_box(a, d, box) or (0.0, 0.0)
    ueber = max(0.0, laenge - max(t1, 0.0))
    anfang, ende = -2 * HILFSLINIE_LUECKE_MM, min(t0, 0.0) - ueber
    if ende >= anfang:
        return (a, a)
    return ((a[0] + ende * d[0], a[1] + ende * d[1]), (a[0] + anfang * d[0], a[1] + anfang * d[1]))


def _pfeilspitzen(m: IstMass) -> tuple:
    """Spitzen der Maßpfeile; ohne gelesene Pfeile die Enden der Maßlinie (Rückfall §5.4)."""
    if m.pfeile is not None:
        return m.pfeile
    return (m.masslinie[0][0], m.masslinie[-1][1]) if m.masslinie else ()


_KREISMASSE = ("durchmesser", "radius")


def _mittelpunkte(m: IstMass) -> list:
    """Mögliche Kreismittelpunkte eines Ø- bzw. R-Maßes aus der Maßlinie: Ø die Mitte der beiden Pfeilspitzen (die
    gelesene Maßlinie reicht mit der Verlängerung zum Text bzw. den Stücken außerhalb der Pfeile über den Kreis hinaus,
    Review I2), ohne genau zwei Pfeile die Mitte zwischen den Enden; R beide Enden (eines liegt im Mittelpunkt)."""
    if m.art == "durchmesser" and m.pfeile is not None and len(m.pfeile) == 2:
        (ax, ay), (ex, ey) = m.pfeile
        return [((ax + ex) / 2, (ay + ey) / 2)]
    a, e = m.masslinie[0][0], m.masslinie[-1][1]
    return [((a[0] + e[0]) / 2, (a[1] + e[1]) / 2)] if m.art == "durchmesser" else [a, e]


def _im_gemeinsamen_mittelpunkt(m: IstMass, n: IstMass) -> bool:
    """Kreuzen sich die Maßlinien zweier Ø-/R-Maße nur im gemeinsamen Kreismittelpunkt (konzentrische Kreise,
    normgerecht)?"""
    if m.art not in _KREISMASSE or n.art not in _KREISMASSE:
        return False
    punkte = [q for s in m.masslinie for t in n.masslinie if (q := schnittpunkt(s, t)) is not None]
    return bool(punkte) and all(any(math.dist(q, c) <= TOL_MM for c in _mittelpunkte(m))
                                and any(math.dist(q, c) <= TOL_MM for c in _mittelpunkte(n)) for q in punkte)


def _kreis_um(p, r: float, kanten) -> bool:
    """Steht unter den Kanten ein ganzer Kreis um p mit Radius r (Polygon des Rücklesers, `kreis_strecken`: Ecken auf
    dem Kreis)? Die Ecken auf dem Kreis müssen ihn rundum belegen (keine Lücke über 90°): Einzelne Sehnen eines anderen
    Kreises, deren Enden zufällig gleich weit von p liegen, sind kein Kreis um p."""
    if r <= TOL_MM:
        return False
    winkel = sorted({round(math.atan2(q[1] - p[1], q[0] - p[0]), 6) for k in kanten
                     if math.dist(k[0], k[1]) > TOL_MM and all(abs(math.dist(q, p) - r) <= TOL_MM for q in k)
                     for q in k})
    if len(winkel) < 4:
        return False
    luecken = [b - a for a, b in zip(winkel, winkel[1:])] + [winkel[0] + 2 * math.pi - winkel[-1]]
    return max(luecken) < math.pi / 2


_OE_WERT = re.compile(r"(?:Ø|⌀|<MOD-DIAM>)\s*(\d+(?:[.,]\d+)?)")


def _massstab_faktor(massstab: str | None) -> float | None:
    """Blatt-mm je Modell-mm aus dem Maßstab der Ansicht („1:2“ → 0,5), sonst None."""
    t = re.fullmatch(r"(\d+(?:[.,]\d+)?):(\d+(?:[.,]\d+)?)", re.sub(r"\s+", "", massstab or ""))
    if not t:
        return None
    z, n = (float(x.replace(",", ".")) for x in t.groups())
    return z / n if z > 0 and n > 0 else None


def _innerster_kreis(mitte, kanten, r_max: float) -> float | None:
    """Radius des innersten ganzen Kreises um mitte in den Kanten (`_kreis_um`), nur bis r_max + `TOL_MM` gesucht
    (aufsteigend, Abbruch beim ersten Treffer); sonst None."""
    for r in sorted({round(d, 3) for k in kanten for q in k if (d := math.dist(q, mitte)) <= r_max + TOL_MM}):
        if _kreis_um(mitte, r, kanten):
            return r
    return None


def _in_eigener_bohrung(q, linie: Strecke, a: IstAngabe, m: IstMass, kanten, faktor: float | None) -> bool:
    """Liegt der Schnittpunkt q einer Hinweislinie von a mit der Hilfslinie `linie` von m in der eigenen Bohrung der
    Angabe (Messlauf Task 11, Kamerahalter; Re-Review Task 11, Ruling Controller)?

    - Die Hilfslinie beginnt am Messpunkt (Mitte).
    - Die Bohrung ist der innerste ganze Kreis um die Mitte (`_innerster_kreis`); ein Ø des Angabetexts (`Ø`, `⌀`,
      `<MOD-DIAM>`, Modell-mm, mit dem Maßstab der Ansicht `faktor` auf Blatt-mm umgerechnet) nennt ihn.
    - Er ist eine Innenkontur: ganz im Rechteck der Kanten, Abstand > `TOL_MM` zum Rand. Ein Umriss ist nie eine Bohrung.
    - Ein Ende der Hinweislinie liegt auf einem ganzen Kreis um die Mitte (sie setzt an dieser Bohrung an).
    - q liegt nicht weiter von der Mitte als der innerste Kreis (+ `TOL_MM`); weitere Ø des Texts heben die Grenze nicht.

    Grenze: Eine Nabe ohne Bohrung auf einer Platte ist aus den Kanten allein nicht von einer Bohrung zu unterscheiden.
    Ohne lesbaren Maßstab gilt die Ausnahme nicht."""
    if faktor is None or not kanten:
        return False
    radien = [float(w.replace(",", ".")) / 2 * faktor for w in _OE_WERT.findall(a.text or "")]
    if not radien:
        return False
    box = (min(p[0] for k in kanten for p in k), min(p[1] for k in kanten for p in k),
           max(p[0] for k in kanten for p in k), max(p[1] for k in kanten for p in k))
    enden = [p for zug in a.hinweislinien or () if zug for p in (zug[0], zug[-1])]
    for mitte in m.punkte or ():
        if min(math.dist(linie[0], mitte), math.dist(linie[1], mitte)) > HILFSLINIE_LUECKE_MM + TOL_MM:
            continue
        r = _innerster_kreis(mitte, kanten, max(radien))
        if r is None or not any(abs(rb - r) <= TOL_MM for rb in radien):
            continue
        if not (box[0] + TOL_MM < mitte[0] - r and mitte[0] + r < box[2] - TOL_MM
                and box[1] + TOL_MM < mitte[1] - r and mitte[1] + r < box[3] - TOL_MM):
            continue
        if math.dist(q, mitte) <= r + TOL_MM and any(_kreis_um(mitte, math.dist(e, mitte), kanten) for e in enden):
            return True
    return False


def _hinweis_kreuzt_hilfslinie(a: IstAngabe, hw: list[Strecke], m: IstMass, hl: list[Strecke], kanten,
                               faktor: float | None) -> bool:
    """Kreuzt die Hinweislinie von a eine Hilfslinie von m? Schnittpunkte in der eigenen Bohrung (`_in_eigener_bohrung`)
    zählen nicht, ebenso Schnittpunkte auf einem Stück der Hilfslinie, das kollinear auf einer sichtbaren Kante liegt
    (`_auf_kante`; Ruling Controller 06.12.: dort quert die Hinweislinie im Bild nur die Körperkante, und eine
    Hinweislinie in den Körper darf das). Ein Durchgang durch einen Knick ohne Schnittpunkt zählt (wie
    `zuege_kreuzen`). faktor: Maßstab der Ansicht (Blatt-mm je Modell-mm, `_massstab_faktor`)."""
    for linie in hl:
        if not zuege_kreuzen(hw, [linie]):
            continue
        punkte = [q for s in hw if (q := schnittpunkt(s, linie)) is not None]
        if not punkte or not all(_in_eigener_bohrung(q, linie, a, m, kanten, faktor)
                                 or _auf_kante(q, linie, kanten) for q in punkte):
            return True
    return False


def _auf_kante(q, linie: Strecke, kanten) -> bool:
    """Liegt der Punkt q der Hilfslinie in ihrer Deckung mit einer Kante, also auf keinem freien Stück
    (`_ohne_deckung`)?"""
    return not any(abstand(q, t) <= TOL_MM for t in _ohne_deckung(linie, kanten))


def _ohne_deckung(s: Strecke, kanten) -> list[Strecke]:
    """Die Stücke von s, die nicht auf einer Kante liegen (kollinear, `deckungsgleich`; Messlauf Task 11): Eine
    Hilfslinie, die auf einer Körperkante läuft und dort, wo die Kante endet, den Körper verlässt, quert ihn nicht – im
    Bild liegt sie auf der Kante. Die Stücke beginnen bzw. enden am Ende der Deckung; eine Ecke dort ist ein Stoß
    (`kreuzungen_mit`)."""
    laenge = math.dist(*s)
    if laenge < 1e-9:
        return []
    d = ((s[1][0] - s[0][0]) / laenge, (s[1][1] - s[0][1]) / laenge)
    bereiche = []
    for k in kanten:
        if deckungsgleich(s, k) > 0:
            t = sorted((p[0] - s[0][0]) * d[0] + (p[1] - s[0][1]) * d[1] for p in k)
            bereiche.append((max(0.0, t[0]), min(laenge, t[1])))
    stuecke, frei = [], 0.0
    for t0, t1 in sorted(bereiche):
        if t0 > frei + TOL_MM:
            stuecke.append((frei, t0))
        frei = max(frei, t1)
    if laenge > frei + TOL_MM:
        stuecke.append((frei, laenge))
    return [((s[0][0] + u * d[0], s[0][1] + u * d[1]), (s[0][0] + w * d[0], s[0][1] + w * d[1])) for u, w in stuecke]


def _quer_beidseits(p, d, kanten) -> bool:
    """Läuft an p eine Kante quer zur Richtung d nach beiden Seiten weiter (T oder Kreuz, keine Ecke)?"""
    seiten = set()
    for k in kanten:
        if abstand(p, k) > TOL_MM:
            continue
        for q in k:
            quer = d[0] * (q[1] - p[1]) - d[1] * (q[0] - p[0])
            if abs(quer) > TOL_MM:
                seiten.add(quer > 0)
    return len(seiten) == 2


def _koerperkreuzungen(linie: Strecke, kanten, box: Rechteck) -> int:
    """Kreuzungen der Hilfslinie mit den Kanten ohne die Stücke auf einer Kante (`_ohne_deckung`). Endet die Deckung
    innerhalb der Hilfslinie an einem T (die Querkante läuft nach beiden Seiten weiter, `_quer_beidseits`) und läuft
    das freie Stück von dort in den Körper (Punkt kurz dahinter im Rechteck der Kanten), quert sie dort eine innere
    Kante, hinter der noch Körper liegt: das zählt eine Kreuzung (Review Task 11, I2). Tritt das freie Stück am Rand
    des Rechtecks aus (Deckung bis zum Umriss) oder endet die Deckung an einer Ecke (die Hilfslinie setzt die Kante
    fort), bleibt das Ende ein Stoß."""
    stuecke = _ohne_deckung(linie, kanten)
    n = sum(kreuzungen_mit(t, kanten) for t in stuecke)
    for t in stuecke:
        laenge = math.dist(*t)
        for p, w in ((t[0], t[1]), (t[1], t[0])):
            if min(math.dist(p, linie[0]), math.dist(p, linie[1])) <= TOL_MM:
                continue  # Ende der Hilfslinie, keine Deckungsgrenze
            u = min(HILFSLINIE_LUECKE_MM, laenge / 2) / laenge
            x, y = p[0] + u * (w[0] - p[0]), p[1] + u * (w[1] - p[1])
            d = ((w[0] - p[0]) / laenge, (w[1] - p[1]) / laenge)
            im_koerper = box[0] + TOL_MM < x < box[2] - TOL_MM and box[1] + TOL_MM < y < box[3] - TOL_MM
            if im_koerper and _quer_beidseits(p, d, kanten):
                n += 1
    return n


def _durch_pfeil(a: IstAngabe, m: IstMass) -> bool:
    """Läuft eine Hinweislinie von a durch eine Pfeilspitze von m (nicht an ihren eigenen Enden)?"""
    strecken = _hinweis_strecken(a)
    enden = [p for zug in a.hinweislinien or () if zug for p in (zug[0], zug[-1])]
    return any(any(abstand(s, k) <= PFEIL_MM for k in strecken) and all(math.dist(s, p) > PFEIL_MM for p in enden)
               for s in _pfeilspitzen(m))


def _geometrie(ist: Ist, regeln: list[Regel], pdf_texte: list[tuple[str, Rechteck]] | None,
               satz: fs.Formatsatz = fs.SW_STANDARD, band: Rechteck | None = None,
               pdf_text_ueber_text: list[Rechteck] | tuple = ()) -> tuple[list[dict], dict[str, str]]:
    """Befunde und Gründe je nicht (vollständig) gelaufener Teilprüfung (Befundart → Text)."""
    befunde: list[dict] = []

    def befund(art: str, text: str) -> None:
        befunde.append(_mangel(regeln, "Z-LES-1" if art in _GEO_LES_1 else les_regel(), art, f"{art}: {text}"))

    masse, angaben = ist.masse, ist.angaben
    ml = {i: list(m.masslinie or ()) for i, m in enumerate(masse)}
    hl = {i: list(m.hilfslinien or ()) for i, m in enumerate(masse)}
    hw = {j: _hinweis_strecken(a) for j, a in enumerate(angaben)}

    # Maßlinie kreuzt Maßlinie (Z-LES-2) und Hilfslinie kreuzt Maß- oder Hilfslinie (Z-LES-1)
    for i, m in enumerate(masse):
        for k, n in enumerate(masse):
            if k == i:
                continue
            if k > i and ml[i] and ml[k] and zuege_kreuzen(ml[i], ml[k]) and not _im_gemeinsamen_mittelpunkt(m, n):
                befund("masslinie_kreuzt_masslinie", f"Maßlinie von {_bez_mass(m)} kreuzt Maßlinie von {_bez_mass(n)}")
            if hl[i] and ml[k] and zuege_kreuzen(hl[i], ml[k]):
                befund("hilfslinie_kreuzt", f"Hilfslinie von {_bez_mass(m)} kreuzt Maßlinie von {_bez_mass(n)}")
            if k > i and hl[i] and hl[k] and zuege_kreuzen(hl[i], hl[k]):
                befund("hilfslinie_kreuzt", f"Hilfslinie von {_bez_mass(m)} kreuzt Hilfslinie von {_bez_mass(n)}")

    # Hinweislinie kreuzt Maß- oder andere Hinweislinie, läuft durch eine Pfeilspitze (Z-LES-2); kreuzt sie eine
    # Hilfslinie, ist das ein Hinweis (Z-LES-1, `hinweislinie_kreuzt_hilfslinie`); in der eigenen Bohrung berührt sie
    # die Hilfslinie nur (`_in_eigener_bohrung`)
    ansichten = {v.name: v for v in ist.ansichten}
    for j, a in enumerate(angaben):
        if not hw[j]:
            continue
        for i, m in enumerate(masse):
            v = ansichten.get(m.ansicht)
            kanten = (v.kanten or ()) if v is not None else ()
            faktor = _massstab_faktor(v.massstab) if v is not None else None
            teile = [t for t, ja in (("Pfeilspitze", _durch_pfeil(a, m)),
                                     ("Maßlinie", bool(ml[i]) and zuege_kreuzen(hw[j], ml[i]))) if ja]
            if teile:
                befund("hinweislinie_kreuzt", f"Hinweislinie von {_bez_angabe(a)} kreuzt {_bez_mass(m)}: "
                                              f"{', '.join(teile)}")
            if hl[i] and _hinweis_kreuzt_hilfslinie(a, hw[j], m, hl[i], kanten, faktor):
                befund("hinweislinie_kreuzt_hilfslinie", f"Hinweislinie von {_bez_angabe(a)} kreuzt {_bez_mass(m)}: "
                                                         "Hilfslinie")
        for k in range(j + 1, len(angaben)):
            if hw[k] and zuege_kreuzen(hw[j], hw[k]):
                befund("hinweislinie_kreuzt", f"Hinweislinie von {_bez_angabe(a)} kreuzt Hinweislinie von "
                                              f"{_bez_angabe(angaben[k])}")

    # Linie auf der Schnittlinie (kollinear > KOLLINEAR_MIN_MM, Z-LES-2) bzw. quer zu ihr (Z-LES-1); Deckung gewinnt
    linien = [(f"Linie von {_bez_mass(m)}", ml[i] + hl[i]) for i, m in enumerate(masse)] + \
             [(f"Hinweislinie von {_bez_angabe(a)}", hw[j]) for j, a in enumerate(angaben)]
    for v in ist.ansichten:
        schnitt = _zug(v.schnittlinie) if v.art == "schnitt" and v.schnittlinie else []
        for bez, strecken in linien if schnitt else ():
            deckung = max((max(deckungsgleich(p, s), deckungsgleich(s, p)) for p in schnitt for s in strecken),
                          default=0.0)
            if deckung > KOLLINEAR_MIN_MM:
                befund("linie_auf_schnittlinie", f"{bez} liegt {zahl(round(deckung, 1))} mm auf der Schnittlinie "
                                                 f"{_bez_ansicht(v)}")
            elif strecken and zuege_kreuzen(strecken, schnitt):
                befund("kreuzt_schnittlinie", f"{bez} quert die Schnittlinie {_bez_ansicht(v)}")

    # Hilfslinie durch den Körper, obwohl die Gegenseite weniger Kanten kreuzte (Z-LES-2); Stücke auf einer Kante
    # zählen nicht (`_ohne_deckung`), ein Deckungsende an einer inneren Kante schon (`_koerperkreuzungen`)
    for i, m in enumerate(masse):
        v = ansichten.get(m.ansicht)
        if not hl[i] or v is None or not v.kanten:
            continue
        box = (min(p[0] for k in v.kanten for p in k), min(p[1] for k in v.kanten for p in k),
               max(p[0] for k in v.kanten for p in k), max(p[1] for k in v.kanten for p in k))
        hier = sum(_koerperkreuzungen(s, v.kanten, box) for s in hl[i])
        gegen = sum(_koerperkreuzungen(_gegenseite(s, box), v.kanten, box) for s in hl[i])
        if hier > gegen:
            befund("hilfslinie_durch_koerper", f"Hilfslinien von {_bez_mass(m)} kreuzen {hier} Körperkanten, auf der "
                                               f"Gegenseite {gegen}")

    # Ansichts- oder Schnittbeschriftung überdeckt bzw. wird überdeckt (Z-LES-2): Kästen echt überlappend, Linien im
    # Inneren (um die Toleranz verkleinert: eine Linie am Rand berührt nur)
    lagen = _beschriftungen(ist, pdf_texte)
    beschriftet = [v for v in ist.ansichten if v.name in lagen]
    for n, v in enumerate(beschriftet):
        r = lagen[v.name]
        innen = (r[0] + TOL_MM, r[1] + TOL_MM, r[2] - TOL_MM, r[3] - TOL_MM)

        def text_trifft(t: Rechteck | None) -> bool:
            """Text gegen Text; meldet das PDF dasselbe Paar schon als `text_ueber_text`, nicht noch einmal."""
            return (t is not None and rechtecke_ueberlappen(r, t)
                    and not any(rechtecke_ueberlappen(q, r) and rechtecke_ueberlappen(q, t)
                                for q in pdf_text_ueber_text))

        def linie_trifft(strecken) -> bool:
            return any(rechteck_trifft(innen, s) for s in strecken)

        # je Objekt (Beschriftung, Maß, Angabe, Ansicht) die getroffenen Teile: höchstens ein Befund je Paar
        paare: list[tuple[str, list[str]]] = [(f"Beschriftung {_bez_ansicht(w)}", ["Text"] if text_trifft(lagen[w.name])
                                               else []) for w in beschriftet[n + 1:]]
        for i, m in enumerate(masse):
            paare.append((_bez_mass(m), [t for t, ja in (("Maßzahl", text_trifft(m.zahl)),
                                                          ("Maßlinie", linie_trifft(ml[i])),
                                                          ("Hilfslinie", linie_trifft(hl[i]))) if ja]))
        for j, a in enumerate(angaben):
            if _ist_ansichtsbeschriftung(a, ist):   # die Beschriftung selbst bzw. eine andere (Paar oben)
                continue
            paare.append((f"Angabe {_bez_angabe(a)}", [t for t, ja in (("Kasten", text_trifft(a.rechteck)),
                                                                       ("Hinweislinie", linie_trifft(hw[j]))) if ja]))
        for w in ist.ansichten:
            paare.append((f"Ansicht {w.name}", [t for t, ja in (
                ("Kanten", linie_trifft(w.kanten or ())),
                ("Schnittlinie", w.art == "schnitt" and linie_trifft(_zug(w.schnittlinie or ())))) if ja]))
        for bez, teile in paare:
            if teile:
                befund("beschriftung_ueberdeckt", f"Beschriftung {_bez_ansicht(v)} und {bez} überdecken sich: "
                                                  f"{', '.join(teile)}")

    # außerhalb: Maßzahl oder Angabe ragt aus dem Zeichenfeld (`blatt.zeichenfeld`) oder liegt im Schriftfeld, Logo
    # oder Band der Sammelangaben (wie `zeichnen`); Angaben ohne Hinweislinie (Sammelangaben, Rauheitsfeld) stehen
    # dort, sie prüft nur das Zeichenfeld
    if ist.format_ in FORMATE:
        feld = zeichenfeld(ist.format_)
        sperren = belegt(ist.format_, satz) + ([band] if band else [])

        def raus(r: Rechteck, mit_sperren: bool) -> bool:
            return (r[0] < feld[0] - TOL_MM or r[1] < feld[1] - TOL_MM or r[2] > feld[2] + TOL_MM
                    or r[3] > feld[3] + TOL_MM or (mit_sperren and any(rechtecke_ueberlappen(r, s) for s in sperren)))

        for m in masse:
            if m.zahl is not None and raus(m.zahl, True):
                befund("ausserhalb", f"Maßzahl von {_bez_mass(m)} außerhalb des Zeichenfelds oder im Schriftfeld")
        for j, a in enumerate(angaben):
            if a.rechteck is not None and raus(a.rechteck, bool(hw[j]) or a.art in ("form_lage", "bezug")):
                befund("ausserhalb", f"Angabe {_bez_angabe(a)} außerhalb des Zeichenfelds oder im Schriftfeld")

    luecken = _datenluecken(ist, lagen)
    gruende = {}
    for art, daten in _GEO_DATEN.items():
        fehlt = [luecken[d] for d in daten if d in luecken]
        if fehlt:
            gruende[art] = f"{art} nicht geprüft – nicht gelesen: {'; '.join(fehlt)}"
    return befunde, gruende


def lesbarkeit_geometrie(ist: Ist, regeln: list[Regel], pdf_texte: list[tuple[str, Rechteck]] | None,
                         satz: fs.Formatsatz = fs.SW_STANDARD, band: Rechteck | None = None,
                         pdf_text_ueber_text: list[Rechteck] | tuple = ()) -> tuple[list[dict], list[str]]:
    """Lesbarkeit aus der Rückleser-Geometrie (Blatt-mm): Befunde `{regel, merkmal, text}` (Merkmal = Befundart, Text
    nennt Maß bzw. Angabe und Ansicht) und je Teilprüfung, der Rückleserdaten fehlen, ein Grund („<Befundart> nicht
    geprüft – nicht gelesen: …“; mit fehlenden Daten läuft sie über das Vorhandene, Befunde zählen). Befundarten:
    `masslinie_kreuzt_masslinie`, `hinweislinie_kreuzt`, `linie_auf_schnittlinie`, `hilfslinie_durch_koerper`,
    `beschriftung_ueberdeckt`, `ausserhalb` (Regel über `les_regel`), `hilfslinie_kreuzt`, `kreuzt_schnittlinie`,
    `hinweislinie_kreuzt_hilfslinie` (immer Z-LES-1). Die Gründe nennen auch `hilfslinie_in_fremder_ansicht` und `hilfslinie_durch_schraffur`, deren Befunde
    eigene Funktionen liefern. `pdf_texte`: Rückfall für die Lage der Beschriftung; `band`: Band der Sammelangaben
    (Sperrfläche für `ausserhalb` wie in `zeichnen`); `pdf_text_ueber_text`: Rechtecke der PDF-Befunde
    `text_ueber_text` – dasselbe Paar Beschriftung/Text meldet die Geometrie nicht noch einmal. Je Paar
    Beschriftung/Objekt höchstens ein Befund (die getroffenen Teile im Text). Ø-/R-Maße, deren Maßlinien sich nur im
    gemeinsamen Kreismittelpunkt kreuzen (konzentrische Kreise), kreuzen nicht. Messlauf Task 11: Eine Hinweislinie
    berührt die Hilfslinie, die an derselben Bohrung beginnt, im Kreis nur (`_in_eigener_bohrung`); Stücke einer
    Hilfslinie auf einer Körperkante queren den Körper nicht (`_ohne_deckung`)."""
    befunde, gruende = _geometrie(ist, regeln, pdf_texte, satz, band, pdf_text_ueber_text)
    return befunde, list(gruende.values())


def ausserhalb_gerechnet(ist: Ist) -> bool:
    """Rechnet `lesbarkeit_geometrie` `ausserhalb` für die Maßzahlen selbst (Format bekannt, Zahl jedes Maßes gelesen)?
    Dann ist die Meldung `LESBARKEIT: ausserhalb` von `swki zeichnen` zu einer Maßzahl nur Bericht (Design §5.1); zu
    Angaben bleibt sie Befund, weil die Geometrie Angaben ohne Hinweislinie nur gegen das Zeichenfeld prüft
    (`zeichnen` auch gegen Schriftfeld, Logo und Band)."""
    return ist.format_ in FORMATE and all(m.zahl is not None for m in ist.masse)


def pruefe_lesbarkeit(pdf: Path | None, format_: str, regeln: list[Regel], rahmen_texte: tuple[str, ...] = (),
                      satz: fs.Formatsatz = fs.SW_STANDARD, ist: Ist | None = None, band: Rechteck | None = None) -> dict:
    """Z-LES-1 (Hinweis) und Z-LES-2 (hart, Berichtsmodus siehe `les_regel`): Befunde der PDF-Prüfung und der
    Rückleser-Geometrie (`lesbarkeit_geometrie`, Hilfslinien in fremder Ansicht und durch die Schraffur) stehen in
    `maengel`. Ohne PDF, mit unbekanntem Format oder ohne pymupdf ist die PDF-Prüfung nicht gelaufen (`unpruefbar`, mit
    Grund); die Geometrie läuft trotzdem. `rahmen_texte` (Task 4b): Texte der Toleranzrahmen; ihre Zeilen im PDF gehen
    als gelegte Rahmen an `pruefe_pdf` (`rahmen=`), sonst gälte jede Zelltrennlinie als Linie durch den Text.

    Stand: Z-LES-2 ist nur True, wenn alle Teilprüfungen liefen (PDF und jede Z-LES-2-Befundart der Geometrie); fehlen
    Rückleserdaten (oder `ist`), ist sie nicht gelaufen, der Grund steht im `hinweis`. Im Berichtsmodus ist der Stand von
    Z-LES-2 immer None und `ok` bleibt wie vor Z-LES-2 (fehlende Geometrie ändert es nicht)."""
    ids = ("Z-LES-1", "Z-LES-2")
    braucht_texte = ist is not None and any(_norm(v.beschriftung) and v.beschriftung_lage is None
                                            for v in ist.ansichten)
    pdf_grund, pdf_texte, befunde = None, None, []
    if pdf is None:
        pdf_grund = "kein PDF: Lesbarkeit nicht geprüft"
    elif format_ not in FORMATE:
        pdf_grund = f"Format {format_} unbekannt: Lesbarkeit nicht geprüft"
    else:
        try:
            alle = texte(pdf) if (rahmen_texte or braucht_texte) else None
            rahmen = tuple((t, r) for t, r in alle if t in set(rahmen_texte)) if rahmen_texte else ()
            befunde = pruefe_pdf(pdf, _ausschluss(format_, satz), rahmen=rahmen)
            pdf_texte = alle
        except ImportError:
            pdf_grund = "pymupdf fehlt (Extra pdf): Lesbarkeit nicht geprüft"
    if ist is None:
        geo, gruende = [], {"rueckleser": "Rückleser-Geometrie fehlt (kein Ist): Kreuzungen, Schnittlinie, Körper, "
                                          "Beschriftung, außerhalb nicht geprüft"}
    else:
        geo, gruende = _geometrie(ist, regeln, pdf_texte, satz, band,
                                  [b.rechteck_mm for b in befunde if b.art == "text_ueber_text"])
    maengel = (hilfslinien_in_fremder_ansicht(ist, regeln) + hilfslinien_durch_schraffur(ist, regeln)
               if ist is not None else []) + geo
    for b in befunde:
        text = f"{b.art}: {b.text}" + (f" mit {b.anderes}" if b.anderes else "")
        regel_id = les_regel() if b.art in _LES_2_ARTEN else "Z-LES-1"
        maengel.append(_mangel(regeln, regel_id, b.art, f"{text} (bei {b.rechteck_mm[0]:.0f}/{b.rechteck_mm[1]:.0f} mm)"))
    les_2_fehlt = pdf_grund is not None or any(art not in _GEO_LES_1 for art in gruende)
    hinweis = "; ".join(gruende.values()) or None
    nicht = ("Z-LES-2",) if (les_2_fehlt or not Z_LES_2_SCHARF) else ()
    d = _pruefung("lesbarkeit", regeln, ids, maengel, unpruefbar=pdf_grund, hinweis=hinweis, nicht_gelaufen=nicht)
    if not Z_LES_2_SCHARF:   # Berichtsmodus: `ok` wie bisher (ohne den Stand von Z-LES-2)
        d["ok"] = _pruefung("lesbarkeit", regeln, ids, maengel, unpruefbar=pdf_grund)["ok"]
    return d


# --- Soll-Lücken und Gesamturteil -----------------------------------------------------------------------------------------

_LES, _VOLL = ("lesbarkeit", "Z-LES-1"), ("vollstaendig", "Z-VOLL-1")
# Meldungscode (Maßplan, `swki zeichnen`, Rückleser) → (Prüfung, Regel): die Meldung ist ein Mangel dieser Regel
# (Plan Z1.4 Task 4b, Nachtrag 2). Hinweisregeln (Z-LES-1) machen `ok` None, nie False.
MELDUNG_REGEL: dict[str, tuple[str, str]] = {
    # Lesbarkeit und Lage der Anmerkungen (Hinweis)
    "ANMERKUNG_KREUZT": _LES, "ANMERKUNG_ZU_NAH": _LES, "ANGABE_ZU_NAH": _LES, "ANSATZ_NICHT_FREI": _LES,
    "LESBARKEIT": _LES, "LESBARKEIT_UNGEPRUEFT": _LES, "SCHRAFFUR_UNGELESEN": _LES, "ANMERKUNG_NICHT_UMGEHAENGT": _LES,
    "MASSE_NICHT_ANGEORDNET": _LES, "HILFSLINIE_NICHT_MITTELLINIE": _LES,
    "ANSICHTEN_ENG": _LES,   # Nutzer 04.12.2026: Lücke reicht nicht für die Maße beider Ansichten
    # Sammelangaben im PDF (`anforderungen_setzen.sammel_pruefen`, Review 4b I3; den Ankerpunkt je Notiz prüft seit dem
    # Gesamtreview (c) `pruefe_sammelangaben` selbst). Vorher: eine Notiz unter dem Blatt (gescheitertes
    # `SetPosition2`) erfüllte Z-SAM-1/2/4/6 trotzdem. Fehlt eine Zeile im PDF, fehlt die Sammelangabe (Z-SAM-1, hart). Läuft eine Zeile über das Band
    # hinaus oder überdeckt sie das Rauheitsfeld, steht sie noch auf dem Blatt: ein Lesbarkeitshinweis – außer den
    # Texten des Rauheitsfelds, die nahe dem Schriftfeld stehen müssen (Z-SAM-7, `_SAMMEL_RAUHEIT_REGEL`).
    "SAMMELANGABE_FEHLT": ("sammelangaben", "Z-SAM-1"), "SAMMELANGABE_UEBERLAUF": _LES,
    # Bezeichnung der Ansichten, sichtbarer Bezug
    "EINZELHEIT_BUCHSTABE": ("ansichten", "Z-ANS-2"), "SCHNITT_BUCHSTABE": ("ansichten", "Z-ANS-2"),
    "BEZUG_OHNE_KANTE": ("ansichten", "Z-ANS-1"), "MITTELLINIE_NICHT_GEZEICHNET": ("ansichten", "Z-ANS-1"),
    "KREUZ_NICHT_GESETZT": ("ansichten", "Z-ANS-1"),   # Nutzer 05.12.2026: Bogenmitte mit Maß ohne Mittelpunktkreuz
    # Plan 2026-12-04 Punkt 4: Bohrungsangabe in einer Ansicht von der Gegenseite (Senkung, Fase, Sackloch verdeckt)
    "ANGABE_GEGENSEITE": ("ansichten", "Z-ANS-1"),
    # Anforderungen: Regel der Angabe
    "TOLERANZ_NICHT_GESETZT": ("toleranzen", "Z-TOL-1"), "TOLERANZ_OHNE_MASS": ("toleranzen", "Z-TOL-1"),
    "TOLERANZ_MEHRDEUTIG": ("toleranzen", "Z-TOL-1"), "FORM_LAGE_IT_OHNE_TABELLE": ("toleranzen", "Z-TOL-1"),
    "TOLERANZ_NICHT_UEBERTRAGEN": ("toleranzen", "Z-TOL-1"),   # Review 04.12. (4): neues Lagemaß ohne die Toleranz
    "FUNKTION_UNBEKANNT": ("toleranzen", "Z-TOL-1"),
    "RAUHEIT_NICHT_GESETZT": ("toleranzen", "Z-TOL-4"), "RAUHEIT_NUR_EINE_INSTANZ": ("toleranzen", "Z-TOL-4"),
    "FORM_LAGE_NICHT_GESETZT": ("toleranzen", "Z-TOL-5"), "FORM_LAGE_NICHT_UNTERSTUETZT": ("toleranzen", "Z-TOL-5"), "FORM_LAGE_NUR_EINE_INSTANZ": ("toleranzen", "Z-TOL-5"),
    "BEZUG_NICHT_GESETZT": ("toleranzen", "Z-TOL-6"),   # Plan nennt Z-TOL-3; Bezüge sind im Katalog Z-TOL-6
    "SAMMELANGABEN_NICHT_GESETZT": ("sammelangaben", "Z-SAM-1"),
    # Formatsatz mit Feldern (Z1.5): Wert fehlt im Feld bzw. ragt hinaus – Regel steht am Ende der Meldung
    # (`_regel_der_meldung`); fehlt eine Eigenschaft im Teil (Lauf vor dem 28.11.2026 gebaut), Z-SCH-1 (Auftrag)
    "SCHRIFTFELD_WERT_FEHLT": ("sammelangaben", "Z-SAM-1"), "SCHRIFTFELD_UEBERLAUF": ("sammelangaben", "Z-SAM-1"),
    "SCHRIFTFELD_EIGENSCHAFT_FEHLT": ("schriftfeld", "Z-SCH-1"),
    # Plan 2026-12-04 Aufgabe B: Feldnotiz der Zeichnungsnummer, des Werkstoffs oder Ausgabedatums nicht auf die
    # Zeichnung umgehängt – das Feld zeigt dann die Eigenschaft des Teils
    "SCHRIFTFELD_VERKNUEPFUNG": ("schriftfeld", "Z-SCH-1"),
    # Zeichnungshinweise als Notiz über dem Firmen-Schriftfeld (Nutzer 29.11.2026): fehlt bzw. nicht gesetzt = Mangel der
    # Hinweisregel, außerhalb des Bands ein Lesbarkeitshinweis (wie SAMMELANGABE_UEBERLAUF; die Lage prüft Z-SAM-8 selbst)
    "ZEICHNUNGSHINWEIS_FEHLT": ("sammelangaben", "Z-SAM-8"), "ZEICHNUNGSHINWEIS_NICHT_GESETZT": ("sammelangaben", "Z-SAM-8"),
    "ZEICHNUNGSHINWEIS_UEBERLAUF": _LES,
    # Vollständigkeit: Maß bzw. Angabe fehlt oder steht doppelt
    "MASS_NICHT_DAUERHAFT": _VOLL, "MASS_NICHT_GEPLANT": _VOLL, "MASS_NICHT_GESETZT": _VOLL, "MASS_OHNE_ANSICHT": _VOLL,
    "KLAMMER_NICHT_GESETZT": _VOLL,   # Gesamtmaß ohne Klammern: als Hilfsmaß fehlt es (Kamerahalter 05.12.2026)
    "ANGABE_NICHT_GESETZT": _VOLL, "ANGABE_OHNE_ANSICHT": _VOLL, "ANGABE_OHNE_HINWEISLINIE": _VOLL,
    "ANGABE_UNBEKANNT": _VOLL, "ANGABE_UNVOLLSTAENDIG": _VOLL, "ANGABE_OHNE_ACHSE": _VOLL,
    "RUECKLESEN_UNVOLLSTAENDIG": _VOLL,
    "ANGABE_DOPPELT": ("vollstaendig", "Z-VOLL-2"), "ANMERKUNG_DOPPELT": ("vollstaendig", "Z-VOLL-2"),
    "MASS_NICHT_GELOESCHT": ("vollstaendig", "Z-VOLL-2"),
}
# Codes, die nur im Bericht stehen (kein Mangel), mit Begründung. Alles andere ist ein unbekannter Code → Z-VOLL-1.
NUR_BERICHT: dict[str, str] = {
    "FUNKTION_UNBESTAETIGT": "C-Werte bestätigt der Nutzer (CLAUDE.md, Zeichnungsableitung); Hinweis",
    "GEOMETRIE_UNGELESEN": "Lücke der Geometrie; die betroffene Teilprüfung entfällt mit Grund (Rückleser, Plan "
                           "2026-12-05 Task 8; der Grund steht im `hinweis` der Lesbarkeit)",
    "PLATZIERUNG_NICHT_GESCHRIEBEN": "Regressionsblatt für den Nachlauf (Spec 2026-12-05 §5.5) fehlt; betrifft die "
                                     "Prüfung des Codes, nicht die Zeichnung",
    "LAUF_NICHT_BESTANDEN": "Urteil über das Teil, nicht über die Zeichnung (Zeichnung nur zur Ansicht)",
    "ZEICHNUNG_ENTFAELLT": "Nutzer 29.11.2026: nur gefräste, gedrehte, geschliffene oder erodierte Teile werden abgeleitet; "
                           "Druckteile und Kaufteile nicht – es gibt keine Zeichnung, die einen Mangel haben könnte",
    "VERFAHREN_FEHLT": "Hinweis an die Spec (rückwärtskompatibel ohne `verfahren` gezeichnet), kein Mangel der Zeichnung",
    "FREIGABE_AUFTRAG_VERALTET": "Freigabe der Baugruppe bzw. Änderung des Auftrags; verbindlich für die Zeichnung ist die "
                                 "Freigabe der Teil-Spec (wie beim Einzelteil)",
    "ANSICHT_DICHT": "Maß ist gezeichnet; die Obergrenze je Ansicht ist Hausregel, Lesbarkeit prüft Z-LES-1",
    "ANSICHT_VOLL": "wie ANSICHT_DICHT",
    "EINZELHEIT": "Protokoll der Ansichtswahl; Maße prüft „vollständig“, die Einzelheit Z-ANS-3",
    "EINZELHEIT_NICHT_FUER": "Protokoll der Ansichtswahl (kein Merkmal ausgelagert)",
    "EINZELHEIT_NICHT_ERZEUGT": "Protokoll der Ansichtswahl; Dichte zeigt Z-LES-1",
    "EINZELHEIT_ZU_GROSS": "Protokoll der Ansichtswahl",
    "ANSICHT_GERATEN": "Ansichtswahl ohne Anker; die Darstellung beurteilt der Zeichnungsprüfer",
    "ANSICHT_NICHT_GELOESCHT": "Ansicht ohne Maß blieb; beurteilt der Zeichnungsprüfer (kein Maß fehlt)",
    "SCHNITT_NICHT_ERZEUGT": "Projektion statt Schnitt; lineare Maße (auch Ø im Längsschnitt) ohne sichtbaren Bezug "
                             "meldet Z-ANS-1 über `verdeckt`, unlesbare Hilfslinien RUECKLESEN_UNVOLLSTAENDIG; Ø-, R- "
                             "und Winkelmaße prüft `verdeckt` nicht (None, bekannte Grenze: beurteilt der "
                             "Zeichnungsprüfer)",
    "SCHNITT_NICHT_UNTERSTUETZT": "wie SCHNITT_NICHT_ERZEUGT",
    "RUECKLESEN_NICHT_GESCHLOSSEN": "Zustand von SolidWorks nach dem Lesen, nicht der Zeichnung (SHA-Vergleich zeigt, "
                                    "dass nichts geändert ist); vor dem nächsten Lauf von Hand schließen",
    "ZEICHNUNG_GEAENDERT": "Kopfprüfung: `zeichnung_pruefen` setzt bestanden False",
    "ZEICHNUNG_PLAN_VERALTET": "Kopfprüfung: `zeichnung_pruefen` setzt bestanden False",
    "FUNKTIONEN_VERALTET": "Kopfprüfung (Gesamtreview C1): Tabellenstand von funktionen.yaml ≠ Freigabe; "
                           "`zeichnung_pruefen` setzt bestanden False, `swki zeichnen` bricht ab",
    "PDF_VERWORFEN": "Folge der Kopfprüfung; Lesbarkeit dann nicht geprüft (ok None)",
    "FORMAT_ERSATZ": "Z1.5: der Formatsatz hat das gewollte Blattformat nicht, das nächstgrößere ist genommen (Hinweis)",
    "SCHRIFTFELD_EINGEPASST": "Z1.5: Schrift eines Felds verkleinert, damit der Wert ins Feld passt (Protokoll); ob er "
                              "passt, prüft SCHRIFTFELD_UEBERLAUF",
    "ZEICHNUNGSNUMMER_LANG": "Hinweis an die Spec (Plan 2026-12-04 Punkt 6): `zeichnungsnummer` setzen; die Nummer steht "
                             "eingepasst im Feld (SCHRIFTFELD_EINGEPASST), ob sie passt, prüft SCHRIFTFELD_UEBERLAUF",
    "WERKSTOFF_BIBLIOTHEKSNAME": "Hinweis an die Spec (Plan 2026-12-04 Punkt 7): `werkstoff` setzen; das Feld zeigt "
                                 "`material` wie in der Spec, geprüft unter Z-SAM-5",
    "MASSBEZUG_UNGEPRUEFT": "Protokoll (Plan 2026-12-04 Punkt 1): das Quadermodell kann die Lage zum Ursprung nicht "
                            "entscheiden, der Maßplan bleibt wie bisher; ein Maß ohne sichtbaren Bezug meldet am Blatt "
                            "BEZUG_OHNE_KANTE (Z-ANS-1), eine Maschinenkoordinate beurteilt der Zeichnungsprüfer",
    "MASS_ENTFAELLT": "Protokoll (Plan 2026-12-04 Punkt 2, Review 04.12. (6)): Doppelmaß einer berührenden Strecke "
                      "bzw. Tiefe eines durchgehenden Schnitts; ob das Teil vollständig bemaßt ist, prüft Z-VOLL-1 "
                      "und der Zeichnungsprüfer",
    "GESAMTMASS_HILFSMASS": "Protokoll (Zeichnungsprüfer lauf-6 Kamerahalter, 05.12.2026): Gesamtmaß einer Achse, das "
                            "die Kette der Features festlegt, als Hilfsmaß in Klammern geplant; ob es auf dem Blatt "
                            "steht, prüft Z-VOLL-1",
    "ANSICHT_RICHTUNG": "Protokoll (Plan 2026-12-04 Punkt 4): Blickrichtung einer Ansicht nicht an der Ansicht lesbar, "
                        "nach Projektionsmethode 1 angenommen; eine Angabe von der Gegenseite meldet ANGABE_GEGENSEITE",
}
_CODE = re.compile(r"^([A-Z][A-Z_]+):")
_SAMMEL_RAUHEIT_REGEL = ("sammelangaben", "Z-SAM-7")


def _regel_der_meldung(code: str, meldung: str) -> tuple[str, str]:
    """`MELDUNG_REGEL`, bei den Sammelangaben im PDF je Zeile: die Texte des Rauheitsfelds (`SAMMEL_RAUHEIT_FELD`) sind
    Z-SAM-7."""
    if code in ("SAMMELANGABE_FEHLT", "SAMMELANGABE_UEBERLAUF") and any(
            meldung.partition(": ")[2].startswith("„" + z + "“") for z in SAMMEL_RAUHEIT_FELD):
        return _SAMMEL_RAUHEIT_REGEL
    if code in ("SCHRIFTFELD_WERT_FEHLT", "SCHRIFTFELD_UEBERLAUF") and (t := _REGEL_AM_ENDE.search(meldung)):
        return ("schriftfeld" if t.group(1).startswith("Z-SCH") else "sammelangaben"), t.group(1)
    return MELDUNG_REGEL[code]


def meldungscode(meldung: str) -> str | None:
    t = _CODE.match(meldung or "")
    return t.group(1) if t else None


# `zeichnen` nennt eine Maßzahl außerhalb „<Ansicht>/<h|v><+|->“ (`platz` aus `_reihen_anlegen`), eine Angabe mit
# ihrer ersten Zeile
_MASSZAHL_AUSSERHALB = re.compile(r"^ausserhalb „[^“]*/[hv][+-]“")


def soll_luecken(meldungen: list[str], selbst_gerechnet: tuple[str, ...] = ()) -> list[dict]:
    """Meldungen (Maßplan `massplan_meldungen`, Übergabe von `swki zeichnen`, Rückleser) nach `MELDUNG_REGEL` als
    Mängel `{pruefung, regel, merkmal, text}`; gleicher Text zählt einmal. Codes aus `NUR_BERICHT` bleiben Meldungen.
    Ein unbekannter Code (oder eine Meldung ohne Code) ist ein Mangel Z-VOLL-1 „unbekannte Zeichnungsmeldung“ – nie
    still (Plan Task 4b, Nachtrag 2). `selbst_gerechnet`: weitere Befundarten hinter `LESBARKEIT:`, die die Prüfung
    an diesem Blatt selbst erhebt: nur Bericht; `ausserhalb` (wenn `ausserhalb_gerechnet`) nur zu Maßzahlen."""
    aus, gesehen = [], set()
    for meldung in meldungen:
        if meldung in gesehen:
            continue
        gesehen.add(meldung)
        code = meldungscode(meldung)
        if code in NUR_BERICHT:
            continue
        rest = meldung.partition(": ")[2]
        if code == "LESBARKEIT":   # nach der Befundart hinter dem Code (Design 2026-12-05 §5.1)
            art = rest.split(" ", 1)[0]
            if art in _LES_SELBST_GEPRUEFT or (art in selbst_gerechnet
                                                and (art != "ausserhalb" or _MASSZAHL_AUSSERHALB.match(rest))):
                continue
            if art == "ausserhalb":
                aus.append({"pruefung": "lesbarkeit", "regel": les_regel(), "merkmal": art, "text": meldung})
                continue
        if code in MELDUNG_REGEL:
            pruefung, regel_id = _regel_der_meldung(code, meldung)
            merkmal = "sammelangabe" if code.startswith("SAMMELANGABE") else re.split(r"[\s:]", rest)[0]
            aus.append({"pruefung": pruefung, "regel": regel_id, "merkmal": merkmal, "text": meldung})
        else:
            aus.append({"pruefung": "vollstaendig", "regel": "Z-VOLL-1", "merkmal": code or "meldung",
                        "text": f"unbekannte Zeichnungsmeldung: {meldung}"})
    return aus


# --- Zuordnung nach dem Rücklesen (Task 4b) -----------------------------------------------------------------------------

_ART_QUELLE = {"hinweis": "angabe", "rauheit": "rauheit", "form_lage": "form_lage", "bezug": "bezug"}


def _gehoert(features: tuple[str, ...], namen: set[str]) -> bool:
    """Wie `anforderungen_setzen._zum_merkmal`: Feature-Name im Merkmal (samt Muster/Spiegel) oder ein Unter-Feature
    `<id>_…` (Positionsskizze, Fase einer Normbohrung)."""
    return any(n in namen or any(n.startswith(z + "_") for z in namen) for n in features)


def _inhalt_gleich(a: IstAngabe, m: Mass) -> bool:
    if a.art == "hinweis":
        return angabentext(a.text) == angabentext(m.text)
    if a.art == "bezug":
        return normtext(a.text) == normtext(m.text)
    return _inhalt_ist(a.art, a) == _inhalt_plan(m)


def merkmale_zuordnen(ist: Ist, spec: dict, plan: list[Mass]) -> Ist:
    """Merkmal je Angabe aus den Features der angehängten Kante (`IstAngabe.features`), mit derselben
    `enthalten`-Logik wie beim Setzen (Merkmal, seine Muster und Spiegel, Unter-Features). Kandidaten sind die
    Plan-Merkmale mit einem Eintrag dieser Art; bei mehreren entscheidet der Inhalt (Text, Symbol + Wert + Bezug).
    Bleibt es mehrdeutig, heißt das Merkmal „a/b“ (Review 4b, I1): die inhaltsgleichen Kandidaten, passt der Inhalt zu
    keinem, alle Kandidaten – die Angabe deckt dann höchstens einen Eintrag eines dieser Merkmale (`_angaben_je_art`),
    sonst ist sie überzählig. Gehört die Kante zu keinem: die Feature-IDs der Spec an der Kante (mehrere mit „/“) –
    die Angabe ist dann überzählig an diesem Merkmal (harter Mangel). Ohne Feature-Namen bzw. ohne Spec-Feature: None,
    was ebenfalls ein harter Mangel „ohne Merkmal“ ist (nie ein Joker; der Rückleser meldet die fehlende Kante).
    Gesetzte Merkmale bleiben."""
    ids = [f["id"] for f in spec.get("features", [])]
    enthalten = {}
    for m in plan:
        if m.merkmal not in enthalten:
            enthalten[m.merkmal] = {m.merkmal} | {f["id"] for f in _enthalten(spec, m.merkmal)}
    neu = []
    for a in ist.angaben:
        quelle = _ART_QUELLE.get(a.art)
        if a.merkmal is not None or not a.features or quelle is None:
            neu.append(a)
            continue
        eintraege = [m for m in plan if m.quelle == quelle and _gehoert(a.features, enthalten[m.merkmal])]
        kandidaten = sorted({m.merkmal for m in eintraege})
        if len(kandidaten) > 1:
            gleich = sorted({m.merkmal for m in eintraege if _inhalt_gleich(a, m)})
            merkmal = "/".join(gleich or kandidaten)
        elif kandidaten:
            merkmal = kandidaten[0]
        else:
            eigene = sorted({i for i in ids if _gehoert(a.features, {i})})
            merkmal = "/".join(eigene) or None
        neu.append(replace(a, merkmal=merkmal))
    return replace(ist, angaben=tuple(neu))


def masse_umbenennen(ist: Ist, zeichnungsmasse: dict[str, str] | None) -> Ist:
    """Zeichnungsmaße (`RD<n>@<Ansicht>`), die `swki zeichnen` aus Modellmaßen gemacht hat (Übergabe
    `zeichnungsmasse`: Modellmaß → Zeichnungsmaß), tragen wieder den Plan-Namen."""
    zurueck = {neu: alt for alt, neu in (zeichnungsmasse or {}).items()}
    if not zurueck:
        return ist
    return replace(ist, masse=tuple(replace(m, name=zurueck.get(m.name, m.name)) for m in ist.masse))


def _nachtragen(p: dict, regeln: list[Regel], neu: list[dict]) -> None:
    p["maengel"] = p["maengel"] + neu
    if any(regel(regeln, m["regel"]).art == "hart" for m in p["maengel"]):
        p["ok"] = False
    elif p["ok"] is True and neu:
        p["ok"] = None
    for m in neu:   # Stand je Regel fortschreiben (alte Berichte ohne `stand` bleiben ohne)
        if m["regel"] in p.get("stand", {}):
            if regel(regeln, m["regel"]).art == "hart":
                p["stand"][m["regel"]] = False
            elif p["stand"][m["regel"]] is True:
                p["stand"][m["regel"]] = None


def _sperrband(format_: str, spec: dict, satz: fs.Formatsatz) -> Rechteck | None:
    """Band der Sammelangaben bzw. der Hinweisnotiz (Formatsatz mit Feldern) wie in `zeichnen`: Sperrfläche für Maßzahlen
    und angehängte Angaben (`ausserhalb`)."""
    if format_ not in FORMATE:
        return None
    if satz.sammel_in_feldern:
        return hinweisband(format_, satz, hinweis_zeilen(hinweise_als_notiz(spec), satz))
    return sammelband_der_spec(format_, spec)


def bewerte(ist: Ist, plan: list[Mass], spec: dict, standard: dict, regeln: list[Regel], pdf: Path | None = None,
            meldungen=(), meldungen_soll=(), formatsatz: str | None = None, auftrag: str = "") -> dict:
    """Alle neun Prüfungen und das Gesamturteil. `bestanden`: keine harte Prüfung mit `ok is False`; Hinweise und
    „nicht prüfbar“ (`ok` None) stehen im Bericht, machen aber nie `ok False`. `meldungen_soll` (aus
    `massplan_meldungen(spec, protokoll)`), `meldungen` (Übergabe von `swki zeichnen`, Kopfprüfung) und die Meldungen
    des Rücklesers (`ist.meldungen`) werden über `MELDUNG_REGEL` Mängel (`soll_luecken`), alle bleiben in `meldungen`.
    Die Instanzzahl über dem Rahmen kommt aus `anforderungen_setzen.instanzen(spec, merkmal)`. `formatsatz`: aus der
    Übergabe von `swki zeichnen` (Z1.5; fehlt er: SW-Standard) – mit Feldern stehen Sammelangaben und Pflichtfelder im
    Schriftfeld des PDFs."""
    from swki.zeichnung.anforderungen_setzen import instanzen  # spät: das Modul zieht pywin32 nach

    anzahl = {m.merkmal: instanzen(spec, m.merkmal) for m in plan if m.quelle == "form_lage"}
    satz = fs.satz(formatsatz)
    ohne_sammel = ohne_sammelrauheit(ist, spec, satz)  # Rauheitsfeld: Z-SAM-7, keine Merkmalsrauheit (Nutzer 28.11.2026)
    pdf_texte = None
    if pdf is not None:
        try:
            pdf_texte = texte(pdf)
        except ImportError:   # ohne pymupdf: Schriftfeld auf dem Blatt nicht geprüft (wie die Lesbarkeit)
            pdf_texte = None
    pruefungen = {p["id"]: p for p in (
        pruefe_vollstaendig(ist, plan, regeln), pruefe_ueberbestimmt(ist, regeln),
        pruefe_toleranzen(ohne_sammel, plan, regeln, anzahl), pruefe_sammelangaben(ist, spec, regeln, satz, pdf_texte),
        pruefe_schriftfeld(ist, standard, regeln, pdf_texte, satz, spec, auftrag),
        pruefe_ansichten(ist, regeln, pdf_texte),
        pruefe_lesbarkeit(pdf, ist.format_, regeln, rahmen_texte(ist), satz, ist, _sperrband(ist.format_, spec, satz)),
        pruefe_gewinde(ist, plan, regeln, spec),
        pruefe_drehteil(ist, plan, regeln))}
    alle = list(dict.fromkeys(list(meldungen_soll) + list(meldungen) + list(ist.meldungen)))
    for luecke in soll_luecken(alle, ("ausserhalb",) if ausserhalb_gerechnet(ist) else ()):
        _nachtragen(pruefungen[luecke["pruefung"]], regeln, [{k: luecke[k] for k in ("regel", "merkmal", "text")}])
    return {"bestanden": all(p["ok"] is not False for p in pruefungen.values()),
            "nicht_geprueft": [p["id"] for p in pruefungen.values() if p["ok"] is None],
            "pruefungen": list(pruefungen.values()),
            "maengel": [{"pruefung": p["id"], **m} for p in pruefungen.values() for m in p["maengel"]],
            "meldungen": list(dict.fromkeys(list(meldungen) + list(meldungen_soll) + list(ist.meldungen)))}


def maschinell_entschieden(bericht: dict, regeln: list[Regel]) -> tuple[list[str], list[str]]:
    """Für den Prüfer-Auftrag (Design 2026-12-05 §5.3): (entschieden, offen) über alle Katalogregeln. Entschieden ist eine
    Regel nur, wenn ihre Prüfung (`Regel.pruefung`) im Bericht steht, dort ihr Stand True/False ist (gelaufen) und der
    Katalog `abdeckung: voll` sagt. Alles andere ist offen: `teil` mit der Lücke („Z-ANS-1 (teilweise: …)“), sonst die ID,
    bei Stand None mit dem `hinweis` der Prüfung, bei fehlender Prüfung mit „Prüfung fehlt im Bericht“. Ältere Berichte
    ohne `stand` gelten als nicht gelaufen."""
    pruefungen = {p.get("id"): p for p in bericht.get("pruefungen") or []}
    entschieden: list[str] = []
    offen: list[str] = []
    for r in regeln:
        p = pruefungen.get(r.pruefung)
        stand = None if p is None else (p.get("stand") or {}).get(r.id)
        if r.abdeckung == "voll" and stand is not None:
            entschieden.append(r.id)
        elif r.abdeckung == "teil":   # bei Stand None mit dem Grund der Prüfung (Review I3)
            hinweis = p.get("hinweis") if p is not None and stand is None else None
            offen.append(f"{r.id} (teilweise: {r.abdeckung_luecke}; {hinweis})" if hinweis
                         else f"{r.id} (teilweise: {r.abdeckung_luecke})")
        elif p is None:
            offen.append(f"{r.id} (Prüfung fehlt im Bericht)")
        elif stand is None and p.get("hinweis"):
            offen.append(f"{r.id} ({p['hinweis']})")
        else:
            offen.append(r.id)
    return sorted(entschieden), sorted(offen)
