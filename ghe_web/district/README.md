# district: district heating network (separate)

Switched on with the "District heating" box on the start page; then it is a step of its own after the results. It
reads nothing from the borehole or well sizing (only the "Take over" button copies the building load once) and is
saved with the project in `plugin_data("district")`, so the borehole and well results stay the same.

| File         | What it does                                                                                 |
|--------------|----------------------------------------------------------------------------------------------|
| `network.py` | inputs, pipe sizing (EN 253, max. Pa/m), simultaneity (Winter et al. 2001), heat losses (EN 13941-1), pump power. No Streamlit |
| `drawing.py` | input drawings: route with pipe sizes, trench cross-section                                  |
| `page.py`    | the box on the start page and the District heating step                                      |
| `de.py`      | German texts of this package                                                                 |

No costs yet (prices were postponed for the whole app).
