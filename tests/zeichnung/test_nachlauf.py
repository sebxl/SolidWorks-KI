"""Regressionsblätter (Spec 2026-12-05 §5.5): Aufzeichnung der Platzierung an den Aufrufstellen der reinen Funktionen
in `zeichnen.py` und Nachlauf ohne SolidWorks mit eigenem geometrischem Score gegen die Baseline."""

import json
from pathlib import Path

import pytest

from swki.zeichnung import aufzeichnung as aufz
from swki.zeichnung import zeichnen as z
from swki.zeichnung.aufzeichnung import Aufzeichnung, dekodiere, kodiere
from swki.zeichnung.reihen import LinMass
from werkzeuge import zeichnung_nachlauf as nl
from werkzeuge.zeichnung_nachlauf import nachrechnen

BLAETTER = Path(__file__).parent / "daten" / "blaetter"
MINI = BLAETTER / "mini.platzierung.json"
BASELINE = json.loads((BLAETTER / "baseline.json").read_text("utf-8")) if (BLAETTER / "baseline.json").exists() else {}


@pytest.fixture(autouse=True)
def _keine_aufzeichnung_danach():
    yield
    aufz.beende()


def test_ruf_aendert_nichts():
    a = Aufzeichnung()
    assert a.ruf("f", lambda x: x + 1, 1) == 2 and a.aufrufe[0]["ergebnis"] == 2


def test_kodieren_rundreise_linmass():
    m = LinMass(3, "v", 79.5, 77.5, 0.0, 11.6, (192.0, 167.0))
    assert dekodiere(json.loads(json.dumps(kodiere([m, (1.0, 2.0)])))) == [m, (1.0, 2.0)]


def test_kodieren_rundreise_schluessel_und_strecken():
    """Ergebnisse sind nach `schluessel` (int) geordnet, `vorlauf`/`gegenseiten` nach (Richtung, Seite); Strecken gehen
    in die Streckentabelle der Aufzeichnung (je Strecke einmal, Listen als Läufe von Indizes)."""
    tabelle: dict = {}
    kanten = [((float(i), 0.0), (float(i), 5.0)) for i in range(20)]
    wert = [{0: (1.5, -2.0), ("h", "+"): 40.0}, kanten, kanten[5:] + kanten[:3], None, True, "x"]
    kodiert = json.loads(json.dumps(kodiere(wert, tabelle)))
    assert len(tabelle) == 20
    assert dekodiere(kodiert, [list(s) for s in aufz.tabelle_liste(tabelle)]) == wert


def test_gemischte_liste_strecken_in_der_tabelle_rest_eingebettet():
    """Ein Element, das keine Strecke aus Tupeln ist (Liste statt Tupel, Rechteck), bettet nicht die ganze Liste ein."""
    tabelle: dict = {}
    kanten = [((float(i), 0.0), (float(i), 5.0)) for i in range(5)]
    gemischt = kanten[:3] + [[(0.0, 0.0), (1.0, 1.0)], (0.0, 0.0, 2.0, 2.0)] + kanten[3:]
    kodiert = json.loads(json.dumps(kodiere(gemischt, tabelle)))
    assert len(tabelle) == 5 and kodiert["$s"][0] == [0, 3] and kodiert["$s"][-1] == [3, 2]
    assert dekodiere(kodiert, aufz.tabelle_liste(tabelle)) == gemischt


def test_ruf_ohne_aufzeichnung_nur_die_funktion():
    assert aufz.aktiv is None
    assert aufz.ruf("f", lambda x, y=0: x + y, 1, y=2) == 3


def test_ruf_mit_aufzeichnung_haengt_an_und_kodiert_sofort():
    a = aufz.starte()
    liste = [1.0]
    assert aufz.ruf("f", lambda x: sum(x), liste, roh={"masse": [2.0]}) == 1.0
    liste.append(5.0)                                    # spätere Änderung ändert die Aufzeichnung nicht
    assert aufz.beende() is a and aufz.aktiv is None
    e = a.aufrufe[0]
    assert e["name"] == "f" and e["runde"] == 0 and e["ergebnis"] == 1.0
    assert dekodiere(e["args"]) == [[1.0]] and dekodiere(e["roh"]) == {"masse": [2.0]}


