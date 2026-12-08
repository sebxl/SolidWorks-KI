"""Lauf eines Teils aus einem Baugruppen- oder Änderungs-Auftrag (Zeichnungsableitung Design §5): `swki.pruefung.teillauf`."""

import json

import pytest
import yaml

from swki.auftrag import lauf_datei, lauf_ordner
from swki.pruefung import teillauf as tl
from swki.spec.freigabe import FreigabeFehler, freigeben, funktionen_veraltet, pruefe_freigabe
from swki.spec.laden import lade_spec
from tests.pruefung.teil_auftrag import aenderungs_auftrag, baugruppen_auftrag


@pytest.fixture
def bg(tmp_path, monkeypatch):
    a = baugruppen_auftrag(tmp_path)
    monkeypatch.setattr(tl, "lade_rechner", lambda: a.r)
    return a


def _code(e) -> str:
    return e.value.daten["code"]


def test_teil_ohne_eigene_laeufe_findet_die_laeufe_der_baugruppe(bg):
    bg.lauf(1)
    bg.lauf(2, pruefer=None)                       # Baugruppen-Lauf ohne Prüfer-Urteil
    laeufe = tl.teil_laeufe(bg.teil)
    assert [(x.lauf, x.bestanden) for x in laeufe] == [(1, True), (2, False)]
    erster = laeufe[0]
    assert erster.baugruppe == bg.bg and erster.art == "baugruppe"
    assert erster.protokoll["knoten"] == bg.protokoll_platte["knoten"]   # Teilprotokoll für den Maßplan
    assert erster.teil(bg.r) == lauf_ordner(bg.r, "BG-AUF", 1) / bg.datei(bg.platte_spec)
    assert erster.teil(bg.r).is_file()
    assert "Prüfer" in laeufe[1].grund
    assert laeufe[1].als_lauf()["bestanden"] is False and laeufe[1].als_lauf()["baugruppe"] == "vorrichtung.yaml"


def test_teilpruefung_mit_maengeln_ist_fuer_das_teil_nicht_bestanden(bg):
    bg.lauf(1, teilpruefungen={"platte": {"bestanden": False, "maengel": 2}, "deckel": {"bestanden": True, "maengel": 0}})
    (platte,) = tl.teil_laeufe(bg.teil)
    (deckel,) = tl.teil_laeufe(bg.deckel)
    assert platte.bestanden is False and "Teilprüfung" in platte.grund and "platte" in platte.grund
    assert deckel.bestanden is True


def test_ohne_teilpruefung_im_bericht_nicht_bestanden(bg):
    bg.lauf(1, teilpruefungen={"deckel": {"bestanden": True, "maengel": 0}})
    (platte,) = tl.teil_laeufe(bg.teil)
    assert platte.bestanden is False and "Teilprüfung" in platte.grund


def test_teilbau_fehler_ist_nicht_bestanden(bg):
    bg.lauf(1, teil_status="fehler")
    (platte,) = tl.teil_laeufe(bg.teil)
    assert platte.bestanden is False


def test_baugruppen_lauf_nicht_bestanden(bg):
    bg.lauf(1, bericht=False)
    (platte,) = tl.teil_laeufe(bg.teil)
    assert platte.bestanden is False


def test_laeufe_ohne_das_teil_zaehlen_nicht(bg):
    bg.lauf(1, teile=("deckel.yaml",))
    bg.lauf(2)
    assert [x.lauf for x in tl.teil_laeufe(bg.teil)] == [2]
    with pytest.raises(tl.TeilLaufFehler) as e:
        tl.teil_lauf(bg.teil, 1)
    assert _code(e) == "TEIL_NICHT_IM_LAUF" and "vorrichtung.yaml" in str(e.value)


def test_teil_nicht_im_protokoll_klare_meldung(bg):
    bg.lauf(1, teile=("deckel.yaml",))
    with pytest.raises(tl.TeilLaufFehler) as e:
        tl.teil_laeufe(bg.teil)
    assert _code(e) == "TEIL_NICHT_IM_LAUF"
    assert "spannplatte_z.yaml" in str(e.value) and "vorrichtung.yaml" in str(e.value)


def test_baugruppe_ohne_lauf_liefert_leere_liste(bg):
    assert tl.teil_laeufe(bg.teil) == []


