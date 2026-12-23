"""Gründung: laterally loaded pile and strip footing as a beam on elastic ground."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from geo.calc import beam
from geo.calc.trace import Refusal, soils_of
from geo.draw import bending_sheets
from geo.i18n import num, t
from geo.page import ui
from geo.page.calc import SITUATIONS, _base_text, _need, _outcome, _place, _store
from geo.page.pit import situation
from geo.page.survey import _num


def _spread(d: dict, scope: str) -> float | None:
    return ui.field(d, "spread", t("Streuung der Bettung"), 2.0, low=1.0, high=5.0, step=.5, digits=1, scope=scope,
                    help=t("Gerechnet wird mit k_s geteilt durch und mal diesen Wert"))


def _metrics(values) -> None:
    c = st.columns(len(values))
    for box, (name, value) in zip(c, values):
        box.metric(name, value)


def lateral_page() -> None:
    d, scope = _store("lateral"), "lateral"
    left, right = st.columns([1, 1.1], gap="medium")
    with left:
        col = _place(d, scope)
        if col is None:
            return
        c = st.columns(4)
        with c[0]:
            dia = ui.field(d, "dia", t("Durchmesser D"), .9, "m", low=.1, high=3.0, step=.05, scope=scope)
        with c[1]:
            length = ui.field(d, "len", t("Pfahllänge"), 10.0, "m", low=1.0, step=.5, scope=scope)
        with c[2]:
            head = ui.field(d, "head", t("Pfahlkopf unter GOK"), .5, "m", scope=scope)
        with c[3]:
            e = ui.field(d, "e", t("E-Modul"), 30000.0, "MN/m²", low=100, step=1000, digits=0, scope=scope, help=t("Beton C25/30 etwa 31000 MN/m², gerissen weniger"))
        c = st.columns(4)
        vals = []
        for box, (k, name, start, unit) in zip(c, (("hg", "H_G", 80.0, "kN"), ("hq", "H_Q", 40.0, "kN"), ("mg", "M_G", 0.0, "kNm"), ("mq", "M_Q", 0.0, "kNm"))):
            with box:
                vals.append(ui.field(d, k, name, start, unit, low=None, step=10, digits=1, scope=scope,
                                     help=t("am Pfahlkopf, charakteristisch. Ein positives Moment wirkt wie eine Horizontalkraft mit größerem Hebelarm.") if k == "mg" else None))
        c = st.columns(2)
        with c[0]:
            fixed = ui.choice(d, "fixed", t("Pfahlkopf"), ["free", "fixed"], "free", {"free": t("frei drehbar"), "fixed": t("eingespannt (Verdrehung 0)")}, scope=scope) == "fixed"
        with c[1]:
            sit = situation(d, scope, "BS-P")
        c = st.columns(3)
        with c[0]:
            kind = ui.choice(d, "ks", t("Bettungsmodul"), ["es", "linear"], "es", {"es": "k_s = Es / D", "linear": "k_s = n_h · z / D"}, scope=scope,
                             help=t("Es / D: je Schicht konstant, D höchstens 1 m (DIN 1054). n_h · z / D: mit der Tiefe zunehmend, üblich für Sand und weichen Ton."))
        with c[1]:
            nh = ui.field(d, "nh", "n_h", 5.0, "MN/m³", low=.1, step=1, digits=1, scope=scope) if kind == "linear" else None
        with c[2]:
            spread = _spread(d, scope)
        limit = ui.field(d, "wmax", t("Zulässige Kopfverschiebung"), 20.0, "mm", low=.1, step=1, digits=1, scope=scope, help=t("Vorgabe des Bauwerks, kein Wert aus der Norm"))
    with right:
        if not _need(dia, length, head, e, *vals, spread, limit) or kind == "linear" and nh is None:
            return
        layers = soils_of(col)
        h, m = vals[0] + vals[1], vals[2] + vals[3]
        try:
            r = beam.lateral(layers, col.water, head, length, dia, e, *vals, sit, fixed, nh, spread, limit)
        except Refusal as err:
            st.error(str(err))
            ui.show(bending_sheets.lateral_sheet(layers, col.water, head, length, dia, h, m))
            return
        inputs = [(t("Durchmesser; Länge; Kopf unter GOK"), f"{num(dia)}; {num(length)}; {num(head)} m"), (t("E-Modul"), f"{num(e, 0)} MN/m²"),
                  ("H_G; H_Q; M_G; M_Q", f"{num(vals[0], 1)}; {num(vals[1], 1)} kN; {num(vals[2], 1)}; {num(vals[3], 1)} kNm"),
                  (t("Pfahlkopf"), t("eingespannt (Verdrehung 0)") if fixed else t("frei drehbar")), (t("Bettungsmodul"), "k_s = Es / D" if nh is None else f"n_h = {num(nh, 1)} MN/m³"),
                  (t("Streuung der Bettung"), num(spread, 1)), (t("Bemessungssituation"), t(SITUATIONS[sit]))]
        _outcome(t("Pfahl quer belastet"), r, bending_sheets.lateral_sheet(layers, col.water, head, length, dia, h, m, r), inputs, [u for u, *_ in col.layers], _base_text(col, d),
                 "lateral", lambda: _metrics(r.values))


def beam_page() -> None:
    d, scope = _store("beam"), "beam"
    left, right = st.columns([1, 1.1], gap="medium")
    with left:
        col = _place(d, scope)
        if col is None:
            return
        c = st.columns(4)
        with c[0]:
            length = ui.field(d, "len", t("Balkenlänge L"), 10.0, "m", low=.5, step=.5, scope=scope)
        with c[1]:
            width = ui.field(d, "b", t("Breite b"), 1.0, "m", low=.1, scope=scope)
        with c[2]:
            height = ui.field(d, "h", t("Höhe h"), .6, "m", low=.05, scope=scope)
        with c[3]:
            e = ui.field(d, "e", t("E-Modul"), 30000.0, "MN/m²", low=100, step=1000, digits=0, scope=scope)
        st.markdown(f"**{t('Lasten, charakteristisch')}**", help=t("x ab dem linken Ende. Ein positives Moment dreht im Uhrzeigersinn."))

        def base():
            return pd.DataFrame(d.get("loads", [[1.0, 300.0, 0.0], [5.0, 500.0, 0.0], [9.0, 300.0, 0.0]]), columns=["x", "v", "m"], dtype=float)
        num_col = st.column_config.NumberColumn
        out = ui.table("beamloads", base, num_rows="dynamic", column_config={"x": num_col("x [m]", format="%.2f", required=True), "v": num_col("V [kN]", format="%.1f", required=True),
                                                                              "m": num_col("M [kNm]", format="%.1f", default=0.0)})
        rows = [(_num(r["x"]), _num(r["v"]), _num(r["m"]) or 0.0) for r in out.to_dict("records")]
        loads = [v for v in rows if None not in v]
        d["loads"] = [list(v) for v in loads]
        c = st.columns(3)
        with c[0]:
            q = ui.field(d, f"q.{num(width)}.{num(height)}", t("Streckenlast q"), round(25 * (width or 0) * (height or 0), 1), "kN/m", step=5, digits=1, scope=scope, help=t("Vorgeschlagen ist das Eigengewicht mit 25 kN/m³"))
        with c[1]:
            own = ui.choice(d, "mode", t("Bettungsmodul"), ["auto", "own"], "auto", {"auto": t("aus der Setzung"), "own": t("vorgeben")}, scope=scope,
                            help=t("Aus der Setzung: mittlere Sohlspannung geteilt durch die Setzung am kennzeichnenden Punkt nach Steinbrenner")) == "own"
        with c[2]:
            spread = _spread(d, scope)
        c = st.columns(3)
        with c[0]:
            depth = ui.field(d, "d", t("Einbindetiefe d"), 1.0, "m", low=0.0, scope=scope, help=t("Tiefe der Gründungssohle unter Gelände")) if not own else 1.0
            given = ui.field(d, "ks", "k_s", 20.0, "MN/m³", low=.1, step=5, digits=1, scope=scope) if own else 1.0
    with right:
        if not _need(length, width, height, e, q, spread, depth, given):
            return
        layers = soils_of(col)
        try:
            ks, note = given, ""
            if not own:
                sigma = (sum(v[1] for v in loads) + q * length) / (length * width)
                if sigma <= 0:
                    raise Refusal(t("Die Summe der Lasten muss nach unten wirken."))
                ks, s = beam.modulus(layers, col.water, max(length, width), min(length, width), depth, sigma)
                note = t("k_s = σ_m / s = {a:.0f} kN/m² / {s:.2f} cm = {k:.1f} MN/m³", a=sigma, s=s, k=ks)
            r = beam.beam(length, width, height, e, ks, loads, q, spread)
        except Refusal as err:
            st.error(str(err))
            ui.show(bending_sheets.beam_sheet(length, width, height, loads, q))
            return
        if note:
            r.notes.insert(0, note)
        inputs = [(t("Länge; Breite; Höhe"), f"{num(length)}; {num(width)}; {num(height)} m"), (t("E-Modul"), f"{num(e, 0)} MN/m²"),
                  (t("Lasten (x [m]; V [kN]; M [kNm])"), "  ".join(f"({num(a)}; {num(v, 1)}; {num(m, 1)})" for a, v, m in loads)), (t("Streckenlast q"), f"{num(q, 1)} kN/m"),
                  ("k_s", f"{num(ks, 1)} MN/m³"), (t("Streuung der Bettung"), num(spread, 1))]
        _outcome(t("Balken auf Boden"), r, bending_sheets.beam_sheet(length, width, height, loads, q, r), inputs, [] if own else [u for u, *_ in col.layers], _base_text(col, d), "beam",
                 lambda: _metrics(r.values[2:4]))
