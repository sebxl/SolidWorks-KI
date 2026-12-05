"""Zeichnungsableitung Z1.3 Stufe 2, Nachtrag (Nutzer 18.11.2026: Maße übereinander, Maßzahlen von Linien gekreuzt):
lineare Maße je Ansichtsseite in Reihen legen. Fälle nach der Spannplatte (Live, spikes/z1_diag_masslinien.py)."""

from swki.zeichnung.reihen import LinMass, kreuzungen, reihen

UMRISS = (123.1, 176.0, 235.0, 247.9)  # Hauptansicht der Spannplatte, Blatt-mm


def _h(k, von, bis, lage=153.9, text=12.0):
    return LinMass(k, "h", von, bis, lage, text)


def _v(k, von, bis, lage=100.0, text=12.0):
    return LinMass(k, "v", von, bis, lage, text)


def test_verschachtelte_spannen_nie_in_einer_reihe():
    """50, 100, 10 lagen live auf einer Maßlinie übereinander; 150 und 200 außen."""
    masse = [_h("200", 129.1, 229.1, 141.9, 16.8), _h("50", 139.1, 164.1, 153.9, 12.4), _h("150", 141.6, 216.6, 147.9, 16.8),
             _h("100", 129.1, 179.1, 153.9, 16.8), _h("10", 174.1, 179.1, 153.9, 14.2)]
    lage = reihen(masse, UMRISS)
    quer = {k: q for k, (_, q) in lage.items()}
    assert all(q < UMRISS[1] for q in quer.values())  # alle unter der Ansicht
    assert quer["50"] > quer["100"] > quer["150"] > quer["200"]  # kurz innen, lang außen
    assert len(set(quer.values())) >= 4


def test_text_auf_einer_reihe_ueberlappt_nicht():
    masse = [_h("50", 139.1, 164.1, text=12.4), _h("10", 174.1, 179.1, text=14.2), _h("100", 129.1, 179.1, text=16.8)]
    lage = reihen(masse, UMRISS)
    belegt = {}
    for m in masse:
        mitte, q = lage[m.schluessel]
        lo, hi = min(m.von, mitte - m.text / 2), max(m.bis, mitte + m.text / 2)
        for lo2, hi2 in belegt.get(q, []):
            assert hi <= lo2 or hi2 <= lo, (m.schluessel, q)
        belegt.setdefault(q, []).append((lo, hi))


def test_kurze_spanne_text_aussen():
    """10 mm Spanne bei 14 mm Text: Zahl außerhalb der Hilfslinien, nicht zwischen ihnen (sonst kreuzen sie die Zahl)."""
    [(mitte, _)] = reihen([_h("10", 174.1, 179.1, text=14.2)], UMRISS).values()
    assert mitte - 7.1 >= 179.1 or mitte + 7.1 <= 174.1


def test_lange_spanne_text_mittig():
    [(mitte, _)] = reihen([_h("200", 129.1, 229.1, text=16.8)], UMRISS).values()
    assert abs(mitte - 179.1) < 0.01


def test_seite_bleibt_erhalten():
    """Maß über der Ansicht bleibt oben, links bleibt links; erste Reihe mit Abstand zum Umriss."""
    oben = reihen([_h("40", 129.1, 149.1, 251.9)], UMRISS)["40"][1]
    links = reihen([_v("120", 181.9, 241.9, 103.8)], UMRISS)["120"][1]
    rechts = reihen([_v("x", 181.9, 241.9, 240.0)], UMRISS)["x"][1]
    assert oben > UMRISS[3] + 3 and links < UMRISS[0] - 3 and rechts > UMRISS[2] + 3


