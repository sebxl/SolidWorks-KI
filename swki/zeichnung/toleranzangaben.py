"""Zeichnungsableitung Z1.3 Stufe 4: Texte und Werte der Anforderungen (Toleranzen, Rauheit, Form/Lage, Behandlung,
Halbzeug, Sammelangaben), ohne SolidWorks."""

from dataclasses import dataclass

from swki.spec.ausdruck import AusdruckFehler, auswerten, namen
from swki.zeichnung.angaben import zahl

SAMMEL_RAUHEIT = "Ra 3,2"
# Sammelrauheit (Nutzer 28.11.2026): Rauheitsfeld über dem Schriftfeld (`sammelfeld.rauheitsfeld`) mit dem
# Rauheitssymbol nach ISO 1302:2002 (Feld a `SAMMEL_RAUHEIT`) und diesem Hinweis in zwei Zeilen; ersetzt die Textzeile
# „Oberflächen ohne Angabe: Ra 3,2“. Hier statt in `anforderungen_setzen` (pywin32), damit `pruefen` sie kennt.
SAMMEL_RAUHEIT_HINWEIS_ZEILEN = ("Alle Flächen ohne", "andere Angabe")
SAMMEL_RAUHEIT_HINWEIS = " ".join(SAMMEL_RAUHEIT_HINWEIS_ZEILEN)
SAMMEL_RAUHEIT_FELD = (SAMMEL_RAUHEIT,) + SAMMEL_RAUHEIT_HINWEIS_ZEILEN   # Textzeilen des Felds im PDF
# Kurzschreibweise der Feldwerte (Nutzer 28.11.2026 „Lieber kürzer schreiben“): die Feldbeschriftung steht schon im
# Schriftfeld, der Wert wiederholt sie nicht; im Band (Rückfall) steht derselbe Wert mit Vorsatz.
# Allgemeintoleranz mit Jahr (Nutzer 16.11.2026) als Eintrag „ISO 2768-m“ (recherche.md Kap. 7, B) plus „:1989“ –
# Vorschlag, Nutzer entscheidet (ergebnisse.md): 36,7 mm bei 3,5 mm Century Gothic im 40-mm-Feld (verfügbar 37,5);
# „ISO 2768-1:1989-m“ (40,8) und „ISO 2768-m (1989)“ (40,1) bräuchten Verkleinerung. m ist eine Klasse von Teil 1
# (Teil 2: H, K, L; zurückgezogen 2021), beide Teile sind von 1989 (recherche.md); am Normtext nicht geprüft.
ALLGEMEINTOLERANZ = "ISO 2768-m:1989"         # Feld „Allgemeintoleranz“ (Formatsatz krampe)
KANTEN = "−0,1 … −0,3"                       # Feld „Werkstückkanten ISO 13715“
TOLERIERUNG = "ISO 8015:2011"                # Feld „Bemerkung“, mit Jahr (62,0 mm samt „; Zeichnung maßgebend“ in 67,5)
MASSGEBEND = "Zeichnung maßgebend"           # Feld „Bemerkung“ (bis 28.11. „Maßgebend ist die Zeichnung“)
_ALLGEMEINTOLERANZ = f"Allgemeintoleranzen {ALLGEMEINTOLERANZ}"
_TOLERIERUNG = f"Tolerierung {TOLERIERUNG}"
_KANTEN = f"Kanten ISO 13715 {KANTEN}"
KONSTRUKTEUR = "swki"                        # Feld „Erstellt durch“ (Teil-Eigenschaft `Konstrukteur`)
# Arten der Oberflächenbehandlung (Feld „Oberflächenbehandlung“); die übrigen sind Wärmebehandlungen
_OBERFLAECHE = ("eloxieren", "hartanodisieren", "verzinken", "bruenieren", "beschichten")

# Codes aus der Symboldatei `C:\ProgramData\SOLIDWORKS\SOLIDWORKS <Jahr>\lang\german\gtol.sym`, Abschnitt #IGTOL
# („ISO-Form- und Lagetoleranzen“; Task 5, 27.11.: „<IGTOL-PARALLEL>“ erschien im Rahmen nicht; die Datei kennt PARA,
# POSI, SYMMETRY, SRUN „Lauf“, TRUN „Gesamtlauf (offen)“)
GTOL_SYMBOL = {
    "ebenheit": "<IGTOL-FLAT>", "rechtwinkligkeit": "<IGTOL-PERP>", "parallelitaet": "<IGTOL-PARA>",
    "rundheit": "<IGTOL-CIRC>", "zylindrizitaet": "<IGTOL-CYL>", "position": "<IGTOL-POSI>",
    "koaxialitaet": "<IGTOL-CONC>", "symmetrie": "<IGTOL-SYMMETRY>", "rundlauf": "<IGTOL-SRUN>",
    "gesamtlauf": "<IGTOL-TRUN>", "neigung": "<IGTOL-ANGULAR>", "geradheit": "<IGTOL-STRAIGHT>",
    "linienprofil": "<IGTOL-LPROF>", "flaechenprofil": "<IGTOL-SPROF>",
}

