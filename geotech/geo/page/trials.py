"""Labor: the trials of trials.py, one after the other with input, chart, values, steps and PDF."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from geo import i18n, report, trials
from geo.calc.trace import Refusal, control
from geo.draw import lab_sheets, scene
from geo.i18n import t
from geo.model import Trial, new_id
from geo.page import ui
from geo.page.survey import _num

SOURCES = {"phi": "φ'", "c": "c'", "cu": "cu", "es": "Es", "gamma": "γ", "gamma_sub": "γ'", "kf": "kf", "qc": "qc"}


def _add(kind: str) -> None:
    p = ui.project()
    n = sum(o.kind == kind for o in p.trials) + 1
    trial = Trial(new_id("v", [o.id for o in p.trials]), f"{t(trials.KINDS[kind][0])} {n}", kind)
    p.trials.append(trial)
    st.session_state[f"{ui.gen()}.trial.{kind}"] = trial.id


def _unit(trial: Trial):
    """The unit at the place of the sample."""
    p = ui.project()
    h = p.hole(trial.hole) if trial.hole else None
    if h is None or trial.depth is None:
        return None
    layer = next((la for la, top in zip(h.layers, h.tops()) if top <= trial.depth <= la.bottom), None)
    return p.unit(layer.unit) if layer and layer.unit else None


def _input(trial: Trial) -> None:
    p, spec, scope, d = ui.project(), trials.SPECS[trial.kind], f"trial.{trial.id}", trial.data
    trial.name = st.text_input(t("Name"), trial.name, key=f"{ui.gen()}.{scope}.name").strip() or trial.name
    c = st.columns(2)
    with c[0]:
        ui.choice(vars(trial), "hole", t("Bohrung"), [""] + [h.id for h in p.borings], "", lambda i: p.hole(i).name if i and p.hole(i) else "–", scope=scope)
    with c[1]:
        ui.field(vars(trial), "depth", t("Tiefe"), None, "m", scope=scope)
    for i in range(0, len(spec.singles), 3):
        for box, (key, label, unit, default, digits) in zip(st.columns(3), spec.singles[i:i + 3]):
            with box:
                ui.field(d, key, t(label), default, unit, step=10.0 ** -min(digits, 2) * (10 if digits < 2 else 1), digits=digits, scope=f"{scope}.data")
    if spec.columns:
        names = [k for k, *_ in spec.columns]

        def base():
            rows = d.get("rows") or [[None] * len(names)] * 5
            return pd.DataFrame(rows, columns=names, dtype=float)
        out = ui.table(scope, base, num_rows="dynamic", column_config={
            k: st.column_config.NumberColumn(t(label), format=f) for k, label, f in spec.columns})
        rows = [[_num(r[k]) for k in names] for r in out.to_dict("records")]
        d["rows"] = [r for r in rows if any(v is not None for v in r)]


def _result(trial: Trial) -> None:
    if not trial.data.get("rows") and trials.SPECS[trial.kind].columns:
        st.info(t("Messwerte in die Tabelle eingeben oder aus einer Tabellenkalkulation einfügen."))
        return
    try:
        e = trials.evaluate(trial.kind, trial.data)
    except Refusal as err:
        st.info(str(err))
        return
    name, norm = trials.KINDS[trial.kind]
    ui.answer(not any(b.endswith(t("nicht erfüllt")) for _, b in e.values), e.lead, e.answer)
    if len(e.values) > 1:
        st.html("<table class='checks'>" + "".join(f"<tr><td>{a}</td><td class='r'>{b}</td></tr>" for a, b in e.values) + "</table>")
    drawing = lab_sheets.sheet(trial.kind, trial.name, e)
    if drawing:
        ui.show(drawing)
    unit = _unit(trial)
    if e.apply and unit:
        names = ", ".join(SOURCES[k] for k in e.apply)
        if st.button(t("{keys} in die Schicht „{name}“ übernehmen", keys=names, name=unit.name), icon=":material/input:", help=t(
                "Der Versuchswert ersetzt den bisherigen Kennwert. Der charakteristische Wert ist meist vorsichtiger zu wählen; bestätigen unter Schichten & Kennwerte.")):
            for k, v in e.apply.items():
                setattr(unit, k, v)
            if "es" in e.apply:
                unit.ve = unit.we = None
            unit.source, unit.confirmed = " / ".join(dict.fromkeys(v for v in (unit.source, trial.name) if v)), False
            ui.bump("units")
            st.toast(t("Kennwerte übernommen."))
    elif e.apply:
        st.caption(t("Bohrung und Tiefe wählen, um die Werte in eine Schicht zu übernehmen."))
    p, lang, title = ui.project(), i18n.language(), f"{t(name)}: {trial.name}"
    hole = p.hole(trial.hole) if trial.hole else None
    place = t("Probe aus {name}, {z:.2f} m unter Gelände", name=hole.name, z=trial.depth) if hole and trial.depth is not None else t("ohne Entnahmestelle")

    def pdf() -> bytes:
        i18n.set_language(lang)
        return scene.pdf(report.calculation(p, title, [(t("Auswertung nach"), norm)], e, drawing, place, False, control(trial.kind)), title)
    with st.container(horizontal=True, gap="small"):
        st.download_button(t("Versuch als PDF"), pdf, f"{ui.filename(trial.name)}.pdf", "application/pdf", key=f"{ui.gen()}.{trial.id}.pdf", type="primary",
                           icon=":material/picture_as_pdf:", on_click="ignore")
    for n in e.notes:
        st.caption("• " + n)
    st.caption(f":material/fact_check: {t('Auswertung nach')} {norm}. {control(trial.kind)}")
    with st.expander(t("Rechengang mit allen Zwischenwerten")):
        ui.steps(e.trace)


def page(kind: str) -> None:
    p, k = ui.project(), f"{ui.gen()}.trial.{kind}"
    own = {o.id: o.name for o in p.trials if o.kind == kind}
    with st.container(horizontal=True, vertical_alignment="center"):
        if own:
            if st.session_state.get(k) not in own:
                st.session_state[k] = next(iter(own))
            sel = st.pills(t("Versuch"), list(own), format_func=own.get, key=k, required=True, label_visibility="collapsed")
        st.button(t("Versuch hinzufügen"), icon=":material/add:", on_click=_add, args=(kind,))
    if not own:
        st.info(t("Noch kein Versuch dieser Art."))
        return
    trial = next(o for o in p.trials if o.id == sel)
    left, right = st.columns([1, 1.5], gap="medium")
    with left:
        _input(trial)
        if st.button(t("{name} löschen", name=trial.name), icon=":material/delete:", type="tertiary"):
            p.trials.remove(trial)
            st.rerun()
    with right:
        _result(trial)
