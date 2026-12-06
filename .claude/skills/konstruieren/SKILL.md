---
name: konstruieren
description: Konstruiert ein Einzelteil in SolidWorks aus Skizze, Beschreibung oder Anweisung – Spezifikation schreiben, validieren, Rückfragen, Freigabe durch den Nutzer, bauen, prüfen, unabhängiger Prüfer, nachbessern, Bericht. Verwenden, wenn der Nutzer ein Teil konstruiert, gebaut oder ein aus eigener swki-Spec gebautes Teil geändert haben will. Fremde Dateien, die swki nicht gebaut hat, gehen über den Skill aendern.
---

# Konstruieren (Einzelteil, Stufe 2/2c)

Alle Befehle: `.venv\Scripts\python.exe -m swki …` (Ausgabe JSON, Exit 0 = ok). Längen in mm, Winkel in Grad.
Längere Python-Schnipsel mit dem Write-Tool als Datei (Scratchpad) anlegen und `.venv\Scripts\python.exe <datei>`
ausführen. Nie Befehle, die auf stdin warten (`python - <<'EOF' … || python - <<'EOF'`, `python -` oder `cat` ohne
Eingabe): sie hängen bis zum 2-min-Zeitlimit.

## 1. Auftrag anlegen
- Ordner `auftraege/<auftrag>/` (Name wie vom Nutzer, sonst kurz und sprechend), Eingaben nach `eingabe/`.
- Ein Teil je Auftrag.
- Mehrere Teile, die zusammengebaut werden: Skill `baugruppe` (eine Freigabe für Baugruppe und Teile).

## 2. Spezifikation schreiben
- Datei `auftraege/<auftrag>/<name>.yaml` nach `schema/teil.schema.json`. Dieser Skill enthält alles Nötige (Elemente,
  Endbedingungen, Kurzreferenz Prüfwerte) – Schema und Vorlagen nur bei einem Validierfehler nachlesen.
- Zeichnung lesen (vor dem Schreiben, einmal und knapp): Projektionsmethode am Symbol im Schriftfeld – ISO E
  (Erstwinkel): Draufsicht **unter** der Vorderansicht, Ansicht von links **rechts** daneben; ISO A (Drittwinkel):
  Draufsicht **über** der Vorderansicht, Ansicht von rechts **rechts** daneben. Je Ansicht festhalten: Blickrichtung
  als Modellachse und welche Modellachse im Bild nach rechts/oben zeigt; erst dann Lagemaße mit Vorzeichen
  umrechnen und je Maß die Bezugskante nennen (Plattenrand oder Gehäuse?).
- **Maßliste (Pflicht bei Zeichnung oder Maßbild), vor dem Schreiben der Spec:** jedes Maß **jeder** Ansicht (auch
  Rück- und Seitenansichten, Lagemaße einzelner Merkmale) als Kommentarblock am Kopf der Spec, je Ansicht eine Zeile in
  Kürzeln: `# Ansicht A (Rück): 20,3 M8-Mitte ab rechter Kante → SX; 12 Höhe ab Boden → SH; …`. Jedes Maß muss so in
  einem Parameter, Ausdruck oder Kommentar der Spec wieder auftauchen; ein Maß ohne Ziel ist übersehen – erst
  einordnen, dann weiterschreiben. Zwei Maße für dasselbe Merkmal, die nicht genau gleich sind (20,25/20,22), nicht
  stillschweigend angleichen: beide führen oder die Wahl kommentieren.
- Kommentare knapp: je Annahme eine Zeile.
- Maße, die zusammenhängen, als `parameter` und Ausdrücke (`"=L/2-20"`); swki rechnet sie aus, in SolidWorks stehen
  Zahlen zum Bezug (Abschnitt Bemaßungsbezug). Keine Gleichungen; `gleichungen: true` (Top-Level) nur auf Wunsch des Nutzers.
- Lagen, die vom Rand oder von der Mitte abhängen, als Ausdruck **des Bezugs** schreiben (`"=-L/2+RA"`) und `bezug` setzen.
- Anforderungsmaße (vom Nutzer vorgegeben oder zu prüfen) immer als `parameter` führen: feste Zahlen in Features
  gehören zum Bauweg und sind von der Freigabe-Prüfsumme nicht geschützt.
- Anforderungen nie nur als Kommentar: was gebaut oder geprüft werden muss, gehört in `parameter`, Features oder
  `pruefung`. Kommentare erläutern nur; die Freigabe-Kopie behält sie für den Prüfer.
