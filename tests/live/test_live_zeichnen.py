"""Live: Zeichnungsableitung Z1.3 – Buchse (Drehteil) und Spannplatte (Frästeil) zeichnen (Stufe 1–3, Plan 2026-11-17
Task 5 ff.), dazu die Stufe-4-Referenzen SpannplatteZ und BuchseZ mit Toleranzen, Passungen, Ⓔ, Rauheit, Form/Lage und
Sammelangaben (Plan 2026-11-27 Task 6). SolidWorks muss laufen, frisch gestartet.

In jedem Fall wird die gespeicherte SLDDRW danach über den Rückleser der Zeichnungsprüfung wieder geöffnet (Stufe-4-
Befund 27.11.2026: Toleranz und Zusätze am Modellmaß gingen beim Wiederöffnen verloren); Toleranzen und Zusätze müssen
am Zeichnungsmaß erhalten sein. Die Prüfung der Zeichnung selbst (`swki zeichnung pruefen`) testet
`test_live_zeichnung_pruefen.py`.

Z1.5 vorgezogen (Nutzer 28.11.2026 „Ja, in die Felder“): gezeichnet wird mit dem Formatsatz aus config/rechner.yaml
(Krampe): Sammelangaben in den Feldern des Schriftfelds, kein Band, kein Rauheitsfeld. Der Rückfall auf die
SW-Standardformate (`sw_rueckfall`, Rechner-Override nur für `swki zeichnen`) bleibt mit der BuchseZ geprüft."""

import hashlib
import json
import re
import shutil
import time
from dataclasses import replace
from itertools import combinations
from pathlib import Path

import pytest

from swki.auftrag import lauf_datei
from swki.cli import main
from swki.konfig import lade_rechner, lade_standard
from swki.spec.freigabe import freigegebene_spec
from swki.zeichnung import formatsatz as fs
from swki.zeichnung.blatt import MASSSTAEBE, belegt, zeichenfeld
from swki.zeichnung.massplan import massplan
from swki.zeichnung.pruefen import (_huelle_plan, _toleranz_ok, _traegt_huelle, _zusatz_ok, angabentext,
                                    masse_umbenennen, meldungscode, normtext, zuordnen)
from swki.zeichnung.toleranzangaben import sammelangaben, schriftfeld_werte, werkstoff, zeichnungsnummer
from swki.zeichnung.zuordnung import max_je_ansicht
from tests.live.test_live_zeichnung_pruefen import _krampe_noetig, _offen

pytestmark = pytest.mark.sw
REFERENZ = Path(__file__).parents[1] / "referenz"
FAELLE = [("buchse", "buchse.yaml", True), ("stil", "spannplatte.yaml", False)]

# Erlaubte Restmeldungen der Stufe-4-Fälle, nach Code (live 28.11.2026). Jeder andere Code – und jede Meldung ohne
# Code – lässt den Test scheitern. Die Rauheit an nur einer von n Instanzen (RAUHEIT_NUR_EINE_INSTANZ) ist eine offene
# Nutzerentscheidung (ergebnisse.md, Stufe 4). Stiftbohrungen ohne eigene Rauheit (Nutzer 28.11.2026): kein
# ANMERKUNG_KREUZT mehr.
REST_SPANNPLATTE_Z = {
    "RAUHEIT_NUR_EINE_INSTANZ",  # nur der Taschenboden (t1/s1): SolidWorks setzt eine Hinweislinie
    "ANSICHT_DICHT",             # Nutzer 19.11.2026: „13 Maße hinnehmen“
    "EINZELHEIT_NICHT_FUER",     # Protokoll der Ansichtswahl
    "EINZELHEIT",                # Protokoll: Tasche in die Einzelheit ausgelagert
    "LAUF_NICHT_BESTANDEN",      # der Test zeichnet ohne Prüfer-Urteil
}
REST_BUCHSE_Z = {"LAUF_NICHT_BESTANDEN"}
# Z1.5 (Krampe): A4 gewollt → A3 quer genommen (der Satz hat kein A4). Kein SCHRIFTFELD_EINGEPASST mehr: mit der
# Kurzschreibweise (Nutzer 28.11.2026 „Lieber kürzer schreiben“) passt jeder Feldwert der Referenzen ohne Verkleinerung
REST_KRAMPE = {"FORMAT_ERSATZ"}
FAELLE_Z = [
    # spec, drehteil, erlaubte Codes, mindestens tolerierte Maße / Maße mit Zusatz / Maße mit Ⓔ (Wiederöffnen),
    # Rückfall auf die SW-Standardformate
    pytest.param("spannplatte_z.yaml", False, REST_SPANNPLATTE_Z | REST_KRAMPE, 1, 1, 0, False, id="spannplatte_z"),
    pytest.param("buchse_z.yaml", True, REST_BUCHSE_Z | REST_KRAMPE, 2, 2, 2, False, id="buchse_z"),
    pytest.param("buchse_z.yaml", True, REST_BUCHSE_Z, 2, 2, 2, True, id="buchse_z_sw_rueckfall"),
]


@pytest.fixture
def sw_rueckfall(monkeypatch):
    """Rechner-Override nur für `swki zeichnen`: ohne Formatsatz, also die SW-Standardformate (Rückfall)."""
    from swki.zeichnung import zeichnen as zmod
    r = replace(lade_rechner(), zeichnung_formatsatz=None)
    monkeypatch.setattr(zmod, "lade_rechner", lambda: r)
    return r


