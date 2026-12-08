"""Lesbarkeit aus der Rückleser-Geometrie (Plan 2026-12-05 Task 7, Design §5.1/§5.4): Kreuzungen, Schnittlinie, Körper,
Beschriftung, außerhalb. Die Geometrie ist den Befunden der Zeichnungsprüfer vom 04./05.12.2026 nachgebaut (Kamerahalter,
Seitenansicht; Blatt-mm, A3 quer, Zeichenfeld 20…410 × 10…287)."""

import math
from dataclasses import replace
from pathlib import Path

import pytest
import yaml

from swki.zeichnung import pruefen
from swki.zeichnung.ist import Ist, IstAngabe, IstAnsicht, IstMass
from swki.zeichnung.pruefen import lesbarkeit_geometrie, pruefe_lesbarkeit, soll_luecken
from swki.zeichnung.regeln import lade_regeln
from tests.zeichnung.ist_bau import ist_toleranz

REGELN = lade_regeln()
SEITE = "Seitenansicht"
# Körper der Seitenansicht: Rechteck 100…160 × 100…140
KOERPER = (((100, 100), (160, 100)), ((160, 100), (160, 140)), ((160, 140), (100, 140)), ((100, 140), (100, 100)))


def _box(kanten):
    xs = [p[0] for k in kanten for p in k]
    ys = [p[1] for k in kanten for p in k]
    return (min(xs), min(ys), max(xs), max(ys)) if kanten else None


def mass(name, wert, masslinie, hilfslinien=(), zahl=None, pfeile=None, art="laenge", ansicht=SEITE):
    """Maß mit gelesener Geometrie; Zahlkasten ohne Angabe 1 mm über der Mitte der ersten Maßlinie."""
    if zahl is None:
        (ax, ay), (bx, by) = masslinie[0]
        mx, my = (ax + bx) / 2, (ay + by) / 2
        zahl = (mx - 3, my + 1, mx + 3, my + 4) if abs(by - ay) < abs(bx - ax) else (mx - 4, my - 3, mx - 1, my + 3)
    return IstMass(name, ansicht, art, wert, "", "", False, ist_toleranz(None), "h" if art == "laenge" else None, None,
                   False, hilfslinien=tuple(hilfslinien) if art == "laenge" else None, zahl=zahl,
                   masslinie=tuple(masslinie), pfeile=pfeile)


def ansicht(name=SEITE, kanten=KOERPER, art="ansicht", beschriftung=None, schnittlinie=None, lage=None):
    return IstAnsicht(name, None, art, "1:1", beschriftung, koerper=_box(kanten), kanten=tuple(kanten),
                      schnittlinie=schnittlinie, beschriftung_lage=lage)


def angabe(text, hinweislinien=(), rechteck=(60, 124, 84, 128), art="hinweis", ansicht=SEITE):
    return IstAngabe(art, ansicht, text, None, None, (), hinweislinien=tuple(hinweislinien), rechteck=rechteck)


def ist(masse=(), angaben=(), ansichten=None, meldungen=()):
    return Ist("A3quer", "1:1", tuple(ansichten or (ansicht(),)), tuple(masse), tuple(angaben), meldungen=meldungen)


# Maß 38,50 über der Seitenansicht: Hilfslinien 1 mm über dem Körper bis 2 mm über die Maßlinie
M38 = mass("38,50", 38.5, [((100, 150), (138.5, 150))],
           [((100, 141), (100, 152)), ((138.5, 141), (138.5, 152))], pfeile=((100, 150), (138.5, 150)))
# Maß 16,35 rechts neben der Seitenansicht (senkrecht)
M16 = mass("16,35", 16.35, [((170, 100), (170, 116.35))],
           [((161, 100), (172, 100)), ((161, 116.35), (172, 116.35))], pfeile=((170, 100), (170, 116.35)))
# Bohrungsangabe mit Hinweislinie von der Bohrung nach links aus der Ansicht
BOHRUNG = angabe("3 × Ø3,4", [((120, 120), (85, 125), (84, 125))])


def _arten(befunde):
    return sorted(b["merkmal"] for b in befunde)


@pytest.fixture
def scharf(monkeypatch):
    monkeypatch.setattr(pruefen, "Z_LES_2_SCHARF", True)


@pytest.fixture
def pdf(monkeypatch, tmp_path):
    monkeypatch.setattr(pruefen, "pruefe_pdf", lambda pdf, ausschluss=None, **kw: [])
    p = tmp_path / "z.pdf"
    p.write_bytes(b"%PDF")
    return p


# --- je Befundart -------------------------------------------------------------------------------------------------

def test_sauber_kein_befund_alle_teilpruefungen_gelaufen():
    schnitt = ansicht("Schnitt A-A", [((250, 100), (300, 100)), ((300, 100), (300, 140)), ((300, 140), (250, 140)),
                                      ((250, 140), (250, 100))], "schnitt", "A-A", ((130, 95), (130, 145)),
                      (260, 90, 290, 95))
    befunde, gruende = lesbarkeit_geometrie(ist([M38, M16], [BOHRUNG], [ansicht(), schnitt]), REGELN, None)
    assert befunde == [] and gruende == []


def test_hinweislinie_durch_pfeil_16_35(scharf):
    """Prüfer 05.12. (Kamerahalter, Seitenansicht): die Hinweislinie von „3 × Ø3,4“ lief durch die Pfeilspitze der
    16,35 und kreuzte die Hilfslinie der 38,50."""
    m16 = mass("16,35", 16.35, [((132.5, 118.65), (132.5, 135))],
               [((125, 118.65), (134.5, 118.65)), ((125, 135), (134.5, 135))], pfeile=((132.5, 118.65), (132.5, 135)))
    bohrung = angabe("3 × Ø3,4", [((120, 120), (145, 150), (150, 150))], rechteck=(150, 149, 170, 153))
    befunde, _ = lesbarkeit_geometrie(ist([M38, m16], [bohrung]), REGELN, None)
    hk = [b for b in befunde if b["merkmal"] == "hinweislinie_kreuzt"]
    assert len(hk) == 1 and hk[0]["regel"] == "Z-LES-2"
    zu16 = hk[0]["text"]
    assert "3 × Ø3,4" in zu16 and "16,35" in zu16 and "Pfeilspitze" in zu16 and SEITE in zu16
    # Hinweislinie über eine Hilfslinie: Hinweis (Nutzer 06.12.2026, LochbildZ)
    hh = [b for b in befunde if b["merkmal"] == "hinweislinie_kreuzt_hilfslinie"]
    assert all(b["regel"] == "Z-LES-1" and "Pfeilspitze" not in b["text"] for b in hh)
    assert sorted(b["text"].split(" kreuzt ")[1].split(" (")[0] for b in hh) == ["16,35", "38,50"]


def test_hinweislinie_durch_pfeilspitze_allein():
    """Nur die Pfeilspitze (Maßlinie endet dort, keine Hilfslinie): `kreuzen` sieht einen Stoß, der Pfeil zählt."""
    d = mass("Ø10", 10, [((122.5, 135), (132.5, 135))], art="durchmesser", pfeile=((132.5, 135),))
    bohrung = angabe("3 × Ø3,4", [((120, 120), (145, 150), (150, 150))], rechteck=(150, 149, 170, 153))
    befunde, _ = lesbarkeit_geometrie(ist([d], [bohrung]), REGELN, None)
    assert _arten(befunde) == ["hinweislinie_kreuzt"] and "Pfeilspitze" in befunde[0]["text"]
    ohne_pfeile = mass("Ø10", 10, [((122.5, 135), (132.5, 135))], art="durchmesser")   # Rückfall: Enden der Maßlinie
    befunde, _ = lesbarkeit_geometrie(ist([ohne_pfeile], [bohrung]), REGELN, None)
    assert _arten(befunde) == ["hinweislinie_kreuzt"]


def test_hinweislinien_kreuzen_sich():
    a = angabe("A", [((110, 110), (90, 130))], rechteck=(70, 129, 89, 133))
    b = angabe("B", [((110, 130), (90, 110))], rechteck=(70, 106, 89, 110))
    befunde, _ = lesbarkeit_geometrie(ist([], [a, b]), REGELN, None)
    assert _arten(befunde) == ["hinweislinie_kreuzt"] and "„A“" in befunde[0]["text"] and "„B“" in befunde[0]["text"]


def _koerper_stufe(unten=()):
    """Seitenansicht mit einer Absatzkante bei y = 130; `unten`: weitere Kanten unter dem Körper."""
    return ansicht(kanten=KOERPER + (((100, 130), (160, 130)),) + tuple(unten))


def _vom_langloch(name, wert, x0):
    """Maß über dem Körper, Hilfslinien vom Langloch an der Unterkante (y = 100) nach oben bis über die Maßlinie."""
    x1 = x0 + wert
    return mass(name, wert, [((x0, 150), (x1, 150))], [((x0, 100), (x0, 152)), ((x1, 100), (x1, 152))])


def test_hilfslinien_durch_koerper_5_50_17_00(scharf):
    """Prüfer 05.12.: Hilfslinien der 5,50 und 17,00 liefen vom Langloch nach oben durch zwei Körperkanten; auf der
    Gegenseite kreuzten sie keine."""
    masse = [_vom_langloch("5,50", 5.5, 110), _vom_langloch("17,00", 17.0, 120)]
    befunde, _ = lesbarkeit_geometrie(ist(masse, ansichten=[_koerper_stufe()]), REGELN, None)
    assert _arten(befunde) == ["hilfslinie_durch_koerper"] * 2
    assert all(b["regel"] == "Z-LES-2" for b in befunde)
    assert any("5,50" in b["text"] and SEITE in b["text"] for b in befunde)
    # gleiche Lage, aber auch unten zwei Kanten: unvermeidbar, kein Befund
    unten = (((100, 95), (160, 95)), ((100, 90), (160, 90)))
    befunde, _ = lesbarkeit_geometrie(ist(masse, ansichten=[_koerper_stufe(unten)]), REGELN, None)
    assert befunde == []