- **Spec-Syntax vollständig** (Schema nicht lesen; `?` = optional, `wert` = Zahl oder `"=Ausdruck"`):
  ```yaml
  art: teil
  name: Platte                                  # [A-Za-z0-9_-], keine Leerzeichen. Kopf: material?, eigenschaften?
                                                #       {Benennung: …}, parameter? {L: 100},
  material: "1.0038"                            #       pruefung?, max_nachbesserungen?
  parameter: {L: 100, B: 60, T: 10}
  features:
    - id: f1
      typ: extrusion                            # oder schnitt
      skizze:
        ebene: oben                             # vorne | oben | rechts | {feature: f1, flaeche: "+y"} (±x/±y/±z)
                                                # | {versatz: {ebene: oben, abstand: 20}} | {nahe: [x, y, z]}
        elemente:                               # mehrere geschlossene Profile: innere sind Löcher
          - {rechteck: {mitte: [0, 0], breite: "=L", hoehe: "=B", radius?: 3, bezug?: {u: mitte, v: "-rand"}}}
          - {kreis: {mitte: [u, v], durchmesser: 10, bezug?: …}}
          - {langloch: {mitte: [u, v], laenge: 3, breite: 5, winkel?: 0, bezug?: …}}   # laenge = Mittenabstand der Bögen
          - {polygon: {punkte: [[u, v], …], radien?: 2}}
          - {kontur: {start: [u, v], segmente: [{linie: [u, v]}, {bogen: [u, v], mitte: [u, v]}]}}
          - {mittellinie: {von: [u, v], bis: [u, v]}}                     # Rotationsachse
      ende: {typ: blind, tiefe: "=T"}           # | {typ: mittig, tiefe} | {typ: durch_alles}
                                                # | {typ: bis_flaeche, flaeche: <anker>}
                                                # | {typ: versatz_von_flaeche, flaeche: <anker>, abstand}
                                                # optional: umkehren: true, formschraege: {winkel, querschnitt}
    - {id: f2, typ: bohrung, flaeche: {feature: f1, flaeche: "+y"}, positionen: [[u, v], …], durchmesser: 6,
       tiefe: 8, bezug?: …, fase?: 0.5}         # oder durch: true; senkung?: {durchmesser, tiefe}
    - {id: f3, typ: normbohrung, art: gewinde, groesse: M6, flaeche: <anker>, positionen: [[u, v]], tiefe: 12,
       gewindetiefe: 10, bezug?: …, fase?: nenn}  # art: gewinde | zylinderschraube | senkschraube | stift (groesse 8)
    - {id: f4, typ: rotation, skizze: {…, elemente: [<profil>, {mittellinie: …}]}, winkel?: 360, schnitt?: true}
    - {id: f5, typ: verrundung, kanten: [{feature: f1, auswahl: senkrechte_kanten}], radius: 2}   # fase: abstand, winkel?
    - {id: f6, typ: muster_linear, features: [f2], richtung1: {achse: x, abstand: 20, anzahl: 3}}
    - {id: f7, typ: spiegeln, features: [f2], ebene: rechts}
    - {id: f8, typ: referenz, ebene: {basis: oben, abstand: 50}}           # oder achse: x|y|z
    - id: f9                                    # Profil entlang eines offenen Pfads (Kanal, Nut, Rohr)
      typ: austragung                           # schnitt?: true
      profil: {ebene: rechts, elemente: [{kreis: {mitte: [0, 0], durchmesser: "=D"}}]}   # genau ein kreis | rechteck
      pfad: {ebene: oben, start: [0, 0], segmente: [{linie: [40, 0]}, {bogen: [60, 20], mitte: [40, 20]}]}
                                                # Bogen optional uhrzeigersinn: true (nur hier)
  ```
  Kanten: `{feature, auswahl: senkrechte_kanten|alle_kanten}`, `{feature, kanten_an: "+y"}`, `{nahe: [x, y, z]}`.
- Ebenen: `vorne` (Normale +Z), `oben` (+Y), `rechts` (+X). Skizzenkoordinaten (u, v): vorne X=u, Y=v · oben X=u, Z=−v ·
  rechts Z=−u, Y=v.
  Skizzen und `positionen` auf Flächen und Versatzebenen nutzen dieselbe (u, v)-Zuordnung wie die parallele
  Standardebene (Fläche ±y wie `oben`: X=u, Z=−v), unabhängig vom Vorzeichen der Normale.
- Flächen/Kanten bevorzugt semantisch (`{feature, flaeche}`, `{feature, auswahl}`), sonst `{nahe: [x, y, z]}`.
  Liegen zwei Flächen gleich weit außen (`REFERENZ_MEHRDEUTIG`), den Anker auf `{nahe}` umstellen – die Geometrie folgt
  nur der Funktion (keine Stufe, kein Versatz für den Bauweg).
- Schnitt geht standardmäßig gegen die Skizzennormale (von einer Deckfläche ins Material); `umkehren: true` dreht.
- Bohrungen für Schrauben, Gewinde und Stifte als `typ: normbohrung` (`art: gewinde | zylinderschraube |
  senkschraube | stift`, `groesse` wie „M8“, „M10x1“ bzw. Stift-Nenndurchmesser `8`, `durch: true` oder `tiefe`,
  bei Gewinde mit `tiefe` ist `gewindetiefe` ≤ `tiefe` Pflicht, bei Gewinde mit `durch` ist sie erlaubt).
  Nur Größen aus `swki/wissen/bohrungsnormen.yaml`; `validieren` nennt die verfügbaren. Gewinde werden kosmetisch gebaut. `bohrung` bleibt für freie Durchmesser. Die erste Position
  muss auf der gemeinten `flaeche` liegen (kein Absatz davor, sonst Abbruch). Mit `rand`/`flaeche` im `bezug` löst swki
  die Fläche in der offenen Positionsskizze neu auf; dort ist die Bohrung zurückgerollt, `{nahe}` darf also genau auf
  einer Position liegen. Fehlt sie dort doch (`REFERENZ_NICHT_GEFUNDEN`): `{feature, flaeche}` verwenden.
- Zahnräder und Zahnstangen als `typ: verzahnung` (Spec 4b, Vorlage `tests/referenz/zahnstangentrieb/`): `art:
  stirnrad | zahnstange`, `ebene` (Standardebene oder `versatz`, keine Fläche), `mitte` (Stirnrad: Radachse;
  Zahnstange: Mitte von Zahn 1 auf der Profilmittellinie), `modul` (DIN 780 Reihe 1), `zaehne` (Stirnrad ≥ 17),
  `breite`, `zahndickenabmass` (< 0 für Flankenspiel, z. B. −0,05 bei m 2); Stirnrad optional `winkel` (Zahn 1 gegen
  +u), Zahnstange optional `kopf: "-v"`; Anforderungswerte als Parameter. Das Feature baut das ganze Rad bzw. nur das
  Zahnband der Zahnstange: den Rücken als eigene Extrusion genau bis an die Fußlinie (1,25·m unter der
  Profilmittellinie), sonst entstehen zwei Körper. Wellen mit Rädern: Räder als `verzahnung`, die Wellenabschnitte
  zwischen ihnen als Kreis-Extrusionen ohne Überlappung (Ausnahme von Modellierregel 1, sonst stimmt `volumen: auto`
  nicht). Radachse: `{feature: <id>, instanz: 1, achse: true}`. In Ausdrücken ist `pi` erlaubt (Zahnstangenlänge
  `=Z*pi*M`). `swki pruefen` prüft Kopf-/Fußkreis, Zähnezahl und Zahnweite bzw. Teilung und Zahndicke selbst
  (`verzahnungen`); `huellquader` bei Rädern weglassen (die Box hängt von der Lage der Zähne ab).
  Bauzeit und Speicher: ein Rad z 50 braucht ca. 20 s (rund 0,4 s je Zahn), ein Teil mit Rad ca. +1,4–1,8 GB Private
  Bytes; in Live-Serien nach jedem Teil mit Rädern SolidWorks neu starten. Zähnezahlen weit über 50 dauern entsprechend
  länger.