def test_senkrechte_masse_links_gestaffelt():
    masse = [_v("120", 181.9, 241.9, 103.8, 16.8), _v("30", 204.4, 219.4, 97.8), _v("27", 198.4, 211.9, 97.8),
             _v("20a", 181.9, 191.9, 115.8), _v("20b", 231.9, 241.9, 121.8)]
    quer = {k: q for k, (_, q) in reihen(masse, UMRISS).items()}
    assert quer["30"] != quer["27"]  # überlappende Spannen
    assert quer["120"] == min(quer.values())  # längste ganz außen


def _textintervall(m, mitte):
    return mitte - m.text / 2, mitte + m.text / 2


def test_zahl_nicht_auf_hilfslinie_aeusserer_reihe():
    """Live 18.11.: „10,00“ (Spanne 174–179, Zahl außen links) lag auf der Hilfslinie der 50 bei 164,1; „27,00“ auf der
    Hilfslinie der 30. Hilfslinien äußerer Reihen laufen durch alle inneren Reihen."""
    masse = [_h("50", 139.1, 164.1, text=12.4), _h("10", 174.1, 179.1, text=14.2), _h("100", 129.1, 179.1, text=16.8),
             _v("27", 198.4, 211.9, 97.8), _v("30", 204.4, 219.4, 97.8), _v("20a", 181.9, 191.9, 115.8)]
    lage = reihen(masse, UMRISS)
    for m in masse:
        mitte, q = lage[m.schluessel]
        lo, hi = _textintervall(m, mitte)
        for n in masse:
            if n.richtung == m.richtung and abs(lage[n.schluessel][1] - (UMRISS[1] if m.richtung == "h" else UMRISS[0])) \
                    > abs(q - (UMRISS[1] if m.richtung == "h" else UMRISS[0])):
                for kante in (n.von, n.bis):
                    assert not lo < kante < hi, (m.schluessel, n.schluessel, kante)


def test_aussen_stehende_zahl_bleibt_in_der_ansichtsbreite():
    """Live 18.11.: „20,00“ (Spanne am linken Rand) stand links außerhalb der Ansicht in der Ecke der senkrechten Maße."""
    [(mitte, _)] = reihen([_h("20", 129.1, 139.1, 251.9, 12.0)], UMRISS).values()
    assert mitte - 6.0 >= UMRISS[0]


def test_klemmende_zahl_rueckt_eine_reihe_nach_aussen():
    """Live 18.11.: „20,00“ (Spanne 129,1–139,1, Zahl 14,2) passt nicht zwischen die Hilfslinien der 30 (149,1–164,1)
    und der 40 (129,1–149,1); außen links stünde sie in der Ecke. Damals: eine Reihe weiter außen als 30 und 40. Seit
    05.12.2026 (Kamerasäule, DIN 406-11: kleinere Maße innen) nur noch, wenn dabei keine Hilfslinie eine Maßlinie
    kreuzt – hier kreuzte die Hilfslinie 139,1 der 20 die Maßlinie der 40: die 20 bleibt innen, die Zahl außen."""
    masse = [_h("20", 129.1, 139.1, 252.9, 14.2), _h("30", 149.1, 164.1, 260.9, 14.2), _h("40", 129.1, 149.1, 268.9, 14.2)]
    lage = reihen(masse, UMRISS)
    mitte, q = lage["20"]
    assert q < lage["40"][1]                                   # 20 innen, 40 außen
    assert not [k for k in kreuzungen(masse, lage, UMRISS) if 129.1 < k[2] < 149.1 and k[0] == "40"]
    for n in ("30", "40"):
        if lage[n][1] > q:  # weiter außen → Hilfslinien dürfen die Zahl nicht kreuzen
            for kante in (masse[1 if n == "30" else 2].von, masse[1 if n == "30" else 2].bis):
                assert not mitte - 7.1 < kante < mitte + 7.1, n


def test_vorlauf_rueckt_die_seite_nach_aussen():
    """Live 18.11.: „0,50“ auf „SCHNITT A-A“ unter dem Schnitt – Vorlauf je Seite schiebt alle Reihen dort nach außen."""
    m = [_h("x", 140.0, 200.0, 150.0)]
    ohne = reihen(m, UMRISS)["x"][1]
    mit = reihen(m, UMRISS, {("h", "-"): 8.0})["x"][1]
    assert mit == ohne - 8.0 and reihen(m, UMRISS, {("h", "+"): 8.0})["x"][1] == ohne


