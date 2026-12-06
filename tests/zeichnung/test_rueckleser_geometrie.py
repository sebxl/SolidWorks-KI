"""Rückleser-Geometrie (Plan 2026-12-05 Task 8, Spike 05.12.2026): reine Umrechnungen der COM-Rohwerte in Blatt-mm.
Die Zahlen sind aus den Spike-Rohdaten abgeschrieben (BuchseZ Z1S4-bz, SpannplatteZ Z1S4-spz; `ansichten[*].masse[*].
anzeige`, `annotationen[*]`, `schnittlinien.info2`), Längen in m wie von SolidWorks geliefert."""

import math

import pytest

from swki.zeichnung import rueckleser as rl
from swki.zeichnung.anforderungen_setzen import Kante


def _nah(ist, soll, tol=1e-3) -> bool:
    """Verschachtelte Tupel/Listen von Zahlen gleich bis auf tol."""
    if isinstance(soll, (int, float)):
        return isinstance(ist, (int, float)) and abs(ist - soll) <= tol
    return (isinstance(ist, (list, tuple)) and len(ist) == len(soll)
            and all(_nah(a, b, tol) for a, b in zip(ist, soll)))


# --- Maß: Linien und Pfeile (Festlegung 1) ----------------------------------------------------------------------------

# BuchseZ, Schnittansicht A-A, RD1 (Ø 50 im Längsschnitt): zwei waagerechte Hilfslinien, eine senkrechte Maßlinie
RD1_LINIEN = [[0.0, 0.0, 0.0, 0.0, 0.18005999999999986, 0.21850000000000006, 0.012500000000000105, 0.0851734721766595,
               0.21849999999999972, 0.012500000000000105],
              [0.0, 0.0, 0.0, 0.0, 0.18006000000000003, 0.16850000000000007, 0.012500000000000105, 0.0851734721766597,
               0.16849999999999973, 0.012500000000000105],
              [0.0, 0.0, 0.0, 0.0, 0.08617347217665951, 0.21849999999999972, 0.012500000000000105, 0.0861734721766597,
               0.16849999999999973, 0.012500000000000105]]
RD1_PFEILE = [[0.08617347217665951, 0.21849999999999972, 0.012500000000000105, 3.5527136788005005e-15, -1.0, 0.0,
               0.003302, 0.001016, 1.0, 0.0, 0.0, 1.0],
              [0.0861734721766597, 0.16849999999999973, 0.012500000000000105, -3.5527136788005005e-15, 1.0, -0.0,
               0.003302, 0.001016, 1.0, 0.0, 0.0, 1.0]]
# RD9 „1,00 × 45°“: Pfeile außen, drei kollineare Maßlinienstücke und zwei Hilfslinien
RD9_LINIEN = [[0.0, 0.0, 0.0, 0.0, 0.12806, 0.17849999999999985, 0.012500000000000105, 0.1091199998253768,
               0.1784999999999998, 0.012500000000000105],
              [0.0, 0.0, 0.0, 0.0, 0.12905999999999995, 0.17749999999999988, 0.012500000000000105, 0.1091199998253768,
               0.17749999999999982, 0.012500000000000105],
              [0.0, 0.0, 0.0, 0.0, 0.1101199998253768, 0.1784999999999998, 0.012500000000000105, 0.1101199998253768,
               0.20409166842699034, 0.012500000000000105],
              [0.0, 0.0, 0.0, 0.0, 0.1101199998253768, 0.1784999999999998, 0.012500000000000105, 0.1101199998253768,
               0.17749999999999982, 0.012500000000000105],
              [0.0, 0.0, 0.0, 0.0, 0.1101199998253768, 0.17749999999999982, 0.012500000000000105, 0.1101199998253768,
               0.17114999999999983, 0.012500000000000105]]
RD9_PFEILE = [[0.1101199998253768, 0.1784999999999998, 0.012500000000000105, -2.9021923753092e-15, 1.0, -0.0, 0.003302,
               0.001016, 1.0, 0.0, 0.0, 1.0],
              [0.1101199998253768, 0.17749999999999982, 0.012500000000000105, 2.9021923753092e-15, -1.0, 0.0, 0.003302,
               0.001016, 1.0, 0.0, 0.0, 1.0]]
# SpannplatteZ, Einzelheit Z, D1@r1 (R4 in der Einzelheit): ein Pfeil, zwei kollineare Stücke
R4_LINIEN = [[0.0, 0.0, 0.0, 0.0, 0.3564440260967538, 0.2116240380010419, -0.0019000000000000006, 0.3697436861759754,
              0.2048475227210535, -0.0019000000000000006],
             [0.0, 0.0, 0.0, 0.0, 0.3564440260967538, 0.2116240380010419, -0.0019000000000000006, 0.3528800000000003,
              0.21344000000000007, -0.0019000000000000006]]
R4_PFEILE = [[0.3564440260967538, 0.2116240380010419, -0.0019000000000000006, 0.8910065241883707, -0.4539904997395416,
              0.0, 0.003302, 0.001016, 1.0, 0.0, -6.982962677686267e-15, -1.0]]


def _zerlege(linien, pfeile):
    return rl.zerlege_linien([rl.strecke_aus_linie(x) for x in linien], [rl.pfeil_aus_roh(x) for x in pfeile])


def test_rohwerte_in_blatt_mm_ohne_z():
    assert _nah(rl.strecke_aus_linie(RD1_LINIEN[2]), ((86.173, 218.5), (86.173, 168.5)))
    spitze, richtung = rl.pfeil_aus_roh(R4_PFEILE[0])
    assert _nah(spitze, (356.444, 211.624)) and _nah(richtung, (0.891, -0.454))


def test_durchmesser_im_laengsschnitt_eine_masslinie_zwei_hilfslinien():
    masslinie, uebrige = _zerlege(RD1_LINIEN, RD1_PFEILE)
    assert _nah(masslinie, (((86.173, 218.5), (86.173, 168.5)),))
    assert _nah(sorted(uebrige), sorted([((180.06, 218.5), (85.173, 218.5)), ((180.06, 168.5), (85.173, 168.5))]))


def test_pfeile_aussen_drei_kollineare_stuecke_geordnet():
    """„1,00 × 45°“: die Stücke 177,5→171,15, 178,5→177,5, 178,5→204,09 bilden die Maßlinie; sortiert entlang der
    Richtung und gleich orientiert, sodass masslinie[0][0] und masslinie[-1][1] die äußersten Enden sind."""
    masslinie, uebrige = _zerlege(RD9_LINIEN, RD9_PFEILE)
    assert len(masslinie) == 3 and len(uebrige) == 2
    ys = sorted([171.15, 177.5, 178.5, 204.092])
    enden = {round(masslinie[0][0][1], 2), round(masslinie[-1][1][1], 2)}
    assert enden == {round(ys[0], 2), round(ys[-1], 2)}
    for s in masslinie:
        assert _nah((s[0][0], s[1][0]), (110.12, 110.12))
    for s, t in zip(masslinie, masslinie[1:]):   # Kette: Ende des einen = Anfang des nächsten
        assert _nah(s[1], t[0])


