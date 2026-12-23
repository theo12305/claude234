"""Post-processing of a calculated borefield: key results, hydraulics, sensitivity, optimisation.

No Streamlit code here, so everything can be tested and reused on its own.
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from GHEtool import Borefield

from ghe_web import i18n
from ghe_web.core import gfunctions, model
from ghe_web.i18n import fmt, t
from ghe_web.inputs import SectionInput
from ghe_web.inputs import registry as input_registry
from ghe_web.inputs.load import HOURS_PER_MONTH, MONTHS

LAMINAR_RE = 2300
MONTH_END_HOURS = np.cumsum(HOURS_PER_MONTH)  # hour of the year at which each month ends


@dataclass
class KeyResults:
    rows: list[tuple[str, str, str]]  # (label, value, explanation)
    warnings: list[str]
    values: dict[str, float]  # the same numbers, unformatted, for comparisons and reports
    groups: list[str] = field(default_factory=list)  # heading of each row, same length as rows

    def by_group(self) -> dict[str, list[tuple[str, str, str]]]:
        out: dict[str, list[tuple[str, str, str]]] = {}
        for group, row in zip(self.groups, self.rows):
            out.setdefault(group, []).append(row)
        return out


def _when(index: int, per_year: int) -> str:
    year, rest = divmod(index, per_year)
    month = rest if per_year == 12 else int(np.searchsorted(MONTH_END_HOURS, rest, side="right"))
    return t("{month}, year {year}", month=i18n.month(month), year=year + 1)


def regime(re: float) -> str:
    """Flow regime from the Reynolds number, in words."""
    return t("laminar") if re < LAMINAR_RE else t("transitional") if re < 4000 else t("turbulent")


def key_results(result: model.SizingResult, inputs: dict[str, SectionInput]) -> KeyResults:
    bf = result.borefield
    load = bf.load
    limits = inputs["limits"].values
    rows, groups, warns, vals = [], [], [], {}

    def add(group: str, label: str, value: str, note: str = "", at: int | None = None) -> None:
        at = len(rows) if at is None else at
        groups.insert(at, group)
        rows.insert(at, (label, value, note))

    temps = t("Temperatures")
    if result.hourly_basis:
        tf = result.hourly_temperatures["Average fluid"].to_numpy()
        tf_min_series = tf_max_series = tf
        per_year = 8760
    else:
        tf_min_series = result.temperatures["Average fluid (peak extraction)"].to_numpy()
        tf_max_series = result.temperatures["Average fluid (peak injection)"].to_numpy()
        per_year = 12
    t_min, t_max = float(tf_min_series.min()), float(tf_max_series.max())
    i_min, i_max = int(tf_min_series.argmin()), int(tf_max_series.argmax())
    vals.update(t_min=t_min, t_max=t_max)
    add(temps, t("Lowest average fluid temperature"), fmt("{x:.2f} °C", x=t_min),
        t("{when}; limit {limit:g} °C", when=_when(i_min, per_year), limit=limits["T_min"]))
    add(temps, t("Highest average fluid temperature"), fmt("{x:.2f} °C", x=t_max),
        t("{when}; limit {limit:g} °C", when=_when(i_max, per_year), limit=limits["T_max"]))
    verdict_at = len(rows)  # the check or the deciding limit follows the temperatures (filled in below)

    extremes = yearly_extremes(result)
    if len(extremes) > 1:
        drift = float(extremes["Lowest"].iloc[-1] - extremes["Lowest"].iloc[0])
        vals["drift_k"] = drift
        add(temps, t("Long-term drift"), fmt("{x:+.1f} K", x=drift),
            t("change of the yearly lowest temperature from year 1 to year {n}; a large drift means the ground is "
              "out of balance", n=len(extremes)))

    t_inlet_limit = model.inlet_limit(bf, inputs)
    res = bf.results
    if result.hourly_basis and "Into borefield" in result.hourly_temperatures:
        inlet = result.hourly_temperatures["Into borefield"]
        t_in_min, t_in_max = float(inlet.min()), float(inlet.max())
    elif not bf.borehole.use_constant_Rb and len(model._optional(res, "peak_extraction_inlet")):
        t_in_min = float(np.min(res.peak_extraction_inlet))
        t_in_max = float(np.max(res.peak_injection_inlet))
    else:
        t_in_min = t_in_max = None
    if t_in_min is not None:
        vals.update(t_inlet_min=t_in_min, t_inlet_max=t_in_max)
        if t_inlet_limit is not None:
            vals["margin_inlet"] = t_in_min - t_inlet_limit
            note = t("fluid entering the borefield, at peak heating; limit {limit:g} °C", limit=t_inlet_limit)
        else:
            note = t("fluid entering the borefield, at peak heating")
        add(temps, t("Lowest heat pump outlet temperature"), fmt("{x:.2f} °C", x=t_in_min), note)
        add(temps, t("Highest heat pump outlet temperature"), fmt("{x:.2f} °C", x=t_in_max),
            t("fluid entering the borefield, at peak cooling"))
        freezing = getattr(bf.borehole.fluid_data, "freezing_point", None)
        if isinstance(freezing, (int, float)) and t_in_min < freezing + 3:
            warns.append(t("The coldest fluid ({t_in:.1f} °C) is close to the freezing point of the fluid "
                           "({freezing:.1f} °C). Use more antifreeze or a higher minimum temperature.",
                           t_in=t_in_min, freezing=freezing))

    margin_cold = t_min - limits["T_min"]
    margin_warm = limits["T_max"] - t_max
    margin_inlet = vals.get("margin_inlet")
    vals.update(margin_cold=margin_cold, margin_warm=margin_warm)
    # the cold side is decided by whichever minimum is closer: the average fluid or the heat pump outlet
    inlet_decides = margin_inlet is not None and margin_inlet < margin_cold
    cold = margin_inlet if inlet_decides else margin_cold
    vals["margin_heating"] = cold
    if result.sizing_method == "check":
        ok = cold >= -0.05 and margin_warm >= -0.05
        vals["passes"] = float(ok)
        add(temps, t("Check against the limits"), t("passed") if ok else t("failed"),
            t("{cold:+.2f} K to the minimum, {warm:+.2f} K to the maximum", cold=cold, warm=margin_warm), at=verdict_at)
        if not ok:
            warns.append(t("The given borehole length does not keep the fluid within the temperature limits."))
    elif abs(cold - margin_warm) < 0.3:
        add(temps, t("Length determined by"), t("both limits"), t("heating and cooling need about the same length"),
            at=verdict_at)
    else:
        limiting = (t("heating (minimum heat pump outlet temperature)") if inlet_decides else
                    t("heating (minimum average fluid temperature)")) if cold < margin_warm else \
            t("cooling (maximum average fluid temperature)")
        add(temps, t("Length determined by"), limiting,
            t("the other limit still has {margin:.1f} K margin", margin=max(cold, margin_warm)), at=verdict_at)

    energy = t("Ground energy")
    extraction = float(np.sum(load.monthly_baseload_extraction)) / 1000
    injection = float(np.sum(load.monthly_baseload_injection)) / 1000
    imbalance = injection - extraction
    vals.update(extraction_mwh=extraction, injection_mwh=injection, imbalance_mwh=imbalance)
    add(energy, t("Ground energy per year"),
        t("{out:,.0f} MWh extracted, {inj:,.0f} MWh injected", out=extraction, inj=injection),
        t("after heat pump efficiency") if hasattr(load, "yearly_electricity_consumption_heating") else
        t("as entered (ground side)"))
    add(energy, t("Yearly imbalance"), fmt("{x:+,.0f} MWh", x=imbalance),
        t("positive: the ground warms up over the years; negative: it cools down"))

    total = result.total_length
    peak_ext = float(load.max_peak_extraction)
    peak_inj = float(load.max_peak_injection)
    vals.update(w_per_m_extraction=peak_ext * 1000 / total, w_per_m_injection=peak_inj * 1000 / total,
                kwh_per_m=extraction * 1000 / total)
    add(energy, t("Specific heat extraction"),
        t("{w:.1f} W/m peak, {kwh:.0f} kWh/m per year", w=peak_ext * 1000 / total, kwh=extraction * 1000 / total),
        t("VDI 4640-2 guide values: 20 to 84 W/m depending on the ground, 50 to 60 W/m in normal ground"))
    add(energy, t("Specific heat injection"), t("{w:.1f} W/m peak", w=peak_inj * 1000 / total))
    if peak_ext > 0:
        flh = extraction * 1000 / peak_ext
        vals["full_load_hours"] = flh
        add(energy, t("Full-load hours, heating and hot water") if _has_dhw(load) else t("Full-load hours, heating"),
            t("{h:,.0f} h per year", h=flh),
            t("the VDI 4640 W/m values assume 1800 h (heating only) or 2400 h (with hot water)"))

    hyd_group = t("Borehole and hydraulics")
    add(hyd_group, t("Effective borehole thermal resistance"), fmt("{x:.3f} m·K/W", x=result.borehole_resistance),
        t("measured value") if bf.borehole.use_constant_Rb else t("calculated from pipe, grout and flow"))
    vals["Rb"] = result.borehole_resistance
    if result.reynolds is not None:
        re = result.reynolds
        vals["Re"] = re
        add(hyd_group, t("Reynolds number"), fmt("{re:,.0f} ({regime})", re=re, regime=regime(re)),
            t("at the coldest fluid; turbulent flow (above about 4000) transfers heat better"))
        if re < LAMINAR_RE:
            warns.append(t("The flow is laminar (Re = {re:,.0f}). A higher flow rate, smaller pipes or less "
                           "antifreeze lower the borehole resistance and can shorten the boreholes.", re=re))
        hyd = hydraulics(result, inputs, temperature=t_min)
        if hyd:
            vals.update(hyd)
            add(hyd_group, t("Pressure drop per borehole"), fmt("{x:.1f} kPa", x=hyd["dp_kpa"]),
                t("at the coldest fluid (highest viscosity); borehole only, without manifold and header pipes"))
            add(hyd_group, t("Pump power"), t("{w:,.0f} W electrical", w=hyd["pump_electric_w"]),
                t("{w:,.0f} W hydraulic for the whole field, at {eff:.0%} pump efficiency", w=hyd["pump_w"],
                  eff=hyd["pump_efficiency"]))
            add(hyd_group, t("Pump energy per year"), fmt("{x:,.1f} MWh", x=hyd["pump_mwh"]),
                t("at {h:,.0f} operating hours; borehole pressure drop only", h=hyd["pump_hours"]))

    hp = result.heat_pump
    if hp is not None:
        group = t("Heat pump")
        curve = _cop_curve(bf.load)
        spf = hp["SPF heating"].dropna()
        if len(spf):
            vals.update(spf_heating=float(spf.mean()), spf_first=float(spf.iloc[0]), spf_last=float(spf.iloc[-1]))
            note = (t("year 1: {first:.2f}, year {n}: {last:.2f}; heat delivered per kWh of electricity",
                      first=spf.iloc[0], n=len(spf), last=spf.iloc[-1]) if curve else
                    t("fixed value from the inputs"))
            add(group, t("Seasonal performance factor (SPF), heating"), fmt("{x:.2f}", x=spf.mean()), note)
        seer = hp["SEER"].dropna()
        if len(seer):
            vals["seer"] = float(seer.mean())
            add(group, t("Seasonal energy efficiency ratio (SEER), cooling"), fmt("{x:.1f}", x=seer.mean()))
        if curve is not None:
            cop_cold = float(np.atleast_1d(curve.get_COP(t_min))[0])
            vals["cop_coldest"] = cop_cold
            add(group, t("COP at the coldest fluid"), fmt("{x:.2f}", x=cop_cold),
                t("at {t:.1f} °C average fluid temperature", t=t_min))
        elec = hp[["Electricity heating [MWh]", "Electricity cooling [MWh]", "Electricity hot water [MWh]"]]
        total = float(elec.sum(axis=1).mean())
        vals["electricity_mwh"] = total
        short = {"Electricity heating [MWh]": t("heating"), "Electricity cooling [MWh]": t("cooling"),
                 "Electricity hot water [MWh]": t("hot water")}
        parts = ", ".join(fmt("{use} {x:,.1f}", use=short[name], x=elec[name].mean())
                          for name in elec if elec[name].mean() > 0)
        add(group, t("Heat pump electricity per year"), fmt("{x:,.1f} MWh", x=total),
            t("{parts} MWh (average over the years)", parts=parts))

    return KeyResults(rows, warns, vals, groups)


def _has_dhw(load) -> bool:
    dhw = getattr(load, "monthly_baseload_dhw", None)
    return dhw is not None and float(np.sum(dhw)) > 0


def _cop_curve(load):
    """The load's COP object when it depends on temperature, else None."""
    from GHEtool.VariableClasses.Efficiency import COP
    cop = getattr(load, "cop", None)
    return cop if isinstance(cop, COP) else None