def test_radiuszahl_aussen_in_richtung_des_bogens():
    """Nutzer 18.11.2026: Pfeil von R4 zeigte auf das Mittelpunktkreuz statt auf den Radius. Die Zahl gehört außen in
    die Richtung der Bogenmitte, dann endet der Pfeil am Bogen. Live: Ecke rechts unten einer Tasche, Maßstab 1:2."""
    from swki.zeichnung.reihen import radius_zahl

    x, y = radius_zahl((140.5, 214.5), (140.5, 212.5), (142.5, 214.5), abstand=8.0)
    assert x > 140.5 + 2 and y < 214.5 - 2  # rechts unten, außerhalb des Bogens
    assert abs((x - 140.5) + (y - 214.5)) < 1e-6  # auf der Winkelhalbierenden (45°)
    assert abs(((x - 140.5) ** 2 + (y - 214.5) ** 2) ** 0.5 - 10.0) < 1e-6  # Radius 2 + Abstand 8


def test_radiuszahl_ohne_bogen_keine_lage():
    from swki.zeichnung.reihen import radius_zahl

    assert radius_zahl((0.0, 0.0), (1.0, 0.0), (1.0, 0.0), abstand=8.0) is None  # Vollkreis


def test_radiuszahl_weicht_kanten_aus():
    """Live 18.11.: „R4,00“ rechts unter der Taschenecke lag auf den Kanten der Kabelnut. Andere Stelle des Bogens oder
    weiter weg, solange der Strahl vom Mittelpunkt den Bogen trifft."""
    from swki.zeichnung.reihen import radius_zahl, radius_zahl_frei

    mitte, a, e = (140.5, 214.5), (140.5, 212.5), (142.5, 214.5)
    nut = [((100.0, 205.0), (160.0, 205.0)), ((100.0, 207.0), (160.0, 207.0))]  # waagrecht unter der Ecke
    x, y = radius_zahl_frei(mitte, a, e, 8.0, nut, laenge=12.0)
    assert (x, y) != radius_zahl(mitte, a, e, 8.0)
    import math
    w = math.degrees(math.atan2(y - mitte[1], x - mitte[0])) % 360
    assert 270 - 1e-6 <= w <= 360 + 1e-6  # Strahl trifft den Bogen (rechts unten)
    # Zahl (12 mm entlang des Strahls, ab Abstand hinter dem Bogen) kreuzt keine Nutkante
    d = ((x - mitte[0]) / math.dist((x, y), mitte), (y - mitte[1]) / math.dist((x, y), mitte))
    for t in (i / 10 for i in range(-6, 7)):
        px, py = x + d[0] * 6 * t, y + d[1] * 6 * t
        assert not (204 <= py <= 208 and 100 <= px <= 160), (px, py)


def test_radiuszahl_frei_ohne_hindernis_wie_bisher():
    from swki.zeichnung.reihen import radius_zahl, radius_zahl_frei

    mitte, a, e = (140.5, 214.5), (140.5, 212.5), (142.5, 214.5)
    assert radius_zahl_frei(mitte, a, e, 8.0, [], laenge=12.0) == radius_zahl(mitte, a, e, 8.0)


