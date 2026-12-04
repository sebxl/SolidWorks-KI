"""Teile aus Baugruppen- und Änderungs-Aufträgen zeichnen (Design §5): Laufwahl, Übergabe je Teil, Zeichnung prüfen,
`durchlauf --zeichnung`, `bericht`/`status` – ohne SolidWorks."""

import hashlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from swki import durchlauf as d
from swki.auftrag import lauf_datei, lauf_ordner
from swki.pruefung import befehle
from swki.pruefung import teillauf as tl
from swki.zeichnung import zeichnen as z
from swki.zeichnung import zeichnung_pruefen as zp
from swki.zeichnung.massplan import massplan
from swki.zeichnung.zeichnen import ZeichnungFehler, schreibe_uebergabe, uebergabe, zeichnungsname
from tests.pruefung.teil_auftrag import baugruppen_auftrag
from tests.zeichnung.ist_bau import ideal_ist


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _code(e) -> str:
    return e.value.daten["code"]


@pytest.fixture
def bg(tmp_path, monkeypatch):
    a = baugruppen_auftrag(tmp_path)
    r = SimpleNamespace(arbeitsordner=a.r.arbeitsordner, sw_jahr=2025, zeichnung={"A3quer": Path("v.slddrt")},
                        zeichnung_formatsatz=None, zeichnung_formatsaetze={})
    for modul in (tl, z, zp, befehle):
        monkeypatch.setattr(modul, "lade_rechner", lambda: r)
    a.rz = r
    return a


# --- Laufwahl ---------------------------------------------------------------------------------------------------------

def test_lauf_waehlen_nimmt_den_letzten_bestandenen_lauf_der_baugruppe(bg):
    bg.lauf(1)
    bg.lauf(2, pruefer=None)
    assert z.lauf_waehlen(bg.teil, None)[:2] == (1, [])


def test_lauf_waehlen_ohne_pruefer_urteil_nur_ausdruecklich(bg):
    bg.lauf(1, pruefer=None)
    with pytest.raises(ZeichnungFehler) as e:
        z.lauf_waehlen(bg.teil, None)[:2]
    assert _code(e) == "ZEICHNUNG_LAUF_NICHT_BESTANDEN" and "vorrichtung.yaml" in str(e.value)
    lauf, meldungen = z.lauf_waehlen(bg.teil, 1)[:2]
    assert lauf == 1 and meldungen[0].startswith("LAUF_NICHT_BESTANDEN:") and "Prüfer" in meldungen[0]


def test_lauf_waehlen_ohne_das_teil(bg):
    bg.lauf(1)
    with pytest.raises(tl.TeilLaufFehler) as e:
        z.lauf_waehlen(bg.teil, 4)[:2]
    assert _code(e) == "TEIL_NICHT_IM_LAUF"


def test_lauf_waehlen_teil_in_keinem_protokoll(bg):
    bg.lauf(1, teile=("deckel.yaml",))
    with pytest.raises(tl.TeilLaufFehler) as e:
        z.lauf_waehlen(bg.teil, None)[:2]
    assert _code(e) == "TEIL_NICHT_IM_LAUF" and "spannplatte_z.yaml" in str(e.value)


def test_uebergabe_datei_je_teil_und_alter_name_fuer_einzelteile(tmp_path):
    ausgabe = tmp_path / "zeichnung"
    assert z.uebergabe_datei(ausgabe, tmp_path / "a.yaml", aus_baugruppe=False) == ausgabe / "zeichnung.json"
    a = z.uebergabe_datei(ausgabe, tmp_path / "a.yaml", aus_baugruppe=True)
    b = z.uebergabe_datei(ausgabe, tmp_path / "b.yaml", aus_baugruppe=True)
    assert a.name == "a.zeichnung.json" and b.name == "b.zeichnung.json"


# --- zeichnen bis vor SolidWorks ----------------------------------------------------------------------------------------

def _halt(jahr):
    raise RuntimeError("kein SolidWorks im Test")