def _pressure_drop(result: model.SizingResult):
    """GHEtool's pressure drop model for one borehole (no header pipes), or None for a measured Rb."""
    from GHEtool.VariableClasses.PipeData.PressureDrop import PressureDrop
    bf = result.borefield
    if bf.borehole.use_constant_Rb:
        return None
    return PressureDrop(bf.borehole.pipe_data, bf.borehole.fluid_data, bf.borehole.flow_data,
                        minor_losses_borehole=0, borehole_length=result.borehole_length,
                        r_in_lateral=0.02, distance_lateral=0, minor_losses_lateral=0,
                        r_in_main=0.05, distance_main=0, minor_losses_main=0,
                        nb_of_boreholes=result.number_of_boreholes, series_factor=1, tichelmann_factor=1)


def hydraulics(result: model.SizingResult, inputs: dict[str, SectionInput],
               temperature: float | None = None) -> dict[str, float] | None:
    """Pressure drop in one borehole and the hydraulic power to pump the whole field.

    Evaluated at the given fluid temperature (default: the mean base-load temperature)."""
    bf = result.borefield
    drop = _pressure_drop(result)
    if drop is None:
        return None
    try:
        if temperature is None:
            temperature = float(np.mean(result.temperatures["Average fluid (base load)"]))
        flow = model.design_flow(bf)
        dp_kpa = float(np.max(np.atleast_1d(drop.calculate_pressure_drop_borehole(temperature=temperature,
                                                                                    power=flow["power"]))))
        rho = float(bf.borehole.fluid_data.rho(temperature=temperature))
        mfr = float(np.max(np.atleast_1d(bf.borehole.flow_data.mfr_borehole(
            fluid_data=bf.borehole.fluid_data, temperature=temperature, **flow))))
        series = int(getattr(bf.borehole.flow_data, "_series_factor", 1) or 1)
    except Exception:  # not every pipe/flow combination supports this; the rest of the results still stand
        return None
    # boreholes in series: the field flow is shared by the circuits, and each circuit has the drop of its boreholes
    flow_m3s = mfr / rho * result.number_of_boreholes / series
    pump_w = dp_kpa * series * 1000 * flow_m3s
    flow = inputs["flow"].values
    efficiency = flow.get("pump_efficiency", 35.0) / 100
    hours = flow.get("pump_hours", 4000.0)
    return {"dp_kpa": dp_kpa, "mfr_borehole": mfr, "series": series, "pump_w": pump_w, "pump_efficiency": efficiency, "pump_electric_w": pump_w / efficiency,
            "pump_hours": hours, "pump_mwh": pump_w / efficiency * hours / 1e6}


