"""Schichten & Kennwerte: grouping the layers of all boreholes into units, their parameters, and the soil library."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from geo import ground, params, soils
from geo.i18n import num, t
from geo.model import Unit, new_id
from geo.page import ui
from geo.page.survey import _clean, _num

VALUES = {"gamma": ("γ [kN/m³]", "%.1f"), "gamma_sub": ("γ' [kN/m³]", "%.1f"), "phi": ("φ' [°]", "%.1f"),
          "c": ("c' [kN/m²]", "%.1f"), "cu": ("cu [kN/m²]", "%.0f"), "es": ("Es [MN/m²]", "%.1f"),
          "qc": ("qc [MN/m²]", "%.1f"), "kf": ("kf [m/s]", "%.1e")}
OWN = "Eingabe"
LIMITS = {"gamma": (9, 27), "gamma_sub": (0, 17), "phi": (0, 50), "c": (0, 500), "cu": (0, 1000), "es": (.05, 2000),
          "qc": (0, 100), "kf": (1e-14, 10)}


def _suggest() -> None:
    p = ui.project()
    p.units = ground.suggest_units(p)
    ui.bump("units"), ui.bump("assign")


def _units() -> None:
    p = ui.project()

    def base():
        rows = [{"nr": i, "id": u.id, "name": u.name, "code": u.code, "group": u.group or None, "state": u.state or None,
                 **{k: getattr(u, k) for k in VALUES}, "source": u.source, "ok": u.confirmed} for i, u in enumerate(p.units, 1)]
        df = pd.DataFrame(rows, columns=["nr", "id", "name", "code", "group", "state", *VALUES, "source", "ok"])
        return df.astype({"nr": float, **{k: float for k in VALUES}, "ok": bool})
    groups = list(soils.GROUPS) + [f"[{g}]" for g in soils.GROUPS[:14]]
    groups += sorted({u.group for u in p.units if u.group} - set(groups))
    out = ui.table("units", base, num_rows="dynamic", column_order=["nr", "name", "code", "group", "state", *VALUES, "source", "ok"],
                   column_config={
        "nr": st.column_config.NumberColumn(t("Nr."), format="%g", width=50, help=t(
            "Reihenfolge von oben nach unten. Zum Einschieben zum Beispiel 2,5 eingeben.")),
        "name": st.column_config.TextColumn(t("Schicht"), required=True, width="medium"),
        "code": st.column_config.TextColumn(t("Kurzzeichen"), width="small"),
        "group": st.column_config.SelectboxColumn("DIN 18196", options=groups, width="small"),
        "state": st.column_config.SelectboxColumn(t("Zustand"), options=list(soils.STATES), format_func=t, width="small"),
        **{k: st.column_config.NumberColumn(label, format=f, width="small", min_value=0.0) for k, (label, f) in VALUES.items()},
        "source": st.column_config.TextColumn(t("Quelle")),
        "ok": st.column_config.CheckboxColumn(t("bestätigt"), width="small", default=False, help=t(
            "Haken setzen, wenn der Wert als charakteristischer Wert für dieses Projekt gilt."))})
    old = {u.id: u for u in p.units}
    new, redraw = [], False
    for i, r in enumerate(out.to_dict("records")):
        name, uid = _clean(r["name"]), _clean(r["id"])
        if not name:
            continue
        u = old.get(uid)
        if u is None:
            u = Unit(new_id("s", list(old) + [v.id for _, _, v in new]), name)
            redraw = True
        code, group, state = _clean(r["code"]), _clean(r["group"]), _clean(r["state"])
        if code != u.code and soils.parse(code).mains:
            u.colour = soils.parse(code).colour
        changed = [k for k in VALUES if _num(r[k]) != getattr(u, k)]
        source = _clean(r["source"])
        if changed and source == u.source and u.source != OWN and uid:
            source, redraw = (OWN if not u.source else f"{u.source} / {OWN}" if OWN not in u.source else u.source), True
        if "es" in changed:
            u.ve = u.we = None  # an own value replaces the stress-dependent one
        u.name, u.code, u.group, u.state, u.source, u.confirmed = name, code, group, state, source, bool(r["ok"])
        for k in VALUES:
            setattr(u, k, _num(r[k]))
        nr = _num(r["nr"])
        new.append((nr if nr is not None else 1e6 + i, i, u))
    order = [n[1] for n in new]
    new.sort(key=lambda n: (n[0], n[1]))
    p.units = [n[2] for n in new]
    alive = {u.id for u in p.units}
    for h in p.holes:
        for la in h.layers:
            if la.unit and la.unit not in alive:
                la.unit = ""
    if redraw or order != [n[1] for n in new]:
        ui.bump("units"), ui.bump("assign")
        st.rerun()
    for u in p.units:
        for k, (lo, hi) in LIMITS.items():
            v = getattr(u, k)
            if v is not None and not lo <= v <= hi:
                st.warning(t("{name}: {key} = {v} ist ungewöhnlich, Einheit prüfen.", name=u.name, key=VALUES[k][0],
                             v=num(v, 2)))
        if u.gamma and u.gamma_sub and not u.gamma - 13 <= u.gamma_sub < u.gamma:
            st.warning(t("{name}: γ' passt nicht zu γ.", name=u.name))


def _typical() -> None:
    p = ui.project()
    names = {u.id: u.name for u in p.units}
    c1, c2 = st.columns([1, 2], vertical_alignment="bottom")
    with c1:
        uid = st.selectbox(t("Typische Kennwerte für"), list(names), format_func=names.get, key=f"{ui.gen()}.typ")
    u = p.unit(uid)
    typ = params.typical(u.group, u.state)
    if typ is None:
        st.info(t("Für {group} gibt es keine Tabellenwerte. Trage die Kennwerte aus Versuchen oder örtlicher Erfahrung ein.",
                  group=u.group or t("diese Bodengruppe")))
        return
    with c2:
        if st.button(t("Vorsichtige Werte für „{name}“ übernehmen", name=u.name), icon=":material/auto_fix_high:"):
            ground.apply_typical(u)
            ui.bump("units")
            st.rerun()

    def span(v, d=1):
        return "–" if v is None else num(v[0], d) if v[0] == v[1] else f"{num(v[0], d)} – {num(v[1], d)}"
    st.dataframe(pd.DataFrame([{t("Gruppe"): u.group, t("Zustand"): t(u.state) if u.state else "–", "γ": num(typ.gamma, 1),
                                "γ'": num(typ.gamma_sub, 1), "φ' [°]": span(typ.phi), "c' [kN/m²]": span(typ.c, 0),
                                "cu [kN/m²]": span(typ.cu, 0), "Es (σ = 100) [MN/m²]": num(typ.es, 1),
                                "ve / we": f"{num(typ.ve, 0)} / {num(typ.we)}" if typ.ve else "–",
                                "kf [m/s]": f"{typ.kf[1]:.0e} – {typ.kf[0]:.0e}" if typ.kf else "–"}]), hide_index=True)
    st.caption(t("Quelle: {source}. Übernommen wird bei Festigkeit und Steifigkeit das untere Ende des Bereichs.", source=params.SOURCE)
               + " " + " ".join(typ.notes))


def _assign() -> None:
    p = ui.project()
    refs = [(h, la, top) for h in p.borings for la, top in zip(h.layers, h.tops())]
    label = {u.id: f"{i}  {u.name}" for i, u in enumerate(p.units, 1)}

    def base():
        return pd.DataFrame([{"hole": h.name, "top": top, "bottom": la.bottom, "text": la.text or la.code,
                              "code": soils.to_code(la.soil), "state": t(la.state) if la.state else "", "unit": la.unit or None}
                             for h, la, top in refs], columns=["hole", "top", "bottom", "text", "code", "state", "unit"])
    # the rows are fixed here, so a change of the layers needs a fresh table
    stamp = str([(h.id, la.bottom, la.text, la.code, la.state) for h, la, _ in refs]) + str(label)
    if st.session_state.get("assign_stamp") != stamp:
        st.session_state.assign_stamp = stamp
        ui.bump("assign")
    out = ui.table("assign", base, disabled=["hole", "top", "bottom", "text", "code", "state"], column_config={
        "hole": t("Bohrung"), "top": st.column_config.NumberColumn(t("von [m]"), format="%.2f"),
        "bottom": st.column_config.NumberColumn(t("bis [m]"), format="%.2f"), "text": t("Beschreibung"), "code": t("Kurzzeichen"),
        "state": t("Zustand"), "unit": st.column_config.SelectboxColumn(t("Baugrundschicht"), options=list(label),
                                                                         format_func=lambda i: label.get(i, i), width="medium")})
    for (_, la, _), r in zip(refs, out.to_dict("records")):
        la.unit = _clean(r["unit"])


def library() -> None:
    st.caption(t("Charakteristische Erfahrungswerte nach {source} für Vorentwürfe. Ohne Nachweis von Lagerung oder Konsistenz gelten "
                 "nur die Werte für lockere Lagerung oder weiche Konsistenz.", source=params.SOURCE))

    def span(v, d=1):
        return "–" if v is None else num(v[0], d) if v[0] == v[1] else f"{num(v[0], d)}–{num(v[1], d)}"
    st.dataframe(pd.DataFrame([{t("Gruppe"): v.group, t("Zustand"): t(v.state), "γ [kN/m³]": num(v.gamma, 1), "γ'": num(v.gamma_sub, 1),
                                "φ' [°]": span(v.phi), "c' [kN/m²]": span(v.c, 0), "cu [kN/m²]": span(v.cu, 0),
                                "Es (σ = 100) [MN/m²]": num(v.es, 1), "ve": num(v.ve, 0), "we": num(v.we),
                                "kf [m/s]": f"{v.kf[1]:.0e}–{v.kf[0]:.0e}" if v.kf else "–",
                                t("Frost (ZTV E)"): soils.FROST.get(v.group, "–")} for v in params.table()]),
                 hide_index=True, height=420)


def page() -> None:
    p = ui.project()
    if not p.borings:
        st.info(t("Zuerst unter „Aufschlüsse“ Bohrungen mit Schichten eingeben."))
    else:
        with st.container(horizontal=True, vertical_alignment="center"):
            if p.units:
                with st.popover(t("Neu vorschlagen"), icon=":material/auto_awesome:"):
                    st.write(t("Ersetzt alle Baugrundschichten und Kennwerte durch einen neuen Vorschlag."))
                    st.button(t("Ersetzen"), on_click=_suggest, type="primary")
            else:
                st.button(t("Baugrundschichten vorschlagen"), icon=":material/auto_awesome:", on_click=_suggest, type="primary")
            st.caption(t("Die App ordnet gleiche Schichten der Bohrungen einander zu. Prüfe die Zuordnung: Sie bestimmt Schnitt, "
                         "3D-Modell und Berechnungen."))
        if p.units:
            st.subheader(t("Baugrundschichten und charakteristische Kennwerte"))
            _units()
            open_ = [u.name for u in p.units if not u.confirmed]
            if open_:
                st.caption(t("Noch nicht bestätigt: {names}", names=", ".join(open_)))
            if p.units:
                _typical()
            st.subheader(t("Zuordnung der Schichten"))
            _assign()
            for text in ground.order_problems(p):
                st.error(text)
    with st.expander(t("Bodenkennwerte: ganze Tabelle"), expanded=not p.borings):
        library()
