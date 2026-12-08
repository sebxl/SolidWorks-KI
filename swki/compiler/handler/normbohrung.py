"""Handler "normbohrung" – Bohrungsassistent (IFeatureManager.HoleWizard5, ISO) mit allen Positionen in einem Feature
(Spec 2c §3; Aufrufkette wie S9b Baustein 21, Positionen laut Spike S10 Frage 2).

Die erste Position wird per SelectByRay auf der Fläche gewählt; die übrigen kommen als Skizzenpunkte in die
Positionsskizze, die danach voll bestimmt wird (Lagemaße nach `bezug`, im Maßprotokoll, per Gleichung an Parameter nur mit
ctx.gleichungen). Gewinde immer
kosmetisch, Größen und Normmaße aus swki/wissen/bohrungsnormen.yaml. Instanzen 1, 2, … in Reihenfolge der Positionen;
ihre Achspunkte gehen ins Bauprotokoll (masse_pruefen).

Sonderfall Stiftloch "durch alles": HoleWizard5 liefert dafür nie ein Feature (S10 Frage 1); dieser Fall läuft über
FeatureManager.CreateDefinition(swFmHoleWzd) → InitializeHole → Vorselektion → CreateFeature.
"""

import time
from dataclasses import replace

from swki.bemassung import MITTE, URSPRUNG, bezug_der_position, bezug_von, ist_punktbezug
from swki.compiler import sw
from swki.compiler.anker import AnkerFehler, zylinder_zu_punkten
from swki.compiler.fehler import FEATURE_NICHT_ERZEUGT, REFERENZ_NICHT_GEFUNDEN, BauFehler
from swki.compiler.handler.kanten import bohrungsfase
from swki.compiler.kontext import FeatureErgebnis
from swki.compiler.registry import handler
from swki.compiler.skizze import ebene_aus_flaeche, modellpunkt, positionen_festlegen, richtung
from swki.compiler.topologie import flaechen, loese_flaeche
from swki.spec.normen import (
    SW_ART, SW_BEFESTIGUNG, SW_END_BLIND, SW_END_DURCH_ALLES, SW_FM_HOLE_WZD, SW_NORM, groesse_text, norm_von,
    normmasse,
)
from swki.verbindung import mm

SW_SCHRAUBE_NORMAL = 1  # swWzdHoleScrewClearanceTypes_e.swScrewClearanceNormal
SW_GEWINDE_KOSMETISCH = 2  # swWzdHoleCosmeticThreadTypes_e.swCosmeticThreadWithoutCallout
SW_GEWINDE_BLIND = 0  # swWzdHoleThreadEndCondition_e.swEndThreadTypeBLIND
SW_GEWINDE_DURCH = 1  # swWzdHoleThreadEndCondition_e.swEndThreadTypeTHROUGH_ALL
SW_SEL_FACES = 2  # swSelectType_e.swSelFACES
SW_OBJEKT_GLEICH = 1  # swObjectEquality_e.swObjectSame (ISldWorks.IsSame)
_STRAHL_MM = 1.0  # Start des Auswahlstrahls über der Fläche
_STRAHL_RADIUS_M = 0.0005
_PAUSE_S = 0.5  # zwischen zwei Neuaufbauten, bis die weiteren Bohrungen da sind
_FRIST_S = 10.0


def hole_werte(art: str, gewindetiefe_m: float | None) -> list[float]:
    """Value1…Value12 von HoleWizard5 je Art (API-Hilfe, Remarks; −1 = Normwert/ungenutzt) – Abhängig von S10 Frage 1."""
    v = [-1.0] * 12
    if art == "gewinde":
        v[0] = -1.0 if gewindetiefe_m is None else gewindetiefe_m  # Tap Thread Depth
        v[6] = SW_GEWINDE_KOSMETISCH  # Cosmetic Thread Type
        v[7] = SW_GEWINDE_DURCH if gewindetiefe_m is None else SW_GEWINDE_BLIND  # Thread End Condition
    elif art in ("zylinderschraube", "senkschraube"):
        v[3] = SW_SCHRAUBE_NORMAL  # Screw Fit
    return v


