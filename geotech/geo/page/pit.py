"""Baugrube: uplift, hydraulic heave and dewatering."""
from __future__ import annotations

import streamlit as st

from geo import i18n, params
from geo.calc import dewatering, heave, uplift
from geo.calc.trace import Refusal, soils_of
from geo.draw import pit_sheets
from geo.i18n import num, t
from geo.page import ui
from geo.page.calc import SITUATIONS, _base_text, _need, _outcome, _place, _store


def situation(d: dict, scope: str, default: str = "BS-T") -> str:
    return ui.choice(d, "sit", t("Bemessungssituation"), list(SITUATIONS), default, {k: t(v) for k, v in SITUATIONS.items()}, scope=scope)


def _depth(z: float) -> str:
    return t("{z:.2f} m u. GOK", z=z) if z >= 0 else t("{z:.2f} m über GOK", z=-z)


def uplift_page() -> None:
    d, scope = _store("uplift"), "uplift"
    left, right = st.columns([1, 1.1], gap="medium")
    with left:
        col = _place(d, scope)
        if col is None:
            return
        kind = ui.choice(d, "kind", t("Nachweis für"), ["layer", "box"], "layer", {"layer": t("Dichte Schicht unter der Baugrube"), "box": t("Bauwerk im Grundwasser")},
                         scope=scope, horizontal=True)
        layers = soils_of(col)
        source = _base_text(col, d)
        if kind == "layer":
            c = st.columns(2)
            with c[0]:
                pit = ui.field(d, "pit", t("Baugrubensohle"), 3.0, t("m u. GOK"), low=.1, scope=scope)
            with c[1]:
                sit = situation(d, scope)
            marks = uplift.bases(layers, pit) if pit else []
            if pit and not marks:
                st.error(t("Unter der Baugrubensohle liegt keine erkundete Schichtgrenze."))
                return
            c = st.columns(3)
            with c[0]:
                base = ui.choice(d, "base", t("Unterkante dichte Schicht"), marks or [0.0], (marks or [0.0])[0], {z: f"{num(z)} m" for z in marks or [0.0]}, scope=f"{scope}.{pit}",
                                 help=t("Schichtgrenze, an der das gespannte Grundwasser von unten drückt"))
            with c[1]:
                head = ui.field(d, f"head.{num(col.water)}", t("Druckspiegel"), col.water, t("m u. GOK"), low=None, scope=scope,
                                help=t("Druckhöhe des Wassers unter der dichten Schicht. Vorgeschlagen ist der Bemessungswasserstand; negative Werte liegen über Gelände."))
            with c[2]:
                flood = ui.field(d, "flood", t("Wasser in der Baugrube"), 0.0, "m", scope=scope, help=t("Wasserhöhe über der Sohle, zum Beispiel bei Unterwasseraushub"))
        else:
            if col.water is None:
                st.info(t("Ohne Grundwasser gibt es keinen Auftrieb."))
                return
            c = st.columns(3)
            with c[0]:
                b = ui.field(d, "b", t("Breite"), 5.0, "m", low=.1, scope=scope)
            with c[1]:
                a = ui.field(d, "a", t("Länge"), 8.0, "m", low=.1, scope=scope)
            with c[2]:
                depth = ui.field(d, "depth", t("Bauwerkssohle"), 4.0, t("m u. GOK"), low=.1, scope=scope)
            c = st.columns(2)
            with c[0]:
                weight = ui.field(d, "weight", t("Kleinstes ständiges Gewicht"), 1200.0, "kN", step=50, digits=0, scope=scope,
                                  help=t("im ungünstigsten Zustand, meist im Bauzustand"))
            with c[1]:
                sit = situation(d, scope, "BS-P")
            c = st.columns(2, vertical_alignment="bottom")
            with c[0]:
                rub = ui.switch(d, "rub", t("Wandreibung ansetzen"), False, scope=scope)
            with c[1]:
                eta = ui.field(d, "eta", t("Anpassungsfaktor η"), .8, low=.1, high=1.0, step=.05, scope=scope, help=t("DIN 1054: 0,80 für BS-P und BS-T, 0,90 für BS-A"))
    with right:
        try:
            if kind == "layer":
                if not _need(pit, base, head, flood):
                    return
                drawing = pit_sheets.uplift_layer(layers, pit, base, head, flood)
                r = uplift.layer(layers, pit, base, head, sit, flood)
                drawing = pit_sheets.uplift_layer(layers, pit, base, head, flood, r)
                title = t("Auftrieb der Baugrubensohle")
                inputs = [(t("Baugrubensohle; Unterkante dichte Schicht"), f"{num(pit)}; {num(base)} m u. GOK"), (t("Druckspiegel"), f"{num(head)} m u. GOK"),
                          (t("Wasser in der Baugrube"), f"{num(flood)} m")]
            else:
                if not _need(a, b, depth, weight, eta):
                    return
                drawing = pit_sheets.uplift_box(layers, col.water, a, b, depth, weight)
                r = uplift.structure(layers, col.water, a, b, depth, weight, sit, rub, eta)
                drawing = pit_sheets.uplift_box(layers, col.water, a, b, depth, weight, r)
                title = t("Auftrieb des Bauwerks")
                inputs = [(t("Grundriss"), f"{num(a)} × {num(b)} m"), (t("Bauwerkssohle"), f"{num(depth)} m u. GOK"),
                          (t("Kleinstes ständiges Gewicht"), f"{num(weight, 0)} kN")]
        except Refusal as e:
            st.error(str(e))
            ui.show(drawing)
            return
        inputs.append((t("Bemessungssituation"), t(SITUATIONS[sit])))

        def extra():
            c = st.columns(2)
            if kind == "layer":
                c[0].metric(t("Zulässiger Druckspiegel"), _depth(r.head_allowed), help=t("höchster Druckspiegel mit μ = 1"))
                c[1].metric(t("Zulässige Aushubtiefe"), f"{num(r.depth_allowed)} m", help=t("tiefster Aushub mit μ = 1"))
            else:
                c[0].metric(t("Zulässiger Wasserstand"), _depth(r.head_allowed), help=t("höchster Wasserstand mit μ = 1"))
                c[1].metric(t("Fehlendes Gewicht"), f"{num(r.figure['lack'], 0)} kN")
        used = kind == "layer" or rub
        _outcome(title, r, drawing, inputs, [u for u, *_ in col.layers] if used else [], source, "uplift", extra)


