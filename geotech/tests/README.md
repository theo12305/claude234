# Tests

`pytest geotech/tests` (about 1 minute). Without the packages of `geotech/requirements.txt` they are left out.

| File | What |
|---|---|
| `test_geo_calc.py` | published examples, trial wedges, numerical integration, hand calculations |
| `test_geo_trials.py`, `test_geo_water.py` | laboratory trials; heave, dewatering, infiltration |
| `test_geo_settle.py` | several footings, consolidation, drains |
| `test_geo_pitwall.py` | excavation wall: published walls, balances, water, deep plane |
| `test_geo_bending.py` | lateral pile, beam, slip lines, nails, gabions, underpinning |
| `test_geo_field.py` | plate, pumping, slug, CPT, filter, readings, IFC |
| `test_geo_ground.py` | 60 random sites: no crossing layers, exact at boreholes, section = column = model |
| `test_geo_data.py` | soil descriptions, import, laboratory, project file, drawings, architecture |
| `test_geo_i18n.py` | missing or unused English texts |
| `test_geo_pages.py` | opens every page in both languages, clears every field |
