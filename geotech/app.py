"""Baugrund & Co.: geotechnical planning. Start with:  streamlit run geotech/app.py  (from the repository root)."""
import pathlib
import sys

import streamlit as st

HERE = pathlib.Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))


def _drop_stale_package():
    """After a deploy the server keeps the old modules in memory. When a file of ``geo`` changed, forget them."""
    stamp = tuple(sorted((str(p), p.stat().st_mtime_ns) for p in (HERE / "geo").rglob("*.py")))
    loaded = sys.modules.get("geo")
    if loaded is not None and getattr(loaded, "_stamp", None) != stamp:
        for name in [m for m in sys.modules if m == "geo" or m.startswith("geo.")]:
            del sys.modules[name]
        st.cache_data.clear()
    import geo
    geo._stamp = stamp


_drop_stale_package()
from geo.page import shell  # noqa: E402

st.set_page_config(page_title="Baugrund & Co.", page_icon=":material/layers:", layout="wide")
shell.main()