# ---------------------------------------------------------------- tables for graphs

def yearly_extremes(result: model.SizingResult) -> pd.DataFrame:
    """Lowest and highest average fluid temperature of every simulated year."""
    if result.hourly_basis:
        tf = result.hourly_temperatures["Average fluid"].to_numpy()
        years = tf.reshape(-1, 8760)
        low, high = years.min(axis=1), years.max(axis=1)
    else:
        t = result.temperatures
        low = t["Average fluid (peak extraction)"].to_numpy().reshape(-1, 12).min(axis=1)
        high = t["Average fluid (peak injection)"].to_numpy().reshape(-1, 12).max(axis=1)
    return pd.DataFrame({"Year": range(1, len(low) + 1), "Lowest": low, "Highest": high})


def monthly_ground_energy(result: model.SizingResult) -> pd.DataFrame:
    load = result.borefield.load
    return pd.DataFrame({"Month": MONTHS,
                         "Extraction": np.asarray(load.monthly_baseload_extraction, dtype=float) / 1000,
                         "Injection": np.asarray(load.monthly_baseload_injection, dtype=float) / 1000})


def gfunction_curve(result: model.SizingResult) -> pd.DataFrame:
    bf = result.borefield
    years = bf.load.simulation_period
    seconds = np.logspace(np.log10(3600), np.log10(years * 8760 * 3600), 60)
    g = bf.gfunction(seconds, result.borehole_length)
    ts = result.borehole_length ** 2 / (9 * bf.ground_data.alpha())
    return pd.DataFrame({"ln_t_ts": np.log(seconds / ts), "g": np.asarray(g, dtype=float),
                         "hours": seconds / 3600})


