"""swki bauen für Baugruppen (Spec 3b §7): Eigenteile frisch bauen und speichern, Normteile holen und in den Lauf
kopieren, Komponenten einfügen (Ursprung auf Ursprung, die fixierte zuerst), Verknüpfungen setzen, speichern,
protokollieren. Der Lauf-Ordner ist in sich geschlossen; die Bibliothek wird nur gelesen."""

import shutil
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from swki.aenderungen import pruefe_unveraendert, pruefsummen, sha256_datei, vermerke_befund
from swki.auftrag import auftrag_name, dateiname, lauf_belegt, lauf_datei, lauf_ordner, naechster_lauf
from swki.baugruppe import sw_baugruppe, wiederverwendung
from swki.baugruppe.aufloesen import Instanz, Verknuepfung, basis, instanzen, verknuepfungen
from swki.baugruppe.bewegung import TOL_WINKEL_GRAD, bewegungen
from swki.baugruppe.fehler import (GRUNDSTELLUNG_FEHLER, KOMPONENTE_FEHLER, SCHLIESSEN_FEHLER, TEIL_BAU,
                                   VERKNUEPFUNG_FEHLER, ZAHNPHASE_FEHLER)
from swki.baugruppe.freigabe import pruefe_freigabe_baugruppe
from swki.baugruppe.kopplung import (KOPPLUNGEN, drehe, in_baugruppe, phasenfehler, phasenwinkel, teilkreise,
                                     verzahnung_der_seite)
from swki.baugruppe.laden import lade_baugruppe
from swki.baugruppe.modell import Baugruppe, Quelle, dokument_name
from swki.baugruppe.referenzen import kopplung_referenz, loese_im_teil
from swki.cli import SwkiFehler
from swki.compiler import sw
from swki.compiler.bauen import BauAbbruch, baue_teil_dokument
from swki.compiler.eigenschaften import eigenschaften_fuer, gleichungen_an, globale_variablen, setze_eigenschaften
from swki.compiler.fehler import BauFehler, fehler_dict
from swki.compiler.protokoll import Protokoll
from swki.kaufteile import befehle as kaufteil_befehle
from swki.kaufteile.eintrag import angaben_fuer_bericht
from swki.kaufteile.fehler import KaufteilFehler
from swki.konfig import lade_rechner, lade_standard
from swki.normteile import befehle as normteil_befehle
from swki.normteile.bibliothek import bibliotheksordner, lies_eintrag
from swki.normteile.fehler import NormteilFehler
from swki.pruefung.messen import kontext_aus_datei, oeffne
from swki.spec.freigabe import FreigabeFehler, baustand
from swki.verbindung import verbinde

TOL_PHASE = 1e-3  # Phasenfehler nach dem Drehen, Anteil der Teilung (Spec 4b §5.4.2)


@dataclass
class Baulauf:
    app: object
    bg: Baugruppe
    auftrag: str
    ordner: Path
    standard: dict
    protokoll: Protokoll
    asm: object = None
    kontexte: dict = field(default_factory=dict)     # Quelldokument (Teil-Spec bzw. Norm-/Kaufteil-Schlüssel) → Kontext
    offen: list = field(default_factory=list)        # selbst geöffnete Teildokumente, am Ende schließen
    dateien: dict = field(default_factory=dict)      # "teil:<datei>" | "normteil:…" | "kaufteil:…" | "baugruppe" → Pfad
    komponenten: dict = field(default_factory=dict)  # Instanz-ID → IComponent2 (aus AddComponent5, nie über GetComponents)
    gesetzt: dict = field(default_factory=dict)      # Verknüpfungs-ID → ausdrücklich gesetzte Ausrichtung, ein Dict je Lauf
    handles: dict = field(default_factory=dict)      # Verknüpfungs-ID → IFeature aller angelegten Verknüpfungen (BTP Umbau 1)


def _teil_ziel(b: Baulauf, datei: str) -> Path:
    return b.ordner / dokument_name(b.bg.quellen[b.bg.komponente_von(datei)], b.auftrag, b.standard)


