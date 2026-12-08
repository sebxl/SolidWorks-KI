"""Zeichnungspflicht nach Verfahren (Nutzer 29.11.2026): Zeichnungsableitung nur für gefräste, gedrehte, geschliffene
oder erodierte Teile; additiv gefertigte Teile und Kaufteile (auch Normteile, Profile) werden nicht abgeleitet –
`swki.zeichnung.pflicht`, dazu `swki zeichnen`, `swki zeichnung pruefen`, `durchlauf --zeichnung` und `validieren`."""

import pytest
import yaml

from swki.spec.hinweise import hinweise
from swki.spec.laden import schema_befunde
from swki.zeichnung.pflicht import zeichnungspflicht
from tests.spec.test_zeichnung_schema import BASIS


def _spec(**felder) -> dict:
    return {**BASIS, **felder}


@pytest.mark.parametrize("verfahren", ["fraesen", "drehen"])
def test_spanend_gefertigt_wird_gezeichnet(verfahren):
    assert zeichnungspflicht(_spec(verfahren=verfahren, material="1.0038"), "platte.yaml") == (None, [])


def test_geschliffen_oder_erodiert_ueber_bearbeitung_wird_gezeichnet():
    """Schleifen und Erodieren führt das Design §4.1 als `bearbeitung` am Feature, das Grundverfahren bleibt
    fraesen/drehen."""
    spec = _spec(verfahren="fraesen")
    spec["features"] = [{**BASIS["features"][0], "bearbeitung": "erodieren"}]
    assert schema_befunde(spec) == []
    assert zeichnungspflicht(spec, "platte.yaml") == (None, [])


def test_druckteil_entfaellt():
    grund, meldungen = zeichnungspflicht(_spec(verfahren="druck", material="PETG"), "rutsche.yaml")
    assert grund.startswith("ZEICHNUNG_ENTFAELLT: rutsche.yaml – ") and "additiv" in grund
    assert "Nutzer 29.11.2026" in grund and meldungen == []


@pytest.mark.parametrize("material", ["ABS", "pla", "PETG", "ASA", "PA12", "PA 12", "pa-12"])
def test_druckwerkstoff_ohne_verfahren_entfaellt_mit_hinweis(material):
    grund, _ = zeichnungspflicht(_spec(material=material), "rutsche.yaml")
    assert grund.startswith("ZEICHNUNG_ENTFAELLT: rutsche.yaml") and "verfahren" in grund and material in grund


@pytest.mark.parametrize("material", ["1.0038", "6061-T6 (SS)", "ABS-Stahl", "PA6", None])
def test_ohne_verfahren_wird_gezeichnet_mit_meldung(material):
    spec = _spec(**({"material": material} if material else {}))
    grund, meldungen = zeichnungspflicht(spec, "platte.yaml")
    assert grund is None and len(meldungen) == 1 and meldungen[0].startswith("VERFAHREN_FEHLT: platte.yaml")


def test_kaufteil_entfaellt():
    grund, _ = zeichnungspflicht({"art": "kaufteil", "hersteller": "Nanotec"}, "gple60.yaml")
    assert grund.startswith("ZEICHNUNG_ENTFAELLT: gple60.yaml – Kaufteil")


def test_schema_kennt_druck_und_nur_die_grundverfahren():
    assert schema_befunde(_spec(verfahren="druck")) == []
    assert schema_befunde(_spec(verfahren="schleifen")) != []


def test_validieren_meldet_druckwerkstoff_ohne_verfahren():
    h = [x for x in hinweise(_spec(material="PETG")) if x["pfad"] == "verfahren"]
    assert len(h) == 1 and h[0]["art"] == "zeichnung" and "verfahren: druck" in h[0]["meldung"]
    assert not [x for x in hinweise(_spec(material="PETG", verfahren="druck")) if x["pfad"] == "verfahren"]
    assert not [x for x in hinweise(_spec(material="1.0038")) if x["pfad"] == "verfahren"]


# --- Befehle ----------------------------------------------------------------------------------------------------------

@pytest.fixture
def druckteil(tmp_path):
    ordner = tmp_path / "auftraege" / "DRUCK"
    (ordner / "protokolle").mkdir(parents=True)
    pfad = ordner / "rutsche.yaml"
    pfad.write_text(yaml.safe_dump(_spec(name="Rutsche", material="PETG", verfahren="druck")), encoding="utf-8")
    return pfad


def _kein_solidworks(jahr):
    raise AssertionError("ein Druckteil braucht kein SolidWorks")


def test_zeichnen_druckteil_entfaellt_ohne_solidworks(druckteil, monkeypatch):
    from swki.zeichnung import zeichnen as z

    monkeypatch.setattr(z, "verbinde", _kein_solidworks)
    erg = z.zeichnen(druckteil)
    assert erg["entfaellt"] is True and erg["zeichnung"] is None
    assert erg["meldungen"][0].startswith("ZEICHNUNG_ENTFAELLT: rutsche.yaml")


def test_zeichnen_kaufteil_entfaellt(tmp_path, monkeypatch):
    from swki.zeichnung import zeichnen as z

    pfad = tmp_path / "gple60.yaml"
    pfad.write_text("art: kaufteil\nhersteller: Nanotec\n", encoding="utf-8")
    monkeypatch.setattr(z, "verbinde", _kein_solidworks)
    erg = z.zeichnen(pfad)
    assert erg["entfaellt"] is True and "Kaufteil" in erg["meldungen"][0]


def test_zeichnung_pruefen_druckteil_entfaellt(druckteil):
    from swki.zeichnung import zeichnung_pruefen as zp

    erg = zp.zeichnung_pruefen(druckteil, leser=lambda s, r: pytest.fail("kein Rücklesen"))
    assert erg["entfaellt"] is True and erg["bestanden"] is None
    assert erg["meldungen"][0].startswith("ZEICHNUNG_ENTFAELLT:")


def test_durchlauf_zeichnung_druckteil_entfaellt_ohne_bauen(druckteil, monkeypatch):
    import swki.compiler.bauen as cb
    from swki import durchlauf as d

    monkeypatch.setattr(cb, "_bauen", lambda a: pytest.fail("kein Bau"))
    erg = d.durchlauf(druckteil, zeichnung=True)
    assert erg["schritt"] == "fertig" and erg["zeichnung"]["entfaellt"] is True
    assert erg["zeichnung"]["meldungen"][0].startswith("ZEICHNUNG_ENTFAELLT: rutsche.yaml")
    assert "fehler" not in erg and "--zeichnung" not in erg["naechstes"]


def test_codes_stehen_nur_im_bericht():
    from swki.zeichnung.pruefen import MELDUNG_REGEL, NUR_BERICHT

    assert {"ZEICHNUNG_ENTFAELLT", "VERFAHREN_FEHLT"} <= set(NUR_BERICHT)
    assert not {"ZEICHNUNG_ENTFAELLT", "VERFAHREN_FEHLT"} & set(MELDUNG_REGEL)


def test_unbekanntes_verfahren_entfaellt_nicht_still():
    """Tippfehler (`frasen`): zeichnungspflicht läuft vor dem Schema – nie als „additiv“ entfallen; das Schema meldet ihn."""
    assert zeichnungspflicht(_spec(verfahren="frasen", material="ABS"), "platte.yaml") == (None, [])
    assert schema_befunde(_spec(verfahren="frasen")) != []