def _stiftloch_durch(model, norm: str, masse: dict):
    """Stiftloch durch alles über CreateDefinition (HoleWizard5 liefert dafür nie ein Feature, S10 Frage 1).
    Die erste Position muss vorselektiert sein; das Feature liest danach FastenerType2 = −1 (akzeptiert)."""
    definition = model.FeatureManager.CreateDefinition(SW_FM_HOLE_WZD)
    if definition is None:
        raise BauFehler(FEATURE_NICHT_ERZEUGT, "Bohrungsassistent-Definition (swFmHoleWzd) nicht erzeugt",
                        schritt="feature")
    definition.InitializeHole(  # Sub ohne Rückgabewert; ein ungültiger Aufruf löst com_error aus
        SW_ART["stift"], SW_NORM[norm], SW_BEFESTIGUNG["stift"], masse["sw_groesse"], SW_END_DURCH_ALLES,
    )
    return model.FeatureManager.CreateFeature(definition)


def _bohrungen_pruefen(ctx, feature, fid: str, punkte: list) -> None:
    """Je Position muss das Feature eine Zylinderfläche haben, deren Achse durch den Achspunkt läuft (Senkung und
    Bohrung sind koaxial, beim Gewinde zählt der Kernlochzylinder). GetSketchPointCount zählt nur Skizzenpunkte und
    taugt dafür nicht: es lag bei 2, obwohl nur eine Bohrung erzeugt war."""
    zylinder = flaechen(feature)
    for k, punkt in enumerate(punkte, start=1):
        try:
            zylinder_zu_punkten(zylinder, [punkt], ctx.tol_mm)
        except AnkerFehler as e:
            raise BauFehler(FEATURE_NICHT_ERZEUGT, f"normbohrung {fid}: Bohrung an Position {k} fehlt "
                                                   f"(keine Zylinderfläche mit Achse durch {punkt})", schritt="feature") from e


def _neu_aufbauen_bis_vollstaendig(ctx, feature, fid: str, punkte: list, schlafe=time.sleep, uhr=time.monotonic) -> int:
    """Baut erzwungen neu auf, bis jede Position ihre Bohrung hat; Rückgabe: Zahl der Neuaufbauten.

    Nach dem Schließen der Positionsskizze hat das Feature nur die erste Bohrung; EditRebuild3 erzeugt die weiteren nicht
    immer, ForceRebuild3 meist. SolidWorks übernimmt die neuen Punkte aber verzögert: ein Neuaufbau davor liefert trotz
    Rückgabe True nur die erste Bohrung (~1 % der Bauten, unter CPU-Last häufiger; ein späterer Neuaufbau erzeugt alle,
    live belegt nach Stufe 4a). Deshalb bis _FRIST_S wiederholen, dazwischen _PAUSE_S warten."""
    beginn, versuche = uhr(), 0
    while True:
        ctx.model.ForceRebuild3(True)
        sw.rebuild(ctx.model)  # ein echter Neuaufbaufehler bricht sofort ab (REBUILD_FEHLER), ohne Wiederholung
        versuche += 1
        try:
            _bohrungen_pruefen(ctx, feature, fid, punkte)
            return versuche
        except BauFehler as e:
            dauer = uhr() - beginn
            if dauer >= _FRIST_S:
                raise BauFehler(e.code, f"{e} – nach {versuche} Neuaufbauten in {dauer:.1f} s", schritt=e.schritt) from e
        schlafe(_PAUSE_S)


def skizzenebene_in_positionsskizze(ctx, f: dict, se):
    """Skizzenfläche für die Positionsskizze: mit Bezug (Kanten für Rand, Fläche, Mittellinie) neu aufgelöst, und zwar in der
    offenen Skizze: Eine früher geholte Fläche trennt SolidWorks beim Öffnen, Schließen oder nächsten Neuaufbau
    (RPC_E_DISCONNECTED, spikes/s18_trennung.py). Der Körper ist dort auf den Stand vor der Bohrung zurückgerollt, die
    Kanten sind die der ungebohrten Fläche, ein Anker `{nahe}` genau auf einer Bohrung trifft sie also. Mehrdeutigkeit ist ein
    Baufehler. Bleibt als Absicherung: Wird keine Fläche gefunden oder liegt sie in einer anderen Ebene, ist das mit Rand- oder
    Flächenbezug ein Baufehler, mit nur `mitte` gilt die alte Ebene ohne Fläche (die Mittellinie bekommt dann ihr Längenmaß,
    Ruling 4a)."""
    bezuege = [b for k in range(max(len(f.get("positionen") or ()), 1))
               for b in bezug_von({"bezug": bezug_der_position(f.get("bezug"), k)}).values()
               if not ist_punktbezug(b)]  # ein Bohrungsbezug braucht keine Fläche
    if all(b == URSPRUNG for b in bezuege):
        return se
    try:
        neu = ebene_aus_flaeche(loese_flaeche(ctx, f["flaeche"]))
    except BauFehler as e:
        if e.code != REFERENZ_NICHT_GEFUNDEN:
            raise
        neu = None
    if neu is not None and neu.orientierung == se.orientierung and abs(neu.lage - se.lage) <= ctx.tol_mm:
        return neu
    if any(b not in (URSPRUNG, MITTE) for b in bezuege):
        raise BauFehler(REFERENZ_NICHT_GEFUNDEN, f"normbohrung {f['id']}: Skizzenfläche in der Positionsskizze nicht "
                                                 "wiedergefunden – Anker {feature, flaeche} verwenden",
                        schritt="skizze")
    return replace(se, flaeche=None)


