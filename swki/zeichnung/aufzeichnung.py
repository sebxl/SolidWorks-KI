"""Aufzeichnung der Platzierung (Spec 2026-12-05 §5.5, Regressionsblätter): `zeichnen.py` leitet die Aufrufe der reinen
Platzierungsfunktionen (`seiten.vorwahl`, `seiten.stummel`, `seiten.schraffur_seiten`, `seiten.beschriftung_lage`,
`angaben.hinweis_lagen_bewertet`, `reihen.reihen`, `reihen.radius_zahl_frei`) durch `ruf`. Ohne aktive Aufzeichnung ruft
`ruf` nur die Funktion. Mit Aufzeichnung hängt es je Aufruf Name, Runde, Argumente, Rohdaten und Ergebnis als JSON an;
der Nachlauf (`werkzeuge.zeichnung_nachlauf`) rechnet sie ohne SolidWorks mit dem aktuellen Code nach.

`roh`: Baut `zeichnen.py` ein Argument rein (ohne COM) unmittelbar vor dem Aufruf, stehen die Eingaben dieses Schritts
in `roh`; der Nachlauf baut das Argument mit dem Helfer aus `zeichnen.py` neu (e230dd3 änderte `_stummel_fremd`, nicht
`seiten.stummel`).

Die Aufzeichnung ändert nie das Verhalten und bricht nie einen Zeichenlauf ab: Fehler beim Kodieren werden als Eintrag
mit `fehler` festgehalten (der Nachlauf meldet das Blatt dann als nicht nachrechenbar), das Ergebnis geht unverändert
zurück; Fehler der Funktion selbst gehen unverändert durch.

Kodierung (JSON): Tupel `{"$t": [...]}`, Wörterbücher `{"$m": [[Schlüssel, Wert], ...]}` (Schlüssel sind int oder
Tupel), `LinMass` `{"$LinMass": {...}}`. Strecken ((x0, y0), (x1, y1), Zahlen int/float) stehen einmal in der
Streckentabelle des Blatts; eine Liste mit Strecken wird zu `{"$s": [[Anfang, Anzahl] | {"e": <eingebettet>}, ...]}`
(Läufe von Indizes, andere Elemente eingebettet): Hindernislisten setzt `zeichnen.py` je Aufruf neu zusammen, die
Strecken bleiben dieselben. Von einer Ergebnisliste (die ~80 Lagen eines
Hinweises, beste zuerst) stehen die ersten `ERGEBNIS_MAX` und die Anzahl (`ergebnis_anzahl`) in der Aufzeichnung.
"""
from __future__ import annotations

import dataclasses
import json
import os
import shutil
import sys
from collections.abc import Callable
from numbers import Real
from pathlib import Path

from swki.zeichnung.reihen import LinMass

SCHEMA = 1
DATENKLASSEN = {"LinMass": LinMass}
STRECKEN_AB = 2          # Listen mit so vielen Strecken gehen (Element für Element) in die Streckentabelle
# Aufrufe, deren Argumente und Ergebnis COM-Objekte tragen (Annotation je Maß): aufgezeichnet werden nur `roh` und das
# Ergebnis über die Abbildung hier (ohne COM); der Nachlauf baut die Argumente aus `roh` (`gewechselte_masse`)
NUR_ROH: dict[str, Callable] = {"gewechselte_masse": lambda erg: [(m, versatz) for _, m, versatz in erg]}
SAMMELN = "SWKI_PLATZIERUNG_SAMMELN"   # Umgebungsvariable: Sammelordner der Referenzblätter (nur Messläufe)
ERGEBNIS_MAX = 10       # von einer Ergebnisliste (Lagen eines Hinweises, beste zuerst) die ersten so vielen und die Anzahl


def _ist_strecke(x) -> bool:
    return (type(x) is tuple and len(x) == 2
            and all(type(p) is tuple and len(p) == 2 and all(type(c) in (int, float) for c in p) for p in x))


def _mit_tabelle(liste: list, tabelle: dict) -> dict:
    aus: list = []
    for x in liste:
        if _ist_strecke(x):
            i = tabelle.setdefault(x, len(tabelle))
            if aus and isinstance(aus[-1], list) and aus[-1][0] + aus[-1][1] == i:
                aus[-1][1] += 1
            else:
                aus.append([i, 1])
        else:
            aus.append({"e": kodiere(x, tabelle)})
    return {"$s": aus}