def _baue_teil(b: Baulauf, r, datei: str, schluessel: str, stand: dict) -> Exception | None:
    tp = Protokoll(b.auftrag, datei, b.protokoll.lauf, r.sw_jahr)
    model, ctx, fehler = baue_teil_dokument(b.app, r, b.standard, b.bg.teile[datei], b.bg.pfad.parent / datei,
                                            b.auftrag, tp)
    b.offen.append(model)
    b.kontexte[datei] = ctx
    ziel = _teil_ziel(b, datei)
    try:
        sw.speichere(model, ziel)  # auch nach einem Fehler: Teilstand zur Diagnose
        b.dateien[f"teil:{datei}"] = ziel
    except Exception as e:
        fehler = fehler or e
    tp.status = "fehler" if fehler else "ok"
    tp.fehler = fehler_dict(fehler) if fehler else None
    b.protokoll.teile[datei] = {**tp.als_dict(), "schluessel": schluessel, "baustand": stand}
    if fehler is not None:
        knoten = next((k.id for k in tp.knoten if k.status == "fehler"), "speichern")
        f = fehler_dict(fehler)
        return BauFehler(TEIL_BAU, f"{b.bg.komponente_von(datei)}/{knoten}: {f['code']} – {f['meldung']}", schritt="teil")
    return None


def _uebernimm_teil(b: Baulauf, datei: str, q: wiederverwendung.Quelle, schluessel: str, stand: dict) -> bool:
    """Datei der Quelle in den Lauf kopieren, Prüfsumme prüfen, ohne Fenster öffnen (wie Norm-/Kaufteile) und den
    Kontext wie swki pruefen aus Datei und Quellprotokoll aufbauen. False → neu bauen (z. B. gleichnamiges Dokument
    schon offen)."""
    beginn, gestartet = time.perf_counter(), datetime.now().isoformat(timespec="seconds")
    ziel = _teil_ziel(b, datei)
    # Schreibweise der Quelle (.SLDPRT wie nach SaveAs), sonst trägt die Baugruppe andere Komponentennamen
    kopie = b.ordner / q.pfad.name if q.pfad.name.lower() == ziel.name.lower() else ziel
    kopie.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(q.pfad, kopie)
    if sha256_datei(kopie) != q.sha256:
        return False
    model = None
    try:
        model = oeffne(b.app, kopie, sichtbar=False)
        ctx = kontext_aus_datei(b.app, model, b.bg.teile[datei], b.bg.pfad.parent / datei,
                                b.standard["toleranzen"]["anker_mm"], q.protokoll)
    except Exception:
        if model is not None:
            try:
                sw.schliesse(b.app, model)
            except Exception:
                pass
        return False
    b.offen.append(model)
    b.kontexte[datei] = ctx
    b.dateien[f"teil:{datei}"] = ziel
    b.protokoll.teile[datei] = {**q.protokoll, "lauf": b.protokoll.lauf, "gestartet": gestartet,
                                "dauer_s": round(time.perf_counter() - beginn, 3),
                                "phasen": {"wiederverwenden": round(time.perf_counter() - beginn, 3)},
                                "schluessel": schluessel, "wiederverwendet": {"lauf": q.lauf, "datei_sha256": q.sha256},
                                "baustand": stand}
    return True


def _baue_teile(b: Baulauf, r, wiederverwenden: bool = True) -> Exception | None:
    """Eigenteile ohne Quelle zuerst bauen (zuletzt gescheiterte vorn), dann unveränderte aus einem früheren Lauf
    übernehmen (BTP Umbau 3); Abbruch beim ersten Fehler. Das Protokoll steht am Ende in Spec-Reihenfolge."""
    umg = wiederverwendung.umgebung(b.app, r, b.standard, b.auftrag)
    schluessel = {d: wiederverwendung.schluessel(s, d, b.bg.pfad.parent, umg) for d, s in b.bg.teile.items()}
    # vor dem Bau: Freigabe-Kopie und Spec, wie sie geladen sind (`swki.pruefung.teillauf` vergleicht mit lade_yaml)
    stand = {d: baustand(b.bg.pfad.parent / d, s) for d, s in b.bg.teile.items()}
    plan = wiederverwendung.plane(r, b.auftrag, b.bg.pfad, schluessel)
    folge = plan.zu_bauen(list(b.bg.teile), wiederverwenden)
    fehler = None
    for datei in folge + ([d for d in b.bg.teile if d not in folge] if wiederverwenden else []):
        if datei not in folge and _uebernimm_teil(b, datei, plan.quellen[datei], schluessel[datei], stand[datei]):
            continue
        if (fehler := _baue_teil(b, r, datei, schluessel[datei], stand[datei])) is not None:
            break
    b.protokoll.teile = {d: b.protokoll.teile[d] for d in b.bg.teile if d in b.protokoll.teile}
    return fehler