def _lauf(capsys, *argv):
    code = main(list(argv))
    return code, json.loads(capsys.readouterr().out)


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _ueberlappt(a, b) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def _bauen_und_zeichnen(capsys, spec_pfad: Path, ablage: str):
    """validieren → freigeben → bauen → zeichnen (ungeprüft: nur zur Ansicht); PDF und PNG für die Durchsicht durch den
    Nutzer nach `<arbeitsordner>/<ablage>` (vor den Prüfungen, damit ein Befund sichtbar bleibt)."""
    assert _lauf(capsys, "validieren", str(spec_pfad))[0] == 0
    assert _lauf(capsys, "freigeben", str(spec_pfad))[0] == 0
    code, bau = _lauf(capsys, "bauen", str(spec_pfad))
    assert code == 0, bau
    teil = next(Path(bau["ordner"]).glob("*.SLDPRT"))
    sha = _sha(teil)
    code, z = _lauf(capsys, "zeichnen", str(spec_pfad), "--lauf", str(bau["lauf"]))
    assert code == 0, z
    ziel = lade_rechner().arbeitsordner / ablage
    ziel.mkdir(exist_ok=True)
    for schluessel in ("pdf", "png"):
        shutil.copy2(z[schluessel], ziel / Path(z[schluessel]).name)
    # Übergabe samt Meldungen neben das PDF (der Auftrag wird nach dem Test gelöscht)
    shutil.copy2(z["uebergabe"], ziel / f"{Path(z['zeichnung']).stem}.zeichnung.json")
    for schluessel in ("zeichnung", "pdf", "png"):
        assert Path(z[schluessel]).stat().st_size > 0, schluessel
    return bau, teil, sha, z


def _pruefe_blatt(z) -> None:
    """Ansichten im Zeichenfeld, nicht im Schriftfeld oder auf dem Logo (Formatsatz), nicht übereinander."""
    x0, y0, x1, y1 = zeichenfeld(z["format"])
    umrisse = [a["umriss_mm"] for a in z["ansichten"]]
    for u in umrisse:
        assert x0 <= u[0] and u[2] <= x1 and y0 <= u[1] and u[3] <= y1, u
        for b in belegt(z["format"], fs.satz(z["formatsatz"])):
            assert not _ueberlappt(u, b), (u, b)
    for a, b in combinations(umrisse, 2):
        assert not _ueberlappt(a, b), (a, b)


def _pruefe_wiedergeoeffnet(spec_pfad: Path, lauf: int, z: dict, teil: Path, bekannt: tuple[str, ...] = ()) -> dict[str, int]:
    """Eigener Schritt: die gespeicherte SLDDRW schreibgeschützt öffnen (Rückleser Z1.4) und je Plan-Maß mit Toleranz
    oder Textzusatz prüfen, dass Toleranz, Zusatz und Ⓔ erhalten sind; umgewandelte Modellmaße müssen
    Zeichnungsmaße sein. Bohrungsangaben (Hinweise) müssen mit ihrem Text erhalten sein. Rückgabe: Anzahl der
    geprüften Maße mit Toleranz, Zusatz, Ⓔ. `bekannt`: Plan-IDs, deren Toleranz bekanntermaßen nicht dauerhaft ist
    (MASS_NICHT_DAUERHAFT, offen)."""
    from swki.zeichnung.rueckleser import lies_zeichnung  # spät: COM

    daten = json.loads(Path(z["uebergabe"]).read_text(encoding="utf-8"))
    drw = Path(z["zeichnung"])
    vorher, offen = (_sha(teil), _sha(drw)), _offen()
    ist = lies_zeichnung(drw, dict(daten.get("ansichten") or {}))
    assert (_sha(teil), _sha(drw)) == vorher, "das Wiederöffnen hat Teil oder Zeichnung verändert"
    assert _offen() == offen, "das Wiederöffnen hat Dokumente offen gelassen oder geschlossen"
    # ohne PDF fehlt die Geometrie der Texte (Plan 2026-12-05 Task 8, Review M4: nur genau diese Meldung); geprüft
    # wird sie in test_live_zeichnung_pruefen
    assert not [m for m in ist.meldungen if m != "GEOMETRIE_UNGELESEN: Blatt – Texte: kein PDF"], ist.meldungen
    umgewandelt = daten.get("zeichnungsmasse") or {}
    ist = masse_umbenennen(ist, umgewandelt)
    protokoll = json.loads(lauf_datei(spec_pfad, lauf, "protokoll").read_text(encoding="utf-8"))
    plan = massplan(freigegebene_spec(spec_pfad), protokoll)
    zuordnung = zuordnen(ist, plan)
    zahl = {"toleranz": 0, "zusatz": 0, "huelle": 0}
    fehler = []
    for m in plan:
        if m.quelle not in ("modell", "neu"):
            continue
        zusatz = bool(normtext(m.praefix) or normtext(m.suffix))
        if (m.toleranz is None and not zusatz) or m.id in bekannt:
            continue
        c = zuordnung.get(m.id)
        if c is None:
            fehler.append(f"{m.id}: nach dem Wiederöffnen kein Maß {m.wert}")
            continue
        if m.quelle == "modell" and m.name not in umgewandelt:
            fehler.append(f"{m.id}: {m.name} ist kein Zeichnungsmaß (Toleranz/Zusatz am Modellmaß)")
        if not _toleranz_ok(c, m):
            fehler.append(f"{m.id}: Toleranz {c.toleranz} statt {m.toleranz}")
        if not _zusatz_ok(c, m):
            fehler.append(f"{m.id}: Zusatz „{c.praefix}|{c.suffix}“ statt „{m.praefix}|{m.suffix}“")
        if _traegt_huelle(c) != _huelle_plan(m):
            fehler.append(f"{m.id}: Ⓔ {'fehlt' if _huelle_plan(m) else 'zu viel'} („{c.suffix}“)")
        zahl["toleranz"] += m.toleranz is not None
        zahl["zusatz"] += zusatz
        zahl["huelle"] += _huelle_plan(m)
    hinweise = [angabentext(a.text) for a in ist.angaben if a.art == "hinweis"]
    for m in plan:
        if m.quelle == "angabe" and angabentext(m.text) not in hinweise:
            fehler.append(f"{m.id}: Bohrungsangabe „{angabentext(m.text)}“ nach dem Wiederöffnen nicht gefunden")
    assert not fehler, fehler
    return zahl


