"""Turns the user's inputs into a GHEtool Borefield and runs calculations.

This module has no web code, so it can be tested and reused on its own.
"""
from __future__ import annotations

import copy
import math
from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from GHEtool import Borefield

from ghe_web.core import geometry, gfunctions
from ghe_web.i18n import t
from ghe_web.inputs import SectionInput
from ghe_web.inputs import registry as input_registry
from ghe_web.inputs.pipe import ConstantRb


def default_inputs() -> dict[str, SectionInput]:
    """Each section with its first variant and default values."""
    return {s.key: SectionInput(s.variant().key, s.variant().defaults()) for s in input_registry.sections()}


def system(inputs: dict[str, SectionInput]) -> str:
    """The heat source: "closed" (borehole heat exchangers) or "open" (groundwater wells)."""
    chosen = inputs.get("system")
    return chosen.variant if chosen is not None else "closed"


def warnings(inputs: dict[str, SectionInput]) -> dict[str, list[str]]:
    """Soft warnings per section key: unusual but allowed inputs."""
    out = {}
    for section in input_registry.sections(system(inputs)):
        chosen = inputs.get(section.key)
        if chosen is None:
            continue
        variant = section.variant(chosen.variant)
        if not variant.validate(chosen.values):
            msgs = variant.check_warnings(chosen.values)
            if msgs:
                out[section.key] = msgs
    return out


def validate(inputs: dict[str, SectionInput]) -> dict[str, list[str]]:
    """Return errors per section key, for the sections of the chosen heat source. An empty dict means everything is
    valid."""
    errors = {}
    for section in input_registry.sections(system(inputs)):
        chosen = inputs.get(section.key)
        if chosen is None:
            errors[section.key] = [t("{section}: no input given.", section=t(section.label))]
            continue
        problems = section.variant(chosen.variant).validate(chosen.values)
        if problems:
            errors[section.key] = problems
    if not errors and system(inputs) == "closed":
        for key, msg in _cross_errors(inputs):
            errors.setdefault(key, []).append(msg)
    return errors


def _cross_errors(inputs: dict[str, SectionInput]) -> list[tuple[str, str]]:
    """Checks that need more than one section: the pipes have to fit in the borehole. GHEtool does not check
    this and returns a borehole resistance that is too low when they don't."""
    pipe, r_b = inputs["pipe"], inputs["borefield"].values.get("r_b_mm")
    v = pipe.values
    if r_b is None:
        return []
    if pipe.variant in ("single_u", "double_u"):
        if v["D_s_mm"] + v["r_out_mm"] > r_b:
            return [("pipe", t("The pipes stick out of the borehole: shank spacing + outer pipe radius ({size:g} mm) "
                               "is more than the borehole radius ({r_b:g} mm).", size=v["D_s_mm"] + v["r_out_mm"],
                               r_b=r_b))]
        # legs sit on a circle of radius D_s: two (single U) or four at 90° (double U)
        gap = 2 * v["D_s_mm"] if pipe.variant == "single_u" else 2 ** 0.5 * v["D_s_mm"]
        if gap < 2 * v["r_out_mm"]:
            return [("pipe", t("The pipe legs overlap: increase the shank spacing to at least {d:.1f} mm or use "
                               "smaller pipes.", d=2 * v["r_out_mm"] / (2 if pipe.variant == "single_u" else 2 ** 0.5)))]
    elif pipe.variant == "coaxial" and v["r_out_out_mm"] >= r_b:
        return [("pipe", t("The outer pipe ({r:g} mm radius) does not fit in the borehole ({r_b:g} mm radius).",
                           r=v["r_out_out_mm"], r_b=r_b))]
    return []


def _build(inputs: dict[str, SectionInput], key: str) -> Any:
    chosen = inputs[key]
    return input_registry.get(key).variant(chosen.variant).build(chosen.values)


def uses_building_load(inputs: dict[str, SectionInput]) -> bool:
    """True when the load is building demand, so a heat pump efficiency applies."""
    return inputs["load"].variant in ("annual_building", "hourly_building")


def temperature_dependent_cop(inputs: dict[str, SectionInput]) -> bool:
    return "heat_pump" in inputs and inputs["heat_pump"].variant == "curve" and uses_building_load(inputs)


