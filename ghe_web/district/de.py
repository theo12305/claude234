"""German texts of district heating (AGFW / EN 13941 terms). The key is the English text exactly as in the code."""

DE: dict[str, str] = {
    # start page and step
    ":material/local_fire_department: District heating": ":material/local_fire_department: Fernwärme",
    "District heating": "Fernwärme",
    "Also plan": "Zusätzlich planen",
    "A warm two-pipe network (flow and return) that delivers heat from a heat plant to the buildings. Pipe sizes, "
    "heat losses, linear heat density and pump power, calculated on their own.":
        "Ein warmes Zweileiternetz (Vor- und Rücklauf), das Wärme von einer Heizzentrale zu den Gebäuden liefert. "
        "Nennweiten, Wärmeverluste, Wärmeliniendichte und Pumpenleistung, für sich berechnet.",
    "Adds a separate step for a district heating network. The borehole and well results stay the same.":
        "Fügt einen eigenen Schritt für ein Fernwärmenetz hinzu. Die Ergebnisse der Sonden und Brunnen bleiben gleich.",
    "District heating network": "Fernwärmenetz",
    "A warm two-pipe network from a heat plant to the buildings. It is worked out on its own and does not change the "
    "borehole or well results.":
        "Ein warmes Zweileiternetz von einer Heizzentrale zu den Gebäuden. Es wird für sich berechnet und ändert die "
        "Ergebnisse der Sonden und Brunnen nicht.",
    "Remove the district heating step": "Schritt Fernwärme ausblenden",
    "Hides this step. The inputs stay in the project; tick the box on the start page to show it again.":
        "Blendet diesen Schritt aus. Die Eingaben bleiben im Projekt; mit dem Kästchen auf der Startseite wird er "
        "wieder angezeigt.",
    "Take over the building load of the Loads step ({peak:,.0f} kW, {mwh:,.0f} MWh/yr)":
        "Gebäudelast aus dem Schritt Lasten übernehmen ({peak:,.0f} kW, {mwh:,.0f} MWh/a)",
    # cards
    "Connected buildings": "Angeschlossene Gebäude",
    "Network": "Netz",
    "Two-pipe network: flow and return in separate plastic jacket pipes in one trench.":
        "Zweileiternetz: Vor- und Rücklauf in getrennten Kunststoffmantelrohren in einem Graben.",
    "Laying and soil": "Verlegung und Boden",
    "Hydraulics and insulation": "Hydraulik und Dämmung",
    # inputs
    "Number of house connections": "Anzahl der Hausanschlüsse",
    "Buildings connected to the network, each with its own house substation and connection pipe.":
        "An das Netz angeschlossene Gebäude, jedes mit eigener Hausübergabestation und Hausanschlussleitung.",
    "Peak heat load of the connected buildings": "Heizlast der angeschlossenen Gebäude",
    "Sum of the design heat loads of all buildings (space heating and hot water). The network is sized for this sum "
    "times the simultaneity factor.":
        "Summe der Norm-Heizlasten aller Gebäude (Raumheizung und Trinkwarmwasser). Das Netz wird für diese Summe mal "
        "dem Gleichzeitigkeitsfaktor ausgelegt.",
    "Annual heat demand of the connected buildings": "Jahreswärmebedarf der angeschlossenen Gebäude",
    "Heat delivered at the house substations per year, space heating and domestic hot water.":
        "An den Hausübergabestationen abgegebene Wärme pro Jahr, Raumheizung und Trinkwarmwasser.",
    "Route length of the distribution network": "Trassenlänge des Verteilnetzes",
    "Trench length of the main and branch lines, without the house connections. The tool treats it as one line with "
    "the connections spread evenly along it.":
        "Grabenlänge der Haupt- und Verteilleitungen, ohne Hausanschlüsse. Das Programm rechnet sie als eine Leitung, "
        "an der die Anschlüsse gleichmäßig verteilt sind.",
    "Length of each house connection": "Länge je Hausanschlussleitung",
    "Trench length from the distribution line to the house substation.":
        "Grabenlänge von der Verteilleitung bis zur Hausübergabestation.",
    "Flow temperature": "Vorlauftemperatur",
    "Design flow temperature at the network inlet. The heat losses are worked out with the design flow and return "
    "temperature all year, which is on the safe side for networks with a sliding flow temperature.":
        "Auslegungs-Vorlauftemperatur am Netzeinspeisepunkt. Die Wärmeverluste werden ganzjährig mit der Auslegungs-"
        "Vor- und Rücklauftemperatur berechnet; bei gleitender Vorlauftemperatur liegt das auf der sicheren Seite.",
    "Return temperature": "Rücklauftemperatur",
    "Design return temperature at the network inlet.": "Auslegungs-Rücklauftemperatur am Netzeinspeisepunkt.",
    "Insulation series": "Dämmserie",
    "Insulation series 1": "Dämmserie 1",
    "Insulation series 2": "Dämmserie 2",
    "Insulation series 3": "Dämmserie 3",
    "Plastic jacket pipe to EN 253 (steel service pipe, PUR insulation, PE jacket). A higher series has a thicker "
    "insulation and lower losses.":
        "Kunststoffmantelrohr nach EN 253 (Stahlmediumrohr, PUR-Dämmung, PE-Mantel). Eine höhere Serie hat eine "
        "dickere Dämmung und geringere Verluste.",
    "Depth of cover": "Überdeckung",
    "Soil above the top of the jacket pipes.": "Erdreich über dem Scheitel der Mantelrohre.",
    "Soil thermal conductivity": "Wärmeleitfähigkeit des Bodens",
    "Of the backfill and soil around the pipes; about 1.0 for dry sand, 1.5 to 2.0 for moist soil.":
        "Der Bettung und des Bodens um die Rohre; etwa 1,0 bei trockenem Sand, 1,5 bis 2,0 bei feuchtem Boden.",
    "Undisturbed soil temperature at pipe depth": "Ungestörte Bodentemperatur in Rohrtiefe",
    "Yearly mean, about the mean air temperature of the site.":
        "Jahresmittel, etwa die mittlere Lufttemperatur des Standorts.",
    "Thermal conductivity of the insulation": "Wärmeleitfähigkeit der Dämmung",
    "Aged PUR foam to EN 253: at most 0.029 W/(m·K); 0.027 is a common value.":
        "Gealterter PUR-Schaum nach EN 253: höchstens 0,029 W/(m·K); 0,027 ist ein üblicher Wert.",
    "Clear distance between the jacket pipes": "Lichter Abstand der Mantelrohre",
    "Between the flow and the return pipe in the trench.": "Zwischen Vor- und Rücklaufrohr im Graben.",
    "Maximum pressure gradient": "Maximales Druckgefälle",
    "Pipes are sized for at most this pressure loss per metre of pipe at the design flow. 100 to 200 Pa/m are usual "
    "for distribution lines.":
        "Die Rohre werden für höchstens diesen Druckverlust je Meter Rohr beim Auslegungsvolumenstrom bemessen. Für "
        "Verteilleitungen sind 100 bis 200 Pa/m üblich.",
    "Pa/m": "Pa/m",
    "Pipe roughness": "Rohrrauigkeit",
    "Absolute roughness of the steel service pipe.": "Absolute Rauigkeit des Stahlmediumrohrs.",
    "Allowance for fittings and valves": "Zuschlag für Einzelwiderstände",
    "Added to the pipe friction loss along the route.": "Wird auf den Rohrreibungsverlust entlang der Trasse aufgeschlagen.",
    "Pressure loss of the house substation": "Druckverlust der Hausübergabestation",
    "Heat exchanger, control valve and meter at the furthest building, incl. the differential pressure the control "
    "valve needs.":
        "Wärmeübertrager, Regelventil und Wärmezähler am entferntesten Gebäude, einschließlich des Differenzdrucks, "
        "den das Regelventil braucht.",
    "bar": "bar",
    "Pressure loss in the heat plant": "Druckverlust in der Heizzentrale",
    "Heat generator, header and valves at the network inlet.": "Wärmeerzeuger, Verteiler und Armaturen am Netzeinspeisepunkt.",
    "Pump efficiency": "Pumpenwirkungsgrad",
    "Wire-to-water efficiency of the network pump at the design point.":
        "Gesamtwirkungsgrad der Netzpumpe im Auslegungspunkt.",
    # input checks and notes
    "The flow temperature has to be at least 10 K above the return temperature.":
        "Die Vorlauftemperatur muss mindestens 10 K über der Rücklauftemperatur liegen.",
    "The return temperature has to be above the soil temperature.":
        "Die Rücklauftemperatur muss über der Bodentemperatur liegen.",
    "Below about 65 °C flow temperature, domestic hot water to DVGW W 551 (60 °C at the storage outlet) usually needs "
    "reheating in the house.":
        "Unter etwa 65 °C Vorlauftemperatur braucht Trinkwarmwasser nach DVGW W 551 (60 °C am Speicheraustritt) meist "
        "eine Nacherwärmung im Haus.",
    "Heat losses are {x:.0f} % of the heat fed in. Usual are 10 to 20 %; consider a higher insulation series, a lower "
    "flow temperature or a shorter route.":
        "Die Wärmeverluste betragen {x:.0f} % der eingespeisten Wärme. Üblich sind 10 bis 20 %; prüfen Sie eine höhere "
        "Dämmserie, eine niedrigere Vorlauftemperatur oder eine kürzere Trasse.",
    "Heat losses are {x:.0f} % of the heat fed in.": "Die Wärmeverluste betragen {x:.0f} % der eingespeisten Wärme.",
    "The linear heat density is {x:.2f} MWh/(m·yr). German funding for heat networks has asked for at least 0.5 "
    "MWh/(m·yr).":
        "Die Wärmeliniendichte beträgt {x:.2f} MWh/(m·a). Förderprogramme für Wärmenetze in Deutschland haben "
        "mindestens 0,5 MWh/(m·a) verlangt.",
    "Even DN 300 exceeds the maximum pressure gradient at the inlet. Split the network or raise the temperature "
    "difference.":
        "Selbst DN 300 überschreitet am Einspeisepunkt das maximale Druckgefälle. Teilen Sie das Netz oder erhöhen Sie "
        "die Temperaturspreizung.",
    "Annual demand and peak load give {x:,.0f} full-load hours; 1,500 to 2,500 are usual for residential buildings "
    "with hot water. Check both values.":
        "Jahreswärmebedarf und Heizlast ergeben {x:,.0f} Vollbenutzungsstunden; 1.500 bis 2.500 sind für Wohngebäude "
        "mit Trinkwarmwasser üblich. Prüfen Sie beide Werte.",
    # drawings
    "Flow": "Vorlauf",
    "Return": "Rücklauf",
    "DN {dn} at the inlet, jacket {d:.0f} mm": "DN {dn} am Einspeisepunkt, Mantel {d:.0f} mm",
    "Soil {k:.1f} W/(m·K), {tg:.1f} °C": "Boden {k:.1f} W/(m·K), {tg:.1f} °C",
    "Plant": "Zentrale",
    "{n} house connections, {route:,.0f} m route + {service:,.0f} m connections":
        "{n} Hausanschlüsse, {route:,.0f} m Trasse + {service:,.0f} m Hausanschlussleitungen",
    # results
    "District heating result": "Ergebnis Fernwärme",
    "Pipe at the network inlet": "Rohr am Netzeinspeisepunkt",
    "{q:,.0f} kW design load at the inlet (simultaneity factor {g:.2f}), {loss:.0f} % heat losses":
        "{q:,.0f} kW Auslegungsleistung am Einspeisepunkt (Gleichzeitigkeitsfaktor {g:.2f}), {loss:.0f} % "
        "Wärmeverluste",
    "Heat fed into the network": "Netzeinspeisung",
    "demand {d:,.0f} + losses {l:,.0f} MWh/yr": "Bedarf {d:,.0f} + Verluste {l:,.0f} MWh/a",
    "Heat losses": "Wärmeverluste",
    "{w:,.1f} W per metre of trench on average": "im Mittel {w:,.1f} W je Meter Graben",
    "Linear heat density [MWh/(m·yr)]": "Wärmeliniendichte [MWh/(m·a)]",
    "Same pipes and return temperature; the dashed line is the flow temperature entered.":
        "Gleiche Rohre und Rücklauftemperatur; die gestrichelte Linie ist die eingegebene Vorlauftemperatur.",
    "over {m:,.0f} m of trench, house connections included": "über {m:,.0f} m Graben, Hausanschlüsse eingeschlossen",
    "Design flow rate": "Auslegungsvolumenstrom",
    "at {dt:.0f} K temperature difference": "bei {dt:.0f} K Temperaturspreizung",
    "Pump head": "Förderhöhe der Netzpumpe",
    "furthest building, flow and return": "entferntestes Gebäude, Vor- und Rücklauf",
    "Pump power": "Pumpenleistung",
    "electric, at the design point": "elektrisch, im Auslegungspunkt",
    "Pipes": "Rohre",
    "Consecutive segments with the same pipe are joined into one line. The values are the largest of the joined "
    "segments.":
        "Aufeinanderfolgende Abschnitte mit gleichem Rohr sind zu einer Zeile zusammengefasst. Die Werte sind die "
        "größten der zusammengefassten Abschnitte.",
    "Line": "Leitung",
    "Segments": "Abschnitte",
    "DN": "DN",
    "Jacket [mm]": "Mantel [mm]",
    "Connections": "Anschlüsse",
    "Design load [kW]": "Auslegungsleistung [kW]",
    "Flow rate [m³/h]": "Volumenstrom [m³/h]",
    "Velocity [m/s]": "Geschwindigkeit [m/s]",
    "Pressure gradient [Pa/m]": "Druckgefälle [Pa/m]",
    "Heat loss [W/m]": "Wärmeverlust [W/m]",
    "Distribution line": "Verteilleitung",
    "House connection": "Hausanschlussleitung",
    "Flow temperature [°C]": "Vorlauftemperatur [°C]",
    "Heat losses [% of the heat fed in]": "Wärmeverluste [% der Einspeisung]",
    "Heat losses [%]": "Wärmeverluste [%]",
    "Heat losses [MWh/yr]": "Wärmeverluste [MWh/a]",
    "Heat losses over the flow temperature": "Wärmeverluste über der Vorlauftemperatur",
    "Pipe table (CSV)": "Rohrtabelle (CSV)",
    "Calculated on its own, apart from the borehole and well sizing. The route is taken as one line with the house "
    "connections spread evenly along it; the simultaneity factor follows Winter et al. (2001), the heat losses EN "
    "13941-1 for two single pipes in one trench, the pipes EN 253 with steel service pipes. Heat losses use the "
    "design flow and return temperature all year. No costs.":
        "Für sich berechnet, getrennt von der Auslegung der Sonden und Brunnen. Die Trasse wird als eine Leitung mit "
        "gleichmäßig verteilten Hausanschlüssen gerechnet; der Gleichzeitigkeitsfaktor folgt Winter et al. (2001), die "
        "Wärmeverluste EN 13941-1 für zwei Einzelrohre in einem Graben, die Rohre EN 253 mit Stahlmediumrohr. Die "
        "Wärmeverluste gelten ganzjährig für die Auslegungs-Vor- und Rücklauftemperatur. Ohne Kosten.",
}