def test_masslinie_kreuzt_hilfslinie_10_50(scharf):
    """Prüfer 05.12.: die Maßlinie der 10,50 schnitt die Hilfslinie der 38,50 – Z-LES-1 (oft unvermeidbar), auch
    scharf."""
    m10 = mass("10,50", 10.5, [((130, 145), (140.5, 145))], [((130, 141), (130, 147)), ((140.5, 141), (140.5, 147))],
               zahl=(118, 145.5, 126, 148))
    befunde, _ = lesbarkeit_geometrie(ist([M38, m10]), REGELN, None)
    assert _arten(befunde) == ["hilfslinie_kreuzt"] and befunde[0]["regel"] == "Z-LES-1"
    assert "38,50" in befunde[0]["text"] and "10,50" in befunde[0]["text"]


def _mit_schnitt(schnittlinie):
    schnitt = ansicht("Schnitt A-A", [((250, 100), (300, 100)), ((300, 100), (300, 140))], "schnitt", "A-A",
                      schnittlinie, (260, 90, 290, 95))
    return [ansicht(), schnitt]


M30 = mass("30,00", 30.0, [((110, 150), (140, 150))], [((110, 105), (110, 152)), ((140, 105), (140, 152))])


def test_hilfslinie_30_kreuzt_schnittkennzeichnung(scharf):
    """Prüfer 04.12.: die Hilfslinie der 30,00 querte die Schnittlinie A (Z-LES-1); läge sie auf ihr, Z-LES-2."""
    befunde, _ = lesbarkeit_geometrie(ist([M30], ansichten=_mit_schnitt(((95, 120), (165, 120)))), REGELN, None)
    assert _arten(befunde) == ["kreuzt_schnittlinie"] and befunde[0]["regel"] == "Z-LES-1"
    assert "30,00" in befunde[0]["text"] and "A-A" in befunde[0]["text"]
    # 3 mm der Hilfslinie (x = 110, y 105…108) liegen auf der Schnittlinie
    befunde, _ = lesbarkeit_geometrie(ist([M30], ansichten=_mit_schnitt(((90, 108), (110, 108), (110, 95)))),
                                      REGELN, None)
    assert _arten(befunde) == ["linie_auf_schnittlinie"] and befunde[0]["regel"] == "Z-LES-2"


def test_beschriftung_schnitt_a_a_ueberdeckt(scharf):
    """Prüfer 05.12.: „SCHNITT A-A“ überdeckte eine Maßzahl."""
    m = mass("12,00", 12.0, [((130, 70), (142, 70))], [((130, 60), (130, 72)), ((142, 60), (142, 72))],
             zahl=(140, 82, 148, 86))
    ansichten = [ansicht(), ansicht("Schnitt A-A", KOERPER, "schnitt", "A-A", ((95, 120), (99, 120)),
                                    (120, 80, 145, 85))]
    befunde, gruende = lesbarkeit_geometrie(ist([m], ansichten=ansichten), REGELN, None)
    assert _arten(befunde) == ["beschriftung_ueberdeckt"] and "12,00" in befunde[0]["text"]
    assert befunde[0]["regel"] == "Z-LES-2"
    assert "A-A" in befunde[0]["text"] and gruende == []


def test_beschriftung_lage_aus_pdf():
    """Rückfall (§5.4): Rechteck der Beschriftung aus dem PDF über ihren Text; ohne PDF-Treffer entfällt die
    Teilprüfung mit Grund."""
    m = mass("12,00", 12.0, [((130, 70), (142, 70))], [((130, 60), (130, 72)), ((142, 60), (142, 72))],
             zahl=(140, 82, 148, 86))
    ansichten = [ansicht(), ansicht("Schnitt A-A", KOERPER, "schnitt", "A-A", ((95, 120), (99, 120)))]
    befunde, gruende = lesbarkeit_geometrie(ist([m], ansichten=ansichten), REGELN,
                                            [("SCHNITT A-A", (120, 80, 145, 85)), ("12,00", (140, 82, 148, 86))])
    assert _arten(befunde) == ["beschriftung_ueberdeckt"] and gruende == []
    befunde, gruende = lesbarkeit_geometrie(ist([m], ansichten=ansichten), REGELN, None)
    assert befunde == [] and len(gruende) == 1 and gruende[0].startswith("beschriftung_ueberdeckt")


def test_masslinien_kreuzen(scharf):
    x = mass("40,00", 40.0, [((100, 150), (140, 150))], [((100, 141), (100, 152)), ((140, 141), (140, 152))])
    y = mass("10,00", 10.0, [((120, 145), (120, 155))], [((110, 145), (122, 145)), ((110, 155), (122, 155))],
             zahl=(122, 147, 126, 153))
    befunde, _ = lesbarkeit_geometrie(ist([x, y]), REGELN, None)
    assert _arten(befunde) == ["masslinie_kreuzt_masslinie"] and befunde[0]["regel"] == "Z-LES-2"
    assert "40,00" in befunde[0]["text"] and "10,00" in befunde[0]["text"]


def test_ausserhalb_aus_zahl(scharf):
    """Zahlkasten außerhalb des Zeichenfelds (`blatt.zeichenfeld`) oder im Schriftfeld; Angabe außerhalb."""
    m = mass("12,00", 12.0, [((395, 150), (407, 150))], [((395, 141), (395, 152)), ((407, 141), (407, 152))],
             zahl=(405, 151, 415, 155))
    befunde, gruende = lesbarkeit_geometrie(ist([m], ansichten=[ansicht()]), REGELN, None)
    assert _arten(befunde) == ["ausserhalb"] and "12,00" in befunde[0]["text"] and gruende == []
    assert befunde[0]["regel"] == "Z-LES-2"
    im_schriftfeld = mass("13,00", 13.0, [((395, 20), (408, 20))], zahl=(398, 20, 404, 24))
    assert _arten(lesbarkeit_geometrie(ist([im_schriftfeld]), REGELN, None)[0]) == ["ausserhalb"]
    draussen = angabe("Rz 6,3", [((120, 120), (100, 5))], rechteck=(90, 2, 110, 6))
    assert _arten(lesbarkeit_geometrie(ist([], [draussen]), REGELN, None)[0]) == ["ausserhalb"]


# --- Berührung ist keine Kreuzung (Review Focus 3) -----------------------------------------------------------------

def test_beruehrung_kein_befund():
    """Zwei Maße teilen eine Hilfslinie (Kettenmaß), eine Hilfslinie endet an einer fremden Maßlinie, eine Hinweislinie
    endet an einer Kante: kein Befund."""
    kette = mass("11,50", 11.5, [((138.5, 150), (150, 150))], [((138.5, 141), (138.5, 152)), ((150, 141), (150, 152))],
                 zahl=(141, 151, 147, 154))
    v = mass("40,00", 40.0, [((170, 100), (170, 140))], [((161, 100), (172, 100)), ((161, 140), (172, 140))])
    w = mass("10,00", 10.0, [((168, 120), (168, 130))], [((161, 120), (170, 120)), ((161, 130), (170, 130))],
             zahl=(163, 122, 167, 128))
    an_kante = angabe("R2", [((80, 160), (100, 130))], rechteck=(60, 159, 79, 163))
    befunde, gruende = lesbarkeit_geometrie(ist([M38, kette, v, w], [an_kante]), REGELN, None)
    assert befunde == [] and gruende == []


# --- fehlende Rückleserdaten (Review Focus 4) ----------------------------------------------------------------------

def test_ohne_schnittlinie_nur_schnittpruefungen_entfallen():
    x = mass("40,00", 40.0, [((100, 150), (140, 150))], [((100, 141), (100, 152)), ((140, 141), (140, 152))])
    y = mass("10,00", 10.0, [((120, 145), (120, 155))], [((110, 145), (122, 145)), ((110, 155), (122, 155))],
             zahl=(122, 147, 126, 153))
    befunde, gruende = lesbarkeit_geometrie(ist([x, y], ansichten=_mit_schnitt(None)), REGELN, None)
    assert _arten(befunde) == ["masslinie_kreuzt_masslinie"]          # die übrigen laufen
    # nur, was die Schnittlinie braucht (auch die Beschriftung prüft gegen sie)
    assert sorted(g.split(" ", 1)[0] for g in gruende) == ["beschriftung_ueberdeckt", "kreuzt_schnittlinie",
                                                           "linie_auf_schnittlinie"]
    assert all("Schnittlinie" in g and "Schnitt A-A" in g for g in gruende)


def test_ohne_schnittansicht_keine_schnittlinie_noetig():
    befunde, gruende = lesbarkeit_geometrie(ist([M38], ansichten=[ansicht(schnittlinie=None)]), REGELN, None)
    assert befunde == [] and gruende == []


def test_alter_bericht_ohne_geometrie_alle_teilpruefungen_mit_grund():
    alt = Ist("A3quer", "1:1", (IstAnsicht(SEITE, None, "ansicht", "1:1", None),),
              (IstMass("D1", SEITE, "laenge", 10.0, "", "", False, ist_toleranz(None), "h", None, False),),
              (IstAngabe("hinweis", SEITE, "3 × Ø3,4", None, None, ()),))
    befunde, gruende = lesbarkeit_geometrie(alt, REGELN, None)
    arten = {g.split(" ", 1)[0] for g in gruende}
    assert befunde == [] and arten >= {"masslinie_kreuzt_masslinie", "hinweislinie_kreuzt", "hilfslinie_durch_koerper",
                                       "ausserhalb", "hilfslinie_kreuzt", "hilfslinie_in_fremder_ansicht"}