def test_kodierfehler_als_fehler_eintrag_ergebnis_unveraendert():
    """Die Aufzeichnung ändert nie das Verhalten und bricht nie einen Zeichenlauf ab."""
    a = aufz.starte()
    fremd = object()                                     # z. B. ein COM-Objekt
    assert aufz.ruf("f", lambda x: 7, fremd) == 7
    assert a.aufrufe[0]["fehler"] and "ergebnis" not in a.aufrufe[0]


def test_fehler_der_funktion_geht_unveraendert_durch():
    aufz.starte()
    with pytest.raises(ZeroDivisionError):
        aufz.ruf("f", lambda: 1 / 0)


def test_runden_zaehlen():
    a = aufz.starte()
    aufz.ruf("f", abs, -1)
    aufz.neue_runde()
    aufz.ruf("f", abs, -2)
    assert [e["runde"] for e in a.aufrufe] == [0, 1]


def test_schreiben_atomar_und_ohne_abbruch(tmp_path):
    a = aufz.starte()
    aufz.ruf("f", abs, -1)
    aufz.beende()
    ziel = aufz.datei(tmp_path / "zeichnung.json")
    assert ziel.name == "platzierung.json"
    assert aufz.datei(tmp_path / "teil.zeichnung.json").name == "teil.platzierung.json"
    assert aufz.schreibe(ziel, a, {"name": "x"}) == ziel
    daten = json.loads(ziel.read_text("utf-8"))
    assert daten["schema"] == aufz.SCHEMA == 1 and daten["blatt"] == {"name": "x"} and len(daten["aufrufe"]) == 1
    assert aufz.schreibe(tmp_path / "fehlt" / "platzierung.json", a, {"name": "x"}) is None   # kein Abbruch
    assert aufz.schreibe(ziel, None, {"name": "x"}) is None
    gesperrt = tmp_path / "gesperrt.platzierung.json"
    gesperrt.mkdir()                                     # unlink scheitert (wie eine gesperrte Datei): kein Abbruch
    assert aufz.loesche(gesperrt) is False and aufz.loesche(ziel) is True
    assert gesperrt.exists() and not ziel.exists()


def test_ablegen_meldet_wenn_nicht_geschrieben(tmp_path):
    """Review I3: Scheitert das Schreiben, steht PLATZIERUNG_NICHT_GESCHRIEBEN in den Meldungen (Übergabe, Ergebnis von
    `zeichnen`) und `zeichnen` liefert `platzierung: None` statt des Pfads."""
    from swki.zeichnung.pruefen import NUR_BERICHT

    a = aufz.starte()
    aufz.beende()
    meldungen: list[str] = []
    ziel = tmp_path / "platzierung.json"
    assert aufz.ablegen(ziel, a, meldungen, {"name": "x"}) == ziel and meldungen == []
    gesperrt = tmp_path / "gesperrt.platzierung.json"
    gesperrt.mkdir()                                     # replace auf ein Verzeichnis scheitert
    assert aufz.ablegen(gesperrt, a, meldungen, {"name": "x"}) is None
    assert len(meldungen) == 1 and meldungen[0].startswith("PLATZIERUNG_NICHT_GESCHRIEBEN: gesperrt.platzierung.json")
    assert "PLATZIERUNG_NICHT_GESCHRIEBEN" in NUR_BERICHT