# Verfahren als Substantiv, wie in der Werkstatt üblich (Nutzer 28.11.2026: „Einsatzhärten“, nicht „einsatzgehärtet und
# angelassen“); die Oberflächenbehandlungen ebenso, damit beide Felder eine Schreibweise haben
_ART_WORT = {
    "haerten": "Härten", "haerten_anlassen": "Härten + Anlassen", "vergueten": "Vergüten",
    "einsatzhaerten": "Einsatzhärten", "randschichthaerten": "Randschichthärten",
    "nitrieren": "Nitrieren", "nitrocarburieren": "Nitrocarburieren", "gluehen": "Glühen", "eloxieren": "Eloxieren",
    "hartanodisieren": "Hartanodisieren", "verzinken": "Verzinken", "bruenieren": "Brünieren", "beschichten": "Beschichten",
}
# Grenzhärte im Regelfall (haerteangabe.md, Beleg A: CHD 550 HV1) – steht nicht da; jede andere schon
_GRENZHAERTE_REGEL = {"CHD": "550HV1"}


@dataclass(frozen=True)
class Toleranz:
    passung: str | None
    oben: float | None
    unten: float | None
    huelle: bool


@dataclass(frozen=True)
class FormLage:
    merkmal: str
    art: str
    symbol: str
    wert: str
    bezug: tuple[str, ...]
    mmr: bool


def toleranz_aus(passung: str | None, toleranz: dict | None, huelle: bool,
                 parameter: dict | None = None) -> Toleranz | None:
    """Toleranz eines Features; None, wenn weder Passung noch Abmaße vorliegen."""
    if passung is None and not toleranz:
        return None
    if passung is not None:
        return Toleranz(passung, None, None, bool(huelle))
    return Toleranz(None, auswerten(toleranz["oben"], parameter or {}), auswerten(toleranz["unten"], parameter or {}),
                     bool(huelle))


def parameter_toleranzen(spec: dict) -> dict[str, Toleranz]:
    """Toleranz je Parameter aus `toleranzen` der Spec (Reihenfolge wie in der Spec). Eine Passung ist ein Passmaß und
    trägt Ⓔ (Nutzer 16.11.2026), reine Abmaße nicht."""
    parameter = spec.get("parameter", {})
    aus = {}
    for name, t in (spec.get("toleranzen") or {}).items():
        passung = t.get("passung")
        toleranz = toleranz_aus(passung, None if passung else t, passung is not None, parameter)
        if toleranz is not None:
            aus[name] = toleranz
    return aus


def treibende_parameter(roh, toleranzen: dict[str, Toleranz]) -> list[str]:
    """Alle Parameter aus `toleranzen`, deren Name im Ausdruck `roh` ("=A/2") vorkommt (ganze Namen), in der
    Reihenfolge von `toleranzen`."""
    if not isinstance(roh, str) or not roh.startswith("="):
        return []
    try:
        vorhanden = namen(roh)
    except AusdruckFehler:
        return []
    return [p for p in toleranzen if p in vorhanden]


def treibender_parameter(roh, toleranzen: dict[str, Toleranz]) -> str | None:
    """Erster Parameter aus `treibende_parameter`; sonst None."""
    return next(iter(treibende_parameter(roh, toleranzen)), None)


def _vorzeichen(x: float) -> str:
    if x == 0:
        return "0"
    return ("+" if x > 0 else "−") + zahl(abs(x))


def toleranztext(t: Toleranz) -> str:
    """„H7“ bzw. „±0,02“ bzw. „+0,1/−0,05“, mit „ Ⓔ“ bei Hülle."""
    if t.passung is not None:
        text = t.passung
    elif abs(t.oben + t.unten) < 1e-9:
        text = "±" + zahl(t.oben)
    else:
        text = f"{_vorzeichen(t.oben)}/{_vorzeichen(t.unten)}"
    return text + " Ⓔ" if t.huelle else text


def rauheitstext(rauheit: dict) -> str:
    kenngroesse, wert = next(iter(rauheit.items()))
    return f"{kenngroesse} {zahl(wert)}"