def test_schraffur_ungelesen_ist_grund():
    befunde, gruende = lesbarkeit_geometrie(ist([M38], meldungen=("SCHRAFFUR_UNGELESEN: Schnitt A-A – Fläche",)),
                                            REGELN, None)
    assert [g.split(" ", 1)[0] for g in gruende] == ["hilfslinie_durch_schraffur"]


# --- Stand in pruefe_lesbarkeit -------------------------------------------------------------------------------------

def _kreuzende():
    x = mass("40,00", 40.0, [((100, 150), (140, 150))], [((100, 141), (100, 152)), ((140, 141), (140, 152))])
    y = mass("10,00", 10.0, [((120, 145), (120, 155))], [((110, 145), (122, 145)), ((110, 155), (122, 155))],
             zahl=(122, 147, 126, 153))
    return ist([x, y])


def test_ohne_pdf_geometrie_befunde_trotzdem(monkeypatch):
    """Review Focus 2: ohne PDF ist Z-LES-2 nicht gelaufen, die Geometrie-Befunde stehen trotzdem im Bericht."""
    monkeypatch.setattr(pruefen, "Z_LES_2_SCHARF", False)   # Berichtsmodus ausdrücklich (Task 12; Befund ist dort Z-LES-1)
    p = pruefe_lesbarkeit(None, "A3quer", REGELN, ist=_kreuzende())
    assert p["stand"]["Z-LES-2"] is None and p["ok"] is None
    assert [m["merkmal"] for m in p["maengel"]] == ["masslinie_kreuzt_masslinie"] and "kein PDF" in p["hinweis"]


def test_ohne_pdf_scharf_befund_entschieden(scharf):
    p = pruefe_lesbarkeit(None, "A3quer", REGELN, ist=_kreuzende())
    assert p["ok"] is False and p["stand"]["Z-LES-2"] is False
    p = pruefe_lesbarkeit(None, "A3quer", REGELN, ist=ist([M38]))
    assert p["ok"] is None and p["stand"]["Z-LES-2"] is None


def test_eine_teilpruefung_fehlt_stand_none(scharf, pdf):
    ohne = ist([replace(M38, masslinie=None), replace(M16, masslinie=None)])
    p = pruefe_lesbarkeit(pdf, "A3quer", REGELN, ist=ohne)
    assert p["stand"]["Z-LES-2"] is None and p["ok"] is None
    assert "masslinie_kreuzt_masslinie" in p["hinweis"]


def test_scharf_alles_gelesen_stand_true(scharf, pdf):
    """Scharf, PDF und alle Rückleserdaten da, kein Befund: Z-LES-2 ist entschieden (True)."""
    p = pruefe_lesbarkeit(pdf, "A3quer", REGELN, ist=ist([M38, M16], [BOHRUNG]))
    assert p["ok"] is True and p["stand"] == {"Z-LES-1": True, "Z-LES-2": True} and "hinweis" not in p


def test_berichtsmodus_stand_none(pdf, monkeypatch):
    monkeypatch.setattr(pruefen, "Z_LES_2_SCHARF", False)   # Berichtsmodus ausdrücklich
    p = pruefe_lesbarkeit(pdf, "A3quer", REGELN, ist=ist([M38, M16], [BOHRUNG]))
    assert pruefen.Z_LES_2_SCHARF is False
    assert p["stand"]["Z-LES-2"] is None and p["ok"] is True


def test_berichtsmodus_ok_wie_bisher_trotz_datenluecke(pdf, monkeypatch):
    """Bis der Rückleser die Felder füllt (Task 8), ändert die fehlende Geometrie `ok` im Berichtsmodus nicht."""
    monkeypatch.setattr(pruefen, "Z_LES_2_SCHARF", False)   # Berichtsmodus ausdrücklich
    alt = Ist("A3quer", "1:1", (IstAnsicht(SEITE, None, "ansicht", "1:1", None),),
              (IstMass("D1", SEITE, "laenge", 10.0, "", "", False, ist_toleranz(None), "h", None, False),), ())
    p = pruefe_lesbarkeit(pdf, "A3quer", REGELN, ist=alt)
    assert p["ok"] is True and p["stand"]["Z-LES-2"] is None and "masslinie_kreuzt_masslinie" in p["hinweis"]


def test_scharf_masslinien_kreuzen_ok_false(scharf, pdf):
    p = pruefe_lesbarkeit(pdf, "A3quer", REGELN, ist=_kreuzende())
    assert p["ok"] is False and p["stand"] == {"Z-LES-1": True, "Z-LES-2": False}
    assert p["maengel"][0]["regel"] == "Z-LES-2"


def test_berichtsmodus_befund_ist_hinweis(pdf, monkeypatch):
    monkeypatch.setattr(pruefen, "Z_LES_2_SCHARF", False)   # Berichtsmodus ausdrücklich
    p = pruefe_lesbarkeit(pdf, "A3quer", REGELN, ist=_kreuzende())
    assert p["ok"] is None and p["maengel"][0]["regel"] == "Z-LES-1"


def test_ohne_ist_z_les_2_nicht_gelaufen(scharf, pdf):
    p = pruefe_lesbarkeit(pdf, "A3quer", REGELN)
    assert p["stand"]["Z-LES-2"] is None and "Rückleser" in p["hinweis"]


# --- Meldung `LESBARKEIT: ausserhalb` von `zeichnen` nur Bericht, wenn die Prüfung sie selbst rechnet ---------------

def test_ausserhalb_meldung_nur_bericht_wenn_selbst_gerechnet():
    meldung = ["LESBARKEIT: ausserhalb „Seitenansicht/h+“ bei (300, 5) mm"]
    assert [x["merkmal"] for x in soll_luecken(meldung)] == ["ausserhalb"]
    assert soll_luecken(meldung, selbst_gerechnet=("ausserhalb",)) == []


def test_bewerte_ausserhalb_meldung_nach_daten():
    from swki.zeichnung.pruefen import bewerte

    standard = yaml.safe_load((Path(__file__).parents[2] / "config" / "standard.yaml").read_text(encoding="utf-8"))
    meldung = "LESBARKEIT: ausserhalb „Seitenansicht/h+“ bei (300, 5) mm"

    def les(i):
        u = bewerte(i, [], {"name": "T"}, standard, REGELN, meldungen=[meldung])
        return [m for m in u["maengel"] if m["pruefung"] == "lesbarkeit" and meldung in m["text"]]

    assert les(ist([M38])) == []                                      # Zahl gelesen: die Prüfung rechnet selbst
    ohne_zahl = ist([replace(M38, zahl=None)])
    assert len(les(ohne_zahl)) == 1                                   # sonst bleibt die Meldung ein Befund


def test_hilfslinie_mit_luecke_durch_ganzen_koerper():
    """Die Hilfslinie beginnt 1 mm (Lücke) über dem Messpunkt an der Unterkante und läuft durch den ganzen Körper; auf der
    Gegenseite begänne sie 1 mm unter dem Messpunkt und kreuzte nichts (Review Task 7)."""
    m = mass("20,00", 20.0, [((110, 150), (130, 150))], [((110, 101), (110, 152)), ((130, 101), (130, 152))])
    befunde, _ = lesbarkeit_geometrie(ist([m]), REGELN, None)
    assert _arten(befunde) == ["hilfslinie_durch_koerper"] and "auf der Gegenseite 0" in befunde[0]["text"]


# --- Fix-Runde 1 (Review Task 7) -------------------------------------------------------------------------------------

def test_ausserhalb_angabe_meldung_bleibt_befund():
    """Die Meldung `LESBARKEIT: ausserhalb` von `zeichnen` ist nur für Maßzahlen („Ansicht/h+“) Bericht, sobald die
    Prüfung sie selbst rechnet; zu Angaben bleibt sie Befund (ein Rauheitssymbol ohne Hinweislinie im Schriftfeld
    prüft die Geometrie nur gegen das Zeichenfeld)."""
    from swki.zeichnung.pruefen import bewerte

    standard = yaml.safe_load((Path(__file__).parents[2] / "config" / "standard.yaml").read_text(encoding="utf-8"))
    rauheit = angabe("Ra 3,2", (), rechteck=(398, 20, 404, 24), art="rauheit")       # gelesen, im Schriftfeld
    zahl_meldung = "LESBARKEIT: ausserhalb „Seitenansicht/h+“ bei (300, 5) mm"
    angabe_meldung = "LESBARKEIT: ausserhalb „Ra 3,2“ bei (398, 20) mm"
    u = bewerte(ist([M38], [rauheit]), [], {"name": "T"}, standard, REGELN, meldungen=[zahl_meldung, angabe_meldung])
    les = [m for m in u["maengel"] if m["pruefung"] == "lesbarkeit" and m["merkmal"] == "ausserhalb"]
    assert [m["text"] for m in les] == [angabe_meldung]
    assert soll_luecken([zahl_meldung, angabe_meldung], selbst_gerechnet=("ausserhalb",))[0]["text"] == angabe_meldung


