"""English text of the readme: the same blocks as text_de.py in the same order. Labels in ``v(...)`` stay German, they are the keys of the app's texts."""
from __future__ import annotations

WORDS = {
    "title": ["What the app calculates, why it is so", "and where it comes from"], "date": "As of 23 December 2026   ·   https://teotec.streamlit.app", "meta": "Baugrund & Co.: physics and sources",
    "foot": "Baugrund & Co.  ·  Physics and sources  ·  As of 23 Dec 2026", "toc": "Contents", "example": "Example from the app", "care": "Take care", "src": "Sources",
    "intro": ["This document explains every function of the app: the picture of the ground behind it, how that becomes a formula, what the result means and where the method ends. "
              "It assumes geological knowledge, but no experience with design checks.",
              "**How the chapters are built.** First comes the process in the ground, then the formula, then an example with numbers. The examples come from the example project of the app. "
              "Anyone who taps “Open example project” there finds the same numbers.",
              "**If time is short,** read chapter 1. The five basic ideas there carry everything else. After that, the chapter on the module in use is enough.",
              "**Honest about the sources:** The texts of the DIN standards, of DWA-A 138-1 and of EA-Pfähle were not available, they are sold for a fee. Where the app calculates “to DIN …”, the formulas come from technical literature and "
              "published calculations. Chapter 9 shows what each module was compared with, chapter 10 the open points."],
}