@st.cache_data(max_entries=60, show_spinner=False)
def _heave(_layers, kfs, stamp: str, args: tuple, lang: str) -> heave.Result:
    return heave.design(_layers, list(kfs), *args)


def heave_page() -> None:
    d, scope = _store("heave"), "heave"
    left, right = st.columns([1, 1.1], gap="medium")
    with left:
        col = _place(d, scope)
        if col is None:
            return
        if col.water is None:
            st.info(t("Ohne Grundwasser gibt es keinen hydraulischen Grundbruch."))
            return
        layers, kfs = soils_of(col), tuple(u.kf for u, *_ in col.layers)
        c = st.columns(3)
        with c[0]:
            pit = ui.field(d, "pit", t("Baugrubensohle"), round(col.water + 1.0, 1), t("m u. GOK"), low=.1, scope=scope)
        with c[1]:
            toe = ui.field(d, "toe", t("Wandfuß"), round(col.water + 3.0, 1), t("m u. GOK"), low=.2, scope=scope)
        with c[2]:
            inside = ui.field(d, f"inside.{pit}", t("Innenwasserstand"), pit, t("m u. GOK"), low=0.0, scope=scope, help=t("höchstens bis zur Baugrubensohle, tiefer bei einer Wasserhaltung in der Grube"))
        c = st.columns(3)
        with c[0]:
            wide = ui.switch(d, "wide", t("sehr breite Baugrube"), False, t("breiter als etwa die sechsfache Einbindung"), scope)
            width = None if wide else ui.field(d, "width", t("Lichte Breite"), 8.0, "m", low=.5, scope=scope)
        with c[1]:
            closed = ui.switch(d, "closed", t("dichte Schicht eingeben"), False, t("Undurchlässige Schicht unter dem Wandfuß. Ohne Angabe gelten nur die kf-Werte der Schichten."), scope)
            base = ui.field(d, "base", t("Oberkante dichte Schicht"), None, t("m u. GOK"), scope=scope) if closed else None
        with c[2]:
            soil = ui.choice(d, "soil", t("Untergrund"), ["bad", "good"], "bad", {"bad": t("ungünstig"), "good": t("günstig")}, scope=scope, help=t(
                "Günstig: Kies, Kiessand, mindestens mitteldichter Sand über 0,2 mm, mindestens steifer Ton. Ungünstig: lockerer Sand, Feinsand, Schluff, weicher bindiger Boden."))
        sit = situation(d, scope)
        st.caption(t("Durchlässigkeit der Schichten: {list}", list="; ".join(f"{u.name} {u.kf:.0e} m/s" if u.kf else f"{u.name} –" for u, *_ in col.layers)))
    with right:
        if not _need(pit, toe, inside, *([] if wide else [width]), *([base] if closed else [])):
            return
        try:
            r = _heave(layers, kfs, repr(layers), (col.water, pit, inside, toe, width, sit, soil == "good", base), i18n.language())
        except Refusal as e:
            st.error(str(e))
            if toe > pit:
                ui.show(pit_sheets.heave(layers, col.water, pit, inside, toe, width, base))
            return
        drawing = pit_sheets.heave(layers, col.water, pit, inside, toe, width, base, r)
        inputs = [(t("Baugrubensohle; Wandfuß; Innenwasserstand"), f"{num(pit)}; {num(toe)}; {num(inside)} m u. GOK"), (t("Lichte Breite"), "∞" if wide else f"{num(width)} m"),
                  (t("Oberkante dichte Schicht"), f"{num(base)} m u. GOK" if base else "–"), (t("Untergrund"), t("günstig") if soil == "good" else t("ungünstig")),
                  ("kf [m/s]", "; ".join(f"{u.name} {u.kf:.0e}" if u.kf else f"{u.name} –" for u, *_ in col.layers)), (t("Bemessungssituation"), t(SITUATIONS[sit]))]

        def extra():
            st.metric(t("Erforderlicher Wandfuß"), f"{num(r.needed)} m u. GOK" if r.needed else t("in der erkundeten Tiefe nicht erreichbar"),
                      help=t("kleinste Tiefe, ab der beide Rechnungen erfüllt sind"))
        _outcome(t("Hydraulischer Grundbruch"), r, drawing, inputs, [u for u, *_ in col.layers], _base_text(col, d), "heave", extra)


