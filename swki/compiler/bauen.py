"""swki bauen: freigegebene Spezifikation in einem frischen Lauf bauen, speichern und protokollieren."""

import time
from pathlib import Path

from swki.aenderungen import pruefe_unveraendert, pruefsummen, vermerke_befund
from swki.auftrag import auftrag_name, dateiname, lauf_belegt, lauf_datei, lauf_ordner, naechster_lauf
from swki.cli import SwkiFehler, ganzzahl_ab
from swki.compiler import sw
from swki.compiler.ablauf import baue_features
from swki.compiler.eigenschaften import (
    eigenschaften_fuer, gleichungen_an, globale_variablen, schriftfeld_eigenschaften, setze_eigenschaften, setze_material,
)
from swki.compiler.fehler import fehler_dict
from swki.compiler.kontext import Kontext
from swki.compiler.protokoll import Protokoll
from swki.compiler.registry import alle_handler
from swki.konfig import lade_rechner, lade_standard
from swki.spec.freigabe import FreigabeFehler, pruefe_freigabe
from swki.spec.laden import art_der_datei, lade_spec
from swki.verbindung import verbinde


class BauAbbruch(SwkiFehler):
    def __init__(self, ergebnis: dict):
        f = ergebnis["fehler"]
        super().__init__(f"Bau abgebrochen: {f['code']} – {f['meldung']}")
        self.daten = ergebnis


def vorbereiten(app, model, spec: dict, auftrag: str, gleichungen: bool, schriftfeld: bool = False) -> None:
    """Parameter als Gleichungen (nur mit gleichungen), Werkstoff und Eigenschaften setzen (auch von swki.normteile.bau
    genutzt). `schriftfeld` (Eigenteile, Z1.5): dazu die Felder des Firmen-Schriftfelds (`schriftfeld_eigenschaften`,
    Ausgabedatum = Baudatum); Eigenschaften der Spec gehen vor."""
    if gleichungen:
        globale_variablen(model, spec.get("parameter", {}))
    if "material" in spec:
        setze_material(app, model, spec["material"])
    werte = eigenschaften_fuer(spec, auftrag)
    if schriftfeld:
        werte = {**schriftfeld_eigenschaften(spec, time.strftime("%d.%m.%Y")), **werte}
    setze_eigenschaften(model, werte)


def baue_teil_dokument(app, r, standard: dict, spec: dict, spec_pfad: Path, auftrag: str, protokoll: Protokoll):
    """Neues Teil aus der Vorlage, Parameter/Werkstoff/Eigenschaften, Features (auch von swki.baugruppe.bau genutzt).
    Liefert (model, ctx, fehler); das Dokument bleibt offen – der Aufrufer speichert und schließt es. Bei einer
    unerwarteten Ausnahme (nicht als fehler zurückgegeben) wird das eigene Dokument geschlossen und die Ausnahme
    weitergereicht, damit kein Teil in SolidWorks offen bleibt."""
    with protokoll.phase("vorbereiten"):
        model = sw.neues_teil(app, r.vorlage_teil)
    try:
        gleichungen = gleichungen_an(spec, standard)
        ctx = Kontext(app, model, spec, spec_pfad, standard["toleranzen"]["anker_mm"], gleichungen=gleichungen)
        fehler = None
        try:
            with protokoll.phase("vorbereiten"):
                vorbereiten(app, model, spec, auftrag, gleichungen, True)
        except Exception as e:  # z. B. MATERIAL_UNBEKANNT
            fehler = e
        if fehler is None:
            with protokoll.phase("bauen"), sw.schnell(app, model):
                fehler = baue_features(ctx, protokoll, alle_handler(), lambda c: sw.rebuild(c.model))
    except BaseException:
        try:
            sw.schliesse(app, model)
        except Exception:  # die Ursache geht vor: ein Schließfehler darf sie nicht verdecken
            pass
        raise
    return model, ctx, fehler