def test_zeichnen_loescht_nur_die_eigene_uebergabe(bg, monkeypatch):
    ordner = bg.lauf(1)
    ausgabe = ordner / "zeichnung"
    ausgabe.mkdir()
    eigene, fremde = ausgabe / "spannplatte_z.zeichnung.json", ausgabe / "deckel.zeichnung.json"
    eigene.write_text("{}", encoding="utf-8")
    fremde.write_text("{}", encoding="utf-8")
    bericht = lauf_datei(bg.teil, 1, "zeichnung.pruefbericht")
    bericht.write_text("{}", encoding="utf-8")
    gesehen = []
    monkeypatch.setattr(z, "verbinde", lambda jahr: gesehen.append("verbinde") or _halt(jahr))
    with pytest.raises(RuntimeError):
        z.zeichnen(bg.teil)
    assert gesehen == ["verbinde"]
    assert not eigene.exists() and fremde.exists() and not bericht.exists()


def test_zeichnen_ohne_teildatei_im_lauf_der_baugruppe(bg, monkeypatch):
    ordner = bg.lauf(1)
    (ordner / bg.datei(bg.platte_spec)).unlink()
    monkeypatch.setattr(z, "verbinde", _halt)
    with pytest.raises(z.SwkiFehler) as e:
        z.zeichnen(bg.teil)
    assert bg.datei(bg.platte_spec) in str(e.value)


def test_zeichnen_meldet_gleichen_zeichnungsnamen_zweier_teile(tmp_path, monkeypatch):
    from tests.baugruppe.beispiel import DECKEL

    deckel = {**DECKEL, "eigenschaften": {**DECKEL["eigenschaften"], "Zeichnungsnummer": "SpannplatteZ"}}
    a = baugruppen_auftrag(tmp_path, deckel=deckel)
    r = SimpleNamespace(arbeitsordner=a.r.arbeitsordner, sw_jahr=2025, zeichnung={"A3quer": Path("v.slddrt")},
                        zeichnung_formatsatz=None, zeichnung_formatsaetze={})
    for modul in (tl, z):
        monkeypatch.setattr(modul, "lade_rechner", lambda: r)
    monkeypatch.setattr(z, "verbinde", _halt)
    a.lauf(1)
    with pytest.raises(ZeichnungFehler) as e:
        z.zeichnen(a.deckel)
    assert _code(e) == "ZEICHNUNG_NAME_BELEGT" and "spannplatte_z.yaml" in str(e.value)


def test_veraltete_freigabe_des_auftrags_durch_ein_anderes_teil_ist_meldung_kein_abbruch(bg, monkeypatch):
    """Verbindlich ist die Freigabe der Teil-Spec (wie beim Einzelteil); ein ANDERES, am Baugruppen-Weg vorbei neu
    freigegebenes Teil macht die Baugruppe veraltet – das steht als Meldung (nur Bericht) da, sperrt die Zeichnung der
    Platte nicht. Ist das Teil selbst die Ursache: `test_teil_selbst_nach_dem_lauf_neu_freigegeben_wird_nie_gezeichnet`."""
    import yaml

    from swki.spec.freigabe import freigeben
    from swki.zeichnung.pruefen import NUR_BERICHT

    bg.lauf(1)
    deckel = dict(bg.deckel_spec, parameter={**bg.deckel_spec["parameter"], "H": 16})
    bg.deckel.write_text(yaml.safe_dump(deckel, allow_unicode=True, sort_keys=False), encoding="utf-8")
    freigeben(bg.deckel, deckel)
    spec, meldungen = z.spec_aus_baugruppe(bg.teil, bg.platte_spec, tl.teil_lauf(bg.teil, 1))
    assert spec is bg.platte_spec
    assert len(meldungen) == 1 and meldungen[0].startswith("FREIGABE_AUFTRAG_VERALTET: vorrichtung.yaml")
    assert "FREIGABE_AUFTRAG_VERALTET" in NUR_BERICHT
    gesehen = []
    monkeypatch.setattr(z, "verbinde", lambda jahr: gesehen.append(jahr) or _halt(jahr))
    with pytest.raises(RuntimeError):
        z.zeichnen(bg.teil)
    assert gesehen == [2025]



