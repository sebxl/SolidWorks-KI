"""Maße außen an der eigenen Ansicht (Nutzer 04.12.2026, Kamerasäule AP68-KS-R2): Seitenwahl weg von der
Nachbaransicht, Abstand der Ansichten nach Maßbedarf, Hilfslinien, die in eine fremde Ansicht reichen.

Werte: Live-Stand der Kamerasäule (Kopie Z1-URSPRUNG-PRUEFSTATION, 04.12.2026, A3 1:2) vor der Reihenanlage
(`scratchpad/les_diag.py`): Umrisse aus `GetOutline`, Körper aus den sichtbaren Kanten, Maße aus `IDisplayData`."""

import pytest

from swki.zeichnung.blatt import belegt, zeichenfeld
from swki.zeichnung.formatsatz import satz
from swki.zeichnung.reihen import LinMass, reihen, seite
from swki.zeichnung.seiten import (FREMD_RAND_MM, abstaende, hilfslinien_fremd, platz, schraffur_laenge,
                                   schraffur_seiten, strecke_in_schraffur, tiefen, vorwahl)

FELD = zeichenfeld("A3quer")
SPERREN = belegt("A3quer", satz("krampe"))

HAUPT = (150.2, 127.3, 174.1, 244.1)
DRAUF = (150.2, 52.9, 174.1, 77.3)
SEITE_RECHTS = (75.9, 127.3, 100.2, 244.1)
UMRISSE = {"haupt": HAUPT, "drauf": DRAUF, "seite_rechts": SEITE_RECHTS}
KOERPER = {"haupt": (156.2, 133.2, 168.2, 238.2), "drauf": (156.2, 58.8, 168.2, 71.3),
           "seite_rechts": (81.8, 133.2, 94.3, 238.2)}


def _m(name, richtung, von, bis, lage, text, fuss):
    return LinMass(name, richtung, von, bis, lage, text, fuss)


MASSE = {
    "haupt": [
        _m("D1@f1", "v", 133.2, 238.2, 119.0, 16.8, (167.2, 167.2)),                 # 210
        _m("D1@f2_positionen", "h", 165.1, 168.2, 123.2, 11.6, (138.4, 132.2)),      # 6,2
        _m("D2@f2_positionen", "v", 139.4, 133.2, 143.0, 14.2, (164.1, 155.2)),      # 12,5
        _m("D3@f2_positionen", "h", 159.1, 168.2, 111.2, 14.2, (138.4, 132.2)),      # 18,2
        _m("D1@f3_positionen", "h", 162.2, 168.2, 117.2, 14.2, (134.7, 132.2)),      # 12
        _m("D2@f3_positionen", "v", 135.7, 133.2, 149.0, 11.6, (161.2, 155.2)),      # 5
        _m("D1@f5_positionen", "h", 162.2, 168.2, 248.2, 14.2, (234.2, 239.2)),      # 12 oben
        _m("D2@f5_positionen", "v", 233.2, 133.2, 125.0, 16.8, (161.2, 155.2)),      # 200
        _m("D4@f5_positionen", "v", 160.7, 133.2, 131.0, 14.2, (161.2, 155.2)),      # 55
        _m("RD1@Zeichenansicht1", "v", 143.2, 135.7, 134.2, 27.1, (161.2, 161.2)),   # 15 ±0,02
    ],
    "drauf": [
        _m("D1@f1_skizze", "v", 58.8, 71.3, 181.0, 14.2, (169.2, 169.2)),
        _m("D2@f1_skizze", "h", 168.2, 156.2, 48.8, 14.2, (70.3, 70.3)),
    ],
    "seite_rechts": [
        _m("D2@f4_positionen", "v", 214.6, 133.2, 107.1, 16.8, (86.8, 95.3)),         # 162,9
        _m("RD1@Zeichenansicht3", "h", 85.8, 94.3, 248.2, 27.1, (215.6, 239.2)),     # 17 ±0,1
    ],
}


def _hindernisse(rolle, umrisse=UMRISSE):
    return [(u, True) for r, u in umrisse.items() if r != rolle] + [(s, False) for s in SPERREN]


def test_platz_erkennt_nachbaransicht():
    frei, nachbar = platz(HAUPT, "v", "-", _hindernisse("haupt"), FELD)
    assert nachbar and abs(frei - (150.2 - 100.2)) < 0.01
    frei, nachbar = platz(HAUPT, "v", "+", _hindernisse("haupt"), FELD)
    assert not nachbar and frei > 150
    assert platz(HAUPT, "h", "-", _hindernisse("haupt"), FELD)[1]           # Draufsicht darunter
    assert not platz(HAUPT, "h", "+", _hindernisse("haupt"), FELD)[1]


