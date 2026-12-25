"""District heating on the page (Streamlit): the box on the start page and the step of its own with inputs,
drawings and results. The inputs are kept with the project (``plugin_data("district")``), apart from the inputs
of the heat source, so the borehole and well results stay the same."""
from __future__ import annotations

import altair as alt
import pandas as pd
import streamlit as st

from ghe_web.district import drawing, network
from ghe_web.i18n import fmt, t
from ghe_web.page import fields, look
from ghe_web.page.state import Page
from ghe_web.results.registry import plugin_data

KEY = "district"
STEP_LABEL = ":material/local_fire_department: District heating"
COLUMNS = {"Line": "Line", "Segments": "Segments", "DN": "DN", "Jacket [mm]": "Jacket [mm]",
           "Length [m]": "Length [m]", "Connections": "Connections", "Load [kW]": "Design load [kW]",
           "Flow [m³/h]": "Flow rate [m³/h]", "Velocity [m/s]": "Velocity [m/s]",
           "Pressure gradient [Pa/m]": "Pressure gradient [Pa/m]", "Heat loss [W/m]": "Heat loss [W/m]"}
LINES = {"main": "Distribution line", "house connection": "House connection"}


def enabled() -> bool:
    return bool(plugin_data(KEY).get("on"))


def _switch(on: bool) -> None:
    plugin_data(KEY)["on"] = on


def start_box() -> None:
    """The box on the start page: district heating as an extra, separate step."""
    with st.container(border=True, key="welcome_district"):
        st.checkbox(t("District heating"), value=enabled(), key="welcome.district",
                    on_change=lambda: _switch(st.session_state["welcome.district"]),
                    help=t("A warm two-pipe network (flow and return) that delivers heat from a heat plant to the "
                           "buildings. Pipe sizes, heat losses, linear heat density and pump power, calculated on "
                           "their own."))
        st.caption(t("Adds a separate step for a district heating network. The borehole and well results stay the "
                     "same."))


def _values() -> dict:
    data = plugin_data(KEY)
    data["values"] = network.clean(data.get("values"))
    return data["values"]


def _load_of_project(page: Page) -> tuple[float, float] | None:
    """(peak kW, MWh/yr) of the building load entered in the Loads step, or None for a ground load."""
    load = page.inputs.get("load")
    if load is None:
        return None
    v = load.values
    if load.variant == "annual_building":
        return v["peak_heating_kw"], v["peak_heating_kw"] * v["full_load_hours_heating"] / 1000 + v.get("dhw_mwh", 0)
    if load.variant == "hourly" and isinstance(v.get("profile"), dict) and v["profile"].get("heating"):
        heating = v["profile"]["heating"]
        return max(heating), sum(heating) / 1000
    return None


def _card(key: str, title: str, props, values: dict, prefix: str, simple: bool, figure=None, about: str = "") -> None:
    with st.container(border=True):
        st.markdown(look.section_heading(key, title), unsafe_allow_html=True, help=about or None)
        if figure is None:
            fields.field_grid(list(props), values, prefix, 3 if simple else 4)
            return
        form, side = st.columns([3, 2], gap="large")
        with form:
            fields.field_grid(list(props), values, prefix, 2 if simple else 3, False)
        with side:
            look.show_figure(figure(values))


def _draw_inputs(page: Page, values: dict) -> None:
    prefix = f"{page.gen}.{KEY}"
    found = _load_of_project(page)
    if found is not None:
        peak, mwh = found

        def take() -> None:
            st.session_state[f"{prefix}.dh_peak_kw"] = float(round(peak, 1))
            st.session_state[f"{prefix}.dh_demand_mwh"] = float(round(mwh, 1))
        st.button(t("Take over the building load of the Loads step ({peak:,.0f} kW, {mwh:,.0f} MWh/yr)", peak=peak,
                    mwh=mwh), icon=":material/input:", on_click=take, key=f"{prefix}.take")
    _card("dh_buildings", t("Connected buildings"), network.BUILDINGS, values, prefix, page.simple)

    def sketch(fig_of):
        def draw(v):
            try:
                net = network.calculate(v) if not network.errors(v) else network.calculate(network.defaults())
            except Exception:
                net = network.calculate(network.defaults())
            return look.figure_svg(fig_of(v, net))
        return draw
    _card("dh_network", t("Network"), network.NETWORK, values, prefix, page.simple, sketch(drawing.route),
          t("Two-pipe network: flow and return in separate plastic jacket pipes in one trench."))
    _card("dh_laying", t("Laying and soil"), network.LAYING, values, prefix, page.simple, sketch(drawing.trench))
    if page.simple:
        with st.expander(t("More options ({n})", n=len(network.DETAILS)), icon=":material/tune:"):
            fields.field_grid(list(network.DETAILS), values, prefix, 3)
    else:
        _card("dh_details", t("Hydraulics and insulation"), network.DETAILS, values, prefix, page.simple)


def _loss_chart(values: dict) -> alt.LayerChart:
    rows = pd.DataFrame(network.loss_over_flow_temperature(values))
    x = alt.X("T:Q", title=t("Flow temperature [°C]"), scale=alt.Scale(zero=False), axis=alt.Axis(tickMinStep=5))
    y = alt.Y("share:Q", title=t("Heat losses [% of the heat fed in]"), scale=alt.Scale(zero=False))
    line = alt.Chart(rows).mark_line(point=alt.OverlayMarkDef(color="#d1495b"), color="#d1495b").encode(
        x, y, tooltip=[alt.Tooltip("T:Q", title=t("Flow temperature [°C]")),
                       alt.Tooltip("share:Q", title=t("Heat losses [%]"), format=".1f"),
                       alt.Tooltip("mwh:Q", title=t("Heat losses [MWh/yr]"), format=",.0f")])
    now = alt.Chart(pd.DataFrame([{"T": values["dh_T_flow"]}])).mark_rule(color="#64748b", strokeDash=[4, 3]) \
        .encode(x=alt.X("T:Q"))
    return (line + now).properties(height=240)


