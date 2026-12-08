import copy
import json

import pytest
import yaml

from swki.spec.freigabe import (
    FreigabeFehler, freigabe_pfad, freigeben, freigegebene_spec, kopie_pfad, pruefe_freigabe, pruefsumme,
)

SPEC = {
    "art": "teil", "name": "Platte", "material": "1.2312", "parameter": {"L": 100},
    "features": [{"id": "f1", "typ": "extrusion"}], "pruefung": {"huellquader": [100, 20, 60]},
}


def test_pruefsumme_ignoriert_bauweg():
    anders = copy.deepcopy(SPEC)
    anders["features"] = [{"id": "g1", "typ": "rotation"}]
    anders["max_nachbesserungen"] = 5
    assert pruefsumme(anders) == pruefsumme(SPEC)


@pytest.mark.parametrize("feld", ["parameter", "material", "pruefung", "name"])
def test_pruefsumme_erfasst_anforderungen(feld):
    anders = copy.deepcopy(SPEC)
    anders[feld] = {"x": 1} if feld in ("parameter", "pruefung") else "anders"
    assert pruefsumme(anders) != pruefsumme(SPEC)


def test_freigeben_und_pruefen(tmp_path):
    pfad = tmp_path / "platte.yaml"
    eintrag = freigeben(pfad, SPEC, zeitpunkt="2026-09-27T10:00:00")
    assert eintrag["pruefsumme"] == pruefsumme(SPEC) and eintrag["freigegeben"] == "2026-09-27T10:00:00"
    assert json.loads(freigabe_pfad(pfad).read_text(encoding="utf-8"))["platte.yaml"] == eintrag
    assert pruefe_freigabe(pfad, SPEC) == eintrag


def test_mehrere_specs_in_einer_freigabe(tmp_path):
    freigeben(tmp_path / "a.yaml", SPEC)
    freigeben(tmp_path / "b.yaml", {**SPEC, "name": "B"})
    assert set(json.loads(freigabe_pfad(tmp_path / "a.yaml").read_text(encoding="utf-8"))) == {"a.yaml", "b.yaml"}


def test_ohne_freigabe(tmp_path):
    with pytest.raises(FreigabeFehler) as e:
        pruefe_freigabe(tmp_path / "platte.yaml", SPEC)
    assert e.value.daten["code"] == "FREIGABE_FEHLT"


def test_geaenderte_anforderung(tmp_path):
    pfad = tmp_path / "platte.yaml"
    freigeben(pfad, SPEC)
    with pytest.raises(FreigabeFehler) as e:
        pruefe_freigabe(pfad, {**SPEC, "parameter": {"L": 101}})
    assert e.value.daten["code"] == "FREIGABE_VERALTET"


def test_freigabe_legt_kopie_ab(tmp_path):
    pfad = tmp_path / "platte.yaml"
    eintrag = freigeben(pfad, SPEC)
    assert kopie_pfad(pfad) == tmp_path / "platte.freigegeben.yaml"
    assert freigegebene_spec(pfad) == SPEC
    assert len(eintrag["kopie_sha256"]) == 64


def test_bauweg_aendern_laesst_kopie_unberuehrt(tmp_path):
    pfad = tmp_path / "platte.yaml"
    freigeben(pfad, SPEC)
    nachgebessert = {**SPEC, "features": [{"id": "f1", "typ": "extrusion"}, {"id": "f2", "typ": "fase"}]}
    pruefe_freigabe(pfad, nachgebessert)
    assert freigegebene_spec(pfad)["features"] == SPEC["features"]


def test_veraenderte_kopie(tmp_path):
    pfad = tmp_path / "platte.yaml"
    freigeben(pfad, SPEC)
    kopie_pfad(pfad).write_text("art: teil\n", encoding="utf-8")
    with pytest.raises(FreigabeFehler) as e:
        pruefe_freigabe(pfad, SPEC)
    assert e.value.daten["code"] == "FREIGABE_VERALTET"


