# geo

Only `page/` uses Streamlit. One ground model (`ground.py`) feeds sections, 3D and calculations.

| File | What |
|---|---|
| `i18n.py`, `en.py` | `t("German text")`; the German text is the key, English is in `en.py` |
| `model.py` | project, boreholes, layers, units; project file (JSON); `check()` finds mistakes in the data |
| `soils.py` | short forms (`fS,u'`), reading them from words, proposed soil group |
| `params.py` | table of typical soil parameters with source |
| `lab.py` | grading, Atterberg limits, soil group DIN 18196, permeability, density from probing |
| `tables.py` | import from CSV, Excel and text; every unusable row is reported |
| `ground.py` | matching layers to units, triangulated model, sections, columns, volumes |
| `report.py` | PDF reports |
| `benchmarks.py` | examples with known solutions, shown on the page "Prüfung" |
| `example.py` | example project with invented data |
| `calc/` | `trace.py` (soil column, partial factors, calculation steps), `footing.py`, `slope.py`, `wall.py`, `pile.py` |
| `draw/` | `scene.py` (a sheet in paper mm -> SVG, PDF, DXF), `signature.py`, `sheets.py` (profile, section, site plan, legend), `calc_sheets.py`, `curves.py`, `view3d.py` |
| `page/` | `shell.py` (frame, start, menu), `survey.py`, `units.py`, `model.py` (sections, 3D), `lab.py`, `calc.py`, `ui.py` (shared parts) |

Rules: a calculation with missing data raises `Refusal` with the reason, it never guesses. Heights are m NHN, depths m below
ground, stresses kN/m², stiffness MN/m². A drawing or value on the page must come from the same function as in the PDF.