def _table(net: network.Network) -> pd.DataFrame:
    rows = []
    for r in network.lines(net):
        rows.append({t(COLUMNS[k]): (t(LINES[v]) if k == "Line" else v) for k, v in r.items()})
    return pd.DataFrame(rows)


def _results(values: dict) -> None:
    problems = network.errors(values)
    for msg in problems:
        st.error(msg, icon=":material/error:")
    if problems:
        return
    net = network.calculate(values)
    notes = network.notes(values, net)
    warnings = sum(n.level == "warning" for n in notes)
    chips = [("warn", t("{n} warning(s)", n=warnings))] if warnings else [("ok", t("fine"))]
    st.markdown(look.section_heading("dh_result", t("District heating result")), unsafe_allow_html=True)
    look.answer_card(True, t("Pipe at the network inlet"), fmt("DN {dn}", dn=net.inlet.pipe.dn),
                     t("{q:,.0f} kW design load at the inlet (simultaneity factor {g:.2f}), {loss:.0f} % heat losses",
                       q=net.design_load_kw, g=net.simultaneity, loss=net.loss_share * 100), chips)
    look.tiles([
        (":material/local_fire_department: " + t("Heat fed into the network"), fmt("{x:,.0f} MWh/yr", x=net.fed_in_mwh),
         t("demand {d:,.0f} + losses {l:,.0f} MWh/yr", d=net.demand_mwh, l=net.loss_mwh), "warm"),
        (":material/device_thermostat: " + t("Heat losses"), fmt("{x:,.1f} kW", x=net.loss_kw),
         t("{w:,.1f} W per metre of trench on average", w=net.loss_kw * 1000 / net.trench_m), "cold"),
        (":material/straighten: " + t("Linear heat density [MWh/(m·yr)]"), fmt("{x:,.2f}", x=net.heat_density),
         t("over {m:,.0f} m of trench, house connections included", m=net.trench_m), ""),
        (":material/water_drop: " + t("Design flow rate"), fmt("{x:,.1f} m³/h", x=net.flow_m3h),
         t("at {dt:.0f} K temperature difference", dt=values["dh_T_flow"] - values["dh_T_return"]), ""),
        (":material/speed: " + t("Pump head"), fmt("{x:,.2f} bar", x=net.dp_bar),
         t("furthest building, flow and return"), ""),
        (":material/bolt: " + t("Pump power"), fmt("{x:,.2f} kW", x=net.pump_kw),
         t("electric, at the design point"), ""),
    ])
    for n in notes:
        if n.level == "warning":
            st.warning(n.text, icon=":material/warning:")
        else:
            st.success(n.text, icon=":material/check_circle:")
    st.markdown(f"**{t('Pipes')}**", help=t("Consecutive segments with the same pipe are joined into one line. The "
                                             "values are the largest of the joined segments."))
    table = _table(net)
    st.dataframe(table, hide_index=True, width="stretch", column_config={
        t("Length [m]"): st.column_config.NumberColumn(format="%.0f"),
        t("Jacket [mm]"): st.column_config.NumberColumn(format="%.0f"),
        t("Design load [kW]"): st.column_config.NumberColumn(format="%.0f"),
        t("Flow rate [m³/h]"): st.column_config.NumberColumn(format="%.2f"),
        t("Velocity [m/s]"): st.column_config.NumberColumn(format="%.2f"),
        t("Pressure gradient [Pa/m]"): st.column_config.NumberColumn(format="%.0f"),
        t("Heat loss [W/m]"): st.column_config.NumberColumn(format="%.1f")})
    st.markdown(f"**{t('Heat losses over the flow temperature')}**",
                help=t("Same pipes and return temperature; the dashed line is the flow temperature entered."))
    look.show_chart(_loss_chart(values))
    st.download_button(t("Pipe table (CSV)"), table.to_csv(index=False).encode("utf-8-sig"), "district-heating.csv",
                       "text/csv", icon=":material/download:", on_click="ignore")
    look.caption(t("Calculated on its own, apart from the borehole and well sizing. The route is taken as one line "
                   "with the house connections spread evenly along it; the simultaneity factor follows Winter et "
                   "al. (2001), the heat losses EN 13941-1 for two single pipes in one trench, the pipes EN 253 with "
                   "steel service pipes. Heat losses use the design flow and return temperature all year. No costs."))


def tab(page: Page) -> None:
    """The District heating step, when it was switched on."""
    label = page.steps.get("district")
    if label is None or label not in page.step_tabs:
        return
    with page.step_tabs[label]:
        st.markdown(f"### {t('District heating network')}")
        st.caption(t("A warm two-pipe network from a heat plant to the buildings. It is worked out on its own and "
                     "does not change the borehole or well results."))
        values = _values()
        _draw_inputs(page, values)
        _results(values)
        st.button(t("Remove the district heating step"), icon=":material/close:", key=f"{page.gen}.{KEY}.off",
                  on_click=lambda: _switch(False),
                  help=t("Hides this step. The inputs stay in the project; tick the box on the start page to show "
                         "it again."))
