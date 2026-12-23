"""Design check: every warning about a design in one list, each marked problem, warning or fine.

Input checks work before a calculation; result checks are added once the inputs have been sized. No Streamlit
code here, so the list can be tested and reused (e.g. in a report).
"""
from __future__ import annotations

from dataclasses import dataclass

from ghe_web.core import analysis, model
from ghe_web.core.geometry import closest_pair
from ghe_web.i18n import fmt, t
from ghe_web.inputs import SectionInput
from ghe_web.inputs import registry as input_registry

PROBLEM, WARNING, FINE = "problem", "warning", "fine"
LENGTH_USUAL = (40.0, 250.0)  # m per borehole: outside this range a different number of boreholes is usually better
DP_HIGH_KPA = 80.0  # pressure drop per borehole above which the pump becomes large (50 kPa or less is common)
DEEP_FOR_CONSTANT_TG = 150.0  # m: below this the ground temperature rises noticeably with depth
DELTA_T_USUAL = (1.0, 5.0)  # K between inlet and outlet at peak extraction; heat pumps are designed for about 3 K
K_USUAL = (1.0, 4.5)  # W/(m·K): most soils and rocks; outside this range the value is worth checking
VDI_MAX_W_PER_M = 60.0  # upper end of the VDI 4640 rule of thumb for extraction


@dataclass
class Check:
    level: str  # PROBLEM, WARNING or FINE
    title: str
    detail: str
    section: str | None = None  # the input section to go to for a fix


def _spacing(inputs: dict[str, SectionInput]) -> tuple[float, int, str] | None:
    """Smallest spacing, number of boreholes and a short description of where it is."""
    bf = inputs["borefield"]
    v = bf.values
    if bf.variant == "rectangular":
        n = v["N_1"] * v["N_2"]
        sides = [b for b, count in ((v["B_1"], v["N_1"]), (v["B_2"], v["N_2"])) if count > 1]
        return (min(sides), n, "") if sides else None
    pair = closest_pair(list(v["points"]))
    if pair is None:
        return None
    return pair[0], len(v["points"]), t("boreholes {a} and {b}", a=pair[1], b=pair[2])


def input_checks(inputs: dict[str, SectionInput]) -> list[Check]:
    out = []
    errors = model.validate(inputs)
    for key, msgs in errors.items():
        for msg in msgs:
            out.append(Check(PROBLEM, t(input_registry.get(key).label), msg, key))
    for source in (model.warnings(inputs), model.cross_warnings(inputs)):
        for key, msgs in source.items():
            for msg in msgs:
                out.append(Check(WARNING, t(input_registry.get(key).label), msg, key))
    if "borefield" in errors:
        return out

    ground = inputs["ground"].values
    k = ground.get("k_s")
    layered = (ground.get("layers") or {}).get("use")
    # an unusual value already has its own warning (from the ground section) above
    if k is not None and not layered and K_USUAL[0] <= k <= K_USUAL[1]:
        out.append(Check(FINE, t("Ground conductivity"),
                         t("{k:.1f} W/(m·K) is in the usual range of {lo:g} to {hi:g} W/(m·K).", k=k,
                           lo=K_USUAL[0], hi=K_USUAL[1]), "ground"))

    lengths = model.individual_lengths(inputs)
    if lengths is not None:
        mode = inputs["calculation"].variant if "calculation" in inputs else "size"
        if mode == "check":
            out.append(Check(FINE, t("Individual borehole lengths"),
                             t("{n} boreholes from {lo:.0f} to {hi:.0f} m (average {avg:.0f} m). The g-function is "
                               "calculated with pygfunction for these lengths.", n=len(lengths), lo=min(lengths),
                               hi=max(lengths), avg=sum(lengths) / len(lengths)), "borefield"))
        else:
            out.append(Check(WARNING, t("Individual borehole lengths"),
                             t("The boreholes have their own lengths ({lo:.0f} to {hi:.0f} m), but sizing finds one "
                               "common length and does not use them. Choose \"Check a given length\" under "
                               "Calculation to calculate with them.", lo=min(lengths), hi=max(lengths)),
                             "calculation"))

    spacing = _spacing(inputs)
    if spacing is not None:
        b, n, where = spacing
        depth = inputs["borefield"].values["H"]
        where = f" ({where})" if where else ""
        if b < 5:
            out.append(Check(WARNING, t("Spacing between boreholes"),
                             t("The smallest spacing is {b:.1f} m{where}. VDI 4640 asks for at least 5 m (6 m for "
                               "boreholes deeper than 50 m).", b=b, where=where), "borefield"))
        elif b < 6 and depth > 50:
            out.append(Check(WARNING, t("Spacing between boreholes"),
                             t("The smallest spacing is {b:.1f} m{where} with {h:.0f} m long boreholes. VDI 4640 "
                               "asks for at least 6 m for boreholes deeper than 50 m.", b=b, where=where, h=depth),
                             "borefield"))
        else:
            out.append(Check(FINE, t("Spacing between boreholes"),
                             t("The smallest spacing is {b:.1f} m{where}.", b=b, where=where), "borefield"))
    return out


