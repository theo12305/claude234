"""German text of the readme. Blocks as explained in build.py; the English text has the same blocks in the same order."""
from __future__ import annotations

WORDS = {
    "title": ["Was die App rechnet, warum es so ist", "und woher es kommt"], "date": "Stand 23. Dezember 2026   ·   https://teotec.streamlit.app", "meta": "Baugrund & Co.: Physik und Quellen",
    "foot": "Baugrund & Co.  ·  Physik und Quellen  ·  Stand 23.12.2026", "toc": "Inhalt", "example": "Beispiel aus der App", "care": "Darauf achten", "src": "Quellen",
    "intro": ["Dieses Dokument erklärt jede Funktion der App: welche Vorstellung vom Boden dahintersteckt, wie daraus eine Formel wird, was das Ergebnis bedeutet und wo das Verfahren endet. "
              "Es setzt geologisches Wissen voraus, aber keine Erfahrung mit Nachweisen.",
              "**So sind die Kapitel aufgebaut.** Zuerst kommt der Vorgang im Boden, dann die Formel, dann ein Beispiel mit Zahlen. Die Beispiele stammen aus dem Beispielprojekt der App. "
              "Wer dort „Beispielprojekt öffnen“ antippt, findet dieselben Zahlen wieder.",
              "**Wer wenig Zeit hat,** liest Kapitel 1. Die fünf Grundgedanken dort tragen alles Weitere. Danach reicht jeweils das Kapitel zu dem Modul, das gerade gebraucht wird.",
              "**Ehrlich zu den Quellen:** Die Texte der DIN-Normen, der DWA-A 138-1 und der EA-Pfähle lagen nicht vor, sie sind kostenpflichtig. Wo die App „nach DIN …“ rechnet, stammen die Formeln aus Fachliteratur und "
              "veröffentlichten Berechnungen. Kapitel 9 zeigt, womit jedes Modul verglichen wurde, Kapitel 10 die offenen Punkte."],
}