def test_konzentrische_durchmesser_kreuzen_nicht():
    """Zwei Ø-Maße konzentrischer Kreise: beide Maßlinien laufen durch die Mitte – normgerecht, kein Befund. Ø-Maße
    verschiedener Kreise, die sich kreuzen, bleiben ein Befund."""
    d10 = mass("Ø10", 10, [((125, 120), (135, 120))], art="durchmesser", zahl=(126, 121, 129, 124))
    d20 = mass("Ø20", 20, [((130, 110), (130, 130))], art="durchmesser", zahl=(131, 125, 134, 129))
    befunde, _ = lesbarkeit_geometrie(ist([d10, d20]), REGELN, None)
    assert befunde == []
    versetzt = mass("Ø20", 20, [((128, 110), (128, 130))], art="durchmesser", zahl=(131, 125, 134, 129))
    befunde, _ = lesbarkeit_geometrie(ist([d10, versetzt]), REGELN, None)
    assert _arten(befunde) == ["masslinie_kreuzt_masslinie"]


def test_konzentrische_durchmesser_mit_verlaengerter_masslinie():
    """Review I2: der Rückleser liefert die ganze Maßlinie samt Verlängerung zum Text bzw. Stücken außerhalb der Pfeile
    (RD9: Enden 171,15/204,09, Spitzen 177,5/178,5). Die Mitte des Kreises ist die Mitte der beiden Pfeilspitzen, nicht
    die der Linienenden."""
    d10 = mass("Ø10", 10, [((125, 120), (135, 120)), ((135, 120), (160, 120))], art="durchmesser",
               zahl=(150, 121, 156, 124), pfeile=((125, 120), (135, 120)))      # Verlängerung rechts zum Text
    d20 = mass("Ø20", 20, [((130, 110), (130, 130))], art="durchmesser", zahl=(131, 125, 134, 129),
               pfeile=((130, 110), (130, 130)))
    befunde, _ = lesbarkeit_geometrie(ist([d10, d20]), REGELN, None)
    assert befunde == []


def test_ansichtsbeschriftung_als_notiz_ueberdeckt_sich_nicht_selbst():
    """Review I4: die Notiz „SCHNITT A-A“ (bzw. „EINZELHEIT Z MAßSTAB 1 : 1“) steht im Rückleser auch als Angabe
    `hinweis` mit dem Kasten der Beschriftung – keine Überdeckung mit sich selbst; eine echte Angabe darunter bleibt
    ein Befund."""
    lage = (120, 80, 145, 85)
    ansichten = [ansicht(), ansicht("Schnitt A-A", KOERPER, "schnitt", "A-A", ((95, 120), (99, 120)), lage),
                 ansicht("Detail Z", KOERPER, "einzelheit", "Z", None, (200, 80, 240, 90))]
    notizen = [angabe("SCHNITT A-A", rechteck=lage, ansicht="Schnitt A-A"),
               angabe("EINZELHEIT Z\nMAßSTAB 1 : 1", rechteck=(200, 80, 240, 90), ansicht="Detail Z")]
    befunde, gruende = lesbarkeit_geometrie(ist(angaben=notizen, ansichten=ansichten), REGELN, None)
    assert befunde == [] and gruende == []
    fremd = angabe("ENTGRATET", rechteck=(125, 81, 140, 84), ansicht="Schnitt A-A")
    befunde, _ = lesbarkeit_geometrie(ist(angaben=[*notizen, fremd], ansichten=ansichten), REGELN, None)
    assert _arten(befunde) == ["beschriftung_ueberdeckt"] and "ENTGRATET" in befunde[0]["text"]


def test_hinweislinie_endet_an_mass_hilfslinie_und_pfeilspitze():
    """Bezugsdreieck auf der Maßhilfslinie, Hinweislinie endet an der Maßlinie, Form/Lage-Rahmen an der Pfeilspitze:
    Stoß, kein `hinweislinie_kreuzt` (auch nicht über die Pfeilspitze)."""
    an_hilfslinie = angabe("A", [((155, 160), (138.5, 146))], rechteck=(156, 160, 162, 164), art="bezug")
    an_masslinie = angabe("Ra 1,6", [((120, 165), (120, 150))], rechteck=(116, 165, 126, 169), art="rauheit")
    an_pfeil = angabe("⏤ 0,05", [((150, 165), (138.5, 150))], rechteck=(150, 165, 165, 170), art="form_lage")
    befunde, gruende = lesbarkeit_geometrie(ist([M38], [an_hilfslinie, an_masslinie, an_pfeil]), REGELN, None)
    assert befunde == [] and gruende == []


def test_beschriftung_doppelt_mit_pdf_nur_einmal():
    """Meldet das PDF dasselbe Paar (Beschriftung/Maßzahl) schon als `text_ueber_text`, meldet die Geometrie es nicht
    noch einmal; je Paar Beschriftung/Objekt höchstens ein Befund (Zahl und Linie zusammen)."""
    m = mass("12,00", 12.0, [((130, 82.5), (142, 82.5))], [((130, 60), (130, 84)), ((142, 60), (142, 84))],
             zahl=(140, 82, 148, 86))
    ansichten = [ansicht(), ansicht("Schnitt A-A", KOERPER, "schnitt", "A-A", ((95, 120), (99, 120)),
                                    (120, 80, 145, 85))]
    befunde, _ = lesbarkeit_geometrie(ist([m], ansichten=ansichten), REGELN, None)
    assert _arten(befunde) == ["beschriftung_ueberdeckt"]
    assert "Maßzahl" in befunde[0]["text"] and "Maßlinie" in befunde[0]["text"]
    befunde, _ = lesbarkeit_geometrie(ist([m], ansichten=ansichten), REGELN, None,
                                      pdf_text_ueber_text=[(140, 82, 148, 86)])
    assert _arten(befunde) == ["beschriftung_ueberdeckt"]                   # die Linie bleibt, die Zahl meldet das PDF
    assert "Maßzahl" not in befunde[0]["text"] and "Maßlinie" in befunde[0]["text"]


def test_beschriftung_pdf_doppel_in_pruefe_lesbarkeit(monkeypatch, tmp_path):
    from swki.zeichnung.lesbarkeit import Befund

    monkeypatch.setattr(pruefen, "pruefe_pdf", lambda pdf, ausschluss=None, **kw:
                        [Befund("text_ueber_text", "SCHNITT A-A", (120, 80, 145, 85), "12,00")])
    pdf = tmp_path / "z.pdf"
    pdf.write_bytes(b"%PDF")
    m = mass("12,00", 12.0, [((130, 70), (142, 70))], [((130, 60), (130, 72)), ((142, 60), (142, 72))],
             zahl=(140, 82, 148, 86))
    ansichten = [ansicht(), ansicht("Schnitt A-A", KOERPER, "schnitt", "A-A", ((95, 120), (99, 120)),
                                    (120, 80, 145, 85))]
    p = pruefe_lesbarkeit(pdf, "A3quer", REGELN, ist=ist([m], ansichten=ansichten))
    assert [x["merkmal"] for x in p["maengel"]] == ["text_ueber_text"]


def test_mass_ohne_ansicht_grund_fuer_koerper():
    fremd = replace(M38, ansicht="Gibtsnicht")
    befunde, gruende = lesbarkeit_geometrie(ist([fremd]), REGELN, None)
    koerper = [g for g in gruende if g.startswith("hilfslinie_durch_koerper")]
    assert befunde == [] and len(koerper) == 1 and "38,50" in koerper[0] and "Gibtsnicht" in koerper[0]


def test_winkelmass_ohne_masslinie_keine_datenluecke():
    """Ruling R4 (Task 8): Die Maßlinie eines Winkelmaßes (Bogen) liest der Rückleser nicht; das ist keine Datenlücke
    (Z-LES-2 `abdeckung: teil` nennt sie), Pfeile und Zahl wie andere Maße."""
    winkel = replace(mass("45°", 45.0, [((100, 150), (110, 150))], art="winkel"), masslinie=None,
                     pfeile=((100, 150), (110, 150)))
    befunde, gruende = lesbarkeit_geometrie(ist([M38, winkel]), REGELN, None)
    assert befunde == [] and gruende == []
    laenge = replace(M38, name="ohne", masslinie=None)
    _, gruende = lesbarkeit_geometrie(ist([M38, laenge]), REGELN, None)
    assert any("Maßlinie (1: ohne)" in g for g in gruende)


def test_geometrie_ungelesen_nur_bericht():
    """Task 8: eine Lücke der Rückleser-Geometrie ist eine Meldung „nur Bericht“; die betroffene Teilprüfung entfällt
    mit Grund (`_datenluecken`)."""
    assert "GEOMETRIE_UNGELESEN" in pruefen.NUR_BERICHT and "GEOMETRIE_UNGELESEN" not in pruefen.MELDUNG_REGEL
    assert "Teilprüfung entfällt" in pruefen.NUR_BERICHT["GEOMETRIE_UNGELESEN"]


# --- Messlauf Z-LES-2 (Task 11, Lauf A 05.12.2026): Fehlalarme und echte Befunde, Zahlen aus den Prüfberichten ---------

def kreis(mitte, r, n=24):
    """Kreiskante als Polygon wie vom Rückleser (`rueckleser.kreis_strecken`): Ecken auf dem Kreis, Start links."""
    import math
    p = [(mitte[0] - r * math.cos(2 * math.pi * i / n), mitte[1] + r * math.sin(2 * math.pi * i / n)) for i in range(n)]
    return tuple((p[i], p[(i + 1) % n]) for i in range(n))


def _mit_punkten(m, punkte):
    return replace(m, punkte=punkte)


def _hinweis_mit(befunde):
    """Namen der Maße, die eine Hinweislinie kreuzt (Befundarten `hinweislinie_kreuzt` und
    `hinweislinie_kreuzt_hilfslinie`), mit dem getroffenen Teil."""
    return sorted(b["text"].split(" kreuzt ")[1].split(" (")[0] + ": " + b["text"].rsplit(": ", 1)[1]
                  for b in befunde if b["merkmal"] in ("hinweislinie_kreuzt", "hinweislinie_kreuzt_hilfslinie"))