- Skizzenelemente: `rechteck` (optional `radius`), `polygon` (optional `radien`: ein Wert oder je Ecke, 0 = scharf,
  Radius < halbe kürzere Nachbarkante), `langloch` (`mitte`, `laenge` = Mittenabstand der Bögen, `breite`, `winkel`
  zu u in [0, 180)), `kontur` (`start`, `segmente` aus `{linie: [u, v]}` und `{bogen: [u, v], mitte: [u, v]}`, Bögen
  gegen den Uhrzeigersinn in (u, v), letzter Endpunkt = `start`), `kreis`, `mittellinie`.
- Bemaßungsbezug (Paket Bemaßungsbezug, Vorlage `tests/referenz/zentrieraufnahme/`): `bezug: {u?, v?}` an `rechteck`,
  `kreis`, `langloch` (im Element) sowie `bohrung` und `normbohrung` (am Feature, gilt für alle `positionen` und die
  Senkung) sagt je Achse, **wovon aus** SolidWorks bemaßt; die Koordinaten der Spec bleiben absolut (Parameter,
  Ausdrücke), swki rechnet den Maßwert. Werte: `ursprung` (Vorgabe), `mitte` (symmetrisch zur Mittelebene **durch den
  Ursprung**: Paare spiegelbildlich zu 0 bekommen ein Abstandsmaß, Punkte auf 0 eine Ausrichtung), `"-rand"`/`"+rand"`
  (Randkante der Skizzenfläche in −/+ Richtung), `{flaeche: <anker>}` (die Kante der Skizzenfläche in dieser Seitenfläche,
  z. B. Gewinde 15 mm vor der Wand eines Absatzes: `bezug: {u: {flaeche: {feature: f2, flaeche: "-x"}}}`).
  `rand` und `flaeche` nur in Skizzen auf Flächen (`validieren` lehnt sie auf Standard- und Versatzebenen ab; keine passende
  Kante: `REFERENZ_NICHT_GEFUNDEN`, mehrere gleich weit außen: `REFERENZ_MEHRDEUTIG`). Beim `rechteck` zählt die dem Bezug
  zugewandte Seite (Tasche „5 mm vom Rand“ = Taschenwand). `polygon` und `kontur` haben keinen Bezug (Maße zum Ursprung).
  - **Stil:** symmetrische Bilder `mitte`, alles andere `rand` der Fläche, an der das Teil gefertigt oder angeschlagen
    wird; ein Teil hat möglichst **eine** Bezugsecke, keine Maßketten. Symmetrie um eine andere Mitte als den Ursprung
    gibt es nicht: den Ursprung auf diese Mitte legen oder von der Kante bemaßen.
  - **Rechteck:** Grundplatten um den Ursprung mit `mitte: [0, 0]` und `bezug: {u: mitte, v: mitte}` (nie über eine Ecke mit
    `=-L/2`), so wächst die Platte beim Ändern symmetrisch; Platte mit Ecke im Ursprung `ursprung`.
  - Beispiel (Platte L × B um den Ursprung, zwei Gewinde 10 mm vom linken Rand, symmetrisch ±ZG): Rechteck
    `bezug: {u: mitte, v: mitte}`, `normbohrung` mit `positionen: [["=-L/2+RA", "=ZG"], ["=-L/2+RA", "=-ZG"]]` und
    `bezug: {u: "-rand", v: mitte}`.
  - **Bezug auf eine andere Bohrung** (Lochbild-Maße, Nutzer 29.11.2026; Vorlage `tests/referenz/zeichnung/lochbild_z.yaml`):
    nur an `bohrung`/`normbohrung` darf eine Achse eine **Liste je Position** sein (gleich lang wie `positionen`), mit
    `{bohrung: n}` (Nummer ab 1 wie `instanz` in `pruefung`) für „Abstand zur Bohrung n“. SolidWorks bemaßt dann zwischen
    den beiden Achsen (bei gleicher Lage: Ausrichtung, kein Maß 0); `positionen` bleiben absolut. Ein Lochbild-Maß mit
    Toleranz bekommt einen eigenen Parameter in der Koordinate (`"=SZ1+SA"`) und `toleranzen: {SA: …}` – das
    Zeichnungsmaß trägt sie, weil roh der Unterschied der Koordinaten ist (`=(SZ1+SA) - (SZ1)`). Tolerierte Parameter
    nicht in Koordinaten von Positionen mit Rand- oder Ursprungsbezug: deren Maß trüge die Toleranz mit (Kette so legen,
    dass am Rand nur Koordinaten ohne sie hängen). Keine Kette, die sich schließt (`validieren`: „zyklisch“); ein anderes
    Feature als Ziel gibt es noch nicht.
    ```yaml
    # Stiftabstand 15 ±0,02: Bohrung 1 zum Rand, Bohrung 2 über Bohrung 1
    positionen: [["=SY", "=SZ1"], ["=SY", "=SZ1+SA"]]
    bezug: {u: "-rand", v: ["-rand", {bohrung: 1}]}
    # Lochbild ±0,1 (T3 vorn auseinander, A2 hinten darüber): u 1 → 2 (T3), 2 → 3 (T3/2), 3 zum Rand; v 1 zum Rand
    positionen: [["=KY+T3/2", "=Z0+A1"], ["=KY-T3/2", "=Z0+A1"], ["=KY", "=Z0+A1+A2"]]
    bezug: {u: [{bohrung: 2}, {bohrung: 3}, "-rand"], v: ["-rand", {bohrung: 1}, {bohrung: 1}]}
    ```