def teile_bilanz(protokoll: Protokoll) -> dict:
    """Gebaute und wiederverwendete Eigenteile (Spec-Reihenfolge) für die Ausgabe von bauen/durchlauf."""
    wieder = [d for d, t in protokoll.teile.items() if t.get("wiederverwendet")]
    return {"teile_gebaut": [d for d in protokoll.teile if d not in wieder], "teile_wiederverwendet": wieder}


def normteil_protokoll(r, schluessel: str, ergebnis: dict) -> dict:
    """Eintrag in `protokoll.normteile` zum Ergebnis von `swki normteil hole`; auch für Bestandsdateien."""
    eintrag = lies_eintrag(bibliotheksordner(r), schluessel) or {}
    return {"bibliothek": ergebnis["pfad"], "gebaut": ergebnis["gebaut"], "pruefsumme": eintrag.get("pruefsumme")}


def kaufteil_protokoll(q: Quelle, ergebnis: dict) -> dict:
    """Eintrag in `protokoll.kaufteile` zum Ergebnis von `swki kaufteil hole`; auch für Bestandsdateien."""
    return {"kaufteil": q.kaufteil, "cache": ergebnis["pfad"], "gebaut": ergebnis["gebaut"], "pruefsumme": ergebnis["pruefsumme"],
            "gewinde_modell": ergebnis["gewinde_modell"], **angaben_fuer_bericht(q.eintrag)}


def _hole_normteile(b: Baulauf, r, tol_mm: float) -> Exception | None:
    erledigt = set()
    for kid, q in b.bg.quellen.items():
        if q.art != "normteil" or q.schluessel in erledigt:
            continue
        erledigt.add(q.schluessel)
        try:
            ergebnis = normteil_befehle.hole(q.norm, q.hole_groesse, q.variante)
        except NormteilFehler as e:
            return BauFehler(e.daten["code"], f"{kid}: {e}", schritt="normteil")
        ziel = b.ordner / dokument_name(q, b.auftrag, b.standard)
        ziel.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ergebnis["pfad"], ziel)
        b.protokoll.normteile[q.schluessel] = normteil_protokoll(r, q.schluessel, ergebnis)
        b.dateien[f"normteil:{q.schluessel}"] = ziel
        model = oeffne(b.app, ziel, sichtbar=False)  # ohne Fenster: ~1,7 GB weniger je Normteil (BTP Umbau 1)
        b.offen.append(model)
        b.kontexte[q.schluessel] = kontext_aus_datei(b.app, model, q.spec, ziel.with_suffix(".yaml"), tol_mm, {"knoten": []})
    return None


def _hole_kaufteile(b: Baulauf, tol_mm: float) -> Exception | None:
    """Je Kaufteil swki kaufteil hole (Cache oder Neuaufnahme) und Kopie in den Lauf-Ordner (Spec 3c §8.4); die
    Baugruppe verweist nie auf Cache oder Quellordner."""
    for kid, q in {q.schluessel: (k, q) for k, q in b.bg.quellen.items() if q.art == "kaufteil"}.values():
        try:
            ergebnis = kaufteil_befehle.hole(q.kaufteil)
        except KaufteilFehler as e:
            return BauFehler(e.daten["code"], f"{kid}: {e}", schritt="kaufteil")
        ziel = b.ordner / dokument_name(q, b.auftrag, b.standard)
        ziel.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ergebnis["pfad"], ziel)
        b.protokoll.kaufteile[q.schluessel] = kaufteil_protokoll(q, ergebnis)
        b.dateien[f"kaufteil:{q.schluessel}"] = ziel
        model = oeffne(b.app, ziel, sichtbar=False)
        b.offen.append(model)
        b.kontexte[q.schluessel] = kontext_aus_datei(b.app, model, q.spec, ziel.with_suffix(".yaml"), tol_mm, {"knoten": []})
    return None