def cross_warnings(inputs: dict[str, SectionInput]) -> dict[str, list[str]]:
    """Warnings that need more than one section."""
    out = {}
    if system(inputs) == "open":
        if "heat_pump" in inputs and inputs["heat_pump"].variant == "curve":
            out["heat_pump"] = [t("Groundwater wells use the SCOP and SEER under Ground load; the COP curve applies to "
                                  "borehole heat exchangers only.")]
        aquifer = inputs.get("aquifer")
        if aquifer is not None and aquifer.variant == "confined" and \
                aquifer.values["water_depth"] > aquifer.values["top"]:
            out["aquifer"] = [t("The water level is below the aquifer top, so the aquifer is not confined at the "
                                "site. Choose unconfined.")]
        return out
    if "heat_pump" in inputs and inputs["heat_pump"].variant == "curve" and not uses_building_load(inputs):
        out["heat_pump"] = [t("The ground load is entered directly (monthly energy), so there is no heat pump to "
                              "apply this to. Choose yearly or hourly building demand under Ground load to use it.")]
    return out


def _load(inputs: dict[str, SectionInput]):
    load = _build(inputs, "load")
    if temperature_dependent_cop(inputs):
        efficiency = _build(inputs, "heat_pump")
        load.cop = efficiency["cop"]
        load.eer = efficiency["eer"]
    return load


def as_sized(result: "SizingResult", inputs: dict[str, SectionInput]) -> dict[str, SectionInput]:
    """The inputs with the borehole length the sizing found in place of the start value, for reports and drawings
    of the result. A check keeps the given length (it is the result)."""
    if result.sizing_method == "check" or "borefield" not in inputs:
        return inputs
    out = dict(inputs)
    bf = inputs["borefield"]
    out["borefield"] = SectionInput(bf.variant, {**bf.values, "H": round(float(result.borehole_length), 2)})
    return out


def build_borefield(inputs: dict[str, SectionInput]) -> Borefield:
    errors = validate(inputs)
    if errors:
        raise ValueError("; ".join(msg for msgs in errors.values() for msg in msgs))

    pipe = _build(inputs, "pipe")
    if isinstance(pipe, ConstantRb):
        borefield = Borefield(ground_data=_build(inputs, "ground"), load=_load(inputs))
        borefield.set_Rb(pipe.Rb)
        borefield.calculation_setup(use_constant_Rb=True)
    else:
        borefield = Borefield(
            ground_data=_build(inputs, "ground"),
            pipe_data=pipe,
            fluid_data=_build(inputs, "fluid"),
            flow_data=_build(inputs, "flow"),
            load=_load(inputs),
        )
    method, kwargs = _build(inputs, "borefield")
    getattr(borefield, method)(**kwargs)

    limits = _build(inputs, "limits")
    # GHEtool rejects a minimum above the current maximum (and vice versa), so order matters.
    if limits["T_min"] < borefield.Tf_max:
        borefield.set_min_fluid_temperature(limits["T_min"])
        borefield.set_max_fluid_temperature(limits["T_max"])
    else:
        borefield.set_max_fluid_temperature(limits["T_max"])
        borefield.set_min_fluid_temperature(limits["T_min"])
    return borefield


@dataclass
class SizingResult:
    borehole_length: float  # m per borehole
    number_of_boreholes: int
    total_length: float  # m
    borehole_resistance: float  # m·K/W
    borefield: Borefield
    temperatures: pd.DataFrame  # monthly fluid and borehole wall temperatures, index = years
    hourly_temperatures: pd.DataFrame | None = None  # only for hourly loads, index = hour of the simulation
    sizing_method: str = "monthly"  # "monthly", "hourly", or "check" when the length was given
    heat_pump: pd.DataFrame | None = None  # per year: electricity and seasonal performance (building loads only)
    hourly_basis: bool = False  # True when the limits were checked hour by hour (L4); the monthly table is then
    # only an approximation with block peaks, and the key results come from the hourly run
    reynolds: float | None = None  # at the lowest fluid temperature of the run the limits were checked with


def _optional(results, attr: str):
    """A result array that GHEtool may not have (it raises instead of returning an empty array)."""
    try:
        return getattr(results, attr)
    except (AttributeError, ValueError):
        return []


