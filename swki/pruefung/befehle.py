"""Befehle "swki pruefen", "swki status" und "swki bericht"."""

import hashlib
import json
import subprocess
from pathlib import Path

from swki.auftrag import auftrag_name, dateiname, lauf_datei, lauf_ordner, laeufe
from swki.cli import SwkiFehler, ganzzahl_ab
from swki.compiler import sw
from swki.konfig import PROJEKT, lade_rechner, lade_standard
from swki.pruefung.bericht import bericht_markdown, zeichnung_stufe
from swki.pruefung.bewertung import baum_kennzahl, bewerte
from swki.pruefung.bilder import screenshots
from swki.pruefung.messen import kontext_aus_datei, messe, oeffne
from swki.pruefung.schleife import empfehlung, lies_laeufe, lies_urteil, max_laeufe
from swki.pruefung.teillauf import ARTEN, TeilLauf, TeilLaufFehler, baugruppen_specs, lauf_aus, teil_laeufe
from swki.spec.freigabe import freigegebene_spec, pruefe_freigabe
from swki.spec.laden import art_der_datei, lade_spec
from swki.verbindung import verbinde


class LaufFehler(SwkiFehler):
    def __init__(self, code: str, meldung: str):
        super().__init__(meldung)
        self.daten = {"code": code}


def pruefe_lauf_gebaut(protokoll: dict, lauf: int) -> None:
    """Ein abgebrochener Bau hinterlässt ein halbes Teil: nicht messen, sondern Bauweg nachbessern (Regel „kein
    Fortschritt“, Option A – der Lauf zählt nur als verbrauchter Lauf)."""
    if protokoll.get("status") != "ok":
        f = protokoll.get("fehler") or {}
        raise LaufFehler(
            "LAUF_ABGEBROCHEN",
            f"Lauf {lauf} ist beim Bau abgebrochen ({f.get('code')}: {f.get('meldung')}) – nicht prüfen, "
            "Bauweg nachbessern und neu bauen",
        )


def lade_spec_beliebig(spec_pfad: Path) -> dict:
    """Geprüfte Spezifikation eines Teils, einer Baugruppe oder einer Änderung (für status und bericht)."""
    art = art_der_datei(spec_pfad)
    if art == "baugruppe":
        from swki.baugruppe.laden import lade_baugruppe  # spät importiert (Kreisimport)

        return lade_baugruppe(spec_pfad).spec
    if art == "aenderung":
        from swki.bestand.spec import lade_aenderung  # spät importiert (Kreisimport)

        return lade_aenderung(spec_pfad)
    return lade_spec(spec_pfad)


def schreibe_pruefbericht(spec_pfad: Path, lauf: int, ordner: Path, bericht: dict) -> None:
    """Prüfbericht in den Lauf-Ordner und nach protokolle/. Ein Prüfer-Urteil gehört zum vorherigen Bericht dieses Laufs
    und wird verworfen; sonst könnte status ein veraltetes "bestanden" melden."""
    pruefer_datei = lauf_datei(spec_pfad, lauf, "pruefer")
    if pruefer_datei.exists():
        pruefer_datei.unlink()
        bericht["pruefer_urteil_verworfen"] = True
    text = json.dumps(bericht, indent=2, ensure_ascii=False, default=str) + "\n"
    (ordner / "pruefbericht.json").write_text(text, encoding="utf-8")
    ziel = lauf_datei(spec_pfad, lauf, "pruefbericht")
    ziel.parent.mkdir(parents=True, exist_ok=True)
    ziel.write_text(text, encoding="utf-8")


