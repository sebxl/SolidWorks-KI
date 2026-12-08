r"""Erzeugt das Regressionsblatt `mini.platzierung.json` von Hand aus Testdaten von test_seiten, test_reihen und
test_angaben (je Aufrufname der Aufzeichnung mindestens ein Aufruf; Spec 2026-12-05 §5.5). Neu erzeugen nur, wenn sich
die Aufrufe oder ihr Format ändern, danach `-m werkzeuge.zeichnung_nachlauf --baseline-erneuern` mit Grund im Commit:

    .venv\Scripts\python.exe tests\zeichnung\daten\blaetter\mini_erzeugen.py
"""
import json
import math
import sys
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(WURZEL))
from swki.zeichnung import angaben, aufzeichnung as aufz, reihen, seiten, zeichnen as z
from swki.zeichnung.reihen import LinMass
from tests.zeichnung.test_seiten import (FELD, HAUPT, MASSE, SPERREN, STRECKEN_SCHNITT, T_SCHNITT, T_UMRISS,
                                         UMRISSE)

a = aufz.starte()
# Runde 0: Vorwahl, Schnitt (Schraffurseite, Stummel), Bohrungsangaben
aufz.ruf("vorwahl", seiten.vorwahl, MASSE["haupt"], HAUPT, z._hindernisse(UMRISSE, "haupt", SPERREN), FELD,
         roh={"umrisse": UMRISSE, "rolle": "haupt", "sperren": SPERREN})
m250 = LinMass(0, "h", 167.5, 170.0, 130.0, 10.0, (118.5, 70.0))
m10 = LinMass(1, "h", 167.5, 177.5, 130.0, 10.0, (118.5, 118.5))
m150 = LinMass(2, "v", 68.5, 70.0, 205.0, 10.0, (170.0, 195.0))
masse = [m250, m10, m150]
aufz.ruf("schraffur_seiten", seiten.schraffur_seiten, masse, T_UMRISS, T_SCHNITT, T_SCHNITT)
for m in masse:
    print("stummel", m.schluessel, aufz.ruf("stummel", seiten.stummel, m, T_UMRISS, T_SCHNITT, T_SCHNITT,
                                            z._stummel_fremd(m, masse), roh={"masse": masse}))
# LochbildZ (test_angaben: weitere Lagen, Hinweislinie durch den eigenen Text)
kreis, umriss, groesse = ((88.65, 222.08), 3.75), (49.1, 163.2, 110.9, 235.1), (51.4, 15.4)
rahmen = [((20.0, 10.0), (20.0, 287.0))]
nachbar = [((149.0, 160.0), (149.0, 290.0))]
unten = [((10.0, 160.0), (160.0, 160.0))]
mass = [((70.0, 241.0), (105.0, 241.0)), ((105.0, 230.0), (105.0, 243.0))]
ansicht = [((49.1, 163.2), (49.1, 235.1)), ((110.9, 163.2), (110.9, 235.1)), ((49.1, 235.1), (110.9, 235.1)),
           ((80.0, 163.2), (80.0, 235.1)), ((49.1, 200.0), (110.9, 200.0))]
r = aufz.ruf("hinweis_lagen_bewertet", angaben.hinweis_lagen_bewertet, kreis, umriss,
             rahmen + nachbar + unten + mass + ansicht, groesse, mass)
print("lochbild", r[0])
# Konstruiert: alle 16 ersten Lagen kreuzen mit der Hinweislinie eine Maßlinie (1,5), außen Hindernisse x = ±23;
# frei ist nur eine weitere Lage mit dem Text über der Bohrung – die Hinweislinie liefe durch den eigenen Text (1,9)
mx, my = 200.0, 150.0
quer = []
for w in (45, 135, 225, 315):
    c, s = math.cos(math.radians(w)), math.sin(math.radians(w))
    p = (mx + 8 * c, my + 8 * s)
    quer.append(((p[0] - 1.5 * s, p[1] + 1.5 * c), (p[0] + 1.5 * s, p[1] - 1.5 * c)))
wand = [((mx + 23, 50.0), (mx + 23, 250.0)), ((mx - 23, 50.0), (mx - 23, 250.0))]
r = aufz.ruf("hinweis_lagen_bewertet", angaben.hinweis_lagen_bewertet, ((mx, my), 3.0), (150.0, 100.0, 250.0, 200.0),
             wand, (30.0, 4.0), (), linien=quer, zeilen=1)
print("konstruiert", r[:3])
# Runde 1: Seitenwechsel und Stummel vor den Reihen, Reihen, Hinweis, Radiuszahl, Beschriftung
aufz.neue_runde()
gm = [LinMass(0, "h", 165.1, 168.2, 123.2, 11.6, (138.4, 132.2)), LinMass(1, "v", 139.4, 133.2, 143.0, 14.2, (164.1, 155.2)),
      LinMass(2, "h", 159.1, 168.2, 111.2, 14.2, (138.4, 132.2))]
namen, gewechselt, vorwahl = ["D1@f2", "D2@f2", "D3@f2"], {("haupt", "D3@f2"): None}, {("haupt", "D2@f2"): "+"}
print("gewechselt", aufz.ruf("gewechselte_masse", z.gewechselte_masse, [(None, m, 0.5) for m in gm], namen, "haupt",
                             HAUPT, gewechselt, vorwahl,
                             roh={"masse": [(m, 0.5) for m in gm], "namen": namen, "rolle": "haupt", "umriss": HAUPT,
                                  "gewechselt": gewechselt, "vorwahl": vorwahl}))
print("stummel_vorlauf", aufz.ruf("stummel_vorlauf", seiten.stummel_vorlauf, m150, 176.0, 62.0, T_UMRISS))
um = (49.5, 123.0, 112.2, 182.0)
rm = [LinMass("10,5", "h", 89.4, 100.3, 110.0, 27.13), LinMass("38,5", "h", 67.4, 106.2, 110.0, 14.22),
      LinMass("21", "h", 78.9, 100.3, 110.0, 27.13), LinMass("16,35", "h", 89.4, 106.2, 190.0, 14.22)]
print("reihen", aufz.ruf("reihen", reihen.reihen, rm, um, {}, {("h", "+"): 40.0}))
nut = [((100.0, 205.0), (160.0, 205.0)), ((100.0, 207.0), (160.0, 207.0))]
print("radius", aufz.ruf("radius_zahl_frei", reihen.radius_zahl_frei, (140.5, 214.5), (140.5, 212.5),
                         (142.5, 214.5), 8.0, nut, 12.0))
umrisse = {"schnitt": T_UMRISS, "haupt": (300.0, 200.0, 350.0, 250.0)}
print("beschriftung", aufz.ruf("beschriftung_lage", seiten.beschriftung_lage, T_UMRISS, STRECKEN_SCHNITT,
                               (175.0, 60.32), FELD, [u for u, _ in z._hindernisse(umrisse, "schnitt", SPERREN)],
                               roh={"umrisse": umrisse, "rolle": "schnitt", "sperren": SPERREN}))
aufz.beende()
ziel = Path(__file__).with_name("mini.platzierung.json")
daten = a.als_dict({"name": "mini", "spec": "von Hand (test_seiten, test_reihen, test_angaben)", "format": "A3quer"})
ziel.write_text(json.dumps(daten, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
print(ziel.stat().st_size, "Bytes")