def temperature_table(borefield: Borefield) -> pd.DataFrame:
    """Monthly temperatures of the last calculation, one row per month, indexed by time in years."""
    r = borefield.results
    n = len(r.Tb)
    columns = {
        "Borehole wall": r.Tb,
        "Average fluid (base load)": r.baseload_temperature,
        "Average fluid (peak extraction)": r.peak_extraction,
        "Average fluid (peak injection)": r.peak_injection,
    }
    # supply and return temperatures exist when GHEtool knows the pipe and flow (not with a measured Rb)
    for label, attr in (("Into borefield (peak extraction)", "peak_extraction_inlet"),
                        ("Out of borefield (peak extraction)", "peak_extraction_outlet"),
                        ("Into borefield (peak injection)", "peak_injection_inlet"),
                        ("Out of borefield (peak injection)", "peak_injection_outlet")):
        values = _optional(r, attr)
        if len(values) == n:
            columns[label] = values
    return pd.DataFrame(columns, index=pd.Index([(i + 1) / 12 for i in range(n)], name="Years"))


def hourly_temperature_table(borefield: Borefield) -> pd.DataFrame:
    """Hourly temperatures of the last hourly calculation, indexed by hour of the simulation."""
    r = borefield.results
    columns = {"Borehole wall": r.Tb, "Average fluid": r.Tf}
    inlet, outlet = _optional(r, "peak_extraction_inlet"), _optional(r, "peak_extraction_outlet")
    if len(inlet) == len(r.Tf):  # hourly results have one inlet/outlet series (not per peak)
        columns["Into borefield"], columns["Out of borefield"] = inlet, outlet
    return pd.DataFrame(columns, index=pd.RangeIndex(1, len(r.Tf) + 1, name="Hour"))


def _with_field(inputs: dict[str, SectionInput], field) -> dict[str, SectionInput]:
    """The inputs with another borefield: a grid (N_1, N_2) of the rectangular field or k of the positions of the
    irregular one, spread over the whole field (``geometry.spread_order``); the length is sized."""
    out = copy.deepcopy(inputs)
    out["calculation"] = SectionInput("size", {})
    bf = out["borefield"]
    if bf.variant == "rectangular":
        bf.values["N_1"], bf.values["N_2"] = field
    else:
        keep = sorted(geometry.spread_order(bf.values["points"])[:field])  # in the order they were entered
        bf.values["points"] = tuple(bf.values["points"][k] for k in keep)
        if bf.values.get("lengths"):
            bf.values["lengths"] = tuple(bf.values["lengths"][k] for k in keep)
    return out


MAX_SEARCHED = 400  # boreholes: larger fields take minutes to calculate


def field_candidates(inputs: dict[str, SectionInput]) -> list:
    """Fields with more and more boreholes. Rectangular: grids with about the proportions entered (N_1 : N_2),
    at most 50 per side; irregular: 1, 2, ... of the positions, spread over the field."""
    bf = inputs["borefield"].values
    if inputs["borefield"].variant != "rectangular":
        return list(range(1, len(bf["points"]) + 1))
    ratio = bf["N_1"] / bf["N_2"]
    best: dict[int, tuple[float, tuple[int, int]]] = {}
    for n1 in range(1, 51):
        for n2 in range(1, 51):
            off = abs(math.log(n1 / n2 / ratio))
            if off > math.log(2.0 if n1 * n2 <= 8 else 1.5):
                continue
            if n1 * n2 not in best or off < best[n1 * n2][0]:
                best[n1 * n2] = (off, (n1, n2))
    return [best[n][1] for n in sorted(best) if n <= MAX_SEARCHED]


