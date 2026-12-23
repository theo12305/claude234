"""Aufschlüsse: evaluation of a cone penetration test beside its profile."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from geo import cpt, ground
from geo.calc.trace import Refusal
from geo.draw import field_sheets
from geo.i18n import num, t
from geo.model import Hole
from geo.page import ui


def evaluation(h: Hole) -> None:
    p = ui.project()
    d, scope = p.calc.setdefault(f"cpt.{h.id}", {}), f"cpt.{h.id}"
    st.markdown(f"**{t('Auswertung der Drucksondierung')}**")
    c = st.columns(4, vertical_alignment="bottom")
    with c[0]:
        water = ui.field(d, "gw", t("Grundwasser"), None, t("m u. GOK"), scope=scope)
    with c[1]:
        nkt = ui.field(d, "nkt", "Nkt", 16.0, low=5.0, high=30.0, step=1, digits=1, scope=scope, help=t("cu = (qt − σv) / Nkt. Üblich 10 bis 18, am besten an Laborversuchen geeicht. Ein hoher Wert gibt ein kleines cu."))
    with c[2]:
        area = ui.field(d, "a", t("Flächenverhältnis a"), .8, low=.31, high=1.0, step=.05, scope=scope, help=t("aus dem Kalibrierschein der Sonde, für qt = qc + u2 · (1 − a)"))
    with c[3]:
        thin = ui.field(d, "thin", t("Mindestdicke"), .5, "m", low=.1, step=.1, scope=scope, help=t("Dünnere Lagen werden der ähnlicheren Nachbarschicht zugeschlagen."))
    if None in (nkt, area, thin):
        st.info(t("Alle Felder ausfüllen."))
        return
    more = {round(r[0], 4): r[1:] for r in h.friction}
    rows = [[z, q, *more.get(round(z, 4), [None, None])] for z, q in h.probe]
    if water is None:
        st.caption(t("Ohne Grundwasserstand ist ohne Auftrieb gerechnet."))
    try:
        r = cpt.evaluate(rows, water, nkt, area, thin)
    except Refusal as e:
        st.info(str(e))
        return
    s = field_sheets.cpt_sheet(h.name, r, water)
    ui.show(s)
    ui.downloads(s, ui.filename(f"CPT_{h.name}"), f"{ui.gen()}.{h.id}.cpt")
    st.dataframe(pd.DataFrame([{"": i, t("von [m]"): num(la.top), t("bis [m]"): num(la.bottom), t("Bodenverhaltenstyp"): t(cpt.NAMES[la.zone]), "qc [MN/m²]": num(la.qc, 1), "Rf [%]": num(la.rf, 1),
                                "Ic": num(la.ic), "φ' [°]": num(la.phi, 0) if la.phi else "–", "cu [kN/m²]": num(la.cu, 0) if la.cu else "–", "Es [MN/m²]": num(la.m, 0), "kf [m/s]": f"{la.kf:.0e}"}
                               for i, la in enumerate(r.layers, 1)]), hide_index=True)
    for n in r.notes:
        st.caption("• " + n)
    _units(h, d, scope)


def _units(h: Hole, d: dict, scope: str) -> None:
    """Mean cone resistance for the units of a neighbouring borehole, as the bored pile needs it."""
    p = ui.project()
    holes = {o.id: o.name for o in p.borings}
    if not holes or not p.units:
        return
    with st.expander(t("Mittleren Spitzenwiderstand in die Baugrundschichten übernehmen")):
        near = min(p.borings, key=lambda o: abs(o.x - h.x) + abs(o.y - h.y) if None not in (o.x, o.y, h.x, h.y) else 1e9)
        o = p.hole(ui.choice(d, "beside", t("Schichtgrenzen aus"), list(holes), near.id, holes, scope=scope))
        off = h.z - o.z if None not in (h.z, o.z) else 0.0
        try:
            col = ground.column_of_hole(p, o)
        except ground.GroundError as e:
            st.info(str(e))
            return
        found = cpt.means(h.probe, [(u, a + off, b + off) for u, a, b in col.layers])
        if not found:
            st.info(t("Die Sondierung trifft keine Schicht dieser Bohrung."))
            return
        st.dataframe(pd.DataFrame([{t("Schicht"): u.name, "qc [MN/m²]": num(q, 1), t("Messwerte"): n, t("bisher"): num(u.qc, 1)} for u, q, n in found]), hide_index=True)
        if st.button(t("qc übernehmen"), icon=":material/input:", key=f"{ui.gen()}.{scope}.take"):
            for u, q, _ in found:
                u.qc, u.confirmed = round(q, 1), False
                u.source = " / ".join(dict.fromkeys(v for v in (u.source, h.name) if v))
            ui.bump("units")
            st.toast(t("Kennwerte übernommen."))
