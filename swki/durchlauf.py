"""swki durchlauf <spec>: validieren → (freigeben) → bauen → prüfen → status in einem Aufruf, mit kompakter Ausgabe.

Spart dem Agenten Runden und Kontext (Messstand Umbau 1). `--freigeben` nur, wenn der Nutzer die Anforderungen
ausdrücklich freigegeben hat (CLAUDE.md); ohne die Option braucht der Durchlauf eine gültige Freigabe.
Bei einem Fehler endet der Durchlauf im betreffenden Schritt und nennt ihn (`schritt`). `--neustart` startet
SolidWorks vor dem Bauen und vor dem Prüfen frisch (werkzeuge.sw_neustart; nur ohne offene Dokumente) – Standardweg für
Baugruppen mit Bewegungen, auch für Änderungen an fremden Baugruppen (jede Grenzverknüpfung ist dort eine Bewegung)."""

from argparse import Namespace
from pathlib import Path

from swki.cli import SwkiFehler, ganzzahl_ab


def _kurz_pruefung(bericht: dict) -> dict:
    fehlgeschlagen = [{k: v for k, v in p.items() if k != "ok"}
                      for p in bericht.get("pruefungen", []) if p.get("ok") is False]
    ungeprueft = [p["id"] for p in bericht.get("pruefungen", []) if p.get("ok") is None]
    erg = {"bestanden": bericht.get("bestanden"), "maengel": bericht.get("maengel", []),
           "fehlgeschlagen": fehlgeschlagen, "ohne_urteil": ungeprueft,
           "geprueft": len(bericht.get("pruefungen", [])), "baum": bericht.get("baum"),
           "bilder": sorted(set(str(Path(b).parent) for b in (bericht.get("bilder") or {}).values()))}
    if bericht.get("steckbrief_text"):
        erg["steckbrief"] = bericht["steckbrief_text"].splitlines()
    if bericht.get("warnungen"):   # Änderung an einer Baugruppe: kein Mangel, aber nie stumm
        erg["warnungen"] = bericht["warnungen"]
    return erg


def _neustart(erg: dict, vor: str) -> dict | None:
    """SolidWorks frisch starten; None = gut, sonst das Abbruch-Ergebnis (schritt: neustart)."""
    from werkzeuge.sw_neustart import NeustartFehler, neustart   # spät: werkzeuge liegt neben swki im Repo

    try:
        n = neustart()
    except NeustartFehler as e:
        return {**erg, "schritt": "neustart", "vor": vor, "fehler": str(e)}
    if not n.get("einstellungen_ok"):
        return {**erg, "schritt": "neustart", "vor": vor, "einstellungen": n.get("einstellungen"),
                "fehler": "Einstellungen nach dem Neustart nicht wie erwartet (Toggle 10 = False, Integer 6 = 1)"}
    erg.setdefault("neustart", []).append({"vor": vor, **{k: n.get(k) for k in ("privat_mb_vorher", "beendet_s",
                                                                               "gestartet_s")}})
    return None


def pruefer_auftrag(spec_pfad: Path, lauf: int, bericht: dict) -> str:
    """Fertiger Prompt für den Prüfer-Agenten (nur erlaubte Eingaben: Eingabe, Freigabe-Kopien, Prüfbericht, Bilder,
    Steckbrief – keine Protokolle, keine Skripte)."""
    from swki.auftrag import lauf_datei

    ordner = spec_pfad.parent
    kopien = ", ".join(str(p) for p in sorted(ordner.glob("*.freigegeben.yaml")))
    # Dateien statt Ordner, damit der Prüfer alles in einer Runde liest (BTP Umbau 1, Recherche O10)
    eingabe = [p for p in sorted((ordner / "eingabe").rglob("*")) if p.is_file()] if (ordner / "eingabe").is_dir() else []
    if (ordner / "aufgabe.md").exists():
        eingabe.append(ordner / "aufgabe.md")
    bilder = sorted({str(b) for b in (bericht.get("bilder") or {}).values()})
    laufordner = Path(bericht["datei"]).parent if bericht.get("datei") else None
    steck = laufordner / "steckbrief.txt" if laufordner and (laufordner / "steckbrief.txt").exists() else None
    teile = [f"Prüfe Lauf {lauf} von {spec_pfad.name}.",
             f"Eingabe des Nutzers: {', '.join(map(str, eingabe)) or ordner / 'eingabe'}.",
             f"Freigegebene Spezifikation(en): {kopien}.", f"Prüfbericht: {lauf_datei(spec_pfad, lauf, 'pruefbericht')}."]
    if bilder:
        teile.append(f"Screenshots: {', '.join(bilder)}.")
    if vorher := sorted({str(b) for b in (bericht.get("bilder_vorher") or {}).values()}):   # nur bei art: aenderung
        teile.append(f"Vorher-Bilder (Bestand, dieselben Ansichten wie die Screenshots): {', '.join(vorher)}.")
    if bewegung := sorted({str(b) for b in (bericht.get("bilder_bewegung") or {}).values()}):   # Änderung an einer Baugruppe
        teile.append(f"Bewegungsbilder (Lauf, je Grenze min, mitte, max): {', '.join(bewegung)}.")
    if steck:
        teile.append(f"Geometrie-Steckbrief: {steck} (Lage und Vorzeichen zuerst daran prüfen).")
    teile.append("Lies alle genannten Dateien in deiner ersten Antwort parallel. Antworte nur mit dem JSON-Urteil.")
    return " ".join(teile)