def test_radius_ein_pfeil_zwei_stuecke():
    masslinie, uebrige = _zerlege(R4_LINIEN, R4_PFEILE)
    assert uebrige == ()
    assert _nah(masslinie, (((352.88, 213.44), (356.444, 211.624)), ((356.444, 211.624), (369.744, 204.848))))


def test_ohne_pfeil_keine_masslinie():
    assert rl.zerlege_linien([((0.0, 0.0), (10.0, 0.0))], []) is None
    # ein Pfeil, aber keine Linie durch seine Spitze in seiner Richtung
    assert rl.zerlege_linien([((0.0, 0.0), (10.0, 0.0))], [((5.0, 3.0), (1.0, 0.0))]) is None


def test_linie_der_laenge_null_zaehlt_nicht():
    masslinie, uebrige = rl.zerlege_linien([((0.0, 0.0), (0.0, 0.0)), ((0.0, 0.0), (10.0, 0.0))],
                                           [((0.0, 0.0), (1.0, 0.0))])
    assert masslinie == (((0.0, 0.0), (10.0, 0.0)),) and uebrige == ()


# --- Textanker und PDF-Rechteck (Festlegung 3) -------------------------------------------------------------------------

PDF = [("A", (281.69, 228.77, 287.96, 240.34)), ("4 × Ø6 – durch", (304.43, 201.06, 337.29, 207.44)),
       ("TK Ø40", (304.43, 196.53, 319.68, 202.91)), ("50,00", (80.16, 190.32, 86.54, 203.25)),
       ("32,00 k6 E", (88.1, 139.05, 94.54, 167.0)), ("8,00", (167.92, 229.02, 179.56, 235.4)),
       ("30,00", (96.16, 190.32, 102.54, 203.25)), ("1,00 × 45°", (104.16, 180.0, 110.54, 204.09)),
       ("SCHNITT A-A", (137.53, 151.35, 180.59, 162.93)), ("R4,00", (356.63, 204.41, 372.42, 216.66)),
       ("0,02", (185.83, 112.29, 194.88, 118.67)), ("Ra 0,8", (56.79, 217.66, 70.57, 224.04)),
       ("EINZELHEIT Z", (309.05, 263.47, 354.71, 275.04)), ("MAßSTAB 1 : 1", (315.8, 255.25, 347.96, 266.83))]


def _anker(texte):
    return [rl.anker_aus_roh(t, p, h, w) for t, p, h, w in texte]


def test_waagerecht_anker_unten_links():
    anker = _anker([(" 8,00 ", [0.16792249951273205, 0.2294400000000001, 0.012500000000000082], 0.0035,
                     1.0658141036401503e-14)])
    assert _nah(anker[0][1], (167.922, 229.44)) and _nah(anker[0][2], 3.5)
    assert rl.rechteck_aus_pdf(anker, PDF) == (167.92, 229.02, 179.56, 235.4)


def test_senkrecht_mit_steuertext_ohne_treffer_als_quadrat():
    """Ø50 im Längsschnitt (π/2): Anker = (PDF-x1 − 0,42; PDF-y0); `<MOD-DIAM>` hat keinen PDF-Treffer und wird ein
    Quadrat der Texthöhe in Leserichtung (nach +y, Kopf nach −x); Leertexte zählen nicht."""
    anker = _anker([(" ", [0.08611999999999981, 0.18374897534400234, 0.012500000000000193], 0.0035, 1.5707963267949072),
                    ("<MOD-DIAM>", [0.08617347217665965, 0.18504203094076374, 0.012500000000000193], 0.0035,
                     1.5707963267949072),
                    ("50,00 ", [0.08611999999999974, 0.19032046845555314, 0.012500000000000193], 0.0035,
                     1.5707963267949072)])
    assert _nah(rl.rechteck_aus_pdf(anker, PDF), (80.16, 185.042, 86.54, 203.25))


def test_zeilen_ueberlappen_naechste_ecke_gewinnt():
    """Hinweis „4 × Ø6 – durch / TK Ø40“: die PDF-Zeilen (6,38 mm hoch, 4,5 mm Abstand) überlappen; der Anker der
    ersten Zeile liegt auch im kleineren Rechteck der zweiten. Es zählt das Rechteck, dessen erwartete Ecke am Anker
    liegt, nicht das kleinste."""
    anker = _anker([("4 × Ø6 – durch", [0.30442542316691085, 0.20147758847006497, -0.022], 0.0035, 0.0),
                    ("TK Ø40", [0.30442542316691085, 0.19695189393960771, -0.022], 0.0035, 0.0)])
    assert rl.rechteck_aus_pdf(anker, PDF) == (304.43, 196.53, 337.29, 207.44)


def test_schraeg_anker_im_rechteck():
    anker = _anker([(" R4,00 ", [0.3568169605425392, 0.21135367687531748, -0.0019000000000000395], 0.0035,
                     5.811946409141133)])
    assert rl.rechteck_aus_pdf(anker, PDF) == (356.63, 204.41, 372.42, 216.66)


def test_echter_text_ohne_treffer_none():
    anker = _anker([("50,00 ", [0.2, 0.05, 0.0], 0.0035, 0.0)])
    assert rl.rechteck_aus_pdf(anker, PDF) is None
    assert rl.rechteck_aus_pdf(_anker([(" ", [0.2, 0.05, 0.0], 0.0035, 0.0)]), PDF) is None   # nichts Lesbares


def test_steuertext_mit_treffer_nimmt_das_rechteck():
    """`<MOD-EP>` steht im PDF in der Zeile „32,00 k6 E“."""
    anker = _anker([("32,00 k6 ", [0.09412, 0.13905, 0.0125], 0.0035, math.pi / 2),
                    ("<MOD-EP>", [0.09417, 0.15821, 0.0125], 0.0035, math.pi / 2)])
    assert rl.rechteck_aus_pdf(anker, PDF) == (88.1, 139.05, 94.54, 167.0)