def _regeln_je_art(befunde):
    return {(b["merkmal"], b["regel"]) for b in befunde if b["merkmal"].startswith("hinweislinie_kreuzt")}


# Kamerahalter AP68-KH-R2 lauf-6, Zeichenansicht3 (Winkel von der Seite, Bohrungen mit Senkung)
KH = "Zeichenansicht3"
KH_KANTEN = ((((66.5, 229.125), (56.5, 229.125)), ((66.5, 229.125), (66.5, 169.125)), ((66.5, 169.125), (56.5, 169.125)),
              ((56.5, 229.125), (56.5, 169.125)), ((105, 229.125), (105, 169.125)), ((66.5, 229.125), (105, 229.125)),
              ((105, 169.125), (66.5, 169.125)), ((55, 229.125), (55, 169.125)), ((55, 229.125), (56.5, 229.125)),
              ((55, 169.125), (56.5, 169.125)))
             + kreis((88.65, 222.085), 3.75) + kreis((88.65, 222.085), 1.7)
             + kreis((99.15, 177.945), 3.75) + kreis((78.15, 177.945), 3.75))
KH_10_5 = _mit_punkten(mass("D3@f3_positionen", 10.5, [((127.78, 158.185), (99.15, 158.185)),
                                                       ((99.15, 158.185), (88.65, 158.185))],
                            [((99.15, 176.945), (99.15, 157.185)), ((88.65, 221.085), (88.65, 157.185))],
                            zahl=(100.65, 157.766, 127.78, 164.145), pfeile=((99.15, 158.185), (88.65, 158.185)),
                            ansicht=KH), ((99.15, 177.945), (88.65, 222.085)))
KH_16_35 = _mit_punkten(mass("D4@f3_positionen", 16.35, [((72.926, 240.065), (88.65, 240.065)),
                                                         ((88.65, 240.065), (105, 240.065))],
                             [((88.65, 223.085), (88.65, 241.065)), ((105, 230.125), (105, 241.065))],
                             zahl=(72.926, 239.646, 87.15, 246.025), pfeile=((88.65, 240.065), (105, 240.065)),
                             ansicht=KH), ((88.65, 222.085), (105, 229.125)))
KH_38_5 = _mit_punkten(mass("D1@f4_skizze", 38.5, [((105, 248.065), (66.5, 248.065))],
                            [((105, 170.125), (105, 249.065)), ((66.5, 170.125), (66.5, 249.065))],
                            zahl=(78.638, 247.646, 92.862, 254.025), pfeile=((105, 248.065), (66.5, 248.065)),
                            ansicht=KH), ((105, 169.125), (66.5, 169.125)))
KH_BOHRUNG = angabe("3 × Ø3,4 – durch", [((112.775, 251.565), (87.26, 218.602))],
                    rechteck=(113.399, 239.119, 164.757, 254.549), ansicht=KH)


def test_hinweislinie_in_der_eigenen_bohrung_kreuzt_nicht_kamerahalter(scharf):
    """Messlauf Task 11, Kamerahalter: Die Hinweislinie von „3 × Ø3,4“ endet am Rand der Bohrung und schneidet dabei
    im Kreis die Hilfslinie der 10,5, die an derselben Bohrung (Mitte = Messpunkt) beginnt (1,7 mm von der Mitte,
    Radius 3,75). Das ist keine Kreuzung. Die Kreuzungen mit der Hilfslinie der 38,5 und der Maßlinie der 16,35 liegen
    außerhalb und bleiben (im PNG sichtbar)."""
    befunde, _ = lesbarkeit_geometrie(ist([KH_10_5, KH_16_35, KH_38_5], [KH_BOHRUNG], [ansicht(KH, KH_KANTEN)]),
                                      REGELN, None)
    assert _hinweis_mit(befunde) == ["D1@f4_skizze: Hilfslinie", "D4@f3_positionen: Maßlinie"]
    assert _regeln_je_art(befunde) == {("hinweislinie_kreuzt", "Z-LES-2"), ("hinweislinie_kreuzt_hilfslinie", "Z-LES-1")}


# LochbildZ Z1-LB, Zeichenansicht1 (Platte 90 × 70, Ansicht 1:1)
LB = "Zeichenansicht1"
LB_KANTEN = ((((80, 149.44), (170, 149.44)), ((170, 149.44), (170, 219.44)), ((170, 219.44), (80, 219.44)),
              ((80, 219.44), (80, 149.44)))
             + kreis((92, 159.44), 2.5) + kreis((145.5, 158.26), 3.75) + kreis((145.5, 158.26), 1.7)
             + kreis((124.5, 158.26), 3.75))
LB_MASSE = (
    _mit_punkten(mass("D1@f1_skizze", 90, [((80, 122.5), (170, 122.5))],
                      [((80, 148.44), (80, 121.5)), ((170, 148.44), (170, 121.5))],
                      zahl=(117.888, 122.081, 132.112, 128.46), pfeile=((80, 122.5), (170, 122.5)), ansicht=LB),
                 ((80, 149.44), (170, 149.44))),
    _mit_punkten(mass("D2@f1_skizze", 70, [((53.06, 149.44), (53.06, 219.44))],
                      [((169, 149.44), (52.06, 149.44)), ((169, 219.44), (52.06, 219.44))],
                      zahl=(47.1, 177.328, 53.479, 191.552), pfeile=((53.06, 149.44), (53.06, 219.44)), ansicht=LB),
                 ((170, 149.44), (170, 219.44))),
    _mit_punkten(mass("D1@f2_positionen", 12, [((107.724, 138.5), (92, 138.5)), ((92, 138.5), (80, 138.5))],
                      [((92, 158.44), (92, 137.5)), ((80, 148.44), (80, 137.5))],
                      zahl=(93.5, 138.081, 107.724, 144.46), pfeile=((92, 138.5), (80, 138.5)), ansicht=LB),
                 ((92, 159.44), (80, 149.44))),
    _mit_punkten(mass("D1@f3_positionen", 21, [((145.5, 130.5), (124.5, 130.5)), ((124.5, 130.5), (95.87, 130.5))],
                      [((145.5, 157.26), (145.5, 129.5)), ((124.5, 157.26), (124.5, 129.5))],
                      zahl=(95.87, 130.081, 123.0, 136.46), pfeile=((145.5, 130.5), (124.5, 130.5)), ansicht=LB),
                 ((145.5, 158.26), (124.5, 158.26))))
LB_ANGABEN = (angabe("2 × Ø4 H7 <MOD-EP>", [((63.061, 130.915), (90.751, 157.275))],
                     rechteck=(32.251, 127.545, 62.759, 143.086), ansicht=LB),
              angabe("3 × Ø3,4 – durch", [((176.693, 131.739), (142.962, 155.499))],
                     rechteck=(177.32, 119.294, 228.678, 134.724), ansicht=LB))


def test_hinweislinie_kreuzt_hilfslinie_knapp_neben_der_bohrung_bleibt_lochbild_als_hinweis(scharf):
    """Messlauf Task 11, LochbildZ: beide Hinweislinien queren Hilfslinien der 90, 12 und 21 außerhalb des Körpers
    (echt, im PNG sichtbar). Die Kreuzung mit der Hilfslinie der 21 liegt 4,55 mm von der Mitte der eigenen Bohrung
    (Radius 3,75), also außerhalb des Kreises: sie bleibt. Die Kreuzungen mit der 70 liegen auf der Unterkante, auf der
    die Hilfslinie läuft: kein Befund (Ruling Controller 06.12.). Hinweislinie über Hilfslinie ist ein Hinweis (Nutzer
    06.12.2026: „Wir können mit dem auch leben“; das Brechen der Hilfslinie je Maß bietet die API nicht)."""
    befunde, _ = lesbarkeit_geometrie(ist(LB_MASSE, LB_ANGABEN, [ansicht(LB, LB_KANTEN)]), REGELN, None)
    assert _hinweis_mit(befunde) == ["D1@f1_skizze: Hilfslinie"] * 2 + ["D1@f2_positionen: Hilfslinie",
                                                                       "D1@f3_positionen: Hilfslinie"]
    assert _regeln_je_art(befunde) == {("hinweislinie_kreuzt_hilfslinie", "Z-LES-1")}


def test_hinweislinie_ueber_masslinie_und_hilfslinie_zwei_befunde(scharf):
    """Kreuzt eine Hinweislinie Maß- und Hilfslinie desselben Maßes, ist die Maßlinie hart (Z-LES-2) und die
    Hilfslinie ein Hinweis (Z-LES-1): zwei Befunde."""
    m = mass("D1@x", 40, [((105, 150), (145, 150))], [((105, 141), (105, 152)), ((145, 141), (145, 152))],
             pfeile=((105, 150), (145, 150)))
    a = angabe("A", [((100, 144), (120, 156))], rechteck=(85, 142, 99, 146))
    befunde, _ = lesbarkeit_geometrie(ist([m], [a]), REGELN, None)
    assert sorted((b["merkmal"], b["regel"], b["text"].rsplit(": ", 1)[1]) for b in befunde
                  if b["merkmal"].startswith("hinweislinie_kreuzt")) == [
        ("hinweislinie_kreuzt", "Z-LES-2", "Maßlinie"), ("hinweislinie_kreuzt_hilfslinie", "Z-LES-1", "Hilfslinie")]


@pytest.mark.parametrize("fall", ["spannplatte_2xd8_120", "spannplatte_z_ra16_12", "spannplatte_z_sw_m6_120",
                                  "lochbild_z_70"])