- Endbedingungen: `blind`, `durch_alles`, `mittig`, `bis_flaeche` (`flaeche`), `versatz_von_flaeche` (`flaeche`,
  `abstand`; der Versatz geht zur Skizze hin – z. B. Restwandstärke über der Unterseite). Bekannte Einschränkung: ein
  Aufsatz mit `versatz_von_flaeche`, dessen Skizze abgesetzt über der Zielfläche liegt, ergibt einen getrennten Körper
  – dafür `bis_flaeche` oder `blind` verwenden. `swki pruefen` meldet mehrere Volumenkörper als Mangel (Prüfung
  `koerper`: „2 Volumenkörper statt 1“).
- Schräge Wände eines extrudierten Elements (konischer Zapfen, Einführschräge, Trichter, verjüngter Steg) als
  `formschraege` im `ende` von `extrusion`/`schnitt` (Paket Formschräge, Vorlage `tests/referenz/zentrieraufnahme/`):
  `formschraege: {winkel: "=W", querschnitt: kleiner | groesser}`. Der Winkel (Grad, 0 < winkel < 90) zählt gegen die
  Extrusionsrichtung und ist ein Parameter. `querschnitt` gilt von der Skizze weg für den extrudierten Bereich
  (Material beim Aufsatz, Aussparung beim Schnitt): `kleiner` = Zapfen verjüngt sich, Tasche wird zum Boden enger;
  `groesser` = wird weiter. Bei `mittig` gilt das zu beiden Seiten. Ein Trichter wird von der Seite skizziert, deren
  Durchmesser Anforderung ist (enge Seite → `groesser`, weite Seite → `kleiner`). Seitenflächen eines schrägen
  Features sind nicht achsparallel: nicht mit `{feature, flaeche: "+x"}`/`kanten_an` quer zur Extrusion und nicht
  mit `senkrechte_kanten` ansprechen (`validieren` lehnt das ab), sondern mit `nahe`; Ecken als Eckradius in der
  Skizze (wird mitgeschrägt). `validieren` meldet, wenn das Profil bei `kleiner` zusammenfällt (Kreis, Rechteck,
  Eckradius, Langloch). `swki pruefen` misst Winkel und Richtung jeder Seitenfläche selbst (`formschraegen`);
  `volumen: auto` rechnet Kreis, Rechteck (auch mit Eckradius), Langloch und konvexe Polygone bei `blind`/`mittig`
  (nur ein Profil je Skizze). Die Skizze eines schrägen Features liegt auf einer Standardebene, einer Versatzebene
  oder einem Flächenanker `{feature, flaeche}` – nicht auf `{nahe}` (`validieren` lehnt das ab).
  `durchmesser_pruefen` findet an schrägen Features keinen Zylinder; Maße über Deck- und Bodenfläche mit
  `masse_pruefen`.
- Kanäle, Nuten und Rohre entlang einer Kurve als `typ: austragung` (Spike S20 e): Profil und Pfad auf Standard- oder
  Versatzebenen, das Profil senkrecht auf dem ersten Segment mit der Mitte auf dem Pfadanfang, der Pfad offen und
  tangentenstetig (Bogen zwischen zwei Linien), jeder Bogen weiter als das halbe Profil – `validieren` prüft das.
  `volumen: auto` rechnet Profilfläche × Pfadlänge; bei einem Aufsatz `huellquader` von Hand angeben.
- Reservierte IDs (`achse_x|y|z`, Endungen `_skizze`, `_senkung`, `_positionen`, `_fase`, `_pfad`, `<skript-id>_<n>`) nicht als Feature-IDs
  verwenden; `validieren` lehnt sie ab, sie gehören dem Compiler.