def test_fehlende_kopie(tmp_path):
    pfad = tmp_path / "platte.yaml"
    freigeben(pfad, SPEC)
    kopie_pfad(pfad).unlink()
    with pytest.raises(FreigabeFehler) as e:
        pruefe_freigabe(pfad, SPEC)
    assert e.value.daten["code"] == "FREIGABE_FEHLT"


def test_kopie_ist_rohtext_mit_kommentaren(tmp_path):
    pfad = tmp_path / "platte.yaml"
    text = (
        "art: teil\n"
        "name: Platte\n"
        "material: '1.2312'\n"
        "parameter:\n"
        "  L: 100\n"
        "features:\n"
        "  - id: f1\n"
        "    typ: extrusion\n"
        "pruefung:\n"
        "  # Führungsbohrungen Ø22\n"
        "  huellquader: [100, 20, 60]\n"
    )
    pfad.write_text(text, encoding="utf-8")
    assert yaml.safe_load(text) == SPEC
    eintrag = freigeben(pfad, SPEC)
    assert kopie_pfad(pfad).read_text(encoding="utf-8") == text
    assert freigegebene_spec(pfad) == SPEC
    assert pruefe_freigabe(pfad, SPEC) == eintrag


def test_kopie_rueckfall_wenn_datei_nicht_zum_spec_passt(tmp_path):
    pfad = tmp_path / "platte.yaml"
    pfad.write_text("art: teil\nname: Andere Platte\n", encoding="utf-8")
    freigeben(pfad, SPEC)
    assert freigegebene_spec(pfad) == SPEC


def test_gleichungen_aendert_pruefsumme_nicht():
    assert pruefsumme(SPEC) == pruefsumme(SPEC | {"gleichungen": True})
    baugruppe = {"art": "baugruppe", "name": "B", "parameter": {"L": 1}, "komponenten": [], "pruefung": {}}
    assert pruefsumme(baugruppe) == pruefsumme(baugruppe | {"gleichungen": True})


def test_baustand_bindet_freigabe_kopie_und_gebaute_spec(tmp_path):
    """Teilprotokoll `baustand` (Review Teillauf I1): Freigabe-Kopie laut freigabe.json und SHA-256 der gebauten Spec;
    eine Neufreigabe ändert die Kopie, ein geänderter Bauweg nur die Spec-Summe."""
    from swki.spec.freigabe import baustand, geometrie_sha256, spec_sha256

    pfad = tmp_path / "platte.yaml"
    pfad.write_text(yaml.safe_dump(SPEC, allow_unicode=True, sort_keys=False), encoding="utf-8")
    assert baustand(pfad, SPEC) == {"freigabe_kopie_sha256": None, "spec_sha256": spec_sha256(SPEC),
                                    "geometrie_sha256": geometrie_sha256(SPEC)}
    # Organizer 04.12.2026: reine Zeichnungsfelder ändern die Geometrie-Summe nicht
    zeichnung = {**SPEC, "zeichnungsnummer": "P-1", "werkstoff": "S235JR", "zeichnungshinweise": ["X"]}
    assert geometrie_sha256(zeichnung) == geometrie_sha256(SPEC) and spec_sha256(zeichnung) != spec_sha256(SPEC)
    eintrag = freigeben(pfad, SPEC)
    vorher = baustand(pfad, SPEC)
    assert vorher["freigabe_kopie_sha256"] == eintrag["kopie_sha256"]
    assert spec_sha256(dict(reversed(list(SPEC.items())))) == vorher["spec_sha256"]   # Reihenfolge egal
    bauweg = {**SPEC, "max_nachbesserungen": 5}
    assert baustand(pfad, bauweg)["spec_sha256"] != vorher["spec_sha256"]
    neu = {**SPEC, "parameter": {"L": 120}}
    pfad.write_text(yaml.safe_dump(neu, allow_unicode=True, sort_keys=False), encoding="utf-8")
    freigeben(pfad, neu)
    assert baustand(pfad, SPEC)["freigabe_kopie_sha256"] != vorher["freigabe_kopie_sha256"]