def test_zeichnen_gibt_platzierung_zurueck():
    """Review I3: Das Ergebnis von `zeichnen` nennt den Pfad der Aufzeichnung bzw. None (Quelltext, der Erfolgsweg
    braucht SolidWorks)."""
    import inspect

    quelle = inspect.getsource(z.zeichnen)
    assert "platzierung_pfad = aufz.ablegen(aufz.datei(uebergabe_ziel), platzierung, meldungen" in quelle
    assert quelle.index("aufz.ablegen(") < quelle.index("schreibe_uebergabe(")   # Meldung kommt in die Übergabe
    assert '"platzierung": platzierung_pfad and str(platzierung_pfad)' in quelle


def test_groesse_bei_vielen_strecken_und_hinweisen():
    """Spec §5.5: Ziel < 500 KB je Blatt. Gleiche Kanten in vielen Aufrufen (Hindernislisten werden je Aufruf neu
    zusammengesetzt) stehen einmal in der Streckentabelle."""
    a = aufz.starte()
    kanten = [((float(i), 0.5 * i), (float(i) + 3.123456789, 0.5 * i + 1.987654321)) for i in range(1500)]
    for runde in range(5):
        aufz.neue_runde()
        gelegt = []
        for hinweis in range(4):
            for kreis in range(4):
                for form in range(2):
                    aufz.ruf("hinweis_lagen_bewertet", lambda *a, **k: [((0, 0, False, i), (1.0 * i, 2.0 * i))
                                                                         for i in range(80)],
                             ((10.0 * kreis, 5.0), 3.0), (0.0, 0.0, 100.0, 100.0), kanten + gelegt, (40.0, 9.0),
                             kanten[:50] + gelegt, linien=kanten[:50], zeilen=2)
            gelegt += [((hinweis + 0.1, 1.0), (hinweis + 0.2, 2.0))] * 4
    aufz.beende()
    groesse = len(json.dumps(a.als_dict({"name": "gross"}), separators=(",", ":")))
    assert groesse < 500_000, groesse


# --- Nachlauf ---------------------------------------------------------------------------------------------------------

def test_nachlauf_mini_blatt_gleich():
    assert nachrechnen(json.loads(MINI.read_text("utf-8")))["abweichend"] == []


def test_mini_blatt_hat_alle_aufrufnamen():
    namen = {e["name"] for e in json.loads(MINI.read_text("utf-8"))["aufrufe"]}
    assert namen == set(nl.NACHBAU)


def test_nachlauf_alte_schema_meldet():
    assert nachrechnen({"schema": 0, "aufrufe": []})["fehler"]


def test_nachlauf_unbekannter_aufruf_meldet():
    assert nachrechnen({"schema": 1, "blatt": {}, "aufrufe": [{"name": "gibtsnicht"}]})["fehler"]


def test_nachlauf_fehler_eintrag_meldet():
    r = nachrechnen({"schema": 1, "blatt": {"name": "x"}, "aufrufe": [{"name": "reihen", "fehler": "TypeError"}]})
    assert r["fehler"] and "TypeError" in r["fehler"]


def test_alle_blaetter_nicht_schlechter_als_baseline():
    blaetter = list(BLAETTER.glob("*.platzierung.json"))
    assert blaetter
    for f in blaetter:
        r = nachrechnen(json.loads(f.read_text("utf-8")))
        name = f.name.removesuffix(".platzierung.json")       # Baseline nach Dateiname (Controller 05.12.)
        assert r["fehler"] is None and r["score"] <= BASELINE[name] + 1e-9, (name, r)


def test_baseline_nach_dateiname_auch_bei_gleichem_blattnamen(tmp_path):
    """Zwei Läufe desselben Teils tragen denselben `blatt["name"]`; die Baseline hält sie getrennt (Dateiname)."""
    for stamm in ("teil_lauf-5", "teil_lauf-6"):
        (tmp_path / f"{stamm}.platzierung.json").write_text(MINI.read_text("utf-8"), encoding="utf-8")
    assert nl.main(["--ordner", str(tmp_path), "--baseline-erneuern"]) == 0
    base = json.loads((tmp_path / "baseline.json").read_text("utf-8"))
    assert set(base) == {"teil_lauf-5", "teil_lauf-6"}
    base["teil_lauf-6"] = -1.0                            # nur dieses Blatt ist schlechter
    (tmp_path / "baseline.json").write_text(json.dumps(base), encoding="utf-8")
    assert nl.main(["--ordner", str(tmp_path), "--blatt", "teil_lauf-5"]) == 0
    assert nl.main(["--ordner", str(tmp_path), "--blatt", "teil_lauf-6"]) == 1
    assert nl.main(["--ordner", str(tmp_path), "--blatt", "mini"]) == 1        # blatt["name"] gilt nicht als Schlüssel