def test_eigene_laeufe_haben_vorrang(bg):
    bg.lauf(1)
    lauf_datei(bg.teil, 1, "protokoll").write_text('{"status": "ok", "dauer_s": 1}', encoding="utf-8")
    assert tl.teil_laeufe(bg.teil) is None and tl.teil_lauf(bg.teil, 1) is None


def test_einzelteil_auftrag_ohne_baugruppe(tmp_path):
    ordner = tmp_path / "EINZEL"
    ordner.mkdir()
    (ordner / "platte.yaml").write_text("art: teil\nname: Platte\nfeatures: []\n", encoding="utf-8")
    assert tl.teil_laeufe(ordner / "platte.yaml") is None and tl.teil_lauf(ordner / "platte.yaml", 1) is None


def test_zwei_baugruppen_mit_dem_teil_sind_mehrdeutig(bg):
    bg.lauf(1)
    zweite = bg.ordner / "zweite.yaml"
    zweite.write_text(bg.bg.read_text(encoding="utf-8"), encoding="utf-8")
    lauf_datei(zweite, 1, "protokoll").write_text(lauf_datei(bg.bg, 1, "protokoll").read_text(encoding="utf-8"),
                                                  encoding="utf-8")
    with pytest.raises(tl.TeilLaufFehler) as e:
        tl.teil_laeufe(bg.teil)
    assert _code(e) == "TEIL_LAUF_MEHRDEUTIG" and "vorrichtung.yaml" in str(e.value) and "zweite.yaml" in str(e.value)


def test_freigabe_kopie_zaehlt_nicht_als_baugruppe(bg):
    bg.lauf(1)
    assert (bg.ordner / "vorrichtung.freigegeben.yaml").is_file()
    assert [x.baugruppe.name for x in tl.teil_laeufe(bg.teil)] == ["vorrichtung.yaml"]


def test_teil_lauf_liefert_den_genannten_lauf(bg):
    bg.lauf(1)
    bg.lauf(2, pruefer=None)
    t = tl.teil_lauf(bg.teil, 2)
    assert t.lauf == 2 and t.bestanden is False


# --- Änderungs-Auftrag ------------------------------------------------------------------------------------------------

def test_aenderung_teildatei_und_teilpruefung_nach_dateinamen(tmp_path, monkeypatch):
    a = aenderungs_auftrag(tmp_path, monkeypatch)
    monkeypatch.setattr(tl, "lade_rechner", lambda: a.r)
    a.lauf(1)
    (t,) = tl.teil_laeufe(a.teil)
    assert t.art == "aenderung" and t.bestanden is True
    assert t.teil(a.r) == lauf_ordner(a.r, "AE-AUF", 1) / "Deckel2.SLDPRT" and t.teil(a.r).is_file()
    a.lauf(2, teilpruefung={"Deckel2.SLDPRT": {"bestanden": False, "maengel": 1}})
    assert tl.teil_laeufe(a.teil)[1].bestanden is False


# --- Freigabe (Punkt 3): Teil-Eintrag in freigabe.json, dazu die Freigabe der Baugruppe ------------------------------

def test_freigabe_des_teils_im_baugruppen_auftrag(bg):
    bg.lauf(1)
    spec = lade_spec(bg.teil)
    assert pruefe_freigabe(bg.teil, spec)["pruefsumme"]
    assert funktionen_veraltet(bg.teil) is None
    eintrag = json.loads((bg.ordner / "freigabe.json").read_text(encoding="utf-8"))["spannplatte_z.yaml"]
    assert eintrag.get("anforderungen")              # Tabellenstand der Freigabe liegt je Teil vor
    tl.pruefe_freigabe_auftrag(tl.teil_lauf(bg.teil, 1))


def test_einzeln_neu_freigegebenes_teil_macht_die_baugruppe_veraltet(bg):
    bg.lauf(1)
    deckel = dict(bg.deckel_spec, parameter={**bg.deckel_spec["parameter"], "H": 16})
    bg.deckel.write_text(yaml.safe_dump(deckel, allow_unicode=True, sort_keys=False), encoding="utf-8")
    freigeben(bg.deckel, deckel)                     # am Baugruppen-Weg vorbei: Teil-Eintrag wieder gültig
    pruefe_freigabe(bg.deckel, deckel)
    with pytest.raises(FreigabeFehler) as e:
        tl.pruefe_freigabe_auftrag(tl.teil_lauf(bg.teil, 1))
    assert _code(e) == "FREIGABE_VERALTET"


