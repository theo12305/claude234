"""Engineering improvements of 2026-12: number of boreholes for a maximum length, flow rate variants, more design
checks, individual borehole lengths, the weekly data sources check and small fixes."""
import copy
import importlib.util
import io
import pathlib
import zipfile

import numpy as np
import pandas as pd
import pytest

from ghe_web.core import analysis, checks, geometry, model
from ghe_web.i18n import fmt
from ghe_web.inputs import SectionInput
from ghe_web.inputs import registry as input_registry

ROOT = pathlib.Path(__file__).resolve().parents[1]


def office(n_1=3, n_2=4, **flow):
    """120 kW heating (1800 h), 50 kW cooling (500 h) on a small field: boreholes far too long for one field."""
    inputs = model.default_inputs()
    inputs["borefield"].values.update(N_1=n_1, N_2=n_2)
    load = input_registry.get("load").variant("annual_building").defaults()
    load.update(peak_heating_kw=120.0, full_load_hours_heating=1800.0, peak_cooling_kw=50.0,
                full_load_hours_cooling=500.0)
    inputs["load"] = SectionInput("annual_building", load)
    if flow:
        variant = flow.pop("variant")
        inputs["flow"] = SectionInput(variant, {**input_registry.get("flow").variant(variant).defaults(), **flow})
    return inputs


def titles(found):
    return {c.title: c.level for c in found}


def test_project_text_does_not_depend_on_the_order_the_sections_were_read():
    inputs = model.default_inputs()
    reversed_inputs = dict(reversed(list(inputs.items())))
    assert model.to_json(inputs) == model.to_json(reversed_inputs)


def test_minus_zero_is_shown_as_zero():
    assert fmt("{x:.1f} °C", x=-0.01) == "0.0 °C"
    assert fmt("{x:.1f}", x=-0.06) == "-0.1"
    assert fmt("{x:g}", x=-0.0) == "0"


def test_field_candidates_keep_the_proportions_and_grow():
    inputs = office(3, 6)
    grids = model.field_candidates(inputs)
    counts = [a * b for a, b in grids]
    assert counts == sorted(counts) and len(set(counts)) == len(counts)
    assert all(0.5 / 1.5 <= a / b <= 0.5 * 1.5 for a, b in grids if a * b > 8)
    assert max(counts) <= model.MAX_SEARCHED


def test_size_the_number_of_boreholes_for_a_maximum_length():
    inputs = model.default_inputs()  # a small house: 10 kW, monthly ground load
    load = input_registry.get("load").variant("annual_building").defaults()
    load.update(peak_heating_kw=24.0, full_load_hours_heating=2000.0, peak_cooling_kw=0.0)
    inputs["load"] = SectionInput("annual_building", load)
    inputs["borefield"].values.update(N_1=1, N_2=1)
    inputs["calculation"] = SectionInput("size_count", {"H_max": 99.0})
    found = model.resolve_count(inputs)
    assert found["calculation"].variant == "size"
    n = found["borefield"].values["N_1"] * found["borefield"].values["N_2"]
    assert model.size(found).borehole_length <= 99.0
    # one borehole fewer (the previous grid) does not fit
    grids = model.field_candidates(inputs)
    before = grids[[a * b for a, b in grids].index(n) - 1]
    assert model.size(model._with_field(inputs, before)).borehole_length > 99.0
    assert model.size(inputs).number_of_boreholes == n  # size() resolves it as well


@pytest.mark.parametrize("variant, extra", [("constant_field", {"mfr_field": 7.2}), ("delta_t", {}),
                                            ("constant_per_borehole", {"series_factor": 2})])
def test_flow_rate_variants_size_and_give_hydraulics(variant, extra):
    inputs = office(variant=variant, **extra)
    result = model.size(inputs)
    values = analysis.key_results(result, inputs).values
    assert result.reynolds and values["dp_kpa"] > 0 and values["pump_electric_w"] > 0
    if variant == "constant_field":  # 7.2 kg/s over 12 boreholes = 0.6 kg/s each, as the default
        base = model.size(office())
        assert result.borehole_length == pytest.approx(base.borehole_length, rel=1e-6)
        assert values["mfr_borehole"] == pytest.approx(0.6)
    if variant == "delta_t":  # flow from 3 K at the peak extraction
        assert values["mfr_borehole"] > 0.6


def test_flow_in_series_doubles_the_flow_per_borehole():
    parallel = office(variant="constant_field", mfr_field=7.2)
    series = office(variant="constant_field", mfr_field=7.2, series_factor=2)
    v_p = analysis.key_results(model.size(parallel), parallel).values
    v_s = analysis.key_results(model.size(series), series).values
    assert v_s["mfr_borehole"] == pytest.approx(2 * v_p["mfr_borehole"])


def test_design_check_flags_long_boreholes_pressure_drop_and_ground_model():
    inputs = office()
    result = model.size(inputs)
    found = titles(checks.result_checks(result, inputs, analysis.key_results(result, inputs)))
    assert result.borehole_length > 250
    assert found["Borehole length"] == checks.WARNING
    assert found["Pressure drop"] == checks.WARNING
    assert found["Ground temperature model"] == checks.WARNING
    assert "Temperature difference in the borehole" in found