def _pruefe_felder(z, spec_daten) -> None:
    """Z1.5: jeder Feldwert (`schriftfeld_werte`) steht im PDF im eigenen Feld, nichts ragt aus seinem Feld; kein Band
    über dem Schriftfeld, kein Rauheitsfeld."""
    from swki.zeichnung.lesbarkeit import texte
    zeilen = texte(Path(z["pdf"]))
    _, y0, x1, _ = zeichenfeld(z["format"])
    satz = fs.satz(z["formatsatz"])
    werte = schriftfeld_werte(spec_daten)
    meldungen = fs.felder_pruefen(zeilen, [("Z-SAM-5", k, v) for k, v in werte.items()], satz, (x1, y0), werte)
    assert meldungen == [], meldungen
    je_feld = fs.feldzeilen(zeilen, satz, (x1, y0))
    assert fs.feldtext(je_feld[satz.feld("DateCompleted")]), "Ausgabedatum leer"
    # Plan 2026-12-04 Aufgabe B: Werkstoff, Zeichnungsnummer und Ausgabedatum zeigt die Zeichnung selbst
    assert fs.feldtext(je_feld[satz.feld("Material")]) == werkstoff(spec_daten)
    assert fs.feldtext(je_feld[satz.feld("Zeichnungsnummer")]) == zeichnungsnummer(spec_daten)
    assert fs.feldtext(je_feld[satz.feld("DateCompleted")]) == time.strftime("%d.%m.%Y")
    text = " ".join(t for t, _ in zeilen)
    for weg in ("Allgemeintoleranzen ISO 2768", "Alle Flächen ohne", "Kanten ISO 13715 −0,1", "Halbzeug: "):
        assert weg not in text, weg


def _pdf_text(pdf: str) -> str:
    import pymupdf
    with pymupdf.open(pdf) as doc:
        return doc[0].get_text()


def _huellsymbole(pdf: str) -> list[str]:
    """Zeilen des PDFs mit einem Hüllsymbol `<MOD-EP>`: pymupdf liest es als alleinstehendes „E“ (Live 27.11.:
    „32,00 k6 E“); gezählt wird es nur mit seinem Ring aus kurzen Strichen (`lesbarkeit._huellringe/_ringstrich`)."""
    import pymupdf

    from swki.zeichnung.lesbarkeit import PT_MM, _huellringe, _ringstrich
    aus = []
    with pymupdf.open(pdf) as doc:
        page = doc[0]
        hoehe = page.rect.height * PT_MM

        def mm(x, y):
            return (x * PT_MM, hoehe - y * PT_MM)

        linien = [(mm(e[1].x, e[1].y), mm(e[2].x, e[2].y)) for d in page.get_drawings() for e in d["items"]
                  if e[0] == "l"]
        for block in page.get_text("rawdict")["blocks"]:
            for zeile in block.get("lines", []):
                zeichen = [{**c, "groesse": s["size"]} for s in zeile["spans"] for c in s["chars"]]
                ringe = _huellringe(zeichen, mm)
                if ringe and sum(_ringstrich(a, b, ringe) for a, b in linien) >= 8:
                    aus.append("".join(c["c"] for c in zeichen).strip())
    return aus


