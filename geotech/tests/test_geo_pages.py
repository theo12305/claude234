"""Opens every page in Streamlit's test runner, in both languages, and checks that the pages use the project's data."""
import pathlib

import pytest
from streamlit.testing.v1 import AppTest

from geo import benchmarks
from geo.calc import footing
from geo.calc.footing import Loads
from geo.calc.trace import soils_of
from geo.ground import column_of_hole
from geo.i18n import num

APP = str(pathlib.Path(__file__).resolve().parents[1] / "app.py")
GROUND = {"de": ["Aufschlüsse", "Schichten & Kennwerte", "Schnitte", "3D-Modell", "Labor", "Feldversuche", "Messreihen"],
          "en": ["Explorations", "Layers & parameters", "Sections", "3D model", "Laboratory", "Field tests", "Monitoring"]}
CALC = {"de": [("Gründung", ["Flachgründung", "Mehrere Fundamente", "Zeitsetzung", "Bohrpfahl", "Pfahl quer belastet", "Balken auf Boden"]), ("Baugrube", ["Baugrubenwand", "Unterfangung", "Auftrieb", "Hydraulischer Grundbruch", "Wasserhaltung"]), ("Böschung & Stützwand", ["Böschung", "Stützwand"]),
               ("Versickerung", ["Versickerung"]),
               ("Prüfung", ["Prüfung"])],
        "en": [("Foundation", ["Shallow foundation", "Several footings", "Time settlement", "Bored pile", "Laterally loaded pile", "Beam on ground"]), ("Excavation", ["Excavation wall", "Underpinning", "Uplift", "Hydraulic heave", "Dewatering"]), ("Slope & retaining wall", ["Slope", "Retaining wall"]),
               ("Infiltration", ["Infiltration"]),
               ("Validation", ["Validation"])]}


def _places(lang):
    """(mode, tab, session state key of the module, module) of every page."""
    return [("ground", name, "", "") for name in GROUND[lang]] + [
        ("calc", tab, f"module.{i}.{lang}" if len(mods) > 1 else "", mod) for i, (tab, mods) in enumerate(CALC[lang]) for mod in mods]


def _go(at, place, lang="de"):
    mode, tab, key, module = place
    at.session_state["mode"], at.session_state[f"{mode}.{lang}"] = mode, tab
    if key:
        at.session_state[key] = module
    return _run(at)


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
    for place in _places(lang):
        _go(at, place, lang)
        assert next(tab for tab in at.tabs if tab.label == place[1]).children, place
        assert not at.error, [e.value for e in at.error]
    assert f"{len(benchmarks.run())} " in _html(at)


def test_empty_project():
    at = _button(_run(AppTest.from_file(APP, default_timeout=90)), "add")
    for place in _places("de"):
        _go(at, place)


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


@pytest.mark.parametrize("place", [v for v in _places("de") if v[0] == "calc" and v[1] != "Prüfung"], ids=lambda v: v[3])
def test_cleared_fields_do_not_break_a_page(place):
    at = _go(_open(), place)
    for i in range(len(at.number_input)):
        field = at.number_input[i]
        old, key = field.value, field.key
        field.set_value(None)
        _run(at)
        next(n for n in at.number_input if n.key == key).set_value(old)
        _run(at)


def test_slope_search():
    at = _go(_open(), next(v for v in _places("de") if v[3] == "Böschung"))
    _button(at, "calculate")
    assert "Geländebruch" in _html(at)


@pytest.mark.parametrize("module, store, values", [
    ("Böschung", "slope", {"method": "block", "nailed": True}), ("Böschung", "slope", {"method": "line"}),
    ("Böschung", "slope", {"lake": True}), ("Böschung", "slope", {"lake": True, "method": "block"}), ("Stützwand", "wall", {"kind": "gabione", "stepped": "back"}),
    ("Stützwand", "wall", {"kind": "gewicht", "raised": .5}), ("Pfahl quer belastet", "lateral", {"fixed": "fixed", "ks": "linear", "mg": 50.0}), ("Balken auf Boden", "beam", {"mode": "own"})])
def test_every_variant(module, store, values):
    at = _open()
    at.session_state["project"].calc[store] = values
    _go(at, next(v for v in _places("de") if v[3] == module))
    if module == "Böschung":
        _button(at, "calculate")
    assert "class='answer'" in _html(at) and not at.error


def test_open_water_in_a_section():
    at = _open()
    p = at.session_state["project"]
    for u in p.units:                       # the peat of the example has no strength on purpose
        u.phi, u.c = u.phi or 20.0, u.c or 2.0
    p.calc["slope"] = {"mode": "section", "lake": True, "state": "end"}
    _go(at, next(v for v in _places("de") if v[3] == "Böschung"))
    _button(at, "calculate")
    assert not at.error and "class='answer'" in _html(at) and "Freies Wasser" in _html(at)