- Braucht das Teil Normteile (Schrauben, Stifte …), diese über den Skill `normteile` holen.
- Was das Schema nicht abbildet: `typ: skript` mit `luecke:` und Datei `skripte/<id>.py` (`def bauen(ctx)`), nie weglassen.
- `pruefung` immer füllen: `huellquader` (`auto` oder [X, Y, Z]), `volumen` (`auto` oder Wert), wichtige Maße unter
  `masse_pruefen`, `schwerpunkt` für Symmetrie/Spiegelfehler. Kurzreferenz (vollständig, Schema nicht extra lesen):
  ```yaml
  pruefung:
    huellquader: auto                           # oder Kanten in X, Y, Z: ["=B", "=H", "=L"]
    volumen: {soll: auto}                       # oder Zahl; optional toleranz_prozent
    schwerpunkt: {soll: [0, null, 0]}           # null = Koordinate nicht prüfen; optional tol
    masse_pruefen:                              # Abstand zweier Messpunkte; optional tol (mm)
      - {was: Höhe, von: {feature: f1, flaeche: "-y"}, zu: {feature: f2, flaeche: "+y"}, soll: "=H"}
      - {was: Lochabstand, von: {feature: f3, instanz: 1, achse: true}, zu: {feature: f3, instanz: 2, achse: true}, soll: "=A"}
      - {was: Loch zur Kante, von: {feature: f1, flaeche: "-x"}, zu: {feature: f3, instanz: 1, achse: true}, soll: "=E"}
    durchmesser_pruefen:                        # Zylinderfläche des Features nahe einem Punkt auf dem Mantel
      - {was: Zapfen, feature: f4, nahe: ["=X0+D/2", "=H+5", 0], soll: "=D"}
  ```
  Messpunkte: `{feature, flaeche: "+x"|"-x"|…}` = Fläche des Features, deren Normale aus dem Material zeigt (Boden einer
  von oben geschnittenen Tasche: `+y`, Deckfläche eines Aufsatzes nach oben: `+y`, seine Auflage: `-y`),
  `{feature, instanz, achse: true}` (nur `bohrung`/`normbohrung`, nicht an
  Extrusionen – deren Lage über `durchmesser_pruefen` mit `nahe` oder `schwerpunkt` prüfen), `{punkt: [x, y, z]}`.
  `huellquader: auto` rechnet aus den Aufsätzen (Schnitte und Bohrungen verkleinern ihn nicht); `validieren` zeigt die
  `auto`-Werte zum Abgleich mit der Zeichnung und lehnt `auto` ab, wo es nicht geht (Verzahnung, Skript, Kreismuster
  von Aufsätzen, Skizze auf `nahe`) – dort Kanten angeben. Weicht ein von Hand angegebener Hüllquader von der Rechnung
  ab, meldet `validieren` einen Hinweis `pruefwert`, und `swki durchlauf --freigeben` hält vor der Freigabe an.
  Nicht von Hand nachrechnen (kein Python für Volumen oder Schwerpunkt): `volumen: {soll: auto}` rechnet auch Löcher
  in derselben Skizze und Durchgänge (`durch_alles`, `durch`) durch eine Platte; `schwerpunkt` nur für
  Symmetrieachsen (0) und sonst `null`. Die Lage asymmetrischer Merkmale zeigt der Steckbrief nach dem Bau.
  Ineinanderliegende Schnitte (oder Aufsätze) ab derselben Skizzenebene, z. B. Freiraum hinter einer Senkung, rechnet
  `auto` richtig (gemeinsamer Teil zählt einmal); Überlappungen anderer Art vermeiden.
  `auto` setzt voraus, dass Aufsätze nicht in andere Körper hineinragen: einen Aufsatz auf der Fläche beginnen lassen,
  auf der er steht. Ausnahme: Wird seine Grundkante mitgeschrägt (Formschräge an einem `mittig`-Steg, der quer zur
  Platte skizziert ist), das Profil 1 mm in die Platte führen – sonst bleibt ein Keilspalt (2 Körper); `auto` zählt
  die Überlappung doppelt, bleibt bei 1 mm aber in der Toleranz.
  Ebenso liegen Schnitte ganz im Material: ein Schnitt, der über das bisherige Material hinausragt (Lagerbohrung in
  der Teilfuge als Vollkreis, Tasche über die Kante), zöge `auto` ganz ab – `validieren` meldet `auto` dann als nicht
  berechenbar. Das Profil ins Material legen (Halbkreis als `kontur`) oder die Bohrung gleich in die Kontur des
  Aufsatzes nehmen.
- Funktion, Toleranz, Rauheit (Zeichnungsableitung, Design `docs/superpowers/specs/2026-11-16-zeichnungsableitung-design.md`
  §4): Toleranzen, Passungen und Rauheiten folgen aus der Funktion, nie „sicherheitshalber“ eng. Ein Feature mit
  Funktion (Stiftbohrung, Lagersitz, Gleitpassung, Festsitz, Übergang, Dichtfläche RWDR, Anlage) trägt
  `funktion: <schlüssel>` aus `swki/wissen/funktionen.yaml`; die Tabelle liefert Passung, Hülle Ⓔ, Ra und Form/Lage.
  Nur wo sie nicht passt, einzelne Werte überschreiben (`passung` oder `toleranz: {oben, unten}`, `rauheit: {Ra}`,
  `form_lage: [{art, wert, bezug, mmr}]`, `huelle`). Ⓔ nur an Passmaßen (ISO 8015, Nutzer 16.11.2026).
  ```yaml
  verfahren: fraesen                      # fraesen | drehen | druck (additiv: keine Zeichnung)
  bezuege: {A: {feature: f1, flaeche: "-y"}, B: {feature: f1, flaeche: "-x"}}   # Anlageflächen
  toleranzen: {A_achse: {oben: 0.02, unten: -0.02}}   # Maße ohne eigenes Feature, je Parameter
  halbzeug: {art: flach, norm: "EN 10058", masse: "100 x 20"}
  behandlung: [{art: bruenieren}]         # Härte/Beschichtung: docs/zeichnungsableitung/haerteangabe.md
  features:
    - {id: f3, typ: normbohrung, art: stift, groesse: "8", flaeche: {feature: f1, flaeche: "+y"},
       positionen: [[20, 0], [-20, 0]], tiefe: 12, fase: 0.5, funktion: stiftbohrung,
       form_lage: [{art: position, wert: 0.02, bezug: [A, B]}]}
  ```
  `bearbeitung: schleifen | erodieren` an Features, die nicht im Grundverfahren entstehen (erodiert: Fräserregel 8 gilt
  nicht). Diese Felder sind Anforderungen: Die Prüfsumme schützt sie nach Wirkung (ohne Feature-IDs), umbenennen,
  zusammenfassen und Muster/`positionen` wechseln bleibt Bauweg. `validieren` meldet unbekannte Funktionen, Ⓔ ohne
  Passung, Bezugsbuchstaben ohne `bezuege`, `toleranzen` ohne Parameter als Befund.

- Zeichnungspflicht (Nutzer 29.11.2026): Abgeleitet werden nur gefräste, gedrehte, geschliffene oder erodierte Teile.
  `verfahren` immer setzen: `fraesen` oder `drehen` (Schleifen/Erodieren als `bearbeitung` am Feature), `druck` für
  3D-Druck – dann zeichnet swki nicht (`ZEICHNUNG_ENTFAELLT`), ebenso nie Kaufteile, Normteile und Profile. Ohne
  `verfahren` zeichnet swki mit Meldung `VERFAHREN_FEHLT`, bei Druckwerkstoff (ABS, PLA, PETG, ASA, PA12) gar nicht.
  Eine Teil-Spec, die nur ein Profil oder Kaufteil nachbildet, nicht zeichnen.
