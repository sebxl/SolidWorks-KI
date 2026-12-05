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