def test_nachlauf_kein_objekt_meldet():
    assert nachrechnen([1, 2])["fehler"]
    assert nachrechnen({"schema": 1, "blatt": "mini", "aufrufe": []})["fehler"]
    assert nachrechnen({"schema": 1, "blatt": {}, "aufrufe": {"a": 1}})["fehler"]
    assert nachrechnen({"schema": 1, "blatt": {}, "aufrufe": ["reihen"]})["fehler"]


def test_score_misst_nicht_mit_der_bewertung_der_funktion(monkeypatch):
    """Spec §5.5 Abnahme (e230dd3 probeweise zurückgenommen): Stummel ohne die Hilfslinien quer auf beiden Seiten und
    Hinweislinie durch den eigenen Text ohne 1,9 → der Nachlauf meldet abweichende Aufrufe und einen schlechteren
    Score."""
    from swki.zeichnung import angaben

    aufz_mini = json.loads(MINI.read_text("utf-8"))
    vorher = nachrechnen(aufz_mini)

    def alt(m, masse):   # vor e230dd3: nur auf der heutigen Seite der Maße quer (hier oben)
        return {"+": [x for n in masse if n.richtung != m.richtung for x in (n.von, n.bis)]}

    monkeypatch.setattr(z, "_stummel_fremd", alt)
    monkeypatch.setattr(angaben, "EIGEN_RAND_MM", 1e6)   # 1,9 greift nie
    nachher = nachrechnen(aufz_mini)
    namen = {aufz_mini["aufrufe"][i]["name"] for i in nachher["abweichend"]}
    assert {"stummel", "hinweis_lagen_bewertet"} <= namen, nachher
    assert nachher["score"] > vorher["score"], (vorher, nachher)


def test_cli_exit_1_bei_schlechterem_score(tmp_path, capsys):
    (tmp_path / "mini.platzierung.json").write_text(MINI.read_text("utf-8"), encoding="utf-8")
    (tmp_path / "baseline.json").write_text(json.dumps({"mini": -1.0}), encoding="utf-8")
    assert nl.main(["--ordner", str(tmp_path)]) == 1
    (tmp_path / "liste.platzierung.json").write_text("[]", encoding="utf-8")
    assert nl.main(["--ordner", str(tmp_path), "--blatt", "liste"]) == 1      # kein AttributeError
    (tmp_path / "liste.platzierung.json").unlink()
    (tmp_path / "baseline.json").write_text(json.dumps({"andere": 3.0}), encoding="utf-8")
    assert nl.main(["--ordner", str(tmp_path)]) == 1          # keine Baseline für das Blatt
    assert nl.main(["--ordner", str(tmp_path), "--baseline-erneuern"]) == 0
    base = json.loads((tmp_path / "baseline.json").read_text("utf-8"))
    assert set(base) == {"andere", "mini"} and base["andere"] == 3.0
    assert nl.main(["--ordner", str(tmp_path), "--blatt", "mini"]) == 0
    capsys.readouterr()


def test_cli_exit_1_bei_fehler(tmp_path):
    (tmp_path / "kaputt.platzierung.json").write_text(json.dumps({"schema": 0, "aufrufe": []}), encoding="utf-8")
    (tmp_path / "baseline.json").write_text("{}", encoding="utf-8")
    assert nl.main(["--ordner", str(tmp_path)]) == 1
    assert nl.main(["--ordner", str(tmp_path), "--baseline-erneuern"]) == 1
    assert json.loads((tmp_path / "baseline.json").read_text("utf-8")) == {}