def test_freigabe_im_aenderungs_auftrag(tmp_path, monkeypatch):
    a = aenderungs_auftrag(tmp_path, monkeypatch)
    monkeypatch.setattr(tl, "lade_rechner", lambda: a.r)
    a.lauf(1)
    pruefe_freigabe(a.teil, lade_spec(a.teil))
    assert funktionen_veraltet(a.teil) is None
    tl.pruefe_freigabe_auftrag(tl.teil_lauf(a.teil, 1))


# --- Bindung des Laufs an die Freigabe des Teils (Review Teillauf, Important 1) ---------------------------------------

def _schreibe_yaml(pfad, daten) -> None:
    pfad.write_text(yaml.safe_dump(daten, allow_unicode=True, sort_keys=False), encoding="utf-8")


def test_teil_nach_dem_lauf_neu_freigegeben_ist_nicht_bestanden(bg):
    """Lauf 1 baut den Deckel mit H=12; danach wird er allein mit H=16 freigegeben. Die Teil-Freigabe ist gültig, der Lauf
    passt aber nicht mehr zum Soll: nie bestanden (sonst Maßplan aus H=16 auf dem Teil aus H=12)."""
    bg.lauf(1)
    deckel = dict(bg.deckel_spec, parameter={**bg.deckel_spec["parameter"], "H": 16})
    _schreibe_yaml(bg.deckel, deckel)
    freigeben(bg.deckel, deckel)
    pruefe_freigabe(bg.deckel, deckel)
    (d,) = tl.teil_laeufe(bg.deckel)
    assert d.bestanden is False and d.veraltet and "neu freigegeben" in d.veraltet and d.grund == d.veraltet
    assert "vorrichtung.yaml" in d.grund
    (platte,) = tl.teil_laeufe(bg.teil)              # das andere Teil ist nicht die Ursache
    assert platte.bestanden is True and platte.veraltet is None


def test_bauweg_der_teil_spec_nach_dem_lauf_geaendert_ist_nicht_bestanden(bg):
    """Bauweg (nicht in der Prüfsumme) nach dem Lauf geändert: Freigabe gültig, Arbeitsdatei ≠ gebaute Spec."""
    bg.lauf(1)
    _schreibe_yaml(bg.teil, {**bg.platte_spec, "max_nachbesserungen": 7})
    pruefe_freigabe(bg.teil, lade_spec(bg.teil))
    (platte,) = tl.teil_laeufe(bg.teil)
    assert platte.bestanden is False and "nach dem Lauf geändert" in platte.veraltet


def test_alter_lauf_ohne_baustand_vergleicht_freigabe_und_laufbeginn(bg):
    """Läufe von vor dem 29.11.2026 tragen keinen `baustand`: dann Freigabezeitpunkt des Teils gegen Laufbeginn."""
    bg.lauf(1, baustand=False, gestartet="2000-01-01T00:00:00")     # Freigabe der Fixture liegt danach
    bg.lauf(2, baustand=False, gestartet="2999-01-01T00:00:00")
    eins, zwei = tl.teil_laeufe(bg.teil)
    assert eins.bestanden is False and "neu freigegeben" in eins.veraltet
    assert zwei.bestanden is True and zwei.veraltet is None


def test_alter_lauf_ohne_lesbaren_beginn_ist_nicht_bestanden(bg):
    bg.lauf(1, baustand=False, gestartet="kaputt")
    (platte,) = tl.teil_laeufe(bg.teil)
    assert platte.bestanden is False and "nicht prüfbar" in platte.veraltet


def test_teil_aus_der_baugruppe_entfernt_alter_lauf_zaehlt_nicht(bg):
    bg.lauf(1)
    spec = yaml.safe_load(bg.bg.read_text(encoding="utf-8"))
    spec["komponenten"] = [k for k in spec["komponenten"] if k["id"] != "deckel"]
    spec["verknuepfungen"] = []
    _schreibe_yaml(bg.bg, spec)
    (d,) = tl.teil_laeufe(bg.deckel)
    assert d.bestanden is False and "nicht mehr" in d.veraltet and "vorrichtung.yaml" in d.veraltet