def dewatering_page() -> None:
    d, scope = _store("dewatering"), "dewatering"
    left, right = st.columns([1, 1.1], gap="medium")
    with left:
        col = _place(d, scope)
        if col is None:
            return
        if col.water is None:
            st.info(t("Ohne Grundwasser ist keine Wasserhaltung nötig."))
            return
        layers, units = soils_of(col), col.layers
        first = next((i for i, (u, a, b) in enumerate(units) if b > col.water and not u.cohesive), None)
        if first is None:
            st.info(t("Unter dem Grundwasserstand liegt keine durchlässige Schicht."))
            return
        kind = ui.choice(d, "kind", t("Grundwasser"), ["free", "confined"], "free", {"free": t("frei"), "confined": t("gespannt")}, scope=scope, horizontal=True)
        aquifers = {f"{a:.2f}": f"{u.name} {num(a)}–{num(b)} m" for u, a, b in units if b > col.water and not u.cohesive}
        pick = ui.choice(d, "aquifer", t("Grundwasserleiter"), list(aquifers), f"{units[first][1]:.2f}", aquifers, scope=scope)
        u, a, b = next(v for v in units if f"{v[1]:.2f}" == pick)
        c = st.columns(3)
        with c[0]:
            base = ui.field(d, f"base.{pick}", t("Unterkante Grundwasserleiter"), round(b, 2), t("m u. GOK"), scope=scope, help=t("Vorgeschlagen ist die Unterkante der gewählten Schicht."))
        with c[1]:
            # a table value is the low end of the range; the inflow needs the high end
            typ = params.typical(u.group, u.state)
            table = typ is not None and typ.kf is not None and u.kf == typ.kf[1]
            kf = typ.kf[0] if table else u.kf
            exp = ui.field(d, f"kf.{pick}.{kf}", "kf", None if kf is None else kf * 1e4, "10⁻⁴ m/s", step=.1, digits=3, scope=scope, help=t(
                "Vorgeschlagen ist der Wert der Schicht, bei Tabellenwerten das obere Ende der Spanne: Ein höherer kf-Wert ergibt mehr Zufluss."))
        with c[2]:
            target = ui.field(d, "target", t("Absenkziel"), round(col.water + .5, 1), t("m u. GOK"), scope=scope, help=t("in der Regel 0,5 m unter der Baugrubensohle"))
        c = st.columns(4)
        with c[0]:
            length = ui.field(d, "a", t("Länge"), 20.0, "m", low=.5, scope=scope)
        with c[1]:
            width = ui.field(d, "b", t("Breite"), 15.0, "m", low=.5, scope=scope)
        with c[2]:
            n = ui.field(d, "n", t("Brunnen"), 8, low=1, high=80, step=1, digits=0, scope=scope)
        with c[3]:
            dia = ui.field(d, "dia", t("Bohrdurchmesser"), .3, "m", low=.03, high=2.0, step=.05, scope=scope)
        c = st.columns(3)
        with c[0]:
            offset = ui.field(d, "offset", t("Abstand der Brunnen"), 1.0, "m", scope=scope, help=t("vom Rand der Baugrube nach außen"))
        with c[1]:
            funnel = ui.field(d, "funnel", t("Zuschlag Absenktrichter"), 10.0, "%", step=5, digits=0, scope=scope, help=t("für das Wasser, das bis zum stationären Zustand zusätzlich abfließt"))
        with c[2]:
            partial = ui.field(d, "partial", t("Zuschlag unvollkommene Brunnen"), 20.0, "%", step=5, digits=0, scope=scope, help=t("wenn die Brunnen nicht bis zur Unterkante des Grundwasserleiters reichen"))
    with right:
        if not _need(base, exp, target, length, width, n, dia, offset, funnel, partial):
            return
        n = int(n)
        try:
            aq = dewatering.Aquifer(exp * 1e-4, col.water, base, a if kind == "confined" else None)
            if kind == "confined" and a <= col.water:
                raise Refusal(t("Das Grundwasser steht nicht über der Oberkante der Schicht: Es ist nicht gespannt."))
            r = dewatering.design(aq, length, width, target, n, dia / 2, offset, funnel, partial, layers)
        except Refusal as e:
            st.error(str(e))
            ui.show(pit_sheets.dewatering(length, width, target, n, offset))
            return
        drawing = pit_sheets.dewatering(length, width, target, n, offset, r)
        inputs = [(t("Grundwasser"), (t("frei") if kind == "free" else t("gespannt")) + f", {num(col.water)} m u. GOK"), (t("Unterkante Grundwasserleiter"), f"{num(base)} m u. GOK"),
                  ("kf", f"{exp * 1e-4:.1e} m/s"), (t("Grundriss"), f"{num(length)} × {num(width)} m"), (t("Absenkziel"), f"{num(target)} m u. GOK"),
                  (t("Brunnen; Bohrdurchmesser; Abstand"), f"{n}; {num(dia)} m; {num(offset)} m"), (t("Zuschläge"), f"{num(funnel, 0)} % ; {num(partial, 0)} %")]

        def extra():
            c = st.columns(3)
            c[0].metric(t("Zufluss Q"), f"{num(r.q, 1)} l/s", help=t("mit Zuschlägen {q:.1f} l/s", q=r.q_max))
            c[1].metric(t("Spanne kf / 3 bis 3 · kf"), f"{num(r.span[0], 1)} – {num(r.span[1], 1)} l/s")
            c[2].metric(t("Erforderliche Brunnen"), str(r.needed) if r.needed else "> 80", help=t("kleinste Zahl, die das Wasser fassen kann"))
        _outcome(t("Wasserhaltung"), r, drawing, inputs, [u for u, *_ in col.layers], _base_text(col, d), "dewatering", extra)
