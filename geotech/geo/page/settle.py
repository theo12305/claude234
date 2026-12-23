"""Gründung: settlement of several footings and settlement over time."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from geo import i18n
from geo.calc import consolidation, group
from geo.calc.trace import Refusal, soils_of
from geo.draw import settle_sheets
from geo.i18n import num, t
from geo.page import ui
from geo.page.calc import _base_text, _need, _outcome, _place, _store
from geo.page.survey import _num

COLUMNS = ("name", "x", "y", "b", "a", "d", "v")
START = [["F1", 0.0, 0.0, 2.0, 2.0, 1.0, 700.0], ["F2", 5.0, 0.0, 2.0, 2.0, 1.0, 700.0], ["F3", 10.0, 0.0, 1.5, 1.5, 1.0, 400.0]]


@st.cache_data(max_entries=40, show_spinner=False)
def _group(_layers, _footings, stamp: str, water, s_max: float, distortion: float, lang: str) -> group.Result:
    return group.design(_layers, water, _footings, s_max, distortion)


def group_page() -> None:
    d, scope = _store("group"), "group"
    left, right = st.columns([1, 1.1], gap="medium")
    with left:
        col = _place(d, scope)
        if col is None:
            return
        st.markdown(f"**{t('Fundamente')}**", help=t("x, y: Mitte des Fundaments in einem örtlichen Netz. b: Seite in x, a: Seite in y, d: Tiefe der Sohle unter Gelände, V: "
                                                    "charakteristische Last in der Sohle (ständig und setzungswirksamer Anteil der veränderlichen Last)."))

        def base():
            return pd.DataFrame(d.get("rows") or START, columns=COLUMNS)
        number = st.column_config.NumberColumn
        out = ui.table("footings", base, num_rows="dynamic", column_config={
            "name": st.column_config.TextColumn(t("Name")), **{k: number(f"{k} [m]", format="%.2f") for k in "xybad"}, "v": number("V [kN]", format="%.0f")})
        rows, gaps = [], False
        for r in out.to_dict("records"):
            vals = [_num(r[k]) for k in COLUMNS[1:]]
            if all(v is None for v in vals):
                continue
            gaps |= any(v is None for v in vals)
            rows.append([str(r["name"]).strip() if r["name"] and r["name"] == r["name"] else f"F{len(rows) + 1}", *vals])
        d["rows"] = rows or START
        c = st.columns(2)
        with c[0]:
            s_max = ui.field(d, "s_max", t("Zulässige Setzung"), 2.5, "cm", low=.1, scope=scope, help=t("nach Bauwerk festlegen, häufig 2 bis 5 cm"))
        with c[1]:
            dist = ui.field(d, "dist", t("Zulässige Winkelverdrehung 1 :"), 500.0, low=50.0, step=50, digits=0, scope=scope, help=t(
                "Üblich nach Skempton und MacDonald: 1 : 300 Grenze für Risse in Wänden, 1 : 500 mit Sicherheit, 1 : 150 Schäden am Tragwerk"))
    with right:
        if gaps or not rows:
            st.info(t("Alle Felder ausfüllen."))
            return
        if not _need(s_max, dist):
            return
        footings = [group.Footing(*r) for r in rows]
        layers = soils_of(col)
        try:
            r = _group(layers, footings, repr((layers, rows)), col.water, s_max, dist, i18n.language())
        except Refusal as e:
            st.error(str(e))
            if all(min(f.a, f.b) > 0 for f in footings):
                ui.show(settle_sheets.plan(footings))
            return

        def extra():
            st.dataframe(pd.DataFrame([{t("Name"): q.footing.name, "Δσ [kN/m²]": num(q.net, 1), t("eigene Last [cm]"): num(q.own), t("Nachbarn [cm]"): num(q.others),
                                        t("Summe [cm]"): num(q.total), t("Schiefstellung"): max((f"1/{num(1 / abs(v), 0)}" for v in q.tilt if abs(v) > 1e-6), key=lambda v: -float(
                                            v[2:].replace(".", "").replace(",", "")), default="–")} for q in r.rows]), hide_index=True)
        inputs = [(f.name, f"x {num(f.x)}, y {num(f.y)}, b × a {num(f.b)} × {num(f.a)} m, d {num(f.d)} m, V {num(f.v, 0)} kN") for f in footings]
        inputs += [(t("Zulässige Setzung"), f"{num(s_max)} cm"), (t("Zulässige Winkelverdrehung 1 :"), num(dist, 0))]
        _outcome(t("Setzung mehrerer Fundamente"), r, settle_sheets.plan(footings, r), inputs, [u for u, *_ in col.layers], _base_text(col, d), "group", extra)


@st.cache_data(max_entries=40, show_spinner=False)
def _time(_strata, _drains, stamp: str, args: tuple, lang: str) -> consolidation.Result:
    return consolidation.design(_strata, *args, _drains)


def time_page() -> None:
    d, scope = _store("time"), "time"
    left, right = st.columns([1, 1.1], gap="medium")
    with left:
        col = _place(d, scope)
        if col is None:
            return
        layers, units = soils_of(col), [u for u, *_ in col.layers]
        runs = consolidation.strata_of(layers, [u.kf for u in units])
        # humous topsoil at the surface is stripped before building
        runs = [r for r in runs if not (r[0].top == 0 and r[0].bottom < 1 and len(r) == 1)]
        if not runs:
            st.info(t("An dieser Stelle gibt es keine bindige oder organische Schicht."))
            return
        names = {f"{r[0].top:.2f}": f"{', '.join(s.name for s in r)} ({num(r[0].top)}–{num(r[-1].bottom)} m)" for r in runs}
        thick = max(runs, key=lambda r: r[-1].bottom - r[0].top)
        pick = ui.choice(d, "run", t("Weiche Schichten"), list(names), f"{thick[0].top:.2f}", names, scope=scope)
        strata = next(r for r in runs if f"{r[0].top:.2f}" == pick)
        for s in strata:
            c = st.columns([1.2, 1, 1, 1], vertical_alignment="bottom")
            c[0].markdown(f"**{s.name}**  \n{num(s.top)}–{num(s.bottom)} m")
            with c[1]:
                s.es = ui.field(d, f"es.{s.top}.{s.es}", "Es", s.es or None, "MN/m²", step=.5, digits=2, scope=scope, help=t("Steifemodul im Spannungsbereich der Last")) or 0.0
            with c[2]:
                s.kf = (ui.field(d, f"kf.{s.top}.{s.kf}", "kf", s.kf * 1e9 or None, "10⁻⁹ m/s", step=.1, digits=3, scope=scope,
                                 help=t("Tabellenwerte sind das untere Ende der Spanne: Die Setzung läuft dann langsamer.")) or 0.0) * 1e-9
            c[3].metric("c_v [m²/a]", num(s.cv * 365 * 86400) if s.cv else "–")
        last = strata[-1]
        c = st.columns(3)
        with c[0]:
            load = ui.field(d, "load", t("Zusatzspannung Δσ"), 60.0, "kN/m²", step=5, digits=1, scope=scope, help=t("Flächenlast, zum Beispiel Dammhöhe mal Wichte"))
        with c[1]:
            base = ui.field(d, "base", t("Tiefe der Lastfläche"), 0.0, t("m u. GOK"), scope=scope)
        with c[2]:
            wide = ui.switch(d, "wide", t("große Fläche"), True, t("Die Spannung nimmt mit der Tiefe nicht ab. Sonst Spannung unter der Mitte eines Rechtecks nach Steinbrenner."), scope)
        b = a = None
        if not wide:
            c = st.columns(2)
            with c[0]:
                b = ui.field(d, "b", t("Breite"), 10.0, "m", low=.2, scope=scope)
            with c[1]:
                a = ui.field(d, "a", t("Länge"), 30.0, "m", low=.2, scope=scope)
        i1 = next(i for i, la in enumerate(layers) if la.bottom == last.bottom)
        c = st.columns(2)
        with c[0]:
            up = ui.switch(d, f"up.{pick}", t("Entwässerung nach oben"), True, t("Vorgeschlagen: ja, wenn darüber eine durchlässige Schicht oder die Geländeoberfläche liegt"), scope)
        with c[1]:
            down = ui.switch(d, f"down.{pick}", t("Entwässerung nach unten"), i1 + 1 < len(layers) and not layers[i1 + 1].cohesive, t(
                "Vorgeschlagen: ja, wenn darunter eine durchlässige Schicht erkundet ist"), scope)
        c = st.columns(3)
        with c[0]:
            build = ui.field(d, "build", t("Dauer des Lastaufbaus"), 60.0, "d", step=10, digits=0, scope=scope, help=t("Die Last wächst in dieser Zeit gleichmäßig an."))
        with c[1]:
            wait = ui.field(d, "wait", t("Liegezeit"), 365.0, "d", low=1.0, step=30, digits=0, scope=scope, help=t("ab Beginn der Belastung bis zum Weiterbau"))
        with c[2]:
            rest = ui.field(d, "rest", t("Zulässige Restsetzung"), 3.0, "cm", low=.1, step=.5, digits=1, scope=scope, help=t("Setzung nach der Liegezeit"))
        drains = None
        spec: list = []
        if ui.switch(d, "drains", t("Vertikaldräns"), False, scope=scope):
            c = st.columns(3)
            with c[0]:
                kind = ui.choice(d, "dkind", t("Dränart"), ["band", "round"], "band", {"band": t("Banddrän"), "round": t("Runddrän, Sanddrän")}, scope=scope)
                pattern = ui.choice(d, "pattern", t("Anordnung"), list(consolidation.PATTERNS), "triangle", {k: t(v) for k, (v, _) in consolidation.PATTERNS.items()}, scope=scope)
            with c[1]:
                space = ui.field(d, "space", t("Dränabstand"), 1.5, "m", low=.3, scope=scope)
                tip = ui.field(d, f"tip.{pick}", t("Dränfuß"), last.bottom, t("m u. GOK"), scope=scope)
            with c[2]:
                if kind == "band":
                    w1, w2 = ui.field(d, "bw", t("Breite"), 100.0, "mm", low=10.0, step=5, digits=0, scope=f"{scope}.band"), ui.field(d, "bt", t("Dicke"), 5.0, "mm", low=1.0, step=1, digits=1, scope=scope)
                    dw = consolidation.band(w1, w2) / 1000 if w1 and w2 else None
                else:
                    dw = ui.field(d, "dw", t("Durchmesser"), .3, "m", low=.03, step=.05, scope=scope)
            c = st.columns(3)
            with c[0]:
                ratio = ui.field(d, "ratio", "c_h / c_v", 1.0, low=.5, high=10.0, scope=scope, help=t("waagerecht zu senkrecht, in geschichteten Böden 2 und mehr; 1 ist vorsichtig"))
            with c[1]:
                smear = ui.field(d, "smear", t("Störzone d_s / d_w"), 2.0, low=1.0, high=6.0, scope=scope, help=t("Beim Einbringen gestörter Boden um den Drän, 1 = keine Störung"))
            with c[2]:
                smear_k = ui.field(d, "smear_k", "k_h / k_s", 2.0, low=1.0, high=10.0, scope=scope, help=t("Durchlässigkeit des ungestörten Bodens zu der der Störzone"))
            spec = [space, dw, tip, ratio, smear, smear_k]
            if all(v is not None for v in spec):
                drains = consolidation.Drains(space, dw, pattern, tip, ratio, smear, smear_k)
    with right:
        if not _need(load, base, build, wait, rest, *spec, *([] if wide else [a, b])):
            return
        drawing = lambda r=None: settle_sheets.consolidation_sheet(layers, col.water, strata, load, base, b, up, down, drains, r)  # noqa: E731
        try:
            args = (load, up, down, build, wait, rest, b, a, base)
            r = _time(strata, drains, repr((strata, drains)), args, i18n.language())
        except Refusal as e:
            st.error(str(e))
            ui.show(drawing())
            return

        def extra():
            c = st.columns(3)
            c[0].metric(t("Endsetzung"), f"{num(r.final, 1)} cm")
            c[1].metric(f"U ({num(wait, 0)} d)", f"{num(r.reached * 100, 0)} %", help=t("bis dahin eingetretener Anteil der Endsetzung"))
            c[2].metric(t("90 % erreicht nach"), f"{num(r.t90, 0)} d" if r.t90 < 36500 else t("mehr als 100 Jahren"))
            if r.surcharge:
                st.metric(t("Erforderliche Vorbelastung"), f"+ {num(r.surcharge, 0)} kN/m²", help=t("zusätzliche Last während der Liegezeit, damit die zulässige Restsetzung eingehalten ist"))
        inputs = [(s.name, f"{num(s.top)}–{num(s.bottom)} m, Es {num(s.es)} MN/m², kf {s.kf:.1e} m/s") for s in strata]
        inputs += [(t("Zusatzspannung Δσ"), f"{num(load, 1)} kN/m²" + (f", {num(b)} × {num(a)} m" if not wide else "")), (t("Dauer des Lastaufbaus"), f"{num(build, 0)} d"),
                   (t("Liegezeit"), f"{num(wait, 0)} d"), (t("Zulässige Restsetzung"), f"{num(rest, 1)} cm")]
        if drains:
            inputs.append((t("Vertikaldräns"), f"{t(consolidation.PATTERNS[drains.pattern][0])}, s = {num(drains.spacing)} m, d_w = {num(drains.d_w * 1000, 0)} mm, "
                                               f"{t('Dränfuß')} {num(drains.depth)} m; c_h/c_v {num(drains.ratio_h)}; d_s/d_w {num(drains.smear)}; k_h/k_s {num(drains.smear_k)}"))
        _outcome(t("Setzung über die Zeit"), r, drawing(r), inputs, [u for u, s in zip(units, layers) if any(v.top == s.top for v in strata)], _base_text(col, d), "time", extra)