def test_rang_nur_quer_zur_leserichtung():
    """Review M1: unter überlappenden PDF-Zeilen zählt nur der Versatz quer zur Leserichtung (waagerecht |y − (y0 +
    0,42)|); wie weit der Anker hinter dem Zeilenanfang steht, ist egal (Zeile A ist länger, B nur näher an der Ecke)."""
    a, b = (300.0, 200.0, 340.0, 206.4), (310.0, 195.5, 330.0, 201.9)
    assert rl.rechteck_aus_pdf([("X", (325.0, 200.42), 3.5, 0.0)], [("A", a), ("B", b)]) == a
    assert rl.rechteck_aus_pdf([("X", (325.0, 200.42), 3.5, 0.0)], [("B", b), ("A", a)]) == a
    # senkrecht: quer ist x (x1 − 0,42)
    s1, s2 = (90.0, 100.0, 96.4, 140.0), (94.5, 110.0, 100.9, 130.0)
    assert rl.rechteck_aus_pdf([("X", (95.98, 120.0), 3.5, math.pi / 2)], [("1", s2), ("2", s1)]) == s1


# --- Angaben: Hinweislinien und Kasten (Festlegungen 5, 6) -----------------------------------------------------------

RA_HL = [0.049789, 0.213082, 0.04367695213098712, 0.08677259555715774, 0.20260152393450653, 0.004749999999999993]
RA_LINIEN = [[0.0, 0.0, 0.0, 0.0, 0.049789, 0.213082, 0.04367695213098712, 0.08677259555715774, 0.20260152393450653,
              0.004749999999999993],
             [0.0, 0.0, 0.0, 0.0, 0.049789, 0.213082, 0.0, 0.04683955, 0.21808175, 0.0],
             [0.0, 0.0, 0.0, 0.0, 0.05273845, 0.21808175, 0.0, 0.04683955, 0.21808175, 0.0],
             [0.0, 0.0, 0.0, 0.0, 0.049789, 0.213082, 0.0, 0.0556879, 0.2230815, 0.0],
             [0.0, 0.0, 0.0, 0.0, 0.0556879, 0.2230815, 0.0, 0.07045517019498607, 0.2230815, 0.0]]


def test_hinweislinie_als_polylinie_ohne_z():
    assert _nah(rl.polylinie_aus_feld(RA_HL), ((49.789, 213.082), (86.773, 202.602)))
    assert rl.polylinie_aus_feld([]) == ()


def test_kasten_rauheit_ohne_hinweislinie():
    """Rauheitssymbol „Ra 0,8“ (SpannplatteZ): Haken aus den DisplayData-Linien, die Hinweislinie (gleiche Strecke in
    den Linien) zählt nicht; vereinigt mit dem Text aus dem PDF."""
    hl = (rl.polylinie_aus_feld(RA_HL),)
    text = rl.rechteck_aus_pdf(_anker([("Ra 0,8", [0.056789, 0.218081749825377, 0.0], 0.0035, 0.0)]), PDF)
    kasten = rl.kasten_der_angabe(text, [rl.strecke_aus_linie(x) for x in RA_LINIEN], hl)
    assert _nah(kasten, (46.84, 213.082, 70.57, 224.04))


def test_kasten_toleranzrahmen_mit_symbol_als_steuertext():
    """Toleranzrahmen ⏥ 0,02 (Schnitt C-C): `<IGTOL-FLAT>` hat keinen PDF-Text (Symbol) und zählt als Steuertext;
    der Rahmen kommt aus den Linien, die Hinweislinie nicht."""
    hl = (rl.polylinie_aus_feld([0.177092, 0.115489, 0.0, 0.1700207075208914, 0.12255999999999984, 0.015]),)
    linien = [((177.092, 118.989), (177.092, 111.989)), ((177.092, 111.989), (196.452, 111.989)),
              ((196.452, 118.989), (177.092, 118.989)), ((184.092, 118.989), (184.092, 111.989)),
              ((177.092, 115.489), (170.021, 122.56))]
    text = rl.rechteck_aus_pdf(_anker([("<IGTOL-FLAT>", [0.1777045, 0.11330150017462298, 0.0], 0.0027779527603755834,
                                        0.0),
                                       ("0,02", [0.18574648652803857, 0.11271087482984736, 0.0], 0.0035, 0.0)]), PDF)
    assert text is not None
    assert _nah(rl.kasten_der_angabe(text, linien, hl), (177.092, 111.989, 196.452, 118.989))


def test_kasten_ohne_text_nur_linien_und_ohne_alles_none():
    assert rl.kasten_der_angabe(None, [((0.0, 0.0), (2.0, 3.0))], ()) == (0.0, 0.0, 2.0, 3.0)
    assert rl.kasten_der_angabe(None, [], ()) is None


# --- Kanten (Festlegung 7) ---------------------------------------------------------------------------------------------

def _k(a, e, kreis=None, punkt=False):
    return Kante(None, a, e, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), kreis=kreis, punkt=punkt)


def test_kanten_gerade_vollkreis_bogen_punkt():
    kanten = [_k((0.0, 0.0), (10.0, 0.0)),
              _k((15.0, 50.0), (15.0, 50.0), kreis=((10.0, 50.0), 5.0)),                 # Vollkreis: 24-Eck
              _k((306.88, 213.44), (310.88, 209.44), kreis=((310.88, 213.44), 4.0)),     # Viertelbogen R4
              _k((1.0, 1.0), (1.0, 1.0), punkt=True)]
    s = rl.kanten_strecken(kanten)
    assert s[0] == ((0.0, 0.0), (10.0, 0.0))
    voll = s[1:25]
    assert len(voll) == 24 and all(abs(math.dist(p, (10.0, 50.0)) - 5.0) < 1e-3 for q in voll for p in q)  # auf µm
    bogen = s[25:]
    assert len(bogen) == 6 and _nah(bogen[0][0], (306.88, 213.44)) and _nah(bogen[-1][1], (310.88, 209.44))
    # kürzerer Weg: alle Punkte unten links der Mitte (Ecke der Tasche), keiner oben rechts
    assert all(p[0] <= 310.88 + 1e-6 and p[1] <= 213.44 + 1e-6 for q in bogen for p in q)


def test_kreis_mit_achse_senkrecht_zum_blatt_bleibt_polygon():
    """Fix Task 8 (Kantenansicht): Achse ⟂ Blatt (|z| ≥ 0,5) → Vollkreis/Bogen wie bisher."""
    voll = rl.kreis_strecken((10.0, 50.0), 5.0, (15.0, 50.0), (15.0, 50.0), (0.0, 0.0, -1.0))
    assert len(voll) == 24 and all(abs(math.dist(p, (10.0, 50.0)) - 5.0) < 1e-3 for q in voll for p in q)
    bogen = rl.kreis_strecken((310.88, 213.44), 4.0, (306.88, 213.44), (310.88, 209.44), (0.3, 0.0, 0.9))
    assert len(bogen) == 6
    assert rl.kreis_strecken((10.0, 50.0), 5.0, (15.0, 50.0), (15.0, 50.0), None) == voll   # Achse unbekannt


