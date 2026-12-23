"""Aufschlüsse: list of the explorations, their data and layers beside the live profile, and the import."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from geo import cpt, lab, soils, tables
from geo.draw import sheets
from geo.i18n import num, t
from geo.model import (HOLE_KINDS, PROBES, SAMPLE_KINDS, WATER_KINDS, WATER_STATUS, Hole, Layer, Sample, Water, check, new_id)
from geo.page import cpt as cpt_page
from geo.page import ui


def _clean(v) -> str:
    return "" if v is None or v is pd.NA or isinstance(v, float) and v != v else str(v).strip()


def _num(v) -> float | None:
    return None if v is None or v is pd.NA or v != v else float(v)


def add(kind: str = "BK") -> None:
    p = ui.project()
    prefix = kind if kind in PROBES else "BK"
    n = 1
    while f"{prefix}{n}" in [h.name for h in p.holes]:
        n += 1
    h = Hole(new_id("h", [o.id for o in p.holes]), f"{prefix}{n}", kind)
    p.holes.append(h)
    st.session_state[f"{ui.gen()}.hole"] = h.id


def importer() -> None:
    p = ui.project()
    st.markdown(t("Eine Tabelle mit einer Zeile je Schicht. Spalten: Bohrung, Rechtswert, Hochwert, Ansatzhöhe, Grundwasser, "
                  "von, bis, Beschreibung, Kurzzeichen, Zustand, Bodengruppe. Pflicht sind Bohrung, bis und Beschreibung oder "
                  "Kurzzeichen."))
    st.download_button(t("Vorlage (CSV)"), "\ufeff" + tables.template(), t("vorlage_bohrungen.csv"), "text/csv", on_click="ignore",
                       icon=":material/download:")
    n = st.session_state.get("import_no", 0)
    up = st.file_uploader(t("CSV- oder Excel-Datei"), ["csv", "txt", "xlsx", "xlsm"], key=f"import.{n}")
    text = st.text_area(t("oder aus Excel kopieren und hier einfügen (mit Kopfzeile)"), key=f"paste.{n}", height=120)
    if not up and not text.strip():
        return
    try:
        rows = tables.read_rows(up.name, up.getvalue()) if up else tables.text_rows(text)
        holes, notes = tables.read_table(rows, p.holes)
    except ValueError as e:
        st.error(str(e))
        return
    for note in notes:
        st.warning(note)
    if not holes:
        return
    st.dataframe(pd.DataFrame([{t("Bohrung"): h.name, "x": h.x, "y": h.y, "z": h.z, t("Schichten"): len(h.layers),
                                t("Endteufe"): h.depth} for h in holes]), hide_index=True)
    names = {h.name for h in p.holes}
    again = [h.name for h in holes if h.name in names]
    if again:
        st.warning(t("Schon vorhanden und wird ersetzt: {names}", names=", ".join(again)))
    if st.button(t("{n} Bohrungen übernehmen", n=len(holes)), type="primary"):
        tables.merge(p, holes)
        st.session_state.import_no = n + 1
        st.session_state.gen += 1
        st.session_state[f"{ui.gen()}.hole"] = holes[0].id
        st.rerun()


def _layers(h: Hole) -> None:
    name = f"layers.{h.id}"

    def base():
        return pd.DataFrame({"bottom": pd.Series([la.bottom for la in h.layers], dtype=float),
                             "text": pd.Series([la.text for la in h.layers], dtype=object),
                             "code": pd.Series([la.code for la in h.layers], dtype=object),
                             "state": pd.Series([la.state for la in h.layers], dtype=object),
                             "group": pd.Series([la.group for la in h.layers], dtype=object),
                             "colour": pd.Series([la.colour for la in h.layers], dtype=object),
                             "lime": pd.Series([la.lime for la in h.layers], dtype=object),
                             "unit": pd.Series([la.unit for la in h.layers], dtype=object)})
    groups = list(soils.GROUPS) + [f"[{g}]" for g in soils.GROUPS[:14]]
    groups += sorted({la.group for la in h.layers if la.group} - set(groups))
    out = ui.table(name, base, num_rows="dynamic", column_order=["bottom", "text", "code", "state", "group", "colour", "lime"],
                   column_config={
        "bottom": st.column_config.NumberColumn(t("bis [m]"), min_value=0.01, format="%.2f", width=75, required=True,
                                                help=t("Unterkante der Schicht unter Gelände. Neue Zeilen werden nach der Tiefe einsortiert.")),
        "text": st.column_config.TextColumn(t("Beschreibung"), width=230, help=t(
            "Zum Beispiel „Feinsand, schwach schluffig“. Das Kurzzeichen wird daraus gelesen.")),
        "code": st.column_config.TextColumn(t("Kurzzeichen"), width=125, help=t(
            "Leer lassen = aus der Beschreibung. Zum Beispiel fS,u',g* oder A[S,g]. ' = schwach, * = stark.")),
        "state": st.column_config.SelectboxColumn(t("Konsistenz / Lagerung"), options=["", *soils.STATES], format_func=t, width=175),
        "group": st.column_config.SelectboxColumn("DIN 18196", options=["", *groups], width=118, help=t(
            "Leer lassen = Vorschlag aus dem Kurzzeichen, im Profil mit „?“ gekennzeichnet.")),
        "colour": st.column_config.TextColumn(t("Farbe"), width="small"),
        "lime": st.column_config.SelectboxColumn(t("Kalk"), options=["", "o", "+", "++"], width="small", help=t(
            "o kalkfrei, + kalkhaltig, ++ stark kalkhaltig")),
    })
    rows = []
    for r in out.to_dict("records"):
        bottom = _num(r["bottom"])
        if bottom is None:
            if _clean(r["text"]) or _clean(r["code"]):
                st.warning(t("Eine Zeile ohne Tiefe wird nicht verwendet: {text}", text=_clean(r["text"]) or _clean(r["code"])))
            continue
        rows.append(Layer(round(bottom, 3), _clean(r["text"]), _clean(r["code"]), _clean(r["state"]), _clean(r["group"]),
                          _clean(r["colour"]), _clean(r["lime"]), _clean(r["unit"])))
    rows.sort(key=lambda la: la.bottom)
    h.layers = rows
    with st.popover(t("Schichten aus Text einfügen"), icon=":material/content_paste:", key=f"{ui.key(name)}.pop"):
        text = st.text_area(t("Eine Schicht je Zeile, zum Beispiel: 0,00 - 0,40 m Mutterboden, braun"), height=160,
                            key=f"{ui.key(name)}.text")
        found, notes = tables.read_layers(text)
        for n in notes:
            st.warning(n)
        if found and st.button(t("{n} Schichten übernehmen (ersetzt die Tabelle)", n=len(found)), key=f"{ui.key(name)}.take"):
            h.layers = found
            ui.bump(name)
            st.rerun()


def _water(h: Hole) -> None:
    scope = f"w.{h.id}"
    names = {k: t(v) for k, v in WATER_STATUS.items()}
    if h.water and h.water_status != "ja":
        h.water_status = "ja"
        st.session_state.pop(f"{ui.gen()}.{scope}.water_status", None)
    d = {"water_status": h.water_status}
    ui.choice(d, "water_status", t("Grundwasser"), list(WATER_STATUS), "unbekannt", names, scope=scope, horizontal=True,
              help=t("„Nicht gemessen“ ist etwas anderes als „nicht angetroffen“: Eine Berechnung braucht eine klare Angabe."))
    h.water_status = d["water_status"]
    if h.water_status != "ja":
        h.water = [] if h.water_status == "kein" else h.water
        return

    def base():
        return pd.DataFrame({"depth": pd.Series([w.depth for w in h.water], dtype=float),
                             "kind": pd.Series([w.kind for w in h.water], dtype=object),
                             "date": pd.Series([w.date for w in h.water], dtype=object)})
    out = ui.table(f"water.{h.id}", base, num_rows="dynamic", column_config={
        "depth": st.column_config.NumberColumn(t("Tiefe [m u. GOK]"), format="%.2f", required=True),
        "kind": st.column_config.SelectboxColumn(t("Art"), options=list(WATER_KINDS), format_func=lambda k: t(WATER_KINDS[k]),
                                                 default="ruhe", required=True),
        "date": st.column_config.TextColumn(t("Datum"))})
    h.water = [Water(_num(r["depth"]), _clean(r["kind"]) or "ruhe", _clean(r["date"])) for r in out.to_dict("records")
               if _num(r["depth"]) is not None]


def _samples(h: Hole) -> None:
    def base():
        return pd.DataFrame({"name": pd.Series([s.name for s in h.samples], dtype=object),
                             "top": pd.Series([s.top for s in h.samples], dtype=float),
                             "bottom": pd.Series([s.bottom for s in h.samples], dtype=float),
                             "kind": pd.Series([s.kind for s in h.samples], dtype=object)})
    out = ui.table(f"samples.{h.id}", base, num_rows="dynamic", column_config={
        "name": st.column_config.TextColumn(t("Probe")),
        "top": st.column_config.NumberColumn(t("von [m]"), format="%.2f", required=True),
        "bottom": st.column_config.NumberColumn(t("bis [m]"), format="%.2f"),
        "kind": st.column_config.SelectboxColumn(t("Art"), options=list(SAMPLE_KINDS), default="g", required=True,
                                                 format_func=lambda k: t(SAMPLE_KINDS[k]))})
    h.samples = [Sample(_num(r["top"]), _num(r["bottom"]) if _num(r["bottom"]) is not None else _num(r["top"]),
                        _clean(r["kind"]) or "g", _clean(r["name"])) for r in out.to_dict("records") if _num(r["top"]) is not None]


def _cpt(h: Hole) -> None:
    """Readings of a cone penetration test: table with qc, fs, u2 and the import of GEF, CSV and Excel files."""
    name = f"probe.{h.id}"
    more = {round(r[0], 4): r[1:] for r in h.friction}

    def base():
        rows = [[z, q, *more.get(round(z, 4), [None, None])] for z, q in h.probe]
        return pd.DataFrame(rows, columns=["depth", "value", "fs", "u2"], dtype=float)
    number = st.column_config.NumberColumn
    out = ui.table(name, base, num_rows="dynamic", height=320, column_config={
        "depth": number(t("Tiefe [m]"), format="%.2f", required=True), "value": number("qc [MN/m²]", format="%.2f", required=True, min_value=0.0),
        "fs": number("fs [kN/m²]", format="%.1f"), "u2": number("u2 [kN/m²]", format="%.1f")})
    rows = sorted(([_num(r[k]) for k in ("depth", "value", "fs", "u2")] for r in out.to_dict("records") if _num(r["depth"]) is not None and _num(r["value"]) is not None), key=lambda r: r[0])
    h.probe = [r[:2] for r in rows]
    h.friction = [[r[0], *r[2:]] for r in rows if r[2] is not None or r[3] is not None]
    with st.popover(t("Messdatei einlesen"), icon=":material/upload_file:", key=f"{ui.key(name)}.pop"):
        st.caption(t("GEF-Datei oder Tabelle (CSV, Excel) mit den Spalten Tiefe, qc, fs, u2. Ohne Einheit im Spaltenkopf gilt: qc in MN/m², fs und u2 in kN/m²."))
        up = st.file_uploader(t("Messdatei"), ["gef", "csv", "txt", "xlsx"], key=f"{ui.key(name)}.file")
        if up:
            try:
                found, notes = cpt.read(up.name, up.getvalue())
            except ValueError as e:
                st.error(str(e))
                return
            for n in notes:
                st.warning(n)
            if st.button(t("{n} Werte übernehmen", n=len(found)), key=f"{ui.key(name)}.take", type="primary"):
                h.probe = [r[:2] for r in found]
                h.friction = [[r[0], *r[2:]] for r in found if r[2] is not None or r[3] is not None]
                ui.bump(name)
                st.rerun()


def _probe(h: Hole) -> None:
    name = f"probe.{h.id}"
    label = t("Schläge N10")

    def base():
        return pd.DataFrame({"depth": pd.Series([v[0] for v in h.probe], dtype=float),
                             "value": pd.Series([v[1] for v in h.probe], dtype=float)})
    out = ui.table(name, base, num_rows="dynamic", height=320, column_config={
        "depth": st.column_config.NumberColumn(t("Tiefe [m]"), format="%.2f", required=True),
        "value": st.column_config.NumberColumn(label, format="%.1f", required=True, min_value=0.0)})
    h.probe = sorted([_num(r["depth"]), _num(r["value"])] for r in out.to_dict("records")
                     if _num(r["depth"]) is not None and _num(r["value"]) is not None)
    with st.popover(t("Messwerte einfügen"), icon=":material/content_paste:", key=f"{ui.key(name)}.pop"):
        text = st.text_area(t("Tiefe und Wert je Zeile, zum Beispiel aus Excel kopiert"), height=160, key=f"{ui.key(name)}.text")
        found, notes = tables.read_probe(text)
        for n in notes:
            st.warning(n)
        if found and st.button(t("{n} Werte übernehmen", n=len(found)), key=f"{ui.key(name)}.take"):
            h.probe = found
            ui.bump(name)
            st.rerun()
    if h.kind in ("DPH", "DPL") and h.probe:
        with st.expander(t("Lagerungsdichte aus der Sondierung")):
            st.caption(t("DIN EN 1997-2, Anhang G: nur für Sande und Kies-Sande mit 3 ≤ N10 ≤ 50. Ein Anhalt, kein Nachweis; in bindigen "
                         "Böden nicht anwendbar."))
            d = st.session_state.setdefault("dens", {})
            c1, c2 = st.columns(2)
            with c1:
                w = ui.field(d, f"gw{h.id}", t("Grundwasser"), None, "m", scope="dens")
            with c2:
                g = ui.choice(d, f"gr{h.id}", t("Kornverteilung"), ["E", "W"], "E",
                              {"E": t("eng gestuft (CU ≤ 3)"), "W": t("weit gestuft (CU ≥ 6)")}, scope="dens")
            rows, top = [], 0.0
            while top < h.probe[-1][0]:
                part = [v for z, v in h.probe if top < z <= top + 1]
                if part:
                    mean = sum(part) / len(part)
                    i_d = lab.relative_density(h.kind, mean, w is not None and top + .5 > w, g)
                    rows.append({t("Tiefe [m]"): f"{num(top, 0)}–{num(top + 1, 0)}", "N10": num(mean, 1),
                                 "I_D": num(i_d) if i_d is not None else "–", t("Lagerung"): t(lab.density_name(i_d)) if i_d is not None
                                 else t("außerhalb der Gültigkeit")})
                top += 1
            st.dataframe(pd.DataFrame(rows), hide_index=True)


def page() -> None:
    p = ui.project()
    k_sel = f"{ui.gen()}.hole"
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        if p.holes:
            ids = [h.id for h in p.holes]
            if st.session_state.get(k_sel) not in ids:
                st.session_state[k_sel] = st.session_state.get("last_hole") if st.session_state.get("last_hole") in ids else ids[0]
            sel = st.pills(t("Aufschluss"), ids, format_func=lambda i: p.hole(i).name, key=k_sel, required=True,
                           label_visibility="collapsed")
            st.session_state.last_hole = sel
        st.button(t("Bohrung"), icon=":material/add:", on_click=add)
        st.button(t("Sondierung"), icon=":material/add:", on_click=add, args=("DPH",))
        with st.popover(t("Import"), icon=":material/upload_file:"):
            importer()
    if not p.holes:
        return
    h = p.hole(sel)
    left, right = st.columns([1, 1], gap="medium")
    with left:
        d = vars(h)
        c = st.columns([1, 1.7, 1])
        with c[0]:
            h.name = st.text_input(t("Name"), h.name, key=f"{ui.gen()}.{h.id}.name").strip() or h.name
        with c[1]:
            kinds = [k for k in HOLE_KINDS if (k in PROBES) == h.is_probe]
            ui.choice(d, "kind", t("Art"), kinds, kinds[0], {k: t(v) for k, v in HOLE_KINDS.items()}, scope=h.id)
        with c[2]:
            h.date = st.text_input(t("Datum"), h.date, key=f"{ui.gen()}.{h.id}.date")
        c = st.columns(3)
        with c[0]:
            ui.field(d, "x", t("Rechtswert"), None, "m", low=None, scope=h.id, step=1)
        with c[1]:
            ui.field(d, "y", t("Hochwert"), None, "m", low=None, scope=h.id, step=1)
        with c[2]:
            ui.field(d, "z", t("Ansatzhöhe"), None, "m NHN", low=None, scope=h.id, help=t("Geländehöhe am Ansatzpunkt"))
        if h.kind == "CPT":
            _cpt(h)
        elif h.is_probe:
            _probe(h)
        else:
            tabs = {"l": t("Schichten"), "w": t("Grundwasser"), "p": t("Proben")}
            view = st.segmented_control(t("Ansicht"), list(tabs), format_func=tabs.get, default="l", required=True,
                                        key=f"{ui.gen()}.view", label_visibility="collapsed")
            {"l": _layers, "w": _water, "p": _samples}[view](h)
        for f in check(p):
            if h.name in f.where.split(", "):
                (st.error if f.level == "bad" else st.warning)(f.text)
        if st.button(t("{name} löschen", name=h.name), icon=":material/delete:", type="tertiary"):
            _delete(h.id)
    with right:
        probes = [o for o in p.holes if o.is_probe and o.probe]
        beside = None
        c1, c2 = st.columns(2)
        with c1:
            scale = st.selectbox(t("Maßstab"), [None, 20, 25, 50, 75, 100, 150, 200, 250, 500], key=f"{ui.gen()}.scale",
                                 format_func=lambda v: t("passend") if v is None else f"1 : {v}")
        with c2:
            if probes and h.layers:
                pid = st.selectbox(t("Sondierung daneben"), [None] + [o.id for o in probes], key=f"{ui.gen()}.{h.id}.beside",
                                   format_func=lambda i: "–" if i is None else p.hole(i).name)
                beside = p.hole(pid) if pid else None
        if h.layers or h.probe:
            s = sheets.profile(p, h, scale, soundings=beside)
            ui.show(sheets.profile(p, h, scale, sheet=False, soundings=beside))
            ui.downloads(s, ui.filename(h.name), f"{ui.gen()}.{h.id}")
        else:
            st.info(t("Trage links die Messwerte ein oder lies eine Datei ein.") if h.is_probe else t("Trage links die erste Schicht ein: Unterkante und Beschreibung. Das Profil entsteht dabei."))
        if h.kind == "CPT" and h.friction:
            cpt_page.evaluation(h)
        with st.expander(t("Lageplan")):
            ui.show(sheets.site_plan(p))
        with st.expander(t("Zeichenerklärung")):
            ui.show(sheets.legend())


@st.dialog("⌫")
def _delete(hole_id: str) -> None:
    p = ui.project()
    h = p.hole(hole_id)
    st.write(t("{name} mit allen Schichten und Proben löschen?", name=h.name))
    if st.button(t("Löschen"), type="primary"):
        p.holes.remove(h)
        for s in p.sections:
            s.holes = [i for i in s.holes if i != hole_id]
        st.rerun()