def _deckel_neu_freigegeben(bg) -> None:
    import yaml

    from swki.spec.freigabe import freigeben

    deckel = dict(bg.deckel_spec, parameter={**bg.deckel_spec["parameter"], "H": 16})
    bg.deckel.write_text(yaml.safe_dump(deckel, allow_unicode=True, sort_keys=False), encoding="utf-8")
    freigeben(bg.deckel, deckel)


def test_teil_selbst_nach_dem_lauf_neu_freigegeben_wird_nie_gezeichnet(bg, monkeypatch):
    """Review Teillauf I1: Lauf 1 baut den Deckel mit H=12, danach wird er allein mit H=16 freigegeben. Ohne --lauf kein
    bestandener Lauf; mit --lauf 1 (sonst „nur zur Ansicht“) bricht zeichnen hart ab – das Soll passt nicht zum Teil."""
    bg.lauf(1)
    _deckel_neu_freigegeben(bg)
    monkeypatch.setattr(z, "verbinde", _halt)
    with pytest.raises(ZeichnungFehler) as e:
        z.zeichnen(bg.deckel)
    assert _code(e) == "ZEICHNUNG_LAUF_NICHT_BESTANDEN" and "neu freigegeben" in str(e.value)
    with pytest.raises(ZeichnungFehler) as e:
        z.zeichnen(bg.deckel, lauf=1)
    assert _code(e) == "TEIL_LAUF_VERALTET" and "neu freigegeben" in str(e.value) and "vorrichtung.yaml" in str(e.value)
    with pytest.raises(ZeichnungFehler) as e:
        zp.zeichnung_pruefen(bg.deckel, lauf=1, leser=lambda s, r: None)
    assert _code(e) == "TEIL_LAUF_VERALTET"


def test_zeichnen_teil_aus_aenderung_nimmt_freigabe_kopie_und_eigene_uebergabe(tmp_path, monkeypatch):
    import yaml

    from tests.pruefung.teil_auftrag import aenderungs_auftrag

    a = aenderungs_auftrag(tmp_path, monkeypatch)
    r = SimpleNamespace(arbeitsordner=a.r.arbeitsordner, sw_jahr=2025, zeichnung={"A3quer": Path("v.slddrt")},
                        zeichnung_formatsatz=None, zeichnung_formatsaetze={})
    for modul in (tl, z):
        monkeypatch.setattr(modul, "lade_rechner", lambda: r)
    ordner = a.lauf(1)
    (ordner / "zeichnung").mkdir()
    (ordner / "zeichnung" / "Deckel2.zeichnung.json").write_text("{}", encoding="utf-8")
    arbeit = yaml.safe_load(a.teil.read_text(encoding="utf-8"))
    arbeit["max_nachbesserungen"] = 7            # Bauweg der Arbeitsdatei: nicht in der Prüfsumme, nicht gebaut
    a.teil.write_text(yaml.safe_dump(arbeit, allow_unicode=True, sort_keys=False), encoding="utf-8")
    gesehen = []

    def ansichten(spec):
        gesehen.append(spec)
        raise RuntimeError("halt vor SolidWorks")
    monkeypatch.setattr(z, "waehle_ansichten", ansichten)
    with pytest.raises(RuntimeError):
        z.zeichnen(a.teil)
    assert len(gesehen) == 1 and "max_nachbesserungen" not in gesehen[0] and gesehen[0]["name"] == "Deckel2"
    assert not (ordner / "zeichnung" / "Deckel2.zeichnung.json").exists()


def _halt_vor_sw(monkeypatch) -> list:
    gesehen = []

    def ansichten(spec):
        gesehen.append(spec)
        raise RuntimeError("halt vor SolidWorks")
    monkeypatch.setattr(z, "waehle_ansichten", ansichten)
    return gesehen


