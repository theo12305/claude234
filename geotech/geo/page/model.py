"""Schnitte and 3D-Modell: both drawn from the one ground model (geo/ground.py)."""
from __future__ import annotations

import numpy as np
import pandas as pd
import streamlit as st

from geo import ground, ifc
from geo.draw import sheets, view3d
from geo.i18n import num, t
from geo.model import Section, new_id
from geo.page import ui


def _model():
    try:
        return ground.build(ui.project())
    except ground.GroundError as e:
        st.info(str(e))
        return None


def _line(holes) -> list[str]:
    """All boreholes in order along the direction in which they spread most."""
    xy = np.array([[h.x, h.y] for h in holes], float)
    c = xy - xy.mean(axis=0)
    axis = np.linalg.svd(c, full_matrices=False)[2][0]
    if axis[np.abs(axis).argmax()] < 0:
        axis = -axis
    return [holes[i].id for i in np.argsort(c @ axis)]


def _add(holes) -> None:
    p = ui.project()
    n = len(p.sections)
    letter = chr(65 + n) if n < 26 else str(n + 1)
    s = Section(new_id("q", [o.id for o in p.sections]), f"{letter}–{letter}'", holes)
    p.sections.append(s)
    st.session_state[f"{ui.gen()}.section"] = s.id


def sections() -> None:
    p = ui.project()
    g = _model()
    if g is None:
        return
    if not p.sections:
        _add(_line(g.holes))
    k = f"{ui.gen()}.section"
    ids = [s.id for s in p.sections]
    if st.session_state.get(k) not in ids:
        st.session_state[k] = ids[0]
    with st.container(horizontal=True, vertical_alignment="center"):
        sel = st.pills(t("Schnitt"), ids, format_func=lambda i: next(s.name for s in p.sections if s.id == i), key=k, required=True,
                       label_visibility="collapsed")
        st.button(t("Schnitt"), icon=":material/add:", on_click=_add, args=(_line(g.holes),))
    s = next(o for o in p.sections if o.id == sel)
    names = {h.id: h.name for h in g.holes}
    c = st.columns([1, 3, 1.4, 1.2], vertical_alignment="bottom")
    with c[0]:
        s.name = st.text_input(t("Name"), s.name, key=f"{k}.{s.id}.name").strip() or s.name
    with c[1]:
        s.holes = st.multiselect(t("Bohrungen in der Reihenfolge der Schnittlinie"), list(names), [i for i in s.holes if i in names],
                                 format_func=names.get, key=f"{k}.{s.id}.holes")
    with c[2]:
        s.exaggeration = float(st.select_slider(t("Überhöhung"), [1, 2, 2.5, 4, 5, 10, 20], key=f"{k}.{s.id}.ex", value=s.exaggeration
                                                if s.exaggeration in (1, 2, 2.5, 4, 5, 10, 20) else 5,
                                                help=t("Höhen werden um diesen Faktor größer gezeichnet als Längen.")))
    with c[3]:
        if st.button(t("Schnitt löschen"), icon=":material/delete:", type="tertiary"):
            p.sections.remove(s)
            st.rerun()
    try:
        drawing = sheets.section(p, g, s)
    except ground.GroundError as e:
        st.info(str(e))
        return
    ui.show(drawing)
    ui.downloads(drawing, ui.filename(f"Schnitt_{s.name}"), f"{k}.{s.id}")
    if g.estimated:
        st.caption(t("Bohrungen mit „?“ enden über Schichten, die andere Bohrungen kennen. Die Unterkanten sind dort aus den Nachbarbohrungen "
                     "geschätzt und liegen nie über der Endteufe."))
    with st.expander(t("Lageplan mit Schnittlinie")):
        ui.show(sheets.site_plan(p, s))


def model3d() -> None:
    p = ui.project()
    g = _model()
    if g is None:
        return
    if g.triangles is None:
        st.info(t("Ein 3D-Modell braucht mindestens drei Bohrungen, die nicht auf einer Linie liegen. Der Schnitt ist trotzdem möglich."))
        return
    names = {u.id: u.name for u in g.units}
    c = st.columns([3, 1.2, 1.2, 1.2], vertical_alignment="bottom")
    k = f"{ui.gen()}.3d"
    with c[0]:
        shown = st.pills(t("Schichten"), list(names), format_func=names.get, selection_mode="multi", default=list(names),
                         key=f"{k}.units.{'.'.join(names)}")
    with c[1]:
        ex = st.slider(t("Überhöhung"), 1.0, 20.0, view3d.exaggeration(g), .5, key=f"{k}.ex")
    with c[2]:
        gap = st.slider(t("Schichten auseinanderziehen [m]"), 0.0, 5.0, 0.0, .5, key=f"{k}.gap")
    with c[3]:
        opacity = st.slider(t("Deckkraft"), .2, 1.0, .9, .1, key=f"{k}.op")
    fig = view3d.figure(g, ex, set(names) - set(shown), opacity, gap, ui.dark())
    st.plotly_chart(fig, key=f"{k}.fig", theme=None, config={"displaylogo": False, "toImageButtonOptions": {"scale": 3}})
    st.caption(t("Zwischen den Bohrungen linear interpoliert (Dreiecksnetz). Außerhalb der äußeren Bohrungen und unter der Erkundungstiefe macht "
                 "das Modell keine Aussage. Störungen und Falten sind nicht abgebildet."))
    a, b = st.columns(2, gap="medium")
    with a:
        st.markdown(f"**{t('Volumen zwischen den Bohrungen')}**")
        st.dataframe(pd.DataFrame([{t("Schicht"): u.name, "m³": num(v, 0)} for u, v in ground.volumes(g)]), hide_index=True)
        st.download_button(t("3D-Ansicht (HTML)"), lambda: fig.to_html(include_plotlyjs=True).encode(),
                           ui.filename(p.name or "modell") + "_3d.html", "text/html", on_click="ignore", icon=":material/view_in_ar:",
                           help=t("Drehbare Ansicht für den Browser, auch ohne Internet"))
        st.download_button(t("BIM-Modell (IFC4)"), lambda: ifc.export(p, g), ui.filename(p.name or "modell") + ".ifc", "application/x-step", on_click="ignore", icon=":material/deployed_code:",
                           help=t("Schichten als geschlossene Körper und Bohrungen mit Kennwerten, für Revit, Allplan, BIMcollab und andere. Lage über den angegebenen EPSG-Code."))
    with b:
        st.markdown(f"**{t('Probe: Wie gut trifft das Modell eine weggelassene Bohrung?')}**")
        rows = ground.leave_one_out(p)
        if rows:
            st.dataframe(pd.DataFrame([{t("Bohrung"): h, t("Unterkante von"): u, t("Abweichung [m]"): num(d)} for h, u, d in rows]),
                         hide_index=True)
        else:
            st.caption(t("Dafür muss mindestens eine Bohrung zwischen drei anderen liegen."))