# ---------------------------------------------------------------- sensitivity

# Inputs "Vary one input" can change: (section, key) -> (label, unit). The load is scaled as a whole.
SWEEP_INPUTS = {
    ("ground", "k_s"): ("Ground thermal conductivity", "W/(m·K)"),
    ("ground", "T_g"): ("Undisturbed ground temperature", "°C"),
    ("borefield", "B_1"): ("Borehole spacing", "m"),
    ("pipe", "k_g"): ("Grout thermal conductivity", "W/(m·K)"),
    ("flow", "mfr"): ("Mass flow rate per borehole", "kg/s"),
    ("load", None): ("Building load (factor)", "×"),
}


def sweep(inputs: dict[str, SectionInput], section: str, key: str | None, values) -> pd.DataFrame:
    """Required borehole length for each value of one input, the others fixed (monthly sizing for speed).

    ``key=None`` on the load section scales the whole load by the value. The borehole spacing changes both
    directions. A value the sizing cannot handle gives NaN instead of stopping the sweep."""
    base = copy.deepcopy(inputs)
    if "hourly_sizing" in base["load"].values:
        base["load"].values["hourly_sizing"] = False
    if "calculation" in base:
        base["calculation"].variant = "size"
    rows = []
    for value in values:
        trial = copy.deepcopy(base)
        vals = trial[section].values
        if section == "load" and key is None:
            variant = input_registry.get("load").variant(trial["load"].variant)
            trial["load"].values = _scaled_load(vals, float(value), variant)
        elif section == "borefield" and key in ("B_1", "B_2"):
            vals["B_1"] = vals["B_2"] = float(value)
        else:
            vals[key] = float(value)
            if key == "k_s" and (vals.get("layers") or {}).get("use"):
                vals["layers"] = {**vals["layers"], "use": False}
        try:
            length = model.size(trial).borehole_length
        except Exception:
            length = float("nan")
        rows.append({"Value": float(value), "Length": length})
    return pd.DataFrame(rows)


