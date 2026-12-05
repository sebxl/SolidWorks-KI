import pytest

from swki.zeichnung.geometrie_pruefen import (
    deckungsgleich, kreuzen, kreuzungen_mit, rechteck_trifft, rechtecke_ueberlappen)


def test_kreuzen_echt_und_beruehrung():
    assert kreuzen(((0, 0), (10, 0)), ((5, -5), (5, 5)))
    assert not kreuzen(((0, 0), (10, 0)), ((10, 0), (10, 5)))      # Hilfslinie endet an der Maßlinie
    assert not kreuzen(((0, 0), (10, 0)), ((5, 0.1), (5, 5)))      # endet 0,1 mm daneben: Berührung
    assert not kreuzen(((0, 0), (10, 0)), ((5, 0.1), (5, -5)))     # T-Stoß im Inneren, Ende 0,1 mm entfernt
    assert not kreuzen(((0, 0), (10, 0)), ((0, 1), (10, 1)))       # parallel


def test_deckungsgleich():
    assert deckungsgleich(((0, 0), (10, 0)), ((5, 0.05), (20, 0.05))) == pytest.approx(5, abs=0.1)
    assert deckungsgleich(((0, 0), (10, 0)), ((0, 1), (10, 1))) == 0
    assert deckungsgleich(((0, 0), (10, 0)), ((5, -5), (5, 5))) == 0
    assert deckungsgleich(((0, 0), (10, 0)), ((10, 0), (20, 0))) == 0   # nur Endpunkt gemeinsam


def test_kreuzungen_mit():
    assert kreuzungen_mit(((0, 5), (20, 5)), [((5, 0), (5, 10)), ((15, 0), (15, 10)), ((20, 0), (20, 10))]) == 2


def test_rechtecke():
    assert rechteck_trifft((0, 0, 10, 10), ((-5, 5), (15, 5)))
    assert not rechteck_trifft((0, 0, 10, 10), ((-5, 20), (15, 20)))
    assert rechtecke_ueberlappen((0, 0, 10, 10), (5, 5, 15, 15))
    assert not rechtecke_ueberlappen((0, 0, 10, 10), (10, 0, 20, 10))


# --- Review Task 5, umgesetzt mit Task 7 ----------------------------------------------------------------------------

def _schraeg(ueberstand_quer: float) -> tuple:
    """Hinweislinie unter 30° zur Kante y = 0 von oben, endet `ueberstand_quer` mm (senkrecht zur Kante) unter ihr."""
    import math
    d = (math.cos(math.radians(30)), -math.sin(math.radians(30)))
    ende = (0.0, -ueberstand_quer)
    t = 10.0 / abs(d[1])
    return ((ende[0] - d[0] * t, ende[1] - d[1] * t), ende)


def test_kreuzen_schraeg_ueberstand_quer_zur_kante():
    """(a) Berührung nach dem Querabstand des Endpunkts zur anderen Strecke, nicht nach dem Abstand entlang der eigenen:
    0,15 mm quer sind entlang einer 30°-Linie 0,3 mm."""
    kante = ((-20.0, 0.0), (20.0, 0.0))
    assert not kreuzen(_schraeg(0.15), kante) and not kreuzen(kante, _schraeg(0.15))
    assert kreuzen(_schraeg(0.5), kante) and kreuzen(kante, _schraeg(0.5))


def test_kreuzungen_durch_ecke_eines_kantenzugs():
    """(b) Durchgang genau durch den gemeinsamen Eckpunkt zweier Kanten zählt einmal; Berührung von außen nicht."""
    rechteck = [((0, 0), (10, 0)), ((10, 0), (10, 10)), ((10, 10), (0, 10)), ((0, 10), (0, 0))]
    assert kreuzungen_mit(((-5, -5), (5, 5)), rechteck) == 1           # diagonal durch die Ecke (0, 0) hinein
    assert kreuzungen_mit(((-5, 5), (5, -5)), rechteck) == 0           # berührt die Ecke (0, 0) nur von außen
    assert kreuzungen_mit(((-5, -5), (15, 15)), rechteck) == 2         # durch zwei Ecken ganz hindurch
    assert kreuzungen_mit(((0, 0), (-5, -5)), rechteck) == 0           # endet an der Ecke


def test_fast_kollinear_ist_deckung_keine_kreuzung():
    """(c) Fast kollineare Strecken: Deckung gewinnt, keine Kreuzung zusätzlich."""
    a, b = ((0, 0), (10, 0)), ((0, -0.1), (10, 0.1))
    assert deckungsgleich(a, b) > 1.0
    assert not kreuzen(a, b) and not kreuzen(b, a)
    kurz, lang = ((4, -0.05), (6, 0.05)), ((-50, -0.5), (50, 0.5))  # Deckung nur aus Sicht der langen Strecke
    assert not kreuzen(kurz, lang) and not kreuzen(lang, kurz)