def test_hinweislinie_ueber_hilfslinie_auf_koerperkante_kein_befund(scharf, fall):
    """Messlauf Task 11, Ruling Controller 06.12.: Spannplatte „2 × Ø8 – 15 tief“ × Hilfslinie der 120, SpannplatteZ
    „Ra 1,6“ × Hilfslinie der 12, SpannplatteZ (SW-Rückfall) „5 × M6“ × Hilfslinie der 120, LochbildZ (beide Angaben)
    × Hilfslinie der 70. Die Hilfslinie liegt an der Kreuzung kollinear auf einer sichtbaren Körperkante; im Bild quert
    die Hinweislinie dort nur die Kante, und eine Hinweislinie in den Körper darf eine Körperkante queren."""
    v = "Zeichenansicht1"
    if fall == "lochbild_z_70":
        befunde, _ = lesbarkeit_geometrie(ist([LB_MASSE[1]], LB_ANGABEN, [ansicht(LB, LB_KANTEN)]), REGELN, None)
        assert _hinweis_mit(befunde) == []
        return
    if fall == "spannplatte_2xd8_120":
        m = _mit_punkten(mass("D2@f1_skizze", 120, [((34.53, 194), (34.53, 254))],
                              [((184.5, 194), (33.53, 194)), ((184.5, 254), (33.53, 254))],
                              zahl=(28.57, 215.595, 34.949, 232.405), pfeile=((34.53, 194), (34.53, 254)), ansicht=v),
                         ((185.5, 194), (185.5, 254)))
        a = angabe("2 × Ø8 – 15 tief", [((189.984, 188.698), (174.764, 202.603))],
                   rechteck=(190.677, 180.869, 223.709, 191.775), ansicht=v)
        kanten = (((85.5, 194), (185.5, 194)), ((185.5, 194), (185.5, 254)), ((185.5, 254), (85.5, 254)),
                  ((85.5, 254), (85.5, 194)))
    elif fall == "spannplatte_z_ra16_12":
        v = "Schnittansicht C-C"
        m = _mit_punkten(mass("D1@t1", 12, [((98.5, 134.47), (98.5, 128.12)), ((98.5, 128.12), (98.5, 122.12)),
                                            ((98.5, 122.12), (98.5, 106.396))],
                              [((119.5, 122.12), (97.5, 122.12)), ((119.5, 128.12), (97.5, 128.12))],
                              zahl=(92.54, 106.396, 98.919, 120.62), pfeile=((98.5, 122.12), (98.5, 128.12)),
                              ansicht=v), ((120.5, 122.12), (120.5, 128.12)))
        a = angabe("Ra 1,6", [((126.455, 107.064), (107.998, 128.12))], rechteck=(123.506, 107.064, 147.236, 118.024),
                   art="rauheit", ansicht=v)
        kanten = (((85.5, 122.12), (97.5, 122.12)), ((97.5, 122.12), (118.5, 122.12)), ((118.5, 122.12), (185.5, 122.12)),
                  ((97.5, 122.12), (97.5, 128.12)), ((97.5, 128.12), (118.5, 128.12)), ((118.5, 128.12), (118.5, 122.12)),
                  ((185.5, 122.12), (185.5, 132.12)), ((185.5, 132.12), (85.5, 132.12)), ((85.5, 132.12), (85.5, 122.12)))
    else:
        m = _mit_punkten(mass("D2@f1_skizze", 120, [((40.09, 194.44), (40.09, 254.44))],
                              [((174.06, 194.44), (39.09, 194.44)), ((174.06, 254.44), (39.09, 254.44))],
                              zahl=(34.13, 202.328, 40.509, 216.552), pfeile=((40.09, 194.44), (40.09, 254.44)),
                              ansicht=v), ((175.06, 194.44), (175.06, 254.44)))
        a = angabe("5 × M6 – 10 tief", [((179.226, 273.927), (155.873, 245.7))],
                   rechteck=(179.808, 261.474, 219.558, 276.904), ansicht=v)
        kanten = (((75.06, 194.44), (175.06, 194.44)), ((175.06, 194.44), (175.06, 254.44)),
                  ((175.06, 254.44), (75.06, 254.44)), ((75.06, 254.44), (75.06, 194.44)))
    befunde, _ = lesbarkeit_geometrie(ist([m], [a], [ansicht(v, kanten)]), REGELN, None)
    assert _hinweis_mit(befunde) == []


FL = "Vorderansicht"
FL_KANTEN = kreis((150, 150), 50, 48) + kreis((150, 150), 10, 24)
FL_MASS = _mit_punkten(mass("D1@x", 40, [((150, 88), (190, 88))], [((150, 149), (150, 85)), ((190, 101), (190, 85))],
                            ansicht=FL), ((150, 150), (190, 100)))


@pytest.mark.parametrize("r_ende", [50, 45])
def test_hinweislinie_ueber_flansch_kreuzt_hilfslinie_aus_der_mitte(scharf, r_ende):
    """Review Task 11 (I1): Flansch-Stirnansicht, Außenkreis r = 50 und Bohrung r = 10 um (150/150). Die Hilfslinie
    des Maßes beginnt an der Mitte; die Hinweislinie von „Ra 3,2“ kommt von links außen und endet am Außenkreis (bzw.
    davor bei r = 45). Sie kreuzt die Hilfslinie 20,6 mm von der Mitte, auf der Stirnfläche. Das ist nicht die eigene
    Bohrung der Angabe (kein Ø im Text, der Außenkreis ist der Umriss): der Befund bleibt."""
    e = (150 + r_ende * math.cos(math.radians(330)), 150 + r_ende * math.sin(math.radians(330)))
    a = angabe("Ra 3,2", [((80, 140), (95, 135), e)], rechteck=(65, 138, 80, 143), ansicht=FL)
    befunde, _ = lesbarkeit_geometrie(ist([FL_MASS], [a], [ansicht(FL, FL_KANTEN)]), REGELN, None)
    assert _hinweis_mit(befunde) == ["D1@x: Hilfslinie"]


def test_hinweislinie_mit_oe_am_umriss_ist_nicht_die_eigene_bohrung(scharf):
    """Review Task 11 (I1): Auch mit einem Ø im Text gilt die Ausnahme nur innerhalb der eigenen Bohrung. Die Angabe
    „Ø20 H7“ endet hier am Außenkreis (Umriss der Ansicht) und kreuzt die Hilfslinie auf der Stirnfläche."""
    e = (150 + 50 * math.cos(math.radians(330)), 150 + 50 * math.sin(math.radians(330)))
    a = angabe("Ø20 H7", [((80, 140), (95, 135), e)], rechteck=(65, 138, 80, 143), ansicht=FL)
    befunde, _ = lesbarkeit_geometrie(ist([FL_MASS], [a], [ansicht(FL, FL_KANTEN)]), REGELN, None)
    assert _hinweis_mit(befunde) == ["D1@x: Hilfslinie"]


# Re-Review Task 11 (I1): quadratische Platte 50…250 mit Nabe r = 50 und Bohrung r = 10 um (150/150); der Nabenkreis
# ist nicht der Umriss
NABE_KANTEN = ((((50, 50), (250, 50)), ((250, 50), (250, 250)), ((250, 250), (50, 250)), ((50, 250), (50, 50)))
               + kreis((150, 150), 50, 48) + kreis((150, 150), 10, 24))


@pytest.mark.parametrize("text", ["Ø20 H7", "Ø100"])
def test_hinweislinie_am_nabenkreis_kreuzt_hilfslinie_ausserhalb_der_bohrung(scharf, text):
    """Re-Review Task 11 (I1), Ruling Controller: Die Hinweislinie endet am Nabenkreis r = 50 und kreuzt die Hilfslinie
    aus der Mitte 20,6 mm von der Mitte, auf der Nabe. Die eigene Bohrung ist der innerste Kreis um die Mitte (r = 10):
    „Ø20 H7“ nennt sie, q liegt außerhalb (20,6 > 10). „Ø100“ nennt die Nabe, nicht die Bohrung. Beide Befunde
    bleiben."""
    e = (150 + 50 * math.cos(math.radians(330)), 150 + 50 * math.sin(math.radians(330)))
    a = angabe(text, [((80, 140), (95, 135), e)], rechteck=(65, 138, 80, 143), ansicht=FL)
    befunde, _ = lesbarkeit_geometrie(ist([FL_MASS], [a], [ansicht(FL, NABE_KANTEN)]), REGELN, None)
    assert _hinweis_mit(befunde) == ["D1@x: Hilfslinie"]


@pytest.mark.parametrize("fall", ["volle_scheibe_oe100", "nabe_oe20_oe100"])
def test_hinweislinie_ueber_stirnflaeche_ohne_eigene_innenkontur_bleibt(scharf, fall):
    """Re-Review Task 11 (N1, N2), Ruling Controller: Volle Scheibe r = 50 ohne Bohrung, Text „Ø100“: der innerste Kreis
    ist der Umriss, keine Bohrung. Nabe mit Bohrung r = 10, Text „Ø20 H7 / Ø100“: die Grenze ist nur der innerste Kreis
    (r = 10), nicht der größte Ø des Texts. q liegt 20,6 mm von der Mitte auf der Stirnfläche – beide Befunde bleiben."""
    kanten, text = ((kreis((150, 150), 50, 48), "Ø100") if fall == "volle_scheibe_oe100"
                    else (NABE_KANTEN, "Ø20 H7 / Ø100"))
    e = (150 + 50 * math.cos(math.radians(330)), 150 + 50 * math.sin(math.radians(330)))
    a = angabe(text, [((80, 140), (95, 135), e)], rechteck=(65, 138, 80, 143), ansicht=FL)
    befunde, _ = lesbarkeit_geometrie(ist([FL_MASS], [a], [ansicht(FL, kanten)]), REGELN, None)
    assert _hinweis_mit(befunde) == ["D1@x: Hilfslinie"]