# Arten, deren Rahmen eine Ø-Toleranzzone und theoretisch exakte Maße braucht; der Rahmen trägt heute nur „zahl(wert)“
# (Gesamtreview M2) – bis das unterstützt ist, Meldung FORM_LAGE_NICHT_UNTERSTUETZT (Z-TOL-5), nie still
OHNE_OE_ZONE = ("position", "koaxialitaet")


def form_lage_angaben(merkmal: str, eintraege: list[dict]) -> tuple[list[FormLage], list[str]]:
    """Form-/Lagetoleranzen eines Merkmals; Einträge mit IT-Grad statt Wert ergeben eine Meldung (keine Tabelle),
    Position und Koaxialität eine Meldung FORM_LAGE_NICHT_UNTERSTUETZT (`OHNE_OE_ZONE`; der Eintrag bleibt im Plan)."""
    angaben, meldungen = [], []
    for e in eintraege:
        if "wert" not in e:
            meldungen.append(f"FORM_LAGE_IT_OHNE_TABELLE: {merkmal} {e['art']} IT{e.get('it')} – keine ISO-286-Tabelle")
            continue
        if e["art"] in OHNE_OE_ZONE:
            meldungen.append(f"FORM_LAGE_NICHT_UNTERSTUETZT: {merkmal} {e['art']} {zahl(e['wert'])} – Ø-Toleranzzone "
                             "und theoretisch exakte Maße zeichnet swki noch nicht")
        angaben.append(FormLage(merkmal, e["art"], GTOL_SYMBOL[e["art"]], zahl(e["wert"]),
                                tuple(e.get("bezug", ())), bool(e.get("mmr", False))))
    return angaben, meldungen


def _abmass(w: float, plus: float | None, minus: float | None) -> str:
    """Kurz (Nutzer 28.11.2026): „w“ ohne Abmaße, „w ± a“ symmetrisch, „w +p“ (Minus 0), „w 0/−m“ (Plus 0),
    sonst „w +p/−m“. Ein Abmaß ≠ 0 steht immer da."""
    p, m = plus or 0, minus or 0
    if p == 0 and m == 0:
        return zahl(w)
    if p == m:
        return f"{zahl(w)} ± {zahl(p)}"
    if m == 0:
        return f"{zahl(w)} +{zahl(p)}"
    return f"{zahl(w)} {_vorzeichen(p)}/−{zahl(m)}"


def _haerte(h: dict) -> str:
    """„60 ± 2 HRC“, „58 +4 HRC“; ohne Abmaße Mindestwert „≥ 58 HRC“ (Klammern nach ISO 15787:2016 entfallen,
    Nutzer 28.11.2026 „kürzer“)."""
    if h.get("plus") is None and h.get("minus") is None:
        return f"≥ {zahl(h['wert'])} {h['verfahren']}"
    return f"{_abmass(h['wert'], h.get('plus'), h.get('minus'))} {h['verfahren']}"


def _tiefe(t: dict) -> str:
    """„CHD 0,8 +0,4“ (mm ist die Einheit der Zeichnung); Grenzhärte in Klammern nur, wenn sie vom Regelfall abweicht."""
    text = f"{t['art']} {_abmass(t['wert'], t.get('plus'), t.get('minus'))}"
    g = t.get("grenzhaerte")
    if g is not None and "".join(g.split()).upper() != _GRENZHAERTE_REGEL.get(t["art"]):
        text += f" ({g})"
    return text


def _verfahren(b: dict) -> str:
    """„Einsatzhärten“, mit „(930 °C, 4 h)“ nur aus `temperatur`/`dauer` der Spec, dann Zustand und Schicht."""
    text = _ART_WORT[b["art"]]
    klammer = [f"{zahl(b['temperatur'])} °C"] if "temperatur" in b else []
    klammer += [f"{zahl(b['dauer'])} h"] if "dauer" in b else []
    if klammer:
        text += f" ({', '.join(klammer)})"
    if b.get("zustand") == "vor_schleifen":
        text += ", vor dem Schleifen"
    if "schicht" in b:
        text += f" {b['schicht']['norm']} {b['schicht']['bezeichnung']}"
    return text


def behandlungstext(b: dict) -> str:
    """Behandlung als eine Zeile (Band im Rückfall): die Feldwerte von `behandlung_felder` mit „, “ – eine
    Schreibweise für Feld und Band (Nutzer 28.11.2026)."""
    return ", ".join(behandlung_felder(b).values())


def halbzeugtext(h: dict) -> str:
    text = f"Halbzeug: {h['art'].capitalize()} {h['norm']} – {h['masse'].replace(' x ', ' × ')}"
    for feld in ("toleranz", "zustand"):
        if feld in h:
            text += f", {h[feld]}"
    return text