@pytest.mark.parametrize(("ordner", "spec", "drehteil"), FAELLE)
def test_zeichnen(capsys, tmp_path, ordner, spec, drehteil):
    _krampe_noetig()
    auftrag = tmp_path / f"SWKI-LIVE-ZEICHNEN-{ordner}"
    shutil.copytree(REFERENZ / ordner, auftrag)
    spec_pfad = auftrag / spec
    try:
        bau, teil, sha, z = _bauen_und_zeichnen(capsys, spec_pfad, "Z1-STUFE1")  # Stufe-3-Stand für die Durchsicht
        assert z["format"] in ("A4", "A3quer") and z["formatsatz"] == lade_rechner().zeichnung_formatsatz
        if z["formatsatz"] == "krampe":
            assert z["format"] == "A3quer"
            _pruefe_felder(z, freigegebene_spec(spec_pfad))
            assert not [m for m in z["meldungen"] if m.startswith(("SCHRIFTFELD_WERT", "SCHRIFTFELD_UEBERLAUF",
                                                                    "SCHRIFTFELD_EIGENSCHAFT",
                                                                    "SCHRIFTFELD_EINGEPASST"))], z["meldungen"]
        assert tuple(int(x) for x in z["massstab"].split(":")) in MASSSTAEBE
        rollen = [a["rolle"] for a in z["ansichten"]]
        assert "haupt" in rollen
        assert any(m.startswith("LAUF_NICHT_BESTANDEN") for m in z["meldungen"])
        # Referenzen Buchse und Spannplatte (Stil) ohne `verfahren`: rückwärtskompatibel gezeichnet, nie still (Nutzer
        # 29.11.2026); die Referenz-Specs bleiben unverändert (verfahren ginge in Prüfsumme und Wiederverwendung ein)
        assert any(m.startswith("VERFAHREN_FEHLT") for m in z["meldungen"]), z["meldungen"]
        # Stufe 2: Maßplan vollständig gesetzt oder jede Lücke gemeldet; keine Ansicht über der Obergrenze
        masse = z["masse"]
        # Live 18.11.2026: kein Pflichtmaß verwerfen – über der Obergrenze nur mit ANSICHT_DICHT
        assert masse["gesetzt"] == masse["plan"], z["meldungen"]
        assert max(masse["je_ansicht"].values()) <= max_je_ansicht(lade_standard()) or any(
            m.startswith("ANSICHT_DICHT") for m in z["meldungen"]), masse
        assert not any(m.startswith(("MASS_NICHT_GELOESCHT", "MASS_NICHT_GESETZT")) for m in z["meldungen"]), z["meldungen"]
        # Nutzer 18.11.2026: lesbar – kein Text auf Text, keine Linie durch eine Maßzahl (Prüfung am PDF)
        assert not any(m.startswith("LESBARKEIT") for m in z["meldungen"]), z["meldungen"]
        # Schriftfeld zeigt den Dateinamen = Zeichnungsnummer (18.11.: PDF vor der Zeichnung gespeichert → „Zeichn1“)
        import pymupdf
        with pymupdf.open(z["pdf"]) as doc:
            assert Path(z["zeichnung"]).stem in doc[0].get_text(), "Zeichnungsnummer fehlt im Schriftfeld"
        # Stufe 3: Bohrungsangaben als Hinweise mit Hinweislinie, Textzusätze an Maßen; im PDF Zeile für Zeile
        angaben = z["angaben"]
        assert angaben["plan"] >= 1 and angaben["gesetzt"] == angaben["plan"], (angaben, z["meldungen"])
        assert not any(m.startswith("ANGABE_") for m in z["meldungen"]), z["meldungen"]
        with pymupdf.open(z["pdf"]) as doc:
            text = doc[0].get_text()
        erwartet = (["5 × M6 – 10 tief", "Kernloch 12 tief", "Senkung Ø6 × 90°", "2 × Ø8 – 15 tief", "Fase 0,5 × 45°",
                     "4 × 30,00 (= 120)", "DETAIL Z"] if not drehteil
                    else ["4 × Ø6 – durch", "TK Ø40"])
        for zeile in erwartet:
            assert zeile in text, (zeile, text)
        # Nutzer 28.11.2026: vergrößert „DETAIL“, im Blattmaßstab „AUSSCHNITT“, nie „EINZELHEIT“ (Einzelheit hier 2 × Blatt)
        assert "EINZELHEIT" not in text and "AUSSCHNITT" not in text, text
        if drehteil:
            assert text.count("× 45°") >= 2, text
        if not drehteil:
            # Nutzer 18.11.2026: dichte Hauptansicht → Einzelheit; nur Maße mit beiden Bezügen im Rahmen (19.11.: die
            # Nutmaße hängen an der Plattenmitte) → Tasche samt Eckradius. Höchstens ein Maß über der Obergrenze, gemeldet
            # („60,00“ der Nut; Nutzer 19.11.2026: „13 Maße hinnehmen“)
            assert sorted(rollen) == ["drauf", "einzelheit", "haupt", "seite"], rollen
            # Nutzer 19.11.2026: untere Ansicht als Schnitt durch die Taschen, Taschentiefe mit sichtbarem Bezug
            assert z["schnitt"] and z["schnitt"].startswith("Schnitt"), z["schnitt"]
            assert not any(m.startswith(("BEZUG_OHNE_KANTE", "SCHNITT_")) for m in z["meldungen"]), z["meldungen"]
            assert any(m.startswith("EINZELHEIT: t1") for m in z["meldungen"]), z["meldungen"]
            assert max(masse["je_ansicht"].values()) <= max_je_ansicht(lade_standard()) + 1, masse
            assert (max(masse["je_ansicht"].values()) <= max_je_ansicht(lade_standard())
                    or any(m.startswith("ANSICHT_DICHT") for m in z["meldungen"])), z["meldungen"]
            # Nutzer 18.11.2026: Mittellinien für Maße ab Teilmitte – Haupt- und Seitenansicht, als Strichpunktlinie
            assert not any(m.startswith(("MITTELLINIE_", "HILFSLINIE_NICHT")) for m in z["meldungen"]), z["meldungen"]
            with pymupdf.open(z["pdf"]) as doc:
                strichpunkt = [it for d in doc[0].get_drawings() if "43.2" in str(d.get("dashes"))
                               for it in d["items"] if it[0] == "l" and abs(it[1] - it[2]) * 25.4 / 72 > 30]
            assert len(strichpunkt) >= 3, len(strichpunkt)  # waagrecht + senkrecht (haupt), waagrecht (seite)
            # „Details werden in der Regel vergrößert, sonst braucht man kein Detail.“ (Nutzer 18.11.2026)
            f = {a["rolle"]: a["massstab"] for a in z["ansichten"]}
            blatt = int(z["massstab"].split(":")[0]) / int(z["massstab"].split(":")[1])
            assert f["einzelheit"] >= 2 * blatt - 1e-9 and f["haupt"] == blatt, (f, z["massstab"])
        if drehteil:
            assert z["schnitt"] and z["schnitt"].startswith("Schnitt") and "seite" in rollen
        _pruefe_blatt(z)
        # Stufe 4: auch die Zusätze der Stufe 3 („4 × 30,00 (= 120)“, „× 45°“) überleben das Wiederöffnen
        assert _pruefe_wiedergeoeffnet(spec_pfad, bau["lauf"], z, teil)["zusatz"] >= 1
        assert _sha(teil) == sha
        # Z1.5: mit dem Krampe-Schriftfeld besteht das Stufe-3-Teil die Zeichnungsprüfung (Benennung steht im Feld)
        code, b = _lauf(capsys, "zeichnung", "pruefen", str(spec_pfad), "--lauf", str(bau["lauf"]))
        assert code == 0, b
        p = {x["id"]: x for x in b["pruefungen"]}
        assert p["schriftfeld"]["ok"] is True and p["sammelangaben"]["ok"] is True, b["maengel"]
        assert b["bestanden"] is True, b["maengel"]
    finally:
        shutil.rmtree(lade_rechner().arbeitsordner / auftrag.name, ignore_errors=True)