def test_saeule_masse_der_hauptansicht_rechts_weg_von_der_seitenansicht():
    """Befund des Nutzers: 210, 200, 55, 15, 12,5, 5 standen links in der Lücke zur Seitenansicht."""
    wahl = vorwahl(MASSE["haupt"], HAUPT, _hindernisse("haupt"), FELD)
    senkrecht = {m.schluessel for m in MASSE["haupt"] if m.richtung == "v"}
    assert {k for k, s in wahl.items() if s == "+"} == senkrecht


def test_saeule_lagemasse_unten_bleiben_lange_hilfslinien_vermeiden():
    """6,2 / 18,2 / 12 messen Bohrungen am unteren Ende: oben wären ihre Hilfslinien über 100 mm durch das Teil
    gelaufen. Sie bleiben unten (Lücke zur Draufsicht reicht, siehe `abstaende`)."""
    wahl = vorwahl(MASSE["haupt"], HAUPT, _hindernisse("haupt"), FELD)
    assert not {"D1@f2_positionen", "D3@f2_positionen", "D1@f3_positionen"} & set(wahl)


def test_saeule_seitenansicht_nach_links():
    """162,9 stand rechts der Seitenansicht – auf derselben Linie wie 55 der Hauptansicht."""
    assert vorwahl(MASSE["seite_rechts"], SEITE_RECHTS, _hindernisse("seite_rechts"), FELD) == {"D2@f4_positionen": "-"}


def test_ohne_nachbar_oder_beidseitig_bleibt_die_seite():
    assert vorwahl(MASSE["drauf"], DRAUF, _hindernisse("drauf"), FELD) == {}
    links, rechts = (40.0, 127.3, 60.0, 244.1), (260.0, 127.3, 280.0, 244.1)
    umrisse = {"haupt": HAUPT, "a": links, "b": rechts}
    assert not any(s for k, s in vorwahl(MASSE["haupt"], HAUPT, _hindernisse("haupt", umrisse), FELD).items()
                   if k in {m.schluessel for m in MASSE["haupt"] if m.richtung == "v"})


def test_ferne_seite_ohne_platz_nimmt_nur_was_passt():
    """Rechts nur 20 mm bis zum Zeichenfeld: dort passen zwei Reihen, nicht sechs."""
    feld = (FELD[0], FELD[1], 194.1, FELD[3])
    wahl = vorwahl(MASSE["haupt"], HAUPT, _hindernisse("haupt"), feld)
    rechts = [m for m in MASSE["haupt"] if wahl.get(m.schluessel) == "+"]
    assert 0 < len(rechts) < 6
    neu = [m if m.schluessel not in wahl else _auf(m, HAUPT, wahl[m.schluessel]) for m in MASSE["haupt"]]
    assert tiefen(neu, HAUPT)[("v", "+")] <= 20.0


def _auf(m, umriss, s):
    from dataclasses import replace

    lo, hi = (umriss[1], umriss[3]) if m.richtung == "h" else (umriss[0], umriss[2])
    return replace(m, lage=hi + 1.0 if s == "+" else lo - 1.0)


def test_tiefen_je_seite():
    t = tiefen(MASSE["haupt"], HAUPT)
    assert t[("v", "-")] > t[("h", "+")] > 0
    lage = reihen(MASSE["haupt"], HAUPT)
    aeusserste = min(lage[m.schluessel][1] for m in MASSE["haupt"] if m.richtung == "v" and seite(m, HAUPT) == "-")
    assert abs(t[("v", "-")] - (HAUPT[0] - aeusserste) - 5.0) < 0.01


def test_abstaende_saeule_reichen():
    schiebe, meldungen = abstaende(UMRISSE, MASSE, {"haupt"}, FELD, SPERREN)
    assert schiebe == {} and meldungen == []