def steckbrief_fuer(app, model, ordner: Path) -> dict:
    """Geometrie-Steckbrief aus einer STL des geöffneten Modells (numpy/trimesh, Messstand Umbau 1): Lage der Zylinder,
    Hüllquader, Schwerpunkt als Text – damit Agent und Prüfer Seiten- und Spiegelfehler an Zahlen prüfen. Ein Fehler
    hier bricht die Prüfung nicht ab."""
    try:
        from swki.pruefung.steckbrief import als_text, steckbrief
        from swki.pruefung.stl import exportiere_stl

        sb = steckbrief(exportiere_stl(app, model, ordner / "geometrie.stl"))
        text = als_text(sb)
        (ordner / "steckbrief.txt").write_text(text + "\n", encoding="utf-8")
        return {"steckbrief": sb, "steckbrief_text": text}
    except Exception as e:  # Steckbrief ist Zusatz, keine Prüfung
        return {"steckbrief_text": f"(Steckbrief nicht erzeugt: {type(e).__name__}: {e})"}


def pruefen(spec_pfad: Path, lauf: int | None = None) -> dict:
    spec_pfad = spec_pfad.resolve()
    art = art_der_datei(spec_pfad)
    if art == "baugruppe":
        from swki.baugruppe.pruefen import pruefen as baugruppe_pruefen  # spät importiert (Kreisimport)

        return baugruppe_pruefen(spec_pfad, lauf)
    if art == "aenderung":
        from swki.bestand.pruefen import pruefen as aenderung_pruefen  # spät importiert (Kreisimport)

        return aenderung_pruefen(spec_pfad, lauf)
    spec = lade_spec(spec_pfad)
    pruefe_freigabe(spec_pfad, spec)
    r, standard = lade_rechner(), lade_standard()
    auftrag = auftrag_name(spec_pfad)
    if lauf is None:
        bisher = laeufe(r, auftrag)
        if not bisher:
            raise SwkiFehler(f"Auftrag {auftrag} hat noch keinen Lauf. Zuerst: swki bauen")
        lauf = bisher[-1]
    ordner = lauf_ordner(r, auftrag, lauf)
    teil = ordner / f"{dateiname(spec, auftrag, standard)}.sldprt"
    if not teil.exists():
        raise SwkiFehler(f"{teil} fehlt (Lauf {lauf} ohne gespeichertes Teil)")
    protokoll = json.loads(lauf_datei(spec_pfad, lauf, "protokoll").read_text(encoding="utf-8"))
    pruefe_lauf_gebaut(protokoll, lauf)
    app = verbinde(r.sw_jahr)
    soll = freigegebene_spec(spec_pfad)
    model = oeffne(app, teil)
    try:
        ctx = kontext_aus_datei(app, model, spec, spec_pfad, standard["toleranzen"]["anker_mm"], protokoll)
        with sw.schnell(app, model):   # Messen ohne Bildschirmarbeit (Messstand Umbau 5); Screenshots danach normal
            messwerte = messe(ctx, soll)
        bilder = screenshots(app, model, ordner / "bilder")
        geometrie = steckbrief_fuer(app, model, ordner)
    finally:
        sw.schliesse(app, model)
    bericht = {
        "auftrag": auftrag, "spec": spec_pfad.name, "lauf": lauf, "datei": str(teil),
        **bewerte(spec, messwerte, standard, soll), "baum": baum_kennzahl(spec, protokoll), "bilder": bilder,
        **geometrie,
    }
    schreibe_pruefbericht(spec_pfad, lauf, ordner, bericht)
    return bericht


def laeufe_aus_baugruppe(spec: dict, spec_pfad: Path, alle: list[dict]) -> list[TeilLauf] | TeilLaufFehler | None:
    """Läufe eines Teils ohne eigene Läufe aus dem Lauf der Baugruppe/Änderung im selben Ordner (`swki.pruefung.teillauf`),
    [] = die Baugruppe hat noch keinen Lauf; der TeilLaufFehler (Teil in keinem Lauf, mehrdeutig, Datei unlesbar) wird
    zurückgegeben statt verschluckt (Review Teillauf I2: nie „noch kein Lauf“/Erstbau). None: eigener Weg (eigene Läufe,
    keine Teil-Spec, keine Baugruppe im Ordner)."""
    if alle or spec.get("art") in ARTEN:
        return None
    try:
        return teil_laeufe(spec_pfad)
    except TeilLaufFehler as e:
        return e