def test_baugruppe_nur_zeichnungsfelder_neu_freigegeben_zeichnet_den_alten_lauf(bg, monkeypatch):
    """Organizer 04.12.2026 (Plan 2026-12-04 Aufgabe B): Zeichnungsnummer und Werkstoff nach dem Lauf ergänzt, die
    Baugruppe samt Teilen neu freigegeben wie `swki freigeben <baugruppe>` – `zeichnen` nimmt den alten Lauf als
    bestanden (kein TEIL_LAUF_VERALTET, kein Neubau) und zeichnet mit dem neuen Soll."""
    import yaml

    from swki.baugruppe.freigabe import freigeben_baugruppe
    from swki.baugruppe.laden import lade_baugruppe

    bg.lauf(1)
    platte = {**bg.platte_spec, "zeichnungsnummer": "SP-1", "werkstoff": "S235JR"}
    bg.teil.write_text(yaml.safe_dump(platte, allow_unicode=True, sort_keys=False), encoding="utf-8")
    freigeben_baugruppe(lade_baugruppe(bg.bg))
    gesehen = _halt_vor_sw(monkeypatch)
    with pytest.raises(RuntimeError):
        z.zeichnen(bg.teil)
    assert gesehen[0]["zeichnungsnummer"] == "SP-1" and gesehen[0]["werkstoff"] == "S235JR"


def test_aenderung_nur_zeichnungsfelder_neu_freigegeben_zeichnet_den_alten_lauf(tmp_path, monkeypatch):
    """Wie oben für ein Teil aus einer Änderung (Prüfstation lauf-6): Teil und Änderung neu freigegeben."""
    import yaml

    from swki.bestand.spec import freigeben as freigeben_aenderung
    from swki.spec.freigabe import freigeben
    from tests.pruefung.teil_auftrag import aenderungs_auftrag

    a = aenderungs_auftrag(tmp_path, monkeypatch)
    r = SimpleNamespace(arbeitsordner=a.r.arbeitsordner, sw_jahr=2025, zeichnung={"A3quer": Path("v.slddrt")},
                        zeichnung_formatsatz=None, zeichnung_formatsaetze={})
    for modul in (tl, z):
        monkeypatch.setattr(modul, "lade_rechner", lambda: r)
    a.lauf(1)
    teil = {**yaml.safe_load(a.teil.read_text(encoding="utf-8")), "zeichnungsnummer": "D2-1", "werkstoff": "S235JR"}
    a.teil.write_text(yaml.safe_dump(teil, allow_unicode=True, sort_keys=False), encoding="utf-8")
    freigeben(a.teil, teil)
    freigeben_aenderung(a.spec)
    gesehen = _halt_vor_sw(monkeypatch)
    with pytest.raises(RuntimeError):
        z.zeichnen(a.teil)
    assert gesehen[0]["zeichnungsnummer"] == "D2-1"


# --- Zeichnung prüfen -------------------------------------------------------------------------------------------------

def _gezeichnet(bg, lauf: int = 1) -> SimpleNamespace:
    ordner = lauf_ordner(bg.r, "BG-AUF", lauf)
    (ordner / "zeichnung").mkdir(exist_ok=True)
    drw = ordner / "zeichnung" / f"{zeichnungsname(bg.platte_spec)}.slddrw"
    drw.write_bytes(b"zeichnung")
    plan = massplan(bg.platte_spec, bg.protokoll_platte)
    schreibe_uebergabe(ordner / "zeichnung" / "spannplatte_z.zeichnung.json",
                       uebergabe(plan, {}, _sha(b"zeichnung"), [], "A3quer", (1, 1), lauf, {"haupt": "Zeichnungsansicht1"}))
    return SimpleNamespace(drw=drw, plan=plan, ordner=ordner)