def blocks(v) -> list:
    from benchtable import limits, rows
    return [
        # ------------------------------------------------------------------ 1
        ("h1", "1  Fünf Grundgedanken"),
        ("h2", "1.1  Wirksame Spannung: Was die Körner wirklich spüren"),
        ("p", "In jeder Tiefe trägt der Boden das Gewicht der Schichten darüber. Unter dem Grundwasser übernimmt das Porenwasser einen Teil davon, denn es drückt nach allen Seiten, auch nach oben. "
              "Nur der Rest wird von Korn zu Korn weitergegeben. Dieser Rest heißt **wirksame Spannung**. Von ihr hängen Festigkeit und Setzung ab, nicht vom Gesamtgewicht."),
        ("f", "σ' = σ − u          u = γ_{w} · h_{w}", "σ totale Spannung aus dem Gewicht aller Schichten · u Porenwasserdruck · γ_{w} = 10 kN/m³ Wichte des Wassers · h_{w} Höhe der Wassersäule. Einheit kN/m², das ist etwa 1/100 kg/cm²."),
        ("fig", "stress", "Spannungen in Sand mit Grundwasser in 3 m Tiefe. In 8 m Tiefe lasten 154 kN/m², davon trägt das Wasser 50. Die Körner spüren 104 kN/m².", 150),
        ("p", "Praktisch rechnet die App über Wasser mit der Wichte γ (Sand etwa 17 bis 19 kN/m³) und darunter mit der **Wichte unter Auftrieb** γ' (etwa 9 bis 11 kN/m³). Fällt der Grundwasserspiegel, "
              "steigt σ' im ganzen Boden darunter. Deshalb setzt sich das Gelände bei einer Wasserhaltung, obwohl keine Last dazukommt."),
        ("h2", "1.2  Scherfestigkeit: Reibung, Kohäsion und die Frage nach der Zeit"),
        ("p", "Boden bricht fast nie, weil Körner zerdrückt werden, sondern weil ein Körper auf einer Fläche abgleitet. Der Widerstand auf dieser Fläche hat zwei Teile: **Reibung**, die mit der wirksamen "
              "Spannung wächst, und **Kohäsion**, die auch ohne Auflast da ist."),
        ("f", "τ_{f} = c' + σ' · tan φ'", "τ_{f} größte aufnehmbare Schubspannung · φ' Reibungswinkel · c' Kohäsion (Bruchbedingung nach Mohr und Coulomb)"),
        ("fig", "mohr", "Bruchgerade nach Mohr-Coulomb. Die rote Linie zeigt dagegen einen wassergesättigten Ton bei schneller Belastung.", 145),
        ("p", "In **Ton** kommt die Zeit dazu. Wird er schnell belastet, kann das Wasser nicht heraus. Die zusätzliche Last trägt zuerst das Porenwasser, σ' bleibt gleich und damit auch die Festigkeit. Sie heißt dann "
              "**undränierte Scherfestigkeit c_{u}** und hängt nur vom Zustand des Tons ab. Mit den Monaten und Jahren fließt das Wasser ab, σ' steigt, und die Werte φ' und c' gelten."),
        ("p", "Darum rechnet die App in bindigen Schichten beide Zustände: den **Anfangszustand** (c_{u}, kurz nach dem Bau) und den **Endzustand** (φ', c'). Der ungünstigere zählt. Sand und Kies entwässern sofort, "
              "dort gibt es nur φ' und c'."),
        ("h2", "1.3  Steifigkeit: Warum sich Boden setzt"),
        ("p", "Unter Last rücken die Körner enger zusammen, das Porenvolumen wird kleiner. Weil der Boden seitlich nicht ausweichen kann, wird die Steifigkeit mit dem **Steifemodul E_{s}** beschrieben. Er sagt, "
              "wie viel Spannung nötig ist, um eine Schicht um einen bestimmten Anteil zusammenzudrücken."),
        ("f", "s = Δσ · h / E_{s}", "s Zusammendrückung der Schicht · Δσ zusätzliche Spannung · h Schichtdicke. Beispiel: 50 kN/m² auf 2 m Ton mit E_{s} = 5 MN/m² ergeben 50 · 2 / 5000 = 0,02 m = 2 cm."),
        ("p", "E_{s} ist keine feste Zahl. Boden wird mit wachsender Spannung steifer. Die App kann das mit dem Potenzansatz der EAU berücksichtigen: E_{s} = v_{e} · 100 · (σ / 100)^{we}, alles in kN/m². "
              "Größenordnungen: Torf unter 1, weicher Ton 1 bis 3, steifer Ton 5 bis 10, Sand 20 bis 80, dichter Kies über 100 MN/m²."),
        ("h2", "1.4  Durchlässigkeit: das Gesetz von Darcy"),
        ("f", "v = k_{f} · i          i = Δh / L", "v Filtergeschwindigkeit (Wassermenge je Fläche und Zeit) · k_{f} Durchlässigkeitsbeiwert in m/s · i hydraulisches Gefälle, also Höhenverlust Δh auf dem Fließweg L"),
        ("p", "k_{f} überspannt etwa zehn Zehnerpotenzen, von 10^{-2} m/s in Kies bis unter 10^{-10} m/s in Ton. Kein anderer Kennwert ist so unsicher. Wenn in einer Berechnung k_{f} steht, ist das Ergebnis eine "
              "Größenordnung, keine genaue Zahl. Strömendes Wasser zieht außerdem an den Körnern. Diese **Strömungskraft** i · γ_{w} je Kubikmeter ist der Grund für den hydraulischen Grundbruch (Kapitel 6.4)."),
        ("h2", "1.5  Sicherheit: Was der Ausnutzungsgrad μ bedeutet"),
        ("p", "Der Eurocode 7 legt die Sicherheit auf beide Seiten. Lasten werden mit einem Teilsicherheitsbeiwert vergrößert, Widerstände durch einen geteilt. Dann wird verglichen."),
        ("fig", "safety", "Der Nachweis ist erfüllt, wenn die vergrößerte Last kleiner bleibt als der verkleinerte Widerstand.", 150),
        ("f", "μ = E_{d} / R_{d} ≤ 1", "μ = 0,70 heißt: 70 % des zulässigen Widerstands sind verbraucht. μ = 1,10 heißt: 10 % zu viel. Es heißt nicht, dass das Bauwerk sofort versagt."),
        ("p", "Ausgangspunkt sind **charakteristische Werte** (Index k). Das ist ein vorsichtiger Mittelwert für den Bereich, der beim Bruch mitwirkt, nicht der kleinste Laborwert. Die Beiwerte hängen von der "
              "**Bemessungssituation** ab: BS-P ständig (fertiges Bauwerk), BS-T vorübergehend (Baugrube), BS-A außergewöhnlich (Unfall, Extremhochwasser)."),
        ("table", v.factors(["Beiwert", "BS-P", "BS-T", "BS-A", "wofür"],
                            ["ständige Last γ_{G}", "veränderliche Last γ_{Q}", "Grundbruch, Erdwiderstand γ_{R,v}", "Gleiten γ_{R,h}", "Bohrpfahl γ_{t}", "Boden bei Böschungen γ_{φ}, γ_{c}", "Auftrieb, drückend", "Auftrieb, haltend",
                             "Strömungskraft, ungünstiger Boden γ_{H}"],
                            ["Fundament, Wand, Pfahl", "Fundament, Wand, Pfahl", "Widerstand des Bodens", "Widerstand in der Sohle", "Mantel und Fuß", "tan φ' und c' werden geteilt", "Wasserdruck von unten", "Eigengewicht",
                             "hydraulischer Grundbruch"]), (50, 14, 14, 14, 44)),
        ("src", "Grundlagen: allgemeines Lehrbuchwissen der Bodenmechanik (Terzaghi, Mohr-Coulomb, Darcy). Teilsicherheitsbeiwerte: DIN 1054:2010-12, Tabellen A 2.1 bis A 2.3, abgelesen aus veröffentlichten Auszügen [1]. "
                "Spätere Änderungen der Norm sind nicht abgeglichen."),
        # ------------------------------------------------------------------ 2
        ("h1", "2  Von der Bohrung zum Baugrundmodell"),
        ("h2", "2.1  Bohrprofile nach dem Vorbild der DIN 4023"),
        ("p", "Die App liest Schichten als Kurzzeichen („fS,u'“), als Text („Feinsand, schwach schluffig“, deutsch oder englisch) oder in der neuen Schreibweise der DIN EN ISO 14688-1 („siFSa“). Teile, die sie nicht versteht, meldet sie, "
              "statt sie wegzulassen. Der Hauptanteil bestimmt Farbe und Signatur, die Nebenanteile stehen dahinter: Apostroph für schwach (unter 15 %), kein Zeichen für 15 bis 30 %, Stern für stark (über 30 %)."),
        ("fig", "profile", "Profil BK1 des Beispielprojekts mit Höhen, Kurzzeichen, Bodengruppe, Proben und Grundwasser.", 120, 140),
        ("care", "Farben und Signaturen folgen der bekannten Farbordnung, sind aber eigene Zeichnungen. Die Ausgabe DIN 4023:2023-02 lag nicht vor. Vor einer amtlichen Verwendung bitte vergleichen."),
        ("src", "Kurzzeichen, Farbnamen und Regeln: Möller, Geotechnik – Bodenmechanik, Kapitel 1 [2]. Bodengruppen: DIN 18196 nach derselben Fachliteratur."),
        ("h2", "2.2  Schichten verschiedener Bohrungen einander zuordnen"),
        ("p", "Geologisch ist das die Korrelation von Bohrungen. Die App schlägt sie vor: Sie vergleicht je zwei Bohrungen von oben nach unten und sucht die Zuordnung, bei der Bodenart, Bodengruppe und Zustand am besten passen, "
              "**ohne die Reihenfolge zu vertauschen**. Weiche und organische Schichten werden nie mit tragfähigen zusammengelegt. Das Rechenverfahren (Needleman-Wunsch) stammt aus der Biologie, wo damit Gensequenzen "
              "verglichen werden. Das Problem ist dasselbe: zwei Folgen mit Lücken möglichst gut übereinanderlegen."),
        ("p", "Der Vorschlag kennt keine Genese. Ob zwei Tone wirklich dieselbe Ablagerung sind, entscheidet der Mensch. Jede Zuordnung lässt sich ändern."),
        ("h2", "2.3  Schnitt und 3D-Modell"),
        ("p", "Zwischen den Bohrungen liegt nur Annahme. Die App verbindet die Bohrpunkte zu einem Dreiecksnetz (Delaunay) und interpoliert jede Schichtunterkante darin **linear**, also wie ein gespanntes Tuch. "
              "Das hat zwei Vorteile: An jeder Bohrung stimmt das Modell genau, und Schichten können sich nie durchdringen. Außerhalb der äußeren Bohrungen macht das Modell keine Aussage."),
        ("fig", "section", "Schnitt A–A' durch das Beispielprojekt.", 150, 120),
        ("p", "Hat eine Bohrung eine Unterkante nicht erreicht, schätzt die App sie aus den Nachbarbohrungen, gewichtet mit dem Abstand, und kennzeichnet das. Eine Schicht, die in einer Bohrung fehlt, keilt bis dorthin aus."),
        ("care", "Störungen, Rinnen, Linsen und Falten kennt das Modell nicht. Ein guter Test steht unter dem 3D-Modell: Die App lässt jede innere Bohrung einmal weg und zeigt, wie weit das Modell sie verfehlt hätte. "
                 "Große Abweichungen heißen: Hier fehlt eine Bohrung oder eine geologische Idee."),
        ("p", "**IFC-Export:** Das Modell lässt sich als IFC4-Datei in BIM-Programme übernehmen, jede Schicht als geschlossener Körper mit ihren Kennwerten, jede Bohrung als Zylinder. Die Datei wurde mit dem freien Prüfprogramm "
              "ifcopenshell ohne Fehler geprüft, und die Volumen stimmen mit der App überein."),
        ("src", "Dreiecksnetz und lineare Interpolation: Standardverfahren der Geometrie, eigene Umsetzung. Geprüft an 60 zufälligen Baugrundmodellen auf Schnittfreiheit und exakte Treffer an den Bohrungen."),
        ("h2", "2.4  Typische Kennwerte für jede Bodenart"),
        ("p", "Für jede Bodengruppe schlägt die App Kennwerte aus der Tabelle E 9-1 der EAU 2004 vor (Empfehlungen des Arbeitsausschusses „Ufereinfassungen“). Das sind Erfahrungswerte für Vorentwürfe. "
              "Aus jeder Spanne nimmt die App das **vorsichtige Ende**. Ist die Lagerungsdichte oder Konsistenz nicht nachgewiesen, gelten nach der Regel der Tabelle nur die Werte für locker oder weich."),
        ("table", v.typical(["Boden", "Zustand", "γ / γ' [kN/m³]", "φ' [°]", "c' [kN/m²]", "c_{u} [kN/m²]", "E_{s} bei 100 kN/m² [MN/m²]", "k_{f} [m/s]"]), (17, 24, 22, 17, 17, 20, 28, 34)),
        ("care", "Tabellenwerte sind ein Startpunkt, kein Ergebnis. Die App warnt bei jeder Berechnung, solange Kennwerte nicht bestätigt sind. Bestätigen heißt: durch Versuche, Sondierungen oder örtliche Erfahrung belegt. "
                 "Für Torf und Mudde gibt es absichtlich keine Festigkeitswerte, dort hilft nur das Labor."),
        ("src", "EAU 2004, Empfehlung E 9, Tabelle E 9-1, Leseprobe des Verlags Ernst & Sohn [3]. Neuere Ausgaben der EAU gibt es, sie sind nicht abgeglichen."),
        # ------------------------------------------------------------------ 3
        ("h1", "3  Laborversuche"),
        ("p", "Alle Versuche zeigen jeden Rechenschritt und lassen sich als PDF ausgeben. Wo es sinnvoll ist, übernimmt ein Knopf das Ergebnis in die Schicht, aus der die Probe stammt. Ein Versuchsergebnis ist noch kein "
              "charakteristischer Wert: Eine Probe von wenigen Zentimetern steht für eine ganze Schicht."),
        ("h2", "3.1  Körnung und Zustandsgrenzen"),
        ("p", "Die Körnungslinie zeigt, wie viel Prozent der Masse feiner sind als ein bestimmter Durchmesser. Daraus liest die App d_{10}, d_{30} und d_{60} ab, also die Korngrößen bei 10, 30 und 60 % Durchgang."),
        ("f", "C_{U} = d_{60} / d_{10}          C_{C} = d_{30}² / (d_{10} · d_{60})", "C_{U} Ungleichförmigkeitszahl: klein bei gut sortiertem Dünensand, groß bei Moräne · C_{C} Krümmungszahl: zeigt fehlende Korngrößen"),
        ("fig", "grading", "Zwei Körnungslinien des Beispielprojekts. Steil heißt gut sortiert (enggestuft), flach heißt gemischtkörnig.", 135),
        ("p", "Bei Ton und Schluff zählt nicht die Korngröße, sondern das Verhalten mit Wasser. Die **Fließgrenze** w_{L} und die **Ausrollgrenze** w_{P} begrenzen den Bereich, in dem der Boden knetbar ist. Ihre Differenz ist die "
              "Plastizitätszahl I_{P}. Im Plastizitätsdiagramm trennt die A-Linie Ton von Schluff:"),
        ("f", "I_{P} = w_{L} − w_{P}          A-Linie: I_{P} = 0,73 · (w_{L} − 20)          I_{C} = (w_{L} − w) / I_{P}", "I_{C} Konsistenzzahl: unter 0,5 breiig, bis 0,75 weich, bis 1,0 steif, darüber halbfest"),
        ("p", "Aus Feinkornanteil, Körnung und Zustandsgrenzen folgt die **Bodengruppe** nach DIN 18196, etwa SE, SU* oder TL. Die Grenzen: unter 5 % Feinkorn grobkörnig, 5 bis 40 % gemischtkörnig, über 40 % feinkörnig."),
        ("p", "**Durchlässigkeit aus der Körnung** nach Hazen: k_{f} = 0,0116 · d_{10}² mit d_{10} in mm. Dahinter steht, dass die feinsten Körner die Porenengstellen bestimmen. Die App rechnet das nur für enggestuften Boden "
              "(C_{U} unter 5, d_{10} zwischen 0,1 und 3 mm). Außerhalb davon gibt sie keinen Wert an."),
        ("p", "**Lagerungsdichte aus Rammsondierungen:** Aus der Schlagzahl N_{10} folgt die bezogene Lagerungsdichte I_{D} = a + b · lg N_{10}. Die Beiwerte a und b hängen vom Gerät und davon ab, ob unter Wasser gerammt wird. "
              "Gilt für 3 bis 50 Schläge."),
        ("src", "Einteilung: DIN 18196 und DIN EN ISO 14688-2 nach Fachliteratur [2]. Hazen: Standardformel. Rammsondierung: Beziehungen aus DIN EN 1997-2, Anhang G, nach Fachliteratur."),
        ("h2", "3.2  Rahmenscherversuch"),
        ("p", "Eine Probe wird mit einer Normalspannung belastet und dann seitlich abgeschert. Gemessen wird die größte Schubspannung. Nach drei Versuchen mit verschiedenen Normalspannungen liegt eine Gerade durch die Punkte: "
              "Ihre Steigung ist tan φ', ihr Achsenabschnitt c'. Die App legt sie mit der Methode der kleinsten Fehlerquadrate."),
        ("fig", "shear", "Scherversuch an Probe SP1 (steifer Ton). Obere Gerade: Bruch. Untere Gerade: Restscherfestigkeit nach langem Weg.", 125),
        ("example", f"Drei Versuche bei 50, 100 und 200 kN/m² ergeben **{v.trial('shear')}**. Nach langem Scherweg bleiben {v.value('shear', 3)}. Der Restwert zählt dort, wo schon eine Gleitfläche vorhanden ist, zum Beispiel in alten Rutschungen."),
        ("p", "Hätte die Gerade eine negative Kohäsion, legt die App sie durch den Nullpunkt und sagt das dazu."),
        ("h2", "3.3  Triaxialversuch"),
        ("p", "Eine zylindrische Probe steht in einer Druckzelle. Der Zelldruck σ_{3} wirkt ringsum, von oben wird bis zum Bruch weiter belastet (σ_{1}). Im Bruchzustand lässt sich jeder Versuch als **Mohrscher Kreis** zeichnen, und die "
              "Bruchgerade berührt alle Kreise. Bei Versuchen ohne Entwässerung mit Porendruckmessung (CU) zieht die App den Porenwasserdruck ab, also σ' = σ − u."),
        ("f", "s' = (σ_{1}' + σ_{3}') / 2     t = (σ_{1}' − σ_{3}') / 2     sin φ' = Δt / Δs'     c' = t(0) / cos φ'", "Statt Kreise von Hand zu berühren, legt die App eine Ausgleichsgerade durch die Kreisscheitel (s', t)."),
        ("p", "Der schnelle **UU-Versuch** ohne jede Entwässerung liefert c_{u} als halben Spannungsunterschied, c_{u} = (σ_{1} − σ_{3}) / 2. Bei gesättigtem Ton sind alle Kreise gleich groß. Wächst die Festigkeit mit dem Zelldruck, "
              "war die Probe wohl nicht gesättigt, und die App warnt."),
        ("h2", "3.4  Kompressionsversuch (Ödometer)"),
        ("p", "Eine flache Probe in einem starren Ring wird in Stufen belastet und kann nur in der Höhe nachgeben. Das bildet eine Schicht unter einer weiten Last nach. Aus jeder Stufe folgt ein Steifemodul, bezogen auf die Anfangshöhe h_{0}:"),
        ("f", "E_{s} = Δσ · h_{0} / Δs", "Δs zusätzliche Setzung der Stufe"),
        ("example", f"Probe SP1: Zwischen 50 und 150 kN/m² ist **{v.trial('oedometer')}**. Bei Entlastung und Wiederbelastung ist der Ton viel steifer ({v.value('oedometer', 5)}), weil er diese Last schon kennt. "
                    "Geologisch ist das die Vorbelastung, etwa durch Eis oder abgetragene Schichten."),
        ("p", "Mit Korndichte und Trockendichte kommen die Porenzahl e und der Kompressionsbeiwert C_{c} dazu, also die Steigung der Drucklinie im logarithmischen Maßstab."),
        ("h2", "3.5  Proctorversuch"),
        ("p", "Dieselbe Verdichtungsarbeit bringt Boden je nach Wassergehalt verschieden dicht. Zu trocken bremst die Reibung, zu nass füllt Wasser die Poren. Dazwischen liegt das Optimum mit der **Proctordichte** ρ_{Pr} beim "
              "Wassergehalt w_{Pr}. Auf der Baustelle wird der **Verdichtungsgrad** D_{Pr} = ρ_{d} / ρ_{Pr} verlangt, oft 97 oder 100 %."),
        ("fig", "proctor", "Proctorkurve der Probe P1. Punkte rechts der Sättigungslinie sind physikalisch unmöglich und werden gemeldet.", 125),
        ("example", f"Ergebnis: **{v.trial('proctor')}**. Für 97 % darf der Einbauwassergehalt zwischen {v.value('proctor', 2)} liegen."),
        ("h2", "3.6  Durchlässigkeitsversuche"),
        ("p", "**Konstante Druckhöhe** (Sand): Wasser läuft unter gleichbleibendem Gefälle durch die Probe, die Menge V in der Zeit t wird gemessen. **Fallende Druckhöhe** (Schluff, Ton): Der Wasserstand in einem dünnen Standrohr sinkt, "
              "und zwar umso schneller, je durchlässiger die Probe ist. Der Logarithmus der Höhe fällt gleichmäßig mit der Zeit."),
        ("f", "konstant: k = V · L / (A · Δh · t)          fallend: k = (a · L / A) · Δ ln h / Δt", "L Probenhöhe · A Querschnitt der Probe · a Querschnitt des Standrohrs. Warmes Wasser ist dünnflüssiger, deshalb rechnet die App auf 10 °C um."),
        ("care", "Eine Probe von 10 cm enthält selten die Kluft, die Sandlage oder den Wurzelgang, durch den im Feld das meiste Wasser fließt. Feldwerte sind oft zehnmal größer."),
        ("h2", "3.7  Weitere Versuche"),
        ("table", [["Versuch", "Formel", "Bedeutung"],
                   ["Wassergehalt", "w = m_{Wasser} / m_{trocken}", "Mittel aus Einzelwerten"],
                   ["Dichte", "ρ_{d} = ρ / (1 + w)", "daraus Porenanteil n, Porenzahl e, Sättigung, Wichten γ und γ'"],
                   ["Lagerungsdichte", "I_{D} = (e_{max} − e) / (e_{max} − e_{min})", "0 = lockerste, 1 = dichteste Lagerung im Labor"],
                   ["Korndichte", "Verdrängung im Pyknometer", "meist 2,60 bis 2,80 g/cm³, weniger bei organischem Boden"],
                   ["Glühverlust", "Massenverlust / Trockenmasse", "Maß für Organik; Ton und Kalk täuschen etwas mehr vor"],
                   ["Einaxialer Druckversuch", "c_{u} = q_{u} / 2", "nur für gesättigten bindigen Boden"]], (34, 52, 66)),
        ("src", "Versuche nach DIN EN ISO 17892 (Reihe), DIN 18127 und DIN 18128; ausgewertet nach den Grundgleichungen, Normtexte lagen nicht vor. Geprüft: Proctor an der Übung der HTW Dresden [4], Triaxialversuch an CE 481 der King Saud "
                "University [5], Durchlässigkeit an den Beispielen 7.1 und 7.2 der University of Basrah [6]. Temperaturumrechnung: DIN 18130-1 nach Fachliteratur."),
        # ------------------------------------------------------------------ 4
        ("h1", "4  Feldversuche und Messungen"),
        ("h2", "4.1  Plattendruckversuch"),
        ("p", "Eine Stahlplatte wird stufenweise belastet, entlastet und noch einmal belastet. Je weniger sie einsinkt, desto steifer ist der Untergrund. Die App legt durch jeden Belastungsast eine Parabel und berechnet daraus den "
              "**Verformungsmodul**:"),
        ("f", "s = a_{0} + a_{1} · σ + a_{2} · σ²          E_{v} = 1,5 · r / (a_{1} + a_{2} · σ_{max})", "r Radius der Platte (meist 150 mm) · σ_{max} größte Spannung der Erstbelastung · E_{v1} aus der ersten, E_{v2} aus der zweiten Belastung"),
        ("fig", "plate", "Plattendruckversuch „Planum Achse 2“. Der zweite Ast ist flacher, weil der Boden schon verdichtet ist.", 125),
        ("example", f"**{v.trial('plate')}**. E_{{v2}} sagt, wie steif die Schicht ist. Das Verhältnis E_{{v2}}/E_{{v1}} sagt, wie gut sie verdichtet war: Ein großes Verhältnis heißt, dass der Versuch selbst noch nachverdichtet hat."),
        ("care", "Die Platte „sieht“ nur etwa 50 cm tief. Eine Torflinse in 1 m Tiefe bleibt unbemerkt. E_{v} ist auch nicht der Steifemodul E_{s} für Setzungsberechnungen."),
        ("src", "DIN 18134, Text der Ausgabe im Netz [7]. Geprüft am vollständigen Protokoll der Firma HMP [8]: alle sechs Beiwerte und beide Moduln stimmen überein."),
        ("h2", "4.2  Pumpversuch"),
        ("p", "Aus einem Brunnen wird Wasser gefördert, in Messstellen daneben sinkt der Spiegel. Es entsteht ein Absenktrichter. Nahe am Brunnen muss dieselbe Wassermenge durch eine immer kleinere Zylinderfläche, deshalb wird das "
              "Gefälle dort steil. Das führt auf eine Linie, die im logarithmischen Maßstab des Abstands gerade ist."),
        ("fig", "cone", "Absenktrichter um einen Brunnen.", 135),
        ("f", "stationär (Thiem): T = Q / (2π) · ln(r_{2}/r_{1}) / (s_{1} − s_{2})", "instationär (Theis): s = Q / (4π · T) · W(u)     u = r² · S / (4 · T · t)     k_{f} = T / M",
         "Q Förderrate · s Absenkung im Abstand r · T Transmissivität · S Speicherkoeffizient · W Brunnenfunktion · M Mächtigkeit des Grundwasserleiters"),
        ("p", "**Stationär** heißt: Die Spiegel ändern sich nicht mehr. Dann reichen zwei Messstellen. **Instationär** nutzt den Verlauf über die Zeit und liefert zusätzlich, wie viel Wasser der Boden speichert. Die App passt die Theis-Kurve an alle Messpunkte an "
              "und rechnet zur Kontrolle das Geradenverfahren von Cooper und Jacob. Weichen beide stark ab, deutet das auf einen Rand (Fluss, Störung) oder Zusickerung hin."),
        ("src", "Kruseman und de Ridder, Beispiel Oude Korendijk; Messdaten aus der Dokumentation des freien Programms TTim [9]. Stationär: 370 m²/d wie veröffentlicht. Theis: Mit den Werten des Programms AQTESOLV trifft die App "
                "dessen mittlere Abweichung von 5,0 cm. Freier Grundwasserleiter: Korrektur nach Jacob, geprüft an der Brunnenformel von Dupuit."),
        ("h2", "4.3  Slugtest"),
        ("p", "Der Wasserstand in einer Messstelle wird schlagartig verändert, zum Beispiel mit einem Tauchkörper. Dann wird gemessen, wie schnell er zurückkehrt. Je schneller, desto durchlässiger. Die Auslenkung klingt exponentiell ab, "
              "also als Gerade im logarithmischen Maßstab."),
        ("f", "k_{f} = r_{c}² · ln(L/2R + √(1 + (L/2R)²)) / (2 · L · T_{0})", "r_{c} Radius des Rohrs · R Radius des Filters mit Kiespackung · L Filterlänge · T_{0} Zeit, bis die Auslenkung auf 37 % gesunken ist (Hvorslev)"),
        ("example", f"GWM 1: T_{{0}} = {v.value('slug', 0)}, daraus **{v.trial('slug')}**. Das passt zu einem schwach schluffigen Feinsand."),
        ("care", "Der Versuch erfasst nur die nächsten Dezimeter um den Filter. Ein Pumpversuch erfasst viele Meter."),
        ("src", "Verfahren nach Hvorslev. Geprüft am Beispiel des Groundwater Project [10]: 0,50 m/d."),
        ("h2", "4.4  Drucksondierung (CPT)"),
        ("p", "Eine Messspitze wird mit gleichbleibender Geschwindigkeit in den Boden gedrückt. Gemessen werden der **Spitzenwiderstand q_{c}**, die **Mantelreibung f_{s}** und meist der Porenwasserdruck u_{2}. Es kommt keine Probe nach oben, "
              "aber das Verhältnis der Werte ist kennzeichnend: Sand gibt viel Spitzenwiderstand und wenig Reibung, Ton das Gegenteil."),
        ("fig", "cpt", "Auswertung der Drucksondierung CPT1. Rechts der Bodenverhaltenstyp und die zusammengefassten Schichten.", 165, 135),
        ("p", "Damit Werte aus verschiedenen Tiefen vergleichbar sind, zieht die App das Gewicht des Bodens darüber ab und bezieht auf die wirksame Spannung. Daraus wird eine einzige Kennzahl, der **Verhaltensindex I_{c}** nach Robertson:"),
        ("f", "I_{c} = √[(3,47 − lg Q_{tn})² + (lg F_{r} + 1,22)²]", "Q_{tn} normierter Spitzenwiderstand · F_{r} normiertes Reibungsverhältnis in %. I_{c} unter 2,05: Sand und Kies · 2,05 bis 2,6: Gemische · über 2,6: Schluff und Ton · über 3,6: organisch"),
        ("table", [["Kennwert", "Formel", "gilt für"],
                   ["Reibungswinkel", "φ' = 17,6° + 11° · lg Q_{tn}", "Sand (Kulhawy und Mayne)"],
                   ["undränierte Festigkeit", "c_{u} = (q_{t} − σ_{v}) / N_{kt}", "Ton; N_{kt} meist 10 bis 18, Vorgabe 16"],
                   ["Steifemodul", "E_{s} = α_{M} · (q_{t} − σ_{v}), α_{M} höchstens 8", "alle Böden, grobe Näherung"],
                   ["Durchlässigkeit", "k_{f} aus I_{c}", "nur die Zehnerpotenz"]], (38, 66, 48)),
        ("care", "Der Verhaltenstyp ist keine Bodenansprache. Ein überkonsolidierter Schluff kann sich wie Sand verhalten. Mindestens eine Bohrung neben den Sondierungen gehört dazu. Die Formeln aus DIN EN 1997-2, Anhang D, sind nicht enthalten."),
        ("src", "Robertson, Guide to Cone Penetration Testing, 7. Auflage 2024 [11]. Geprüft an der Beispielauswertung Minnesota DOT 64605: Q_{tn} = 353, I_{c} = 1,3 (dort gerundet)."),
        ("h2", "4.5  Filterkriterien"),
        ("p", "Wo Wasser aus feinem in groben Boden strömt, kann es Feinkorn mitnehmen. Ein Filter muss zwei Dinge zugleich: das **Feinkorn zurückhalten** und das **Wasser leicht durchlassen**. Terzaghis Regel vergleicht Porenengstellen mit Korngrößen. "
              "Die Poren eines Kieses sind etwa so groß wie ein Fünftel seines d_{15}."),
        ("f", "D_{15} / d_{85} ≤ 4   (zurückhalten)          D_{15} / d_{15} ≥ 4   (durchlassen)", "Großbuchstaben: Filter · Kleinbuchstaben: Basisboden, also der Boden, der geschützt wird"),
        ("fig", "filter", "Filterkies 0/8 vor dem Feinsand P1. Der grüne Balken ist der zulässige Bereich für D15 nach NRCS.", 135),
        ("p", "Für Böden mit Feinkorn rechnet die App zusätzlich nach den Regeln des amerikanischen Bodenschutzdienstes NRCS. Sie teilen den Basisboden nach seinem Feinkornanteil in vier Gruppen. Außerdem prüft sie nach Kenney und Lau, "
              "ob der Filter selbst stabil ist oder ob sein eigenes Feinkorn durch das Korngerüst wandern kann (**Suffosion**)."),
        ("src", "NRCS, National Engineering Handbook 633, Kapitel 26 [12]. Geprüft an den dortigen Beispielen 26-1 bis 26-4; die veröffentlichten Werte sind aus Diagrammen abgelesen, Abweichung bis 10 %."),
        ("h2", "4.6  Messreihen und Prognose der Endsetzung"),
        ("p", "Grundwasserstände, Setzungen, Verschiebungen und Ankerkräfte werden über die Zeit gezeichnet und mit Warn- und Alarmwert verglichen. Für Setzungen gibt die App eine Prognose: Klingt eine Setzung wie eine Hyperbel ab, dann ist "
              "t / s über t eine Gerade. Ihre Steigung b verrät die Endsetzung, lange bevor sie erreicht ist."),
        ("f", "t / s = a + b · t          s_{∞} = 1 / b", "t Zeit seit der ersten Messung · s Setzung seitdem"),
        ("fig", "series", "Setzungspegel S1 mit Prognose, Warnwert und Alarmwert.", 130),
        ("example", f"Der Pegel S1 zeigt nach fünf Monaten 26,3 mm. Die Hyperbel sagt eine Endsetzung von {v.forecast()} voraus. Die Prognose gilt nur, solange keine neue Last dazukommt."),
        ("care", "Der höchste gemessene Grundwasserstand ist nicht der Bemessungswasserstand. Ein Messjahr kann ein trockenes Jahr gewesen sein. Lange Reihen von Nachbarmessstellen helfen weiter."),
        # ------------------------------------------------------------------ 5
        ("h1", "5  Gründungen"),
        ("h2", "5.1  Flachgründung: Grundbruch"),
        ("p", "Wird ein Fundament zu stark belastet, sinkt es nicht einfach ein. Unter ihm bildet sich ein Keil, der den Boden seitlich wegdrückt, bis neben dem Fundament die Oberfläche aufbricht. Dem widerstehen drei Dinge: das **Gewicht des "
              "verdrängten Bodens**, die **Auflast** neben dem Fundament und die **Kohäsion** auf der Gleitfläche."),
        ("fig", "slip", "Gleitkörper beim Grundbruch für φ' = 30°, maßstäblich aus dem Rechenmodell der App.", 150),
        ("f", "R_{k} = a' · b' · (γ_{2} · b' · N_{b} + γ_{1} · d · N_{d} + c · N_{c})", "a', b' wirksame Seiten (bei ausmittiger Last kleiner als das Fundament) · d Einbindetiefe · γ_{1}, γ_{2} Wichte über und unter der Sohle · N_{b}, N_{d}, N_{c} "
              "Tragfähigkeitsbeiwerte. Sie wachsen stark mit φ' und enthalten Zuschläge für die Form und Abzüge für schräge Last."),
        ("example", f"Fundament 2 × 2 m, 1 m tief, 500 kN ständige und 200 kN veränderliche Last an Bohrung BK1. Die Gleitfläche läuft durch Auffüllung, Feinsand und Ton. Gemittelt: {v('footing', 'Kennwerte')}.",
                    f"Widerstand aus Breite, Tiefe und Kohäsion: {v.how('footing', 'σ_R,k').split('= ')[1]} = {v('footing', 'σ_R,k')}. Damit wird R_{{k}} = {v('footing', 'R_v,k')} und R_{{d}} = {v('footing', 'R_v,d')}. "
                    f"Die Last ist E_{{d}} = {v('footing', 'V_d')}, also **μ = {v.mu('footing', 3)}**. Fast zwei Drittel des Widerstands kommen hier aus der Einbindetiefe. Tiefer gründen hilft also mehr als breiter bauen.",
                    f"Maßgebend ist trotzdem der weiche Ton darunter: Die Last breitet sich im Sand im Verhältnis 2:1 aus, und auf dem Ton gilt mit c_{{u}} = 20 kN/m² **μ = {v.mu('footing', 2)}**."),
        ("p", "Bei mehreren Schichten mittelt die App φ' und c' nach der Länge der Gleitfläche in jeder Schicht. Weichen die Reibungswinkel um mehr als 5° vom Mittel ab, ist das nicht mehr zulässig. Dann gelten die Werte der ungünstigsten Schicht."),
        ("h3", "Gleiten, Kippen, Ausmitte"),
        ("li", "**Gleiten:** Die waagerechte Last muss kleiner sein als die Reibung in der Sohle, R_{k} = V · tan δ. Bei bindigem Boden zusätzlich A' · c_{u}.",
               "**Kippen:** Das Moment, das um die Fundamentkante dreht, muss kleiner sein als das haltende Moment aus dem Gewicht.",
               "**Ausmitte:** Unter ständiger Last darf keine Fuge aufklaffen (Ausmitte höchstens ein Sechstel der Breite, erste Kernweite). Unter Gesamtlast darf sie höchstens bis zur Mitte klaffen."),
        ("h2", "5.2  Flachgründung: Setzung"),
        ("p", "Die Last verteilt sich mit der Tiefe auf eine immer größere Fläche. Die Spannung darunter nimmt deshalb ab. Die Formel dafür stammt von Steinbrenner und beruht auf der Lösung von Boussinesq für einen elastischen Halbraum. "
              "Die App zerlegt den Boden in Scheiben von 5 cm und addiert ihre Zusammendrückung."),
        ("f", "s = Σ Δσ_{z} · Δz / E_{s}", "Δσ_{z} Spannung aus dem Bauwerk in der Tiefe z, abzüglich des ausgehobenen Bodens. Gerechnet wird bis zur Grenztiefe: Dort beträgt Δσ_{z} noch 20 % der Spannung aus dem Bodengewicht."),
        ("fig", "footing", "Fundament des Beispielprojekts mit Schichten, Lasten und Setzung.", 140),
        ("example", f"Setzung **{v('footing', 's')}** bis zur Grenztiefe {v('footing', 'Grenztiefe')}. Der Ton beginnt erst gut 3 m unter der Sohle, trägt aber ein Drittel dazu bei, weil sein E_{{s}} siebenmal kleiner ist als der des Sandes."),
        ("p", "Berechnet wird die Setzung am **kennzeichnenden Punkt**, 0,74 der halben Seitenlänge von der Mitte entfernt. Dort setzen sich ein starres und ein biegeweiches Fundament gleich stark."),
        ("src", "DIN 4017:2006-03, DIN 4019, DIN 1054, nach Fachliteratur. Geprüft am Beispiel aus DIN 4017 Beiblatt 1 (Fundament 4 × 5 m auf drei Schichten), veröffentlicht von Dlubal [13]. Die Ausgabe DIN 4017:2026-02 ist nicht abgeglichen."),
        ("h2", "5.3  Mehrere Fundamente"),
        ("p", "Jedes Fundament belastet auch den Boden unter seinen Nachbarn. Die App überlagert die Spannungen aller Fundamente und berechnet Setzung und Schiefstellung jedes einzelnen. Für das Gebäude entscheidet der Unterschied zwischen "
              "zwei Stützen, bezogen auf ihren Abstand. Diese **Winkelverdrehung** verursacht Risse, nicht die gleichmäßige Setzung."),
        ("fig", "group", "Setzung von drei Fundamenten mit Linien gleicher Setzung und Mulde.", 125, 105),
        ("example", f"Drei Fundamente: größte Winkelverdrehung {v.group()}. Als grober Richtwert gilt 1/500 für rissfreie Bauwerke und 1/300 für erste Risse in Wänden."),
        ("src", "Spannungsüberlagerung nach Boussinesq und Steinbrenner. Geprüft an NJIT CE 443, Settlement Example 1 [14]. Richtwerte der Winkelverdrehung: verbreitete Werte nach Skempton und Bjerrum, bitte mit der Tragwerksplanung abstimmen."),
        ("h2", "5.4  Setzung über die Zeit und Vertikaldräns"),
        ("p", "Auf gesättigtem Ton trägt zuerst das Porenwasser die neue Last. Erst wenn es herausgedrückt ist, setzt sich der Boden. Das heißt **Konsolidation**. Der Druck breitet sich dabei aus wie Wärme in einer Platte: "
              "Dieselbe Gleichung gilt für beides."),
        ("f", "∂u/∂t = c_{v} · ∂²u/∂z²          c_{v} = k_{f} · E_{s} / γ_{w}          t ≈ T_{v} · H² / c_{v}", "u Porenwasserüberdruck · c_{v} Konsolidationsbeiwert · H längster Weg zur Entwässerung · T_{v} = 0,20 für 50 % und 0,85 für 90 % der Setzung"),
        ("p", "Entscheidend ist das **Quadrat des Weges**: Eine doppelt so dicke Tonschicht braucht viermal so lange. Eine dünne Sandlage in der Mitte halbiert den Weg und viertelt die Zeit. Genau das nutzen **Vertikaldräns**. In einem Raster von 1 bis 2 m "
              "eingebaut, verkürzen sie den Weg von vielen Metern auf etwa einen halben."),
        ("fig", "time", "Zeitsetzung der Tonschicht im Beispielprojekt unter einer Aufschüttung.", 140),
        ("example", f"3,60 m Ton zwischen Sand und Kies, Last 60 kN/m²: Endsetzung **{v('time', 's_∞')}**, c_{{v}} = {v('time', 'c_v, Ton')}. Nach {v('time', 't_50')} ist die Hälfte erreicht, nach {v('time', 't_90')} sind es 90 % "
                    "(gerechnet ab Beginn des Lastaufbaus). Dräns wären hier nicht nötig."),
        ("p", "Die App löst die Gleichung für mehrere Schichten mit finiten Elementen und berücksichtigt, dass die Last über Wochen aufgebracht wird. Sie zeigt auch, welche zusätzliche **Vorbelastung** die Restsetzung im Betrieb klein hält."),
        ("care", "Sofortsetzung und Kriechen sind nicht enthalten. Bei Torf, Mudde und weichem organischem Ton ist das Kriechen oft der größere Teil. Die Zeit hängt direkt an k_{f}: Ist k_{f} zehnmal kleiner, dauert es zehnmal länger."),
        ("src", "Terzaghi (eindimensionale Konsolidation), Barron und Hansbo (Dräns). Geprüft an King Saud University CE 481 [5] und am Port Works Design Manual 3 aus Hongkong, Beispiel D.2 [15]."),
        ("h2", "5.5  Bohrpfahl, axial belastet"),
        ("p", "Ein Pfahl trägt auf zwei Wegen: über die **Reibung am Mantel** und über den **Druck am Fuß**. Beide brauchen verschieden viel Bewegung. Die Mantelreibung ist schon nach ein bis drei Zentimetern voll da, der Fuß erst nach einer Setzung "
              "von etwa einem Zehntel des Durchmessers. Deshalb berechnet die App eine ganze Widerstands-Setzungs-Linie."),
        ("f", "R_{k}(s) = q_{b}(s) · A_{b} + Σ q_{s} · A_{s}          R_{d} = R_{k} / 1,40", "A_{b} Fußfläche · A_{s} Mantelfläche je Schicht · q_{b}, q_{s} Erfahrungswerte aus vielen Probebelastungen, abhängig vom Spitzenwiderstand q_{c} der Drucksondierung (Sand, Kies) oder von c_{u} (Ton)"),
        ("fig", "pile", "Bohrpfahl des Beispielprojekts mit Anteilen aus Mantel und Fuß.", 140),
        ("example", f"Pfahl 0,90 m dick, 10 m lang. Mantel im Kies {v('pile', 'R_s,k')}, Fuß {v('pile', 'R_b,k (s/D = 0,10)' if v.de else 'R_b,k (s/D = 0.10)')}. Zusammen R_{{d}} = {v('pile', 'R_c,d')} gegen F_{{d}} = {v('pile', 'F_c,d')}: "
                    f"**μ = {v.mu('pile', 0)}, knapp nicht erfüllt.** Es fehlen rund 25 cm Länge. Für den Feinsand ist im Beispiel kein q_{{c}} eingetragen. Deshalb setzt die App dort keine Mantelreibung an, statt einen Wert zu raten."),
        ("care", "Die Erfahrungswerte setzen mindestens 2,50 m Einbindung in tragfähigen Boden voraus. Setzt sich weicher Boden um den Pfahl stärker als der Pfahl selbst, hängt er sich an und **belastet** ihn (negative Mantelreibung). Diese Kraft wird von Hand eingegeben."),
        ("src", "Erfahrungswerte der EA-Pfähle für Bohrpfähle, übernommen aus der Tabelle im Handbuch GGU-AXPILE [16]. Von der Spanne nimmt die App die untere Grenze. Kein veröffentlichtes Beispiel verglichen, nur eigene Kontrolle."),
        ("h2", "5.6  Pfahl unter Querlast"),
        ("p", "Drückt eine waagerechte Kraft am Pfahlkopf, biegt sich der Pfahl und stützt sich seitlich auf den Boden. Man stellt sich den Boden als dichte Reihe von **Federn** vor. Ihre Steifigkeit ist der Bettungsmodul k_{s}, näherungsweise E_{s} / D. "
              "Oben, wo der Pfahl sich am meisten bewegt, wirken die Federn am stärksten."),
        ("f", "E · I · w'''' + k_{s}(z) · D · w = 0", "w seitliche Verschiebung · E · I Biegesteifigkeit des Pfahls · D Durchmesser. Keine Feder darf mehr Kraft liefern als der Erdwiderstand an dieser Stelle."),
        ("example", f"120 kN am Kopf des Pfahls mit 0,90 m Durchmesser: Verschiebung **{v.value2('lateral', 0)}**, größtes Moment {v.value2('lateral', 1)} in rund 3 m Tiefe. Die Spanne entsteht, weil die App mit halber und doppelter Bettung rechnet."),
        ("p", "Diese Spanne ist Absicht. Der Bettungsmodul ist **keine Bodeneigenschaft**, er hängt auch von Größe und Form des Bauteils ab. Ein einzelner Wert würde Genauigkeit vortäuschen."),
        ("src", "Bettungsmodulverfahren, Begrenzung nach DIN 1054. Geprüft an Rocscience RSPile Verification [17] und gemsoftware.ai, Example 2."),
        ("h2", "5.7  Balken auf elastischem Boden"),
        ("p", "Ein Streifenfundament mit Stützenlasten biegt sich auf dem Boden durch. Es ist dieselbe Federvorstellung, nur waagerecht. Ob das Fundament sich biegt oder wie ein starrer Klotz einsinkt, sagt die **elastische Länge**:"),
        ("f", "L_{e} = (4 · E · I / (k_{s} · b))^{1/4}", "Ist das Fundament kürzer als L_{e}, bleibt es fast starr. Ist es länger als etwa 4 · L_{e}, merkt ein Ende nichts von einer Last am anderen."),
        ("fig", "beam", "Fundamentbalken mit Stützenlasten: Setzung, Sohlspannung und Momente.", 120, 105),
        ("care", "Federn wissen nichts voneinander. In Wirklichkeit zieht eine belastete Stelle ihre Nachbarn mit nach unten. Für große Platten ist das Verfahren deshalb zu einfach. Zug zwischen Fundament und Boden ist ausgeschlossen, der Balken kann abheben."),
        ("src", "Bettungsmodulverfahren (Winkler, Zimmermann). Geprüft an der geschlossenen Lösung von Hetényi für den endlosen Balken."),
        # ------------------------------------------------------------------ 6
        ("h1", "6  Baugruben und Grundwasser"),
        ("h2", "6.1  Erddruck: Boden drückt und stützt"),
        ("p", "Wie stark Boden auf eine Wand drückt, hängt davon ab, wohin sich die Wand bewegt. Gibt sie nach, rutscht ein Keil hinterher. Die Reibung in der Gleitfläche hilft beim Halten, und der Druck sinkt auf den **aktiven Erddruck**. "
              "Wird die Wand in den Boden gedrückt, muss ein großer Keil angehoben werden, und die Reibung wirkt dagegen. Das ist der **Erdwiderstand** (passiv). Er ist zehn- bis zwanzigmal größer, braucht aber viel mehr Bewegung."),
        ("fig", "earth", "Erddruck in Abhängigkeit von der Wandbewegung.", 130),
        ("f", "e_{a} = σ'_{z} · K_{a} − c' · K_{ac}          e_{p} = σ'_{z} · K_{p} + c' · K_{pc}          E_{0}: K_{0} = 1 − sin φ'",
         "Für φ' = 30° mit Wandreibung: K_{a} etwa 0,28, K_{0} = 0,50, K_{p} etwa 5."),
        ("p", "Zwei Vorsichtsregeln sind eingebaut. Kohäsion kann den Erddruck rechnerisch auf null senken, aber austrocknender Ton hält das nicht dauerhaft. Deshalb gilt in bindigen Schichten ein **Mindesterddruck** (wie φ' = 40° ohne Kohäsion). "
              "Und beim Erdwiderstand mit Wandreibung sind gerade Gleitflächen falsch. Sie liefern zu große Werte und liegen auf der unsicheren Seite. Die App rechnet mit **gekrümmten** Gleitflächen nach Pregl/Sokolovski."),
        ("h2", "6.2  Baugrubenwand"),
        ("p", "Die Wand hält hinten den Erd- und Wasserdruck und stützt sich vorn unter der Sohle auf den Erdwiderstand. Ab etwa 3 bis 4 m Tiefe reicht das nicht mehr, dann hilft ein **Anker**. Die App sucht die kleinste Einbindetiefe, bei der alle "
              "Kräfte und Momente im Gleichgewicht sind und der Erdwiderstand mit Sicherheit reicht."),
        ("li", "**Statisches System:** nicht gestützt und eingespannt, verankert und unten frei aufgelagert, oder verankert und eingespannt (Verfahren von Blum). Einspannung braucht mehr Tiefe, spart aber Biegemoment.",
               "**Umlagerung:** Eine verankerte Wand biegt sich zwischen den Stützen durch und hält sich am Anker fest. Der Erddruck wandert zum Anker hin. Die EAB gibt dafür Lastfiguren an.",
               "**Trägerbohlwand:** Unter der Sohle stützen nur einzelne Träger. Sie wirken breiter, als sie sind, weil sie Boden seitlich mitnehmen (Ansatz von Weißenbach).",
               "**Senkrechtes Gleichgewicht:** Die Wandreibung vorn drückt die Wand nach oben. Sie darf nur so groß angesetzt werden, wie Gewicht und Ankerneigung dagegenhalten.",
               "**Tiefe Gleitfuge (Kranz):** Ein zu kurzer Anker steckt in dem Boden, der mit der Wand abrutscht. Geprüft wird der ganze Bodenkörper zwischen Wand und Verpresskörper."),
        ("fig", "pitwall", "Verankerte Baugrubenwand des Beispielprojekts mit Erddruck, Querkraft und Moment.", 140, 140),
        ("example", f"4 m Aushub, Anker in 1 m Tiefe: Einbindetiefe **{v('pitwall', 't')}**, Ankerkraft {v('pitwall', 'A_d')}, Ankerlänge {v('pitwall', 'Ankerlänge')}. Der Erdwiderstand ist mit μ = {v.mu('pitwall', 0)} voll ausgenutzt, "
                    "denn die App hat die kürzeste mögliche Wand gesucht. Wer Reserve will, gibt die Einbindetiefe selbst vor."),
        ("care", "Nachgewiesen ist nur der Endzustand mit höchstens einer Ankerlage. Der Zustand kurz vor dem Einbau des Ankers ist oft ungünstiger und muss als eigene, nicht gestützte Wand gerechnet werden. Stahlprofil und Gurtung sind nicht bemessen."),
        ("src", "EAB (Lastfiguren, Einbindung), DIN 4085, DIN 1054, nach Unterlagen des EAB-Seminars der TU München 2006 [18] und der HTW Dresden [4]. Geprüft an der Wand von Walz in [18] und den Übungen Trägerbohlwand und Tiefe Gleitfuge [4]."),
        ("h2", "6.3  Unterfangung"),
        ("p", "Wird neben einem alten Haus tiefer gegraben, verliert dessen Fundament den Halt. Es wird deshalb in kurzen Abschnitten nach unten verlängert. Die fertige Unterfangung ist zugleich Fundament und Stützwand: von oben kommt die Hauslast, "
              "von hinten der Erddruck. Die App rechnet Kippen, Gleiten, Grundbruch und Setzung und prüft die Bedingungen der DIN 4123, die sich mit Zahlen prüfen lassen, etwa höchstens 250 kN/m Streifenlast und Grundwasser mindestens 0,5 m unter der neuen Sohle."),
        ("example", f"Im Beispielprojekt ergibt der Grundbruch **μ = {v.mu('underpin', 5)}: nicht erfüllt.** Die neue Sohle bindet nur flach ein. Tiefer oder breiter unterfangen löst das."),
        ("care", "Gefährlich ist der Bauzustand. Die Abschnitte (höchstens 1,25 m breit, mit Abstand zueinander) und der stehenbleibende Erdblock sind Bauregeln, die keine Berechnung ersetzt."),
        ("src", "Bedingungen der DIN 4123 nach den Bausteinen C 467 und C 468 der BG BAU [19]. Kein veröffentlichtes Zahlenbeispiel verglichen."),
        ("h2", "6.4  Auftrieb und hydraulischer Grundbruch"),
        ("p", "Wasser kann eine Baugrubensohle auf zwei Arten zerstören. Sie werden oft verwechselt:"),
        ("li", "**Aufschwimmen** (ohne Strömung): Unter einer dichten Tonschicht steht gespanntes Grundwasser. Wird oben ausgehoben, wird der Deckel leichter. Ist er zu leicht, hebt das Wasser ihn an.",
               "**Hydraulischer Grundbruch** (mit Strömung): In durchlässigem Boden fließt Wasser um den Wandfuß herum von unten in die Grube. Die Strömungskraft hebt die Körner. Ist sie so groß wie ihr Gewicht unter Auftrieb, beginnt der Boden zu kochen."),
        ("f", "Aufschwimmen: μ = 1,05 · u / (0,95 · G)          Grundbruch: μ = γ_{H} · S / (0,95 · G')", "u Wasserdruck unter der dichten Schicht · G Gewicht darüber · S Strömungskraft im Bodenkörper vor der Wand · G' sein Gewicht unter Auftrieb. Beiwerte für BS-T."),
        ("fig", "uplift", "Aufschwimmen: Der Wasserdruck im Kies hebt den Ton unter der Baugrube an.", 135),
        ("example", f"Aushub 3 m, Kies unter dem Ton in 7,80 m Tiefe: Wasserdruck {v('uplift', 'u_k')}, Gewicht {v('uplift', 'G_stb,k')}, **μ = {v.mu('uplift', 0)}**. Bis {v('uplift', 'zulässige Aushubtiefe')} dürfte ausgehoben werden, "
                    "dann ist die Grenze erreicht."),
        ("p", "Für die Strömung löst die App die Potentialgleichung auf einem feinen Gitter, mit eigener Durchlässigkeit je Schicht. Betrachtet wird ein Bodenkörper vor der Wand, halb so breit wie die Einbindetiefe (Terzaghi)."),
        ("fig", "heave", "Umströmter Wandfuß mit Linien gleicher Potentialhöhe.", 135),
        ("care", "Schmale Baugruben sind gefährlicher als breite, weil das Wasser von beiden Seiten kommt. Die Ausnutzung kann sich verdoppeln. In den Ecken ist es noch ungünstiger. Und: Die einfache Formel für gleichmäßigen Boden täuscht, "
                 f"wenn die Schichten verschieden durchlässig sind. Im Beispiel steigt μ dadurch von {v.mu('heave', 0)} auf {v.mu('heave', 1)}."),
        ("src", "DIN 1054 (Grenzzustände UPL und HYD), Bodenkörper nach Terzaghi. Strömung geprüft an der geschlossenen Lösung für die einfache Wand, Auftrieb an Decoding Eurocode 7, Beispiel 7.4 [20]. "
                "Für den hydraulischen Grundbruch wurde kein veröffentlichtes Zahlenbeispiel gefunden."),
        ("h2", "6.5  Wasserhaltung"),
        ("p", "Mehrere Brunnen rund um die Baugrube senken das Grundwasser. Für eine schnelle Abschätzung ersetzt die App die Grube durch einen einzigen großen Brunnen gleicher Fläche. Dann rechnet sie die wirkliche Brunnengruppe, indem sie die "
              "Trichter aller Brunnen überlagert (Forchheimer)."),
        ("f", "Q = π · k_{f} · (H² − h²) / ln(R / A_{RE})          R = 3000 · s · √k_{f}", "H, h Wasserhöhe vorher und nachher · s Absenkung · A_{RE} Radius des Ersatzbrunnens · R Reichweite nach Sichardt, eine reine Erfahrungsformel"),
        ("fig", "dewatering", "Absenkung rund um die Baugrube des Beispielprojekts mit acht Brunnen.", 135),
        ("p", "Ein Brunnen kann nur so viel aufnehmen, wie durch seine benetzte Filterfläche eintreten kann. Die App prüft dieses **Fassungsvermögen**. Sie berechnet auch die **Setzung** in der Umgebung, denn abgesenktes Wasser erhöht die wirksame Spannung "
              "(Kapitel 1.1)."),
        ("example", f"Absenkung um 0,50 m: {v('dewatering', 'Q')} Zufluss, mit Zuschlägen für die Anfangszeit und für Brunnen, die nicht bis zur Unterkante reichen, {v('dewatering', 'Q_max')}. Mit einem dreimal kleineren oder größeren k_{{f}} werden aus dem Zufluss {v('dewatering', 'Spanne')}. Die Spanne ist wichtiger als die Zahl in der Mitte."),
        ("care", "Vor der Ausschreibung gehört ein Pumpversuch dazu. Entnahme und Einleitung brauchen eine wasserrechtliche Erlaubnis. Gerechnet ist der Beharrungszustand; am Anfang fließt mehr."),
        ("src", "Dupuit, Thiem, Sichardt, Weyrauch, Forchheimer nach veröffentlichten Bemessungen. Geprüft an der Wasserhaltung AUGUSTA der Regierung von Schwaben [21] und an einem Antrag im UVP-Verbund, Kapitel 11.5, Anlage 5."),
        # ------------------------------------------------------------------ 7
        ("h1", "7  Böschungen und Stützwände"),
        ("h2", "7.1  Böschungsbruch"),
        ("p", "Eine Rutschung in ziemlich gleichmäßigem Boden folgt annähernd einem Kreisbogen. Die App zerlegt den Körper über dem Kreis in senkrechte Streifen (**Lamellen**). Jede treibt mit dem hangparallelen Anteil ihres Gewichts und hält mit "
              "Reibung und Kohäsion an ihrer Unterseite. Porenwasserdruck verringert die Reibung. Deshalb rutschen Hänge nach langem Regen."),
        ("f", "μ = Σ (G + P) · sin ϑ / Σ { [(G + P − u · b) · tan φ_{d} + c_{d} · b] / (cos ϑ + μ · tan φ_{d} · sin ϑ) }", "G Gewicht der Lamelle · P Auflast · ϑ Neigung der Gleitfläche · b Breite · u Porenwasserdruck. μ steht auf beiden Seiten, die App rechnet, bis es sich nicht mehr ändert (Bishop)."),
        ("p", "Bei Böschungen teilt der Eurocode nicht den Widerstand, sondern **den Boden selbst** durch die Sicherheit: tan φ_{d} = tan φ' / 1,25 und c_{d} = c' / 1,25. Danach sucht die App unter Tausenden von Kreisen den ungünstigsten."),
        ("fig", "slope", "Ungünstigster Gleitkreis für einen Einschnitt von 4 m Höhe mit der Neigung 1 : 1,5.", 150),
        ("example", f"**μ = {v.mu('slope', 0)}: nicht erfüllt.** Ohne Sicherheitsbeiwerte liegt die Sicherheit bei {v('slope', 'zum Vergleich: globale Sicherheit')}. Diese Böschung würde rechnerisch rutschen. Feinsand ohne Kohäsion mit φ' = 32,5° kann nicht mit 1 : 1,5 (33,7°) stehen. "
                    "Mit der geforderten Sicherheit sind höchstens etwa 27° möglich, also rund 1 : 2."),
        ("h3", "Blockgleiten und vorgegebene Gleitlinie"),
        ("p", "Liegt eine dünne schwache Schicht im Hang, ein Tonband oder eine alte Gleitfläche, dann folgt die Rutschung dieser Schicht und nicht einem Kreis. Dafür gibt es das Verfahren von **Janbu**, das beliebige Linienzüge erlaubt. Die App sucht den "
              "ungünstigsten Block auf der gewählten Schicht oder rechnet eine Linie nach, die aus Kartierung oder Inklinometern bekannt ist. Das Verfahren liegt meist 5 bis 10 % auf der sicheren Seite."),
        ("h3", "Freies Wasser vor der Böschung"),
        ("p", "Ein See oder eine geflutete Grube drückt gegen den Hang und stützt ihn. Unter Wasser zählt vom Boden außerdem nur das Gewicht unter Auftrieb. Die App setzt dafür das Gewicht des Wassers auf dem Gelände und seinen waagerechten Druck an. "
              "Gefährlich wird es, wenn der See schnell sinkt: Die Stütze ist weg, aber im Hang steht das Grundwasser noch hoch. Deshalb immer auch den niedrigsten Wasserstand rechnen."),
        ("h3", "Bodennägel"),
        ("p", "Stahlstäbe im Hang wirken erst, wenn sich der Boden bewegt. Zählen darf nur die Kraft, die der Nagel **hinter** der Gleitfläche in den festen Boden einleiten kann, höchstens die Zugfestigkeit des Stahls."),
        ("care", "Nur untersuchte Gleitflächen können gefunden werden. Wer eine schwache Schicht kennt, sollte sie immer zusätzlich als Block rechnen. Der Wasserdruck ist hydrostatisch angesetzt, artesischer Druck ist nicht enthalten."),
        ("src", "DIN 4084, GEO-3, Bishop und Janbu nach Fachliteratur. Geprüft an den Beispielen ACADS 1(a) und 3(a) [22] und an der Stabilitätszahl von Taylor (1937) für φ = 0. Nägel: nur eigene Kontrolle."),
        ("h2", "7.2  Stützwand und Gabionenwand"),
        ("p", "Eine **Winkelstützwand** nutzt das Gewicht des Bodens auf ihrem hinteren Sporn. Gedanklich bilden Wand und Boden einen Klotz, auf den der aktive Erddruck wirkt. Eine **Gewichtswand** hält nur durch ihr Eigengewicht. Beide werden wie ein "
              "schräg belastetes Fundament geprüft: Kippen, Gleiten, Grundbruch, Ausmitte und Setzung (Kapitel 5)."),
        ("fig", "wall", "Winkelstützwand des Beispielprojekts mit Erddruck.", 135),
        ("example", f"3 m hohe Wand: Gleiten μ = {v.mu('wall', 3)}, Kippen μ = {v.mu('wall', 0)}, Grundbruch μ = {v.mu('wall', 5)}. Bei Stützwänden ist fast immer Gleiten oder Grundbruch maßgebend, selten das Kippen."),
        ("p", "Bei **Gabionen** kommt etwas dazu: Jede Fuge zwischen zwei Lagen Drahtkörben ist eine mögliche Gleitfläche. Die App prüft sie einzeln. Darf sich eine Wand kaum bewegen, zum Beispiel neben einem Gebäude, lässt sich ein Anteil Erdruhedruck einstellen."),
        ("care", "Rechnen heißt hier auch entwässern. Staut sich Wasser hinter der Wand, kommt der volle Wasserdruck zum Erddruck dazu. Das ist die häufigste Ursache für Schäden. Der Geländebruch der ganzen Wand ist mit dem Modul Böschung gesondert zu prüfen."),
        ("src", "Erddruck nach Coulomb und Müller-Breslau, DIN 4085; Lagerfugen nach dem Konzept in mb-news [23]. Für die Wand als Ganzes wurde kein veröffentlichtes Beispiel verglichen, ihr Erddruckbeiwert und der Grundbruch sind geprüft."),
        # ------------------------------------------------------------------ 8
        ("h1", "8  Versickerung von Regenwasser"),
        ("p", "Regen fällt schneller, als der Boden ihn aufnehmen kann. Eine Versickerungsanlage braucht deshalb **Speicher** für den Unterschied und genug **Fläche**, um sich vor dem nächsten Regen wieder zu leeren."),
        ("f", "V = [(A_{u} + A_{S}) · 10^{-7} · r − A_{S} · k_{i}] · D · 60 · f_{Z}", "V Speichervolumen einer Mulde in m³ · A_{u} angeschlossene Fläche · A_{S} Versickerungsfläche · r Regenspende in l/(s·ha) · D Regendauer in Minuten · k_{i} Versickerungsrate · f_{Z} Zuschlag, meist 1,2"),
        ("p", "Ein kurzer Wolkenbruch ist heftig, bringt aber wenig Menge. Ein langer Landregen bringt viel Menge, doch dabei versickert auch viel. Dazwischen liegt die ungünstigste Dauer. Die App rechnet alle Dauerstufen der eingegebenen Regentabelle und nimmt die größte."),
        ("fig", "infiltration", "Versickerungsmulde des Beispielprojekts.", 135),
        ("example", f"200 m² Dach auf 40 m² Mulde: Maßgebend ist {v.value2('infiltration', 0)} Regen, nötig sind **{v.value2('infiltration', 1)}** Speicher. Das Wasser steht {v.value2('infiltration', 2)} hoch und ist nach {v.value2('infiltration', 3)} versickert."),
        ("p", "Angeboten werden Mulde, Rigole (mit und ohne Rohr), Schacht und Fläche. Die ältere Ausgabe **DWA-A 138 (2005)** halbiert k_{f}, weil der Boden nicht voll gesättigt ist. Die neue **DWA-A 138-1 (2024)** rechnet mit k_{i} = k_{f} · f_{Ort} · f_{Methode}: "
              "Ein großer Feldversuch zählt voll (1,0), ein kleiner mit 0,8, ein Laborversuch mit 0,7 und die Sieblinie nur mit 0,1."),
        ("care", "Der Text der neuen Ausgabe lag nicht vor. Formeln und Beiwerte sind aus veröffentlichten Bemessungen zurückgelesen. Regenspenden für den Ort gibt es kostenlos beim Deutschen Wetterdienst (KOSTRA-DWD); die Zahlen im Beispiel gehören zu keinem echten Ort. "
                 "Zwischen Sohle und mittlerem höchstem Grundwasser soll mindestens 1 m liegen."),
        ("src", "DWA Versickerungs-Expert, Handbuch [24]; Bemessungen aus Frankenthal, Freilassing, Rheinland-Pfalz (LBM, L 369) und Templin [25]. Sechs Ergebnisse dieser Bemessungen werden nachgerechnet und stimmen."),
        # ------------------------------------------------------------------ 9
        ("h1", "9  Womit die App geprüft wurde"),
        ("p", f"Die Seite „Prüfung“ in der App rechnet diese {len(rows())} Beispiele bei jedem Öffnen neu und vergleicht sie mit der veröffentlichten Lösung. Die Tabelle ist beim Erstellen dieses Dokuments aus der App erzeugt worden. "
              "Dazu kommen über 300 automatische Tests, zum Beispiel ob Kräfte im Gleichgewicht sind."),
        ("table", [["Beispiel", "Soll", "App", "Abw. [%]", "Quelle"]] + rows(), (66, 17, 17, 15, 55)),
        ("p", "Ohne veröffentlichtes Vergleichsbeispiel sind: Stützwand als Ganzes, Unterfangung, Bohrpfahl, Auftrieb mit deutschen Beiwerten, hydraulischer Grundbruch und Bodennägel. Diese Module sind mit eigenen Handrechnungen und "
              "Gleichgewichtskontrollen geprüft. Die App schreibt das in jedem Ergebnis dazu."),
        # ------------------------------------------------------------------ 10
        ("h1", "10  Grenzen und offene Punkte"),
        ("p", "Die App ist ein Werkzeug für Vorentwurf, Plausibilität und Lernen. Sie ersetzt weder das Geotechnische Gutachten noch die Prüfung durch eine sachkundige Person."),
        ("h2", "Vor einer verbindlichen Verwendung mit dem Normtext vergleichen"),
        ("li", "DIN 4023:2023-02: Farben und Signaturen der Profile", "DIN 4017:2026-02: Die App rechnet nach der Ausgabe 2006-03", "DIN 1054: Änderungen nach 2010-12", "EAU: neuere Ausgaben als 2004 für die Tabellenwerte",
               "DWA-A 138-1:2024: Formeln und Beiwerte", "EA-Pfähle: Erfahrungswerte sind aus einem Programmhandbuch übernommen", "DIN EN 1997-2, Anhang D: andere Ableitungen aus der Drucksondierung"),
        ("h2", "Verfahren und ihre Grenzen, wie sie in der App stehen"),
        ("li", *limits()),
        ("h2", "Bewusst nicht enthalten"),
        ("p", "Dreidimensionale oder zeitabhängige Grundwasserströmung, Schadstofftransport, Dalben, Erschütterungen, Schlitzwandstabilität, Platten mit finiten Elementen, Bemessung von Beton und Stahl, Erdbeben, Pfahlgruppen und mehrfach gestützte Wände. "
              "Für solche Aufgaben braucht es Fachprogramme, deren Ergebnisse sich mit freien Mitteln nicht verlässlich prüfen lassen."),
        # ------------------------------------------------------------------ 11
        ("h1", "11  Formelzeichen", 130),
        ("table", [["Zeichen", "Bedeutung", "Einheit"], ["γ, γ'", "Wichte des Bodens über Wasser, unter Auftrieb", "kN/m³"], ["σ, σ', u", "totale Spannung, wirksame Spannung, Porenwasserdruck", "kN/m²"],
                   ["φ', c'", "Reibungswinkel, Kohäsion (Endzustand)", "°, kN/m²"], ["c_{u}", "undränierte Scherfestigkeit (Anfangszustand)", "kN/m²"], ["E_{s}, E_{v}", "Steifemodul, Verformungsmodul", "MN/m²"],
                   ["k_{f}", "Durchlässigkeitsbeiwert", "m/s"], ["K_{a}, K_{0}, K_{p}", "Beiwerte für aktiven Erddruck, Erdruhedruck, Erdwiderstand", "–"], ["δ", "Wandreibungswinkel oder Sohlreibungswinkel", "°"],
                   ["q_{c}, f_{s}", "Spitzenwiderstand, Mantelreibung der Drucksondierung", "MN/m², kN/m²"], ["E, R", "Einwirkung (Last), Widerstand", "kN, kN/m"], ["Index k, d", "charakteristischer Wert, Bemessungswert mit Sicherheit", ""],
                   ["μ", "Ausnutzungsgrad E_{d} / R_{d}, erfüllt bis 1", "–"], ["G, Q", "ständige und veränderliche Last", "kN"]], (30, 105, 30)),
        ("p", "Umrechnung: 1 MN/m² = 1000 kN/m² = 1 MPa = 10 bar. 10 kN entsprechen etwa der Gewichtskraft einer Tonne."),
        # ------------------------------------------------------------------ 12
        ("h1", "12  Quellen"),
        ("p", "Aufgeführt ist, was wirklich benutzt wurde, um Formeln zu übernehmen oder Ergebnisse zu vergleichen. Alle Quellen waren im Netz frei zugänglich. Normen, die nur dem Namen nach zugrunde liegen, stehen in den Kapiteln."),
        ("ref", [
            (1, "DIN 1054:2010-12 mit Änderungen A1 und A2, Teilsicherheitsbeiwerte: abgedruckt in Leseproben zu G. Möller, Geotechnik – Grundbau, Verlag Ernst & Sohn."),
            (2, "G. Möller: Geotechnik – Bodenmechanik, 2. Auflage 2013, Kapitel 1 (Leseprobe). https://application.wiley-vch.de/books/sample/3433029962_c01.pdf"),
            (3, "Empfehlungen des Arbeitsausschusses „Ufereinfassungen“, EAU 2004, Empfehlung E 9 (Leseprobe), Verlag Ernst & Sohn."),
            (4, "HTW Dresden, Übungen Grundbau und Bodenmechanik: Proctorversuch, Trägerbohlwand, Spundwand, Tiefe Gleitfuge. https://www.zaft.htw-dresden.de/grundbau/17_u_xcv2/17_u_xcv2l.pdf"),
            (5, "King Saud University, CE 481: Konsolidation; Triaxialversuch. https://faculty.ksu.edu.sa/sites/default/files/ce_481_shear_strength_3.pdf"),
            (6, "University of Basrah, Vorlesung Durchlässigkeit, Beispiele 7.1 und 7.2. https://un.uobasrah.edu.iq/lectures/17206.pdf"),
            (7, "DIN 18134, Plattendruckversuch. https://ha199.com/assets/documents/DIN-18134.pdf"),
            (8, "HMP, Protokoll eines Plattendruckversuchs. https://www.hmp-online.com/files/bilder/pdg_pro/hmp_pdgpro%20protokoll_de.pdf"),
            (9, "Pumpversuch Oude Korendijk (Kruseman und de Ridder, Analysis and Evaluation of Pumping Test Data), Daten und Vergleich mit AQTESOLV. https://ttim.readthedocs.io/en/stable/03pumpingtests/confined1_oude_korendijk.html"),
            (10, "The Groundwater Project: An Introduction to Hydraulic Testing in Hydrogeology. https://books.gw-project.org/an-introduction-to-hydraulic-testing-in-hydrogeology/chapter/methods-to-interpret-overdamped-slug-tests/"),
            (11, "P. K. Robertson: Guide to Cone Penetration Testing, 7. Auflage 2024. https://www.cpt-robertson.com/PublicationsPDF/CPT-Guide-7th-2024.pdf"),
            (12, "USDA NRCS: National Engineering Handbook, Part 633, Chapter 26, Gradation Design of Sand and Gravel Filters. https://irrigationtoolbox.com/NEH/Part633_SoilEngineering/NEHpart633ch26.pdf"),
            (13, "Dlubal, Knowledge Base 001990: Grundbruchwiderstand nach DIN 4017, Beispiel aus Beiblatt 1. https://www.dlubal.com/de/support-und-schulungen/support/knowledge-base/001990"),
            (14, "New Jersey Institute of Technology, CE 443: Settlement Example 1."),
            (15, "CEDD Hongkong: Port Works Design Manual, Part 3. https://www.cedd.gov.hk/filemanager/eng/content_100/p3a_d.pdf"),
            (16, "Civilserve: Handbuch GGU-AXPILE, Tabelle der Erfahrungswerte für Bohrpfähle nach EA-Pfähle. https://ggu-software.atlassian.net/wiki/spaces/Manuals/pages/279674882/GGU-AXPILE+manual"),
            (17, "Rocscience: RSPile, Laterally Loaded Piles Verification Manual; gemsoftware.ai: Validation, Example 2."),
            (18, "Seminar „Empfehlungen des Arbeitskreises Baugruben“, TU München 2006. https://www.cee.ed.tum.de/fileadmin/w00cbe/gbft/Tagungen/GS2006-EAB-Tagungsunterlagen.pdf"),
            (19, "BG BAU, Bausteine C 467 und C 468. https://www.bgbau.de/fileadmin/Medien-Objekte/Medien/Bausteine/c_468/c_468.pdf"),
            (20, "Bond und Harris: Decoding Eurocode 7, Beispiel 7.4. https://www.decodingeurocode7.com/downloads/"),
            (21, "Regierung von Schwaben: Leitung AUGUSTA, Unterlage 15.6, Berechnungen der Wasserhaltungen. https://www.regierung-schwaben.bayern.de/mam/service/planfestst/ev/2023/augusta/15.6_berechnungen_der_wasserhaltungen.pdf"),
            (22, "ACADS-Vergleichsbeispiele, abgedruckt im GeoStudio Slope Stability Verification Manual. https://files.seequent.com/GeoStudio/Manuals/Slope%20Stability%20Verification%20Manual.pdf"),
            (23, "mb news 2009, S548 Gabionenwand. https://v12.mbaec.de/fileadmin/documents/mb-news/2009/mb-news_06-09_S548.pdf"),
            (24, "DWA: Versickerungs-Expert, Handbuch 2025. https://de.dwa.de/files/_media/content/05_PUBLIKATIONEN/Software/Versickerungs-Expert/Handbuch_Versickerungsexpert_2025.pdf"),
            (25, "Stadt Templin, Regenwasserkonzept Herzfelde. https://www.templin.de/wp-content/uploads/2026/07/20260326_HL_RWB_Herzfelde_mit_Anlagen.pdf; Stadt Frankenthal, Erschließung Studernheim West; Stadt Freilassing, Mitterfeld; "
                 "LBM Rheinland-Pfalz, L 369."),
        ]),
    ]
