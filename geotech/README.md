# Baugrund & Co.: geotechnical planning

Streamlit app of its own, next to GHEtool & Co. It does not import `ghe_web`. From raw survey data it draws borehole
profiles (based on DIN 4023), cross-sections and a 3D ground model, proposes typical soil parameters, evaluates laboratory
and field tests, and calculates foundations, excavations, slopes, walls, dewatering and infiltration. German and English.

    pip install -r geotech/requirements.txt
    streamlit run geotech/app.py          # from the repository root
    pytest geotech/tests

**Online:** share.streamlit.io > Create app > this repository, main file `geotech/app.py`. Streamlit Cloud then uses
`geotech/requirements.txt`. Projects live in the browser session; the JSON project file is the only copy.

## Files

| Where | What |
|---|---|
| `app.py` | start file: import path, page settings, `shell.main()` |
| `geo/` | the package, see [geo/README.md](geo/README.md) |
| `fonts/` | DejaVu Sans for the PDF files (free licence) |
| `tests/` | see [tests/README.md](tests/README.md) |
| `docs/` | builds the PDF "physics and sources": `python docs/build.py de\|en out.pdf`; texts in `text_de.py` and `text_en.py`, numbers and drawings from the app |

## Sources and limits

| Topic | Basis | Open point |
|---|---|---|
| Profiles | short forms and colour names of DIN 4023 after Möller (Wiley sample chapter) | no access to the text of DIN 4023:2023-02: patterns and RGB colours are the app's own, compare before official use |
| Soil parameters | EAU 2004, E 9, table E 9-1 | newer editions of the EAU exist |
| Partial factors | DIN 1054:2010-12, tables A 2.1 to A 2.3 | later amendments not compared |
| Bearing capacity | DIN 4017:2006-03, averaging in the failure body | the edition of 2026-02 is not compared |
| Settlement | DIN 4019, Steinbrenner, limit depth at 20 % | single and several footings |
| Settlement over time | Terzaghi, layered with finite elements; drains after Barron and Hansbo | no creep |
| Slope | DIN 4084, GEO-3: circles after Bishop, block sliding and given lines after Janbu, soil nails | no wedge method for nailed walls |
| Retaining and gabion wall, underpinning | Coulomb/Müller-Breslau, DIN 4085, optional share at rest; conditions of DIN 4123 as given by BG BAU C 467/C 468 | no published example compared; DIN 4123 not at hand |
| Excavation wall | EAB (load figures, Blum), DIN 4085 curved passive pressure, Weißenbach, Kranz | one row of anchors at most, final state |
| Bored pile | empirical values of the EA-Pfähle | single pile, axial compression |
| Laterally loaded pile | subgrade reaction, reaction limited to the passive pressure, DIN 1054 | single pile |
| Beam on ground | subgrade reaction without tension, Hetényi as check | moments characteristic |
| Uplift | DIN 1054, limit state UPL, factors after amendment A2 as printed in Möller | wall friction optional |
| Hydraulic heave | plane seepage by finite volumes, Terzaghi's body, DIN 1054/A2 | no published worked example found |
| Dewatering | Dupuit/Thiem, Sichardt, Weyrauch, Forchheimer | steady state, checked against public design reports |
| Infiltration | DWA-A 138 (2005), DWA-A 138-1 (2024) | the 2024 text is not at hand, formulas from published designs |
| Laboratory trials | DIN EN ISO 17892 series, DIN 18127, DIN 18128 | standards not at hand, evaluation from first principles |
| Field tests | DIN 18134 (plate), Thiem, Theis, Cooper-Jacob (pumping), Hvorslev (slug) | confined aquifer for Theis, no leakage or boundaries |
| Cone penetration test | GEF and tables; soil behaviour type after Robertson, CPT Guide 2024 | correlations; DIN EN 1997-2 annex D not at hand |
| Filter criteria | Terzaghi, NRCS NEH 633 chapter 26, Kenney and Lau | no geotextiles |
| Readings over time | limits, rate, hyperbolic settlement forecast | no creep |
| IFC export | IFC4, layers as closed bodies, boreholes, parameters | validated with ifcopenshell |

Not included: walls with several supports, earthquake, pile groups, concrete design.
The page "Prüfung" compares the calculations with published solutions every time it is opened.