- Zeichnung (Zeichnungsableitung Z1.3): `swki zeichnen <spec>` zeichnet den letzten bestandenen Lauf (`--lauf N` für einen
  ungeprüften, mit Meldung) – Blatt, Ansichten nach Maßbedarf, Maße aus dem Maßplan (SLDDRW, PDF, PNG im Laufordner unter
  `zeichnung/`). Die Maße kommen aus der Spec: `bezug` an Lagen entscheidet, von wo bemaßt wird. `meldungen` lesen;
  Bohrungsangaben, Toleranzen, Rauheit, Form/Lage und Sammelangaben setzt es mit (Stufen 3–4). Fertigungszeichnungen nur auf der SolidWorks-Vollversion (Firmenrechner).
  Firmenformat (Z1.5, `zeichnung_formatsatz: krampe` in config/rechner.yaml): die Sammelangaben stehen in den Feldern
  des Schriftfelds; die Felder zeigen Eigenschaften des Teils, die `swki bauen` schreibt. Ältere Läufe melden
  `SCHRIFTFELD_EIGENSCHAFT_FEHLT` – neu bauen, nie das Teil von Hand ändern.
  Prüfen (Z1.4): `swki zeichnung pruefen <spec>` liest die Zeichnung zurück und prüft sie maschinell (`kopf`, `nicht_geprueft`
  lesen); danach ist der Agent `zeichnungspruefer` Pflicht (Prompt: `zeichnungspruefer_auftrag` aus `swki durchlauf --zeichnung`),
  Urteil unverändert nach `protokolle/<spec>.lauf-<n>.zeichnungspruefer.json` (Feld `sha256_slddrw` muss zur Zeichnung passen).
  `swki durchlauf <spec> --zeichnung` zeichnet und prüft den letzten bestandenen Lauf ohne Bauen; ist noch keiner bestanden,
  läuft der normale Durchlauf und `naechstes` nennt zuerst den Prüfer. Ohne Urteil meldet `swki bericht` `ZEICHNUNGSPRUEFER_FEHLT`, bei einem Urteil zu einer anderen Zeichnung
  `ZEICHNUNGSPRUEFER_VERALTET`, bei einem Prüfbericht zu einer anderen SLDDRW `ZEICHNUNG_PRUEFBERICHT_VERALTET` (jeweils "Zeichnung ungeprüft").
  Eine Runde endet, wenn Prüfbericht und Zeichnungsprüfer bestanden sind. Hinweise (Abschnitt „Hinweise zur Zeichnung (ändern oder
  hinnehmen)“ im Bericht) gehen gesammelt an den Nutzer; aus einem Hinweis wird erst nach seiner Entscheidung eine neue Regel oder
  ein Eintrag in `swki/wissen/zeichnung_ausnahmen.yaml`.
  Lesbarkeit: Z-LES-2 ist hart (Überdeckung, Kreuzung, Linie auf der Schnittlinie, vermeidbare Hilfslinie durch Körper/Schraffur;
  `bestanden` False). Nach Änderungen an der Platzierung zuerst `-m werkzeuge.zeichnung_nachlauf` (ohne SolidWorks, Exit 1 bei einem
  schlechteren Blatt), die Live-Suite der Zeichnung mit `-m werkzeuge.live_frisch … --grenze-mb 4000`.

### Modellierregeln (Feature-Baum wie vom Konstrukteur)
Änderbarkeit zuerst, dann der Baum, wie ihn ein Konstrukteur anlegt; Standard des Nutzers (01.11.2026) in Regel 3, 6, 8:
1. Drehteile als eine Rotation eines Halbschnitts.
2. Gleiche Bohrungen auf derselben Fläche in **einen** Knoten (mehrere `positionen`); `normbohrung` statt Bohrung +
   Senkung, sobald eine Schraube, ein Gewinde oder ein Stift gemeint ist.
3. Symmetrische Formen (Tasche, Aufsatz, Steg) einmal bauen und `spiegeln`, gleiche Formen in Reihe `muster_linear`.
   Bohrbilder: ≥ 3 Löcher auf einer Linie mit gleicher Teilung (Reihe, auch Raster) als eine Position plus
   `muster_linear`; alle anderen Bilder aus 2–4 Löchern (Paar, Eckbild) und Lochkreise bleiben `positionen` eines
   Knotens mit `bezug: mitte`. Abstand und Winkel als Parameter, wenn sie Anforderung sind.
4. Eckradien als Knoten `verrundung` (`{feature, auswahl: senkrechte_kanten}`) statt Skizzen-`radius`. Den Skizzen-Radius
   nur, wo die Kontur den Bogen trägt (Langloch, Kontur mit Bögen, Formschräge, gedruckte Teile).
5. Tiefen, die sich auf eine andere Fläche beziehen (Restwandstärke, bis zum Boden), mit `versatz_von_flaeche` /
   `bis_flaeche`, nicht als gerechnete Zahl.
6. Eckradien gleichen Maßes in einem Knoten direkt hinter dem letzten Element, das ihn trägt. Gehört die Verrundung zu
   einer gemusterten oder gespiegelten Form, steht sie als eigener Knoten direkt hinter der Form und mit in `features`
   des Musters. Kantenverrundungen, die keine Eckradien sind, am Ende des Baums. Fasen an Bohrungseintritten über das
   Feld `fase` der Bohrung (der Compiler legt das Feature `<id>_fase` an, Muster nehmen es mit): Stift-, Pass- und
   Durchgangsbohrungen `fase: 0.5`, Gewinde `fase: nenn` (Ansenkung auf Nenn-Ø), nie an `senkschraube`. Außenkanten,
   Anlage- und Passkanten ohne Fase.
7. Schräge Wände als `formschraege` an der Extrusion, die das Element erzeugt – nicht als eigenes Feature, nicht als
   Rotation eines Trapezes und nicht als Schnitt mit schräger Skizze.
