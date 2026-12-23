"""Calculations behind the result views, cached on the exact project JSON so going back to earlier inputs, switching
views or a second visitor with the same inputs is instant. ``from .cache import *`` gives a view all of them."""
from __future__ import annotations

import threading
import time
from collections import OrderedDict

import pandas as pd
import streamlit as st

from ghe_web.core import analysis, model
from ghe_web.i18n import t

__all__ = ["cached_size", "cached_sensitivity", "cached_optimisation", "cached_load_optimisation",
           "cached_ground_map", "cached_sweep", "cached_uniform", "cached_borehole_map", "load_optimisation_done",
           "sensitivity_table", "layout_table", "cached_resolved", "store_result", "result_source", "up_to_date",
           "known_result"]


@st.cache_resource(max_entries=8, ttl="2h", show_spinner=False)
def cached_size(project_json: str) -> model.SizingResult:
    """Sizing is cached on the exact inputs, so going back to earlier inputs is instant. An hourly result holds about
    15 MB, so the cache keeps the last 8 results for two hours (a re-size of the same field is quick anyway, as the
    g-functions are kept: ghe_web/core/gfunctions.py)."""
    return model.size(model.from_json(project_json)[1])


@st.cache_resource(max_entries=16, show_spinner=False)
def cached_resolved(project_json: str) -> str:
    """The project that is actually sized: for "Size the number of boreholes" the one with the field found (the
    length is then sized as usual), otherwise the project itself."""
    inputs = model.from_json(project_json)[1]
    if inputs["calculation"].variant != "size_count":
        return project_json
    return model.to_json(model.resolve_count(inputs))


# Inputs calculated on this server (any visitor): inputs on the page -> (inputs sized, when). An opened project or
# share link with the same inputs shows its result at once instead of asking to calculate again.
_KNOWN: OrderedDict[str, tuple[str, float]] = OrderedDict()
_KNOWN_LOCK = threading.Lock()
KNOWN_FOR = 2 * 3600  # s, as long as cached_size keeps a result
KNOWN_MAX = 32


def store_result(sized_json: str, source_json: str) -> None:
    """Remembers the result and the inputs on the page it was calculated for (they differ when the number of
    boreholes was sized)."""
    st.session_state.result_json = sized_json
    st.session_state.result_for = (sized_json, source_json)
    with _KNOWN_LOCK:
        _KNOWN[source_json] = (sized_json, time.time())
        _KNOWN.move_to_end(source_json)
        while len(_KNOWN) > KNOWN_MAX:
            _KNOWN.popitem(last=False)


def known_result(source_json: str) -> str | None:
    """The inputs sized for these page inputs, when they were calculated on this server in the last two hours."""
    with _KNOWN_LOCK:
        hit = _KNOWN.get(source_json)
    if hit is None or time.time() - hit[1] > KNOWN_FOR:
        return None
    return hit[0]


def result_source() -> str | None:
    """The inputs on the page the current result belongs to."""
    sized = st.session_state.get("result_json")
    pair = st.session_state.get("result_for")
    return pair[1] if pair and pair[0] == sized else sized


def up_to_date(current_json: str) -> bool:
    return "result_json" in st.session_state and result_source() == current_json


@st.cache_resource(max_entries=8, show_spinner=False)
def cached_sensitivity(project_json: str) -> pd.DataFrame:
    return analysis.sensitivity(model.from_json(project_json)[1])


@st.cache_resource(max_entries=8, show_spinner=False)
def cached_optimisation(project_json: str, *limits) -> pd.DataFrame:
    return analysis.optimise_layout(model.from_json(project_json)[1], *limits)


@st.cache_resource(max_entries=8, show_spinner=False)
def cached_load_optimisation(project_json: str, objective: str) -> dict | None:
    return analysis.load_optimisation(cached_size(project_json), objective)


@st.cache_resource(max_entries=8, ttl="2h", show_spinner=False)
def cached_ground_map(project_json: str, years: float | None = None) -> dict | None:
    return analysis.ground_temperature_map(cached_size(project_json), years=years)


@st.cache_resource(max_entries=8, show_spinner=False)
def cached_sweep(project_json: str, section: str, key: str | None, values: tuple) -> pd.DataFrame:
    return analysis.sweep(model.from_json(project_json)[1], section, key, values)


@st.cache_resource(max_entries=8, show_spinner=False)
def cached_uniform(project_json: str) -> tuple[float, float]:
    """The same design sized with one average conductivity and heat capacity instead of the layers."""
    return analysis.uniform_ground_length(cached_size(project_json), model.from_json(project_json)[1])


@st.cache_resource(max_entries=8, show_spinner=False)
def cached_borehole_map(project_json: str, years: float | None) -> pd.DataFrame:
    return analysis.borehole_map(cached_size(project_json), years)


def sensitivity_table(sens: pd.DataFrame) -> pd.DataFrame:
    table = sens.rename(columns={"Input": t("Input"), "Low": t("Input lower [m]"), "High": t("Input higher [m]"),
                                 "Base": t("Base [m]"), "Spread": t("Spread [m]")})
    table[t("Input")] = table[t("Input")].map(t)
    return table



def layout_table(table: pd.DataFrame) -> pd.DataFrame:
    table = table.drop(columns=["points"], errors="ignore")
    table["Layout"] = table["Layout"].map(t)
    return table.rename(columns=t)



def load_optimisation_done(sized_json: str) -> dict | None:
    """The load optimisation the user ran for this result, if any."""
    ran = st.session_state.get("load_opt")
    if ran and ran[0] == sized_json:
        return cached_load_optimisation(sized_json, ran[1])
    return None