def resolve_count(inputs: dict[str, SectionInput]) -> dict[str, SectionInput]:
    """For "Size the number of boreholes": the inputs with the smallest field whose sized length stays within the
    maximum length. Searched with monthly sizing (fast), then confirmed with the sizing chosen (e.g. hourly)."""
    h_max = float(inputs["calculation"].values["H_max"])
    candidates = field_candidates(inputs)
    quick = copy.deepcopy(inputs)
    if quick["load"].values.get("hourly_sizing"):
        quick["load"].values["hourly_sizing"] = False

    def sized_fits(i: int, base) -> bool:
        try:
            return size(_with_field(base, candidates[i])).borehole_length <= h_max
        except Exception:  # e.g. GHEtool finds no length: too few boreholes
            return False

    def fits(i: int, base) -> bool:
        """Whether the field's required length stays within the maximum: its temperatures at the maximum length
        are within the limits (one temperature calculation instead of a whole sizing, about ten times faster)."""
        try:
            return fits_at_length(_with_field(base, candidates[i]), h_max)
        except Exception:
            return sized_fits(i, base)

    # galloping search from the field entered: more boreholes until one fits, then halve the gap. Large fields take
    # long to calculate, so the field grows step by step instead of trying the largest one first.
    start = min(range(len(candidates)), key=lambda i: abs(_count(candidates[i]) - _entered_count(inputs)))
    if fits(start, quick):  # fewer boreholes may do
        hi, step = start, 1
        while True:
            i = hi - step
            if i < 0:
                lo = 0
                break
            if not fits(i, quick):
                lo = i + 1
                break
            hi, step = i, step * 2
    else:
        lo, hi, step = start + 1, None, 1
        while hi is None:
            i = min(start + step, len(candidates) - 1)
            if fits(i, quick):
                hi = i
            elif i == len(candidates) - 1:
                raise ValueError(t("Even the largest field tried ({n} boreholes) needs boreholes longer than {h:g} m. "
                                   "Raise the maximum length or use more positions.", n=_count(candidates[i]),
                                   h=h_max))
            else:
                lo, step = i + 1, step * 2
    while lo < hi:  # hi fits, everything below lo does not
        mid = (lo + hi) // 2
        if fits(mid, quick):
            hi = mid
        else:
            lo = mid + 1
    # confirmed with a real sizing (and the sizing chosen, e.g. hourly, which can need a little more than the
    # monthly one); the quick test and GHEtool's sizing can differ at the border by its interpolation tolerance
    while hi < len(candidates) - 1 and not sized_fits(hi, inputs):
        hi += 1
    return _with_field(inputs, candidates[hi])


def fits_at_length(inputs: dict[str, SectionInput], length: float) -> bool:
    """Whether the borefield with boreholes of ``length`` keeps the fluid within the temperature limits: one
    temperature calculation (monthly, with peaks) instead of a whole sizing."""
    with gfunctions.LOCK:
        borefield = build_borefield(inputs)
        gfunctions.reuse(borefield)
        borefield.calculate_temperatures(length)
        gfunctions.keep(borefield)
    return _temperatures_within_limits(borefield, inputs)


def _temperatures_within_limits(borefield: Borefield, inputs: dict[str, SectionInput]) -> bool:
    """The limits of the last temperature calculation, compared like GHEtool's sizing: the average fluid, or the
    inlet or outlet temperature when the sizing is set up for those (``size_based_on``)."""
    r = borefield.results
    based_on = getattr(borefield._calculation_setup, "size_based_on", "average")
    if based_on in ("inlet", "outlet"):
        coldest = np.asarray(getattr(r, f"peak_extraction_{based_on}"))
        warmest = np.asarray(getattr(r, f"peak_injection_{based_on}"))
    else:
        coldest, warmest = np.asarray(r.peak_extraction), np.asarray(r.peak_injection)
    tol = 1e-6
    return bool(np.min(coldest) >= borefield.Tf_min - tol and np.max(warmest) <= borefield.Tf_max + tol)


def _entered_count(inputs: dict[str, SectionInput]) -> int:
    v = inputs["borefield"].values
    return v["N_1"] * v["N_2"] if inputs["borefield"].variant == "rectangular" else len(v["points"])


def _count(field) -> int:
    return field[0] * field[1] if isinstance(field, tuple) else int(field)


def size(inputs: dict[str, SectionInput]) -> SizingResult:
    """Sizes (or checks) the borefield. One sizing at a time, starting from the g-functions of an earlier sizing of
    the same field (ghe_web/core/gfunctions.py). "Size the number of boreholes" first finds the field (each try is
    a sizing of its own, so the search runs outside the lock)."""
    if inputs.get("calculation") is not None and inputs["calculation"].variant == "size_count":
        inputs = resolve_count(inputs)
    with gfunctions.LOCK:
        borefield = build_borefield(inputs)
        gfunctions.reuse(borefield)
        result = _size(borefield, inputs)
        gfunctions.keep(borefield)
    return result


LIMIT_TOLERANCE = 0.05  # K: GHEtool's sizing stops within a few hundredths of a kelvin of a limit


def inlet_limit(borefield: Borefield, inputs: dict[str, SectionInput]) -> float | None:
    """The minimum temperature of the fluid leaving the heat pump (= entering the borefield), or None when it does
    not apply: no such input, or a measured Rb (GHEtool then knows no pipe and flow, so no inlet temperature)."""
    value = inputs["limits"].values.get("T_min_inlet")
    if value is None or borefield.borehole.use_constant_Rb:
        return None
    return float(value)