8. Innenecken gefräster Teile mit R ≥ T/5 (T = Frästiefe an der Ecke, bei Durchbrüchen die Dicke): ein Schaftfräser
   Ø D schafft im Betrieb 2,5·D Tiefe (Ø 2 bis 5 mm). Größer ist besser; kleiner nur mit Grund (Kommentar in der Spec).

## 3. Validieren und Rückfragen
- `swki validieren <spec>` bis `"gueltig": true` (ohne SolidWorks, schnell).
- `hinweise` aus `validieren` vor der Freigabe abarbeiten (sie blockieren nie):
  - `art: feste_zahl` – feste Zahl in einem maßtragenden Feld: meist als Parameter führen, sonst dem Nutzer bei der
    Freigabe ausdrücklich nennen.
  - `art: bezug` – Lagekoordinate ≠ 0 auf einer Skizzenfläche ohne `bezug` auf dieser Achse: `mitte` oder `rand` setzen,
    sonst wird zum Ursprung bemaßt. Nicht für Konturen, Mittellinien und Skizzen auf Standard- oder Versatzebenen.
  - `art: zusammenfassen` – Knoten (`knoten`) lassen sich nach den Modellierregeln zusammenfassen oder als Muster bzw.
    Spiegelung bauen (Regel 3): umbauen oder dem Nutzer begründen, warum nicht.
  - `art: fertigung` – Innenecke unter R ≥ T/5 (Regel 8) oder Bohrungseintritt ohne `fase` (Regel 6): umbauen oder in
    der Freigabe-Vorlage begründen (gedrucktes Teil, Ersatzkörper eines Kaufteils, Funktion verlangt scharfe Ecke).
- **Ansage = Entscheidung:** Was der Nutzer als Änderung nennt, umsetzen (durchrechnen ja; zurückfragen nur, wenn die
  Rechnung widerspricht). Kleine Entscheidungen (Halbzeug, Schraubengröße, Lage) selbst treffen. Echte Gabelungen und
  Unklarheiten in der Eingabe (fehlende Maße, Toleranzen, Material) gesammelt in **einer** Nachricht erfragen, nicht raten.
- **Konstruktionsreview** vor der Freigabe-Vorlage: Subagent `konstruktionsreview` mit `model: sonnet` und
  `effort: medium` (Aufrufparameter) und den Pfaden der neuen oder geänderten Specs, der Eingabe und den Datenblättern
  beteiligter Kaufteile. Eindeutige Befunde selbst umsetzen, Befunde mit echter Wahl in die gesammelte Rückfrage.
  Kein Review, wenn nichts gefertigt oder neu geformt wird: Ersatzkörper eines Kaufteils (Hüllgeometrie für die
  Baugruppe) und Änderungen, die an bestehenden Specs nur Parameterwerte, Schraubenlängen oder Normteilgrößen ändern.

## 4. Freigabe (einziger menschlicher Eingriff)
- Dem Nutzer die Anforderungen zeigen: Parameter, Material, Eigenschaften, Prüfwerte, Feature-Liste in Worten; dazu
  „Selbst entschieden“ (eigene Entscheidungen und umgesetzte Review-Befunde, je eine Zeile mit Grund).
  Bezüge stehen in der Feature-Liste in Worten („2 × M6, 10 mm vom linken Rand, symmetrisch zur Mitte, Abstand 40“).
  Der Bezug ist Bauweg: die Prüfsumme schützt ihn nicht, die KI darf ihn beim Nachbessern ändern.
- Funktionsangaben in Worten zeigen („2 × Stiftbohrung Ø 8 H7 Ⓔ“; Lagersitz „Ø 32 k6 Ⓔ, Ra 0,8“). Hinweise `art: funktion` (Wert aus
  `funktionen.yaml` mit Beleg C, unbestätigt) dem Nutzer ausdrücklich vorlegen; bestätigt er, in der Tabelle
  `bestaetigt: true` setzen (mit Datum in `quelle`).
- Erst nach ausdrücklichem OK freigeben – am schnellsten zusammen mit Bau und Prüfung:
  `swki durchlauf <spec> --freigeben` (validieren → freigeben → bauen → prüfen → status in **einem** Aufruf; legt
  `<name>.freigegeben.yaml` ab, diese Kopie nie ändern). Einzeln geht weiter `swki freigeben <spec>`.
- Hat der Nutzer die Freigabe schon im Auftrag erteilt, nach dem Schreiben der Spec direkt `swki durchlauf <spec>
  --freigeben` aufrufen – er validiert selbst und endet bei einem Fehler mit `schritt: validieren`.

## 5. Bauen, prüfen, Prüfer
- Nach der Freigabe: `swki durchlauf <spec>` (ohne `--freigeben`) baut den nächsten Lauf und prüft ihn. Ausgabe
  kompakt: `schritt` (wo er endete), `lauf`, `pruefung.fehlgeschlagen`, `pruefung.steckbrief`, `empfehlung`.
  Einzelbefehle (`swki bauen`, `swki pruefen <spec> --lauf n`) bleiben für Sonderfälle.