@pytest.mark.parametrize(("spec", "drehteil", "erlaubt", "min_tol", "min_zusatz", "min_huelle", "rueckfall"),
                         FAELLE_Z)
def test_zeichnen_stufe4(capsys, tmp_path, request, spec, drehteil, erlaubt, min_tol, min_zusatz, min_huelle,
                         rueckfall):
    """Stufe 4 (Plan 2026-11-27 Task 6): Anforderungen und Sammelangaben im PDF, erhalten nach dem Wiederöffnen,
    nur die erlaubten Restmeldungen. Ablage `Z1-STUFE4` (die Stufe-3-PDFs bleiben in `Z1-STUFE1`), der Rückfall auf
    die SW-Standardformate in `Z1-STUFE4-SW`. Mit Formatsatz (Krampe): Sammelangaben in den Feldern (Z1.5)."""
    if rueckfall:
        request.getfixturevalue("sw_rueckfall")
    else:
        _krampe_noetig()
    auftrag = tmp_path / f"SWKI-LIVE-ZEICHNEN-{Path(spec).stem}"  # nie „Z1-STUFE4“: das finally löscht den Auftrag
    auftrag.mkdir()
    spec_pfad = auftrag / spec
    shutil.copy2(REFERENZ / "zeichnung" / spec, spec_pfad)
    offen = _offen()
    try:
        bau, teil, sha, z = _bauen_und_zeichnen(capsys, spec_pfad, "Z1-STUFE4-SW" if rueckfall else "Z1-STUFE4")
        felder = z["formatsatz"] == "krampe"
        assert z["format"] in ("A4", "A3quer") and (z["formatsatz"] == "sw") is rueckfall
        assert tuple(int(x) for x in z["massstab"].split(":")) in MASSSTAEBE
        meldungen = z["meldungen"]
        fremd = [m for m in meldungen if meldungscode(m) not in erlaubt]
        assert not fremd, fremd
        # Nutzer 28.11.2026: Rauheit an nur einer Instanz bleibt allein beim Taschenboden (Stiftbohrung ohne Rauheit)
        eine = [m for m in meldungen if meldungscode(m) == "RAUHEIT_NUR_EINE_INSTANZ"]
        assert all(m.startswith("RAUHEIT_NUR_EINE_INSTANZ: t1 ") for m in eine), eine
        assert any(m.startswith("LAUF_NICHT_BESTANDEN") for m in meldungen), meldungen
        assert z["masse"]["gesetzt"] == z["masse"]["plan"], (z["masse"], meldungen)
        assert z["angaben"]["plan"] >= 1 and z["angaben"]["gesetzt"] == z["angaben"]["plan"], (z["angaben"], meldungen)
        # Rauheit, Rahmen, Bezüge: nur die SpannplatteZ hat welche (BuchseZ: Passungen, Behandlung, Halbzeug)
        assert z["anmerkungen"]["gesetzt"] == z["anmerkungen"]["plan"], (z["anmerkungen"], meldungen)
        assert drehteil or z["anmerkungen"]["plan"] >= 1, z["anmerkungen"]
        roh = _pdf_text(z["pdf"])
        assert Path(z["zeichnung"]).stem in roh, "Zeichnungsnummer fehlt im Schriftfeld"
        text = " ".join(roh.split())
        spec_daten = freigegebene_spec(spec_pfad)
        from swki.zeichnung.toleranzangaben import SAMMEL_RAUHEIT_FELD
        if felder:  # Z1.5: Werte in den Feldern des Schriftfelds, kein Band, kein Rauheitsfeld
            _pruefe_felder(z, spec_daten)
            erwartet = []
        else:
            erwartet = list(sammelangaben({})[:4])  # die vier immer geltenden Sammelzeilen
            assert erwartet == sammelangaben(spec_daten)[:4]
            # Behandlung, Halbzeug; Rauheitsfeld (Nutzer 28.11.2026): „Ra 3,2“ im Symbol, „Alle Flächen ohne“ / „andere
            # Angabe“
            erwartet += sammelangaben(spec_daten)[4:] + list(SAMMEL_RAUHEIT_FELD)
        assert "Oberflächen ohne Angabe" not in text
        for alt in ("einsatzgehärtet", "Maßgebend ist die Zeichnung", "EINZELHEIT", "AUSSCHNITT", "2768-1:1989 – m"):
            assert alt not in text, alt   # Schreibweise bis 28.11.2026
        if drehteil:
            erwartet += ["4 × Ø6 – durch", "TK Ø40", "H7", "k6"]
            if not felder:   # Kurzform auch im Band (Nutzer 28.11.2026)
                erwartet.append("Einsatzhärten, 60 ± 2 HRC, CHD 0,8 +0,4")
        else:
            # Stiftangabe dreizeilig ohne Strich am Zeilenende (Nachbesserung D), Ⓔ als Hüllsymbol (unten)
            erwartet += ["2 × Ø8 H7", "15 tief", "Fase 0,5 × 45°", "±0,02", "4 × 30,00 (= 120)", "SCHNITT C-C", "Kernloch 12 tief",
                         "DETAIL Z"]
            # Anmerkungen als ganze Zeilen (sonst erfüllt „±0,02“ schon „0,02“): Rauheit, ▱-Rahmen, //-Rahmen mit Bezug
            zeilen = {" ".join(z.split()) for z in roh.splitlines()}
            fehlt = [z for z in ("Ra 1,6", "0,02", "0,05 A", "2 ×") if z not in zeilen]
            assert not fehlt, (fehlt, roh)
            assert "Ra 0,8" not in zeilen, "Rauheit an der Stiftbohrung (Nutzer 28.11.2026: keine eigene)"
        fehlt = [zeile for zeile in erwartet if zeile not in text]
        assert not fehlt, (fehlt, roh)
        assert "– 15 tief" not in text, "Stiftangabe mit Strich am Zeilenende (vor Nachbesserung D)"
        huelle = _huellsymbole(z["pdf"])
        if drehteil:
            assert any(re.search(r"\bH7 E$", h) for h in huelle) and any(re.search(r"\bk6 E$", h) for h in huelle), huelle
        else:
            assert any(re.search(r"2 × Ø8 H7 E$", h) for h in huelle), huelle
        if not drehteil:
            # Schnittbuchstaben meiden die Bezugsbuchstaben A, B (Nachbesserung E), Einzelheit ab Z rückwärts (D)
            assert z["schnitt"] and z["schnitt"].startswith("Schnitt"), z["schnitt"]
            assert "einzelheit" in [a["rolle"] for a in z["ansichten"]], z["ansichten"]
        _pruefe_blatt(z)
        zahl = _pruefe_wiedergeoeffnet(spec_pfad, bau["lauf"], z, teil)
        assert zahl["toleranz"] >= min_tol and zahl["zusatz"] >= min_zusatz and zahl["huelle"] >= min_huelle, zahl
        assert _sha(teil) == sha
        assert _offen() == offen, "nach dem Zeichnen sind andere Dokumente offen als vorher"
    finally:
        shutil.rmtree(lade_rechner().arbeitsordner / auftrag.name, ignore_errors=True)