def test_design_check_is_fine_for_a_usual_design():
    inputs = office(6, 8)
    result = model.size(inputs)
    found = titles(checks.result_checks(result, inputs, analysis.key_results(result, inputs)))
    assert 40 < result.borehole_length < 150
    assert found["Borehole length"] == checks.FINE and found["Pressure drop"] == checks.FINE
    assert "Ground temperature model" not in found


def _uneven(calculation: str):
    inputs = model.default_inputs()
    v = input_registry.get("borefield").variant("custom").defaults()
    v.update(points=((0, 0), (6, 0), (0, 6), (6, 6)), H=100.0)
    inputs["borefield"] = SectionInput("custom", v)
    load = input_registry.get("load").variant("monthly").defaults()
    load.update(baseload_extraction=(6000,) * 12, baseload_injection=(0,) * 12, peak_extraction=(20,) * 12,
                peak_injection=(0,) * 12)
    inputs["load"] = SectionInput("monthly", load)
    inputs["calculation"] = SectionInput(calculation, {})
    return inputs


def test_individual_lengths_change_the_temperatures_in_check_mode():
    equal = _uneven("check")
    uneven = copy.deepcopy(equal)
    uneven["borefield"].values["lengths"] = (60.0, 60.0, 140.0, 140.0)
    assert model.individual_lengths(uneven) == (60.0, 60.0, 140.0, 140.0)
    r_equal, r_uneven = model.size(equal), model.size(uneven)
    assert r_uneven.borehole_length == pytest.approx(100.0)
    # GHEtool alone gives the equal-length answer; with the pygfunction g-function the field is different
    low_equal = r_equal.temperatures["Average fluid (peak extraction)"].min()
    low_uneven = r_uneven.temperatures["Average fluid (peak extraction)"].min()
    assert abs(low_uneven - low_equal) > 0.3
    found = titles(checks.input_checks(uneven))
    assert found["Individual borehole lengths"] == checks.FINE


def test_individual_lengths_are_reported_as_unused_when_sizing():
    inputs = _uneven("size")
    inputs["borefield"].values["lengths"] = (60.0, 60.0, 140.0, 140.0)
    assert titles(checks.input_checks(inputs))["Individual borehole lengths"] == checks.WARNING
    inputs["borefield"].values["lengths"] = (60.0, 60.0)
    assert "borefield" in model.validate(inputs)


def test_individual_lengths_survive_a_project_file():
    inputs = _uneven("check")
    inputs["borefield"].values["lengths"] = (80.0, 90.0, 110.0, 120.0)
    assert model.from_json(model.to_json(inputs))[1]["borefield"].values["lengths"] == (80.0, 90.0, 110.0, 120.0)


def test_shapefile_lengths_are_read_from_an_attribute():
    import shapefile
    shp, shx, dbf = io.BytesIO(), io.BytesIO(), io.BytesIO()
    with shapefile.Writer(shp=shp, shx=shx, dbf=dbf, shapeType=shapefile.POINT) as w:
        w.field("Nr", "N")
        w.field("Laenge", "N", decimal=1)
        for i, (x, y, h) in enumerate(((0, 0, 80), (6, 0, 95.5), (0, 6, 120))):
            w.point(x, y)
            w.record(i + 1, h)
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for ext, part in (("shp", shp), ("shx", shx), ("dbf", dbf)):
            z.writestr(f"field.{ext}", part.getvalue())
    result = geometry.read_shapefile({"field.zip": buf.getvalue()})
    assert result.lengths == [80.0, 95.5, 120.0]
    assert any("Laenge" in note for note in result.notes)


def test_layout_table_hides_the_positions():
    from ghe_web.results.cache import layout_table
    table = pd.DataFrame([{"Layout": "Box", "Boreholes": 4, "points": ((0, 0), (1, 1))}])
    assert "points" not in layout_table(table)