def _gespeichert(b: Baulauf, q: Quelle) -> Path:
    """Pfad, unter dem swki die Quelldatei im Lauf-Ordner gespeichert hat (GetPathName schreibt .SLDPRT groß, Spike S12)."""
    return b.dateien[f"teil:{q.datei}" if q.art == "teil" else f"{q.art}:{q.schluessel}"]


def _mit_kontext(e: Exception, code: str, kontext: str, schritt: str) -> BauFehler:
    """Meldung um den Kontext (Komponente, Knoten, Datei) ergänzen. Ein BauFehler behält Code und Schritt; fremde
    Ausnahmen (z. B. COM) bekommen `code` statt ihres Typnamens (Spec 3b §11)."""
    if isinstance(e, BauFehler):
        return BauFehler(e.code, f"{kontext}: {e}", e.schritt or schritt)
    return BauFehler(code, f"{kontext}: {type(e).__name__}: {e}", schritt)


def _einfuege_reihenfolge(b: Baulauf, alle: list[Instanz]) -> list[Instanz]:
    """Die fixierte Komponente zuerst, sonst Spec-Reihenfolge, Instanzen in Positionsreihenfolge (stabil sortiert)."""
    fixiert = {k["id"] for k in b.bg.spec["komponenten"] if k.get("fixiert")}
    return sorted(alle, key=lambda x: x.komponente not in fixiert)


def _ueberspringe_komponenten(b: Baulauf, alle: list[Instanz]) -> None:
    """Komponenten ohne Knoten (Abbruch vor oder beim Einfügen) als übersprungen vermerken – wie die Verknüpfungen."""
    erfasst = {k.id for k in b.protokoll.knoten}
    for i in _einfuege_reihenfolge(b, alle):
        if i.id not in erfasst:
            b.protokoll.uebersprungen(i.id, "komponente")


def _ueberspringe_verknuepfungen(b: Baulauf, alle: list[Verknuepfung]) -> None:
    """Verknüpfungen ohne Knoten (Abbruch davor) als übersprungen vermerken."""
    erfasst = {k.id for k in b.protokoll.knoten}
    for v in alle:
        if v.id not in erfasst:
            b.protokoll.uebersprungen(v.id, v.typ)


def _fuege_ein(b: Baulauf, alle: list[Instanz]) -> Exception | None:
    fixiert = {k["id"] for k in b.bg.spec["komponenten"] if k.get("fixiert")}
    for i in _einfuege_reihenfolge(b, alle):
        q = b.bg.quellen[i.komponente]
        try:
            with b.protokoll.knoten_lauf(i.id, "komponente") as knoten:
                try:
                    model = b.kontexte[q.schluessel_dokument].model
                    pfad = Path(model.GetPathName)
                    komp = sw_baugruppe.fuege_ein(b.app, b.asm, pfad, sw.teilebox_mm(model))
                    if i.komponente in fixiert:
                        sw_baugruppe.fixiere(b.asm, komp)
                    knoten.sw_name = komp.Name2
                    b.komponenten[i.id] = komp
                    b.protokoll.komponenten.append({"id": i.id, "sw_name": komp.Name2,
                                                    "datei": _gespeichert(b, q).name})
                except Exception as e:
                    datei = dokument_name(q, b.auftrag, b.standard)
                    raise _mit_kontext(e, KOMPONENTE_FEHLER, f"Komponente {i.id} ({datei})", "einfuegen") from e
        except Exception as e:
            return e
    return None


def _entitaet(b: Baulauf, seite: dict) -> tuple[object, bool]:
    try:
        ctx = b.kontexte[b.bg.quellen[basis(seite["komponente"])].schluessel_dokument]
        ref = loese_im_teil(ctx, {k: v for k, v in seite.items() if k != "komponente"})
        return sw_baugruppe.in_baugruppe(b.komponenten[seite["komponente"]], ref)
    except Exception as e:  # Komponente nennen: die Referenz-Meldungen kennen sie nicht
        raise _mit_kontext(e, VERKNUEPFUNG_FEHLER, f"Komponente {seite['komponente']}", "referenz") from e


