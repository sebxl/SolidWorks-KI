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