def _halb(x):
    """Geometrie (Punkte, Strecken, Rechtecke, Züge) auf halbe Größe – Ansicht im Maßstab 1:2 statt 1:1."""
    if isinstance(x, (int, float)):
        return x / 2
    return None if x is None else tuple(_halb(y) for y in x)


def test_hinweislinie_in_der_eigenen_bohrung_kamerahalter_massstab_1_2(scharf):
    """Re-Review Task 11 (N3): Der Ø im Angabetext ist Modell-mm, die Kanten sind Blatt-mm. Kamerahalter im Maßstab
    1:2 (Kanten, Maße und Hinweislinie halbiert, Text unverändert „3 × Ø3,4“): die Bohrung r = 0,85 auf dem Blatt ist
    Ø3,4 im Modell; die Kreuzung mit der Hilfslinie der 10,5 in der Bohrung bleibt frei, die mit der 38,5 bleibt. (Die
    16,35 fehlt hier: halbiert läge die Hinweislinie im festen Pfeilabstand `PFEIL_MM` ihrer Pfeilspitze.)"""
    masse = [replace(m, punkte=_halb(m.punkte), hilfslinien=_halb(m.hilfslinien), zahl=_halb(m.zahl),
                     masslinie=_halb(m.masslinie), pfeile=_halb(m.pfeile)) for m in (KH_10_5, KH_38_5)]
    a = replace(KH_BOHRUNG, hinweislinien=_halb(KH_BOHRUNG.hinweislinien), rechteck=_halb(KH_BOHRUNG.rechteck))
    v = replace(ansicht(KH, _halb(KH_KANTEN)), massstab="1:2")
    befunde, _ = lesbarkeit_geometrie(ist(masse, [a], [v]), REGELN, None)
    assert _hinweis_mit(befunde) == ["D1@f4_skizze: Hilfslinie"]


def test_hinweislinie_in_der_eigenen_bohrung_mit_durchmesserzeichen_u2300(scharf):
    """Re-Review Task 11 (Minor): Der Ø darf auch als „⌀“ (U+2300) im Angabetext stehen – Kamerahalter wie oben."""
    a = replace(KH_BOHRUNG, text="3 × ⌀3,4 – durch")
    befunde, _ = lesbarkeit_geometrie(ist([KH_10_5, KH_16_35, KH_38_5], [a], [ansicht(KH, KH_KANTEN)]), REGELN, None)
    assert _hinweis_mit(befunde) == ["D1@f4_skizze: Hilfslinie", "D4@f3_positionen: Maßlinie"]


def test_hinweislinie_ueber_hilfslinie_ausserhalb_des_koerpers_bleibt(scharf):
    """Gegenprobe zum Ruling 06.12.: Die Hilfslinie der 120 läuft auf der Unterkante (y = 194) und über die Platte hinaus
    nach links (bis x = 33,53). Kreuzt die Hinweislinie das Stück außerhalb des Körpers (x = 60, links von x = 85,5),
    bleibt der Befund; die Kreuzung mit der Maßlinie bleibt ohnehin."""
    v = "Zeichenansicht1"
    m = _mit_punkten(mass("D2@f1_skizze", 120, [((34.53, 194), (34.53, 254))],
                          [((184.5, 194), (33.53, 194)), ((184.5, 254), (33.53, 254))],
                          zahl=(28.57, 215.595, 34.949, 232.405), pfeile=((34.53, 194), (34.53, 254)), ansicht=v),
                     ((185.5, 194), (185.5, 254)))
    kanten = (((85.5, 194), (185.5, 194)), ((185.5, 194), (185.5, 254)), ((185.5, 254), (85.5, 254)),
              ((85.5, 254), (85.5, 194)))
    a = angabe("Hinweis", [((60, 180), (60, 200))], rechteck=(55, 170, 65, 179), ansicht=v)
    b = angabe("Hinweis 2", [((20, 220), (40, 220))], rechteck=(5, 218, 19, 222), ansicht=v)
    befunde, _ = lesbarkeit_geometrie(ist([m], [a, b], [ansicht(v, kanten)]), REGELN, None)
    assert _hinweis_mit(befunde) == ["D2@f1_skizze: Hilfslinie", "D2@f1_skizze: Maßlinie"]


def test_hilfslinie_auf_koerperkante_bis_zum_umriss_kamerahalter_38_5(scharf):
    """Messlauf Task 11, Kamerahalter: Die Hilfslinien der 38,5 beginnen an der Unterkante und laufen auf den Körperkanten
    x = 105 (Umriss) und x = 66,5 (Kante des Winkels) bis zur Oberkante; erst dort verlassen sie den Körper. Der Austritt
    an der Ecke (66,5/229,1), an der die Oberkante nach beiden Seiten weiterläuft, ist kein Queren: im PNG liegt die
    Hilfslinie auf der Kante. Vorher: 1 Körperkante, Gegenseite 0."""
    befunde, _ = lesbarkeit_geometrie(ist([KH_38_5], ansichten=[ansicht(KH, KH_KANTEN)]), REGELN, None)
    assert [b for b in befunde if b["merkmal"] == "hilfslinie_durch_koerper"] == []


def test_hilfslinie_auf_absatzkante_bis_zum_umriss_spannplatte_24(scharf):
    """Messlauf Task 11, Spannplatte und SpannplatteZ D3@k1_skizze (24, Zeichenansicht3): Die untere Hilfslinie läuft
    2 mm auf der Kante des Absatzes (y = 212) bis zum Umriss x = 257,38 und tritt an der Ecke aus, an der der Umriss
    nach oben und unten weiterläuft – kein Queren. Die obere quert den Körper ganz (Messpunkt an der linken Kante); das
    täte sie auch auf der Gegenseite (1 zu 1): unvermeidbar, kein Befund. Vorher: 2 Körperkanten, Gegenseite 1."""
    v = "Zeichenansicht3"
    kanten = (((247.38, 254), (247.38, 194)), ((247.38, 194), (257.38, 194)), ((257.38, 254), (247.38, 254)),
              ((257.38, 254), (257.38, 212)), ((255.38, 212), (257.38, 212)), ((257.38, 212), (257.38, 200.5)),
              ((255.38, 212), (255.38, 200.5)), ((255.38, 200.5), (257.38, 200.5)), ((257.38, 200.5), (257.38, 194)))
    m = _mit_punkten(mass("D3@k1_skizze", 24, [((276.35, 212), (276.35, 224))],
                          [((256.38, 212), (277.35, 212)), ((248.38, 224), (277.35, 224))],
                          zahl=(276.0, 214.0, 282.0, 222.0), pfeile=((276.35, 212), (276.35, 224)), ansicht=v),
                     ((255.38, 212), (247.38, 224)))
    befunde, _ = lesbarkeit_geometrie(ist([m], ansichten=[ansicht(v, kanten)]), REGELN, None)
    assert [b for b in befunde if b["merkmal"] == "hilfslinie_durch_koerper"] == []


def test_hilfslinie_nach_der_kante_durch_den_koerper_bleibt(scharf):
    """Gegenprobe zu den beiden Fehlalarmen: läuft die Hilfslinie erst auf einer Kante (x = 120, Absatz bis y = 130) und
    danach frei durch den Körper bis zur Oberkante, zählt der Austritt an der Oberkante; auf der Gegenseite kreuzte sie
    nichts – Befund."""
    kanten = KOERPER + (((100, 130), (160, 130)), ((120, 100), (120, 130)))
    m = mass("30,00", 30.0, [((120, 150), (150, 150))], [((120, 101), (120, 152)), ((150, 101), (150, 152))])
    befunde, _ = lesbarkeit_geometrie(ist([m], ansichten=[ansicht(kanten=kanten)]), REGELN, None)
    assert _arten(befunde) == ["hilfslinie_durch_koerper"] and "auf der Gegenseite 0" in befunde[0]["text"]


def test_hilfslinie_nach_deckung_an_innerer_kante_durch_den_koerper_bleibt(scharf):
    """Review Task 11 (I2): Körper 0…100 × 0…50 mit innerer Absatzkante y = 20 (x = 0…60, geteilt bei 40) und Stiel
    x = 40 (y = 0…20). Die linke Hilfslinie läuft auf dem Stiel bis zum T bei (40/20) und danach frei durch den Körper
    bis zur Oberkante: Am Deckungsende quert sie die Absatzkante, hinter der noch Körper liegt – das zählt (2 Kanten,
    Gegenseite 1, Befund wie vor `_ohne_deckung`)."""
    kanten = (((0, 0), (100, 0)), ((100, 0), (100, 50)), ((100, 50), (0, 50)), ((0, 50), (0, 0)),
              ((0, 20), (40, 20)), ((40, 20), (60, 20)), ((40, 0), (40, 20)))
    m = _mit_punkten(mass("D2@x", 40, [((40, 58), (80, 58))], [((40, 1), (40, 60)), ((80, 51), (80, 60))]),
                     ((40, 0), (80, 50)))
    befunde, _ = lesbarkeit_geometrie(ist([m], ansichten=[ansicht(kanten=kanten)]), REGELN, None)
    assert [b["text"] for b in befunde if b["merkmal"] == "hilfslinie_durch_koerper"] == [
        "hilfslinie_durch_koerper: Hilfslinien von D2@x (40, Seitenansicht) kreuzen 2 Körperkanten, auf der Gegenseite 1"]