def test_zeichnung_pruefen_fuer_teil_aus_baugruppe(bg):
    bg.lauf(1)
    g = _gezeichnet(bg)
    gesehen = []

    def leser(slddrw, rollen):
        gesehen.append(slddrw)
        return ideal_ist(g.plan, spec=bg.platte_spec)
    bericht = zp.zeichnung_pruefen(bg.teil, leser=leser)
    assert bericht["bestanden"] is True, bericht["maengel"]
    assert gesehen == [g.drw] and bericht["lauf"] == 1
    ziel = lauf_datei(bg.teil, 1, "zeichnung.pruefbericht")
    assert ziel.name == "spannplatte_z.lauf-1.zeichnung.pruefbericht.json" and ziel.is_file()
    assert not lauf_datei(bg.bg, 1, "zeichnung.pruefbericht").exists()
    assert tl.eigene_laeufe(bg.teil) == []          # die Zeichnungsdateien sind keine eigenen Läufe


def test_zeichnung_pruefen_mit_veralteter_freigabe_des_auftrags_bleibt_bestanden(bg):
    import yaml

    from swki.spec.freigabe import freigeben

    bg.lauf(1)
    g = _gezeichnet(bg)
    deckel = dict(bg.deckel_spec, parameter={**bg.deckel_spec["parameter"], "H": 16})
    bg.deckel.write_text(yaml.safe_dump(deckel, allow_unicode=True, sort_keys=False), encoding="utf-8")
    freigeben(bg.deckel, deckel)
    bericht = zp.zeichnung_pruefen(bg.teil, leser=lambda s, r: ideal_ist(g.plan, spec=bg.platte_spec))
    assert bericht["bestanden"] is True, bericht["maengel"]
    assert any(m.startswith("FREIGABE_AUFTRAG_VERALTET: vorrichtung.yaml") for m in bericht["meldungen"])


def test_zeichnung_pruefen_liest_keine_uebergabe_eines_anderen_teils(bg):
    bg.lauf(1)
    g = _gezeichnet(bg)
    (g.ordner / "zeichnung" / "spannplatte_z.zeichnung.json").rename(g.ordner / "zeichnung" / "zeichnung.json")
    with pytest.raises(ZeichnungFehler) as e:
        zp.zeichnung_pruefen(bg.teil, leser=lambda s, r: None)
    assert _code(e) == "ZEICHNUNG_UEBERGABE_FEHLT"


# --- durchlauf --zeichnung --------------------------------------------------------------------------------------------

@pytest.fixture
def zschritte(bg, monkeypatch):
    import swki.compiler.bauen as cb

    schritte = []
    monkeypatch.setattr(cb, "_bauen", lambda a: schritte.append("bauen") or {"lauf": 9})
    monkeypatch.setattr(z, "zeichnen", lambda s, lauf=None: schritte.append(f"zeichnen {lauf}") or {"pdf": "a.pdf"})
    monkeypatch.setattr(zp, "zeichnung_pruefen", lambda s, lauf=None, leser=None: schritte.append(f"zpruefen {lauf}") or {
        "bestanden": True, "maengel": [], "lauf": lauf, "pdf": "a.pdf", "ist": {"sha256_slddrw": "abc"}})
    return schritte


def test_durchlauf_zeichnung_fuer_teil_aus_baugruppe(bg, zschritte):
    bg.lauf(1)
    erg = d.durchlauf(bg.teil, zeichnung=True)
    assert zschritte == ["zeichnen 1", "zpruefen 1"]
    assert erg["schritt"] == "fertig" and erg["lauf"] == 1 and erg["baugruppe"] == "vorrichtung.yaml"
    auftrag = erg["zeichnungspruefer_auftrag"]
    assert "spannplatte_z.freigegeben.yaml" in auftrag and "spannplatte_z.lauf-1.zeichnung.pruefbericht.json" in auftrag
    assert "deckel.freigegeben.yaml" not in auftrag and "vorrichtung.freigegeben.yaml" not in auftrag
    assert "spannplatte_z.lauf-1.zeichnungspruefer.json" in erg["naechstes"]


def test_durchlauf_zeichnung_ohne_bestandenen_baugruppen_lauf_baut_kein_teil(bg, zschritte):
    bg.lauf(1, pruefer=None)
    erg = d.durchlauf(bg.teil, zeichnung=True)
    assert zschritte == []
    assert erg["schritt"] == "zeichnen" and erg["code"] == "ZEICHNUNG_LAUF_NICHT_BESTANDEN"
    assert "vorrichtung.yaml" in erg["naechstes"]