def test_kreis_mit_achse_in_der_blattebene_wird_strecke():
    """Achse in der Blattebene (|z| < 0,5): Strecke der Länge 2r durch die Mitte, quer zur projizierten Achse
    (BuchseZ Schnitt A-A: Bohrungs- und Absatzkreise, Achse waagerecht → senkrechte Strecke)."""
    s = rl.kreis_strecken((200.0, 150.0), 25.0, (200.0, 175.0), (200.0, 175.0), (2.0, 0.0, 0.1))
    assert len(s) == 1 and _nah(sorted(s[0]), [(200.0, 125.0), (200.0, 175.0)])
    schraeg = rl.kreis_strecken((0.0, 0.0), 1.0, (0.0, 1.0), (0.0, 1.0), (1.0, 1.0, 0.0))[0]
    assert _nah(math.dist(*schraeg), 2.0) and _nah(sum(schraeg[0]) + sum(schraeg[1]), 0.0)   # quer zu (1, 1)
    assert abs((schraeg[1][0] - schraeg[0][0]) + (schraeg[1][1] - schraeg[0][1])) < 1e-3     # ⟂ (1, 1)


def test_bogen_in_kantenansicht_zwischen_den_enden():
    assert rl.kreis_strecken((0.0, 0.0), 5.0, (0.0, -5.0), (0.0, 3.0), (1.0, 0.0, 0.0)) == (((0.0, -5.0), (0.0, 3.0)),)


def test_kanten_strecken_mit_achsen():
    kanten = [_k((0.0, 0.0), (10.0, 0.0)), _k((200.0, 175.0), (200.0, 175.0), kreis=((200.0, 150.0), 25.0)),
              _k((15.0, 50.0), (15.0, 50.0), kreis=((10.0, 50.0), 5.0))]
    s = rl.kanten_strecken(kanten, achsen=[None, (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)])
    assert s[0] == ((0.0, 0.0), (10.0, 0.0)) and _nah(sorted(s[1]), [(200.0, 125.0), (200.0, 175.0)])
    assert len(s) == 2 + 24


class _Vektor:
    def __init__(self, d):
        self.d = d

    def MultiplyTransform(self, t):
        return _Vektor([x * t for x in self.d])   # Attrappe: Transformation = Faktor

    @property
    def ArrayData(self):
        return self.d


class _Mu:
    def CreateVector(self, d):
        return _Vektor(list(getattr(d, "value", d)))   # r8_array: VARIANT mit .value


class _Kurve:
    def __init__(self, params):
        self.CircleParams = params


class _Kantenobjekt:
    def __init__(self, params=None):
        self.params = params

    def GetCurve(self):
        if self.params is None:
            raise RuntimeError("COM")
        return _Kurve(self.params)


class _ViewT:
    ModelToViewTransform = 2.0


def test_kreisachsen_aus_der_kurve_in_die_ansicht():
    gerade = Kante(_Kantenobjekt(), (0.0, 0.0), (1.0, 0.0), (0.0,) * 3, (0.0,) * 3)
    kreis = Kante(_Kantenobjekt([0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.025]), (0.0, 1.0), (0.0, 1.0), (0.0,) * 3, (0.0,) * 3,
                  kreis=((0.0, 0.0), 1.0))
    kaputt = Kante(_Kantenobjekt(), (0.0, 1.0), (0.0, 1.0), (0.0,) * 3, (0.0,) * 3, kreis=((0.0, 0.0), 1.0))
    meldungen = []
    assert rl._kreisachsen(_Mu(), _ViewT(), [gerade, kreis], "Schnittansicht A-A", meldungen) == [None, (2.0, 0.0, 0.0)]
    assert meldungen == []
    # Review I1: ein Kreis ohne Lage → die ganze Ansicht ohne Achsen (None), einmal gemeldet
    assert rl._kreisachsen(_Mu(), _ViewT(), [gerade, kreis, kaputt, kaputt], "Schnittansicht A-A", meldungen) is None
    assert meldungen == ["GEOMETRIE_UNGELESEN: Schnittansicht A-A – Kanten: Kreislage unbekannt"]
    meldungen = []
    assert rl._kreisachsen(None, _ViewT(), [kreis], "V", meldungen) is None   # ohne MathUtility
    assert meldungen == ["GEOMETRIE_UNGELESEN: V – Kanten: Kreislage unbekannt"]
    assert rl._kreisachsen(None, _ViewT(), [gerade], "V", []) == [None]   # ohne Kreis nichts zu lesen


def test_kanten_der_ansicht_ohne_kreislage_none_und_datenluecke():
    """Review I1: ein Phantomkreis darf nicht in `kanten` landen – unbekannte Kreislage macht die Kanten der Ansicht
    None, `pruefen._datenluecken` nennt sie."""
    from swki.zeichnung import pruefen
    from swki.zeichnung.ist import Ist, IstAnsicht

    kaputt = Kante(_Kantenobjekt(), (0.0, 1.0), (0.0, 1.0), (0.0,) * 3, (0.0,) * 3, kreis=((0.0, 0.0), 1.0))
    v = _View()
    v.ModelToViewTransform = 1.0
    meldungen = []
    kanten = rl._kanten_der_ansicht(v, "Schnittansicht A-A", rl.SCHNITT, [kaputt], meldungen, mu=_Mu())
    assert kanten is None
    assert meldungen == ["GEOMETRIE_UNGELESEN: Schnittansicht A-A – Kanten: Kreislage unbekannt"]
    ist = Ist("A3", "1:1", (IstAnsicht("Schnittansicht A-A", None, "ansicht", "1:1", None, (0.0, 0.0, 1.0, 1.0),
                                       kanten=kanten),), (), ())
    assert "Schnittansicht A-A" in pruefen._datenluecken(ist, {})["kanten"]


def test_kanten_der_ansicht_zeichnet_kreis_in_kantenansicht_als_strecke():
    kreis = Kante(_Kantenobjekt([0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.025]), (200.0, 175.0), (200.0, 175.0), (0.0,) * 3,
                  (0.0,) * 3, kreis=((200.0, 150.0), 25.0))
    v = _View()
    v.ModelToViewTransform = 1.0
    meldungen = []
    aus = rl._kanten_der_ansicht(v, "Schnittansicht A-A", rl.SCHNITT, [kreis], meldungen, mu=_Mu())
    assert len(aus) == 1 and _nah(sorted(aus[0]), [(200.0, 125.0), (200.0, 175.0)]) and meldungen == []