def test_abstaende_vergroessern_die_luecke():
    """Beide Ansichten bemaßen zur Lücke hin (rechts der Hauptansicht steht eine weitere Ansicht): Die Seitenansicht
    rückt nach links, statt die Maße beider in die 50 mm zu legen."""
    rechts = (260.0, 127.3, 280.0, 244.1)
    umrisse = {**UMRISSE, "seite": rechts}
    masse = {**MASSE, "seite": []}
    schiebe, meldungen = abstaende(umrisse, masse, {"haupt"}, FELD, SPERREN)
    t_haupt = tiefen(MASSE["haupt"], HAUPT)[("v", "-")]          # beidseitig Nachbarn: links bleibt
    assert meldungen == [] and set(schiebe) == {"seite_rechts"}
    dx, dy = schiebe["seite_rechts"]
    assert dy == 0.0 and abs(150.2 - (100.2 + dx) - (t_haupt + 4.0)) < 0.01   # Seitenansicht bemaßt nach links


def test_abstand_nur_so_weit_wie_platz_und_meldung():
    links = (75.9, 127.3, 100.2, 244.1)
    feld = (70.0, FELD[1], FELD[2], FELD[3])   # Seitenansicht kann kaum nach links
    umrisse = {"haupt": HAUPT, "seite_rechts": links, "seite": (260.0, 127.3, 280.0, 244.1)}
    masse = {"haupt": MASSE["haupt"], "seite_rechts": MASSE["seite_rechts"], "seite": []}
    schiebe, meldungen = abstaende(umrisse, masse, {"haupt"}, feld, SPERREN)
    assert any(m.startswith("ANSICHTEN_ENG: seite_rechts") for m in meldungen)
    assert schiebe.get("seite_rechts", (0.0, 0.0))[0] >= -(75.9 - 70.0) - 1e-6
    assert abstaende(umrisse, masse, {"haupt", "seite_rechts"}, feld, SPERREN) == ({}, [])   # feste rückt nie


# --- Hilfslinien in einer fremden Ansicht (Prüfung) --------------------------------------------------------------------

LINIEN_VORHER = [  # Live-Stand nach der Reihenanlage (vor der Nachbesserung)
    ("haupt", "D1@f1", (((167.2, 133.2), (88.2, 133.2)), ((167.2, 238.2), (88.2, 238.2)))),
    ("haupt", "D2@f5_positionen", (((161.2, 233.2), (96.2, 233.2)), ((155.2, 133.2), (96.2, 133.2)))),
    ("haupt", "D4@f5_positionen", (((161.2, 160.7), (104.2, 160.7)), ((155.2, 133.2), (104.2, 133.2)))),
    ("seite_rechts", "D2@f4_positionen", (((86.8, 214.6), (106.2, 214.6)), ((95.3, 133.2), (106.2, 133.2)))),
    ("drauf", "D2@f1_skizze", (((168.2, 70.3), (168.2, 46.9)), ((156.2, 70.3), (156.2, 46.9)))),
]


def test_hilfslinien_bis_in_die_seitenansicht():
    befunde = hilfslinien_fremd(LINIEN_VORHER, KOERPER)
    assert {(a, n, f) for a, n, f in befunde} == {("haupt", "D1@f1", "seite_rechts"),
                                                 ("haupt", "D2@f5_positionen", "seite_rechts")}


def test_eigene_ansicht_und_abstand_zaehlen_nicht():
    weit = [("haupt", "x", (((161.2, 233.2), (94.3 + FREMD_RAND_MM + 0.5, 233.2)),))]
    assert hilfslinien_fremd(weit, KOERPER) == []
    assert hilfslinien_fremd([("seite_rechts", "y", (((86.8, 214.6), (70.0, 214.6)),))], KOERPER) == []


def test_ansicht_ohne_koerper_wird_uebergangen():
    assert hilfslinien_fremd(LINIEN_VORHER, {**KOERPER, "seite_rechts": None}) == []


# --- Hilfslinien durch die Schraffur (Zeichnungsprüfer lauf-6 Kamerahalter, Schnitt A-A, 05.12.2026) ------------------

def _ring(punkte):
    return [(punkte[i], punkte[(i + 1) % len(punkte)]) for i in range(len(punkte))]


# T-Querschnitt des Kamerahalters (Blatt-mm, Ansicht gespiegelt): Schenkel A y 70–80 über x 155–195, Anlagestufe
# y 68,5–70 über x 155–170, Schenkel B x 167,5–177,5 bis y 118,5
T_SCHNITT = _ring([(155.0, 68.5), (170.0, 68.5), (170.0, 70.0), (195.0, 70.0), (195.0, 80.0), (177.5, 80.0),
                   (177.5, 118.5), (167.5, 118.5), (167.5, 80.0), (155.0, 80.0)])
T_UMRISS = (149.06, 62.56, 200.94, 124.44)


