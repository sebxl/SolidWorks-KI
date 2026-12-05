"""Werkzeuge für Diagnose und Live-Läufe (kein Produktionscode, nicht Teil des Pakets swki).

Aufruf immer aus dem Repo-Wurzelordner: .venv\\Scripts\\python.exe -m werkzeuge.<name> --help

- sw_neustart          SolidWorks beenden und frisch starten (nur ohne offene Dokumente), Einstellungen melden
- live_frisch          Live-Tests einzeln, vor jedem Test (oder ab einer Speichergrenze) frisches SolidWorks
- bau_wiederholen      Zyklen „Neustart + N × swki bauen“ bis zum ersten Fehlbau (sporadische Fehler)
- cpu_last             CPU-Last erzeugen (zu bau_wiederholen)
- inspiziere           gespeichertes Teil öffnen: Gleichungen, Feature-Baum, Skizzen (Punkte, Beziehungen, Maße),
                       Zylinderflächen, Bohrungsassistent, What's Wrong
- stl_huellquader      Hüllquader aller STL eines Ordners (ohne SolidWorks/Blender)
- pdf_seiten           Datenblatt-PDF: Seitentext, Seiten oder Ausschnitte als PNG (ohne SolidWorks; Gruppe pdf)
- kaufteil_vollanalyse STEP importieren (nichts speichern), je Körper Hüllquader und Flächenübersicht
- kaufteil_vorpruefung Aufnahmeprüfung eines noch nicht freigegebenen Kaufteil-Eintrags, Ablage im Arbeitsordner
- bestand_muster       Musterdateien der Bestandsdateien für das SolidWorks-Jahr dieses Rechners im Arbeitsordner erzeugen
- bestand_gross        große Baugruppe erzeugen (40 Dateien, 200 Komponenten, 2000 Flächen) und Bestandsdateien daran messen
- stdin_sperre         PreToolUse-Hook (.claude/settings.json): lehnt Bash-Befehle ab, die auf stdin warten
                       (`python -`, Python-Heredoc, `python`/`cat` ohne Eingabe)
- schnellbau_abgleich  Referenz-Suite durch SolidWorks und den Schnellbau (Volumen, Hüllquader, STL je Eigenteil);
                       schreibt tests/schnellbau/sw_referenz.json (SolidWorks frei, frischer Start je Referenz)
- stil_zaehlung        Feature-Typen und validieren-Hinweise je Art über alle Teil-Specs von Ordnern (ohne SolidWorks)
- zeichnung_nachlauf   Regressionsblätter der Zeichnung: aufgezeichnete Platzierung (platzierung.json) ohne SolidWorks
                       nachrechnen, abweichende Aufrufe und Score gegen tests/zeichnung/daten/blaetter/baseline.json
                       (--blatt, --baseline-erneuern; Exit 1 bei schlechterem Score oder nicht nachrechenbar)
"""