def test_durchlauf_zeichnung_nach_neufreigabe_des_teils_zeichnet_nicht(bg, zschritte):
    bg.lauf(1)
    _deckel_neu_freigegeben(bg)
    erg = d.durchlauf(bg.deckel, zeichnung=True)
    assert zschritte == [] and erg["code"] == "ZEICHNUNG_LAUF_NICHT_BESTANDEN" and "neu freigegeben" in erg["fehler"]


def test_durchlauf_zeichnung_teil_in_keinem_lauf(bg, zschritte):
    bg.lauf(1, teile=("deckel.yaml",))
    erg = d.durchlauf(bg.teil, zeichnung=True)
    assert zschritte == [] and erg["schritt"] == "zeichnen" and erg["code"] == "TEIL_NICHT_IM_LAUF"


# --- status und bericht -----------------------------------------------------------------------------------------------

def test_status_eines_teils_nach_neufreigabe_nicht_bestanden(bg):
    bg.lauf(1)
    _deckel_neu_freigegeben(bg)
    st = befehle.status(bg.deckel)
    assert st["empfehlung"] == "baugruppe" and "neu freigegeben" in st["text"]


def test_status_eines_entfernten_teils_nimmt_den_alten_lauf_nicht(bg):
    import yaml

    bg.lauf(1)
    spec = yaml.safe_load(bg.bg.read_text(encoding="utf-8"))
    spec["komponenten"] = [k for k in spec["komponenten"] if k["id"] != "deckel"]
    spec["verknuepfungen"] = []
    bg.bg.write_text(yaml.safe_dump(spec, allow_unicode=True, sort_keys=False), encoding="utf-8")
    st = befehle.status(bg.deckel)
    assert st["empfehlung"] == "baugruppe" and "nicht mehr" in st["text"]


def test_status_bei_mehrdeutigem_lauf_nennt_den_fehler(bg, monkeypatch):
    """Review Teillauf I2: TEIL_LAUF_MEHRDEUTIG wird nicht zu „noch kein Lauf“/Erstbau."""
    bg.lauf(1)
    zweite = bg.ordner / "zweite.yaml"
    zweite.write_text(bg.bg.read_text(encoding="utf-8"), encoding="utf-8")
    lauf_datei(zweite, 1, "protokoll").write_text(lauf_datei(bg.bg, 1, "protokoll").read_text(encoding="utf-8"),
                                                  encoding="utf-8")
    st = befehle.status(bg.teil)
    assert st["empfehlung"] == "fehler" and st["code"] == "TEIL_LAUF_MEHRDEUTIG" and "zweite.yaml" in st["text"]
    assert st["laeufe"] == []
    monkeypatch.setattr(befehle, "_compiler_aenderungen", lambda seit: [])
    with pytest.raises(tl.TeilLaufFehler) as e:
        befehle.bericht(bg.teil)
    assert _code(e) == "TEIL_LAUF_MEHRDEUTIG"


def test_status_ohne_lauf_der_baugruppe_ist_kein_erstbau(bg, monkeypatch):
    st = befehle.status(bg.teil)
    assert st["empfehlung"] == "baugruppe" and st["baugruppe"] == "vorrichtung.yaml" and st["laeufe"] == []
    assert "vorrichtung.yaml" in st["text"] and "noch kein Lauf" in st["text"]
    monkeypatch.setattr(befehle, "_compiler_aenderungen", lambda seit: [])
    with pytest.raises(z.SwkiFehler) as e:
        befehle.bericht(bg.teil)
    assert "vorrichtung.yaml" in str(e.value)


