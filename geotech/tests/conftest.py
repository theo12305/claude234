"""Makes ``geo`` importable. Without the packages of geotech/requirements.txt (for example when ``pytest`` runs for the
GHEtool app only) these tests are left out."""
import importlib.util
import pathlib
import sys

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
if any(importlib.util.find_spec(m) is None for m in ("ezdxf", "plotly", "reportlab", "scipy", "streamlit")):
    collect_ignore_glob = ["test_*.py"]


def pytest_configure(config):
    config.addinivalue_line("markers", "slow: takes several seconds (deselect with -m 'not slow')")


@pytest.fixture(autouse=True)
def german():
    from geo.i18n import set_language
    set_language("de")
    yield
    set_language("de")