def bauen(spec_pfad: Path, lauf: int | None = None, verwerfen: bool = False, uebernommen: bool = False) -> dict:
    spec_pfad = spec_pfad.resolve()
    spec = lade_spec(spec_pfad)
    try:
        pruefe_freigabe(spec_pfad, spec)
    except FreigabeFehler as e:
        from swki.optimierung.raum import raum_hinweis  # spät importiert (Kreisimport)

        raise raum_hinweis(spec_pfad, e) from e
    r, standard = lade_rechner(), lade_standard()
    auftrag = auftrag_name(spec_pfad)
    if lauf is not None and lauf_belegt(r, auftrag, spec_pfad, lauf):
        raise SwkiFehler(f"Lauf {lauf} von {auftrag} existiert schon – ohne --lauf baut swki den nächsten freien Lauf")
    uebergangen = pruefe_unveraendert(r, auftrag, spec_pfad, verwerfen, uebernommen)
    if lauf is None:
        lauf = naechster_lauf(r, auftrag, spec_pfad)
    ordner = lauf_ordner(r, auftrag, lauf)
    name = dateiname(spec, auftrag, standard)
    protokoll = Protokoll(auftrag, spec_pfad.name, lauf, r.sw_jahr)
    beginn = time.perf_counter()

    app = verbinde(r.sw_jahr)
    vermerke_befund(protokoll, uebergangen, verwerfen)
    model, ctx, fehler = baue_teil_dokument(app, r, standard, spec, spec_pfad, auftrag, protokoll)
    dateien = {"teil": ordner / f"{name}.sldprt", "step": ordner / f"{name}.step"}
    try:
        with protokoll.phase("speichern"):
            try:
                for pfad in dateien.values():
                    sw.speichere(model, pfad)
                protokoll.dateien = {art: str(pfad) for art, pfad in dateien.items()}
            except Exception as e:
                fehler = fehler or e
    finally:
        sw.schliesse(app, model)  # Titel wird hier neu gelesen (nach SaveAs geändert)
    protokoll.sha256 = pruefsummen(ordner, dateien.values())

    protokoll.status = "fehler" if fehler else "ok"
    protokoll.fehler = fehler_dict(fehler) if fehler else None
    protokoll.dauer_s = round(time.perf_counter() - beginn, 3)
    protokoll.schreibe(ordner / "protokoll.json")
    protokoll.schreibe(lauf_datei(spec_pfad, lauf, "protokoll"))
    ergebnis = {
        "status": protokoll.status,
        "auftrag": auftrag,
        "lauf": lauf,
        "ordner": str(ordner),
        "dateien": protokoll.dateien,
        "knoten": [{"id": k.id, "status": k.status, "sw_name": k.sw_name} for k in protokoll.knoten],
        "fehler": protokoll.fehler,
        "dauer_s": protokoll.dauer_s,
    }
    if fehler:
        raise BauAbbruch(ergebnis)
    return ergebnis


def _bauen(args) -> dict:
    pfad = Path(args.spec)
    art = art_der_datei(pfad)
    if art == "aenderung":
        from swki.bestand import bau  # spät importiert (Kreisimport)

        # swki durchlauf übergibt ein eigenes Namespace ohne dieses Feld
        return bau.bauen(pfad, args.lauf, args.verwerfen, args.uebernommen, getattr(args, "hochstufen", False))
    if art == "baugruppe":
        from swki.baugruppe.bau import bauen as baugruppe_bauen  # spät importiert (Kreisimport); Modul aus Task 8

        return baugruppe_bauen(pfad, args.lauf, args.verwerfen, args.uebernommen,
                               alles_neu=getattr(args, "alles_neu", False))
    return bauen(pfad, args.lauf, args.verwerfen, args.uebernommen)


def einrichten(subparsers) -> None:
    p = subparsers.add_parser("bauen", help="freigegebene Spezifikation in SolidWorks bauen (neuer Lauf)")
    p.add_argument("spec")
    p.add_argument("--lauf", type=ganzzahl_ab(1, "--lauf"), help="Laufnummer ≥ 1 (Vorgabe: nächste freie)")
    p.add_argument("--alles-neu", action="store_true",
                   help="Baugruppe: auch unveränderte Eigenteile neu bauen statt aus einem früheren Lauf übernehmen")
    p.add_argument("--hochstufen", action="store_true",
                   help="Bestandsdatei aus älterer SolidWorks-Version: bestätigt, dass sie danach nur noch mit diesem "
                        "SolidWorks oder neuer lesbar ist")
    gruppe = p.add_mutually_exclusive_group()
    gruppe.add_argument("--verwerfen", action="store_true",
                        help="manuelle Änderungen am letzten Lauf ausdrücklich verwerfen (nur auf Anweisung des Nutzers)")
    gruppe.add_argument("--uebernommen", action="store_true",
                        help="manuelle Änderungen am letzten Lauf wurden in die Spezifikation übernommen und die "
                             "Spezifikation danach neu freigegeben (sonst Fehler UEBERNAHME_OHNE_NEUE_FREIGABE)")
    p.set_defaults(func=_bauen)