def _coldest_inlet(borefield: Borefield) -> float | None:
    """Lowest borefield inlet temperature of the last calculation (monthly peaks or hourly)."""
    values = _optional(borefield.results, "peak_extraction_inlet")
    return float(np.min(values)) if len(values) else None


def limit_margin(borefield: Borefield, inputs: dict[str, SectionInput]) -> float:
    """After calculate_temperatures(): the smallest margin in K to the limits (negative = beyond a limit): the
    average fluid temperature to its minimum and maximum, and the fluid entering the borefield (heat pump outlet) to
    its minimum."""
    r = borefield.results
    limits = inputs["limits"].values
    if getattr(r, "hourly", False) or not len(_optional(r, "peak_extraction")):
        low, high = float(np.min(r.Tf)), float(np.max(r.Tf))
    else:
        low, high = float(np.min(r.peak_extraction)), float(np.max(r.peak_injection))
    margin = min(low - limits["T_min"], limits["T_max"] - high)
    t_inlet = inlet_limit(borefield, inputs)
    coldest = _coldest_inlet(borefield) if t_inlet is not None else None
    return margin if coldest is None else min(margin, coldest - t_inlet)


def within_limits(borefield: Borefield, inputs: dict[str, SectionInput]) -> bool:
    """After calculate_temperatures(): True when the average fluid temperature stays within the minimum and maximum
    and the fluid entering the borefield (heat pump outlet) stays at or above its minimum."""
    return limit_margin(borefield, inputs) >= -LIMIT_TOLERANCE


def _keep_limits(borefield: Borefield, inputs: dict[str, SectionInput], length: float, hourly: bool) -> float:
    """The shortest length from ``length`` up that keeps every limit, checked on the calculated temperatures.

    GHEtool sizes on one temperature only (average, inlet or outlet), so the minimum heat pump outlet temperature
    (the fluid entering the borefield) is not part of its sizing. Its sizing also works with a design flow, so with
    a flow from a temperature difference the calculated temperatures can end up beyond the limit it sized for. So the
    length GHEtool found is checked, and when a limit is not kept the length is searched on the calculated
    temperatures (bracket, then secant steps). A longer field lowers the maximum temperatures and raises the minimum
    ones, so the search goes up only. When no longer field keeps the limits
    (a temperature gradient can make deep boreholes too warm), GHEtool's length stays."""

    def margin(h: float) -> float:
        borefield.calculate_temperatures(h, hourly=hourly)
        return limit_margin(borefield, inputs)

    h0, f0 = length, margin(length)
    if f0 >= -LIMIT_TOLERANCE:
        return length
    h1, f1 = length * 1.2, margin(length * 1.2)
    while f1 < 0:  # bracket: lengthen until every limit is kept
        if h1 > 20 * length or f1 < f0 - 1.0:  # nothing gained: leave it to GHEtool's result
            return length
        h0, f0, h1 = h1, f1, h1 * 1.5
        f1 = margin(h1)
    for _ in range(30):  # secant inside the bracket, halving when a step would leave it
        h = h1 - f1 * (h1 - h0) / (f1 - f0) if f1 != f0 else (h0 + h1) / 2
        if not min(h0, h1) < h < max(h0, h1):
            h = (h0 + h1) / 2
        f = margin(h)
        if f < 0:
            h0, f0 = h, f
        else:
            h1, f1 = h, f
        if f1 <= LIMIT_TOLERANCE / 2 or h1 - h0 < 0.01:
            break
    return float(h1)


