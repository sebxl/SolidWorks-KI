"""Zeichnungspflicht nach Verfahren (Nutzerentscheidung 29.11.2026): Zeichnungsableitung nur für Teile, die gefräst,
gedreht, geschliffen oder erodiert werden. Additiv gefertigte Teile und Kaufteile (dazu zählen Normteile und Profile)
werden nicht abgeleitet.

Form nach Design §4.1: `verfahren` ist das Grundverfahren (`fraesen`, `drehen`, additiv `druck`), Schleifen und
Erodieren stehen als `bearbeitung` am Feature – ein geschliffenes oder erodiertes Teil hat also `fraesen` bzw. `drehen`.
Ohne `verfahren` wird rückwärtskompatibel gezeichnet, mit Meldung VERFAHREN_FEHLT (nie still); mit typischem
Druckwerkstoff entfällt die Zeichnung, bis `verfahren` gesetzt ist. Eine Teil-Spec, die nur ein Profil oder Kaufteil
nachbildet, erkennt swki nicht sicher (offener Punkt: dort `verfahren` setzen bzw. nicht zeichnen). Rein, ohne COM:
`swki zeichnen`, `swki zeichnung pruefen`, `swki durchlauf --zeichnung` und `swki validieren` (Hinweis) nutzen sie."""

import re

NUTZER = "Nutzer 29.11.2026"
GEZEICHNET = frozenset({"fraesen", "drehen"})   # Schleifen/Erodieren: `bearbeitung` am Feature (Design §4.1)
# Typische Druckwerkstoffe, normalisiert (klein, ohne Leerzeichen, Binde- und Unterstriche); exakt, kein Teilstring
DRUCKWERKSTOFFE = frozenset({"abs", "pla", "petg", "asa", "pa12"})
KAUFTEIL_ARTEN = {"kaufteil": "Kaufteil", "normteil": "Normteil"}


def _norm(text) -> str:
    return re.sub(r"[\s_-]", "", str(text)).casefold()


def druckwerkstoff(spec: dict) -> bool:
    return spec.get("material") is not None and _norm(spec["material"]) in DRUCKWERKSTOFFE


def zeichnungspflicht(spec: dict, teil: str) -> tuple[str | None, list[str]]:
    """(entfällt, Meldungen): `entfällt` ist die Meldung ZEICHNUNG_ENTFAELLT mit Grund (dann nicht zeichnen), sonst None;
    Meldungen beim Zeichnen (VERFAHREN_FEHLT). `teil`: Dateiname der Spec für die Meldung."""
    if (art := KAUFTEIL_ARTEN.get(spec.get("art"))) is not None:
        return f"ZEICHNUNG_ENTFAELLT: {teil} – {art}, wird nicht abgeleitet ({NUTZER})", []
    verfahren = spec.get("verfahren")
    if verfahren in GEZEICHNET:
        return None, []
    if verfahren == "druck":
        return f"ZEICHNUNG_ENTFAELLT: {teil} – additiv gefertigt (verfahren: druck), wird nicht abgeleitet ({NUTZER})", []
    if verfahren is not None:
        return None, []   # unbekannter Wert: das Schema meldet ihn (lade_spec), nie still entfallen
    if druckwerkstoff(spec):
        return (f"ZEICHNUNG_ENTFAELLT: {teil} – Druckwerkstoff {spec['material']} ohne verfahren: verfahren setzen "
                f"(druck: keine Zeichnung; fraesen/drehen: wird gezeichnet) ({NUTZER})"), []
    return None, [f"VERFAHREN_FEHLT: {teil} – ohne verfahren gezeichnet; abgeleitet werden nur gefräste, gedrehte, "
                  f"geschliffene oder erodierte Teile ({NUTZER}): verfahren setzen (fraesen, drehen oder druck)"]


def hinweis_validieren(spec: dict) -> list[dict]:
    """`swki validieren`: Druckwerkstoff ohne `verfahren` – vermutlich ein Druckteil, dessen Zeichnung entfällt."""
    if spec.get("art") != "teil" or "verfahren" in spec or not druckwerkstoff(spec):
        return []
    return [{"art": "zeichnung", "pfad": "verfahren",
             "meldung": f"Druckteil? Werkstoff {spec['material']} ohne verfahren – verfahren: druck setzen, dann entfällt "
                        f"die Zeichnung ({NUTZER}); gefräst/gedreht: verfahren: fraesen bzw. drehen"}]