# The checks that need a result, by title (shown greyed out in the design check before a calculation)
AFTER_CALCULATION = ("Temperature limits", "Flow in the borehole", "Antifreeze", "Borehole length", "Ground balance",
                     "Specific heat extraction")


def result_checks(result: model.SizingResult, inputs: dict[str, SectionInput],
                  key: analysis.KeyResults) -> list[Check]:
    v = key.values
    out = []
    limits = inputs["limits"].values
    if v.get("margin_cold", 0) < -0.05 or v.get("margin_warm", 0) < -0.05:
        out.append(Check(PROBLEM, t("Temperature limits"),
                         t("The average fluid temperature goes beyond the limits: lowest {lo:.1f} °C (limit {t_min:g} "
                           "°C), highest {hi:.1f} °C (limit {t_max:g} °C). Make the boreholes longer or add "
                           "boreholes.", lo=v["t_min"], t_min=limits["T_min"], hi=v["t_max"], t_max=limits["T_max"]),
                         "borefield"))
    else:
        out.append(Check(FINE, t("Temperature limits"),
                         t("The average fluid temperature stays between {lo:.1f} and {hi:.1f} °C (limits {t_min:g} "
                           "and {t_max:g} °C).", lo=v["t_min"], hi=v["t_max"], t_min=limits["T_min"],
                           t_max=limits["T_max"]), "limits"))
    if "margin_inlet" in v:
        if v["margin_inlet"] < -0.05:
            out.append(Check(PROBLEM, t("Heat pump outlet temperature"),
                             t("The fluid leaving the heat pump (entering the borefield) gets down to {x:.1f} °C, "
                               "below its minimum of {limit:g} °C. Make the boreholes longer or add boreholes.",
                               x=v["t_inlet_min"], limit=limits["T_min_inlet"]), "borefield"))
        else:
            out.append(Check(FINE, t("Heat pump outlet temperature"),
                             t("The fluid leaving the heat pump (entering the borefield) stays at or above {x:.1f} °C "
                               "(minimum {limit:g} °C).", x=v["t_inlet_min"], limit=limits["T_min_inlet"]),
                             "limits"))

    if "Re" in v:
        re = v["Re"]
        if re < analysis.LAMINAR_RE:
            out.append(Check(WARNING, t("Flow in the borehole"),
                             t("The flow is laminar (Re = {re:,.0f}), which raises the borehole resistance. A higher "
                               "flow rate, smaller pipes or less antifreeze make it turbulent and can shorten the "
                               "boreholes.", re=re), "flow"))
        else:
            out.append(Check(FINE, t("Flow in the borehole"),
                             t("Re = {re:,.0f} ({regime}) at the coldest fluid.", re=re, regime=analysis.regime(re)),
                             "flow"))

    freezing = getattr(result.borefield.borehole.fluid_data, "freezing_point", None)
    coldest = v.get("t_inlet_min", v.get("t_min"))
    if isinstance(freezing, (int, float)) and coldest is not None:
        name = inputs["fluid"].values.get("name", "")
        if coldest < freezing + 3:
            out.append(Check(PROBLEM if coldest < freezing else WARNING, t("Antifreeze"),
                             t("The coldest fluid ({cold:.1f} °C) is within 3 K of the freezing point "
                               "({freezing:.1f} °C). Use more antifreeze or a higher minimum temperature.",
                               cold=coldest, freezing=freezing), "fluid"))
        else:
            out.append(Check(FINE, t("Antifreeze"),
                             t("{fluid} protects to {freezing:.1f} °C; the coldest fluid is {cold:.1f} °C.",
                               fluid=t(name), freezing=freezing, cold=coldest), "fluid"))

    if "drift_k" in v:
        drift = v["drift_k"]
        if abs(drift) > 2:
            out.append(Check(WARNING, t("Ground balance"),
                             t("The yearly lowest temperature changes by {d:+.1f} K over the simulation: the ground "
                               "is out of balance ({imb:+,.0f} MWh per year). Cooling in summer or a larger spacing "
                               "helps.", d=drift, imb=v["imbalance_mwh"]), "load"))
        else:
            out.append(Check(FINE, t("Ground balance"),
                             t("The yearly lowest temperature changes by only {d:+.1f} K over the simulation.",
                               d=drift), "load"))

    w = v.get("w_per_m_extraction")
    if w is not None and w > VDI_MAX_W_PER_M:
        out.append(Check(WARNING, t("Specific heat extraction"),
                         t("{w:.0f} W/m at peak is above the VDI 4640-2 guide value for normal ground (60 W/m; up to "
                           "84 W/m only in rock with a high conductivity). The simulation allows it, but check the "
                           "peak load and the ground values.", w=w), "load"))

    length = result.borehole_length
    if length > LENGTH_USUAL[1]:
        out.append(Check(WARNING, t("Borehole length"),
                         t("{h:.0f} m per borehole is longer than usual ({lo:g} to {hi:g} m): few drilling rigs reach "
                           "it, and the pressure drop and the permit become harder. Add boreholes, or choose \"Size "
                           "the number of boreholes\" under Calculation with a maximum length.", h=length,
                           lo=LENGTH_USUAL[0], hi=LENGTH_USUAL[1]), "borefield"))
    elif length < LENGTH_USUAL[0] and result.number_of_boreholes > 1:
        out.append(Check(WARNING, t("Borehole length"),
                         t("{h:.0f} m per borehole is shorter than usual ({lo:g} to {hi:g} m): fewer, longer "
                           "boreholes usually cost less to drill and connect.", h=length, lo=LENGTH_USUAL[0],
                           hi=LENGTH_USUAL[1]), "borefield"))
    else:
        out.append(Check(FINE, t("Borehole length"),
                         t("{h:.0f} m per borehole is in the usual range of {lo:g} to {hi:g} m.", h=length,
                           lo=LENGTH_USUAL[0], hi=LENGTH_USUAL[1]), "borefield"))

    if inputs["ground"].variant == "constant" and length > DEEP_FOR_CONSTANT_TG:
        out.append(Check(WARNING, t("Ground temperature model"),
                         t("The boreholes are {h:.0f} m long, but the ground temperature is the same at every depth. "
                           "Below about {d:g} m the geothermal gradient matters: choose \"Surface temperature + "
                           "gradient\" or \"Surface temperature + heat flux\" under Ground.", h=length, d=DEEP_FOR_CONSTANT_TG),
                         "ground"))

    if "dp_kpa" in v:
        dp = v["dp_kpa"]
        if dp > DP_HIGH_KPA:
            out.append(Check(WARNING, t("Pressure drop"),
                             t("{dp:,.0f} kPa per borehole at the coldest fluid ({w:,.0f} W pump power) is high; up "
                               "to about {limit:g} kPa is common. Shorter boreholes (more of them), a lower flow rate "
                               "or larger pipes help.", dp=dp, w=v["pump_electric_w"], limit=DP_HIGH_KPA), "flow"))
        else:
            out.append(Check(FINE, t("Pressure drop"),
                             t("{dp:,.0f} kPa per borehole at the coldest fluid ({w:,.0f} W pump power).", dp=dp,
                               w=v["pump_electric_w"]), "flow"))

    delta = _delta_t(result)
    if delta is not None and inputs["flow"].variant != "delta_t":
        if delta < DELTA_T_USUAL[0]:
            out.append(Check(WARNING, t("Temperature difference in the borehole"),
                             t("At peak extraction the fluid warms up by only {dt:.1f} K in the borefield: the flow "
                               "rate is large for the load, which costs pump energy. Heat pumps are usually designed "
                               "for about 3 K.", dt=delta), "flow"))
        elif delta > DELTA_T_USUAL[1]:
            out.append(Check(WARNING, t("Temperature difference in the borehole"),
                             t("At peak extraction the fluid warms up by {dt:.1f} K in the borefield: check that the "
                               "heat pump allows this; most are designed for about 3 K. A higher flow rate lowers "
                               "it.", dt=delta), "flow"))
        else:
            out.append(Check(FINE, t("Temperature difference in the borehole"),
                             t("At peak extraction the fluid warms up by {dt:.1f} K in the borefield.", dt=delta),
                             "flow"))

    depth = result.borehole_length + inputs["borefield"].values["D"]
    if depth > 100:
        out.append(Check(WARNING, t("Deeper than 100 m"),
                         t("The boreholes reach {d:.0f} m. In Germany drilling deeper than 100 m must be notified "
                           "to the mining authority (BBergG §127).", d=depth), "borefield"))
    return out


def _delta_t(result: model.SizingResult) -> float | None:
    """Largest warming of the fluid between inlet and outlet of the borefield at peak extraction [K]."""
    if result.hourly_basis and result.hourly_temperatures is not None and \
            "Into borefield" in result.hourly_temperatures:
        diff = result.hourly_temperatures["Out of borefield"] - result.hourly_temperatures["Into borefield"]
    elif "Into borefield (peak extraction)" in result.temperatures:
        temps = result.temperatures
        diff = temps["Out of borefield (peak extraction)"] - temps["Into borefield (peak extraction)"]
    else:
        return None
    delta = float(diff.max())
    return delta if delta > 0 else None


def counts(checks: list[Check]) -> dict[str, int]:
    return {level: sum(c.level == level for c in checks) for level in (PROBLEM, WARNING, FINE)}


def summary(checks: list[Check]) -> str:
    n = counts(checks)
    return fmt("{p} · {w} · {f}", p=t("{n} problem(s)", n=n[PROBLEM]), w=t("{n} warning(s)", n=n[WARNING]),
               f=t("{n} fine", n=n[FINE]))