def test_status_eines_teils_aus_baugruppe(bg):
    bg.lauf(1)
    st = befehle.status(bg.teil)
    assert st["baugruppe"] == "vorrichtung.yaml" and [x["lauf"] for x in st["laeufe"]] == [1]
    assert st["empfehlung"] == "bestanden"
    bg.lauf(2, pruefer=None)
    st = befehle.status(bg.teil)
    assert st["empfehlung"] == "baugruppe" and "vorrichtung.yaml" in st["text"]


def _zeichnung_geprueft(bg, g, bestanden=True):
    sha = _sha(g.drw.read_bytes())
    lauf_datei(bg.teil, 1, "zeichnung.pruefbericht").write_text(json.dumps(
        {"bestanden": bestanden, "maengel": [], "zeichnung": str(g.drw), "pdf": None,
         "ist": {"sha256_slddrw": sha}, "kopf": {"ok": True, "meldungen": []}}), encoding="utf-8")
    lauf_datei(bg.teil, 1, "zeichnungspruefer").write_text(json.dumps(
        {"bestanden": True, "maengel": [], "sha256_slddrw": sha}), encoding="utf-8")


def test_bericht_eines_teils_aus_baugruppe_ueberschreibt_den_baugruppen_bericht_nicht(bg, monkeypatch):
    monkeypatch.setattr(befehle, "_compiler_aenderungen", lambda seit: [])
    bg.lauf(1)
    _zeichnung_geprueft(bg, _gezeichnet(bg))
    (bg.ordner / "bericht.md").write_text("Bericht der Baugruppe", encoding="utf-8")
    erg = befehle.bericht(bg.teil)
    assert Path(erg["bericht"]).name == "spannplatte_z.bericht.md" and erg["zeichnung"] == "geprueft"
    assert (bg.ordner / "bericht.md").read_text(encoding="utf-8") == "Bericht der Baugruppe"
    text = Path(erg["bericht"]).read_text(encoding="utf-8")
    assert "## Zeichnung (letzter Lauf)" in text and "vorrichtung.yaml" in text


def test_bericht_eines_teils_ohne_pruefbericht_der_zeichnung(bg, monkeypatch):
    monkeypatch.setattr(befehle, "_compiler_aenderungen", lambda seit: [])
    bg.lauf(1)
    _gezeichnet(bg)
    assert befehle.bericht(bg.teil)["zeichnung"] == "ungeprueft"
    assert befehle.bericht(bg.deckel).get("zeichnung") is None      # die Zeichnung der Platte ist nicht die des Deckels


def test_bericht_der_baugruppe_meldet_keine_zeichnung_ihrer_teile(bg, monkeypatch):
    monkeypatch.setattr(befehle, "_compiler_aenderungen", lambda seit: [])
    bg.lauf(1)
    _gezeichnet(bg)
    erg = befehle.bericht(bg.bg)
    assert "zeichnung" not in erg
    assert "ZEICHNUNG_PRUEFBERICHT_FEHLT" not in (bg.ordner / "bericht.md").read_text(encoding="utf-8")


def test_bericht_bei_unlesbarer_baugruppe_ueberschreibt_den_baugruppen_bericht_nicht(bg, monkeypatch):
    """Ist die einzige Baugruppen-YAML unlesbar, gibt es keinen Kandidaten: `bericht` bricht ab (TEIL_LAUF_SPEC_UNLESBAR),
    statt als Einzelteil `bericht.md` der Baugruppe zu überschreiben."""
    monkeypatch.setattr(befehle, "_compiler_aenderungen", lambda seit: [])
    bg.lauf(1)
    (bg.ordner / "bericht.md").write_text("Bericht der Baugruppe", encoding="utf-8")
    bg.bg.write_text("art: [baugruppe\n", encoding="utf-8")
    assert befehle.status(bg.teil)["code"] == "TEIL_LAUF_SPEC_UNLESBAR"
    with pytest.raises(tl.TeilLaufFehler) as e:
        befehle.bericht(bg.teil)
    assert _code(e) == "TEIL_LAUF_SPEC_UNLESBAR" and "vorrichtung.yaml" in str(e.value)
    assert (bg.ordner / "bericht.md").read_text(encoding="utf-8") == "Bericht der Baugruppe"
