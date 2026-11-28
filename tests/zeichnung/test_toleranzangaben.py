"""Zeichnungsableitung Z1.3 Stufe 4 Task 1: Texte und Werte der Anforderungen."""

from pathlib import Path

import yaml

from swki.zeichnung.toleranzangaben import (FormLage, Toleranz, behandlungstext, form_lage_angaben, halbzeugtext,
                                            rauheitstext, sammelangaben, toleranz_aus, toleranztext)

REF = Path(__file__).parents[1] / "referenz"


def _lade(pfad: str) -> dict:
    return yaml.safe_load((REF / pfad).read_text(encoding="utf-8"))


def test_toleranztext():
    assert toleranztext(Toleranz("H7", None, None, True)) == "H7 Ⓔ"
    assert toleranztext(Toleranz(None, 0.02, -0.02, False)) == "±0,02"
    assert toleranztext(Toleranz(None, 0.1, -0.05, False)) == "+0,1/−0,05"
    assert toleranz_aus(None, None, False) is None


def test_toleranz_aus():
    assert toleranz_aus("H7", None, False) == Toleranz("H7", None, None, False)
    assert toleranz_aus(None, {"oben": 0.1, "unten": -0.05}, True) == Toleranz(None, 0.1, -0.05, True)


def test_rauheit_und_formlage():
    assert rauheitstext({"Ra": 0.8}) == "Ra 0,8" and rauheitstext({"Rz": 6.3}) == "Rz 6,3"
    fl, meld = form_lage_angaben("t1", [{"art": "parallelitaet", "wert": 0.05, "bezug": ["A"]}])
    assert fl == [FormLage("t1", "parallelitaet", "<IGTOL-PARA>", "0,05", ("A",), False)] and meld == []


def test_formlage_it_ohne_tabelle():
    fl, meld = form_lage_angaben("f1", [{"art": "rundheit", "it": 4}])
    assert fl == [] and meld == ["FORM_LAGE_IT_OHNE_TABELLE: f1 rundheit IT4 – keine ISO-286-Tabelle"]


def test_behandlung_kurzform():
    """Nutzer 28.11.2026 „Lieber kürzer schreiben“: Verfahren als Substantiv („Einsatzhärten“, nicht „einsatzgehärtet
    und angelassen“), Härte ohne Klammern, CHD ohne „=“, „mm“ und „/0“, Grenzhärte 550 HV1 (Regelfall) weggelassen."""
    b = {"art": "einsatzhaerten", "haerte": {"wert": 60, "plus": 2, "minus": 2, "verfahren": "HRC"},
         "tiefe": {"art": "CHD", "wert": 0.8, "plus": 0.4, "minus": 0, "grenzhaerte": "550 HV1"}, "zustand": "fertigteil"}
    assert behandlungstext(b) == "Einsatzhärten, 60 ± 2 HRC, CHD 0,8 +0,4"
    assert behandlungstext({"art": "bruenieren"}) == "Brünieren"


def test_behandlung_varianten():
    assert behandlungstext({"art": "haerten", "haerte": {"wert": 58, "verfahren": "HRC"}}) == "Härten, ≥ 58 HRC"
    assert behandlungstext({"art": "haerten", "haerte": {"wert": 58, "plus": 2, "minus": 1, "verfahren": "HRC"}}) \
        == "Härten, 58 +2/−1 HRC"
    assert behandlungstext({"art": "haerten_anlassen", "haerte": {"wert": 58, "plus": 4, "verfahren": "HRC"}}) \
        == "Härten + Anlassen, 58 +4 HRC"
    assert behandlungstext({"art": "nitrieren", "zustand": "vor_schleifen"}) == "Nitrieren, vor dem Schleifen"
    assert behandlungstext({"art": "verzinken", "schicht": {"norm": "ISO 2081", "bezeichnung": "Fe//Zn8"}}) \
        == "Verzinken ISO 2081 Fe//Zn8"