# --- Aufrufstellen in zeichnen.py ---------------------------------------------------------------------------------------

class _Ann:
    def __init__(self, name, lage):
        self.name, self.lage, self.gesetzt = name, lage, None

    def GetName(self):
        return self.name

    def GetPosition(self):
        return (self.lage[0] / 1000, self.lage[1] / 1000, 0.0)

    def SetPosition2(self, x, y, _):
        self.gesetzt = (x * 1000, y * 1000)


class _Notiz:
    def __init__(self, ann, naechste=None):
        self.ann, self.naechste = ann, naechste

    def GetAnnotation(self):
        return self.ann

    def GetNext(self):
        return self.naechste


class _View:
    def __init__(self, typ, erste):
        self.Type, self.erste = typ, erste

    def GetFirstNote(self):
        return self.erste


def test_beschriftung_wird_mit_rohdaten_aufgezeichnet_und_nachgerechnet(monkeypatch):
    from swki.zeichnung import anforderungen_setzen as anf
    from swki.zeichnung.blatt import belegt, zeichenfeld
    from swki.zeichnung.formatsatz import satz

    monkeypatch.setattr(z, "_masslinien", lambda views: [((170.0, 67.5), (170.0, 40.56))])
    label = _Ann("Detailelement58", (175.0, 60.32))
    a = aufz.starte()
    z._beschriftungen_setzen({"drauf": _View(anf.SCHNITTANSICHT, _Notiz(label))},
                             {"drauf": (155.0, 68.5, 195.0, 118.5)}, {"drauf": (149.0, 62.6, 201.0, 124.4)},
                             belegt("A3quer", satz("krampe")), zeichenfeld("A3quer"), set())
    aufz.beende()
    assert label.gesetzt == pytest.approx((175.0, 38.56))
    [e] = a.aufrufe
    assert e["name"] == "beschriftung_lage" and set(dekodiere(e["roh"])) == {"umrisse", "rolle", "sperren"}
    r = nachrechnen(json.loads(json.dumps(a.als_dict({"name": "b"}))))
    assert r["fehler"] is None and r["abweichend"] == []


def test_vorwahl_wird_mit_rohdaten_aufgezeichnet(monkeypatch):
    m = LinMass(0, "v", 133.2, 238.2, 119.0, 16.8, (167.2, 167.2))
    monkeypatch.setattr(z, "_lineare_masse", lambda v: [(None, m, 0.0)])
    monkeypatch.setattr(z, "kurzname", lambda dd: "D1@f1")
    monkeypatch.setattr(z, "_ruf", lambda v, n: [object()] if n == "GetDisplayDimensions" else None)
    monkeypatch.setattr(z, "_umrisse", lambda views, fest: {"haupt": (150.2, 127.3, 174.1, 244.1),
                                                            "seite": (75.9, 127.3, 100.2, 244.1)})
    a = aufz.starte()
    wahl = z._vorwahl({"haupt": None}, None, (20.0, 10.0, 410.0, 287.0), [])
    aufz.beende()
    assert wahl == {("haupt", "D1@f1"): "+"}
    [e] = a.aufrufe
    assert e["name"] == "vorwahl" and dekodiere(e["roh"])["rolle"] == "haupt"
    assert nachrechnen(json.loads(json.dumps(a.als_dict({"name": "v"}))))["abweichend"] == []