def kodiere(obj, tabelle: dict | None = None):
    """JSON-fähige Form von `obj` mit Typmarken (Modul-Doku). `tabelle`: Streckentabelle (Strecke → Index), ohne sie
    bleiben Strecken eingebettet. Unbekannte Typen (COM-Objekte) → TypeError."""
    if obj is None or isinstance(obj, (bool, str)):
        return obj
    if isinstance(obj, Real):
        return float(obj) if not isinstance(obj, int) else int(obj)
    if isinstance(obj, tuple):
        return {"$t": [kodiere(x, tabelle) for x in obj]}
    if isinstance(obj, list):
        if tabelle is not None and sum(map(_ist_strecke, obj)) >= STRECKEN_AB:
            return _mit_tabelle(obj, tabelle)
        return [kodiere(x, tabelle) for x in obj]
    if isinstance(obj, dict):
        return {"$m": [[kodiere(k, tabelle), kodiere(v, tabelle)] for k, v in obj.items()]}
    for name, klasse in DATENKLASSEN.items():
        if type(obj) is klasse:
            return {f"${name}": {f.name: kodiere(getattr(obj, f.name), tabelle) for f in dataclasses.fields(obj)}}
    raise TypeError(f"nicht aufzeichenbar: {type(obj).__name__}")


def _als_tupel(x):
    return tuple(_als_tupel(c) for c in x) if isinstance(x, list) else x


def dekodiere(obj, strecken: list | None = None):
    """Umkehrung von `kodiere`; `strecken`: Streckentabelle des Blatts (Liste [[x0, y0], [x1, y1]] je Index)."""
    if isinstance(obj, list):
        return [dekodiere(x, strecken) for x in obj]
    if not isinstance(obj, dict):
        return obj
    if "$t" in obj:
        return tuple(dekodiere(x, strecken) for x in obj["$t"])
    if "$m" in obj:
        return {dekodiere(k, strecken): dekodiere(v, strecken) for k, v in obj["$m"]}
    if "$s" in obj:
        if strecken is None:
            raise ValueError("Streckenliste ohne Streckentabelle")
        return [x for teil in obj["$s"] for x in ([dekodiere(teil["e"], strecken)] if isinstance(teil, dict) else
                                                  (_als_tupel(strecken[i]) for i in range(teil[0], teil[0] + teil[1])))]
    for name, klasse in DATENKLASSEN.items():
        if f"${name}" in obj:
            return klasse(**{k: dekodiere(v, strecken) for k, v in obj[f"${name}"].items()})
    return {k: dekodiere(v, strecken) for k, v in obj.items()}   # kw und roh: Namen als Schlüssel


def tabelle_liste(tabelle: dict) -> list:
    """Streckentabelle (Strecke → Index) als Liste in Indexfolge, JSON-fähig ([[x0, y0], [x1, y1]] je Strecke)."""
    aus: list = [None] * len(tabelle)
    for s, i in tabelle.items():
        aus[i] = [list(s[0]), list(s[1])]
    return aus


def _grund(e: Exception) -> str:
    return type(e).__name__ + " – " + str(e)


class Aufzeichnung:
    """Aufrufe eines Zeichenlaufs (`aufrufe`), Runde (`runde`, `neue_runde` je Reihenanlage) und Streckentabelle."""

    def __init__(self):
        self.aufrufe: list[dict] = []
        self.runde = 0
        self.tabelle: dict = {}

    def ruf(self, name: str, fn: Callable, *args, roh: dict | None = None, **kw):
        """`fn(*args, **kw)` unverändert; Eingaben werden vor dem Aufruf kodiert (spätere Änderungen der Listen ändern
        die Aufzeichnung nicht), das Ergebnis danach."""
        try:
            if name in NUR_ROH and roh is None:
                raise ValueError(f"{name} nur mit roh aufzeichenbar")
            eintrag = {"name": name, "runde": self.runde,
                       "args": None if name in NUR_ROH else kodiere(list(args), self.tabelle),
                       "kw": {k: kodiere(v, self.tabelle) for k, v in kw.items()},
                       "roh": None if roh is None else {k: kodiere(v, self.tabelle) for k, v in roh.items()}}
        except Exception as e:  # noqa: BLE001 – die Aufzeichnung bricht nie einen Zeichenlauf ab
            eintrag = {"name": name, "runde": self.runde, "fehler": _grund(e)}
        ergebnis = fn(*args, **kw)
        try:
            if "fehler" not in eintrag and name in NUR_ROH:
                eintrag["ergebnis"] = kodiere(NUR_ROH[name](ergebnis), self.tabelle)
            elif "fehler" not in eintrag and isinstance(ergebnis, list) and len(ergebnis) > ERGEBNIS_MAX:
                eintrag["ergebnis"] = kodiere(ergebnis[:ERGEBNIS_MAX], self.tabelle)
                eintrag["ergebnis_anzahl"] = len(ergebnis)
            elif "fehler" not in eintrag:
                eintrag["ergebnis"] = kodiere(ergebnis, self.tabelle)
        except Exception as e:  # noqa: BLE001
            eintrag = {"name": name, "runde": self.runde, "fehler": _grund(e)}
        self.aufrufe.append(eintrag)
        return ergebnis

    def als_dict(self, blatt: dict) -> dict:
        return {"schema": SCHEMA, "blatt": blatt, "strecken": tabelle_liste(self.tabelle), "aufrufe": self.aufrufe}