def test_einzelheit_auf_den_rahmen_beschnitten():
    rahmen = (291.14, 195.70, 372.62, 253.18)
    kanten = [_k((280.0, 220.0), (300.0, 220.0)), _k((200.0, 220.0), (250.0, 220.0)),
              _k((310.88, 209.44), (352.88, 209.44))]
    assert _nah(rl.kanten_strecken(kanten, rahmen), (((291.14, 220.0), (300.0, 220.0)),
                                                       ((310.88, 209.44), (352.88, 209.44))))


# --- Schnittlinie (Festlegung 8) ---------------------------------------------------------------------------------------

INFO_BUCHSE = [1.0, -1.0, 1.0, 4.0, 0.0, 0.03594000000000011, 0.0, 0.0, -0.03594000000000011, 0.0, 0.28794000000000014,
               0.2274400000000001, 0.0, 0.27594000000000013, 0.2274400000000001, 0.0, 0.006, 0.003, 1.0,
               0.28794000000000014, 0.15955999999999987, 0.0, 0.27594000000000013, 0.15955999999999987, 0.0, 0.006,
               0.003, 1.0, 0.2822440529247912, 0.23777708913649034, 0.0, 0.2822440529247912, 0.15611774931754863, 0.0,
               0.00635]
INFO_SPZ = [1.0, -1.0, 1.0, 4.0, -0.12187999999999999, 0.0, 0.0, 0.12187999999999999, 0.0, 0.0, 0.06611999999999973,
            0.2364400000000001, 0.0, 0.06611999999999973, 0.22444000000000008, 0.0, 0.006, 0.003, 1.0,
            0.18399999999999972, 0.2364400000000001, 0.0, 0.18399999999999972, 0.22444000000000008, 0.0, 0.006, 0.003,
            1.0, 0.05637360167130893, 0.2364400000000001, 0.0, 0.18678468523676853, 0.2364400000000001, 0.0, 0.00635]


def test_schnittlinie_buchse():
    ((b, linie, pfeile),) = rl.schnittlinien_aus_info(INFO_BUCHSE, (275.94, 193.5), 1.0, ["A"])
    assert b == "A"
    assert _nah(linie, ((275.94, 229.44), (275.94, 157.56)))
    assert _nah(pfeile, ((275.94, 227.44), (275.94, 159.56)))


def test_schnittlinie_massstab_1_2_beide_lesarten_passen_naechste_enden():
    """SpannplatteZ (Ansicht 1:2): Die Pfeilenden liegen mit Faktor 1 und mit dem Ansichtsmaßstab auf der Linie; es
    gilt der Faktor, bei dem die Pfeile an den Linienenden sitzen (Maßstab: 2 mm, Faktor 1: 63 mm)."""
    ((b, linie, _),) = rl.schnittlinien_aus_info(INFO_SPZ, (125.06, 224.44), 0.5, ["C"])
    assert b == "C" and _nah(linie, ((64.12, 224.44), (186.0, 224.44)))


def test_schnittlinie_pfeile_nicht_auf_der_linie_none():
    falsch = list(INFO_BUCHSE)
    falsch[4] = 0.01   # Segment um 10 mm verschoben: kein Faktor bringt die Pfeilenden auf die Linie
    falsch[7] = 0.01
    ((b, linie, _),) = rl.schnittlinien_aus_info(falsch, (275.94, 193.5), 1.0)
    assert b is None and linie is None


# --- Lage der Beschriftung (Festlegung 9) ------------------------------------------------------------------------------

def test_beschriftung_an_textgrenze():
    assert rl.ist_beschriftung(["SCHNITT ", "A-A"], "A-A")
    assert rl.ist_beschriftung(["EINZELHEIT ", "Z", "MAßSTAB", " ", "1 : 1"], "Z")
    assert not rl.ist_beschriftung(["4 × Ø6 – durch", "TK Ø40"], "A-A")
    assert not rl.ist_beschriftung(["BEZUG", "XZ"], "Z")   # nur ganze Wörter


# --- COM-Teile mit Attrappen (Festlegungen 1–11) ---------------------------------------------------------------------

class _Daten:
    """IDisplayData-Attrappe aus Spike-Rohwerten (Texte als (Text, Position, Höhe, Winkel))."""

    def __init__(self, linien=(), pfeile=(), texte=(), fehler=False):
        self.linien, self.pfeile, self.texte, self.fehler = list(linien), list(pfeile), list(texte), fehler

    def GetLineCount(self):
        if self.fehler:
            raise RuntimeError("COM")
        return len(self.linien)

    def GetLineAtIndex3(self, i):
        return self.linien[i]

    def GetArrowHeadCount(self):
        return len(self.pfeile)

    def GetArrowHeadAtIndex2(self, i):
        return self.pfeile[i]

    def GetTextCount(self):
        return len(self.texte)

    def GetTextAtIndex(self, i):
        return self.texte[i][0]

    def GetTextPositionAtIndex(self, i):
        return self.texte[i][1]

    def GetTextHeightAtIndex(self, i):
        return self.texte[i][2]

    def GetTextAngleAtIndex(self, i):
        return self.texte[i][3]


class _Dd:
    def __init__(self, daten):
        self._d = daten

    def GetDisplayData(self):
        return self._d


RD1_TEXTE = [(" ", [0.08611999999999981, 0.18374897534400234, 0.0125], 0.0035, 1.5707963267949072),
             ("<MOD-DIAM>", [0.08617347217665965, 0.18504203094076374, 0.0125], 0.0035, 1.5707963267949072),
             ("50,00 ", [0.08611999999999974, 0.19032046845555314, 0.0125], 0.0035, 1.5707963267949072)]


def test_mass_geometrie_aus_den_anzeigedaten():
    meldungen = []
    zahl, masslinie, pfeile = rl._mass_geometrie(_Dd(_Daten(RD1_LINIEN, RD1_PFEILE, RD1_TEXTE)), "durchmesser",
                                                 "RD1", "Schnittansicht A-A", PDF, meldungen)
    assert meldungen == []
    assert _nah(zahl, (80.16, 185.042, 86.54, 203.25))
    assert _nah(masslinie, (((86.173, 218.5), (86.173, 168.5)),)) and _nah(pfeile, ((86.173, 218.5), (86.173, 168.5)))