def test_radiuszahl_wird_aufgezeichnet(monkeypatch):
    """Aufrufstelle `_radien_setzen` mit Fake-COM (Nut unter der Taschenecke wie test_reihen): Hindernisse wie
    übergeben, Nachlauf ohne Abweichung."""
    mitte, a, e = (140.5, 214.5), (140.5, 212.5), (142.5, 214.5)
    nut = [((100.0, 205.0), (160.0, 205.0)), ((100.0, 207.0), (160.0, 207.0))]
    gesetzt = []

    class _Ann:
        def SetPosition2(self, x, y, _):
            gesetzt.append((x * 1000, y * 1000))

    class _Daten:
        GetLineCount, GetTextCount = 1, 1

        def GetLineAtIndex3(self, i):
            return (0, 0, 0, 0, 0, 0, 0, mitte[0] / 1000, mitte[1] / 1000, 0)

        def GetTextAtIndex(self, i):
            return "R4,00"

    class _DD:
        Type2, GetDisplayData, GetAnnotation = z.RADIAL, _Daten(), _Ann()

    class _V:
        ScaleDecimal = 1.0
        GetDisplayDimensions = [_DD()]

    monkeypatch.setattr(z, "_kanten", lambda mu, v: {"f": [(a, e, (mitte, 2.0))]})
    monkeypatch.setattr(z, "_strecken", lambda kanten, massstab: list(nut))
    aufzeichnung_ = aufz.starte()
    z._radien_setzen(None, {"haupt": _V()})
    aufz.beende()
    [eintrag] = aufzeichnung_.aufrufe
    assert eintrag["name"] == "radius_zahl_frei" and "fehler" not in eintrag and len(gesetzt) == 1
    r = nachrechnen(json.loads(json.dumps(aufzeichnung_.als_dict({"name": "r"}))))
    assert r["fehler"] is None and r["abweichend"] == []


def test_reihenanlage_zeichnet_vorstufen_auf_und_sieht_ihre_aenderung(monkeypatch):
    """Review I1: Vor `reihen` baut `_reihen_anlegen` die Maße rein um (`gewechselte_masse`, Stummel und
    `seiten.stummel_vorlauf`). Aufgezeichnet werden `gewechselte_masse` (nur Rohdaten, die Annotation ist COM) und
    `stummel_vorlauf`; eine geänderte Vorstufe macht ihren Aufruf abweichend."""
    from swki.zeichnung import seiten
    from tests.zeichnung.test_seiten import T_UMRISS

    class _Ann:
        def SetPosition2(self, x, y, _):
            pass

    masse = [LinMass(0, "h", 167.5, 177.5, 130.0, 10.0, (118.5, 118.5)),
             LinMass(1, "v", 68.5, 70.0, 205.0, 10.0, (170.0, 195.0)),
             LinMass(2, "h", 155.0, 195.0, 130.0, 10.0, (80.0, 80.0))]
    monkeypatch.setattr(z, "_lineare_masse", lambda v: [(_Ann(), m, 0.5) for m in masse])
    monkeypatch.setattr(z, "_ruf", lambda v, n: [0, 1, 2] if n == "GetDisplayDimensions" else None)
    monkeypatch.setattr(z, "kurzname", lambda dd: ["10,00", "1,50", "40,00"][dd])
    monkeypatch.setattr(z, "_umriss_mm", lambda v: T_UMRISS)
    gewechselt = {("schnitt", "40,00"): None}
    a = aufz.starte()
    z._reihen_anlegen({"schnitt": object()}, {}, None, gewechselt, {("schnitt", "10,00"): "-"}, None,
                      {("schnitt", "1,50"): (176.0, 62.0)})
    aufz.beende()
    assert [e["name"] for e in a.aufrufe] == ["gewechselte_masse", "stummel_vorlauf", "reihen"]
    assert all("fehler" not in e for e in a.aufrufe) and a.aufrufe[0]["args"] is None
    assert dekodiere(a.aufrufe[0]["roh"])["gewechselt"] == {("schnitt", "40,00"): None}   # vor dem Aufruf kodiert
    assert gewechselt == {("schnitt", "40,00"): "-"}
    daten = json.loads(json.dumps(a.als_dict({"name": "r"})))
    assert nachrechnen(daten)["abweichend"] == [] and nachrechnen(daten)["fehler"] is None
    monkeypatch.setattr(z, "_auf_seite", lambda m, umriss, ziel: m)            # Seitenwechsel greift nicht mehr
    assert nachrechnen(daten)["abweichend"] == [0]
    monkeypatch.undo()
    monkeypatch.setattr(seiten, "STUMMEL_FREI_MM", 3.0)
    assert nachrechnen(daten)["abweichend"] == [1]