def _check_sources():
    spec = importlib.util.spec_from_file_location("check_sources", ROOT / "tools" / "check_sources.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_data_sources_check_reports_only_new_failures():
    cs = _check_sources()
    known = cs.known_failures("NI | parcel by number\nall | Overpass *\n# comment\n")
    result = {"global": {"Overpass a": {"ok": False, "detail": "x"}, "Nominatim search": {"ok": True, "detail": ""}},
              "states": {"NI": {"name": "Niedersachsen", "parcel by number": {"ok": True, "detail": "ok"},
                                "buildings": {"ok": False, "detail": "HTTP 503"}}}}
    new, fixed = cs.compare_with_known(result, known)
    assert [(s, n) for s, n, _ in new] == [("NI", "buildings")]
    assert [(s, n) for s, n, _ in fixed] == [("NI", "parcel by number")]
    assert "Working again" in cs.changes_report(new, fixed)
    assert cs.known_failures()  # the list in the repository reads


# ---------------------------------------------------------------- 2026-12-23: heat pump outlet minimum, sized length

def _coldest(result):
    bf = result.borefield
    bf.calculate_temperatures(result.borehole_length)
    return float(np.min(bf.results.peak_extraction)), float(np.min(bf.results.peak_extraction_inlet))


def test_sizing_keeps_the_minimum_heat_pump_outlet_temperature():
    inputs = office(3, 4)
    inputs["limits"].values.update(T_min=-3.0, T_min_inlet=-3.0)
    kept = model.size(inputs)
    average, inlet = _coldest(kept)
    assert inlet >= -3.0 - model.LIMIT_TOLERANCE and average >= -3.0 - model.LIMIT_TOLERANCE
    inputs["limits"].values["T_min_inlet"] = -20.0  # only the average fluid counts
    free = model.size(inputs)
    assert _coldest(free)[1] < -3.5 and kept.borehole_length > free.borehole_length * 1.03
    key = analysis.key_results(kept, {**inputs, "limits": SectionInput("average_fluid", {
        **inputs["limits"].values, "T_min_inlet": -3.0})})
    rows = dict((label, value) for label, value, _ in key.rows)
    assert rows["Length determined by"] == "heating (minimum heat pump outlet temperature)"
    assert "Lowest heat pump outlet temperature" in rows


def test_delta_t_flow_sizing_keeps_the_average_limit():
    """GHEtool's L2 sizing passes the peak power in W where the flow from a temperature difference expects kW, so
    its length is too short; the length is corrected on the calculated temperatures."""
    inputs = model.default_inputs()
    inputs["flow"] = SectionInput("delta_t", input_registry.get("flow").variant("delta_t").defaults())
    result = model.size(inputs)
    average, inlet = _coldest(result)
    assert average >= inputs["limits"].values["T_min"] - model.LIMIT_TOLERANCE
    assert inlet >= inputs["limits"].values["T_min_inlet"] - model.LIMIT_TOLERANCE
    checks_found = titles(checks.result_checks(result, inputs, analysis.key_results(result, inputs)))
    assert checks_found["Temperature limits"] == checks.FINE


def test_reports_show_the_sized_length_not_the_start_value():
    from ghe_web.downloads import excel, pdf_report
    inputs = model.default_inputs()
    result = model.size(inputs)
    shown = model.as_sized(result, inputs)
    assert shown["borefield"].values["H"] == pytest.approx(result.borehole_length, abs=0.01)
    assert inputs["borefield"].values["H"] == 100.0  # the entered start value stays in the project
    table = excel.inputs_table(shown, sized=True)
    row = table[table.iloc[:, 1] == "Borehole length (sized)"]
    assert len(row) == 1 and float(row.iloc[0, 2]) == pytest.approx(result.borehole_length, abs=0.01)
    blocks = dict(pdf_report._input_rows(shown, sized=True))
    assert any(label == "Borehole length (sized)" for label, _ in blocks["Borefield"])


def test_sizing_the_count_on_an_irregular_field_spreads_the_boreholes():
    points = tuple((6.0 * i, 6.0 * j) for j in range(6) for i in range(10))  # 60 positions, 54 m × 30 m
    inputs = model.default_inputs()
    v = input_registry.get("borefield").variant("custom").defaults()
    v.update(points=points, lengths=tuple(float(80 + k) for k in range(60)))
    inputs["borefield"] = SectionInput("custom", v)
    few = model._with_field(inputs, 6)["borefield"].values
    xs, ys = zip(*few["points"])
    assert max(xs) - min(xs) > 40 and max(ys) - min(ys) > 20  # over the whole field, not the first row
    assert [points.index(p) for p in few["points"]] == sorted(points.index(p) for p in few["points"])
    assert few["lengths"] == tuple(80.0 + points.index(p) for p in few["points"])  # each keeps its length
    more = set(model._with_field(inputs, 7)["borefield"].values["points"])
    assert set(few["points"]) <= more  # a larger field only adds boreholes


def test_excel_summary_holds_numbers_with_units_beside_them():
    from ghe_web import i18n
    from ghe_web.downloads import excel
    assert excel.split_value("325.7 m") == (325.7, "m")
    assert excel.split_value("-1.25 °C") == (-1.25, "°C")
    assert excel.split_value("+0.4 K") == (0.4, "K")
    assert excel.split_value("1,234 MWh") == (1234, "MWh")
    assert excel.split_value("passed") == ("passed", "")
    assert excel.split_value("12 MWh extracted, 3 MWh injected") == ("12 MWh extracted, 3 MWh injected", "")
    with i18n.using("de"):
        assert excel.split_value("1.234,5 MWh") == (1234.5, "MWh")
    inputs = model.default_inputs()
    table = excel.summary_table(model.size(inputs), inputs)
    values = dict(zip(table["Item"], zip(table["Value"], table["Unit"])))
    assert isinstance(values["Borehole length"][0], float) and values["Borehole length"][1] == "m"
    assert isinstance(values["Lowest average fluid temperature"][0], float)
    assert values["Lowest average fluid temperature"][1] == "°C"