def coldest_breakdown(result: model.SizingResult) -> dict | None:
    """How the undisturbed ground temperature turns into the limiting fluid temperature, in four parts that add up
    exactly (monthly results only):

    - long term: mean borehole wall temperature in the year of the extreme minus the undisturbed ground,
    - month: the wall temperature of that month minus the year's mean,
    - peak (ground): the ground's response to the peak load,
    - borehole: peak heat flow per metre times the borehole resistance R_b.

    Uses the colder side when it is closer to its limit than the warm side, otherwise the warm side."""
    bf = result.borefield
    res = bf.results
    tb = np.asarray(getattr(res, "Tb", []), dtype=float)
    lo, hi = np.asarray(res.peak_extraction, dtype=float), np.asarray(res.peak_injection, dtype=float)
    if tb.size == 0 or tb.size != lo.size or tb.size % 12:
        return None
    t_min, t_max = float(bf.Tf_min), float(bf.Tf_max)
    cold = (lo.min() - t_min) <= (t_max - hi.max())
    i = int(lo.argmin() if cold else hi.argmax())
    length = bf.H * bf.number_of_boreholes
    load = bf.load
    peak_kw = (np.asarray(load.monthly_peak_extraction_simulation_period) if cold else
               np.asarray(load.monthly_peak_injection_simulation_period))[i]
    q = float(peak_kw) * 1000 / length * (1 if cold else -1)  # W/m out of the ground (+) or into it (-)
    t_g = float(bf.ground_data.calculate_Tg(bf.H + bf.D, bf.D)) if hasattr(bf.ground_data, "calculate_Tg") \
        else float(bf.ground_data.Tg)
    year = i // 12
    year_mean = float(tb[year * 12:(year + 1) * 12].mean())
    fluid = float(lo[i] if cold else hi[i])
    through = -q * float(bf.Rb)
    parts = [("Long term", year_mean - t_g), ("Month", float(tb[i]) - year_mean),
             ("Peak (ground)", float(fluid - float(tb[i]) - through)), ("Borehole", float(through))]
    return {"cold": bool(cold), "index": i, "year": year + 1, "month": i % 12, "t_ground": t_g, "parts": parts,
            "fluid": fluid, "limit": t_min if cold else t_max, "q_peak": float(abs(q)), "Rb": float(bf.Rb)}


def _scaled_load(values: dict, factor: float, variant) -> dict:
    out = dict(values)
    for p in variant.properties:
        if p.kind == "monthly":
            out[p.key] = tuple(x * factor for x in values[p.key])
        elif p.kind == "hourly":
            out[p.key] = {k: [x * factor for x in v] for k, v in values[p.key].items()}
        elif p.scales_with_load:
            out[p.key] = values[p.key] * factor
    return out


def sensitivity(inputs: dict[str, SectionInput]) -> pd.DataFrame:
    """Borehole length when one input changes, the others fixed. Uses monthly sizing for speed."""
    base_inputs = copy.deepcopy(inputs)
    if "hourly_sizing" in base_inputs["load"].values:
        base_inputs["load"].values["hourly_sizing"] = False
    if "calculation" in base_inputs:
        base_inputs["calculation"].variant = "size"
    base = model.size(base_inputs).borehole_length

    cases = [
        ("Ground conductivity ±15 %", "ground", "k_s", 0.85, 1.15),
        ("Ground temperature ±1 K", "ground", "T_g", -1.0, 1.0),
        ("Building load ±10 %", "load", None, 0.9, 1.1),
    ]
    if "k_g" in base_inputs["pipe"].values:
        cases.append(("Grout conductivity ±25 %", "pipe", "k_g", 0.75, 1.25))
    if "Rb" in base_inputs["pipe"].values:
        cases.append(("Borehole resistance ±15 %", "pipe", "Rb", 0.85, 1.15))

    rows = []
    for label, section, key, low, high in cases:
        lengths = []
        for change in (low, high):
            trial = copy.deepcopy(base_inputs)
            values = trial[section].values
            if section == "load":
                variant = input_registry.get("load").variant(trial["load"].variant)
                trial["load"].values = _scaled_load(values, change, variant)
            elif key == "T_g":
                values[key] = values[key] + change
            elif key == "k_s" and (values.get("layers") or {}).get("use"):
                values[key] = values[key] * change
                values["layers"] = {**values["layers"], "rows": tuple(
                    {**r, "k_s": float(r["k_s"]) * change} for r in values["layers"]["rows"])}
            else:
                values[key] = values[key] * change
            try:
                lengths.append(model.size(trial).borehole_length)
            except Exception:
                lengths.append(float("nan"))
        rows.append({"Input": label, "Low": lengths[0], "High": lengths[1], "Base": base})
    df = pd.DataFrame(rows)
    df["Spread"] = (df["High"] - df["Low"]).abs()
    return df.sort_values("Spread", ascending=False).reset_index(drop=True)