def zeichnungspruefer_auftrag(spec_pfad: Path, lauf: int, bericht: dict, baugruppe: str | None = None) -> str:
    """Fertiger Prompt für den Agenten `zeichnungspruefer` (Eingabe, freigegebene Spec, Zeichnungs-Prüfbericht, PDF/PNG,
    Regelkatalog – keine Bauprotokolle, kein Maßplan). Das Urteil trägt den SHA-256 der Zeichnung zurück. `baugruppe`:
    Teil aus dem Lauf dieser Baugruppe/Änderung – dann nur die Freigabe-Kopie des Teils, nicht die der anderen Specs."""
    from swki.auftrag import lauf_datei
    from swki.konfig import PROJEKT
    from swki.spec.freigabe import kopie_pfad

    ordner = spec_pfad.parent
    kopien = (str(kopie_pfad(spec_pfad)) if baugruppe else
              ", ".join(str(p) for p in sorted(ordner.glob("*.freigegeben.yaml"))))
    eingabe = [p for p in sorted((ordner / "eingabe").rglob("*")) if p.is_file()] if (ordner / "eingabe").is_dir() else []
    if (ordner / "aufgabe.md").exists():
        eingabe.append(ordner / "aufgabe.md")
    sha = (bericht.get("ist") or {}).get("sha256_slddrw")
    if not sha:
        raise SwkiFehler("Zeichnungs-Prüfbericht ohne ist.sha256_slddrw – das Urteil ließe sich nicht an die Zeichnung "
                         "binden; swki zeichnung pruefen neu ausführen")
    teile = [f"Prüfe die Zeichnung von Lauf {lauf} von {spec_pfad.name}"
             + (f" (Teil aus dem Lauf von {baugruppe})." if baugruppe else "."),
             f"Eingabe des Nutzers: {', '.join(map(str, eingabe)) or ordner / 'eingabe'}.",
             f"Freigegebene Spezifikation(en): {kopien}.",
             f"Zeichnungs-Prüfbericht: {lauf_datei(spec_pfad, lauf, 'zeichnung.pruefbericht')}."]
    bilder = [str(b) for b in (bericht.get("pdf"), bericht.get("png")) if b]
    if bilder:
        teile.append(f"Zeichnung (PDF, PNG): {', '.join(bilder)}.")
    teile.append(f"Regelkatalog: {PROJEKT / 'swki' / 'wissen' / 'zeichnungsregeln.yaml'}.")
    teile.append(f"Gib im Urteil das Feld sha256_slddrw mit genau diesem Wert zurück: {sha}.")
    teile.extend(_pruefstand_saetze(bericht, spec_pfad, baugruppe is not None, bilder))
    teile.append("Lies alle genannten Dateien in deiner ersten Antwort parallel. Antworte nur mit dem JSON-Urteil.")
    return " ".join(teile)