def blocks(v) -> list:
    from benchtable import limits, rows
    return [
        # ------------------------------------------------------------------ 1
        ("h1", "1  Five basic ideas"),
        ("h2", "1.1  Effective stress: what the grains really feel"),
        ("p", "At every depth the soil carries the weight of the layers above. Below the groundwater level the pore water takes a part of it, because it pushes in all directions, also upwards. "
              "Only the rest is passed on from grain to grain. This rest is called **effective stress**. Strength and settlement depend on it, not on the total weight."),
        ("f", "σ' = σ − u          u = γ_{w} · h_{w}", "σ total stress from the weight of all layers · u pore water pressure · γ_{w} = 10 kN/m³ unit weight of water · h_{w} height of the water column. Unit kN/m², about 1/100 kg/cm²."),
        ("fig", "stress", "Stresses in sand with groundwater at 3 m depth. At 8 m depth the load is 154 kN/m², of which the water carries 50. The grains feel 104 kN/m².", 150),
        ("p", "In practice the app uses the unit weight γ above the water (sand about 17 to 19 kN/m³) and the **submerged unit weight** γ' below it (about 9 to 11 kN/m³). When the groundwater level falls, "
              "σ' rises in all the soil below. That is why the ground settles during dewatering although no load is added."),
        ("h2", "1.2  Shear strength: friction, cohesion and the question of time"),
        ("p", "Soil hardly ever fails because grains are crushed. It fails because a body slides off along a surface. The resistance on this surface has two parts: **friction**, which grows with the effective "
              "stress, and **cohesion**, which is there even without a load on top."),
        ("f", "τ_{f} = c' + σ' · tan φ'", "τ_{f} largest shear stress the soil can take · φ' friction angle · c' cohesion (failure criterion of Mohr and Coulomb)"),
        ("fig", "mohr", "Mohr-Coulomb failure line. The red line shows a water-saturated clay under fast loading instead.", 145),
        ("p", "In **clay**, time matters as well. If it is loaded quickly, the water cannot escape. The pore water carries the added load at first, σ' stays the same and so does the strength. It is then called "
              "**undrained shear strength c_{u}** and depends only on the state of the clay. Over months and years the water drains, σ' rises, and the values φ' and c' apply."),
        ("p", "That is why the app checks both states in cohesive layers: the **initial state** (c_{u}, shortly after construction) and the **final state** (φ', c'). The less favourable one counts. Sand and gravel drain at once, "
              "they only have φ' and c'."),
        ("h2", "1.3  Stiffness: why ground settles"),
        ("p", "Under load the grains move closer together and the pore volume shrinks. Because the soil cannot move sideways, its stiffness is described by the **oedometer modulus E_{s}**. It says "
              "how much stress is needed to compress a layer by a given share."),
        ("f", "s = Δσ · h / E_{s}", "s compression of the layer · Δσ added stress · h layer thickness. Example: 50 kN/m² on 2 m of clay with E_{s} = 5 MN/m² gives 50 · 2 / 5000 = 0.02 m = 2 cm."),
        ("p", "E_{s} is not a fixed number. Soil gets stiffer as the stress grows. The app can include this with the power law of the EAU: E_{s} = v_{e} · 100 · (σ / 100)^{we}, all in kN/m². "
              "Orders of magnitude: peat below 1, soft clay 1 to 3, stiff clay 5 to 10, sand 20 to 80, dense gravel above 100 MN/m²."),
        ("h2", "1.4  Permeability: Darcy's law"),
        ("f", "v = k_{f} · i          i = Δh / L", "v Darcy velocity (amount of water per area and time) · k_{f} coefficient of permeability in m/s · i hydraulic gradient, the head loss Δh along the flow path L"),
        ("p", "k_{f} spans about ten powers of ten, from 10^{-2} m/s in gravel to below 10^{-10} m/s in clay. No other parameter is as uncertain. When k_{f} is part of a calculation, the result is an "
              "order of magnitude, not an exact number. Flowing water also drags on the grains. This **seepage force** i · γ_{w} per cubic metre is the cause of hydraulic heave (chapter 6.4)."),
        ("h2", "1.5  Safety: what the utilisation μ means"),
        ("p", "Eurocode 7 puts the safety on both sides. Loads are increased by a partial factor, resistances are divided by one. Then the two are compared."),
        ("fig", "safety", "The check is fulfilled when the increased load stays below the reduced resistance.", 150),
        ("f", "μ = E_{d} / R_{d} ≤ 1", "μ = 0.70 means that 70 % of the permitted resistance is used. μ = 1.10 means 10 % too much. It does not mean that the structure fails at once."),
        ("p", "The starting point is **characteristic values** (index k). That is a cautious mean for the zone that takes part in the failure, not the smallest laboratory value. The factors depend on the "
              "**design situation**: BS-P persistent (finished structure), BS-T transient (excavation), BS-A accidental (accident, extreme flood)."),
        ("table", v.factors(["Factor", "BS-P", "BS-T", "BS-A", "used for"],
                            ["permanent load γ_{G}", "variable load γ_{Q}", "bearing capacity, passive pressure γ_{R,v}", "sliding γ_{R,h}", "bored pile γ_{t}", "soil in slopes γ_{φ}, γ_{c}", "uplift, destabilising", "uplift, stabilising",
                             "seepage force, unfavourable soil γ_{H}"],
                            ["footing, wall, pile", "footing, wall, pile", "resistance of the soil", "resistance at the base", "shaft and base", "tan φ' and c' are divided", "water pressure from below", "self-weight",
                             "hydraulic heave"]), (50, 14, 14, 14, 44)),
        ("src", "Basics: common textbook knowledge of soil mechanics (Terzaghi, Mohr-Coulomb, Darcy). Partial factors: DIN 1054:2010-12, tables A 2.1 to A 2.3, read from published excerpts [1]. "
                "Later amendments of the standard have not been compared."),
        # ------------------------------------------------------------------ 2
        ("h1", "2  From the borehole to the ground model"),
        ("h2", "2.1  Borehole profiles modelled on DIN 4023"),
        ("p", "The app reads layers as short forms (“fS,u'”), as text (“Fine sand, slightly silty”, in English or German) or in the newer notation of DIN EN ISO 14688-1 (“siFSa”). It reports parts it does not understand "
              "instead of dropping them. The main component sets colour and pattern, the secondary components follow it: apostrophe for slightly (below 15 %), no mark for 15 to 30 %, asterisk for very (above 30 %)."),
        ("fig", "profile", "Profile BK1 of the example project with levels, short forms, soil groups, samples and groundwater.", 120, 140),
        ("care", "Colours and patterns follow the well-known colour scheme, but they are the app's own drawings. The edition DIN 4023:2023-02 was not available. Please compare before any official use."),
        ("src", "Short forms, colour names and rules: Möller, Geotechnik – Bodenmechanik, chapter 1 [2]. Soil groups: DIN 18196 after the same literature."),
        ("h2", "2.2  Matching the layers of different boreholes"),
        ("p", "In geology this is the correlation of boreholes. The app suggests it: It compares two boreholes at a time from top to bottom and looks for the match in which soil type, soil group and state fit best, "
              "**without changing the order**. Soft and organic layers are never merged with load-bearing ones. The algorithm (Needleman-Wunsch) comes from biology, where it is used to compare gene sequences. "
              "The problem is the same: laying two sequences with gaps on top of each other as well as possible."),
        ("p", "The suggestion knows nothing about genesis. Whether two clays really are the same deposit is a human decision. Every match can be changed."),
        ("h2", "2.3  Cross-section and 3D model"),
        ("p", "Between the boreholes there is only assumption. The app connects the boreholes into a triangular mesh (Delaunay) and interpolates every layer base **linearly** in it, like a stretched cloth. "
              "This has two advantages: The model is exact at every borehole, and layers can never cross each other. Outside the outer boreholes the model makes no statement."),
        ("fig", "section", "Cross-section A–A' through the example project.", 150, 120),
        ("p", "Where a borehole did not reach a layer base, the app estimates it from the neighbouring boreholes, weighted by distance, and marks it. A layer that is missing in a borehole pinches out towards it."),
        ("care", "The model does not know faults, channels, lenses or folds. There is a good test below the 3D model: The app leaves out each inner borehole once and shows by how much the model would have missed it. "
                 "Large deviations mean that a borehole or a geological idea is missing here."),
        ("p", "**IFC export:** The model can be taken into BIM programs as an IFC4 file, every layer as a closed body with its parameters, every borehole as a cylinder. The file passed the free checking program "
              "ifcopenshell without errors, and the volumes agree with the app."),
        ("src", "Triangular mesh and linear interpolation: standard methods of geometry, own implementation. Tested on 60 random ground models for bodies without overlaps and exact hits at the boreholes."),
        ("h2", "2.4  Typical parameters for every soil type"),
        ("p", "For every soil group the app suggests parameters from table E 9-1 of the EAU 2004 (recommendations of the German committee for waterfront structures). These are empirical values for preliminary designs. "
              "From each range the app takes the **cautious end**. If density or consistency has not been proven, only the values for loose or soft apply, as the table demands."),
        ("table", v.typical(["Soil", "State", "γ / γ' [kN/m³]", "φ' [°]", "c' [kN/m²]", "c_{u} [kN/m²]", "E_{s} at 100 kN/m² [MN/m²]", "k_{f} [m/s]"]), (17, 24, 22, 17, 17, 20, 28, 34)),
        ("care", "Table values are a starting point, not a result. The app warns in every calculation as long as parameters are not confirmed. Confirmed means backed by tests, soundings or local experience. "
                 "For peat and organic mud there are no strength values on purpose, only the laboratory helps there."),
        ("src", "EAU 2004, recommendation E 9, table E 9-1, reading sample of the publisher Ernst & Sohn [3]. There are newer editions of the EAU, they have not been compared."),
        # ------------------------------------------------------------------ 3
        ("h1", "3  Laboratory tests"),
        ("p", "All tests show every step of the calculation and can be exported as PDF. Where it makes sense, a button takes the result over into the layer the sample came from. A test result is not yet a "
              "characteristic value: A sample of a few centimetres stands for a whole layer."),
        ("h2", "3.1  Grain size distribution and consistency limits"),
        ("p", "The grading curve shows what percentage of the mass is finer than a given diameter. From it the app reads d_{10}, d_{30} and d_{60}, the grain sizes at 10, 30 and 60 % passing."),
        ("f", "C_{U} = d_{60} / d_{10}          C_{C} = d_{30}² / (d_{10} · d_{60})", "C_{U} coefficient of uniformity: small for well-sorted dune sand, large for till · C_{C} coefficient of curvature: shows missing grain sizes"),
        ("fig", "grading", "Two grading curves of the example project. Steep means well sorted (uniform), flat means mixed grain sizes.", 135),
        ("p", "For clay and silt it is not the grain size that counts but the behaviour with water. The **liquid limit** w_{L} and the **plastic limit** w_{P} bound the range in which the soil can be kneaded. Their difference is the "
              "plasticity index I_{P}. In the plasticity chart the A-line separates clay from silt:"),
        ("f", "I_{P} = w_{L} − w_{P}          A-line: I_{P} = 0.73 · (w_{L} − 20)          I_{C} = (w_{L} − w) / I_{P}", "I_{C} consistency index: below 0.5 very soft, up to 0.75 soft, up to 1.0 stiff, above that very stiff"),
        ("p", "Fines content, grading and consistency limits give the **soil group** of DIN 18196, for example SE, SU* or TL. The limits: below 5 % fines coarse-grained, 5 to 40 % mixed-grained, above 40 % fine-grained."),
        ("p", "**Permeability from the grading curve** after Hazen: k_{f} = 0.0116 · d_{10}² with d_{10} in mm. The idea behind it is that the finest grains control the pore throats. The app only calculates this for uniform soil "
              "(C_{U} below 5, d_{10} between 0.1 and 3 mm). Outside that range it gives no value."),
        ("p", "**Relative density from dynamic probing:** The blow count N_{10} gives the density index I_{D} = a + b · lg N_{10}. The factors a and b depend on the device and on whether the probing is below water. "
              "Valid for 3 to 50 blows."),
        ("src", "Classification: DIN 18196 and DIN EN ISO 14688-2 after technical literature [2]. Hazen: standard formula. Dynamic probing: relations of DIN EN 1997-2, annex G, after technical literature."),
        ("h2", "3.2  Direct shear test"),
        ("p", "A sample is loaded with a normal stress and then sheared sideways. The largest shear stress is measured. After three tests with different normal stresses a straight line runs through the points: "
              "Its slope is tan φ', its intercept c'. The app fits it with the method of least squares."),
        ("fig", "shear", "Shear test on sample SP1 (stiff clay). Upper line: failure. Lower line: residual strength after a long displacement.", 125),
        ("example", f"Three tests at 50, 100 and 200 kN/m² give **{v.trial('shear')}**. After a long shear displacement {v.value('shear', 3)} remain. The residual value counts where a sliding surface already exists, for example in old landslides."),
        ("p", "If the line had a negative cohesion, the app forces it through the origin and says so."),
        ("h2", "3.3  Triaxial test"),
        ("p", "A cylindrical sample stands in a pressure cell. The cell pressure σ_{3} acts all around, and the load from above is raised until failure (σ_{1}). At failure every test can be drawn as a **Mohr circle**, and the "
              "failure line touches all circles. For undrained tests with pore pressure measurement (CU) the app subtracts the pore water pressure, so σ' = σ − u."),
        ("f", "s' = (σ_{1}' + σ_{3}') / 2     t = (σ_{1}' − σ_{3}') / 2     sin φ' = Δt / Δs'     c' = t(0) / cos φ'", "Instead of touching circles by hand, the app fits a straight line through the tops of the circles (s', t)."),
        ("p", "The fast **UU test** without any drainage gives c_{u} as half the stress difference, c_{u} = (σ_{1} − σ_{3}) / 2. In saturated clay all circles have the same size. If the strength grows with the cell pressure, "
              "the sample was probably not saturated, and the app warns."),
        ("h2", "3.4  Oedometer test"),
        ("p", "A flat sample in a rigid ring is loaded in steps and can only give way vertically. This imitates a layer under a wide load. Each step gives an oedometer modulus, related to the initial height h_{0}:"),
        ("f", "E_{s} = Δσ · h_{0} / Δs", "Δs added settlement of the step"),
        ("example", f"Sample SP1: Between 50 and 150 kN/m², **{v.trial('oedometer')}**. In unloading and reloading the clay is much stiffer ({v.value('oedometer', 5)}), because it already knows this load. "
                    "In geological terms that is the preloading, for example by ice or eroded layers."),
        ("p", "With the density of the solids and the dry density, the void ratio e and the compression index C_{c} are added, the slope of the compression line on a logarithmic scale."),
        ("h2", "3.5  Proctor test"),
        ("p", "The same compaction effort makes soil dense to a different degree, depending on its water content. Too dry, friction holds the grains back. Too wet, water fills the pores. The optimum lies in between, with the **Proctor density** ρ_{Pr} at "
              "the water content w_{Pr}. On site a **degree of compaction** D_{Pr} = ρ_{d} / ρ_{Pr} is required, often 97 or 100 %."),
        ("fig", "proctor", "Proctor curve of sample P1. Points to the right of the saturation line are physically impossible and are reported.", 125),
        ("example", f"Result: **{v.trial('proctor')}**. For 97 % the placement water content may lie between {v.value('proctor', 2)}."),
        ("h2", "3.6  Permeability tests"),
        ("p", "**Constant head** (sand): Water runs through the sample under a constant gradient, and the volume V in the time t is measured. **Falling head** (silt, clay): The water level in a thin standpipe falls, "
              "and the more permeable the sample, the faster it falls. The logarithm of the head decreases evenly with time."),
        ("f", "constant: k = V · L / (A · Δh · t)          falling: k = (a · L / A) · Δ ln h / Δt", "L height of the sample · A cross-section of the sample · a cross-section of the standpipe. Warm water is less viscous, so the app converts to 10 °C."),
        ("care", "A sample of 10 cm rarely contains the fissure, the sand seam or the root hole through which most of the water flows in the field. Field values are often ten times larger."),
        ("h2", "3.7  Further tests"),
        ("table", [["Test", "Formula", "Meaning"],
                   ["Water content", "w = m_{water} / m_{dry}", "mean of the single values"],
                   ["Density", "ρ_{d} = ρ / (1 + w)", "gives porosity n, void ratio e, saturation, unit weights γ and γ'"],
                   ["Density index", "I_{D} = (e_{max} − e) / (e_{max} − e_{min})", "0 = loosest, 1 = densest packing in the laboratory"],
                   ["Density of solids", "displacement in the pycnometer", "usually 2.60 to 2.80 g/cm³, less in organic soil"],
                   ["Loss on ignition", "mass loss / dry mass", "measure of organic matter; clay and lime make it look somewhat higher"],
                   ["Unconfined compression", "c_{u} = q_{u} / 2", "only for saturated cohesive soil"]], (34, 52, 66)),
        ("src", "Tests to DIN EN ISO 17892 (series), DIN 18127 and DIN 18128; evaluated with the basic equations, the texts of the standards were not available. Checked: Proctor against the exercise of HTW Dresden [4], triaxial test against CE 481 of King Saud "
                "University [5], permeability against examples 7.1 and 7.2 of the University of Basrah [6]. Temperature conversion: DIN 18130-1 after technical literature."),
        # ------------------------------------------------------------------ 4
        ("h1", "4  Field tests and measurements"),
        ("h2", "4.1  Plate load test"),
        ("p", "A steel plate is loaded in steps, unloaded and loaded again. The less it sinks, the stiffer the ground. The app fits a parabola to each loading branch and calculates the "
              "**deformation modulus** from it:"),
        ("f", "s = a_{0} + a_{1} · σ + a_{2} · σ²          E_{v} = 1.5 · r / (a_{1} + a_{2} · σ_{max})", "r radius of the plate (usually 150 mm) · σ_{max} largest stress of the first loading · E_{v1} from the first, E_{v2} from the second loading"),
        ("fig", "plate", "Plate load test “Subgrade axis 2”. The second branch is flatter because the soil has already been compacted.", 125),
        ("example", f"**{v.trial('plate')}**. E_{{v2}} says how stiff the layer is. The ratio E_{{v2}}/E_{{v1}} says how well it was compacted: A large ratio means that the test itself still compacted the soil."),
        ("care", "The plate only “sees” about 50 cm deep. A peat lens at 1 m depth goes unnoticed. E_{v} is also not the oedometer modulus E_{s} for settlement calculations."),
        ("src", "DIN 18134, text of the edition found online [7]. Checked against the complete test report of the company HMP [8]: all six coefficients and both moduli agree."),
        ("h2", "4.2  Pumping test"),
        ("p", "Water is pumped from a well, and the level in observation wells next to it falls. A cone of depression forms. Close to the well the same amount of water has to pass through an ever smaller cylinder surface, so the "
              "gradient gets steep there. This leads to a line that is straight when the distance is plotted on a logarithmic scale."),
        ("fig", "cone", "Cone of depression around a well.", 135),
        ("f", "steady (Thiem): T = Q / (2π) · ln(r_{2}/r_{1}) / (s_{1} − s_{2})", "transient (Theis): s = Q / (4π · T) · W(u)     u = r² · S / (4 · T · t)     k_{f} = T / M",
         "Q pumping rate · s drawdown at the distance r · T transmissivity · S storage coefficient · W well function · M thickness of the aquifer"),
        ("p", "**Steady** means that the levels no longer change. Then two observation wells are enough. **Transient** uses the development over time and also tells how much water the ground stores. The app fits the Theis curve to all measured points "
              "and runs the straight-line method of Cooper and Jacob as a control. If the two differ a lot, this points to a boundary (river, fault) or to leakage."),
        ("src", "Kruseman and de Ridder, example Oude Korendijk; measured data from the documentation of the free program TTim [9]. Steady: 370 m²/d as published. Theis: With the values of the program AQTESOLV the app reproduces "
                "its mean deviation of 5.0 cm. Unconfined aquifer: Jacob's correction, checked against Dupuit's well formula."),
        ("h2", "4.3  Slug test"),
        ("p", "The water level in an observation well is changed suddenly, for example with a solid slug. Then the time it takes to return is measured. The faster, the more permeable. The displacement decays exponentially, "
              "so it is a straight line on a logarithmic scale."),
        ("f", "k_{f} = r_{c}² · ln(L/2R + √(1 + (L/2R)²)) / (2 · L · T_{0})", "r_{c} radius of the casing · R radius of the screen with gravel pack · L length of the screen · T_{0} time until the displacement has dropped to 37 % (Hvorslev)"),
        ("example", f"GWM 1: T_{{0}} = {v.value('slug', 0)}, which gives **{v.trial('slug')}**. This fits a slightly silty fine sand."),
        ("care", "The test only covers the nearest decimetres around the screen. A pumping test covers many metres."),
        ("src", "Method of Hvorslev. Checked against the example of the Groundwater Project [10]: 0.50 m/d."),
        ("h2", "4.4  Cone penetration test (CPT)"),
        ("p", "A measuring cone is pushed into the ground at constant speed. It records the **cone resistance q_{c}**, the **sleeve friction f_{s}** and usually the pore water pressure u_{2}. No sample comes up, "
              "but the ratio of the values is typical: Sand gives high cone resistance and little friction, clay the opposite."),
        ("fig", "cpt", "Evaluation of the cone penetration test CPT1. On the right the soil behaviour type and the combined layers.", 165, 135),
        ("p", "To make values from different depths comparable, the app subtracts the weight of the soil above and relates the result to the effective stress. This leads to a single number, the **behaviour type index I_{c}** after Robertson:"),
        ("f", "I_{c} = √[(3.47 − lg Q_{tn})² + (lg F_{r} + 1.22)²]", "Q_{tn} normalised cone resistance · F_{r} normalised friction ratio in %. I_{c} below 2.05: sand and gravel · 2.05 to 2.6: mixtures · above 2.6: silt and clay · above 3.6: organic"),
        ("table", [["Parameter", "Formula", "valid for"],
                   ["Friction angle", "φ' = 17.6° + 11° · lg Q_{tn}", "sand (Kulhawy and Mayne)"],
                   ["Undrained strength", "c_{u} = (q_{t} − σ_{v}) / N_{kt}", "clay; N_{kt} usually 10 to 18, default 16"],
                   ["Oedometer modulus", "E_{s} = α_{M} · (q_{t} − σ_{v}), α_{M} at most 8", "all soils, rough estimate"],
                   ["Permeability", "k_{f} from I_{c}", "power of ten only"]], (38, 66, 48)),
        ("care", "The behaviour type is not a soil description. An overconsolidated silt can behave like sand. At least one borehole next to the soundings is part of the job. The formulas of DIN EN 1997-2, annex D, are not included."),
        ("src", "Robertson, Guide to Cone Penetration Testing, 7th edition 2024 [11]. Checked against the sample evaluation Minnesota DOT 64605: Q_{tn} = 353, I_{c} = 1.3 (rounded there)."),
        ("h2", "4.5  Filter criteria"),
        ("p", "Where water flows from fine into coarse soil, it can carry fines along. A filter has to do two things at once: **hold back the fines** and **let the water pass easily**. Terzaghi's rule compares pore throats with grain sizes. "
              "The pores of a gravel are about as large as one fifth of its d_{15}."),
        ("f", "D_{15} / d_{85} ≤ 4   (hold back)          D_{15} / d_{15} ≥ 4   (let pass)", "Capital letters: filter · small letters: base soil, the soil that is protected"),
        ("fig", "filter", "Filter gravel 0/8 in front of the fine sand P1. The green bar is the permitted range for D15 after NRCS.", 135),
        ("p", "For soils with fines the app also applies the rules of the American soil conservation service NRCS. They divide the base soil into four groups by its fines content. The app also checks after Kenney and Lau "
              "whether the filter itself is stable or whether its own fines can migrate through the grain skeleton (**suffusion**)."),
        ("src", "NRCS, National Engineering Handbook 633, chapter 26 [12]. Checked against the examples 26-1 to 26-4 there; the published values are read from charts, deviation up to 10 %."),
        ("h2", "4.6  Monitoring data and forecast of the final settlement"),
        ("p", "Groundwater levels, settlements, displacements and anchor forces are plotted over time and compared with a warning and an alarm value. For settlements the app gives a forecast: If a settlement fades out like a hyperbola, "
              "t / s over t is a straight line. Its slope b reveals the final settlement long before it is reached."),
        ("f", "t / s = a + b · t          s_{∞} = 1 / b", "t time since the first measurement · s settlement since then"),
        ("fig", "series", "Settlement marker S1 with forecast, warning value and alarm value.", 130),
        ("example", f"After five months marker S1 shows 26.3 mm. The hyperbola predicts a final settlement of {v.forecast()}. The forecast only holds as long as no new load is added."),
        ("care", "The highest measured groundwater level is not the design groundwater level. The year of measurement may have been a dry one. Long records of neighbouring wells help."),
        # ------------------------------------------------------------------ 5
        ("h1", "5  Foundations"),
        ("h2", "5.1  Shallow foundation: bearing capacity"),
        ("p", "A footing that is loaded too heavily does not simply sink. A wedge forms below it and pushes the soil sideways until the surface breaks up next to the footing. Three things resist this: the **weight of the "
              "displaced soil**, the **surcharge** next to the footing and the **cohesion** on the sliding surface."),
        ("fig", "slip", "Sliding body in a bearing failure for φ' = 30°, to scale, from the calculation model of the app.", 150),
        ("f", "R_{k} = a' · b' · (γ_{2} · b' · N_{b} + γ_{1} · d · N_{d} + c · N_{c})", "a', b' effective sides (smaller than the footing if the load is eccentric) · d embedment depth · γ_{1}, γ_{2} unit weight above and below the base · N_{b}, N_{d}, N_{c} "
              "bearing capacity factors. They grow strongly with φ' and include increases for the shape and reductions for inclined load."),
        ("example", f"Footing 2 × 2 m, 1 m deep, 500 kN permanent and 200 kN variable load at borehole BK1. The sliding surface runs through fill, fine sand and clay. Averaged: {v('footing', 'Kennwerte')}.",
                    f"Resistance from width, depth and cohesion: {v.how('footing', 'σ_R,k').split('= ')[1]} = {v('footing', 'σ_R,k')}. This gives R_{{k}} = {v('footing', 'R_v,k')} and R_{{d}} = {v('footing', 'R_v,d')}. "
                    f"The load is E_{{d}} = {v('footing', 'V_d')}, so **μ = {v.mu('footing', 3)}**. Almost two thirds of the resistance come from the embedment depth here. Going deeper therefore helps more than building wider.",
                    f"The soft clay below governs all the same: The load spreads 2:1 through the sand, and on the clay with c_{{u}} = 20 kN/m² **μ = {v.mu('footing', 2)}**."),
        ("p", "With several layers the app averages φ' and c' by the length of the sliding surface in each layer. If the friction angles differ from the mean by more than 5°, this is no longer permitted. Then the values of the least favourable layer apply."),
        ("h3", "Sliding, overturning, eccentricity"),
        ("li", "**Sliding:** The horizontal load must be smaller than the friction at the base, R_{k} = V · tan δ. For cohesive soil also A' · c_{u}.",
               "**Overturning:** The moment that turns the footing about its edge must be smaller than the holding moment of the weight.",
               "**Eccentricity:** Under permanent load no gap may open (eccentricity at most one sixth of the width, first kern). Under total load it may open at most to the middle."),
        ("h2", "5.2  Shallow foundation: settlement"),
        ("p", "With depth the load spreads over an ever larger area, so the stress decreases. The formula for this is by Steinbrenner and is based on Boussinesq's solution for an elastic half-space. "
              "The app cuts the ground into slices of 5 cm and adds up their compression."),
        ("f", "s = Σ Δσ_{z} · Δz / E_{s}", "Δσ_{z} stress from the structure at the depth z, minus the excavated soil. The sum runs down to the limit depth: There Δσ_{z} is still 20 % of the stress from the weight of the soil."),
        ("fig", "footing", "Footing of the example project with layers, loads and settlement.", 140),
        ("example", f"Settlement **{v('footing', 's')}** down to the limit depth {v('footing', 'Grenztiefe').rstrip('.')}. The clay only begins a good 3 m below the base, but it contributes one third, because its E_{{s}} is seven times smaller than that of the sand."),
        ("p", "The settlement is calculated at the **characteristic point**, 0.74 of half the side length away from the centre. There a rigid and a flexible footing settle by the same amount."),
        ("src", "DIN 4017:2006-03, DIN 4019, DIN 1054, after technical literature. Checked against the example of DIN 4017 supplement 1 (footing 4 × 5 m on three layers), published by Dlubal [13]. The edition DIN 4017:2026-02 has not been compared."),
        ("h2", "5.3  Several footings"),
        ("p", "Every footing also loads the ground below its neighbours. The app superimposes the stresses of all footings and calculates settlement and tilt of each one. For the building it is the difference between "
              "two columns that matters, related to their distance. This **angular distortion** causes cracks, not the even settlement."),
        ("fig", "group", "Settlement of three footings with lines of equal settlement and settlement trough.", 125, 105),
        ("example", f"Three footings: largest angular distortion {v.group()}. As a rough guide, 1/500 applies to buildings without cracks and 1/300 to the first cracks in walls."),
        ("src", "Superposition of stresses after Boussinesq and Steinbrenner. Checked against NJIT CE 443, Settlement Example 1 [14]. Guide values of the angular distortion: common values after Skempton and Bjerrum, please agree them with the structural engineer."),
        ("h2", "5.4  Settlement over time and vertical drains"),
        ("p", "On saturated clay the pore water carries a new load at first. Only when it has been squeezed out does the ground settle. This is called **consolidation**. The pressure spreads like heat in a plate: "
              "The same equation applies to both."),
        ("f", "∂u/∂t = c_{v} · ∂²u/∂z²          c_{v} = k_{f} · E_{s} / γ_{w}          t ≈ T_{v} · H² / c_{v}", "u excess pore water pressure · c_{v} coefficient of consolidation · H longest drainage path · T_{v} = 0.20 for 50 % and 0.85 for 90 % of the settlement"),
        ("p", "What matters is the **square of the path**: A clay layer twice as thick takes four times as long. A thin sand seam in the middle halves the path and quarters the time. **Vertical drains** use exactly this. Installed in a grid of 1 to 2 m, "
              "they shorten the path from many metres to about half a metre."),
        ("fig", "time", "Settlement over time of the clay layer in the example project under an embankment.", 140),
        ("example", f"3.60 m of clay between sand and gravel, load 60 kN/m²: final settlement **{v('time', 's_∞')}**, c_{{v}} = {v('time', 'c_v, ' + v.t('Ton'))}. Half of it is reached after {v('time', 't_50')}, 90 % after {v('time', 't_90')} "
                    "(counted from the start of loading). Drains would not be needed here."),
        ("p", "The app solves the equation for several layers with finite elements and takes into account that the load is placed over weeks. It also shows which additional **preloading** keeps the residual settlement in service small."),
        ("care", "Immediate settlement and creep are not included. In peat, organic mud and soft organic clay, creep is often the larger part. The time depends directly on k_{f}: If k_{f} is ten times smaller, it takes ten times longer."),
        ("src", "Terzaghi (one-dimensional consolidation), Barron and Hansbo (drains). Checked against King Saud University CE 481 [5] and the Port Works Design Manual 3 of Hong Kong, example D.2 [15]."),
        ("h2", "5.5  Bored pile, axially loaded"),
        ("p", "A pile carries load in two ways: by **friction along the shaft** and by **pressure at the base**. The two need different movements. Shaft friction is fully there after one to three centimetres, the base only after a settlement "
              "of about one tenth of the diameter. That is why the app calculates a complete resistance-settlement curve."),
        ("f", "R_{k}(s) = q_{b}(s) · A_{b} + Σ q_{s} · A_{s}          R_{d} = R_{k} / 1.40", "A_{b} base area · A_{s} shaft area per layer · q_{b}, q_{s} empirical values from many load tests, depending on the cone resistance q_{c} of the CPT (sand, gravel) or on c_{u} (clay)"),
        ("fig", "pile", "Bored pile of the example project with the shares of shaft and base.", 140),
        ("example", f"Pile 0.90 m thick, 10 m long. Shaft in the gravel {v('pile', 'R_s,k')}, base {v('pile', 'R_b,k (s/D = 0.10)')}. Together R_{{d}} = {v('pile', 'R_c,d')} against F_{{d}} = {v('pile', 'F_c,d')}: "
                    f"**μ = {v.mu('pile', 0)}, just not fulfilled.** About 25 cm of length are missing. No q_{{c}} is entered for the fine sand in the example. The app therefore counts no shaft friction there instead of guessing a value."),
        ("care", "The empirical values require at least 2.50 m of embedment in load-bearing soil. If soft soil around the pile settles more than the pile itself, it hangs on to the pile and **loads** it (negative skin friction). This force is entered by hand."),
        ("src", "Empirical values of EA-Pfähle for bored piles, taken from the table in the manual of GGU-AXPILE [16]. From the range the app takes the lower limit. No published example compared, only own checks."),
        ("h2", "5.6  Pile under lateral load"),
        ("p", "When a horizontal force pushes on the pile head, the pile bends and leans sideways on the soil. The soil is pictured as a dense row of **springs**. Their stiffness is the modulus of subgrade reaction k_{s}, roughly E_{s} / D. "
              "Near the top, where the pile moves most, the springs work hardest."),
        ("f", "E · I · w'''' + k_{s}(z) · D · w = 0", "w lateral displacement · E · I bending stiffness of the pile · D diameter. No spring may deliver more force than the passive earth pressure at that point."),
        ("example", f"120 kN at the head of the pile with 0.90 m diameter: displacement **{v.value2('lateral', 0)}**, largest moment {v.value2('lateral', 1)} at about 3 m depth. The range arises because the app calculates with half and with double the subgrade reaction."),
        ("p", "This range is intended. The modulus of subgrade reaction is **not a soil property**, it also depends on the size and shape of the structure. A single value would pretend to be exact."),
        ("src", "Subgrade reaction method, limit after DIN 1054. Checked against the Rocscience RSPile verification [17] and gemsoftware.ai, Example 2."),
        ("h2", "5.7  Beam on elastic ground"),
        ("p", "A strip footing with column loads bends on the ground. It is the same picture of springs, only lying down. Whether the footing bends or sinks like a rigid block is told by the **elastic length**:"),
        ("f", "L_{e} = (4 · E · I / (k_{s} · b))^{1/4}", "A footing shorter than L_{e} stays almost rigid. If it is longer than about 4 · L_{e}, one end does not notice a load at the other."),
        ("fig", "beam", "Foundation beam with column loads: settlement, base pressure and moments.", 120, 105),
        ("care", "Springs know nothing of each other. In reality a loaded spot pulls its neighbours down with it. The method is therefore too simple for large slabs. Tension between footing and ground is excluded, the beam can lift off."),
        ("src", "Subgrade reaction method (Winkler, Zimmermann). Checked against Hetényi's closed solution for the infinite beam."),
        # ------------------------------------------------------------------ 6
        ("h1", "6  Excavations and groundwater"),
        ("h2", "6.1  Earth pressure: soil pushes and supports"),
        ("p", "How hard soil pushes on a wall depends on where the wall moves. If it gives way, a wedge slides after it. The friction in the sliding surface helps to hold it, and the pressure drops to the **active earth pressure**. "
              "If the wall is pushed into the soil, a large wedge has to be lifted, and friction works against that. This is the **passive earth pressure**. It is ten to twenty times larger, but it needs much more movement."),
        ("fig", "earth", "Earth pressure as a function of the wall movement.", 130),
        ("f", "e_{a} = σ'_{z} · K_{a} − c' · K_{ac}          e_{p} = σ'_{z} · K_{p} + c' · K_{pc}          E_{0}: K_{0} = 1 − sin φ'",
         "For φ' = 30° with wall friction: K_{a} about 0.28, K_{0} = 0.50, K_{p} about 5."),
        ("p", "Two safeguards are built in. In the calculation cohesion can bring the earth pressure down to zero, but clay that dries out does not hold this for long. That is why a **minimum earth pressure** applies in cohesive layers (as for φ' = 40° without cohesion). "
              "And for passive pressure with wall friction, straight sliding surfaces are wrong. They give values that are too large and lie on the unsafe side. The app uses **curved** sliding surfaces after Pregl/Sokolovski."),
        ("h2", "6.2  Excavation wall"),
        ("p", "The wall holds back earth and water pressure behind it and leans on the passive earth pressure in front, below the excavation level. From about 3 to 4 m of depth this is no longer enough, then an **anchor** helps. The app looks for the smallest embedment depth at which all "
              "forces and moments balance and the passive pressure is sufficient with the required safety."),
        ("li", "**Static system:** unsupported and fixed in the ground, anchored with a free lower support, or anchored and fixed (Blum's method). Fixity needs more depth but saves bending moment.",
               "**Redistribution:** An anchored wall bends between its supports and is held at the anchor. The earth pressure moves towards the anchor. The EAB gives load shapes for this.",
               "**Soldier pile wall:** Below the excavation level only single piles give support. They act wider than they are because they take soil at their sides along (Weißenbach's approach).",
               "**Vertical balance:** The wall friction in front pushes the wall upwards. It may only be counted as far as weight and anchor inclination hold against it.",
               "**Deep sliding plane (Kranz):** An anchor that is too short sits in the soil that slides away with the wall. The whole body of soil between wall and grouted length is checked."),
        ("fig", "pitwall", "Anchored excavation wall of the example project with earth pressure, shear force and moment.", 140, 140),
        ("example", f"4 m of excavation, anchor at 1 m depth: embedment **{v('pitwall', 't')}**, anchor force {v('pitwall', 'A_d')}, anchor length {v('pitwall', 'Ankerlänge')}. With μ = {v.mu('pitwall', 0)} the passive pressure is fully used, "
                    "because the app looked for the shortest possible wall. For a reserve, enter the embedment depth yourself."),
        ("care", "Only the final state with at most one row of anchors is checked. The state just before the anchor is installed is often less favourable and has to be calculated as a separate, unsupported wall. Steel section and waling are not designed."),
        ("src", "EAB (load shapes, embedment), DIN 4085, DIN 1054, after documents of the EAB seminar at TU Munich 2006 [18] and of HTW Dresden [4]. Checked against the wall by Walz in [18] and the exercises on soldier pile wall and deep sliding plane [4]."),
        ("h2", "6.3  Underpinning"),
        ("p", "If someone digs deeper next to an old house, its foundation loses its support. It is therefore extended downwards in short sections. The finished underpinning is footing and retaining wall at once: the load of the house comes from above, "
              "the earth pressure from behind. The app calculates overturning, sliding, bearing capacity and settlement and checks those conditions of DIN 4123 that can be checked with numbers, for example at most 250 kN/m of strip load and groundwater at least 0.5 m below the new base."),
        ("example", f"In the example project the bearing capacity gives **μ = {v.mu('underpin', 5)}: not fulfilled.** The new base is only slightly embedded. Underpinning deeper or wider solves this."),
        ("care", "The dangerous part is the construction stage. The sections (at most 1.25 m wide, with spaces between them) and the block of soil left standing are rules of construction that no calculation replaces."),
        ("src", "Conditions of DIN 4123 after the information sheets C 467 and C 468 of BG BAU [19]. No published numerical example compared."),
        ("h2", "6.4  Uplift and hydraulic heave"),
        ("p", "Water can destroy the base of an excavation in two ways. They are often confused:"),
        ("li", "**Uplift** (without flow): There is confined groundwater below a tight clay layer. Digging above makes the lid lighter. If it is too light, the water lifts it.",
               "**Hydraulic heave** (with flow): In permeable soil, water flows around the toe of the wall and up into the excavation. The seepage force lifts the grains. If it is as large as their submerged weight, the soil begins to boil."),
        ("f", "Uplift: μ = 1.05 · u / (0.95 · G)          Heave: μ = γ_{H} · S / (0.95 · G')", "u water pressure below the tight layer · G weight above it · S seepage force in the body of soil in front of the wall · G' its submerged weight. Factors for BS-T."),
        ("fig", "uplift", "Uplift: The water pressure in the gravel lifts the clay below the excavation.", 135),
        ("example", f"Excavation 3 m, gravel below the clay at 7.80 m depth: water pressure {v('uplift', 'u_k')}, weight {v('uplift', 'G_stb,k')}, **μ = {v.mu('uplift', 0)}**. Excavation would be allowed down to {v('uplift', 'zulässige Aushubtiefe')}, "
                    "then the limit is reached."),
        ("p", "For the flow, the app solves the potential equation on a fine grid, with a separate permeability for each layer. It looks at a body of soil in front of the wall that is half as wide as the embedment depth (Terzaghi)."),
        ("fig", "heave", "Flow around the toe of the wall with lines of equal head.", 135),
        ("care", "Narrow excavations are more dangerous than wide ones, because the water comes from both sides. The utilisation can double. In the corners it is even less favourable. And: The simple formula for uniform soil is misleading "
                 f"when the layers differ in permeability. In the example this raises μ from {v.mu('heave', 0)} to {v.mu('heave', 1)}."),
        ("src", "DIN 1054 (limit states UPL and HYD), body of soil after Terzaghi. Flow checked against the closed solution for the single wall, uplift against Decoding Eurocode 7, example 7.4 [20]. "
                "No published numerical example was found for hydraulic heave."),
        ("h2", "6.5  Dewatering"),
        ("p", "Several wells around the excavation lower the groundwater. For a quick estimate the app replaces the pit by a single large well of the same area. Then it calculates the real group of wells by adding up the "
              "cones of all wells (Forchheimer)."),
        ("f", "Q = π · k_{f} · (H² − h²) / ln(R / A_{RE})          R = 3000 · s · √k_{f}", "H, h height of water before and after · s drawdown · A_{RE} radius of the equivalent well · R radius of influence after Sichardt, a purely empirical formula"),
        ("fig", "dewatering", "Drawdown around the excavation of the example project with eight wells.", 135),
        ("p", "A well can only take in as much water as can enter through its wetted screen. The app checks this **well capacity**. It also calculates the **settlement** in the surroundings, because lowered water raises the effective stress "
              "(chapter 1.1)."),
        ("example", f"Drawdown of 0.50 m: {v('dewatering', 'Q')} of inflow, with allowances for the initial phase and for wells that do not reach the base {v('dewatering', 'Q_max')}. With a k_{{f}} three times smaller or larger the inflow becomes {v('dewatering', 'Spanne')}. The range matters more than the number in the middle."),
        ("care", "A pumping test belongs before the tender. Abstraction and discharge need a permit under water law. The calculation covers the steady state; at the beginning more water flows."),
        ("src", "Dupuit, Thiem, Sichardt, Weyrauch, Forchheimer after published designs. Checked against the dewatering of the AUGUSTA pipeline by the government of Swabia [21] and an application in the UVP-Verbund portal, chapter 11.5, annex 5."),
        # ------------------------------------------------------------------ 7
        ("h1", "7  Slopes and retaining walls"),
        ("h2", "7.1  Slope failure"),
        ("p", "A landslide in fairly uniform soil roughly follows a circular arc. The app cuts the body above the circle into vertical strips (**slices**). Each one drives with the downslope part of its weight and holds with "
              "friction and cohesion at its base. Pore water pressure reduces the friction. That is why slopes slide after long rain."),
        ("f", "μ = Σ (G + P) · sin ϑ / Σ { [(G + P − u · b) · tan φ_{d} + c_{d} · b] / (cos ϑ + μ · tan φ_{d} · sin ϑ) }", "G weight of the slice · P surcharge · ϑ inclination of the sliding surface · b width · u pore water pressure. μ is on both sides, the app iterates until it no longer changes (Bishop)."),
        ("p", "For slopes the Eurocode does not divide the resistance but **the soil itself** by the safety factor: tan φ_{d} = tan φ' / 1.25 and c_{d} = c' / 1.25. Then the app searches thousands of circles for the least favourable one."),
        ("fig", "slope", "Least favourable slip circle for a cutting 4 m high with a slope of 1 : 1.5.", 150),
        ("example", f"**μ = {v.mu('slope', 0)}: not fulfilled.** Without partial factors the safety is {v('slope', 'zum Vergleich: globale Sicherheit')}. According to the calculation this slope would slide. Fine sand without cohesion and with φ' = 32.5° cannot stand at 1 : 1.5 (33.7°). "
                    "With the required safety at most about 27° is possible, so roughly 1 : 2."),
        ("h3", "Block sliding and given slip line"),
        ("p", "If there is a thin weak layer in the slope, a clay seam or an old sliding surface, the slide follows this layer and not a circle. For this there is **Janbu's** method, which allows any polygon. The app looks for the "
              "least favourable block on the chosen layer or checks a line that is known from mapping or inclinometers. The method is usually 5 to 10 % on the safe side."),
        ("h3", "Open water in front of the slope"),
        ("p", "A lake or a flooded pit presses against the slope and supports it. Under water, only the buoyant weight of the soil counts as well. For this the app takes the weight of the water on the ground surface and its horizontal pressure. "
              "It becomes dangerous when the lake drops quickly: the support is gone, but the groundwater in the slope is still high. So always check the lowest water level too."),
        ("h3", "Soil nails"),
        ("p", "Steel bars in a slope only work when the soil moves. Only the force counts that the nail can transfer into the firm soil **behind** the sliding surface, at most the tensile strength of the steel."),
        ("care", "Only sliding surfaces that are examined can be found. Anyone who knows of a weak layer should always check it as a block as well. The water pressure is taken as hydrostatic, artesian pressure is not included."),
        ("src", "DIN 4084, GEO-3, Bishop and Janbu after technical literature. Checked against the examples ACADS 1(a) and 3(a) [22] and Taylor's stability number (1937) for φ = 0. Nails: own checks only."),
        ("h2", "7.2  Retaining wall and gabion wall"),
        ("p", "A **cantilever wall** uses the weight of the soil on its rear heel. Wall and soil are treated as one block on which the active earth pressure acts. A **gravity wall** holds by its own weight alone. Both are checked like a "
              "footing with inclined load: overturning, sliding, bearing capacity, eccentricity and settlement (chapter 5)."),
        ("fig", "wall", "Cantilever wall of the example project with earth pressure.", 135),
        ("example", f"Wall 3 m high: sliding μ = {v.mu('wall', 3)}, overturning μ = {v.mu('wall', 0)}, bearing capacity μ = {v.mu('wall', 5)}. For retaining walls, sliding or bearing capacity nearly always governs, rarely overturning."),
        ("p", "With **gabions** something is added: Every joint between two courses of baskets is a possible sliding surface. The app checks each one. If a wall is hardly allowed to move, for example next to a building, a share of earth pressure at rest can be set."),
        ("care", "Calculating also means draining here. If water builds up behind the wall, the full water pressure is added to the earth pressure. This is the most common cause of damage. Overall failure of the slope with the wall has to be checked separately with the slope module."),
        ("src", "Earth pressure after Coulomb and Müller-Breslau, DIN 4085; bed joints after the concept in mb-news [23]. No published example was compared for the wall as a whole, its earth pressure coefficient and the bearing capacity are checked."),
        # ------------------------------------------------------------------ 8
        ("h1", "8  Infiltration of rainwater"),
        ("p", "Rain falls faster than the soil can take it in. An infiltration system therefore needs **storage** for the difference and enough **area** to empty again before the next rain."),
        ("f", "V = [(A_{u} + A_{S}) · 10^{-7} · r − A_{S} · k_{i}] · D · 60 · f_{Z}", "V storage volume of a swale in m³ · A_{u} connected area · A_{S} infiltration area · r rainfall intensity in l/(s·ha) · D duration of rain in minutes · k_{i} infiltration rate · f_{Z} surcharge factor, usually 1.2"),
        ("p", "A short cloudburst is heavy but brings little volume. A long steady rain brings a lot of volume, but a lot also infiltrates meanwhile. The least favourable duration lies in between. The app calculates all durations of the rainfall table entered and takes the largest result."),
        ("fig", "infiltration", "Infiltration swale of the example project.", 135),
        ("example", f"200 m² of roof on a swale of 40 m²: {v.value2('infiltration', 0)} of rain governs, **{v.value2('infiltration', 1)}** of storage is needed. The water stands {v.value2('infiltration', 2)} deep and has infiltrated after {v.value2('infiltration', 3)}."),
        ("p", "Swale, trench (with and without pipe), shaft and surface are available. The older edition **DWA-A 138 (2005)** halves k_{f} because the soil is not fully saturated. The new **DWA-A 138-1 (2024)** uses k_{i} = k_{f} · f_{Ort} · f_{Methode} (factors for site and method): "
              "A large field test counts in full (1.0), a small one with 0.8, a laboratory test with 0.7 and the grading curve with only 0.1."),
        ("care", "The text of the new edition was not available. Formulas and factors were read back from published designs. Rainfall data for a site in Germany are free of charge from the German weather service (KOSTRA-DWD); the numbers in the example belong to no real place. "
                 "There should be at least 1 m between the base and the mean highest groundwater level."),
        ("src", "DWA Versickerungs-Expert, manual [24]; designs from Frankenthal, Freilassing, Rhineland-Palatinate (LBM, L 369) and Templin [25]. Six results of these designs are recalculated and agree."),
        # ------------------------------------------------------------------ 9
        ("h1", "9  What the app was checked against"),
        ("p", f"The page “Validation” in the app recalculates these {len(rows())} examples each time it is opened and compares them with the published solution. The table was produced by the app when this document was made. "
              "On top of that there are more than 300 automatic tests, for example whether forces are in balance."),
        ("table", [["Example", "Target", "App", "Dev. [%]", "Source"]] + rows(), (66, 17, 17, 15, 55)),
        ("p", "There is no published example for: retaining wall as a whole, underpinning, bored pile, uplift with German factors, hydraulic heave and soil nails. These modules are checked with own hand calculations and "
              "equilibrium checks. The app says so in every result."),
        # ------------------------------------------------------------------ 10
        ("h1", "10  Limits and open points"),
        ("p", "The app is a tool for preliminary design, plausibility checks and learning. It replaces neither the geotechnical report nor the review by a qualified person."),
        ("h2", "Compare with the text of the standards before any binding use"),
        ("li", "DIN 4023:2023-02: colours and patterns of the profiles", "DIN 4017:2026-02: the app follows the edition 2006-03", "DIN 1054: amendments after 2010-12", "EAU: newer editions than 2004 for the table values",
               "DWA-A 138-1:2024: formulas and factors", "EA-Pfähle: empirical values are taken from a program manual", "DIN EN 1997-2, annex D: other derivations from the cone penetration test"),
        ("h2", "Methods and their limits, as stated in the app"),
        ("li", *limits()),
        ("h2", "Left out on purpose"),
        ("p", "Three-dimensional or transient groundwater flow, contaminant transport, dolphins, vibrations, trench stability, slabs with finite elements, design of concrete and steel, earthquake, pile groups and walls with several supports. "
              "Such tasks need specialist programs whose results cannot be checked reliably with free means."),
        # ------------------------------------------------------------------ 11
        ("h1", "11  Symbols", 130),
        ("table", [["Symbol", "Meaning", "Unit"], ["γ, γ'", "unit weight of the soil above water, submerged", "kN/m³"], ["σ, σ', u", "total stress, effective stress, pore water pressure", "kN/m²"],
                   ["φ', c'", "friction angle, cohesion (final state)", "°, kN/m²"], ["c_{u}", "undrained shear strength (initial state)", "kN/m²"], ["E_{s}, E_{v}", "oedometer modulus, deformation modulus", "MN/m²"],
                   ["k_{f}", "coefficient of permeability", "m/s"], ["K_{a}, K_{0}, K_{p}", "coefficients of active earth pressure, pressure at rest, passive pressure", "–"], ["δ", "angle of wall friction or base friction", "°"],
                   ["q_{c}, f_{s}", "cone resistance, sleeve friction of the CPT", "MN/m², kN/m²"], ["E, R", "action (load), resistance", "kN, kN/m"], ["Index k, d", "characteristic value, design value with safety", ""],
                   ["μ", "utilisation E_{d} / R_{d}, fulfilled up to 1", "–"], ["G, Q", "permanent and variable load", "kN"]], (30, 105, 30)),
        ("p", "Conversion: 1 MN/m² = 1000 kN/m² = 1 MPa = 10 bar. 10 kN is about the weight of one tonne."),
        # ------------------------------------------------------------------ 12
        ("h1", "12  Sources"),
        ("p", "This list holds what was really used to take over formulas or to compare results. All sources were freely accessible online. Standards that are only behind the methods by name are mentioned in the chapters."),
        ("ref", [
            (1, "DIN 1054:2010-12 with amendments A1 and A2, partial factors: printed in reading samples of G. Möller, Geotechnik – Grundbau, publisher Ernst & Sohn (in German)."),
            (2, "G. Möller: Geotechnik – Bodenmechanik, 2nd edition 2013, chapter 1 (reading sample, in German). https://application.wiley-vch.de/books/sample/3433029962_c01.pdf"),
            (3, "Empfehlungen des Arbeitsausschusses „Ufereinfassungen“, EAU 2004, recommendation E 9 (reading sample, in German), publisher Ernst & Sohn."),
            (4, "HTW Dresden, exercises in foundation engineering and soil mechanics: Proctor test, soldier pile wall, sheet pile wall, deep sliding plane (in German). https://www.zaft.htw-dresden.de/grundbau/17_u_xcv2/17_u_xcv2l.pdf"),
            (5, "King Saud University, CE 481: consolidation; triaxial test. https://faculty.ksu.edu.sa/sites/default/files/ce_481_shear_strength_3.pdf"),
            (6, "University of Basrah, lecture on permeability, examples 7.1 and 7.2. https://un.uobasrah.edu.iq/lectures/17206.pdf"),
            (7, "DIN 18134, plate load test. https://ha199.com/assets/documents/DIN-18134.pdf"),
            (8, "HMP, report of a plate load test (in German). https://www.hmp-online.com/files/bilder/pdg_pro/hmp_pdgpro%20protokoll_de.pdf"),
            (9, "Pumping test Oude Korendijk (Kruseman and de Ridder, Analysis and Evaluation of Pumping Test Data), data and comparison with AQTESOLV. https://ttim.readthedocs.io/en/stable/03pumpingtests/confined1_oude_korendijk.html"),
            (10, "The Groundwater Project: An Introduction to Hydraulic Testing in Hydrogeology. https://books.gw-project.org/an-introduction-to-hydraulic-testing-in-hydrogeology/chapter/methods-to-interpret-overdamped-slug-tests/"),
            (11, "P. K. Robertson: Guide to Cone Penetration Testing, 7th edition 2024. https://www.cpt-robertson.com/PublicationsPDF/CPT-Guide-7th-2024.pdf"),
            (12, "USDA NRCS: National Engineering Handbook, Part 633, Chapter 26, Gradation Design of Sand and Gravel Filters. https://irrigationtoolbox.com/NEH/Part633_SoilEngineering/NEHpart633ch26.pdf"),
            (13, "Dlubal, Knowledge Base 001990: bearing resistance to DIN 4017, example of supplement 1 (in German). https://www.dlubal.com/de/support-und-schulungen/support/knowledge-base/001990"),
            (14, "New Jersey Institute of Technology, CE 443: Settlement Example 1."),
            (15, "CEDD Hong Kong: Port Works Design Manual, Part 3. https://www.cedd.gov.hk/filemanager/eng/content_100/p3a_d.pdf"),
            (16, "Civilserve: manual of GGU-AXPILE, table of empirical values for bored piles after EA-Pfähle. https://ggu-software.atlassian.net/wiki/spaces/Manuals/pages/279674882/GGU-AXPILE+manual"),
            (17, "Rocscience: RSPile, Laterally Loaded Piles Verification Manual; gemsoftware.ai: Validation, Example 2."),
            (18, "Seminar „Empfehlungen des Arbeitskreises Baugruben“, TU Munich 2006 (in German). https://www.cee.ed.tum.de/fileadmin/w00cbe/gbft/Tagungen/GS2006-EAB-Tagungsunterlagen.pdf"),
            (19, "BG BAU, information sheets C 467 and C 468 (in German). https://www.bgbau.de/fileadmin/Medien-Objekte/Medien/Bausteine/c_468/c_468.pdf"),
            (20, "Bond and Harris: Decoding Eurocode 7, example 7.4. https://www.decodingeurocode7.com/downloads/"),
            (21, "Government of Swabia: AUGUSTA pipeline, document 15.6, dewatering calculations (in German). https://www.regierung-schwaben.bayern.de/mam/service/planfestst/ev/2023/augusta/15.6_berechnungen_der_wasserhaltungen.pdf"),
            (22, "ACADS reference examples, printed in the GeoStudio Slope Stability Verification Manual. https://files.seequent.com/GeoStudio/Manuals/Slope%20Stability%20Verification%20Manual.pdf"),
            (23, "mb news 2009, S548 gabion wall (in German). https://v12.mbaec.de/fileadmin/documents/mb-news/2009/mb-news_06-09_S548.pdf"),
            (24, "DWA: Versickerungs-Expert, manual 2025 (in German). https://de.dwa.de/files/_media/content/05_PUBLIKATIONEN/Software/Versickerungs-Expert/Handbuch_Versickerungsexpert_2025.pdf"),
            (25, "Town of Templin, rainwater concept Herzfelde (in German). https://www.templin.de/wp-content/uploads/2026/07/20260326_HL_RWB_Herzfelde_mit_Anlagen.pdf; town of Frankenthal, development Studernheim West; town of Freilassing, Mitterfeld; "
                 "LBM Rheinland-Pfalz, L 369."),
        ]),
    ]