def _size(borefield: Borefield, inputs: dict[str, SectionInput]) -> SizingResult:
    load_values = inputs["load"].values
    is_hourly = getattr(borefield.load, "_hourly", False)
    hourly_sizing = is_hourly and load_values.get("hourly_sizing", False)
    check_only = inputs.get("calculation") is not None and inputs["calculation"].variant == "check"
    if check_only:
        if individual_lengths(inputs) is not None:
            use_individual_lengths(borefield)
        length = borefield.H  # the average when the boreholes have their own lengths
    else:
        length = borefield.size(L4_sizing=True) if hourly_sizing else borefield.size()
        length = _keep_limits(borefield, inputs, length, hourly_sizing)
    n = borefield.number_of_boreholes

    hourly_temps = heat_pump = reynolds = None
    if is_hourly:
        borefield.calculate_temperatures(length, hourly=True)
        hourly_temps = hourly_temperature_table(borefield)
        if hourly_sizing:  # electricity and Re from the same (hourly) temperatures the sizing used
            heat_pump = heat_pump_table(borefield.load)
            reynolds = _reynolds(borefield)
    borefield.calculate_temperatures(length)
    if heat_pump is None:
        heat_pump = heat_pump_table(borefield.load)
    if reynolds is None:
        reynolds = _reynolds(borefield)
    return SizingResult(length, n, length * n, borefield.Rb, borefield, temperature_table(borefield),
                        hourly_temps, "check" if check_only else "hourly" if hourly_sizing else "monthly", heat_pump,
                        hourly_basis=bool(hourly_sizing), reynolds=reynolds)


def design_flow(borefield: Borefield) -> dict:
    """What GHEtool's flow rate needs besides the temperature: the number of boreholes (flow given for the whole
    field) and the power of the field (flow from a temperature difference). The peak extraction is the design case:
    coldest fluid, highest viscosity."""
    return {"nb_of_boreholes": borefield.number_of_boreholes,
            "power": -float(borefield.load.max_peak_extraction) or float(borefield.load.max_peak_injection)}


def individual_lengths(inputs: dict[str, SectionInput]) -> tuple | None:
    """The length of every borehole when the irregular field has its own length per borehole (and they differ)."""
    bf = inputs["borefield"]
    lengths = bf.values.get("lengths") if bf.variant == "custom" else None
    if not lengths or len(lengths) != len(bf.values["points"]) or len(set(lengths)) == 1:
        return None
    return tuple(lengths)


def use_individual_lengths(borefield: Borefield) -> None:
    """GHEtool calculates the g-function with one length for all boreholes (it sets every borehole to the average).
    For boreholes of different lengths the g-function is calculated here with pygfunction for the field as it is
    and given to GHEtool as a precalculated data set at the average length, so the temperatures follow the real
    lengths. The borehole resistance stays that of the average length."""
    import pygfunction as gt
    from GHEtool.VariableClasses.Gfunctions.CustomGFunction import CustomGFunction
    field = copy.deepcopy(borefield.borefield)
    mean = float(np.mean(field.H))
    times = CustomGFunction.DEFAULT_TIME_ARRAY  # 1 hour to 100 years, as GHEtool's own data sets
    alpha = borefield.ground_data.alpha(borefield.depth, borefield.D)
    gvalues = gt.gfunction.gFunction(field, alpha, time=times, method="equivalent", options={"disp": False}).gFunc
    data = CustomGFunction(time_array=times, borehole_length_array=np.array([mean * 0.999, mean * 1.001]))
    data.gvalues_array = np.vstack([gvalues, gvalues])
    borefield.custom_gfunction = data


def _reynolds(borefield: Borefield) -> float | None:
    if borefield.borehole.use_constant_Rb:
        return None
    try:  # at the lowest fluid temperature, the worst case
        temperature = borefield.results.min_temperature
        if temperature is None:
            temperature = borefield.Tf_min
        re = borefield.borehole.Re(temperature=temperature, borehole_length=borefield.H, **design_flow(borefield))
        return float(np.max(np.atleast_1d(re)))
    except Exception:
        return None


