"""Messreihen: readings over time with limits, rate and settlement forecast."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from geo import report, series
from geo.calc.trace import Refusal
from geo.draw import field_sheets, scene
from geo.i18n import num, t
from geo.model import Series, Water, new_id
from geo.page import ui
from geo.page.survey import _clean, _num


def _add() -> None:
    p = ui.project()
    s = Series(new_id("m", [o.id for o in p.series]), f"{t('Messreihe')} {len(p.series) + 1}")
    p.series.append(s)
    st.session_state[f"{ui.gen()}.series"] = s.id


def _input(s: Series) -> None:
    p, scope, name = ui.project(), f"series.{s.id}", f"series.{s.id}"
    s.name = st.text_input(t("Name"), s.name, key=f"{ui.gen()}.{scope}.name").strip() or s.name
    c = st.columns(2)
    with c[0]:
        ui.choice(vars(s), "kind", t("Messgröße"), list(series.KINDS), "water", {k: t(v[0]) for k, v in series.KINDS.items()}, scope=scope)
    with c[1]:
        ui.choice(vars(s), "hole", t("Messstelle"), [""] + [h.id for h in p.holes], "", lambda i: p.hole(i).name if i and p.hole(i) else "–", scope=scope)
    _, unit, digits = series.KINDS[s.kind]
    c = st.columns(2)
    with c[0]:
        ui.field(vars(s), "warn", t("Warnwert"), None, unit, low=None, digits=digits, scope=scope)
    with c[1]:
        ui.field(vars(s), "alarm", t("Alarmwert"), None, unit, low=None, digits=digits, scope=scope)

    def base():
        return pd.DataFrame({"d": pd.Series([series.when(r[0]).strftime("%d.%m.%Y %H:%M").replace(" 00:00", "") for r in s.rows], dtype=object), "v": pd.Series([r[1] for r in s.rows], dtype=float)})
    out = ui.table(name, base, num_rows="dynamic", height=320, column_config={
        "d": st.column_config.TextColumn(t("Datum"), help=t("TT.MM.JJJJ, auf Wunsch mit Uhrzeit HH:MM"), required=True),
        "v": st.column_config.NumberColumn(f"{t('Messwert')} [{unit}]" if unit else t("Messwert"), format=f"%.{digits}f", required=True)})
    rows, bad = [], []
    for r in out.to_dict("records"):
        text, value = _clean(r["d"]), _num(r["v"])
        if not text and value is None:
            continue
        d = series.when(text)
        if d is None:
            bad.append(text or "–")
        elif value is not None:
            rows.append([series.iso(d), value])
    if bad:
        st.warning(t("Datum nicht erkannt: {text}", text=", ".join(bad[:5])))
    s.rows = sorted(rows)
    with st.popover(t("Messdatei einlesen"), icon=":material/upload_file:", key=f"{ui.key(name)}.pop"):
        st.caption(t("CSV oder Excel, zum Beispiel aus einem Datenlogger: eine Spalte mit Datum, danach der Messwert."))
        up = st.file_uploader(t("Messdatei"), ["csv", "txt", "xlsx"], key=f"{ui.key(name)}.file")
        if up:
            try:
                found, notes = series.read(up.name, up.getvalue())
            except ValueError as e:
                st.error(str(e))
                return
            for n in notes:
                st.warning(n)
            if st.button(t("{n} Werte übernehmen", n=len(found)), key=f"{ui.key(name)}.take", type="primary"):
                s.rows = found
                ui.bump(name)
                st.rerun()


def _result(s: Series) -> None:
    p = ui.project()
    if not s.rows:
        st.info(t("Datum und Messwert in die Tabelle eintragen oder eine Datei einlesen."))
        return
    try:
        e = series.evaluate(s.kind, s.rows, s.warn, s.alarm)
    except Refusal as err:
        st.info(str(err))
        return
    ui.answer(e.level < 2, e.lead, e.answer, warn=e.level == 1)
    others = {o.id: o.name for o in p.series if o.kind == s.kind and o.id != s.id and len(o.rows) > 1}
    more = st.multiselect(t("Weitere Messreihen im Bild"), list(others), format_func=others.get, key=f"{ui.gen()}.series.{s.id}.more") if others else []
    items = [(s.name, s.kind, e)]
    for o in (next(v for v in p.series if v.id == i) for i in more):
        try:
            items.append((o.name, o.kind, series.evaluate(o.kind, o.rows)))
        except Refusal:
            continue
    drawing = field_sheets.series_sheet(items, (s.warn, s.alarm))
    ui.show(drawing)
    st.html("<table class='checks'>" + "".join(f"<tr><td>{a}</td><td class='r'>{b}</td></tr>" for a, b in e.values) + "</table>")
    hole = p.hole(s.hole) if s.hole else None
    title = f"{t('Messreihe')}: {s.name}"
    source = f"{t(series.KINDS[s.kind][0])}, {hole.name}" if hole else t(series.KINDS[s.kind][0])
    pages = report.calculation(p, title, [], e, drawing, source, False)
    st.download_button(t("Messreihe als PDF"), lambda: scene.pdf(pages, title), f"{ui.filename(s.name)}.pdf", "application/pdf", key=f"{ui.gen()}.{s.id}.pdf", type="primary",
                       icon=":material/picture_as_pdf:", on_click="ignore")
    top = series.highest(s.rows) if s.kind == "water" and hole and hole.layers else None
    if top and top[1] >= 0 and not any(abs(w.depth - top[1]) < 5e-3 for w in hole.water):
        if st.button(t("Höchsten Stand ({z} m) bei {name} eintragen", z=num(top[1]), name=hole.name), icon=":material/input:"):
            hole.water.append(Water(round(top[1], 2), "ruhe", series.when(top[0]).strftime("%d.%m.%Y")))
            hole.water_status = "ja"
            ui.bump(f"water.{hole.id}")
            st.rerun()
    for n in e.notes:
        st.caption("• " + n)


def page() -> None:
    p, k = ui.project(), f"{ui.gen()}.series"
    names = {o.id: o.name for o in p.series}
    with st.container(horizontal=True, vertical_alignment="center"):
        if names:
            if st.session_state.get(k) not in names:
                st.session_state[k] = next(iter(names))
            sel = st.pills(t("Messreihe"), list(names), format_func=names.get, key=k, required=True, label_visibility="collapsed")
        st.button(t("Messreihe"), icon=":material/add:", on_click=_add)
    if not names:
        st.info(t("Messwerte über die Zeit: Grundwasserstände, Setzungen, Verschiebungen, Ankerkräfte. Mit Grenzwerten, Änderungsrate und Prognose der Endsetzung."))
        return
    s = next(o for o in p.series if o.id == sel)
    left, right = st.columns([1, 1.5], gap="medium")
    with left:
        _input(s)
        if st.button(t("{name} löschen", name=s.name), icon=":material/delete:", type="tertiary"):
            p.series.remove(s)
            st.rerun()
    with right:
        _result(s)