def empfehlung_teil(laeufe: list[TeilLauf], spec_pfad: Path) -> tuple[str, str]:
    """Empfehlung für ein Teil, das im Lauf einer Baugruppe/Änderung entsteht: Nachbessern und Prüfen gehören der
    Baugruppe (Code `baugruppe`), bestanden ist es mit dem letzten Lauf, der es baut."""
    letzter = laeufe[-1]
    bg = letzter.baugruppe.name
    if letzter.bestanden:
        return "bestanden", f"Lauf {letzter.lauf} von {bg} bestanden (Teil {spec_pfad.name}): Bericht schreiben"
    return "baugruppe", (f"Lauf {letzter.lauf} von {bg} ist für {spec_pfad.name} nicht bestanden ({letzter.grund}): "
                         f"Baugruppe weiterführen – swki status {bg}")


def status(spec_pfad: Path, anweisung: int | None = None) -> dict:
    return _status(spec_pfad, anweisung)[0]


def _status(spec_pfad: Path, anweisung: int | None = None) -> tuple[dict, list[TeilLauf] | None]:
    """(Ausgabe von `swki status`, Läufe des Teils aus der Baugruppe – None: eigener Weg). Teil aus einer Baugruppe:
    Empfehlung `baugruppe` (auch ohne Lauf der Baugruppe, nie Erstbau) bzw. `fehler` mit `code` (TeilLaufFehler)."""
    spec_pfad = spec_pfad.resolve()
    spec = lade_spec_beliebig(spec_pfad)
    alle = lies_laeufe(spec_pfad)
    maximal = max_laeufe(spec, lade_standard(), anweisung)
    aus_bg = laeufe_aus_baugruppe(spec, spec_pfad, alle)
    if isinstance(aus_bg, TeilLaufFehler):
        return {"spec": spec_pfad.name, "baugruppe": ", ".join(p.name for p, _ in baugruppen_specs(spec_pfad)),
                "laeufe": [], "max_laeufe": maximal, "empfehlung": "fehler", "code": aus_bg.daten["code"],
                "text": str(aus_bg)}, None
    if aus_bg == []:
        bg = ", ".join(p.name for p, _ in baugruppen_specs(spec_pfad))
        return {"spec": spec_pfad.name, "baugruppe": bg, "laeufe": [], "max_laeufe": maximal, "empfehlung": "baugruppe",
                "text": f"{bg}: noch kein Lauf – {spec_pfad.name} wird dort gebaut und geprüft: swki durchlauf {bg}"}, []
    if aus_bg is not None:
        code, text = empfehlung_teil(aus_bg, spec_pfad)
        return {"spec": spec_pfad.name, "baugruppe": aus_bg[-1].baugruppe.name, "laeufe": [t.als_lauf() for t in aus_bg],
                "max_laeufe": maximal, "empfehlung": code, "text": text}, aus_bg
    code, text = empfehlung(alle, maximal)
    return {"spec": spec_pfad.name, "laeufe": alle, "max_laeufe": maximal, "empfehlung": code, "text": text}, None


def _lies(pfad: Path) -> dict | None:
    return json.loads(pfad.read_text(encoding="utf-8")) if pfad.exists() else None


def _compiler_aenderungen(seit: str) -> list[str]:
    """Commits an Compiler und Schema seit dem ersten Lauf; ohne git eine Hinweiszeile statt eines Abbruchs."""
    try:
        ergebnis = subprocess.run(
            ["git", "log", f"--since={seit}", "--format=%h %s", "--", "swki/compiler", "schema"],
            cwd=PROJEKT, capture_output=True, text=True, encoding="utf-8",
        )
    except OSError as e:
        return [f"(git nicht ausführbar: {e})"]
    if ergebnis.returncode != 0:
        return [f"(git log fehlgeschlagen: {ergebnis.stderr.strip() or ergebnis.returncode})"]
    return [z for z in ergebnis.stdout.splitlines() if z.strip()]