def test_schnitt_vorwahl_zeichnet_stummel_mit_rohdaten_auf(monkeypatch):
    """Aufrufstelle der Abnahme (e230dd3): `_schraffur_vorwahl` mit Fakes (T-Querschnitt des Kamerahalters) zeichnet
    `schraffur_seiten` und je Maß `stummel` mit `roh["masse"]` auf; der Nachlauf rechnet ohne Abweichung nach und
    sieht eine Änderung in `_stummel_fremd`."""
    from swki.zeichnung import anforderungen_setzen as anf
    from tests.zeichnung.test_seiten import T_SCHNITT, T_UMRISS

    masse = [LinMass(0, "h", 167.5, 170.0, 130.0, 10.0, (118.5, 70.0)),
             LinMass(1, "v", 68.5, 70.0, 205.0, 10.0, (170.0, 195.0))]
    monkeypatch.setattr(anf, "schraffur_strecken", lambda mu, v: (T_SCHNITT, None))
    monkeypatch.setattr(z, "_ruf", lambda v, n: [object(), object()] if n == "GetDisplayDimensions" else 1.0)
    namen = iter(["2,50", "1,50"])
    monkeypatch.setattr(z, "kurzname", lambda dd: next(namen))
    monkeypatch.setattr(z, "_lineare_masse", lambda v: [(None, m, 0.0) for m in masse])
    monkeypatch.setattr(z, "_kanten", lambda mu, v: {})
    monkeypatch.setattr(z, "_strecken", lambda kanten, massstab: list(T_SCHNITT))
    monkeypatch.setattr(z, "_umriss_mm", lambda v: T_UMRISS)
    a = aufz.starte()
    seiten_, stummel = z._schraffur_vorwahl(None, {"schnitt": object()}, None)
    aufz.beende()
    assert stummel == {("schnitt", "1,50"): (176.0, 62.0)} and seiten_ == {("schnitt", "2,50"): "-"}
    assert [e["name"] for e in a.aufrufe] == ["schraffur_seiten", "stummel", "stummel"]
    assert all("fehler" not in e for e in a.aufrufe)
    daten = json.loads(json.dumps(a.als_dict({"name": "schnitt"})))
    assert nachrechnen(daten)["abweichend"] == [] and nachrechnen(daten)["fehler"] is None
    monkeypatch.setattr(z, "_stummel_fremd", lambda m, masse: {})
    assert nachrechnen(daten)["abweichend"] == [2]