- Endet der Durchlauf mit `schritt: bauen` (Bauabbruch): Fehlercode und Knoten lesen, Bauweg nachbessern (Schritt 6).
- Meldet `swki bauen` **`MANUELL_GEAENDERT`**, hat jemand die Dateien des letzten Laufs geändert (dritter Weg, wenn die geänderte Datei selbst der Stand ist: `swki bestand aufnehmen` in einen neuen Auftrag, Skill `aendern`): `swki aenderungen <spec>` liest die Maße des Bauprotokolls und liefert je Datei `masse` (Differenzen soll/ist/delta) und `vorschlaege`; dem Nutzer zeigen und fragen (übernehmen → Spec ändern, validieren, Nutzer-OK, `swki freigeben`, dann `swki bauen --uebernommen`; verwerfen → nur auf ausdrückliche Anweisung `swki bauen --verwerfen`). Nie still neu bauen.
  - `vorschlaege` sind `{parameter, neu}` (Betrag des Maßes, Vorzeichen des freigegebenen Parameters; `konflikt: […]` bei
    verschiedenen Werten: Nutzer fragen) und für Lagemaße `{pfad, bezug, delta, vorzeichen, koordinate_delta}`. `delta`
    ist die Änderung des Maßes (ein Betrag, ohne Richtung), `koordinate_delta` die Änderung der Spec-Koordinate am `pfad`:
    bei `art: lage` `vorzeichen × delta` (Randmaß 10 → 12 bei `-rand`: +2, bei `+rand`: −2), bei `art: paarabstand`
    (Abstand eines `mitte`-Paars = 2 × Koordinate des festlegenden Punkts) `vorzeichen × delta / 2` (Abstand 40 → 44:
    ±2, der Partner wandert spiegelbildlich mit). Bei Lagemaßen leitet die KI die Spec-Änderung aus `koordinate_delta`
    selbst ab (meist den Abstandsparameter, z. B. `RA = 12` bei `"=-L/2+RA"`, bzw. `ZG = 22` beim Paar `±ZG`; steht eine
    feste Zahl, die Koordinate als Ausdruck des Bezugs umschreiben) und legt sie dem Nutzer vor.
  - Ein Lagemaß, das beim Ändern des Bezugs mitgewandert ist (Bohrung 10 mm vom Rand, Platte gekürzt), erscheint nicht als
    Differenz; stimmt die Spec nicht, meldet erst `swki pruefen` die Abweichung.
- Meldet `swki pruefen` **`GLEICHUNGEN_VORHANDEN`** (Modell mit Gleichungen oder globalen Variablen, obwohl
  `gleichungen: false`; z. B. ein alter Lauf), `swki bauen` neu ausführen – die Freigabe bleibt gültig.
- **Lage-Selbstcheck vor dem Prüfer:** `pruefung.steckbrief` (auch `steckbrief.txt` im Laufordner) nennt Hüllquader,
  Schwerpunkt und jeden achsparallelen Zylinder mit Achse, Mitte, Ø und Ausdehnung. Zeile für Zeile gegen die
  Maßliste prüfen, bevor der Prüfer startet: je Lagemaß Mitte und Ø des Zylinders aus dem Steckbrief zur Bezugskante
  nachrechnen; liegen Stecker, Zapfen und Bohrungen auf der richtigen Seite (Vorzeichen!)? Bei Widerspruch erst
  nachbessern.
- Der Prüfbericht vergleicht Normbohrungen (Art, Größe, Norm, Positionen, durch/Tiefe) mit der freigegebenen Kopie
  (Prüfung `normbohrungen`) und nennt unter `baum` Knoten- und Featurezahl.
- Prüfer-Agent (`subagent_type: pruefer`, `model: sonnet`) mit `pruefer_auftrag` aus der Ausgabe von `swki durchlauf`
  als Prompt starten (unverändert übernehmen). Ohne durchlauf: Prompt mit den Pfaden: Eingabeordner, freigegebene Spezifikation
  (`<name>.freigegeben.yaml`), Prüfbericht, Screenshot-Ordner des Laufs, `steckbrief.txt`. Keine Protokolle, keine
  Skripte übergeben.
- Sein JSON-Urteil unverändert nach `auftraege/<auftrag>/protokolle/<spec>.lauf-<n>.pruefer.json` schreiben – nur das
  JSON-Objekt (Code-Fences und Text drumherum weglassen, am Inhalt nichts ändern).
  Beispiel für `auftraege/A-1/platte.yaml` (Dateistamm `platte` = Name der Spezifikationsdatei ohne `.yaml`), Lauf 2:
  Freigabe-Kopie `auftraege/A-1/platte.freigegeben.yaml`, Prüfbericht
  `auftraege/A-1/protokolle/platte.lauf-2.pruefbericht.json`, Urteil
  `auftraege/A-1/protokolle/platte.lauf-2.pruefer.json`.
- Danach in **einem** Shell-Aufruf: Urteil schreiben (Heredoc nach `protokolle/<spec>.lauf-<n>.pruefer.json`),
  `swki status <spec>` und bei `bestanden` `swki bericht <spec>` (mit `&&` verkettet).

## 6. Schleife
- `swki status <spec>` (optional `--max N`, wenn der Nutzer eine Zahl genannt hat) → `empfehlung`:
  - `nachbessern`: nur den Bauweg ändern (Anker, Reihenfolge, Handler-Optionen, Skripte). Anforderungen (Parameter,
    Material, Eigenschaften, Prüfwerte) sind tabu – `swki bauen` verweigert sonst (FREIGABE_VERALTET). Hält Claude eine
    Anforderung für falsch: Nutzer fragen. Dann `swki durchlauf <spec>` (Schritt 5).
  - Bauabbruch (`swki bauen` meldet `status: fehler`): nicht `swki pruefen` (verweigert mit LAUF_ABGEBROCHEN), sondern
    direkt den Bauweg nachbessern und neu bauen. Ein Abbruch verbraucht einen Lauf, wird aber nicht als Mängelzahl
    verglichen; „kein Fortschritt“ vergleicht nur durchgebaute und geprüfte Läufe. Vorgabe: 1 + 3 = 4 Läufe;
    Spezifikation (`max_nachbesserungen`) oder Anweisung im Chat (`--max`)
    können abweichen (`swki status` nennt `max_laeufe`).
  - `stopp_max` / `stopp_kein_fortschritt`: anhalten, Nutzer mit Bericht informieren.
  - `bestanden`: weiter mit 7.
- Wiederholt sich ein Compiler-Problem, Skill `compiler-erweitern` anwenden.

## 7. Bericht
- `swki bericht <spec>` → `auftraege/<auftrag>/bericht.md`; dem Nutzer Status, offene Punkte und Screenshots zeigen.