def _ausgabe_fuer_bericht(spec_pfad: Path, alle: list[dict]) -> dict | None:
    """Ausgabeliste im Bericht einer Änderung: nur, wenn der letzte Lauf bestanden ist. Ein Fehler (`BESTAND_VERALTET`, Lauf-Datei
    verändert, Freigabe veraltet) steht im Bericht, er bricht ihn nicht ab. Es wird nichts kopiert."""
    if not (alle and alle[-1]["bestanden"]):
        return None
    from swki.bestand.ausgabe import ausgabe_liste  # spät importiert (Kreisimport)

    try:
        return ausgabe_liste(spec_pfad, alle[-1]["lauf"])
    except SwkiFehler as e:
        return {"fehler": str(e)}


def pruefbericht_veraltet(pruefbericht: dict) -> bool:
    """Gehört der Zeichnungs-Prüfbericht noch zur SLDDRW auf der Platte? Abweichender SHA-256, fehlende Datei oder fehlender
    SHA im Bericht gelten als veraltet."""
    sha = (pruefbericht.get("ist") or {}).get("sha256_slddrw")
    pfad = Path(pruefbericht["zeichnung"]) if pruefbericht.get("zeichnung") else None
    if not sha or pfad is None or not pfad.is_file():
        return True
    return hashlib.sha256(pfad.read_bytes()).hexdigest() != sha


def zeichnung_liegt_vor(ordner: Path, uebergabe: str = "zeichnung.json", zeichnung: str | None = None) -> bool:
    """Liegt im Lauf-Ordner eine Zeichnung (Übergabe oder SLDDRW)? Eigener Lauf eines Einzelteils: `zeichnung/zeichnung.json`
    oder irgendeine SLDDRW (ein Teil je Lauf). Teil aus dem Lauf einer Baugruppe: nur seine Übergabe
    `<teil>.zeichnung.json` oder `<zeichnung>.slddrw` – den Ordner teilen sich dort mehrere Teile."""
    ausgabe = ordner / "zeichnung"
    return (ausgabe / uebergabe).is_file() or any(
        p.suffix.lower() == ".slddrw" and (zeichnung is None or p.stem.casefold() == zeichnung.casefold())
        for p in ausgabe.glob("*"))