def test_einzelheit_beschriftung_folgt_dem_massstab_nach_dem_layout(capsys, tmp_path, monkeypatch):
    """Nutzer 28.11.2026: vergrößert „DETAIL Z“, im Blattmaßstab „AUSSCHNITT Z“. Die Referenzen vergrößern immer;
    damit der zweite Zweig live belegt ist, liefert `einzelheit_wort` hier „AUSSCHNITT“: die Beschriftung muss dem
    Wort folgen, das `swki zeichnen` erst nach dem Layout setzt (angelegt wird die Einzelheit mit „DETAIL“)."""
    from swki.zeichnung import zeichnen as zmod
    _krampe_noetig()
    monkeypatch.setattr(zmod, "einzelheit_wort", lambda blatt, ansicht: "AUSSCHNITT")
    auftrag = tmp_path / "SWKI-LIVE-ZEICHNEN-AUSSCHNITT"
    auftrag.mkdir()
    spec_pfad = auftrag / "spannplatte_z.yaml"
    shutil.copy2(REFERENZ / "zeichnung" / "spannplatte_z.yaml", spec_pfad)
    offen = _offen()
    try:
        bau, _, _, z = _bauen_und_zeichnen(capsys, spec_pfad, "Z1-AUSSCHNITT-SONDE")
        assert "einzelheit" in [a["rolle"] for a in z["ansichten"]], z["ansichten"]
        text = " ".join(_pdf_text(z["pdf"]).split())
        assert "AUSSCHNITT Z" in text and "DETAIL Z" not in text and "EINZELHEIT" not in text, text
        # Negativfall der Zeichnungsprüfung (sie rechnet das Wort selbst, ohne den Monkeypatch): Einzelheit 1:1 auf
        # Blatt 1:2 heißt „DETAIL Z“ → Z-ANS-3
        code, b = _lauf(capsys, "zeichnung", "pruefen", str(spec_pfad), "--lauf", str(bau["lauf"]))
        assert code == 0, b
        ans = [m for m in b["maengel"] if m["regel"] == "Z-ANS-3"]
        assert len(ans) == 1 and "„DETAIL Z“ fehlt im PDF" in ans[0]["text"], b["maengel"]
        assert _offen() == offen
    finally:
        shutil.rmtree(lade_rechner().arbeitsordner / auftrag.name, ignore_errors=True)


