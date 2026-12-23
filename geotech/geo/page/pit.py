"""Baugrube: calculations for excavations (uplift)."""
from __future__ import annotations

import streamlit as st

from geo.calc import uplift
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
