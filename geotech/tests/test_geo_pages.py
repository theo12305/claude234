"""Opens every page in Streamlit's test runner, in both languages, and checks that the pages use the project's data."""
import pathlib

import pytest
from streamlit.testing.v1 import AppTest

from geo.calc import footing
from geo.calc.footing import Loads
from geo.calc.trace import soils_of
from geo.ground import column_of_hole
from geo.i18n import num

APP = str(pathlib.Path(__file__).resolve().parents[1] / "app.py")
GROUND = {"de": ["Aufschlüsse", "Schichten & Kennwerte", "Schnitte", "3D-Modell", "Labor"],
          "en": ["Explorations", "Layers & parameters", "Sections", "3D model", "Laboratory"]}
CALC = {"de": ["Flachgründung", "Böschung", "Stützwand", "Bohrpfahl", "Prüfung"],
        "en": ["Shallow foundation", "Slope", "Retaining wall", "Bored pile", "Validation"]}


def _run(at):
    at.run()
    assert not at.exception, at.exception[0].value
    return at


def _button(at, icon_or_text):
    next(b for b in at.button if icon_or_text in b.label or icon_or_text in (b.proto.icon or "")).click()
    return _run(at)


def _open(lang="de"):
    at = AppTest.from_file(APP, default_timeout=90)
    at.session_state["language"] = lang
    return _button(_run(at), "visibility")


def _html(at):
    return " ".join(str(e.proto.body) for e in at.get("html"))


@pytest.mark.parametrize("lang", ["de", "en"])
def test_every_page(lang):
    at = _open(lang)
    for mode, names in (("ground", GROUND[lang]), ("calc", CALC[lang])):
        at.session_state["mode"] = mode
        for name in names:
            at.session_state[f"{mode}.{lang}"] = name
            _run(at)
            assert next(tab for tab in at.tabs if tab.label == name).children, name
            assert not at.error, [e.value for e in at.error]
    assert "11 " in _html(at)


def test_empty_project():
    at = _button(_run(AppTest.from_file(APP, default_timeout=90)), "add")
    for mode, names in (("ground", GROUND["de"]), ("calc", CALC["de"])):
        at.session_state["mode"] = mode
        for name in names:
            at.session_state[f"{mode}.de"] = name
            _run(at)


def test_footing_page_shows_the_calculated_value():
    at = _open()
    at.session_state["mode"] = "calc"
    _run(at)
    p = at.session_state["project"]
    col = column_of_hole(p, p.holes[0])
    r = footing.design(soils_of(col), col.water, 2.0, 2.0, 1.0, .6, Loads(500), Loads(200))
    assert f"μ = {num(max(c.mu for c in r.checks))}" in _html(at)


def test_inputs_reach_the_calculation_and_stay():
    at = _open()
    at.session_state["mode"] = "calc"
    _run(at)
    next(n for n in at.number_input if n.label.startswith("Seite b")).set_value(3.0)
    _run(at)
    at.session_state["mode"] = "ground"
    _run(at)
    at.session_state["mode"] = "calc"
    _run(at)
    assert next(n for n in at.number_input if n.label.startswith("Seite b")).value == 3.0
    assert at.session_state["project"].calc["footing"]["b"] == 3.0


@pytest.mark.parametrize("name", CALC["de"][:4])
def test_cleared_fields_do_not_break_a_page(name):
    at = _open()
    at.session_state["mode"], at.session_state["calc.de"] = "calc", name
    _run(at)
    for i in range(len(at.number_input)):
        field = at.number_input[i]
        old, key = field.value, field.key
        field.set_value(None)
        _run(at)
        next(n for n in at.number_input if n.key == key).set_value(old)
        _run(at)


def test_slope_search():
    at = _open()
    at.session_state["mode"], at.session_state["calc.de"] = "calc", "Böschung"
    _run(at)
    _button(at, "calculate")
    assert "Geländebruch" in _html(at)