def lies_uebergabe(pdf: str | Path, spec_pfad: Path, aus_baugruppe: bool) -> dict | None:
    """Die Übergabe `zeichnung.json` neben dem PDF; fehlt sie, ist sie unlesbar oder kein JSON-Objekt: `None`."""
    import json

    from swki.zeichnung.zeichnen import uebergabe_datei

    try:
        daten = json.loads(uebergabe_datei(Path(pdf).parent, spec_pfad, aus_baugruppe).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return daten if isinstance(daten, dict) else None


def _pruefstand_saetze(bericht: dict, spec_pfad: Path, aus_baugruppe: bool, bilder: list[str]) -> list[str]:
    """Drei Sätze für den Zeichnungsprüfer (Design 2026-12-05 §5.3): was die Maschine entschieden hat, was offen bleibt,
    welche Ausnahmen gelten. Die Übergabe `zeichnung.json` liegt neben dem PDF; fehlt sie, gilt `uebergabe=None`."""
    from swki.zeichnung.ausnahmen import geltende, lade_ausnahmen
    from swki.zeichnung.pruefen import maschinell_entschieden
    from swki.zeichnung.regeln import lade_regeln

    uebergabe = lies_uebergabe(bilder[0], spec_pfad, aus_baugruppe) if bilder else None
    entschieden, offen = maschinell_entschieden(bericht, lade_regeln())
    ausnahmen = geltende(lade_ausnahmen(), uebergabe)
    return [f"Maschinell entschieden (nicht systematisch nachprüfen): {', '.join(entschieden) or 'nichts'}.",
            f"Nicht oder nur teilweise maschinell geprüft – bitte prüfen: {'; '.join(offen) or 'nichts'}.",
            "Bekannte Ausnahmen (nie melden): " + ("; ".join(f"{a.id}: {a.text}" for a in ausnahmen) or "keine") + "."]


def _zeichnung_entfaellt(spec_pfad: Path) -> dict | None:
    """`--zeichnung` für ein Teil ohne Zeichnungspflicht (`swki.zeichnung.pflicht`, Nutzer 29.11.2026: nur gefräste,
    gedrehte, geschliffene oder erodierte Teile): nichts bauen, nichts zeichnen, klar melden. None: zeichnen."""
    from swki.spec.laden import SpecFehler, lade_yaml
    from swki.zeichnung.pflicht import zeichnungspflicht

    try:
        entfaellt = zeichnungspflicht(lade_yaml(spec_pfad), spec_pfad.name)[0]
    except SpecFehler:
        return None   # unlesbar: der normale Weg meldet es
    if entfaellt is None:
        return None
    return {"spec": spec_pfad.name, "schritt": "fertig", "zeichnung": {"entfaellt": True, "meldungen": [entfaellt]},
            "naechstes": f"Keine Zeichnung für {spec_pfad.name}; bauen und prüfen: swki durchlauf {spec_pfad.name}"}


def _zeichnung_aus_baugruppe(spec_pfad: Path, neustart: bool) -> dict | None:
    """`--zeichnung` für eine Teil-Spec ohne eigene Läufe in einem Baugruppen- oder Änderungs-Auftrag: Ist der letzte Lauf
    mit dem Teil bestanden (`swki.pruefung.teillauf`), wird gezeichnet; sonst nie bauen (das Teil entsteht im Lauf der
    Baugruppe), sondern melden. None: Einzelteil-Weg."""
    from swki.pruefung.teillauf import TeilLaufFehler, baugruppen_specs, teil_laeufe

    erg: dict = {"spec": spec_pfad.name}
    try:
        laeufe = teil_laeufe(spec_pfad)
    except TeilLaufFehler as e:
        return {**erg, "schritt": "zeichnen", "fehler": str(e), **e.daten}
    if laeufe is None:
        return None
    bg = laeufe[-1].baugruppe.name if laeufe else ", ".join(p.name for p, _ in baugruppen_specs(spec_pfad))
    if laeufe and laeufe[-1].bestanden:
        return _zeichnung_schritte(spec_pfad, laeufe[-1].lauf, {**erg, "baugruppe": bg}, neustart, baugruppe=bg)
    grund = f"Lauf {laeufe[-1].lauf}: {laeufe[-1].grund}" if laeufe else "noch kein Lauf"
    return {**erg, "baugruppe": bg, "schritt": "zeichnen", "code": "ZEICHNUNG_LAUF_NICHT_BESTANDEN",
            "fehler": f"kein bestandener Lauf mit {spec_pfad.name} ({grund})",
            "naechstes": f"Das Teil wird in {bg} gebaut und geprüft: swki durchlauf {bg} (Prüfer), danach "
                         f"swki durchlauf {spec_pfad.name} --zeichnung"}


def _zeichnung_schritte(spec_pfad: Path, lauf: int, erg: dict, neustart: bool, baugruppe: str | None = None) -> dict:
    """Zeichnen und Zeichnung prüfen für einen bestandenen Lauf (kein Bauen)."""
    from swki.zeichnung.zeichnen import zeichnen
    from swki.zeichnung.zeichnung_pruefen import zeichnung_pruefen

    erg = {**erg, "lauf": lauf}
    if neustart and (abbruch := _neustart(erg, "zeichnen")):
        return abbruch
    try:
        z = zeichnen(spec_pfad, lauf)
    except SwkiFehler as e:
        d = getattr(e, "daten", {})
        return {**erg, "schritt": "zeichnen", "fehler": str(e), **d}
    if neustart and (abbruch := _neustart(erg, "zeichnung_pruefen")):
        return abbruch
    try:
        p = zeichnung_pruefen(spec_pfad, lauf)
    except SwkiFehler as e:
        return {**erg, "schritt": "zeichnung_pruefen", "fehler": str(e), **getattr(e, "daten", {})}
    erg["zeichnung"] = {"pdf": p.get("pdf") or z.get("pdf"), "bestanden": p.get("bestanden"),
                        "maengel": p.get("maengel", []), "nicht_geprueft": p.get("nicht_geprueft", []),
                        "kopf": p.get("kopf"), "meldungen": list(z.get("meldungen") or []) + list(p.get("meldungen") or [])}
    try:
        erg["zeichnungspruefer_auftrag"] = zeichnungspruefer_auftrag(spec_pfad, lauf, p, baugruppe)
    except SwkiFehler as e:
        return {**erg, "schritt": "zeichnung_pruefen", "fehler": str(e)}
    return {**erg, "schritt": "fertig",
            "naechstes": f"Zeichnungsprüfer-Agent starten, Urteil nach protokolle/{spec_pfad.stem}.lauf-{lauf}."
                         "zeichnungspruefer.json, dann swki bericht"}


def durchlauf(spec_pfad: Path, freigeben: bool = False, maximal: int | None = None, neustart: bool = False,
              alles_neu: bool = False, zeichnung: bool = False) -> dict:
    """`zeichnung`: Ist der letzte Lauf bestanden (inkl. Prüfer), wird er gezeichnet und die Zeichnung geprüft, ohne zu
    bauen (swki zeichnen verlangt das Prüfer-Urteil, ein Aufruf kann nicht bauen, prüfen und zeichnen). Sonst läuft der
    normale Durchlauf, und `naechstes` nennt Prüfer und danach `--zeichnung`."""
    if zeichnung:
        from swki.pruefung.schleife import lies_laeufe

        spec_pfad = spec_pfad.resolve()
        if entfaellt := _zeichnung_entfaellt(spec_pfad):
            return entfaellt
        alle = lies_laeufe(spec_pfad)
        if not alle and (aus_bg := _zeichnung_aus_baugruppe(spec_pfad, neustart)) is not None:
            return aus_bg
        if alle and alle[-1]["bestanden"]:
            return _zeichnung_schritte(spec_pfad, alle[-1]["lauf"], {"spec": spec_pfad.name}, neustart)
        erg = durchlauf(spec_pfad, freigeben, maximal, neustart, alles_neu)
        if erg.get("pruefer_auftrag"):
            erg["naechstes"] = f"Prüfer-Agent starten, danach swki durchlauf {spec_pfad.name} --zeichnung"
        return erg
    from swki.compiler.bauen import BauAbbruch, _bauen
    from swki.pruefung.befehle import pruefen, status
    from swki.spec.befehle import _freigeben, _validieren

    spec_pfad = spec_pfad.resolve()
    erg: dict = {"spec": spec_pfad.name}
    try:
        v = _validieren(Namespace(spec=str(spec_pfad)))
    except SwkiFehler as e:
        return {**erg, "schritt": "validieren", "fehler": str(e), **getattr(e, "daten", {})}
    erg["hinweise"] = v.get("hinweise", [])
    if "auto" in v:
        erg["auto"] = v["auto"]
    pruefwerte = [h for h in erg["hinweise"] if h.get("art") == "pruefwert"]
    if freigeben and pruefwerte:   # nach der Freigabe kostet ein falscher Prüfwert eine neue Freigabe
        return {**erg, "schritt": "validieren", "pruefwerte": pruefwerte,
                "fehler": "Prüfwert weicht von der Rechnung aus den Features ab – Spec korrigieren (oder bewusst "
                          "abweichend: swki freigeben, dann swki durchlauf ohne --freigeben)"}
    if freigeben:
        try:
            f = _freigeben(Namespace(spec=str(spec_pfad)))
        except SwkiFehler as e:
            return {**erg, "schritt": "freigeben", "fehler": str(e), **getattr(e, "daten", {})}
        erg["freigegeben"] = f.get("kopie", True)
    if neustart and (abbruch := _neustart(erg, "bauen")):
        return abbruch
    try:
        b = _bauen(Namespace(spec=str(spec_pfad), lauf=None, verwerfen=False, uebernommen=False,
                             alles_neu=alles_neu))
    except BauAbbruch as e:
        d, f = e.daten, e.daten.get("fehler") or {}
        return {**erg, "schritt": "bauen", "lauf": d.get("lauf"), "code": f.get("code"), "meldung": f.get("meldung"),
                "knoten": [k for k in d.get("knoten", []) if k.get("status") not in ("ok", "uebersprungen")]}
    except SwkiFehler as e:
        return {**erg, "schritt": "bauen", "fehler": str(e), **getattr(e, "daten", {})}
    erg |= {"lauf": b["lauf"], "bau_s": b.get("dauer_s")}
    if "teile_gebaut" in b:   # Baugruppe: welche Eigenteile neu gebaut, wie viele übernommen (BTP Umbau 3)
        erg |= {"teile_gebaut": b["teile_gebaut"], "teile_wiederverwendet": len(b["teile_wiederverwendet"])}
    if neustart and (abbruch := _neustart(erg, "pruefen")):
        return abbruch
    try:
        p = pruefen(spec_pfad, b["lauf"])
    except SwkiFehler as e:
        return {**erg, "schritt": "pruefen", "fehler": str(e), **getattr(e, "daten", {})}
    erg["pruefung"] = _kurz_pruefung(p)
    if p.get("bestanden"):
        erg["pruefer_auftrag"] = pruefer_auftrag(spec_pfad, b["lauf"], p)
    st = status(spec_pfad, maximal)
    erg |= {"schritt": "fertig", "empfehlung": st["empfehlung"], "empfehlung_text": st["text"],
            "naechstes": "Prüfer-Agent starten (Eingabe, freigegebene Spec, Prüfbericht, Bilder)"
            if p.get("bestanden") else "nachbessern (Bauweg) und erneut swki durchlauf"}
    return erg


def einrichten(subparsers) -> None:
    p = subparsers.add_parser("durchlauf", help="validieren, (freigeben), bauen, prüfen, status in einem Aufruf")
    p.add_argument("spec")
    p.add_argument("--freigeben", action="store_true",
                   help="vorher freigeben – nur nach ausdrücklichem OK des Nutzers zu den Anforderungen")
    p.add_argument("--max", type=ganzzahl_ab(0, "--max"), help="maximale Nachbesserungen laut Anweisung im Chat")
    p.add_argument("--neustart", action="store_true",
                   help="SolidWorks vor dem Bauen und vor dem Prüfen frisch starten (Baugruppen mit Bewegungen, auch fremde)")
    p.add_argument("--alles-neu", action="store_true",
                   help="Baugruppe: auch unveränderte Eigenteile neu bauen statt aus einem früheren Lauf übernehmen")
    p.add_argument("--zeichnung", action="store_true",
                   help="letzten bestandenen Lauf zeichnen und die Zeichnung prüfen (ohne Bauen); sonst normaler Durchlauf")
    p.set_defaults(func=lambda a: durchlauf(Path(a.spec), a.freigeben, a.max, neustart=a.neustart,
                                            alles_neu=a.alles_neu, zeichnung=a.zeichnung))