def test_strecke_in_schraffur():
    assert strecke_in_schraffur((170.0, 60.0), (170.0, 130.0), T_SCHNITT) == pytest.approx(48.5, abs=0.3)
    assert strecke_in_schraffur((160.0, 60.0), (160.0, 66.0), T_SCHNITT) == 0.0


def test_strecke_auf_dem_rand_der_schraffur_zaehlt_nicht():
    """Eine Hilfslinie auf einer Kante der geschnittenen Fläche läuft nicht durch die Schraffur (Rückleser lauf-6:
    gerade/ungerade auf dem Rand zählte zufällig mit)."""
    assert strecke_in_schraffur((167.5, 81.0), (167.5, 130.44), T_SCHNITT) == 0.0
    assert strecke_in_schraffur((188.75, 70.0), (172.0, 70.0), T_SCHNITT) == 0.0
    assert strecke_in_schraffur((167.5, 60.0), (167.5, 90.0), T_SCHNITT) == pytest.approx(11.5, abs=0.3)


def test_funktionsmass_nimmt_die_seite_mit_weniger_schraffur():
    """2,50 (Anlagekante X −187 → x 170, Montagefläche X −184,5 → x 167,5): oben liefe die Hilfslinie bei x 170 von der
    Anlagekante 48,5 mm durch den Querschnitt, unten die bei x 167,5 von Schenkel B 11,5 mm (Organizer 05.12.: das
    Funktionsmaß geht vor, die kürzere Strecke). Steht es oben, wechselt es nach unten."""
    m = LinMass("2,50", "h", 167.5, 170.0, 130.0, 10.0, (118.5, 70.0))
    oben = schraffur_laenge(m, T_UMRISS, "+", T_SCHNITT, T_SCHNITT)
    unten = schraffur_laenge(m, T_UMRISS, "-", T_SCHNITT, T_SCHNITT)
    assert oben == pytest.approx(48.5, abs=0.5) and unten == pytest.approx(11.5, abs=0.5)
    assert schraffur_seiten([m], T_UMRISS, T_SCHNITT, T_SCHNITT)["2,50"][0] == "-"
    unten_schon = LinMass("2,50", "h", 167.5, 170.0, 55.0, 10.0, (80.0, 68.5))
    assert schraffur_seiten([unten_schon], T_UMRISS, T_SCHNITT, T_SCHNITT) == {}


def test_dicke_von_schenkel_b_bleibt_oben():
    m = LinMass("10,00", "h", 167.5, 177.5, 130.0, 10.0, (118.5, 118.5))
    assert schraffur_laenge(m, T_UMRISS, "+", T_SCHNITT, T_SCHNITT) == 0.0
    assert schraffur_seiten([m], T_UMRISS, T_SCHNITT, T_SCHNITT) == {}


def test_stufentiefe_als_stummel_an_der_stufe():
    """1,50 (Stufentiefe, y 68,5 → 70): links liefe die Hilfslinie bei y 70 15 mm durch die Schraffur, rechts die bei
    y 68,5 25 mm knapp unter Schenkel A (täuscht eine Kante vor). Organizer 05.12.2026: kurze Maßlinie direkt an der
    Stufe (x 173), Hilfslinie bei y 68,5 nur 3 mm, y 70 auf der Kante von Schenkel A, Zahl außen (unter dem Teil)."""
    from swki.zeichnung.seiten import stummel

    m = LinMass("1,50", "v", 68.5, 70.0, 205.0, 10.0, (170.0, 195.0))
    quer, mitte = stummel(m, T_UMRISS, T_SCHNITT, T_SCHNITT)
    assert quer == pytest.approx(173.0)
    assert mitte + 5.0 < 68.5            # Zahl unter der Stufe, nicht im Schenkel A


def test_stummel_zahl_neben_fremder_hilfslinie():
    """Vorschau 05.12.2026 (nach der Beschriftung unter den Maßen): die Hilfslinie der 2,50 bei x 170 lief durch
    „1,50“ (Zahl links der Maßlinie, x 168–172). Die Maßlinie rückt weiter von der Stufe weg, bis die Zahl frei ist."""
    from swki.zeichnung.seiten import ZAHL_ABSTAND_MM, ZAHL_HOEHE_MM, stummel

    m = LinMass("1,50", "v", 68.5, 70.0, 205.0, 10.0, (170.0, 195.0))
    quer, mitte = stummel(m, T_UMRISS, T_SCHNITT, T_SCHNITT, {"-": [167.5, 170.0]})
    assert quer - ZAHL_ABSTAND_MM - ZAHL_HOEHE_MM > 170.0 + 0.5 and quer < 173.0 + 5.0
    assert mitte + 5.0 < 68.5
    assert stummel(m, T_UMRISS, T_SCHNITT, T_SCHNITT, {"+": [167.5, 170.0]})[0] == pytest.approx(173.0)