def uniform_ground_length(result: model.SizingResult, inputs: dict[str, SectionInput]) -> tuple[float, float]:
    """Sizes the design again with one conductivity and heat capacity, the layer average over the sized
    borehole. Returns (length, conductivity used)."""
    from ghe_web.strata.predict import effective
    trial = copy.deepcopy(inputs)
    values = trial["ground"].values
    k, c = effective(list(values["layers"]["rows"]), result.borehole_length, inputs["borefield"].values["D"])
    values.update(k_s=round(float(k), 3), volumetric_heat_capacity=round(float(c), 3),
                  layers={**values["layers"], "use": False})
    return model.size(trial).borehole_length, float(k)


# ---------------------------------------------------------------- optimisation

class _QueuedBorefield(Borefield):
    """A Borefield whose sizings wait in the sizing queue (ghe_web/core/gfunctions.py) one at a time, for GHEtool's
    layout optimisation: its trials then take turns with the sizings of other visitors instead of slowing them all
    down (they share the CPU, so running side by side is slower for everyone)."""

    def size_L3(self, *args, **kwargs):
        with gfunctions.LOCK:
            return super().size_L3(*args, **kwargs)

    def size_L4(self, *args, **kwargs):
        with gfunctions.LOCK:
            return super().size_L4(*args, **kwargs)

    def _calculate_temperature_profile(self, *args, **kwargs):
        with gfunctions.LOCK:
            return super()._calculate_temperature_profile(*args, **kwargs)


def optimise_layout(inputs: dict[str, SectionInput], length_max: float, width_max: float, spacing_min: float,
                    spacing_max: float, depth_min: float, depth_max: float, trials: int = 60) -> pd.DataFrame:
    """Search rectangular, L, U, box and staggered fields that fit in the plot (GHEtool + optuna)."""
    from GHEtool.Methods import optimise_borefield_configuration
    bf = model.build_borefield(inputs)
    bf.__class__ = _QueuedBorefield  # each trial through the sizing queue, so other visitors are not held up
    solutions = optimise_borefield_configuration(
        bf, l_1_max=length_max, l_2_max=width_max, b_min=spacing_min, b_max=spacing_max, b_step=0.5,
        h_min=depth_min, h_max=depth_max, nb_of_trials=trials, size_L3=True)
    names = {0: "L-shape", 1: "U-shape", 2: "Box", 3: "Rectangle", 4: "Staggered"}
    rows = []
    for total, params, n, field in solutions[:10]:
        n_1, n_2, b_1 = params["n_1"], params["n_2"], params["b_1"]
        b_2 = params.get("b_2", b_1)
        shape = params.get("type", params.get("shape"))
        row = {"Layout": names.get(shape, str(shape)), "Boreholes": int(n), "Grid": f"{n_1} × {n_2}",
               "Spacing [m]": f"{b_1} × {b_2}", "Length each [m]": total / n, "Total length [m]": total,
               # the positions, so the layout can be taken over as an irregular field (not shown in the table)
               "points": tuple((round(float(x), 2), round(float(y), 2)) for x, y in zip(field.x, field.y))}
        rows.append(row)
    return pd.DataFrame(rows)


OBJECTIVES = {
    "power": "Most geothermal power",
    "energy": "Most geothermal energy",
    "balance": "Balanced ground",
}


def _hourly_period(load, name: str) -> np.ndarray:
    """Hourly values over the whole simulation period, for single-year and multi-year loads alike."""
    arr = getattr(load, f"hourly_{name}_load_simulation_period", None)
    if arr is None:
        arr = np.tile(getattr(load, f"hourly_{name}_load"), load.simulation_period)
    return np.asarray(arr, dtype=float)