def test_zeichnen_beendet_die_aufzeichnung_auch_im_fehlerfall(monkeypatch, tmp_path):
    """`zeichnen` startet die Aufzeichnung im `try` und beendet sie im `finally`: bricht SolidWorks ab, bleibt keine
    aktive Aufzeichnung für spätere Läufe stehen."""
    ordner = tmp_path / "lauf-1"
    ordner.mkdir()
    (ordner / "teil.sldprt").write_bytes(b"x")
    rechner = type("R", (), {"zeichnung": {"A3quer": "v"}, "sw_jahr": 2025, "zeichnung_formatsatz": None,
                             "zeichnung_formatsaetze": {}})()
    monkeypatch.setattr(z, "lade_yaml", lambda p: {"name": "s", "features": [], "verfahren": "fraesen"})
    monkeypatch.setattr(z, "lade_spec", lambda p: {"name": "s", "features": []})
    monkeypatch.setattr(z, "pruefe_freigabe", lambda p, s: None)
    monkeypatch.setattr(z, "funktionen_veraltet", lambda p: None)
    monkeypatch.setattr(z, "lade_rechner", lambda: rechner)
    monkeypatch.setattr(z, "lade_standard", lambda: {})
    monkeypatch.setattr(z, "auftrag_name", lambda p: "A")
    monkeypatch.setattr(z, "lauf_waehlen", lambda p, lauf: (1, [], None))
    monkeypatch.setattr(z, "lauf_ordner", lambda r, a, lauf: ordner)
    monkeypatch.setattr(z, "dateiname", lambda s, a, st: "teil")
    monkeypatch.setattr(z, "lauf_datei", lambda p, lauf, art: tmp_path / f"s.lauf-{lauf}.{art}.json")
    monkeypatch.setattr(z, "waehle_ansichten", lambda spec: [])
    monkeypatch.setattr(z, "oeffne", lambda app, teil: object())
    monkeypatch.setattr(z.sw, "schliesse", lambda app, doc: None)
    waehrend = []

    class _App:
        def GetUserPreferenceStringValue(self, n):
            return "vorlage"

        def NewDocument(self, *a):
            waehrend.append(aufz.aktiv)
            raise RuntimeError("kein SolidWorks im Test")

    monkeypatch.setattr(z, "verbinde", lambda jahr: _App())
    (ordner / "zeichnung").mkdir()
    (ordner / "zeichnung" / "platzierung.json").write_text("{}", encoding="utf-8")   # alter Stand
    with pytest.raises(RuntimeError):
        z.zeichnen(tmp_path / "s.yaml", 1)
    assert waehrend and waehrend[0] is not None and aufz.aktiv is None
    assert not (ordner / "zeichnung" / "platzierung.json").exists()   # nie eine alte Aufzeichnung neben der Zeichnung


# --- Kreuzungen je Kreuzungspunkt (Abnahme §5.5, LochbildZ) -----------------------------------------------------------

def test_kreuzungspunkte_doppelte_strecke_zaehlt_einmal():
    s = ((0.0, 0.0), (10.0, 10.0))
    k = ((0.0, 10.0), (10.0, 0.0))
    assert nl._kreuzungspunkte(s, [k, k]) == 1


def test_kreuzungspunkte_kollineare_ueberlappende_stuecke_zaehlen_einmal():
    s = ((5.0, -5.0), (5.0, 5.0))
    assert nl._kreuzungspunkte(s, [((0.0, 0.0), (8.0, 0.0)), ((3.0, 0.0), (12.0, 0.0))]) == 1


def test_kreuzungspunkte_verschiedene_linien_zaehlen_je_stelle():
    s = ((5.0, -5.0), (5.0, 5.0))
    assert nl._kreuzungspunkte(s, [((0.0, 0.0), (8.0, 0.0)), ((0.0, 3.0), (8.0, 3.0))]) == 2


def test_kreuzungspunkte_durchgang_durch_eckpunkt_eines_kantenzugs():
    s = ((-5.0, 0.0), (5.0, 0.0))
    zug = [((-2.0, 4.0), (0.0, 0.0)), ((0.0, 0.0), (2.0, -4.0))]
    assert nl._kreuzungspunkte(s, zug) == 1


def test_kreuzungspunkte_keine_kreuzung():
    s = ((0.0, 0.0), (10.0, 0.0))
    assert nl._kreuzungspunkte(s, [((0.0, 5.0), (10.0, 5.0)), ((20.0, -3.0), (20.0, 3.0))]) == 0


def test_kreuzungspunkte_lochbild_z_aufruf_1():
    """LochbildZ Aufruf 1: kreuzungen_mit zählte 5, sichtbar sind 3 Kreuzungsstellen."""
    hl = ((90.2, 172.8), (60.2, 145.4))
    a = ((66.78, 149.44), (66.78, 219.44))
    b = ((91.0, 159.44), (71.78, 159.44))
    c1 = ((72.78, 159.44), (72.78, 149.44))
    c2 = ((72.78, 159.44), (72.78, 153.09))
    assert nl._kreuzungspunkte(hl, [a, b, b, c1, c2]) == 3