# Lochbild (Nutzer 29.11.2026): Bohrungsbezug mit Toleranz und Zeichnungshinweis. Erlaubt nur das Protokoll der
# Ansichtswahl, den fehlenden Prüfer, im Krampe-Satz A3 statt A4 und (live 29.11.2026, beide Läufe) die Bohrungsangabe
# der M3 nahe der Maßzahl 10,50 (Z-LES-1, Hinweis; Lage der Angabe offen).
REST_LOCHBILD = {"LAUF_NICHT_BESTANDEN", "FORMAT_ERSATZ", "EINZELHEIT", "EINZELHEIT_NICHT_FUER", "ANSICHT_DICHT",
                 "ANGABE_ZU_NAH"}


@pytest.mark.parametrize("rueckfall", [False, True], ids=["krampe", "sw_rueckfall"])
def test_zeichnen_lochbild(capsys, tmp_path, request, rueckfall):
    """Lochbild-Maße (Bohrungsbezug) mit Toleranz als Zeichnungsmaß zwischen den Bohrungsachsen: 15 ±0,02, 21 und
    10,5 und 44,14 ±0,1, Randmaße und 8,82 ohne Toleranz; „Innenkanten R ≤ 1“ als Notiz über dem Krampe-Schriftfeld
    (passt nicht in die Bemerkung) bzw. als Zeile im Band (Rückfall). Ablage `Z1-LOCHBILD` bzw. `Z1-LOCHBILD-SW`."""
    if rueckfall:
        request.getfixturevalue("sw_rueckfall")
    else:
        _krampe_noetig()
    auftrag = tmp_path / "SWKI-LIVE-ZEICHNEN-lochbild_z"
    auftrag.mkdir()
    spec_pfad = auftrag / "lochbild_z.yaml"
    shutil.copy2(REFERENZ / "zeichnung" / "lochbild_z.yaml", spec_pfad)
    offen = _offen()
    try:
        bau, teil, sha, z = _bauen_und_zeichnen(capsys, spec_pfad, "Z1-LOCHBILD-SW" if rueckfall else "Z1-LOCHBILD")
        fremd = [m for m in z["meldungen"] if meldungscode(m) not in REST_LOCHBILD]
        assert not fremd, fremd
        assert z["masse"]["gesetzt"] == z["masse"]["plan"], z["masse"]
        protokoll = json.loads(lauf_datei(spec_pfad, bau["lauf"], "protokoll").read_text(encoding="utf-8"))
        plan = {m.name: m for m in massplan(freigegebene_spec(spec_pfad), protokoll) if m.quelle == "modell"}
        tol = {m.name: (round(m.wert, 2), m.treiber) for m in plan.values() if m.toleranz}
        assert sorted(tol.values()) == [(10.5, "T3"), (15.0, "SA"), (21.0, "T3"), (44.14, "A2")], tol
        assert set(tol) <= set(z["zeichnungsmasse"]), (tol, z["zeichnungsmasse"])   # als Zeichnungsmaß dauerhaft
        roh = _pdf_text(z["pdf"])
        zeilen = [" ".join(x.split()) for x in roh.splitlines()]
        text = " ".join(roh.split())
        assert "Innenkanten R ≤ 1" in text, roh
        assert sum("±0,1" in x for x in zeilen) >= 3 and any("±0,02" in x for x in zeilen), zeilen
        if not rueckfall:   # Notiz über dem Schriftfeld, links vom Logo; die Bemerkung bleibt kurz
            _pruefe_felder(z, freigegebene_spec(spec_pfad))
        _pruefe_blatt(z)
        zahl = _pruefe_wiedergeoeffnet(spec_pfad, bau["lauf"], z, teil)
        assert zahl["toleranz"] >= 4, zahl
        assert _sha(teil) == sha
        assert _offen() == offen
        code, b = _lauf(capsys, "zeichnung", "pruefen", str(spec_pfad), "--lauf", str(bau["lauf"]))
        assert code == 0, b
        p = {x["id"]: x for x in b["pruefungen"]}
        assert p["sammelangaben"]["ok"] is True and "Z-SAM-8" in p["sammelangaben"]["regeln"], b["maengel"]
        assert p["toleranzen"]["ok"] is True, b["maengel"]
    finally:
        shutil.rmtree(lade_rechner().arbeitsordner / auftrag.name, ignore_errors=True)


# Ursprung außerhalb (Plan 2026-12-04, Aufgabe A): Teil in Maschinenkoordinaten nach dem Kamerahalter Rev2. Erlaubt nur
# das Protokoll der Ansichtswahl, der fehlende Prüfer und im Krampe-Satz A3 statt A4.
REST_URSPRUNG = {"LAUF_NICHT_BESTANDEN", "FORMAT_ERSATZ", "EINZELHEIT", "EINZELHEIT_NICHT_FUER", "ANSICHT_DICHT",
                 "MASS_ENTFAELLT",   # Höhe 50 einmal, Langlochtiefe (Review 04.12.: nie still)
                 "GESAMTMASS_HILFSMASS",   # Tiefe z 42 nur als Kette der Schenkel (Zeichnungsprüfer lauf-6, 05.12.)
                 "WERKSTOFF_BIBLIOTHEKSNAME"}   # „6061-T6 (SS)“ ohne `werkstoff`: Rückfall auf `material` (Plan 04.12. Punkt 7)