def test_radiuszahl_hinweislinie_kreuzt_moeglichst_wenig():
    """Live 18.11.: Hinweislinie von R4 lief quer über die Nut. Gibt es eine freie Lage, deren Hinweislinie weniger
    Kanten kreuzt, gewinnt sie – auch wenn sie weiter weg liegt."""
    from swki.zeichnung.reihen import radius_zahl_frei

    mitte, a, e = (0.0, 0.0), (0.0, -2.0), (2.0, 0.0)  # Bogen rechts unten
    sperre = [((3.0, -3.0), (3.0, -40.0))]             # senkrechte Kante rechts unter dem Bogen
    x, y = radius_zahl_frei(mitte, a, e, 8.0, sperre, laenge=12.0)
    import math
    assert not any(__import__("swki.zeichnung.reihen", fromlist=["_schnitt"])._schnitt(
        (2 * x / math.hypot(x, y), 2 * y / math.hypot(x, y)), (x, y), p, q) for p, q in sperre), (x, y)


def test_gleich_lange_versetzte_spannen_zahl_neben_der_hilfslinie():
    """Plan 2026-12-04, Nachbesserung A (Kamerahalter, Hauptansicht rechts): Lage der Langlochmitte 30 (169,12–199,12)
    und Bogenabstand 30 (184,12–214,12) sind gleich lang und um die halbe Spanne versetzt – die Hilfslinie des äußeren
    Maßes trifft die Mitte der inneren Zahl, das 1-mm-Raster der Lagen verfehlte das freie Fenster („30,00“ gekreuzt).
    Klemmt die Zahl, kommen Lagen direkt neben den kreuzenden Hilfslinien bzw. außen neben der Spanne dazu."""
    umriss = (149.1, 163.2, 200.9, 235.1)
    masse = [_v("lage", 169.12, 199.12, 230.94, 11.4), _v("bogen", 184.12, 214.12, 238.94, 11.4),
             _v("hoehe", 169.12, 229.12, 246.94, 11.4)]
    lage = reihen(masse, umriss)
    for m in masse:
        mitte, q = lage[m.schluessel]
        lo, hi = _textintervall(m, mitte)
        for n in masse:
            if abs(lage[n.schluessel][1] - umriss[2]) > abs(q - umriss[2]):
                for kante in (n.von, n.bis):
                    assert not lo < kante < hi, (m.schluessel, n.schluessel, kante)


def test_kleineres_mass_innen_auch_wenn_die_zahl_klemmt():
    """Zeichnungsprüfer lauf-6 Kamerasäule (05.12.2026): rechts neben der Hauptansicht standen 12,50 / 15,00 / 5,00 von
    innen nach außen – die klemmende Zahl der 5,00 war zwei Reihen nach außen gerückt, ihre Hilfslinie (135,69) kreuzte
    die Maßlinie der 12,50. Kleinere Maße innen (DIN 406-11): Ausrücken nur, wenn keine neue Kreuzung entsteht."""
    umriss = (150.0, 127.2, 183.13, 244.2)
    masse = [_v("12,5", 133.19, 139.44, 190.0, 12.0), _v("5", 133.19, 135.69, 190.0, 10.4),
             _v("15", 135.69, 143.19, 190.0, 26.0), _v("55", 133.19, 160.69, 190.0, 13.0),
             _v("200", 133.19, 233.19, 190.0, 16.8), _v("210", 133.19, 238.19, 190.0, 16.8)]
    lage = reihen(masse, umriss)
    quer = {k: q for k, (_, q) in lage.items()}
    assert quer["5"] < quer["12,5"] and quer["5"] < quer["15"], quer
    assert not [k for k in kreuzungen(masse, lage, umriss) if k[1] == "5"]
    # zwischen den Hilfslinien: nur 12,50/15,00 (versetzt überlappend, in jeder Reihenfolge eine Kreuzung)
    je = {m.schluessel: m for m in masse}
    spanne = [(a, b, x) for a, b, x in kreuzungen(masse, lage, umriss)
              if min(je[a].von, je[a].bis) < x < max(je[a].von, je[a].bis)]
    assert spanne == [("12,5", "15", 135.69)], spanne