def test_mass_ohne_pdf_zahl_none_ohne_eigene_meldung():
    meldungen = []
    zahl, masslinie, _ = rl._mass_geometrie(_Dd(_Daten(RD1_LINIEN, RD1_PFEILE, RD1_TEXTE)), "durchmesser", "RD1",
                                            "S", None, meldungen)
    assert zahl is None and masslinie is not None and meldungen == []   # die Meldung „kein PDF“ steht einmal am Blatt


def test_winkelmass_ohne_masslinie_ohne_meldung():
    meldungen = []
    zahl, masslinie, pfeile = rl._mass_geometrie(_Dd(_Daten(RD1_LINIEN, RD1_PFEILE, RD1_TEXTE)), "winkel", "W1", "S",
                                                 PDF, meldungen)
    assert masslinie is None and pfeile is not None and zahl is not None and meldungen == []


def test_mass_geometrie_luecken_werden_gemeldet():
    meldungen = []
    zahl, masslinie, pfeile = rl._mass_geometrie(_Dd(_Daten(RD1_LINIEN, [], [("50,00", [0.2, 0.05, 0.0], 0.0035,
                                                                                    0.0)])),
                                                 "laenge", "D1", "S", PDF, meldungen)
    assert (zahl, masslinie, pfeile) == (None, None, ())
    assert meldungen == ["GEOMETRIE_UNGELESEN: S – Maßlinie D1: kein Pfeil",
                         "GEOMETRIE_UNGELESEN: S – Maßzahl D1: kein Text im PDF am Anker"]
    meldungen = []
    zahl, masslinie, pfeile = rl._mass_geometrie(_Dd(_Daten(fehler=True, texte=RD1_TEXTE)), "laenge", "D1", "S", PDF,
                                                 meldungen)
    assert masslinie is None and pfeile is None and zahl is not None   # nur das Datum fällt aus (Festlegung 11)
    assert meldungen == ["GEOMETRIE_UNGELESEN: S – Maßlinie D1: Linien oder Pfeile nicht lesbar (RuntimeError)"]


class _AnnGeo:
    def __init__(self, hinweislinien=(), daten=None, typ=6, fehler=False):
        self.hl, self.daten, self.typ, self.fehler = list(hinweislinien), daten, typ, fehler

    def GetLeaderCount(self):
        if self.fehler:
            raise RuntimeError("COM")
        return len(self.hl)

    def GetLeaderPointsAtIndex(self, i):
        return self.hl[i]

    def GetDisplayData(self):
        return self.daten

    def GetType(self):
        return self.typ


def test_angabe_hinweislinien_und_kasten():
    from swki.zeichnung.ist import IstAngabe

    a = IstAngabe("rauheit", "Zeichenansicht1", "Ra 0,8", None, None, ())
    ann = _AnnGeo([RA_HL], _Daten(RA_LINIEN, texte=[("Ra 0,8", [0.056789, 0.218081749825377, 0.0], 0.0035, 0.0)]))
    meldungen = []
    b = rl._angabe_geometrie(ann, a, "Zeichenansicht1", PDF, meldungen)
    assert meldungen == [] and _nah(b.hinweislinien, (((49.789, 213.082), (86.773, 202.602)),))
    assert _nah(b.rechteck, (46.84, 213.082, 70.57, 224.04))
    # ohne PDF: Hinweislinien gelesen, Kasten None ohne eigene Meldung
    c = rl._angabe_geometrie(ann, a, "Zeichenansicht1", None, meldungen)
    assert c.hinweislinien == b.hinweislinien and c.rechteck is None and meldungen == []
    # Hinweislinien unlesbar: beide None (ohne sie ist der Kasten nicht von der Hinweislinie zu trennen)
    d = rl._angabe_geometrie(_AnnGeo(fehler=True), a, "Zeichenansicht1", PDF, meldungen)
    assert d.hinweislinien is None and d.rechteck is None
    assert meldungen == ["GEOMETRIE_UNGELESEN: Zeichenansicht1 – Hinweislinien „Ra 0,8“: nicht lesbar (RuntimeError)"]


def test_angabe_ohne_hinweislinie_leeres_tupel():
    from swki.zeichnung.ist import IstAngabe

    a = IstAngabe("hinweis", "Blatt1", "SCHNITT A-A", None, None, ())
    ann = _AnnGeo([], _Daten(texte=[("SCHNITT ", [0.1375251063382626, 0.15211409696638567, 0.0], 0.00635, 0.0),
                                    ("A-A", [0.17214142393827442, 0.15294930565431697, 0.0], 0.0035, 0.0)]))
    b = rl._angabe_geometrie(ann, a, "Blatt1", PDF, [])
    assert b.hinweislinien == () and b.rechteck == (137.53, 151.35, 180.59, 162.93)


class _View:
    def __init__(self, annotationen=(), info=None, strings=(), position=(0.0, 0.0), massstab=1.0, outline=None,
                 fehler=False):
        self.ann, self.info, self.strings = list(annotationen), info, list(strings)
        self.Position, self.ScaleDecimal, self.outline, self.fehler = list(position), massstab, outline, fehler

    def GetAnnotations(self):
        return self.ann

    def GetSectionLineCount2(self, groesse):
        if self.fehler:
            raise RuntimeError("COM")
        return 1 if self.info else 0

    def GetSectionLineInfo2(self):
        return self.info

    def GetSectionLineStrings(self):
        return self.strings

    def GetOutline(self):
        return self.outline


def test_schnittlinien_der_elternansicht():
    meldungen = []
    aus = rl._schnittlinien(_View(info=INFO_BUCHSE, strings=["A"], position=(0.27594000000000013, 0.19349999999999998)),
                            "Zeichenansicht1", meldungen)
    assert list(aus) == ["A"] and _nah(aus["A"], ((275.94, 229.44), (275.94, 157.56))) and meldungen == []
    assert rl._schnittlinien(_View(), "Zeichenansicht3", meldungen) == {} and meldungen == []
    assert rl._schnittlinien(_View(fehler=True), "Zeichenansicht1", meldungen) == {}
    assert meldungen == ["GEOMETRIE_UNGELESEN: Zeichenansicht1 – Schnittlinie: nicht lesbar (RuntimeError)"]


def test_schnittlinie_an_die_schnittansicht():
    from swki.zeichnung.ist import IstAnsicht

    schnitt = IstAnsicht("Schnittansicht A-A", None, "schnitt", "1:1", "A-A")
    andere = IstAnsicht("Schnittansicht B-B", None, "schnitt", "1:1", "B-B")
    meldungen = []
    aus = rl._schnittlinien_zuordnen([IstAnsicht("Zeichenansicht1", "haupt", "ansicht", "1:1", None), schnitt, andere],
                                     {"A": ((1.0, 2.0), (1.0, 9.0))}, meldungen)
    assert aus[1].schnittlinie == ((1.0, 2.0), (1.0, 9.0)) and aus[0].schnittlinie is None
    assert aus[2].schnittlinie is None
    assert meldungen == ["GEOMETRIE_UNGELESEN: Schnittansicht B-B – Schnittlinie B-B: in keiner Ansicht gelesen"]