def test_reihen_beginnen_hinter_der_stummelzahl():
    """Die Maßlinie der 2,50 (erste Reihe unten, 5 mm unter dem Umriss) lief durch „1,50“: die erste Reihe unten
    beginnt `STUMMEL_FREI_MM` hinter der Zahl."""
    from swki.zeichnung.seiten import STUMMEL_FREI_MM, stummel_vorlauf

    m = LinMass("1,50", "v", 68.5, 70.0, 205.0, 10.0, (170.0, 195.0))
    t = 68.5 - 1.5 - 5.0                                        # Zahl 57,0–67,0
    (k, mehr) = stummel_vorlauf(m, 176.0, t, T_UMRISS)
    assert k == ("h", "-") and mehr == pytest.approx((T_UMRISS[1] - 5.0) - (57.0 - STUMMEL_FREI_MM))
    assert stummel_vorlauf(m, 176.0, 80.0, T_UMRISS) is None      # Zahl im Umriss: keine Reihe betroffen


def test_kein_stummel_wenn_eine_seite_sauber_ist_oder_keiner_passt():
    from swki.zeichnung.seiten import stummel

    dicke = LinMass("10,00", "h", 167.5, 177.5, 130.0, 10.0, (118.5, 118.5))      # oben frei: Reihe wie bisher
    assert stummel(dicke, T_UMRISS, T_SCHNITT, T_SCHNITT) is None
    lage = LinMass("2,50", "h", 167.5, 170.0, 55.0, 10.0, (80.0, 68.5))          # kein Ort ohne Schraffur
    assert stummel(lage, T_UMRISS, T_SCHNITT, T_SCHNITT) is None


# --- Ansichtsbeschriftung des Schnitts unter den Maßen (Zeichnungsprüfer lauf-6 Kamerahalter, 05.12.2026) -------------

# Kamerahalter lauf-6 (Live, Kopie Z1-URSPRUNG-PRUEFSTATION): Hilfslinien der 2,50 bis y 40,56, Stummel 1,50 mit
# Zahl bei y 57,5–65,7, Notiz „SCHNITT A-A“ (Anker Mitte oben) bei (175, 60,32)
STRECKEN_SCHNITT = [((170.0, 67.5), (170.0, 40.56)), ((167.5, 79.0), (167.5, 40.56)),
                    ((171.0, 68.5), (174.0, 68.5)), ((173.0, 57.5), (173.0, 65.7))]


def test_beschriftung_unter_das_unterste_mass():
    """Die Zahl der 1,50 lag auf „SCHNITT A-A“, die Hilfslinie der 2,50 lief hindurch (Organizer 05.12.2026): die
    Beschriftung gehört unter das unterste Maß der Ansicht."""
    from swki.zeichnung.seiten import BESCHRIFTUNG_ABSTAND_MM, beschriftung_lage

    x, y = beschriftung_lage(T_UMRISS, STRECKEN_SCHNITT, (175.0, 60.32), FELD, SPERREN)
    assert x == 175.0 and y == pytest.approx(40.56 - BESCHRIFTUNG_ABSTAND_MM)


def test_beschriftung_bleibt_ohne_mass_darunter_oder_ohne_platz():
    from swki.zeichnung.seiten import beschriftung_lage

    assert beschriftung_lage(T_UMRISS, [((170.0, 67.5), (170.0, 66.0))], (175.0, 60.32), FELD, SPERREN) is None
    tief = [((170.0, 67.5), (170.0, FELD[1] + 3.0))]                  # darunter kein Platz im Zeichenfeld
    assert beschriftung_lage(T_UMRISS, tief, (175.0, 60.32), FELD, SPERREN) is None
    ansicht = (150.0, 20.0, 200.0, 35.0)                              # Ansicht darunter
    assert beschriftung_lage(T_UMRISS, STRECKEN_SCHNITT, (175.0, 60.32), FELD, SPERREN + [ansicht]) is None


def test_ohne_schraffur_keine_wahl():
    m = LinMass("x", "h", 167.5, 170.0, 130.0, 10.0, (118.5, 70.0))
    assert schraffur_seiten([m], T_UMRISS, [], T_SCHNITT) == {}