def _verzahnungen(b: Baulauf, v: Verknuepfung):
    """Beide Verzahnungen einer Kopplung in Baugruppenkoordinaten (aktuelle Lage der Komponenten)."""
    return tuple(in_baugruppe(verzahnung_der_seite(b.bg.quellen, s), sw_baugruppe.transform(b.komponenten[s["komponente"]]))
                 for s in (v.a, v.b))


def _zahnphase(b: Baulauf, v: Verknuepfung) -> None:
    """Seite a um ihre Achse drehen, bis Zahn in Lücke steht, und nachrechnen (Spec 4b §5.4.2, Knoten zahnphase:<id>)."""
    with b.protokoll.knoten_lauf(f"zahnphase:{v.id}", "zahnphase"):
        try:
            a, gegen = _verzahnungen(b, v)
            winkel = phasenwinkel(a, gegen)
            if abs(winkel) > 1e-9:
                komp = b.komponenten[v.a["komponente"]]
                sw_baugruppe.setze_lage(b.app, b.asm, komp, drehe(sw_baugruppe.transform(komp), a.punkt, a.achse, winkel))
                a, gegen = _verzahnungen(b, v)
            if abs(rest := phasenfehler(a, gegen)) > TOL_PHASE:
                raise BauFehler(ZAHNPHASE_FEHLER, f"Phase {rest * 360 / a.geo.z:+.4f}° statt 0 nach Drehung um "
                                                  f"{winkel:.4f}°", schritt="zahnphase")
        except Exception as e:
            raise _mit_kontext(e, ZAHNPHASE_FEHLER, f"Zahnphase {v.id}", "zahnphase") from e


def _entitaet_kopplung(b: Baulauf, seite: dict) -> tuple[object, bool]:
    try:
        ctx = b.kontexte[b.bg.quellen[basis(seite["komponente"])].schluessel_dokument]
        return sw_baugruppe.in_baugruppe(b.komponenten[seite["komponente"]], kopplung_referenz(ctx, seite["feature"]))
    except Exception as e:
        raise _mit_kontext(e, VERKNUEPFUNG_FEHLER, f"Komponente {seite['komponente']}", "referenz") from e


def _kopple(b: Baulauf, v: Verknuepfung):
    """Kopplung anlegen (Spec 4b §5.4.3): Übersetzung aus den Teilkreisen, Richtung nach sw_baugruppe.REVERSE."""
    a, gegen = (verzahnung_der_seite(b.bg.quellen, s).geo for s in (v.a, v.b))
    return sw_baugruppe.kopple(b.asm, v, _entitaet_kopplung(b, v.a), _entitaet_kopplung(b, v.b), *teilkreise(a, gegen),
                               sw_baugruppe.REVERSE[v.typ], b.handles)


def _verknuepfe(b: Baulauf, alle: list[Verknuepfung]) -> Exception | None:
    fehler = None
    for v in alle:
        if fehler is not None:
            b.protokoll.uebersprungen(v.id, v.typ)
            continue
        try:
            if v.typ in KOPPLUNGEN:
                try:
                    _zahnphase(b, v)
                except Exception:
                    b.protokoll.uebersprungen(v.id, v.typ)
                    raise
            with b.protokoll.knoten_lauf(v.id, v.typ) as knoten:
                try:
                    if v.typ in KOPPLUNGEN:
                        feature = _kopple(b, v)
                    else:
                        feature = sw_baugruppe.verknuepfe(b.asm, v, _entitaet(b, v.a), _entitaet(b, v.b),
                                                          b.bg.spec.get("parameter", {}), b.gesetzt,
                                                          gleichungen_an(b.bg.spec, b.standard), b.handles)
                    knoten.sw_name = feature.Name
                except Exception as e:
                    if isinstance(e, BauFehler) and str(e).startswith(f"{v.id} "):
                        raise  # schon mit Verknüpfungs-ID (verknuepfe)
                    raise _mit_kontext(e, VERKNUEPFUNG_FEHLER, f"Verknüpfung {v.id} ({v.typ})", "verknuepfung") from e
        except Exception as e:  # jeder Fehler (auch COM) beendet den Lauf und steht im Protokoll
            fehler = e
    return fehler