def test_kreuzungen_findet_hilfslinie_durch_innere_masslinie():
    umriss = (150.0, 127.2, 183.13, 244.2)
    masse = [_v("innen", 133.0, 140.0, 190.0, 10.0), _v("aussen", 136.0, 150.0, 190.0, 10.0)]
    lage = {"innen": (136.5, 188.0), "aussen": (143.0, 196.0)}
    assert kreuzungen(masse, lage, umriss) == [("innen", "aussen", 136.0)]
    lage = {"innen": (136.5, 196.0), "aussen": (143.0, 188.0)}   # getauscht: die Hilfslinie 140 der inneren kreuzt
    assert kreuzungen(masse, lage, umriss) == [("aussen", "innen", 140.0)]


def test_aeusseres_mass_wechselt_die_seite_statt_die_masslinie_zu_kreuzen():
    """Zeichnungsprüfer lauf-6 Kamerahalter (Seitenansicht unten): die Zahl „10,50 ±0,10“ passt nicht zwischen ihre
    Hilfslinien und stand jenseits der Hilfslinie der 38,50 – deren Hilfslinie schnitt die Maßlinie der 10,50. Lässt
    sich das in den Reihen einer Seite nicht vermeiden, wechselt ein kreuzendes Maß auf die Gegenseite der Ansicht."""
    umriss = (49.5, 123.0, 112.2, 182.0)
    masse = [_h("10,5", 89.4, 100.3, 110.0, 27.13), _h("38,5", 67.4, 106.2, 110.0, 14.22),
             _h("21", 78.9, 100.3, 110.0, 27.13), _h("16,35", 89.4, 106.2, 190.0, 14.22)]
    ohne = reihen(masse, umriss)                                       # ohne freie Gegenseite: wie bisher
    assert kreuzungen(masse, ohne, umriss)
    lage = reihen(masse, umriss, gegenseiten={("h", "+"): 40.0})
    assert kreuzungen(masse, lage, umriss) == [], (lage, kreuzungen(masse, lage, umriss))
    assert sum(q > umriss[3] for _, q in lage.values()) >= 2   # ein Maß von unten nach oben
    zu_eng = reihen(masse, umriss, gegenseiten={("h", "+"): 12.0})      # oben nur Platz für eine Reihe
    assert sum(q > umriss[3] for _, q in zu_eng.values()) == 1


def test_aussen_stehende_zahl_jenseits_der_kreuzenden_hilfslinie():
    """Plan 2026-12-04 Punkt 9 (LochbildZ, Hauptansicht unten, live 04.12.2026): „10,50 ±0,10“ (Spanne 189–199,5, Zahl
    27,1 mm) passt nicht zwischen die Hilfslinien und steht außen. Rechts kreuzt die Hilfslinie der 21 (210) und weiter
    außen die der Gesamtbreite 90 (234,5) – 35 mm neben der Spanne, jenseits des Rasters der Außenlagen (15 × 1,5 mm);
    links liegt in derselben Reihe die Zahl der Stiftlage 12. Die Zahl blieb auf der Hilfslinie der 21. Beim
    Kamerahalter lag die Außenkante 6 mm neben der Spanne, das Raster reichte. Klemmt eine außen stehende Zahl, kommen
    Lagen direkt jenseits jeder kreuzenden Hilfslinie dazu."""
    umriss = (138.6, 178.5, 240.4, 260.4)
    masse = [_h("90", 144.5, 234.5, 133.5, 14.22), _h("12", 156.5, 144.5, 149.5, 14.22),
             _h("21", 210.0, 189.0, 141.5, 27.13), _h("10,5", 189.0, 199.5, 149.5, 27.13)]
    lage = reihen(masse, umriss)
    for m in masse:
        mitte, q = lage[m.schluessel]
        lo, hi = _textintervall(m, mitte)
        for n in masse:
            if lage[n.schluessel][1] < q:   # Reihe weiter außen (unter der Ansicht): Hilfslinie läuft durch
                for kante in (n.von, n.bis):
                    assert not lo - 0.5 < kante < hi + 0.5, (m.schluessel, n.schluessel, kante, mitte)