def test_zwei_komponenten_desselben_teils_teilpruefung_der_ersten(bg):
    """Die Teilprüfung steht unter der ersten Komponente mit `quelle.teil` (`swki.baugruppe.bewertung`)."""
    bg.lauf(1, teilpruefungen={"platte": {"bestanden": True, "maengel": 0}, "deckel": {"bestanden": True, "maengel": 0}})
    bg.lauf(2, teilpruefungen={"platte2": {"bestanden": True, "maengel": 0}, "deckel": {"bestanden": True, "maengel": 0}})
    spec = yaml.safe_load(bg.bg.read_text(encoding="utf-8"))   # zweite Komponente erst danach (nur gelesen, nicht gebaut)
    spec["komponenten"].append({"id": "platte2", "quelle": {"teil": "spannplatte_z.yaml"}})
    _schreibe_yaml(bg.bg, spec)
    eins, zwei = tl.teil_laeufe(bg.teil)
    assert eins.bestanden is True
    assert zwei.bestanden is False and "platte" in zwei.grund and "platte2" not in zwei.grund


def test_beschaedigtes_protokoll_klare_meldung(bg):
    bg.lauf(1)
    lauf_datei(bg.bg, 1, "protokoll").write_text("{kaputt", encoding="utf-8")
    with pytest.raises(tl.TeilLaufFehler) as e:
        tl.teil_laeufe(bg.teil)
    assert _code(e) == "TEIL_LAUF_PROTOKOLL_UNLESBAR" and "vorrichtung.lauf-1.protokoll.json" in str(e.value)


def test_beschaedigter_pruefbericht_klare_meldung(bg):
    bg.lauf(1)
    lauf_datei(bg.bg, 1, "pruefbericht").write_text("[1,", encoding="utf-8")
    with pytest.raises(tl.TeilLaufFehler) as e:
        tl.teil_laeufe(bg.teil)
    assert _code(e) == "TEIL_LAUF_PROTOKOLL_UNLESBAR" and "vorrichtung.lauf-1.pruefbericht.json" in str(e.value)


def test_unlesbare_yaml_im_auftrag_wird_genannt(bg):
    """Eine unlesbare YAML könnte die Baugruppe sein: nie still als Einzelteil weiter (Review Minor 3)."""
    (bg.ordner / "kaputt.yaml").write_text("art: [baugruppe\n", encoding="utf-8")
    with pytest.raises(tl.TeilLaufFehler) as e:
        tl.teil_laeufe(bg.teil)
    assert _code(e) == "TEIL_LAUF_SPEC_UNLESBAR" and "kaputt.yaml" in str(e.value) and "YAML" in str(e.value)


def test_aenderung_teil_nach_dem_lauf_neu_freigegeben(tmp_path, monkeypatch):
    from swki.spec.laden import lade_yaml

    a = aenderungs_auftrag(tmp_path, monkeypatch)
    monkeypatch.setattr(tl, "lade_rechner", lambda: a.r)
    a.lauf(1)
    teil = lade_yaml(a.teil)
    teil["parameter"]["H"] = 20
    _schreibe_yaml(a.teil, teil)
    freigeben(a.teil, teil)
    (t,) = tl.teil_laeufe(a.teil)
    assert t.bestanden is False and "neu freigegeben" in t.veraltet and "aenderung.yaml" in t.grund


def test_arbeitsdatei_nach_der_freigabe_geaendert_ohne_neufreigabe_ist_nicht_bestanden(bg):
    """Review-Vorschlag (a): die Freigabe des Teils selbst gilt nicht mehr (Anforderung geändert, nicht freigegeben) –
    auch ein Lauf ohne baustand ist dann nicht bestanden."""
    bg.lauf(1, baustand=False, gestartet="2999-01-01T00:00:00")
    _schreibe_yaml(bg.deckel, dict(bg.deckel_spec, parameter={**bg.deckel_spec["parameter"], "H": 16}))
    (d,) = tl.teil_laeufe(bg.deckel)
    assert d.bestanden is False and "Freigabe gilt nicht mehr" in d.veraltet


def test_aenderung_arbeitsdatei_geaendert_ohne_neufreigabe(tmp_path, monkeypatch):
    from swki.spec.laden import lade_yaml

    a = aenderungs_auftrag(tmp_path, monkeypatch)
    monkeypatch.setattr(tl, "lade_rechner", lambda: a.r)
    a.lauf(1)
    teil = lade_yaml(a.teil)
    teil["parameter"]["H"] = 20
    _schreibe_yaml(a.teil, teil)
    (t,) = tl.teil_laeufe(a.teil)
    assert t.bestanden is False and "Freigabe gilt nicht mehr" in t.veraltet