aktiv: Aufzeichnung | None = None


def starte() -> Aufzeichnung:
    global aktiv
    aktiv = Aufzeichnung()
    return aktiv


def beende() -> Aufzeichnung | None:
    global aktiv
    a, aktiv = aktiv, None
    return a


def ruf(name: str, fn: Callable, *args, roh: dict | None = None, **kw):
    """Ohne aktive Aufzeichnung nur `fn(*args, **kw)`, sonst `Aufzeichnung.ruf`."""
    a = aktiv
    if a is None:
        return fn(*args, **kw)
    return a.ruf(name, fn, *args, roh=roh, **kw)


def neue_runde() -> None:
    """Eine Runde = eine Reihenanlage in `zeichnen._lesbar_anlegen` (Runde 0: Vorwahl, Schnitt, Bohrungsangaben)."""
    if aktiv is not None:
        aktiv.runde += 1


def loesche(pfad: Path) -> bool:
    """Alte Aufzeichnung entfernen; scheitert das (Datei gesperrt), bleibt sie (False) – nie ein Abbruch des
    Zeichenlaufs. Das spätere `ablegen` überschreibt sie oder meldet, dass es nicht ging."""
    try:
        pfad.unlink(missing_ok=True)
        return True
    except OSError:
        return False


def datei(uebergabe: Path) -> Path:
    """Neben der Übergabe (`zeichnen.uebergabe_datei`): `platzierung.json` bzw. `<teil>.platzierung.json`."""
    return uebergabe.with_name(uebergabe.name.removesuffix("zeichnung.json") + "platzierung.json")


def schreibe(pfad: Path, aufzeichnung: Aufzeichnung | None, blatt: dict) -> Path | None:
    """Atomar wie `zeichnen.schreibe_uebergabe` (kompakt, ohne Einrückung); scheitert das Schreiben, bleibt es ohne
    Datei (None) – nie ein Abbruch des Zeichenlaufs."""
    if aufzeichnung is None:
        return None
    try:
        tmp = pfad.with_name(pfad.name + ".tmp")
        tmp.write_text(json.dumps(aufzeichnung.als_dict(blatt), ensure_ascii=False, separators=(",", ":")),
                       encoding="utf-8")
        tmp.replace(pfad)
        return pfad
    except Exception:  # noqa: BLE001
        return None


def ablegen(pfad: Path, aufzeichnung: Aufzeichnung | None, meldungen: list[str], blatt: dict) -> Path | None:
    """`schreibe`; scheitert es, steht PLATZIERUNG_NICHT_GESCHRIEBEN in `meldungen` (nur Bericht: betrifft den Nachlauf,
    nicht die Zeichnung). Liefert den Pfad oder None (Feld `platzierung` im Ergebnis von `zeichnen`)."""
    ziel = schreibe(pfad, aufzeichnung, blatt)
    if ziel is None:
        meldungen.append(f"PLATZIERUNG_NICHT_GESCHRIEBEN: {pfad.name} – Regressionsblatt fehlt (Nachlauf), "
                         "Zeichnung nicht betroffen")
    return ziel


def sammle(dateien: list[Path], schluessel: str) -> Path | None:
    """Referenzblätter für `werkzeuge.zeichnung_nachlauf` (Plan Task 10): Ist `SWKI_PLATZIERUNG_SAMMELN` gesetzt, werden
    die vorhandenen `dateien` nach `<ordner>/<schluessel>/` kopiert (die Live-Tests löschen ihren Auftragsordner);
    fehlende Dateien entfallen. Liefert den Zielordner, ohne Schalter oder bei einem Fehler None – ein Fehler (eine Zeile
    auf stderr) bricht nie den Lauf ab. Nur für Messläufe, nie im Normalbetrieb."""
    ordner = os.environ.get(SAMMELN)
    if not ordner:
        return None
    try:
        ziel = Path(ordner) / schluessel
        ziel.mkdir(parents=True, exist_ok=True)
        for d in dateien:
            if d.exists():
                shutil.copy2(d, ziel / d.name)
        return ziel
    except Exception as e:  # noqa: BLE001 – das Sammeln bricht nie einen Lauf ab
        print(f"Blatt {schluessel} nicht gesammelt ({SAMMELN}) – {_grund(e)}", file=sys.stderr)
        return None