@handler("normbohrung")
def normbohrung(ctx, f: dict) -> FeatureErgebnis:
    norm = norm_von(f)
    masse = normmasse(f["art"], f["groesse"], norm)
    if masse is None:
        raise BauFehler(FEATURE_NICHT_ERZEUGT, f"normbohrung {f['id']}: Größe {groesse_text(f['groesse'])} fehlt in der "
                                               "Maßtabelle", schritt="feature")
    flaeche = loese_flaeche(ctx, f["flaeche"])
    se = ebene_aus_flaeche(flaeche)
    punkte = [modellpunkt(se.orientierung, ctx.wert(u), ctx.wert(v), se.lage) for u, v in f["positionen"]]
    n = flaeche.normale
    x, y, z = (mm(c + _STRAHL_MM * nc) for c, nc in zip(punkte[0], n))
    sw.auswahl_leeren(ctx.model)
    if not ctx.model.Extension.SelectByRay(x, y, z, -n[0], -n[1], -n[2], _STRAHL_RADIUS_M, SW_SEL_FACES, False, 0, 0):
        raise BauFehler(REFERENZ_NICHT_GEFUNDEN, f"normbohrung {f['id']}: Fläche an Position 1 nicht getroffen",
                        schritt="auswahl")
    # SelectByRay wählt die erste getroffene Fläche: sie muss die gemeinte sein (kein Absatz davor, Position innerhalb)
    gewaehlt = ctx.model.SelectionManager.GetSelectedObject6(1, -1)
    if gewaehlt is None or ctx.app.IsSame(gewaehlt, flaeche.objekt) != SW_OBJEKT_GLEICH:
        sw.auswahl_leeren(ctx.model)
        raise BauFehler(
            REFERENZ_NICHT_GEFUNDEN,
            f"normbohrung {f['id']}: an Position 1 liegt nicht die gemeinte Fläche {f['flaeche']} "
            "(Position außerhalb oder Absatz davor)", schritt="auswahl")
    durch = bool(f.get("durch"))
    if f["art"] == "stift" and durch:
        feature = _stiftloch_durch(ctx.model, norm, masse)
    else:
        gewindetiefe = ctx.m(f["gewindetiefe"]) if "gewindetiefe" in f else None
        feature = ctx.model.FeatureManager.HoleWizard5(
            SW_ART[f["art"]], SW_NORM[norm], SW_BEFESTIGUNG[f["art"]], masse["sw_groesse"],
            SW_END_DURCH_ALLES if durch else SW_END_BLIND, -1, 0.0 if durch else ctx.m(f["tiefe"]), -1,
            *hole_werte(f["art"], gewindetiefe),
            "", False, False, True, False, True, False,
        )
    sw.auswahl_leeren(ctx.model)
    if feature is None:
        raise BauFehler(FEATURE_NICHT_ERZEUGT, f"normbohrung {f['id']} nicht erzeugt", schritt="feature")
    feature.Name = f["id"]
    positionen_festlegen(ctx, feature, lambda: skizzenebene_in_positionsskizze(ctx, f, se), f["positionen"],
                         f"{f['id']}_positionen", f.get("bezug"), f"{ctx.pfad(f['id'])}.positionen")
    _neu_aufbauen_bis_vollstaendig(ctx, feature, f["id"], punkte)
    features = [feature]
    if (fase := bohrungsfase(ctx, f, features, punkte)) is not None:
        features.append(fase)
    return FeatureErgebnis(features, richtung=richtung(se, True), punkte=punkte)
