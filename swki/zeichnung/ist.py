"""Ist-Modell der zurückgelesenen Zeichnung (Design §8.1). Werte in mm, Winkel in Grad, Koordinaten in Blatt-mm."""

from dataclasses import asdict, dataclass, field

from swki.zeichnung.geometrie_pruefen import Rechteck, Strecke

Punkt = tuple[float, float]


@dataclass(frozen=True)
class IstToleranz:
    typ: str  # keine | bilateral | grenz | symmetrisch | passung
    passung: str | None
    oben: float | None
    unten: float | None


@dataclass(frozen=True)
class IstMass:
    name: str
    ansicht: str
    art: str  # laenge | durchmesser | radius | winkel
    wert: float
    praefix: str
    suffix: str
    klammer: bool
    toleranz: IstToleranz
    richtung: str | None  # "h" | "v", nur bei laenge
    punkte: tuple[tuple[float, float], tuple[float, float]] | None  # zwei Bezugspunkte
    verdeckt: bool | None  # None: nicht ermittelbar
    # beide Hilfslinien ((Anfang), (Ende)) in Blatt-mm, nur bei linearen Maßen; None: nicht gelesen (Prüfberichte vor dem
    # 04.12.2026). Z-LES-1: Hilfslinie in einer fremden Ansicht (`seiten.hilfslinien_fremd`)
    hilfslinien: tuple[tuple[tuple[float, float], tuple[float, float]], ...] | None = None
    # (Länge der Hilfslinien in der Schraffur hier, auf der Gegenseite) in mm, nur in Schnittansichten; None: keine
    # Schraffur oder nicht gelesen (Prüfberichte vor dem 05.12.2026). Z-LES-1: `pruefen.hilfslinien_durch_schraffur`
    schraffur: tuple[float, float] | None = None
    # Geometrie in Blatt-mm für die Lesbarkeitsprüfung; None: nicht gelesen (Prüfberichte vor dem 05.12.2026)
    zahl: Rechteck | None = None  # Kasten der Maßzahl samt Präfix/Suffix/Toleranz
    masslinie: tuple[Strecke, ...] | None = None  # Maßlinie(n); bei Durchmesser/Radius ggf. gebrochen
    pfeile: tuple[Punkt, ...] | None = None  # Spitzen der Maßpfeile


@dataclass(frozen=True)
class IstAngabe:
    art: str  # hinweis | rauheit | form_lage | bezug
    ansicht: str
    text: str
    symbol: str | None
    wert: str | None
    bezug: tuple[str, ...]
    merkmal: str | None = None  # Feature-ID, wenn das Rücklesen sie kennt (Task 3: Abgleich je Merkmal), sonst None
    anzahl: int | None = None  # Form/Lage: „n ד über dem Rahmen (Task 4b), sonst None
    features: tuple[str, ...] = ()  # Features der Flächen an der angehängten Kante (Rückleser, roh; Task 4b)
    lage: tuple[float, float] | None = None  # Notiz: Blatt-mm von `IAnnotation.GetPosition` (linke obere Ecke des
    #                                          Textkastens); None: nicht gelesen (Gesamtreview c, Sammelangaben)
    hinweislinien: tuple[tuple[Punkt, ...], ...] | None = None  # Polylinien der Hinweislinien (Blatt-mm); None: nicht gelesen
    rechteck: Rechteck | None = None  # Kasten der Angabe (Text, Symbol, Rahmen); None: nicht gelesen


@dataclass(frozen=True)
class IstAnsicht:
    name: str
    rolle: str | None
    art: str  # ansicht | schnitt | einzelheit
    massstab: str
    beschriftung: str | None
    koerper: tuple[float, float, float, float] | None = None  # Rechteck der sichtbaren Kanten in Blatt-mm; None: nicht
    #                                                            gelesen (Einzelheit, Prüfberichte vor dem 04.12.2026)
    kanten: tuple[Strecke, ...] | None = None  # sichtbare Kanten der Ansicht (Blatt-mm); None: nicht gelesen
    schnittlinie: tuple[Punkt, ...] | None = None  # Polylinie der Schnittlinie im Elternbild; None: keine/nicht gelesen
    beschriftung_lage: Rechteck | None = None  # Kasten der Ansichtsbeschriftung; None: nicht gelesen


@dataclass(frozen=True)
class Ist:
    format_: str
    massstab: str
    ansichten: tuple[IstAnsicht, ...]
    masse: tuple[IstMass, ...]
    angaben: tuple[IstAngabe, ...]
    eigenschaften: dict[str, str] = field(default_factory=dict)
    sha256_slddrw: str = ""
    meldungen: tuple[str, ...] = ()  # Rückleser: was nicht gelesen werden konnte („CODE: Text“, nie still; Task 4b)


def ist_zu_dict(ist: Ist) -> dict:
    """Verschachteltes dict (asdict behält Tupel; erst json.dumps macht Listen daraus, ist_aus_dict nimmt beides)."""
    return asdict(ist)


def _t(w):
    """Liste -> Tupel (JSON), None bleibt None."""
    return None if w is None else tuple(w)


def _tt(w):
    return None if w is None else tuple(tuple(x) for x in w)


def _ttt(w):
    return None if w is None else tuple(tuple(tuple(p) for p in x) for x in w)


def _mass(d: dict) -> IstMass:
    punkte, linien = d["punkte"], d.get("hilfslinien")
    return IstMass(**{**d, "toleranz": IstToleranz(**d["toleranz"]),
                      "punkte": None if punkte is None else tuple(tuple(p) for p in punkte),
                      "hilfslinien": None if linien is None else tuple(tuple(tuple(p) for p in s) for s in linien),
                      "schraffur": tuple(d["schraffur"]) if d.get("schraffur") is not None else None,
                      "zahl": _t(d.get("zahl")), "masslinie": _ttt(d.get("masslinie")), "pfeile": _tt(d.get("pfeile"))})


def ist_aus_dict(d: dict) -> Ist:
    return Ist(
        format_=d["format_"], massstab=d["massstab"],
        ansichten=tuple(IstAnsicht(**{**a, "koerper": tuple(a["koerper"]) if a.get("koerper") is not None else None,
                                     "kanten": _ttt(a.get("kanten")), "schnittlinie": _tt(a.get("schnittlinie")),
                                     "beschriftung_lage": _t(a.get("beschriftung_lage"))})
                        for a in d["ansichten"]),
        masse=tuple(_mass(m) for m in d["masse"]),
        angaben=tuple(IstAngabe(**{**a, "bezug": tuple(a["bezug"]), "features": tuple(a.get("features") or ()),
                                   "lage": tuple(a["lage"]) if a.get("lage") is not None else None,
                                   "hinweislinien": _ttt(a.get("hinweislinien")), "rechteck": _t(a.get("rechteck"))})
                      for a in d["angaben"]),
        eigenschaften=dict(d["eigenschaften"]), sha256_slddrw=d["sha256_slddrw"],
        meldungen=tuple(d.get("meldungen") or ()),
    )