def test_echte_befunde_im_sw_rueckfall_bleiben(scharf, monkeypatch, tmp_path):
    """Messlauf Task 11, SpannplatteZ im SW-Rückfall (Z1-Z14NEG-*): die Maßzahl der 40 (D1@g1_positionen) ragt oben ins
    Rahmenband (y bis 287,37, Zeichenfeld bis 287), und die Maßzahl 20,00 steht über dem Schnittbuchstaben C
    (`text_ueber_text` aus dem PDF). Beide bleiben Z-LES-2."""
    from swki.zeichnung.lesbarkeit import Befund

    monkeypatch.setattr(pruefen, "pruefe_pdf", lambda pdf, ausschluss=None, **kw:
                        [Befund("text_ueber_text", "20,00", (58.0, 229.0, 66.0, 232.0), "C")])
    pdf = tmp_path / "z.pdf"
    pdf.write_bytes(b"%PDF")
    m40 = mass("D1@g1_positionen", 40, [((110.784, 281.41), (95.06, 281.41)), ((95.06, 281.41), (75.06, 281.41))],
               [((95.06, 245.44), (95.06, 282.41)), ((75.06, 255.44), (75.06, 282.41))],
               zahl=(96.56, 280.991, 110.784, 287.37), pfeile=((95.06, 281.41), (75.06, 281.41)))
    p = pruefe_lesbarkeit(pdf, "A3quer", REGELN, ist=ist([m40]))
    assert sorted((x["regel"], x["merkmal"]) for x in p["maengel"]) == [("Z-LES-2", "ausserhalb"),
                                                                       ("Z-LES-2", "text_ueber_text")]


def test_hilfslinie_durch_koerper_gegenseite_auf_absatzkante_sw_rueckfall_6(scharf):
    """Messlauf Task 11, SpannplatteZ im SW-Rückfall (Z1-Z14NEG-*), D1@k1_skizze (6, Zeichenansicht3): Die Hilfslinien
    laufen vom Absatz (x = 244,94) nach links durch die ganze Platte und kreuzen den Umriss x = 236,94. Rechts lägen sie
    2 mm auf den Absatzkanten und träten am Umriss x = 246,94 aus (kein Queren, `_ohne_deckung`). Vorher zählte die
    Gegenseite diesen Austritt mit (2 zu 2, kein Befund); jetzt 2 zu 0 – ein echter Befund (im PNG sichtbar)."""
    v = "Zeichenansicht3"
    kanten = (((246.94, 194.44), (236.94, 194.44)), ((236.94, 254.44), (236.94, 194.44)),
              ((246.94, 254.44), (236.94, 254.44)), ((246.94, 254.44), (246.94, 212.44)),
              ((244.94, 212.44), (246.94, 212.44)), ((244.94, 209.44), (244.94, 212.44)),
              ((246.94, 209.44), (244.94, 209.44)), ((246.94, 209.44), (246.94, 194.44)),
              ((246.94, 212.44), (246.94, 200.94)))
    m = _mit_punkten(mass("D1@k1_skizze", 6, [((224.47, 218.79), (224.47, 212.44)), ((224.47, 212.44), (224.47, 209.44)),
                                              ((224.47, 209.44), (224.47, 196.302))],
                          [((243.94, 209.44), (223.47, 209.44)), ((243.94, 212.44), (223.47, 212.44))],
                          zahl=(218.51, 196.303, 224.889, 207.94), pfeile=((224.47, 209.44), (224.47, 212.44)),
                          ansicht=v), ((244.94, 209.44), (244.94, 212.44)))
    befunde, _ = lesbarkeit_geometrie(ist([m], ansichten=[ansicht(v, kanten)]), REGELN, None)
    koerper = [b["text"] for b in befunde if b["merkmal"] == "hilfslinie_durch_koerper"]
    assert koerper == ["hilfslinie_durch_koerper: Hilfslinien von D1@k1_skizze (6, Zeichenansicht3) kreuzen 2 "
                       "Körperkanten, auf der Gegenseite 0"]


@pytest.mark.parametrize("name, hilfslinien, punkte", [
    ("D2@k1_skizze", [((244.94, 211.44), (244.94, 174.5)), ((246.94, 211.44), (246.94, 174.5))],
     ((244.94, 212.44), (246.94, 212.44))),
    ("D4@k1_skizze", [((244.94, 211.44), (244.94, 182.5)), ((236.94, 223.44), (236.94, 182.5))],
     ((244.94, 212.44), (236.94, 224.44)))])
def test_hilfslinie_aus_der_nut_an_der_ecke_sw_rueckfall(scharf, name, hilfslinien, punkte):
    """Fix-Runde 1 Task 11, SpannplatteZ im SW-Rückfall (Z1-Z14NEG-*), D2@k1 (4) und D4@k1 (16), Zeichenansicht3: Die
    Hilfslinie läuft auf der Nutwand x = 244,94 bis zur Ecke (244,94/209,44) und danach durch den Körper bis zur
    Oberkante. Die Nutkante y = 209,44 geht dort nur nach rechts (Ecke, kein T): die Hilfslinie setzt die Nutwand fort
    und quert keine Kante. 1 zu 1 wie vor `_ohne_deckung` – kein Befund (die Gegenseite liefe 41 mm durch den Körper)."""
    v = "Zeichenansicht3"
    kanten = (((246.94, 194.44), (236.94, 194.44)), ((236.94, 254.44), (236.94, 194.44)),
              ((246.94, 254.44), (236.94, 254.44)), ((246.94, 254.44), (246.94, 212.44)),
              ((244.94, 212.44), (246.94, 212.44)), ((244.94, 209.44), (244.94, 212.44)),
              ((246.94, 209.44), (244.94, 209.44)), ((246.94, 209.44), (246.94, 194.44)),
              ((246.94, 212.44), (246.94, 200.94)))
    m = _mit_punkten(mass(name, 4, [((244.94, 176.5), (246.94, 176.5))], hilfslinien, ansicht=v), punkte)
    befunde, _ = lesbarkeit_geometrie(ist([m], ansichten=[ansicht(v, kanten)]), REGELN, None)
    assert [b["text"] for b in befunde if b["merkmal"] == "hilfslinie_durch_koerper"] == []


# --- Abschluss-Review I1 (06.12.2026): Bohrung in Kantenansicht bläht das Körperrechteck nicht auf --------------------

def _fremde_ansicht_mit_seitlicher_bohrung():
    """Seitenansicht 100…160 × 100…140 mit einer Bohrung Ø24 in Kantenansicht (Achse in der Blattebene) am rechten Rand;
    als Kreis ±r gerechnet läge ihr Rechteck bis x = 170 (Spannplatte Zeichenansicht3: +11,5 mm)."""
    from swki.zeichnung.anforderungen_setzen import Kante
    from swki.zeichnung.rueckleser import koerper

    rand = [Kante(None, a, e, (0.0,) * 3, (0.0,) * 3) for a, e in KOERPER]
    bohrung = Kante(None, (158.0, 120.0), (158.0, 120.0), (0.0,) * 3, (0.0,) * 3, kreis=((158.0, 120.0), 12.0))
    return koerper(rand + [bohrung], [None] * 4 + [(1.0, 0.0, 0.0)])


def test_fremde_hilfslinie_5_mm_neben_koerper_mit_bohrung_in_kantenansicht_kein_befund(scharf, pdf):
    kasten = _fremde_ansicht_mit_seitlicher_bohrung()
    assert kasten == (100.0, 100.0, 160.0, 140.0)
    haupt = IstAnsicht("Haupt", None, "ansicht", "1:1", None, koerper=(200, 100, 260, 140), kanten=())
    seite = IstAnsicht(SEITE, None, "ansicht", "1:1", None, koerper=kasten, kanten=tuple(KOERPER))
    # Hilfslinien der Hauptansicht links vom Körper, enden 5 mm neben der rechten Körperkante der Seitenansicht
    m = mass("20,00", 20.0, [((190, 110), (190, 130))], [((200, 110), (165, 110)), ((200, 130), (165, 130))],
             ansicht="Haupt")
    p = pruefe_lesbarkeit(pdf, "A3quer", REGELN, ist=ist([m], ansichten=[haupt, seite]))
    assert "hilfslinie_in_fremder_ansicht" not in [x["merkmal"] for x in p["maengel"]], p["maengel"]
    # dieselbe Hilfslinie reicht wirklich hinein, wenn sie den Körper erreicht (der Test ist nicht blind)
    m2 = mass("20,00", 20.0, [((190, 110), (190, 130))], [((200, 110), (158, 110)), ((200, 130), (158, 130))],
              ansicht="Haupt")
    p = pruefe_lesbarkeit(pdf, "A3quer", REGELN, ist=ist([m2], ansichten=[haupt, seite]))
    assert "hilfslinie_in_fremder_ansicht" in [x["merkmal"] for x in p["maengel"]]


def test_hinweislinie_kreuzt_braucht_kanten_ohne_kanten_nicht_voll_gelaufen():
    """Abschluss-Review Minor 1: die Ausnahmen (eigene Bohrung, auf Kante) brauchen die Kanten; ohne sie läuft die
    Teilprüfung nicht als „voll“ ohne Ausnahmen (Fehlalarm), sondern gilt als nicht geprüft."""
    ohne_kanten = IstAnsicht(SEITE, None, "ansicht", "1:1", None, koerper=_box(KOERPER), kanten=None)
    befunde, gruende = lesbarkeit_geometrie(ist([M38, M16], [BOHRUNG], [ohne_kanten]), REGELN, None)
    assert "hinweislinie_kreuzt_hilfslinie" in [g.split(" ", 1)[0] for g in gruende]
    assert [g for g in gruende if g.startswith("hinweislinie_kreuzt_hilfslinie ")][0].count("Kanten") == 1
    # die harte Teilprüfung (Maßlinie, Pfeilspitze, Hinweislinie) braucht keine Kanten
    assert "hinweislinie_kreuzt" not in [g.split(" ", 1)[0] for g in gruende]