def test_baustand_der_fixture_kommt_aus_dem_laderweg_von_swki_bauen(bg):
    """Der Bau hasht die Spec aus `lade_baugruppe(...).teile` vor dem Bau; `teillauf` vergleicht mit `lade_yaml` der
    Arbeitsdatei – beide Wege müssen dieselbe Summe geben, sonst wäre jeder frische Lauf „geändert“."""
    from swki.baugruppe.laden import lade_baugruppe
    from swki.spec.freigabe import spec_sha256
    from swki.spec.laden import lade_yaml

    geladen = lade_baugruppe(bg.bg).teile
    for datei in ("spannplatte_z.yaml", "deckel.yaml"):
        assert spec_sha256(geladen[datei]) == spec_sha256(lade_yaml(bg.ordner / datei))


# --- Reine Zeichnungsfelder ändern die Geometrie nicht (Organizer 04.12.2026, Plan 2026-12-04 Aufgabe B) -------------

ZEICHNUNG = {"zeichnungsnummer": "DK-1", "werkstoff": "S235JR", "zeichnungshinweise": ["Kanten gebrochen"]}


def test_nur_zeichnungsfelder_neu_freigegeben_lauf_bleibt_gueltig(bg):
    """`zeichnungsnummer`, `werkstoff`, `zeichnungshinweise` nach dem Lauf ergänzt und neu freigegeben: das gebaute Teil
    ist dasselbe – der Lauf gilt weiter (kein TEIL_LAUF_VERALTET, kein Neubau)."""
    bg.lauf(1)
    deckel = {**bg.deckel_spec, **ZEICHNUNG}
    _schreibe_yaml(bg.deckel, deckel)
    freigeben(bg.deckel, deckel)
    (d,) = tl.teil_laeufe(bg.deckel)
    assert d.veraltet is None and d.bestanden is True, d.grund


def test_zeichnungsfeld_und_parameter_geaendert_bleibt_veraltet(bg):
    bg.lauf(1)
    deckel = {**bg.deckel_spec, **ZEICHNUNG, "parameter": {**bg.deckel_spec["parameter"], "H": 16}}
    _schreibe_yaml(bg.deckel, deckel)
    freigeben(bg.deckel, deckel)
    (d,) = tl.teil_laeufe(bg.deckel)
    assert d.bestanden is False and "neu freigegeben" in d.veraltet


def test_alter_baustand_ohne_geometrie_summe_zeichnungsfelder_ergaenzt(bg):
    """Läufe vor dem 04.12.2026 tragen nur `spec_sha256`: gültig, wenn die heutige Spec ohne einige Zeichnungsfelder
    genau die gebaute ist (Felder nur ergänzt); ein geänderter Parameter bleibt veraltet."""
    bg.lauf(1)
    p = json.loads(lauf_datei(bg.bg, 1, "protokoll").read_text(encoding="utf-8"))
    for t in p["teile"].values():
        t["baustand"].pop("geometrie_sha256")
    lauf_datei(bg.bg, 1, "protokoll").write_text(json.dumps(p), encoding="utf-8")
    deckel = {**bg.deckel_spec, "zeichnungsnummer": "DK-1", "werkstoff": "S235JR"}
    _schreibe_yaml(bg.deckel, deckel)
    freigeben(bg.deckel, deckel)
    (d,) = tl.teil_laeufe(bg.deckel)
    assert d.veraltet is None and d.bestanden is True, d.grund
    deckel = {**deckel, "parameter": {**deckel["parameter"], "H": 16}}
    _schreibe_yaml(bg.deckel, deckel)
    freigeben(bg.deckel, deckel)
    (d,) = tl.teil_laeufe(bg.deckel)
    assert d.bestanden is False and "neu freigegeben" in d.veraltet


def test_aenderung_nur_zeichnungsfelder_neu_freigegeben(tmp_path, monkeypatch):
    from swki.spec.laden import lade_yaml

    a = aenderungs_auftrag(tmp_path, monkeypatch)
    monkeypatch.setattr(tl, "lade_rechner", lambda: a.r)
    a.lauf(1)
    teil = {**lade_yaml(a.teil), **ZEICHNUNG}
    _schreibe_yaml(a.teil, teil)
    freigeben(a.teil, teil)
    (t,) = tl.teil_laeufe(a.teil)
    assert t.veraltet is None and t.bestanden is True, t.grund