def heat_pump_table(load) -> pd.DataFrame | None:
    """Electricity use and seasonal performance per simulated year, for building loads. With a temperature-
    dependent COP these change over the years as the ground temperature changes."""
    if not hasattr(load, "yearly_electricity_consumption_heating"):
        return None
    years = load.simulation_period

    def yearly(monthly):
        return np.asarray(monthly, dtype=float).reshape(years, 12).sum(axis=1)

    heating = yearly(load._monthly_baseload_heating_simulation_period_with_limit)
    cooling = yearly(load._monthly_baseload_cooling_simulation_period_with_limit)
    dhw = yearly(load._monthly_baseload_dhw_simulation_period_with_limit)
    e_heat = np.asarray(load.yearly_electricity_consumption_heating, dtype=float)
    e_cool = np.asarray(load.yearly_electricity_consumption_cooling, dtype=float)
    e_dhw = np.asarray(load.yearly_electricity_consumption_dhw, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        return pd.DataFrame({
            "Year": np.arange(1, years + 1),
            "Heating demand [MWh]": heating / 1000, "Cooling demand [MWh]": cooling / 1000,
            "Hot water demand [MWh]": dhw / 1000,
            "Electricity heating [MWh]": e_heat / 1000, "Electricity cooling [MWh]": e_cool / 1000,
            "Electricity hot water [MWh]": e_dhw / 1000,
            "SPF heating": np.where(e_heat > 0, heating / e_heat, np.nan),
            "SEER": np.where(e_cool > 0, cooling / e_cool, np.nan),
        })


# ---------------------------------------------------------------- saving and loading

PROJECT_FORMAT = 1


def to_json(inputs: dict[str, SectionInput], name: str = "", language: str | None = None,
            mode: str | None = None, address: str | None = None, plugins: dict | None = None) -> str:
    """The project as JSON. ``language`` and ``mode`` (Simple / Expert) are page settings stored with it, ``address``
    the address of the site plan, ``plugins`` the settings of result views ({view key: dict}, see
    ghe_web/results/registry.py)."""
    import json
    extra = {"language": language} if language else {}
    if mode:
        extra["mode"] = mode
    if address:
        extra["address"] = address
    plugins = {k: _plain(v) for k, v in (plugins or {}).items() if v}
    if plugins:
        extra["plugins"] = plugins
    return json.dumps({
        "format": PROJECT_FORMAT,
        "name": name,
        **extra,
        # in page order, so Simple and Expert (which read the sections in a different order) give the same text and
        # the cached result stays valid when the mode changes
        "sections": {k: {"variant": inputs[k].variant, "values": _plain(inputs[k].values)} for k in _ordered(inputs)},
    }, indent=2)


def _ordered(inputs: dict[str, SectionInput]) -> list[str]:
    order = {s.key: i for i, s in enumerate(input_registry.sections())}
    return sorted(inputs, key=lambda k: order.get(k, len(order)))


def from_json(text: str) -> tuple[str, dict[str, SectionInput]]:
    """Read a saved project. Sections, variants or values that no longer exist are dropped and
    missing ones get their defaults, so files stay loadable when the interface is extended."""
    import json
    data = json.loads(text)
    if data.get("format") != PROJECT_FORMAT:
        raise ValueError(t("This file is not a GHEtool & Co. project."))
    inputs = default_inputs()
    for key, saved in data.get("sections", {}).items():
        try:
            variant = input_registry.get(key).variant(saved.get("variant"))
        except KeyError:
            continue
        values = variant.defaults()
        if (key, variant.key) == ("load", "annual_building"):  # files from before the full-load hours
            from ghe_web.inputs.load import from_annual_energy
            values.update(from_annual_energy(saved.get("values", {})))
        for p in variant.properties:
            if p.key in saved.get("values", {}):
                v = saved["values"][p.key]
                if p.kind == "monthly":
                    v = tuple(v)
                elif p.kind == "lengths":
                    v = tuple(float(x) for x in v)
                elif p.kind == "points":
                    v = tuple(tuple(pt) for pt in v)
                elif p.kind == "layers":
                    v = {"use": bool(v.get("use")), "rows": tuple(dict(r) for r in v.get("rows") or ())} \
                        if isinstance(v, dict) else p.default
                values[p.key] = v
        inputs[key] = SectionInput(variant.key, values)
    return data.get("name", ""), inputs


def saved_setting(text: str, key: str) -> str | None:
    """A page setting stored in a project file ("language", "mode"), if any."""
    import json
    try:
        value = json.loads(text).get(key)
    except (ValueError, AttributeError):
        return None
    return value if isinstance(value, str) else None


def saved_plugins(text: str) -> dict:
    """The settings of the result views stored in a project file ({} if none)."""
    import json
    try:
        value = json.loads(text).get("plugins")
    except (ValueError, AttributeError):
        return {}
    return value if isinstance(value, dict) else {}


def saved_language(text: str) -> str | None:
    """The page language stored in a project file, if any."""
    return saved_setting(text, "language")


def _plain(values: dict[str, Any]) -> dict[str, Any]:
    def plain(v):
        if isinstance(v, dict):
            return {k: plain(x) for k, x in v.items()}
        return [plain(x) for x in v] if isinstance(v, (list, tuple)) else v
    return {k: plain(v) for k, v in values.items()}