@pytest.mark.parametrize("lang", ["de", "en"])
def test_laboratory_trials(lang):
    from geo import trials
    from geo.model import Trial
    at = _open(lang)
    p = at.session_state["project"]
    p.trials = [Trial(f"v{i}", k, k, "h1", 2.2, data) for i, (k, data) in enumerate(TRIALS.items())]
    place = ("ground", GROUND[lang][4], "", "")
    for kind in trials.KINDS:
        field = kind in trials.FIELD
        at.session_state["fieldkind" if field else "labkind"] = kind
        _go(at, ("ground", GROUND[lang][5], "", "") if field else place, lang)
        assert "class='answer'" in _html(at), kind
        assert not at.error
    at.session_state["labkind"] = "shear"
    _go(at, place, lang)
    unit = p.unit(next(la for la in p.holes[0].layers if la.bottom > 2.2).unit)
    at.session_state[f"ground.{lang}"] = place[1]
    _button(at, "input")
    assert (unit.phi, unit.c, unit.confirmed) == (32.4, 8.5, False)


TRIALS = {
    "shear": {"rows": [[50, 41, 30], [100, 71, 55], [200, 136, 110]]},
    "proctor": {"rows": [[8, 1.78, None], [10, 1.86, None], [12, 1.91, None], [14, 1.88, None], [16, 1.80, None]], "field_rho": 1.84},
    "oedometer": {"rows": [[0, 0], [25, .2], [50, .34], [100, .55], [200, .82], [400, 1.14], [100, 1.08]], "rho_d": 1.6, "rho_s": 2.7},
    "density": {"volume": 480.0, "mass": 912.0, "w": 14.0, "loose": 1.45, "dense": 1.80},
    "water": {"rows": [[21.4, 96.2, 84.9]]}, "grain": {"rows": [[40, 60, 152.5, 140]]}, "loi": {"rows": [[20, 35, 34.4]]},
    "triaxial": {"rows": [[200, 120, 102], [400, 230, 200], [600, 356, 299]]}, "uu": {"rows": [[100, 80], [200, 84], [300, 83]]},
    "kconst": {"rows": [[300, 350, 50]], "length": 30, "area": 177, "temp": 20}, "kfall": {"rows": [[0, 50], [90, 39], [180, 30]], "length": 20, "area": 10, "pipe": .4, "temp": 20},
    "plate": {"rows": [[.01, 0], [.08, .75], [.16, 1.62], [.24, 2.41], [.5, 4.83], [.25, 4.55], [.01, 3.12], [.08, 3.55], [.24, 4.31], [.42, 4.92]], "need_ev2": 45, "ratio": 2.3},
    "thiem": {"rows": [[10, 1.4], [30, 1.088], [90, .716]], "q": 9.12, "thick": 7},
    "pump": {"rows": [[1, .23], [4, .45], [10, .6], [33, .753], [95, .873], [300, .99], [830, 1.088]], "q": 9.12, "r": 30, "thick": 7},
    "slug": {"rows": [[60, .59], [120, .38], [180, .245]], "rc": 50, "rw": 50, "length": 8},
    "uniaxial": {"rows": [[0, 0], [2, 150], [4, 260], [6, 310], [8, 300]]},
}


@pytest.mark.parametrize("lang", ["de", "en"])
def test_filter_series_and_cone(lang):
    at = _open(lang)
    p = at.session_state["project"]
    at.session_state["labkind"] = "filter"
    _go(at, ("ground", GROUND[lang][4], "", ""), lang)
    assert "class='answer'" in _html(at) and "NRCS" in _html(at) and not at.error
    prefix = "p1.series"
    at.session_state[prefix] = "m1"
    _go(at, ("ground", GROUND[lang][6], "", ""), lang)
    at.session_state[f"ground.{lang}"] = GROUND[lang][6]    # the test runner does not send the open tab again
    _button(at, "input")
    assert [w.depth for w in p.hole("h5").water][-1] == 2.58
    at.session_state[prefix] = "m2"
    _go(at, ("ground", GROUND[lang][6], "", ""), lang)
    assert "class='answer'" in _html(at) and not at.error
    _go(at, ("ground", GROUND[lang][0], "", ""), lang)
    at.session_state["p1.hole"] = "h7"
    _go(at, ("ground", GROUND[lang][0], "", ""), lang)
    assert any(n.label == "Nkt" for n in at.number_input) and len(at.dataframe) >= 1 and not at.error