def load_optimisation(result: model.SizingResult, objective: str = "power") -> dict | None:
    """Keeps the borefield as designed and splits the hourly building demand into the part the ground can take
    within the temperature limits and the rest for a boiler or chiller (GHEtool's load optimisation).

    power: the largest constant share of the peaks; energy: the most energy, month by month;
    balance: the most power while keeping the ground in balance over the years."""
    from GHEtool import HourlyBuildingLoad
    from GHEtool.Methods import optimise_load_profile_balance, optimise_load_profile_energy, optimise_load_profile_power
    from GHEtool.VariableClasses import HourlyBuildingLoadMultiYear
    load = result.borefield.load
    if not isinstance(load, (HourlyBuildingLoad, HourlyBuildingLoadMultiYear)):
        return None
    bf = copy.deepcopy(result.borefield)
    if objective == "power":
        ground, external = optimise_load_profile_power(bf, load, use_hourly_resolution=False)
    elif objective == "energy":
        ground, external = optimise_load_profile_energy(bf, load)
    elif objective == "balance":
        ground, external = optimise_load_profile_balance(bf, load, use_hourly_resolution=False)
    else:
        raise ValueError(f"Unknown objective {objective!r}")

    years = load.simulation_period
    series = {}
    for who, obj in (("Building", load), ("Ground", ground), ("External", external)):
        for kind in ("heating", "cooling"):
            series[f"{who} {kind}"] = _hourly_period(obj, kind)
    hours = np.concatenate(([0], MONTH_END_HOURS))

    def monthly(arr):  # average year, MWh per month
        per_year = arr.reshape(years, 8760)
        return np.array([per_year[:, a:b].sum() for a, b in zip(hours[:-1], hours[1:])]) / years / 1000

    month_table = pd.DataFrame({"Month": MONTHS} | {f"{k} [MWh]": monthly(v) for k, v in series.items()})
    yearly = pd.DataFrame({"Year": np.arange(1, years + 1)} | {
        f"{k} [MWh]": v.reshape(years, 8760).sum(axis=1) / 1000 for k, v in series.items()})
    first_year = pd.DataFrame({f"{k} [kW]": v[:8760] for k, v in series.items()},
                              index=pd.RangeIndex(1, 8761, name="Hour"))

    def share(kind):
        total = series[f"Building {kind}"].sum()
        return float(series[f"Ground {kind}"].sum() / total) if total else 1.0

    return {
        "objective": objective,
        "heating_share": share("heating"), "cooling_share": share("cooling"),
        "ground_peak_heating_kw": float(series["Ground heating"].max()),
        "ground_peak_cooling_kw": float(series["Ground cooling"].max()),
        "backup_heating_kw": float(series["External heating"].max()),
        "backup_cooling_kw": float(series["External cooling"].max()),
        "backup_heating_mwh": float(series["External heating"].sum() / years / 1000),
        "backup_cooling_mwh": float(series["External cooling"].sum() / years / 1000),
        "monthly": month_table, "yearly": yearly, "first_year": first_year,
    }


def load_duration(result: model.SizingResult) -> pd.DataFrame | None:
    """Hourly building and ground loads of the first year, each sorted from high to low."""
    load = result.borefield.load
    if not hasattr(load, "hourly_heating_load"):
        return None
    out = {"Hours": np.arange(1, 8761)}
    out["Heating demand"] = np.sort(np.asarray(load.hourly_heating_load, dtype=float))[::-1]
    out["Cooling demand"] = np.sort(np.asarray(load.hourly_cooling_load, dtype=float))[::-1]
    for name in ("extraction", "injection"):
        arr = getattr(load, f"hourly_{name}_load_simulation_period", None)
        if arr is not None:
            out[f"Ground {name}"] = np.sort(np.asarray(arr, dtype=float)[:8760])[::-1]
    return pd.DataFrame(out)


def pressure_drop_curve(result: model.SizingResult, temperature: float) -> pd.DataFrame | None:
    """Pressure drop over one borehole for flow rates from zero to twice the design flow."""
    drop = _pressure_drop(result)
    if drop is None:
        return None
    try:
        dp, _, _, flows = drop.create_pressure_drop_curve(range=2, datapoints=40, temperature=temperature,
                                                           power=model.design_flow(result.borefield)["power"])
    except Exception:
        return None
    return pd.DataFrame({"Flow per borehole [l/s]": flows, "Pressure drop [kPa]": dp})[1:]