def test_lage_der_beschriftung_aus_der_notiz():
    notiz = _AnnGeo(daten=_Daten(texte=[("EINZELHEIT ", [0.3090460420298579, 0.26422659608662136, 0.0], 0.00635, 0.0),
                                        ("Z", [0.35247298783540754, 0.26506180477455266, 0.0], 0.0035, 0.0),
                                        ("MAßSTAB", [0.31579798727214364, 0.2568509017409385, 0.0], 0.0035, 0.0),
                                        (" ", [0.3365646534311774, 0.25601569340225316, 0.0], 0.00635, 0.0),
                                        ("1 : 1", [0.3389106251943114, 0.2568509017409385, 0.0], 0.0035, 0.0)]))
    kreuz = _AnnGeo(typ=13)
    v = _View([kreuz, notiz])
    assert rl._beschriftung_lage(v, "Z", PDF) == (309.05, 255.25, 354.71, 275.04)
    assert rl._beschriftung_lage(v, "Y", PDF) is None
    assert rl._beschriftung_lage(v, "Z", None) is None


class _AnnKaputt:
    def GetType(self):
        raise RuntimeError("COM")


class _ViewKaputt:
    def GetAnnotations(self):
        raise RuntimeError("COM")


def test_lage_der_beschriftung_com_fehler_gemeldet():
    """Review M3: COM-Fehler nicht still – einmal je Ansicht GEOMETRIE_UNGELESEN, wenn die Beschriftung nicht gefunden
    wird."""
    meldungen = []
    assert rl._beschriftung_lage(_ViewKaputt(), "A-A", PDF, "Schnittansicht A-A", meldungen) is None
    assert rl._beschriftung_lage(_View([_AnnKaputt(), _AnnKaputt()]), "A-A", PDF, "Schnittansicht A-A",
                                 meldungen) is None
    assert meldungen == ["GEOMETRIE_UNGELESEN: Schnittansicht A-A – Lage der Beschriftung: Anmerkungen nicht lesbar"]


def test_kanten_der_einzelheit_auf_den_rahmen():
    meldungen = []
    v = _View(outline=[0.29114000129938156, 0.1957000007331372, 0.37261999929666545, 0.25317999926686297])
    aus = rl._kanten_der_ansicht(v, "Detailansicht Z", rl.EINZELHEIT, [_k((280.0, 220.0), (300.0, 220.0))], meldungen)
    assert _nah(aus, (((291.14, 220.0), (300.0, 220.0)),)) and meldungen == []
    assert rl._kanten_der_ansicht(_View(), "Detailansicht Z", rl.EINZELHEIT, [], meldungen) is None
    assert meldungen[0].startswith("GEOMETRIE_UNGELESEN: Detailansicht Z – Kanten: Rahmen der Einzelheit nicht lesbar")
    assert rl._kanten_der_ansicht(_View(), "Zeichenansicht1", rl.SCHNITT, [_k((0.0, 0.0), (1.0, 0.0))], []) == (
        ((0.0, 0.0), (1.0, 0.0)),)


def test_schraffur_ungelesen_wird_gemeldet(monkeypatch):
    """Festlegung 10: nicht mehr still – je Grund `SCHRAFFUR_UNGELESEN`, Maße unverändert."""
    from swki.zeichnung.ist import IstMass, IstToleranz

    m = IstMass("D1", "S", "laenge", 10.0, "", "", False, IstToleranz("keine", None, None, None), "h", None, False)
    monkeypatch.setattr(rl.anf, "schraffur_strecken", lambda mu, view: ([], ["Schnittansicht ohne Schraffur"]))
    meldungen = []
    assert rl._mit_schraffur(None, _View(outline=[0, 0, 0.1, 0.1]), [m], [], "Schnitt A-A", meldungen) == [m]
    assert meldungen == ["SCHRAFFUR_UNGELESEN: Schnitt A-A – Schnittansicht ohne Schraffur"]

    def kaputt(mu, view):
        raise RuntimeError("COM")

    monkeypatch.setattr(rl.anf, "schraffur_strecken", kaputt)
    meldungen = []
    assert rl._mit_schraffur(None, _View(), [m], [], "Schnitt A-A", meldungen) == [m]
    assert meldungen == ["SCHRAFFUR_UNGELESEN: Schnitt A-A – nicht lesbar (RuntimeError)"]


def test_pdf_texte_einmal_lesen_und_gruende(monkeypatch, tmp_path):
    assert rl._pdf_texte(None) == (None, "kein PDF")
    assert rl._pdf_texte(tmp_path / "fehlt.pdf") == (None, "PDF fehlt (fehlt.pdf)")
    p = tmp_path / "z.pdf"
    p.write_bytes(b"%PDF")
    gelesen = []
    monkeypatch.setattr(rl, "texte", lambda pdf: gelesen.append(pdf) or [("x", (0, 0, 1, 1))])
    assert rl._pdf_texte(p) == ([("x", (0, 0, 1, 1))], None) and gelesen == [p]

    def ohne(pdf):
        raise ImportError("pymupdf")

    monkeypatch.setattr(rl, "texte", ohne)
    assert rl._pdf_texte(p) == (None, "pymupdf fehlt (Extra pdf)")


def test_lies_ohne_pdf_meldet_einmal_am_blatt(monkeypatch):
    """Ohne PDF: eine Meldung `GEOMETRIE_UNGELESEN: Blatt – Texte: kein PDF` (Festlegung 4); `lies_zeichnung` gibt PDF-
    Texte und Grund an `_lies` weiter."""
    from tests.zeichnung.test_rueckleser import _App, _Zeichnung

    monkeypatch.setattr(rl, "mathutil", lambda app: None)
    monkeypatch.setattr(rl, "lies_eigenschaften", lambda drw: {})
    gesehen = []
    echt = rl._lies

    def lies(app, drw, rollen, pdf_texte=None, texte_grund=None):
        gesehen.append((pdf_texte, texte_grund))
        return echt(app, _Zeichnung(["Blatt1"]), rollen, pdf_texte, texte_grund)

    monkeypatch.setattr(rl, "_lies", lies)
    from pathlib import Path

    ist = rl.lies_zeichnung(Path("C:/arbeit/z.SLDDRW"), {}, app=_App())
    assert gesehen == [(None, "kein PDF")]
    assert ist.meldungen == ("GEOMETRIE_UNGELESEN: Blatt – Texte: kein PDF",)