def sammelangaben(spec: dict) -> list[str]:
    """Zeilen der Sammelangabe in fester Reihenfolge: Allgemeintoleranz, Tolerierung, Kanten, Maßgebend, Behandlungen,
    Halbzeug."""
    zeilen = [_ALLGEMEINTOLERANZ, _TOLERIERUNG, _KANTEN, MASSGEBEND]
    zeilen += [behandlungstext(b) for b in spec.get("behandlung", [])]
    if "halbzeug" in spec:
        zeilen.append(halbzeugtext(spec["halbzeug"]))
    return zeilen


# --- Felder des Firmen-Schriftfelds (Z1.5 vorgezogen, Nutzer 28.11.2026 „Ja, in die Felder“) ---------------------------


def behandlung_felder(b: dict) -> dict[str, str]:
    """Eine Behandlung auf die Felder Wärmebehandlung bzw. Oberflächenbehandlung (Art, Zustand, Schicht), Härte (samt
    Kernhärte) und Härtetiefe, kurz (Nutzer 28.11.2026). `behandlungstext` setzt sie zu einer Zeile zusammen."""
    aus = {"Oberflächenbehandlung" if b["art"] in _OBERFLAECHE else "Wärmebehandlung": _verfahren(b)}
    haerte = [_haerte(b["haerte"])] if "haerte" in b else []
    if "kernhaerte" in b:
        haerte.append("Kern " + _haerte(b["kernhaerte"]))
    if haerte:
        aus["Härte"] = ", ".join(haerte)
    if "tiefe" in b:
        aus["Härtetiefe"] = _tiefe(b["tiefe"])
    return aus


def halbzeug_felder(h: dict) -> dict[str, str]:
    """Halbzeug auf zwei Felder: Art, Norm und Lieferzustand ins Feld Halbzeug, Abmessungen und ihre Toleranz ins Feld
    Rohmaß (Rundstab: Ø vor dem Durchmesser, EN 10060 bezeichnet ihn mit der bloßen Zahl)."""
    halbzeug = f"{h['art'].capitalize()} {h['norm']}" + (f", {h['zustand']}" if "zustand" in h else "")
    masse = h["masse"].replace(" x ", " × ")
    if h["art"] == "rund" and not masse.startswith("Ø"):
        masse = "Ø" + masse
    return {"Halbzeug": halbzeug, "Rohmaß": masse + (f" {h['toleranz']}" if "toleranz" in h else "")}


def schriftfeld_soll(spec: dict) -> list[tuple[str, str, str]]:
    """(Regel, Teil-Eigenschaft, Text) für das Firmen-Schriftfeld: Pflichtfelder (Z-SCH-1) und die Sammelangaben in
    der Reihenfolge des Bands (Z-SAM-1, -2, -6, -4, Sammelrauheit Z-SAM-7, Behandlung und Halbzeug Z-SAM-5). Tolerierung
    und „Maßgebend“ haben kein eigenes Feld: sie stehen in der Bemerkung."""
    eig = spec.get("eigenschaften") or {}
    soll = [("Z-SCH-1", "Benennung", eig.get("Benennung", spec.get("name", ""))),
            ("Z-SCH-1", "Zeichnungsnummer", eig.get("Zeichnungsnummer", spec.get("name", ""))),
            ("Z-SCH-1", "Konstrukteur", KONSTRUKTEUR),
            ("Z-SAM-1", "Allgemeintoleranz", ALLGEMEINTOLERANZ), ("Z-SAM-2", "Bemerkung", TOLERIERUNG),
            ("Z-SAM-6", "Werkstückkanten", KANTEN), ("Z-SAM-4", "Bemerkung", MASSGEBEND),
            ("Z-SAM-7", "Oberflächengüte", SAMMEL_RAUHEIT)]
    for b in spec.get("behandlung", []):
        soll += [("Z-SAM-5", k, v) for k, v in behandlung_felder(b).items()]
    if "halbzeug" in spec:
        soll += [("Z-SAM-5", k, v) for k, v in halbzeug_felder(spec["halbzeug"]).items()]
    return soll


def schriftfeld_werte(spec: dict) -> dict[str, str]:
    """Teil-Eigenschaften für das Firmen-Schriftfeld (`swki bauen` schreibt sie ins Teil, `$PRPSHEET` zeigt sie): je
    Eigenschaft die Texte aus `schriftfeld_soll`, mehrere mit „; “ (Bemerkung, zwei Behandlungen)."""
    werte: dict[str, list[str]] = {}
    for _, eigenschaft, text in schriftfeld_soll(spec):
        werte.setdefault(eigenschaft, []).append(text)
    return {k: "; ".join(v) for k, v in werte.items()}
