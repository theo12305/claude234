"""English texts of the laboratory trials and of the calculation modules beside footing, slope, wall and pile. Same rules as
en.py; i18n.py joins both."""

EN = {
    # laboratory trials
    "Rahmenscherversuch": "Direct shear test", "Proctorversuch": "Proctor test", "Kompressionsversuch": "Oedometer test", "Dichte": "Density",
    "Korndichte": "Particle density", "Glühverlust": "Loss on ignition",
    "Einaxialer Druckversuch": "Unconfined compression test", "Korndichte ρs": "Particle density ρs", "Setzung [mm]": "Settlement [mm]",
    "Anfangshöhe": "Initial height", "Es von σ'": "Es from σ'", "Es bis σ'": "Es to σ'", "Trockendichte ρd": "Dry density ρd", "Volumen": "Volume",
    "Feuchtmasse": "Moist mass", "ρd lockerste Lagerung": "ρd loosest state", "ρd dichteste Lagerung": "ρd densest state", "Proctordichte": "Proctor density",
    "Behälter [g]": "Container [g]", "Behälter + feucht [g]": "Container + moist [g]", "Behälter + trocken [g]": "Container + dry [g]",
    "Pyknometer [g]": "Pycnometer [g]", "+ Probe trocken [g]": "+ dry sample [g]", "+ Probe + Wasser [g]": "+ sample + water [g]",
    "nur mit Wasser [g]": "water only [g]", "Dichte des Wassers": "Density of water", "Tiegel [g]": "Crucible [g]", "Tiegel + trocken [g]": "Crucible + dry [g]",
    "Tiegel + geglüht [g]": "Crucible + ignited [g]", "Stauchung [mm]": "Shortening [mm]", "Kraft [N]": "Force [N]", "Probenhöhe": "Specimen height",
    "Durchmesser": "Diameter", "Grenzdehnung": "Strain limit",
    "Auch gebundenes Wasser und Kalk verlieren beim Glühen Masse: Der Glühverlust überschätzt den organischen Anteil, vor allem bei Ton.":
        "Bound water and lime also lose mass on ignition: the loss on ignition overestimates the organic content, above all in clay.",
    "Aus den Messwerten lässt sich kein Steifemodul berechnen.": "No modulus can be calculated from the readings.",
    "Ausgleichskurve durch die Punkte": "smooth curve through the points",
    "Auswertung nach": "Evaluated after",
    "Belastung": "Loading", "Entlastung": "Unloading", "Ent-/Wiederbelastung": "unloading/reloading",
    "Bohrung und Tiefe wählen, um die Werte in eine Schicht zu übernehmen.": "Choose borehole and depth to hand the values to a layer.",
    "Bruch": "Failure", "Bruchgerade durch kleinste Fehlerquadrate": "Failure line by least squares",
    "Der Restscherwinkel ist größer als der Winkel im Bruch: Messwerte prüfen.": "The residual angle is greater than the angle at failure: check the readings.",
    "Der Versuch endet vor dem Bruch: Die Festigkeit ist mindestens so groß.": "The test ends before failure: the strength is at least this high.",
    "Der Versuchswert ersetzt den bisherigen Kennwert. Der charakteristische Wert ist meist vorsichtiger zu wählen; bestätigen unter Schichten & Kennwerte.":
        "The test value replaces the present parameter. The characteristic value is usually chosen more cautiously; confirm it under Layers & parameters.",
    "Der gewünschte Spannungsbereich liegt außerhalb der Erstbelastung ({a:.0f} bis {b:.0f} kN/m²).":
        "The chosen stress range lies outside the first loading ({a:.0f} to {b:.0f} kN/m²).",
    "Dichte des Wassers prüfen (0,95 bis 1,00 g/cm³).": "Check the density of water (0.95 to 1.00 g/cm³).",
    "Dichte und Wichte": "Density and unit weight", "Die Anfangshöhe fehlt.": "The initial height is missing.",
    "Die Ausgleichsgerade hätte eine negative Kohäsion: Sie wurde durch den Ursprung gelegt.":
        "The fitted line would have a negative cohesion: it was drawn through the origin.",
    "Die Dichte ist ungewöhnlich: Volumen in cm³ und Masse in g prüfen.": "The density is unusual: check volume in cm³ and mass in g.",
    "Die Dichte liegt außerhalb von lockerster und dichtester Lagerung: Versuche prüfen.":
        "The density lies outside the loosest and densest state: check the tests.",
    "Die Einzelwerte weichen stark voneinander ab: Versuch wiederholen.": "The single values differ strongly: repeat the test.",
    "Die Korndichte muss größer als die Trockendichte sein.": "The particle density must be greater than the dry density.",
    "Die Normalspannungen müssen sich unterscheiden.": "The normal stresses must differ.",
    "Die Punkte streuen stark um die Gerade: Versuche prüfen.": "The points scatter strongly around the line: check the tests.",
    "Die Scherspannung muss mit der Normalspannung zunehmen.": "The shear stress must increase with the normal stress.",
    "Die Sättigung liegt über 100 %: Volumen, Wassergehalt oder Korndichte prüfen.": "The saturation exceeds 100 %: check volume, water content or particle density.",
    "Die höchste Trockendichte liegt am Rand der Messreihe: Das Optimum ist nicht erfasst.":
        "The highest dry density is at the end of the series: the optimum is not covered.",
    "Druck-Porenzahl-Linie": "Void ratio curve", "Druck-Setzungs-Linie": "Compression curve", "Einaxiale Druckfestigkeit": "Unconfined compressive strength",
    "Eine Parabel ergäbe das Optimum bei {w:.1f} %. Der Unterschied ist groß: Kurve ansehen, eventuell Punkte ergänzen.":
        "A parabola would give the optimum at {w:.1f} %. The difference is large: look at the curve, possibly add points.",
    "Ergebnis": "Result",
    "Ergebnis des Versuchs, kein charakteristischer Wert. Gültig im untersuchten Spannungsbereich {a:.0f} bis {b:.0f} kN/m².":
        "Result of the test, not a characteristic value. Valid in the tested stress range of {a:.0f} to {b:.0f} kN/m².",
    "Ergebnis des Versuchs, kein charakteristischer Wert. Probenstörung macht den Boden im Versuch meist weicher.":
        "Result of the test, not a characteristic value. Sample disturbance usually makes the soil softer in the test.",
    "Höhe zu Durchmesser = {v:.1f}: Üblich ist etwa 2.": "Height to diameter = {v:.1f}: about 2 is usual.",
    "Höhe, Durchmesser und Grenzdehnung eingeben.": "Enter height, diameter and strain limit.",
    "Kein Messwert bis zur Grenzdehnung.": "No reading up to the strain limit.",
    "Kennwerte übernommen.": "Parameters taken over.", "Körnung, Zustandsgrenzen": "Grading, Atterberg limits", "Laststufe [kN/m²]": "Load step [kN/m²]",
    "Lockerste und dichteste Lagerung prüfen.": "Check the loosest and densest state.",
    "Messwerte in die Tabelle eingeben oder aus einer Tabellenkalkulation einfügen.": "Enter readings in the table or paste them from a spreadsheet.",
    "Mindestens drei Punkte mit verschiedenen Wassergehalten eingeben.": "Enter at least three points with different water contents.",
    "Mindestens {n} vollständige Zeilen eingeben.": "Enter at least {n} complete rows.", "Mittelwert": "Mean value",
    "Nach Norm sind mindestens fünf Versuchspunkte üblich.": "At least five points are usual under the standard.",
    "Noch kein Versuch dieser Art.": "No test of this kind yet.",
    "Nur zwei Versuche: Die Streuung ist nicht erkennbar. Üblich sind mindestens drei.": "Only two tests: the scatter cannot be seen. At least three are usual.",
    "Optimum": "Optimum", "Probe aus {name}, {z:.2f} m unter Gelände": "Sample from {name}, {z:.2f} m below ground",
    "Punkte rechts der Sättigungslinie (w = {w} %) sind nicht möglich: Messwerte oder Korndichte prüfen.":
        "Points to the right of the saturation line (w = {w} %) are not possible: check readings or particle density.",
    "Restscherfestigkeit": "Residual shear strength", "Scherparameter": "Shear parameters", "Spannungen müssen positiv sein.": "Stresses must be positive.",
    "Spannungen und Setzungen prüfen.": "Check stresses and settlements.", "Stauchung und Kraft prüfen.": "Check shortening and force.",
    "Steifemodul [MN/m²]": "Constrained modulus [MN/m²]", "Steifemodul der letzten Laststufe": "Constrained modulus of the last load step",
    "Steifemodul im gewählten Spannungsbereich": "Constrained modulus in the chosen stress range",
    "Steifemodul je Stufe, bezogen auf die Anfangshöhe": "Constrained modulus per step, related to the initial height",
    "Stufe {a:.0f} auf {b:.0f} kN/m²: Die Setzung passt nicht zur Richtung der Belastung.":
        "Step {a:.0f} to {b:.0f} kN/m²: the settlement does not match the direction of loading.",
    "Ungewöhnliche Korndichte: Massen prüfen. Üblich sind 2,60 bis 2,80 g/cm³, bei organischem Boden weniger.":
        "Unusual particle density: check the masses. 2.60 to 2.80 g/cm³ are usual, less for organic soil.",
    "Vergleich: Parabel": "Comparison: parabola", "Versuch": "Test", "Versuch als PDF": "Test as PDF", "Versuch hinzufügen": "Add test", "Versuchsart": "Kind of test",
    "Versuchspunkte": "Test points", "Volumen, Feuchtmasse und Wassergehalt eingeben.": "Enter volume, moist mass and water content.",
    "Wassergehalt": "Water content", "Wassergehalt in % und Dichte in g/cm³ prüfen.": "Check water content in % and density in g/cm³.",
    "Zeile {i}: Es muss gelten: Behälter < trocken ≤ feucht.": "Row {i}: container < dry ≤ moist must hold.",
    "Zeile {i}: Es muss gelten: Tiegel < geglüht ≤ trocken.": "Row {i}: crucible < ignited ≤ dry must hold.",
    "Zeile {i}: Massen prüfen.": "Row {i}: check the masses.",
    "beim größten Wert von σ, höchstens {v:.0f} %": "at the greatest σ, at most {v:.0f} %",
    "cu = qu / 2 gilt nur für wassergesättigten bindigen Boden im undränierten Zustand.": "cu = qu / 2 holds only for saturated cohesive soil in the undrained state.",
    "letzte Stufe der Erstbelastung, Δe / Δ lg σ'": "last step of the first loading, Δe / Δ log σ'", "ohne Entnahmestelle": "no sampling place given",
    "{keys} in die Schicht „{name}“ übernehmen": "Use {keys} for the layer “{name}”", "ρd eingegeben": "ρd entered", "ρd im Feld": "ρd in the field",
    "Proctorversuch: w_Pr [%]": "Proctor test: w_Pr [%]", "Proctorversuch: ρ_Pr [g/cm³]": "Proctor test: ρ_Pr [g/cm³]",
    # frame
    "Mit veröffentlichtem Beispiel geprüft: {source}.": "Checked against a published example: {source}.",
    "Nur eigene Kontrolle: Für dieses Modul ist kein veröffentlichtes Zahlenbeispiel verglichen.":
        "Own checks only: no published worked example has been compared for this module.",
    "Modul": "Module", "Gründung": "Foundation", "Baugrube": "Excavation", "Böschung & Stützwand": "Slope & retaining wall",
    "{z:.2f} m u. GOK": "{z:.2f} m b.g.l.", "{z:.2f} m über GOK": "{z:.2f} m above ground",
    # uplift
    "Abhilfe: Druckspiegel durch Entspannungsbrunnen auf mindestens {z:.2f} m unter Gelände absenken, weniger tief ausheben oder unter Wasser ausheben.":
        "Remedy: lower the confined level with relief wells to at least {z:.2f} m below ground, excavate less deep, or excavate under water.",
    "Abhilfe: dickere Sohle, Sporn mit Bodenauflast, Zugpfähle oder Flutung. Zugpfähle brauchen einen eigenen Nachweis.":
        "Remedy: thicker base slab, toe loaded by soil, tension piles or flooding. Tension piles need their own verification.",
    "Anpassungsfaktor η": "Adjustment factor η", "Aufschwimmen der dichten Schicht (UPL)": "Uplift of the low-permeability layer (UPL)",
    "Aufschwimmen des Bauwerks (UPL)": "Uplift of the structure (UPL)", "Auftrieb der Baugrubensohle": "Uplift of the excavation base",
    "Auftrieb des Bauwerks": "Uplift of the structure", "Auftrieb eines Kellers, britische Beiwerte: μ": "Uplift of a basement, UK factors: μ",
    "Auftrieb: DIN 1054, Grenzzustand UPL.": "Uplift: DIN 1054, limit state UPL.", "Baugrubensohle": "Excavation base",
    "Baugrubensohle; Unterkante dichte Schicht": "Excavation base; underside of low-permeability layer",
    "Bauwerk im Grundwasser": "Structure in groundwater", "Bauwerkssohle": "Base of structure", "Breite": "Width",
    "DIN 1054: 0,80 für BS-P und BS-T, 0,90 für BS-A": "DIN 1054: 0.80 for BS-P and BS-T, 0.90 for BS-A",
    "Der Bauzustand ohne Aufbau und Einbauten ist oft maßgebend: das Gewicht dieses Zustands eingeben.":
        "The construction stage without superstructure and fittings often governs: enter the weight of that stage.",
    "Der Druckspiegel im unteren Grundwasserleiter kann höher liegen als das freie Grundwasser: mit einer Messstelle in dieser Schicht prüfen.":
        "The confined level in the lower aquifer can be higher than the free groundwater: check with a standpipe in that layer.",
    "Dichte Schicht unter der Baugrube": "Low-permeability layer below the excavation",
    "Die Baugrubensohle muss über der Unterkante der dichten Schicht liegen.": "The excavation base must be above the underside of the low-permeability layer.",
    "Die Erkundung reicht nicht bis zur Bauwerkssohle.": "The exploration does not reach the base of the structure.",
    "Die Erkundung reicht nicht bis zur Unterkante der dichten Schicht.": "The exploration does not reach the underside of the low-permeability layer.",
    "Druckhöhe des Wassers unter der dichten Schicht. Vorgeschlagen ist der Bemessungswasserstand; negative Werte liegen über Gelände.":
        "Pressure level of the water below the low-permeability layer. The design water level is proposed; negative values are above ground.",
    "Druckspiegel": "Confined level", "Einwirkung: Wasserdruck von unten": "Action: water pressure from below", "Fehlendes Gewicht": "Missing weight",
    "Gewicht über der Unterkante": "Weight above the underside", "Grundriss": "Plan", "Haltende Kräfte": "Holding forces",
    "Kleinstes ständiges Gewicht": "Smallest permanent weight", "Nachweis für": "Verification for", "Ohne Grundwasser gibt es keinen Auftrieb.": "Without groundwater there is no uplift.",
    "Ohne Wandreibung und Scherfestigkeit der Schicht gerechnet, also für eine breite Baugrube.":
        "Calculated without wall friction and shear strength of the layer, that is for a wide excavation.",
    "Schichtgrenze, an der das gespannte Grundwasser von unten drückt": "Layer boundary on which the confined water presses from below",
    "Unter der Baugrubensohle liegt keine erkundete Schichtgrenze.": "There is no explored layer boundary below the excavation base.",
    "Unterkante dichte Schicht": "Underside of low-permeability layer", "Wandreibung ansetzen": "Use wall friction",
    "Wandreibung aus aktivem Erddruck mit δ = 2/3 φ'. Sie darf nur angesetzt werden, wenn der Boden dauerhaft gegen die Wand drückt.":
        "Wall friction from active earth pressure with δ = 2/3 φ'. It may only be used if the soil presses against the wall permanently.",
    "Wasser in der Baugrube": "Water in the excavation", "Wasserhöhe über der Sohle, zum Beispiel bei Unterwasseraushub": "Water depth above the base, for example when excavating under water",
    "Zulässige Aushubtiefe": "Allowable excavation depth", "Zulässiger Druckspiegel": "Allowable confined level", "Zulässiger Wasserstand": "Allowable water level",
    "bis μ = 1": "up to μ = 1", "fehlendes Gewicht": "missing weight", "höchster Druckspiegel mit μ = 1": "highest confined level with μ = 1",
    "höchster Wasserstand mit μ = 1": "highest water level with μ = 1", "im ungünstigsten Zustand, meist im Bauzustand": "in the most unfavourable stage, usually during construction",
    "kleinstes ständiges Gewicht, eingegeben": "smallest permanent weight, entered", "tiefster Aushub mit μ = 1": "deepest excavation with μ = 1",
    "zulässige Aushubtiefe": "allowable excavation depth", "zulässiger Druckspiegel": "allowable confined level", "μ = 1, unter Gelände": "μ = 1, below ground",
    "„{name}“ ist nicht bindig: Der Nachweis setzt eine dichte Schicht über der gewählten Unterkante voraus.":
        "“{name}” is not cohesive: the verification requires a low-permeability layer above the chosen underside.",
}
