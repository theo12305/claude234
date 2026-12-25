"""Feature package: a warm district heating network, as a separate step that is switched on on the start page.

  network.py  pipe sizing, heat losses, pressure drop and pump power (no Streamlit)
  drawing.py  input drawings: trench cross-section and route
  page.py     the box on the start page and the District heating step
  de.py       German texts of this package
"""
from ghe_web import i18n
from ghe_web.district import de

i18n.add_table("de", de.DE)