# Bekannt offen (live 04.12.2026): die Hilfslinie des Bogenabstands kreuzt den Kennbuchstaben „A“ der Schnittlinie.
# Seit der Nachbesserung A erledigt und hier nicht mehr erlaubt: Lage zur Langlochmitte ohne Kante (Mittellinie des
# Langlochs, „12 ±0,1“ dauerhaft an der Bogenmitte), Tiefenmaße im Frässchnitt (umgehängt an die Schnittkanten),
# „SCHNITT A-A“ gekreuzt (Seitenwechsel).
BEKANNT_URSPRUNG = ("LESBARKEIT: linie_durch_text „A“",)
# Dieselbe Hilfslinie ist seit Z-LES-2 scharf (Task 12, 06.12.2026) ein Mangel der Prüfung: kennt der Test ebenso.
BEKANNT_URSPRUNG_MAENGEL: set[tuple[str, str]] = {("Z-LES-2", "linie_durch_text")}


def test_zeichnen_ursprung_aussen(capsys, tmp_path):
    """Punkte 1–5: keine Lage zum Ursprung und keine Ursprungs-Mittellinie; Lage von Schenkel B als neues Maß 5 ab der
    Anlagekante; Höhe 50 einmal, keine Langlochtiefe; „Kernloch 10 tief“ an der M4; die Angabe der M3 (Senkung auf −x)
    in der Ansicht von −x; Blatt 1:1. Danach `swki zeichnung pruefen`: Gewinde, Vollständigkeit und Ansichten ohne
    Mangel. Ablage `Z1-URSPRUNG`."""
    _krampe_noetig()
    auftrag = tmp_path / "SWKI-LIVE-ZEICHNEN-ursprung_z"
    auftrag.mkdir()
    spec_pfad = auftrag / "ursprung_z.yaml"
    shutil.copy2(REFERENZ / "zeichnung" / "ursprung_z.yaml", spec_pfad)
    offen = _offen()
    try:
        bau, teil, sha, z = _bauen_und_zeichnen(capsys, spec_pfad, "Z1-URSPRUNG")
        fremd = [m for m in z["meldungen"] if meldungscode(m) not in REST_URSPRUNG and not m.startswith(BEKANNT_URSPRUNG)]
        assert not fremd, fremd
        assert z["massstab"] == "1:1", z["massstab"]
        assert z["masse"]["gesetzt"] == z["masse"]["plan"], (z["masse"], z["meldungen"])
        assert z["angaben"]["gesetzt"] == z["angaben"]["plan"] == 2, z["angaben"]
        assert "seite_rechts" in [a["rolle"] for a in z["ansichten"]], z["ansichten"]
        protokoll = json.loads(lauf_datei(spec_pfad, bau["lauf"], "protokoll").read_text(encoding="utf-8"))
        plan = massplan(freigegebene_spec(spec_pfad), protokoll)
        assert not [m for m in plan if m.bezug == "ursprung"], plan
        neu = [m for m in plan if m.quelle == "neu" and not m.hilfsmass]
        assert [(m.merkmal, m.wert) for m in neu] == [("f3", 5.0)], neu
        # Gesamtmaß der Tiefe (Zeichnungsprüfer lauf-6 Kamerahalter, 05.12.2026): als Hilfsmaß in Klammern
        assert [(m.id, m.wert) for m in plan if m.hilfsmass] == [("gesamt:z", 42.0)], plan
        werte = [m.wert for m in plan if m.quelle == "modell"]
        assert werte.count(50) == 1 and 12.0 in werte, werte       # Höhe einmal; 12 = Langloch ab Anlagekante (KA)
        text = " ".join(_pdf_text(z["pdf"]).split())
        # „42,00“ ohne Klammern: SolidWorks zeichnet die Klammern eines Hilfsmaßes als Bögen, nicht als Textzeichen (im
        # PDF-Text stehen dort Leerzeichen; Lauf A/B 06.12.2026, Blatt angesehen). Die Klammer prüft der Rückleser unten.
        for zeile in ("Kernloch 10 tief", "Senkung Ø6,5 × 3,4 tief", "12,00", "5,00", "42,00"):
            assert zeile in text, (zeile, text)
        for weg in ("200,00", "188,00", "150,00", "120,00", "160,00"):   # Maschinenkoordinaten
            assert weg not in text, weg
        _pruefe_blatt(z)
        assert {"D3@f4_skizze", "D1@f1", "D1@f2"} <= set(z["zeichnungsmasse"]), z["zeichnungsmasse"]
        _pruefe_wiedergeoeffnet(spec_pfad, bau["lauf"], z, teil)                # „12 ±0,1“ bleibt (KA)
        assert _sha(teil) == sha
        assert _offen() == offen
        code, b = _lauf(capsys, "zeichnung", "pruefen", str(spec_pfad), "--lauf", str(bau["lauf"]))
        assert code == 0, b
        p = {x["id"]: x for x in b["pruefungen"]}
        assert p["gewinde"]["ok"] is True and p["ueberbestimmt"]["ok"] is True, b["maengel"]
        # Hilfsmaß 42 in Klammern, zurückgelesen (`IDisplayDimension.ShowParenthesis`), genau eines
        klammern = [(m["wert"], m["richtung"]) for m in b["ist"]["masse"] if m["klammer"]]
        assert len(klammern) == 1 and abs(klammern[0][0] - 42.0) < 1e-6, klammern
        fremd = [m for m in b["maengel"] if m["regel"] not in ("Z-LES-1",)
                 and (m["regel"], m["merkmal"]) not in BEKANNT_URSPRUNG_MAENGEL]
        assert not fremd, fremd
    finally:
        shutil.rmtree(lade_rechner().arbeitsordner / auftrag.name, ignore_errors=True)
