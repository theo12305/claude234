"""Labor: grading curves and Atterberg limits, soil group of DIN 18196, and handing the result to a layer."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from geo import filters, lab, soils, trials
from geo.calc.trace import Refusal
from geo.draw import curves
from geo.i18n import num, t
from geo.model import LabTest, new_id
from geo.page import trials as trials_page
from geo.page import ui
from geo.page.calc import _outcome
from geo.page.survey import _num

SIEVES = (.002, .0063, .02, .063, .125, .25, .5, 1.0, 2.0, 4.0, 8.0, 16.0, 31.5, 63.0)


def _add() -> None:
    p = ui.project()
    test = LabTest(new_id("l", [o.id for o in p.lab]), f"{t('Probe')} {len(p.lab) + 1}")
    p.lab.append(test)
    st.session_state[f"{ui.gen()}.lab"] = test.id


def page() -> None:
    names = {"grading": t("Körnung, Zustandsgrenzen"), **{k: t(v[0]) for k, v in trials.KINDS.items() if k not in trials.FIELD}, "filter": t("Filterkriterien")}
    kind = st.pills(t("Versuchsart"), list(names), format_func=names.get, default="grading", required=True, key="labkind", label_visibility="collapsed")
    if kind == "filter":
        _filter()
        return
    if kind != "grading":
        trials_page.page(kind)
        return
    p = ui.project()
    k = f"{ui.gen()}.lab"
    with st.container(horizontal=True, vertical_alignment="center"):
        if p.lab:
            ids = [o.id for o in p.lab]
            if st.session_state.get(k) not in ids:
                st.session_state[k] = ids[0]
            sel = st.pills(t("Probe"), ids, format_func=lambda i: next(o.name for o in p.lab if o.id == i), key=k, required=True,
                           label_visibility="collapsed")
        st.button(t("Laborprobe"), icon=":material/add:", on_click=_add)
    if not p.lab:
        st.info(t("Siebdurchgänge und Zustandsgrenzen eingeben: Die App bestimmt Bodengruppe, Ungleichförmigkeit, Konsistenz und "
                  "Durchlässigkeit."))
        return
    test = next(o for o in p.lab if o.id == sel)
    d, scope = vars(test), f"lab.{test.id}"
    left, right = st.columns([1, 1.5], gap="medium")
    with left:
        test.name = st.text_input(t("Name"), test.name, key=f"{k}.{test.id}.name").strip() or test.name
        c = st.columns(2)
        with c[0]:
            ui.choice(d, "hole", t("Bohrung"), [""] + [h.id for h in p.borings], "",
                      lambda i: p.hole(i).name if i and p.hole(i) else "–", scope=scope)
        with c[1]:
            ui.field(d, "depth", t("Tiefe"), None, "m", scope=scope)
        c = st.columns(3)
        with c[0]:
            ui.field(d, "w", "w", None, "%", scope=scope, digits=1, help=t("natürlicher Wassergehalt"))
        with c[1]:
            ui.field(d, "wl", "wL", None, "%", scope=scope, digits=1, help=t("Fließgrenze"))
        with c[2]:
            ui.field(d, "wp", "wP", None, "%", scope=scope, digits=1, help=t("Ausrollgrenze"))

        def base():
            have = {v[0]: v[1] for v in test.curve}
            ds = sorted(set(SIEVES) | set(have))
            return pd.DataFrame({"d": pd.Series(ds, dtype=float), "p": pd.Series([have.get(v) for v in ds], dtype=float)})
        out = ui.table(f"curve.{test.id}", base, num_rows="dynamic", height=390, column_config={
            "d": st.column_config.NumberColumn(t("Korndurchmesser d [mm]"), format="%.4g", required=True),
            "p": st.column_config.NumberColumn(t("Durchgang [%]"), format="%.1f", min_value=0.0, max_value=100.0)})
        test.curve = sorted([_num(r["d"]), _num(r["p"])] for r in out.to_dict("records")
                            if _num(r["d"]) is not None and _num(r["p"]) is not None)
        if st.button(t("{name} löschen", name=test.name), icon=":material/delete:", type="tertiary"):
            p.lab.remove(test)
            st.rerun()
    with right:
        _result(test)


def field() -> None:
    names = {k: t(trials.KINDS[k][0]) for k in trials.FIELD}
    kind = st.pills(t("Versuchsart"), list(names), format_func=names.get, default="plate", required=True, key="fieldkind", label_visibility="collapsed")
    trials_page.page(kind)


def _filter() -> None:
    """Filter rules between two gradings of the laboratory."""
    p = ui.project()
    names = {o.id: o.name for o in p.lab if o.curve and lab.check_curve(o.curve) is None}
    if len(names) < 2:
        st.info(t("Zwei Proben mit Kornverteilung nötig: den Basisboden und den Filter. Unter „Körnung, Zustandsgrenzen“ anlegen."))
        return
    d = p.calc.setdefault("filter", {})
    left, right = st.columns([1, 1.5], gap="medium")
    with left:
        a = ui.choice(d, "base", t("Basisboden"), list(names), list(names)[0], names, scope="filter", help=t("der Boden, der zurückgehalten werden soll"))
        b = ui.choice(d, "filter", t("Filter"), list(names), list(names)[1], names, scope="filter")
        if a == b:
            st.info(t("Zwei verschiedene Proben wählen."))
            return
    pick = [next(o for o in p.lab if o.id == i) for i in (a, b)]
    with right:
        try:
            r = filters.design(*(o.curve for o in pick), names=(pick[0].name, pick[1].name))
        except Refusal as e:
            st.error(str(e))
            return
        drawing = curves.grading_sheet([(o.name, o.curve) for o in pick], (*r.band, t("zulässig für D15")))
        inputs = [(t("Basisboden"), pick[0].name), (t("Filter"), pick[1].name)]
        _outcome(t("Filterkriterien"), r, drawing, inputs, [], t("Kornverteilungen aus dem Labor"), "filter", table_values=False)


def _result(test: LabTest) -> None:
    p = ui.project()
    g = lim = None
    if test.curve:
        problem = lab.check_curve(test.curve)
        if problem:
            st.warning(problem)
        else:
            g = lab.grading(test.curve)
    if test.wl is not None and test.wp is not None:
        if test.wl <= test.wp:
            st.warning(t("Die Fließgrenze muss über der Ausrollgrenze liegen."))
        else:
            lim = lab.Limits(test.wl, test.wp, test.w)
    if g is None and lim is None:
        return
    group, why = lab.group(g, lim)
    ui.answer(bool(group), t("Bodengruppe DIN 18196"), group or t("nicht bestimmbar"), warn=not group)
    st.caption(why + (f" · {t('Frostempfindlichkeit')} {soils.FROST[group]} (ZTV E-StB)" if group in soils.FROST else ""))
    c = st.columns(4)
    kf = None
    if g:
        kf = lab.kf_hazen(g)
        c[0].metric("CU", num(g.cu, 1)), c[1].metric("CC", num(g.cc, 1))
        c[2].metric(t("Feinkorn < 0,063"), f"{num(g.fines, 1)} %")
        c[3].metric(t("kf nach Hazen"), f"{kf:.1e} m/s" if kf else "–", help=t("kf = 0,0116 · d10², nur für CU < 5 und d10 = 0,1 bis 3 mm"))
    if lim:
        c = st.columns(4)
        c[0].metric("Ip", f"{num(lim.ip, 1)} %"), c[1].metric("Ic", num(lim.ic))
        c[2].metric(t("Konsistenz"), t(lim.consistency) if lim.consistency else "–")
    layer = None
    h = p.hole(test.hole) if test.hole else None
    if h and test.depth is not None:
        layer = next((la for la, top in zip(h.layers, h.tops()) if top <= test.depth <= la.bottom), None)
    if layer and group:
        if st.button(t("In die Schicht {a} bis {b:.2f} m übernehmen", a=h.name, b=layer.bottom), icon=":material/input:"):
            layer.group = group
            if lim and lim.consistency:
                layer.state = lim.consistency
            ui.bump(f"layers.{h.id}")
            st.toast(t("Bodengruppe übernommen."))
    if g:
        done = [(o.name, o.curve) for o in p.lab if o.curve and lab.check_curve(o.curve) is None]
        s = curves.grading_sheet(done)
        ui.show(s)
        ui.downloads(s, "Kornverteilung", f"{ui.gen()}.gr", dxf=False)
    if lim:
        s = curves.plasticity_sheet([(o.name, lab.Limits(o.wl, o.wp, o.w)) for o in p.lab
                                     if o.wl is not None and o.wp is not None and o.wl > o.wp])
        ui.show(s)
        ui.downloads(s, "Plastizitaet", f"{ui.gen()}.pl", dxf=False)