def _grundstellung(b: Baulauf) -> Exception | None:
    """Prüft je Bewegung, dass die Grenzverknüpfung in Grundstellung steht (Spec 4a §7.2): ihr Maß D1 muss `min` sein.
    Die Grenze wird mit dem Wert `min` angelegt, die Grundstellung entsteht also schon dabei. Treibende Verknüpfungen
    werden beim Bau nicht angelegt: Hub- und Schwenkantrieb zusammen angelegt und wieder gelöscht machen die Winkelgrenze
    nach dem Speichern und Neuöffnen wirkungslos (Spike S13c, E6)."""
    tol_mm = b.standard["toleranzen"]["anker_mm"]
    try:
        for bw in bewegungen(b.bg.spec, b.standard):
            with b.protokoll.knoten_lauf(f"grundstellung:{bw.name}", "grundstellung"):
                try:
                    grenze = b.handles.get(bw.grenze) or {f.Name.lower(): f for f in
                                                          sw_baugruppe.verknuepfungen(b.asm)}.get(bw.grenze.lower())
                    if grenze is None:
                        raise BauFehler(GRUNDSTELLUNG_FEHLER, f"Grenze {bw.grenze} nicht gefunden", schritt="grundstellung")
                    ist = sw_baugruppe.grenzwert(grenze, bw.art)
                    if abs(ist - bw.min) > (tol_mm if bw.art == "abstand" else TOL_WINKEL_GRAD):
                        einheit = "mm" if bw.art == "abstand" else "°"
                        raise BauFehler(GRUNDSTELLUNG_FEHLER, f"{ist:g} statt {bw.min:g} {einheit}", schritt="grundstellung")
                except Exception as e:
                    raise _mit_kontext(e, GRUNDSTELLUNG_FEHLER, f"Grundstellung {bw.name}", "grundstellung") from e
    except Exception as e:
        return e
    return None


def _schliesse_alle(b: Baulauf) -> BauFehler | None:
    """Baugruppe, dann die Teile in umgekehrter Öffnungsreihenfolge; jedes Dokument einzeln, ein Fehler hält die übrigen
    nicht auf. Liefert den ersten Schließfehler (oder None)."""
    erster = None
    for model in ([b.asm] if b.asm is not None else []) + list(reversed(b.offen)):
        try:
            sw.schliesse(b.app, model)
        except Exception as e:
            erster = erster or BauFehler(SCHLIESSEN_FEHLER, f"Dokument ließ sich nicht schließen: {type(e).__name__}: {e}",
                                         schritt="schliessen")
    return erster