def bericht(spec_pfad: Path) -> dict:
    """bericht.md des Auftrags. Ein Teil ohne eigene Läufe in einem Baugruppen- oder Änderungs-Auftrag (`status` nennt
    `baugruppe`) bekommt `<teil>.bericht.md` – bericht.md gehört dort der Baugruppe – mit den Läufen der Baugruppe, die
    es bauen, und seiner Zeichnung."""
    spec_pfad = spec_pfad.resolve()
    spec = lade_spec_beliebig(spec_pfad)
    stand, teil_laeufe_bg = _status(spec_pfad)
    if stand["empfehlung"] == "fehler":   # Review Teillauf I2: nie still als Teil ohne Lauf weiter
        raise TeilLaufFehler(stand["code"], stand["text"])
    alle = stand["laeufe"]
    letzter = alle[-1]["lauf"] if alle else None
    if stand.get("baugruppe"):
        from swki.zeichnung.zeichnen import uebergabe_datei, zeichnungsname  # spät importiert (COM-Module)

        if not alle:
            raise SwkiFehler(f"Kein Bericht für {spec_pfad.name}: {stand['text']}")
        t = lauf_aus(teil_laeufe_bg, spec_pfad, letzter)
        protokoll = t.protokoll
        erstes = _lies(lauf_datei(t.baugruppe, alle[0]["lauf"], "protokoll"))
        letzter_bericht = {"maengel": [{"knoten": [], "beschreibung": t.grund}]} if t.grund else None
        letztes_urteil = None
        namen = (uebergabe_datei(Path(), spec_pfad, aus_baugruppe=True).name,
                 zeichnungsname(spec, spec_pfad.resolve().parent.name))
        ziel = spec_pfad.parent / f"{spec_pfad.stem}.bericht.md"
    else:
        protokoll = _lies(lauf_datei(spec_pfad, letzter, "protokoll")) if letzter else None
        erstes = _lies(lauf_datei(spec_pfad, alle[0]["lauf"], "protokoll")) if alle else None
        letzter_bericht = _lies(lauf_datei(spec_pfad, letzter, "pruefbericht")) if letzter else None
        letztes_urteil = _lies(lauf_datei(spec_pfad, letzter, "pruefer")) if letzter else None
        namen = ()
        ziel = spec_pfad.parent / "bericht.md"
    zeichnung = None
    teil = letzter and spec.get("art") not in ARTEN  # Baugruppen und Änderungen haben keine eigene Zeichnung
    if teil and (zb := _lies(lauf_datei(spec_pfad, letzter, "zeichnung.pruefbericht"))) is not None:
        zeichnung = {"pruefbericht": zb, "urteil": lies_urteil(lauf_datei(spec_pfad, letzter, "zeichnungspruefer")),
                     "pruefbericht_veraltet": pruefbericht_veraltet(zb)}
        if zb.get("pdf"):   # Lizenz der Sitzung (Ausnahmen); fehlt die Übergabe, gilt None
            from swki.durchlauf import lies_uebergabe

            zeichnung["uebergabe"] = lies_uebergabe(zb["pdf"], spec_pfad, bool(stand.get("baugruppe")))
    elif teil and zeichnung_liegt_vor(lauf_ordner(lade_rechner(), auftrag_name(spec_pfad), letzter), *namen):
        # Gesamtreview I2: `swki zeichnen` löscht den alten Prüfbericht, `zeichnung pruefen` bei Abbruch – nie still
        zeichnung = {"pruefbericht": None, "urteil": None, "pruefbericht_fehlt": True}
    text = bericht_markdown(
        spec, auftrag_name(spec_pfad), alle, (stand["empfehlung"], stand["text"]),
        letzter_bericht, letztes_urteil, protokoll,
        _compiler_aenderungen(erstes["gestartet"]) if erstes else [],
        ausgabe=_ausgabe_fuer_bericht(spec_pfad, alle) if spec.get("art") == "aenderung" else None,
        zeichnung=zeichnung,
    )
    ziel.write_text(text, encoding="utf-8")
    erg = {"bericht": str(ziel), "status": stand["empfehlung"]}
    if zeichnung:
        erg["zeichnung"] = zeichnung_stufe(zeichnung)
    return erg


def einrichten(subparsers) -> None:
    p = subparsers.add_parser("pruefen", help="gespeicherten Lauf messen, bewerten, Screenshots (pruefbericht.json)")
    p.add_argument("spec")
    p.add_argument("--lauf", type=ganzzahl_ab(1, "--lauf"), help="Vorgabe: letzter Lauf")
    p.set_defaults(func=lambda a: pruefen(Path(a.spec), a.lauf))
    p = subparsers.add_parser("status", help="Stand der Nachbesserungsschleife und Empfehlung")
    p.add_argument("spec")
    p.add_argument("--max", type=ganzzahl_ab(0, "--max"), help="maximale Nachbesserungen laut Anweisung im Chat")
    p.set_defaults(func=lambda a: status(Path(a.spec), a.max))
    p = subparsers.add_parser("bericht", help="bericht.md des Auftrags schreiben")
    p.add_argument("spec")
    p.set_defaults(func=lambda a: bericht(Path(a.spec)))
