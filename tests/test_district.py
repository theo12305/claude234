"""District heating (ghe_web/district): the network calculation against hand calculations, and the separate step
on the page, which must not touch the borehole or well inputs."""
import math
import pathlib

import pytest
from streamlit.testing.v1 import AppTest

from ghe_web.district import network

APP = str(pathlib.Path(__file__).resolve().parents[1] / "app.py")


def test_water_properties():
    rho, nu = network.water(20.0)
    assert rho == pytest.approx(998.2, abs=0.5)
    assert nu * rho == pytest.approx(1.002e-3, rel=0.01)


def test_simultaneity_winter():
    assert network.simultaneity(1) == 1.0
    values = [network.simultaneity(n) for n in (2, 10, 50, 200, 1000)]
    assert values == sorted(values, reverse=True)
    assert network.simultaneity(1000) == pytest.approx(0.45, abs=0.01)


def test_heat_loss_by_hand():
    v = network.defaults()
    p = network.pipe(next(r for r in network.PIPES if r[0] == 50), "Insulation series 2")
    depth = 0.8 + 0.07 + 1.5 * network.SURFACE_RESISTANCE
    r = math.log(4 * depth / 0.14) / (2 * math.pi * 1.5) + math.log(0.14 / 0.0603) / (2 * math.pi * 0.027) \
        + math.log(math.sqrt(1 + (2 * depth / 0.29) ** 2)) / (2 * math.pi * 1.5)
    assert network.loss_per_trench_metre(p, v) == pytest.approx((75 + 45 - 20) / r)
    # a thicker insulation series loses less, a hotter flow more
    p3 = network.pipe(next(r for r in network.PIPES if r[0] == 50), "Insulation series 3")
    assert network.loss_per_trench_metre(p3, v) < network.loss_per_trench_metre(p, v)
    assert network.loss_per_trench_metre(p, {**v, "dh_T_flow": 90.0}) > network.loss_per_trench_metre(p, v)


def test_network_sizing():
    v = network.defaults()
    net = network.calculate(v)
    # pipes get smaller towards the end of the line and stay under the maximum gradient
    dns = [s.pipe.dn for s in net.segments]
    assert dns == sorted(dns, reverse=True)
    assert all(s.gradient <= v["dh_R_max"] for s in net.segments)
    assert net.design_load_kw == pytest.approx(v["dh_peak_kw"] * network.simultaneity(20))
    flow = net.design_load_kw / (4.19 * network.water(75)[0] * 30) * 3600
    assert net.flow_m3h == pytest.approx(flow)
    assert net.fed_in_mwh == pytest.approx(net.demand_mwh + net.loss_mwh)
    assert 0.05 < net.loss_share < 0.30
    assert net.heat_density == pytest.approx(540 / (600 + 20 * 12))
    assert sum(r["Length [m]"] for r in network.lines(net) if r["Line"] == "main") == pytest.approx(600)
    # twice the load: a bigger pipe at the inlet
    assert network.calculate({**v, "dh_peak_kw": 600.0}).inlet.pipe.dn > net.inlet.pipe.dn


def test_inputs_are_checked_and_cleaned():
    v = network.defaults()
    assert network.errors(v) == []
    assert network.errors({**v, "dh_T_return": 70.0})
    assert network.clean({"dh_connections": 5, "dh_T_flow": "x", "dh_series": "nope"}) == \
        {**v, "dh_connections": 5}


@pytest.mark.parametrize("source,mode,language", [("Borehole", "simple", "en"), ("Borehole", "expert", "de"),
                                                  ("Groundwater", "simple", "en")])
def test_district_heating_step(source, mode, language):
    at = AppTest.from_file(APP, default_timeout=600)
    at.session_state["language"] = language
    at.session_state["ui_mode"] = mode
    at.run()
    at.checkbox(key="welcome.district").check()
    at.run()
    labels = {"Borehole": ("Borehole", "Erdwärmesonden"), "Groundwater": ("Groundwater", "Grundwasser")}[source]
    next(b for b in at.button if any(x in b.label for x in labels)).click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert any("Fernwärme" in tab.label or "District heating" in tab.label for tab in at.tabs)
    if language == "de":  # the test runner cannot click on after a German drop-down (its format_func)
        return
    before = at.session_state["project"][1]
    # the building load of the Loads step can be taken over (default: building load)
    take = next(b for b in at.button if b.key and b.key.endswith("district.take"))
    take.click()
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    values = at.session_state["plugin_data"]["district"]["values"]
    assert values["dh_peak_kw"] == pytest.approx(210.0)
    assert at.session_state["project"][1] is before  # nothing of the heat source changed
    # switched off: the step is gone
    next(b for b in at.button if b.key and b.key.endswith("district.off")).click()
    at.run()
    assert not any("Fernwärme" in tab.label or "District heating" in tab.label for tab in at.tabs)