def bauen(spec_pfad: Path, lauf: int | None = None, verwerfen: bool = False, uebernommen: bool = False,
          alles_neu: bool = False) -> dict:
    """alles_neu: auch unveränderte Eigenteile neu bauen (sonst nach `wiederverwenden` in config/standard.yaml)."""
    spec_pfad = spec_pfad.resolve()
    bg = lade_baugruppe(spec_pfad)
    try:
        pruefe_freigabe_baugruppe(bg)
    except FreigabeFehler as e:
        from swki.optimierung.raum import raum_hinweis  # spät importiert (Kreisimport)

        raise raum_hinweis(spec_pfad, e) from e
    r, standard = lade_rechner(), lade_standard()
    if r.vorlage_baugruppe is None:
        raise SwkiFehler("config/rechner.yaml: vorlage_baugruppe fehlt (swki rechner init)")
    auftrag = auftrag_name(spec_pfad)
    if lauf is not None and lauf_belegt(r, auftrag, spec_pfad, lauf):
        raise SwkiFehler(f"Lauf {lauf} von {auftrag} existiert schon – ohne --lauf baut swki den nächsten freien Lauf")
    uebergangen = pruefe_unveraendert(r, auftrag, spec_pfad, verwerfen, uebernommen)
    if lauf is None:
        lauf = naechster_lauf(r, auftrag, spec_pfad)
    ordner = lauf_ordner(r, auftrag, lauf)
    protokoll = Protokoll(auftrag, spec_pfad.name, lauf, r.sw_jahr)
    vermerke_befund(protokoll, uebergangen, verwerfen)
    alle_instanzen, alle_verknuepfungen = instanzen(bg.spec, bg.quellen), verknuepfungen(bg.spec, bg.quellen)
    beginn = time.perf_counter()
    b = Baulauf(verbinde(r.sw_jahr), bg, auftrag, ordner, standard, protokoll)
    fehler = None
    try:
        with protokoll.phase("teile"):
            fehler = _baue_teile(b, r, bool(standard.get("wiederverwenden")) and not alles_neu)
        if fehler is None:
            with protokoll.phase("normteile"):
                fehler = _hole_normteile(b, r, standard["toleranzen"]["anker_mm"])
        if fehler is None:
            with protokoll.phase("kaufteile"):
                fehler = _hole_kaufteile(b, standard["toleranzen"]["anker_mm"])
        if fehler is None:
            with protokoll.phase("einfuegen"):
                b.asm = sw_baugruppe.neue_baugruppe(b.app, r.vorlage_baugruppe)
                if gleichungen_an(bg.spec, standard):
                    globale_variablen(b.asm, bg.spec.get("parameter", {}))
                setze_eigenschaften(b.asm, eigenschaften_fuer(bg.spec, auftrag))
                with sw.schnell(b.app, b.asm):
                    fehler = _fuege_ein(b, alle_instanzen)
        if fehler is not None:
            _ueberspringe_komponenten(b, alle_instanzen)
        with protokoll.phase("verknuepfen"):
            if fehler is None:
                with sw.schnell(b.app, b.asm):
                    fehler = _verknuepfe(b, alle_verknuepfungen)
            else:
                _ueberspringe_verknuepfungen(b, alle_verknuepfungen)
        if fehler is None and b.asm is not None and bg.spec.get("bewegungen"):
            with protokoll.phase("grundstellung"), sw.schnell(b.app, b.asm):
                fehler = _grundstellung(b)
        if b.asm is not None:
            with protokoll.phase("speichern"):
                ziel = ordner / f"{dateiname(bg.spec, auftrag, standard)}.sldasm"
                try:
                    sw.speichere(b.asm, ziel)  # auch nach einem Fehler: Stand zur Diagnose
                    b.dateien["baugruppe"] = ziel
                except Exception as e:
                    fehler = fehler or e
    except Exception as e:  # z. B. Vorlage, Gleichungen oder Eigenschaften der Baugruppe
        fehler = fehler or e
        # Eine Phase hat geworfen statt zurückzugeben: Komponenten und Verknüpfungen ohne Knoten trotzdem vermerken.
        _ueberspringe_komponenten(b, alle_instanzen)
        _ueberspringe_verknuepfungen(b, alle_verknuepfungen)
    finally:
        schliessfehler = _schliesse_alle(b)
    if schliessfehler is not None and fehler is None:
        fehler = schliessfehler  # ein früherer Fehler bleibt erhalten und wird nicht verdeckt
    protokoll.dateien = {art: str(p) for art, p in b.dateien.items()}
    protokoll.sha256 = pruefsummen(ordner, b.dateien.values())
    protokoll.status = "fehler" if fehler else "ok"
    protokoll.fehler = fehler_dict(fehler) if fehler else None
    protokoll.dauer_s = round(time.perf_counter() - beginn, 3)
    protokoll.schreibe(ordner / "protokoll.json")
    protokoll.schreibe(lauf_datei(spec_pfad, lauf, "protokoll"))
    ergebnis = {
        "status": protokoll.status, "art": "baugruppe", "auftrag": auftrag, "lauf": lauf, "ordner": str(ordner),
        "dateien": protokoll.dateien, **teile_bilanz(protokoll),
        "knoten": [{"id": k.id, "status": k.status, "sw_name": k.sw_name} for k in protokoll.knoten],
        "fehler": protokoll.fehler, "dauer_s": protokoll.dauer_s,
    }
    if fehler:
        raise BauAbbruch(ergebnis)
    return ergebnis