def test_behandlung_temperatur_und_dauer_nur_aus_der_spec():
    """Temperatur und Dauer in Klammern nur, wenn die Spec sie nennt (Nutzer 28.11.2026); nie erfunden."""
    b = {"art": "einsatzhaerten", "temperatur": 930, "dauer": 4}
    assert behandlungstext(b) == "Einsatzhärten (930 °C, 4 h)"
    assert behandlungstext({"art": "vergueten", "temperatur": 850}) == "Vergüten (850 °C)"
    assert behandlungstext({"art": "nitrieren", "dauer": 0.5}) == "Nitrieren (0,5 h)"
    assert behandlungstext({"art": "einsatzhaerten"}) == "Einsatzhärten"
    assert behandlungstext({**b, "zustand": "vor_schleifen"}) == "Einsatzhärten (930 °C, 4 h), vor dem Schleifen"


def test_haertetiefe_kurz_und_grenzhaerte_nur_ausser_regelfall():
    def tiefe(**t):
        return behandlungstext({"art": "einsatzhaerten", "tiefe": {"art": "CHD", "wert": 0.8, **t}})
    assert tiefe() == "Einsatzhärten, CHD 0,8"
    assert tiefe(plus=0.4, minus=0, grenzhaerte="550HV1") == "Einsatzhärten, CHD 0,8 +0,4"   # Regelfall, ohne Leerzeichen
    assert tiefe(plus=0.4, minus=0.1) == "Einsatzhärten, CHD 0,8 +0,4/−0,1"   # ein Minus ≠ 0 bleibt sichtbar
    assert tiefe(minus=0.2) == "Einsatzhärten, CHD 0,8 0/−0,2"
    assert tiefe(plus=0.1, minus=0.1) == "Einsatzhärten, CHD 0,8 ± 0,1"
    assert tiefe(plus=0.4, grenzhaerte="600 HV3") == "Einsatzhärten, CHD 0,8 +0,4 (600 HV3)"   # weicht ab: steht da
    # Regelfall gilt nur für CHD: bei NHD/SHD bleibt jede Grenzhärte stehen
    assert behandlungstext({"art": "nitrieren", "tiefe": {"art": "NHD", "wert": 0.2, "grenzhaerte": "550 HV1"}}) \
        == "Nitrieren, NHD 0,2 (550 HV1)"


def test_halbzeug():
    assert halbzeugtext({"art": "flach", "norm": "EN 10058", "masse": "120 x 20"}) == "Halbzeug: Flach EN 10058 – 120 × 20"
    assert halbzeugtext({"art": "rund", "norm": "EN 10060", "masse": "55", "toleranz": "h11", "zustand": "blank"}) \
        == "Halbzeug: Rund EN 10060 – 55, h11, blank"


def test_sammelangaben_reihenfolge():
    spec = _lade("zeichnung/buchse_z.yaml")
    assert sammelangaben(spec) == [
        "Allgemeintoleranzen ISO 2768-m:1989", "Tolerierung ISO 8015:2011", "Kanten ISO 13715 −0,1 … −0,3",
        "Zeichnung maßgebend",
        "Einsatzhärten, 60 ± 2 HRC, CHD 0,8 +0,4",
        "Halbzeug: Rund EN 10060 – 55"]
    assert sammelangaben(_lade("stil/spannplatte.yaml"))[:4] == sammelangaben(spec)[:4]


def test_toleranz_aus_ausdruck():
    assert toleranz_aus(None, {"oben": "=T/2", "unten": "=-T/2"}, False, {"T": 0.04}) == Toleranz(None, 0.02, -0.02, False)


def test_position_und_koaxialitaet_nicht_unterstuetzt():
    """Gesamtreview M2: Position und Koaxialität brauchen Ø-Toleranzzone und theoretisch exakte Maße, die der Rahmen
    (nur „zahl(wert)“) nicht trägt – Meldung, der Eintrag bleibt im Plan (die Übergabe ändert sich nicht)."""
    fl, meld = form_lage_angaben("b1", [{"art": "position", "wert": 0.1, "bezug": ["A", "B"]},
                                        {"art": "koaxialitaet", "wert": 0.02, "bezug": ["A"]},
                                        {"art": "ebenheit", "wert": 0.02}])
    assert [f.art for f in fl] == ["position", "koaxialitaet", "ebenheit"]
    assert [m.split(" – ")[0] for m in meld] == ["FORM_LAGE_NICHT_UNTERSTUETZT: b1 position 0,1",
                                                  "FORM_LAGE_NICHT_UNTERSTUETZT: b1 koaxialitaet 0,02"]