def _line_source_response(result: model.SizingResult, years: float | None = None) -> dict:
    """Temperature change at mid-depth around one borehole per W/m of steady heat flow, as a function of the
    distance, after the given years (default: the end of the simulation; finite line source with the mirror
    image at the surface)."""
    from scipy.special import erfc
    bf = result.borefield
    holes = bf.borefield
    H, D, r_b = holes[0].H, holes[0].D, holes[0].r_b
    years = years or bf.load.simulation_period
    t = years * 8760 * 3600.0
    k = float(bf.ground_data.k_s(H + D, D))
    alpha = float(bf.ground_data.alpha(H + D, D))
    z = D + H / 2
    zs = np.linspace(D, D + H, 2001)
    radii = np.geomspace(r_b, 2000.0, 400)
    d1 = np.sqrt(radii[:, None] ** 2 + (z - zs[None, :]) ** 2)
    d2 = np.sqrt(radii[:, None] ** 2 + (z + zs[None, :]) ** 2)
    integrand = erfc(d1 / (2 * np.sqrt(alpha * t))) / d1 - erfc(d2 / (2 * np.sqrt(alpha * t))) / d2
    unit = np.trapezoid(integrand, zs, axis=1) / (4 * np.pi * k)  # K per W/m
    return {"radii": radii, "unit": unit, "r_b": r_b, "depth": z, "years": years,
            "xs": np.array([b.x for b in holes]), "ys": np.array([b.y for b in holes]),
            "t_ground": float(bf.ground_data.calculate_Tg(H + D, D))}


def _at(response: dict, r) -> np.ndarray:
    r = np.maximum(r, response["r_b"])
    return np.interp(np.log(r), np.log(response["radii"]), response["unit"])


def _imbalance_per_metre(result: model.SizingResult) -> float:
    """Yearly average net heat flow into the ground per metre of borehole (W/m, positive warms the ground)."""
    load = result.borefield.load
    imbalance_w = (float(np.sum(load.monthly_baseload_injection)) - float(np.sum(load.monthly_baseload_extraction))
                   ) * 1000 / 8760  # kWh per year to W
    return imbalance_w / result.total_length


def ground_temperature_map(result: model.SizingResult, cells: int = 90, years: float | None = None) -> dict | None:
    """Ground temperature around the field at mid-depth after the given years (default: the end of the
    simulation), caused by the yearly imbalance (finite line source with mirror image, superposed over all
    boreholes).

    Shows how far the field changes the ground and how the boreholes influence each other. Seasonal swings
    are left out: they average out over a year."""
    resp = _line_source_response(result, years)
    xs, ys = resp["xs"], resp["ys"]
    q = _imbalance_per_metre(result)
    span = max(xs.max() - xs.min(), ys.max() - ys.min(), result.borehole_length / 2)
    margin = max(span * 0.6, 20.0)
    gx = np.linspace(xs.min() - margin, xs.max() + margin, cells)
    gy = np.linspace(ys.min() - margin, ys.max() + margin, cells)
    X, Y = np.meshgrid(gx, gy)
    dT = np.zeros_like(X)
    for x0, y0 in zip(xs, ys):
        dT += _at(resp, np.hypot(X - x0, Y - y0))
    dT *= q
    t_ground = resp["t_ground"]
    table = pd.DataFrame({"x": X.ravel(), "y": Y.ravel(), "Change": dT.ravel(), "Temperature": t_ground + dT.ravel()})
    return {"table": table, "boreholes": pd.DataFrame({"x": xs, "y": ys}), "q_w_per_m": q,
            "t_ground": t_ground, "depth": resp["depth"], "years": resp["years"], "max_change": float(np.abs(dT).max()),
            "cell": float(gx[1] - gx[0])}


def borehole_map(result: model.SizingResult, years: float | None = None) -> pd.DataFrame:
    """Per borehole: its share of the load and how much it changes the ground, after the given years (default:
    the end of the simulation).

    GHEtool sizes with one wall temperature for the whole field. With that boundary condition the boreholes do
    not take the same heat: edge boreholes have fewer neighbours, so they take more. The share solves
    sum_j R_ij q_j = T for all i with sum q = total (the same model as the g-function, one segment per borehole).
    The temperature change is the long-term change of each wall from the yearly imbalance with equal heat per
    borehole, the same as the ground temperature map."""
    resp = _line_source_response(result, years)
    xs, ys = resp["xs"], resp["ys"]
    R = _at(resp, np.hypot(xs[:, None] - xs[None, :], ys[:, None] - ys[None, :]))
    try:
        share = np.linalg.solve(R, np.ones(len(xs)))
    except np.linalg.LinAlgError:
        share = np.ones(len(xs))
    share = share / share.mean()
    change = R.sum(axis=1) * _imbalance_per_metre(result)
    return pd.DataFrame({"Borehole": np.arange(1, len(xs) + 1), "x": xs, "y": ys, "Share": share,
                         "Change": change})
