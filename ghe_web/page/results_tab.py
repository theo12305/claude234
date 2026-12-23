"""The 📊 Results tab and the 🔬 Further analysis tab of borehole heat exchangers. The result views themselves are
plug-ins in ghe_web/results."""
from __future__ import annotations

import dataclasses
import functools
import html
from typing import Callable

import streamlit as st

from ghe_web import results
from ghe_web.core import analysis, checks, model
from ghe_web.i18n import t
from ghe_web.page import calculation, design_check, lazy, look, project
from ghe_web.page.state import Page
from ghe_web.results import registry as results_registry
from ghe_web.results import sheet as results_sheet
from ghe_web.results import summary as results_summary
from ghe_web.results.cache import cached_size, store_result, up_to_date


def empty_state(page: Page, action: str) -> None:
    """Results before the first calculation: what the sheet will show, and the way to it."""
    items = [("task_alt", t("Answer: number and length of the boreholes")),
             ("device_thermostat", t("Fluid temperatures over the years")), ("bolt", t("Energy balance")),
             ("layers", t("Ground and borefield")), ("download", t("PDF report and Excel"))]
    st.html(f"<div class='empty'><div class='big'>{look.icon('bar_chart')}</div><h3>{html.escape(t('No result yet'))}"
            f"</h3><div style='color:var(--muted)'>{html.escape(t('Calculate to get the results sheet:'))}</div><ul>"
            + "".join(f"<li>{look.icon(i)}{html.escape(x)}</li>" for i, x in items) + "</ul></div>")
    with st.container(horizontal=True, horizontal_alignment="center", key="empty_actions"):
        if page.step("check"):
            st.button(t("Design check first"), icon=":material/fact_check:", key="results_check",
                      on_click=design_check.open_design_check)
        if st.button(action, type="primary", disabled=bool(page.errors), key="results_calc",
                     icon=":material/play_arrow:"):
            calculation.calculate(page)


def searched_field(page: Page, ctx) -> tuple[str, Callable[[], None] | None]:
    """After "Size the number of boreholes": which field was found (a line in the answer card), and a button that
    writes it into the Borefield step (the calculation then becomes "Size the borehole length" for that field, with
    the same result)."""
    if ctx.sized_json == page.current_json or ctx.current_json != ctx.sized_json:
        return "", None
    source = model.from_json(page.current_json)[1]
    if source["calculation"].variant != "size_count":
        return "", None
    found = ctx.sized_inputs["borefield"]
    h_max = source["calculation"].values["H_max"]
    if found.variant == "rectangular":
        entered = source["borefield"].values
        text = t("Number of boreholes sized for at most {h:g} m: {n1} × {n2} boreholes at the spacing entered (the "
                 "Borefield step still shows {e1} × {e2}).", h=h_max, n1=found.values["N_1"], n2=found.values["N_2"],
                 e1=entered["N_1"], e2=entered["N_2"])
    else:
        text = t("Number of boreholes sized for at most {h:g} m: {n} of the {total} positions, spread over the "
                 "field.", h=h_max,
                 n=len(found.values["points"]), total=len(source["borefield"].values["points"]))

    def button() -> None:
        st.button(t("Use this field"), icon=":material/download:", key="take_searched_field",
                  help=t("Writes the field into the Borefield step and switches the calculation to sizing the "
                         "borehole length."), on_click=take_field, args=(page, ctx.sized_json))
    return text, button


def take_field(page: Page, sized_json: str) -> None:
    """Makes the found field the project's inputs (a new widget generation, as when a project is opened)."""
    name = page.name
    inputs = model.from_json(sized_json)[1]
    for key, chosen in page.inputs.items():  # sections of the other heat source stay as they are
        inputs.setdefault(key, chosen)
    st.session_state.project = (name, inputs)
    st.session_state.generation += 1
    store_result(sized_json, sized_json)


def draw(page: Page, found_checks: list[checks.Check]) -> None:
    """The results sheet: the answer card, then every result view switched on, then the downloads."""
    action = calculation.action(page)
    results_tab, analysis_tab = page.step_tabs[page.steps["results"]], page.step_tabs[page.step("analysis")]
    results_open, analysis_open = lazy.is_open(results_tab), lazy.is_open(analysis_tab)
    if not results_open:
        lazy.keep("results")
    if not analysis_open:
        lazy.keep("analysis")
    if not (results_open or analysis_open):  # drawn only while open (ghe_web/page/lazy.py)
        return
    ctx = None
    if "result_json" in st.session_state:
        sized_json = st.session_state.result_json
        sized_inputs = model.from_json(sized_json)[1]
        result = cached_size(sized_json)
        # the views compare sized_json with current_json; a result for a searched number of boreholes is sized
        # with other inputs than the page shows, but it is up to date as long as the page has not changed
        ctx = results.Ctx(result=result, key=analysis.key_results(result, sized_inputs), sized_inputs=sized_inputs,
                          sized_json=sized_json,
                          current_json=sized_json if up_to_date(page.current_json) else page.current_json, inputs=page.inputs, name=page.name,
                          simple=page.simple, found_checks=found_checks,
                          show_design_check=functools.partial(design_check.show_design_check, page),
                          project_json=functools.partial(project.project_json, page))

    if results_open:
        with results_tab, lazy.drawn("results"):
            _results_sheet(page, ctx, action)
    if analysis_open:
        with analysis_tab, lazy.drawn("analysis"):
            if ctx is None:
                st.info(t("The further analysis starts from a result. Calculate first."), icon=":material/info:")
            else:
                results_registry.render(results_registry.get("analysis"), ctx, 1)


def _results_sheet(page: Page, ctx, action: str) -> None:
    """The answer card, then every result view switched on, then the downloads."""
    if "calc_error" in st.session_state:
        st.error(t("The calculation failed: {error}", error=st.session_state.calc_error), icon=":material/error:")
    if ctx is None:
        empty_state(page, action)
    else:
        if ctx.sized_json != ctx.current_json:
            st.warning(t("The inputs changed since this result was calculated. Press **{action}** to update it.",
                         action=action), icon=":material/update:")
        note, action_button = searched_field(page, ctx)
        ctx = dataclasses.replace(ctx, field_note=note, field_action=action_button)
        sections = results_registry.sheet_views(ctx)
        shown = [view for view in sections if results_sheet.section_on(view.key)]
        with st.container(horizontal=True, key="sheetbar", gap="small"):
            look.contents_bar([("answer", t("Answer"))] + [(v.key, t(v.title)) for v in shown] +
                              [("export", t("Downloads"))])
            results_sheet.customize(sections)
        st.html("<div id='sec-answer'></div>")
        results_summary.answer_section(ctx)
        for number, view in enumerate(shown, start=1):  # every section switched on, one below the other
            st.html(look.sheet_heading(view.key, t(view.title)))
            results_registry.render(view, ctx, number)
        st.html(look.sheet_heading("export", t("Downloads")))
        results_registry.render(results_registry.get("export"), ctx, len(shown) + 1)