# --- Messlauf Z-LES-2 (Task 11): Zonenbeschriftung des Blattrahmens ist Blattformat, keine Angabe ----------------------

class _AnnBesitzer:
    """Annotation einer Notiz mit `IAnnotation.OwnerType` (None: Eigenschaft fehlt, wie bei älteren Fakes) und Lage."""

    def __init__(self, besitzer, lage_mm):
        if besitzer is not None:
            self.OwnerType = besitzer
        self._lage = lage_mm

    def GetPosition(self):
        return (self._lage[0] / 1000, self._lage[1] / 1000, 0.0)

    def GetLeaderCount(self):
        return 0


class _NotizB:
    def __init__(self, text, besitzer, lage_mm):
        self._text, self._ann = text, _AnnBesitzer(besitzer, lage_mm)

    def GetText(self):
        return self._text

    def GetAnnotation(self):
        return self._ann


class _BlattAnsicht:
    def __init__(self, notizen):
        self._notizen = notizen

    def GetNotes(self):
        return self._notizen

    def GetFirstGTOL(self):
        return None

    def GetFirstDatumTag(self):
        return None

    def GetFirstSFSymbol(self):
        return None


VORLAGE, BLATT_NOTIZ = 2, 1   # swAnnotationOwner_e: DrawingTemplate, DrawingSheet


def test_rahmenbeschriftung_nur_vorlage_im_rahmenband():
    """Lauf A (Task 11): die Zonen A–F und 1–8 des Blattrahmens (Krampe und SW-Vorlage, Lage aus den Prüfberichten) sind
    Notizen des Blattformats im Rand außerhalb des Zeichenfelds (A3 quer: 20…410 × 10…287)."""
    assert rl.rahmenbeschriftung(VORLAGE, (17.5, 29.25), "A3quer")          # „A“ links
    assert rl.rahmenbeschriftung(VORLAGE, (412.5, 267.75), "A3quer")        # „F“ rechts
    assert rl.rahmenbeschriftung(VORLAGE, (42.5, 7.5), "A3quer")            # „8“ unten
    assert rl.rahmenbeschriftung(VORLAGE, (387.5, 289.5), "A3quer")         # „1“ oben
    assert not rl.rahmenbeschriftung(VORLAGE, (231.0, 54.2), "A3quer")      # Feldbeschriftung „Werkstoff“ im Schriftfeld
    assert not rl.rahmenbeschriftung(BLATT_NOTIZ, (17.5, 29.25), "A3quer")  # Notiz des Blatts im Rand: bleibt Angabe
    assert not rl.rahmenbeschriftung(None, (17.5, 29.25), "A3quer")         # Besitzer nicht lesbar: bleibt
    assert not rl.rahmenbeschriftung(VORLAGE, None, "A3quer")               # Lage nicht lesbar: bleibt
    assert not rl.rahmenbeschriftung(VORLAGE, (17.5, 29.25), "300x200")     # Format unbekannt: bleibt


def test_angaben_des_blatts_ohne_rahmenbeschriftung():
    """Die Zonenbeschriftung liest der Rückleser nicht als Angaben der Ansicht `Blatt1` (sonst 28 × `ausserhalb` je
    Blatt); echte Blatt-Angaben wie „Innenkanten R ≤ 1“, Schriftfeld-Notizen der Vorlage und Notizen ohne lesbaren
    Besitzer bleiben, ohne Meldung."""
    notizen = [_NotizB("A", VORLAGE, (17.5, 29.25)), _NotizB("8", VORLAGE, (42.5, 289.5)),
               _NotizB("Werkstoff", VORLAGE, (231.0, 54.2)), _NotizB("Innenkanten R ≤ 1", BLATT_NOTIZ, (231.0, 78.6)),
               _NotizB("B", None, (17.5, 73.5))]
    meldungen = []
    aus = rl._angaben(_BlattAnsicht(notizen), "Blatt1", meldungen, blatt=True, format_="A3quer")
    assert [a.text for a in aus] == ["Werkstoff", "Innenkanten R ≤ 1", "B"] and meldungen == []
    # ohne Format (ältere Aufrufer) bzw. in einer Zeichenansicht: nichts ausgelassen
    assert len(rl._angaben(_BlattAnsicht(notizen), "Blatt1", [], blatt=True)) == 5
    assert len(rl._angaben(_BlattAnsicht(notizen), "Zeichenansicht1", [], format_="A3quer")) == 5


# --- Körperrechteck: Kreise in Kantenansicht (Abschluss-Review I1, 06.12.2026) ---------------------------------------

def test_koerper_bohrung_in_kantenansicht_blaeht_nicht_quer_auf():
    """Eine Bohrung, von der Seite gesehen (Achse in der Blattebene), liegt als Strecke vor: zählt nur ihre Strecke,
    nicht ±r in beide Richtungen (gemessen bis 11,5 mm zu breit)."""
    rand = [_k((100.0, 100.0), (160.0, 100.0)), _k((160.0, 100.0), (160.0, 140.0))]
    # Vollkreis Ø20 um (130, 120), Achse längs x: Strecke (130, 110)-(130, 130)
    bohrung = _k((130.0, 120.0), (130.0, 120.0), kreis=((130.0, 120.0), 10.0))
    ohne = rl.koerper(rand)
    assert rl.koerper(rand + [bohrung], [None, None, (1.0, 0.0, 0.0)]) == ohne
    # Bogen in Kantenansicht: nur die Enden
    bogen = _k((175.0, 120.0), (175.0, 130.0), kreis=((170.0, 125.0), 7.0))
    assert rl.koerper(rand + [bogen], [None, None, (1.0, 0.0, 0.0)]) == (100.0, 100.0, 175.0, 140.0)


def test_koerper_kreis_in_draufsicht_mit_radius():
    rand = [_k((100.0, 100.0), (160.0, 100.0))]
    kreis = _k((150.0, 100.0), (150.0, 100.0), kreis=((150.0, 100.0), 20.0))
    soll = (100.0, 80.0, 170.0, 120.0)
    assert rl.koerper(rand + [kreis], [None, (0.0, 0.0, 1.0)]) == soll   # Achse senkrecht zum Blatt
    assert rl.koerper(rand + [kreis]) == soll                            # Lage unbekannt: wie kreis_strecken (Draufsicht)
    assert rl.koerper(rand + [kreis], [None, (1.0, 0.0, 1.0)]) == soll   # schräg (|z| ≥ 0,5 normiert): Draufsicht
