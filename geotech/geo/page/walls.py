"""Stützwand and Unterfangung: retaining wall, gabion wall, underpinning."""
from __future__ import annotations

from dataclasses import replace

import pandas as pd
import streamlit as st

from geo.calc import wall
from geo.calc.trace import Refusal, Soil, soils_of
from geo.draw import calc_sheets
from geo.i18n import num, t
from geo.page import ui
from geo.page.calc import SITUATIONS, _base_text, _need, _outcome, _place, _store
from geo.page.survey import _num


def wall_page() -> None:
    d, scope = _store("wall"), "wall"
    left, right = st.columns([1, 1.1], gap="medium")
    with left:
        col = _place(d, scope)
        if col is None:
            return
        c = st.columns(2)
        with c[0]:
            kind = ui.choice(d, "kind", t("Wandart"), ["winkel", "gewicht", "gabione"], "winkel",
                             {"winkel": t("Winkelstützwand"), "gewicht": t("Schwergewichtswand"), "gabione": t("Gabionenwand")}, scope=scope)
        with c[1]:
            sit = ui.choice(d, "sit", t("Bemessungssituation"), list(SITUATIONS), "BS-P", {k: t(v) for k, v in SITUATIONS.items()}, scope=scope)
        toe, slab, stem, courses = 0.0, .35, .3, []
        if kind == "gabione":
            c = st.columns(4)
            with c[0]:
                stepped = ui.choice(d, "stepped", t("Abtreppung"), ["front", "back"], "front", {"front": t("vorn"), "back": t("hinten")}, scope=scope)
            with c[1]:
                course = ui.field(d, "course", t("Korbhöhe"), 1.0, "m", low=.3, scope=scope)
            with c[2]:
                fill = ui.field(d, "unit", t("Wichte der Füllung"), 17.0, "kN/m³", low=10.0, digits=1, scope=scope, help=t("einschließlich Hohlräume, Schüttung aus Naturstein etwa 16 bis 18 kN/m³"))
            with c[3]:
                joint = ui.field(d, "joint", t("Fugenreibung"), 30.0, "°", low=10.0, high=50.0, digits=1, scope=scope, help=t("Reibungswinkel zwischen den Lagen. Annahme, vom Hersteller bestätigen lassen"))
            out = ui.table("courses", lambda: pd.DataFrame({"b": d.get("courses", [1.0, 1.5, 2.0])}, dtype=float), num_rows="dynamic",
                           column_config={"b": st.column_config.NumberColumn(t("Breite der Lagen von oben nach unten [m]"), format="%.2f", min_value=.3, required=True)})
            courses = d["courses"] = [v for v in (_num(r["b"]) for r in out.to_dict("records")) if v is not None]
        c = st.columns(4)
        with c[0]:
            if kind == "gabione":
                h = len(courses) * (course or 0)
                st.text_input(t("Wandhöhe"), f"{num(h)} m", disabled=True, key=f"{ui.gen()}.{scope}.h_gabion.{h}")
            else:
                h = ui.field(d, "h", t("Wandhöhe"), 3.0, "m", low=.3, scope=scope, help=t("von der Gründungssohle bis zur Wandkrone"))
                toe = ui.field(d, "toe", t("Zehe vorn"), .5, "m", scope=scope) if kind == "winkel" else 0.0
        with c[1]:
            b = max(courses, default=1.0) if kind == "gabione" else ui.field(d, "b", t("Sohlbreite"), 2.2, "m", low=.2, scope=scope)
            slab = ui.field(d, "slab", t("Plattendicke"), .35, "m", low=.1, scope=scope) if kind == "winkel" else .35
        with c[2]:
            if kind != "gabione":
                stem = ui.field(d, "stem", t("Wanddicke") if kind == "winkel" else t("Kronenbreite"), .3, "m", low=.1, scope=scope)
            front = ui.field(d, "front", t("Einbindetiefe vorn"), .8, "m", low=.1, scope=scope)
        with c[3]:
            base = ui.field(d, "base", t("Sohle unter GOK der Bohrung"), .8, "m", low=.1, scope=scope,
                            help=t("Legt fest, in welcher Tiefe des Bohrprofils die Wand gründet"))
            beta = ui.field(d, "beta", t("Geländeneigung hinten β"), 0.0, "°", high=40.0, scope=scope, digits=1, step=1)
        st.markdown(f"**{t('Hinterfüllung und Auflast')}**")
        c = st.columns(5)
        vals = []
        for box, (k, name, start, unit) in zip(c, (("bg", "γ", 19.0, "kN/m³"), ("bs", "γ'", 11.0, "kN/m³"), ("bp", "φ'", 32.5, "°"),
                                                   ("bc", "c'", 0.0, "kN/m²"), ("p", "p", 10.0, "kN/m²"))):
            with box:
                vals.append(ui.field(d, k, name, start, unit, scope=scope, digits=1))
        c = st.columns(3)
        with c[0]:
            hw = ui.field(d, "hw", t("Wasser hinten über Sohle"), 0.0, "m", scope=scope, help=t("0 = dauerhaft wirksame Dränage"))
        with c[1]:
            hf = ui.field(d, "hf", t("Wasser vorn über Sohle"), 0.0, "m", scope=scope)
        with c[2]:
            precast = ui.switch(d, "precast", t("Fertigteil"), False, t("Sohlreibungswinkel 2/3 φ' statt φ' beim Gleiten"), scope) if kind != "gabione" else False
        raised = _raised(d, scope, 0.0)
    with right:
        if kind == "gabione" and not _need(course, fill, joint):
            return
        if not _need(h, toe, b, slab, stem, front, base, beta, *vals, hw, hf):
            return
        try:
            w = wall.gabion(courses, course, stepped, fill, joint, beta) if kind == "gabione" else wall.Wall(kind, h, b, toe, stem, slab, beta)
        except Refusal as e:
            st.error(str(e))
            return
        w.raised = raised
        back = [Soil(t("Hinterfüllung"), 0.0, h, vals[0], vals[1], vals[2], vals[3], colour="#e3cfa3")]
        shift = base - front  # ground level in front, below the ground level of the borehole
        layers = [replace(la, top=max(la.top - shift, 0.0), bottom=la.bottom - shift) for la in soils_of(col) if la.bottom - shift > 1e-6]
        layers[0].top = 0.0  # higher ground in front than at the borehole: the first layer goes up to it
        gw = None if col.water is None else col.water - shift
        if gw is not None and gw < front - max(hf, 0) - 1e-6:
            st.warning(t("Der Bemessungswasserstand liegt {x:.2f} m über der Sohle. Wasser vorn und hinten entsprechend eingeben.", x=front - gw))
        try:
            r = wall.design(w, back, layers, front, vals[4], sit, hw, hf, max(gw, front) if gw is not None else None, precast)
        except Refusal as e:
            st.error(str(e))
            return
        under = next((la.name for la in layers if la.bottom > front + 1e-6), "–")
        drawing = calc_sheets.wall_sheet(w, front, vals[4], hw, hf, r, (t("Hinterfüllung"), under))
        shape = [(t("Zehe; Wanddicke; Plattendicke"), f"{num(toe)}; {num(stem)}; {num(slab)} m")] if kind != "gabione" else [
            (t("Breite der Lagen von oben nach unten [m]"), "; ".join(num(v) for v in courses)),
            (t("Korbhöhe; Wichte; Fugenreibung"), f"{num(course)} m; {num(fill, 1)} kN/m³; {num(joint, 1)}°")]
        inputs = [(t("Wandhöhe; Sohlbreite"), f"{num(h)}; {num(b)} m"), *shape,
                  (t("Einbindetiefe vorn; Sohle unter GOK der Bohrung"), f"{num(front)}; {num(base)} m"),
                  (t("Hinterfüllung γ; γ'; φ'; c'"), "; ".join(num(v, 1) for v in vals[:4])), (t("Auflast p; β"), f"{num(vals[4], 1)} kN/m²; {num(beta, 1)}°"),
                  (t("Wasser hinten; vorn über Sohle"), f"{num(hw)}; {num(hf)} m"), (t("Bemessungssituation"), t(SITUATIONS[sit]))]
        _outcome(t(calc_sheets.WALLS[kind]), r, drawing, inputs, [u for u, *_ in col.layers],
                 _base_text(col, d), "wall")


def _raised(d: dict, scope: str, default: float) -> float:
    return ui.choice(d, "raised", t("Erddruckansatz"), [0.0, .5, 1.0], default, {0.0: t("aktiv"), .5: t("erhöht, je zur Hälfte aktiv und Ruhedruck"), 1.0: t("Erdruhedruck")},
                     scope=scope, help=t("Aktiver Erddruck setzt voraus, dass sich die Wand etwas bewegen darf. Neben Bauwerken wird erhöht gerechnet."))


def underpin_page() -> None:
    d, scope = _store("underpin"), "underpin"
    left, right = st.columns([1, 1.1], gap="medium")
    with left:
        col = _place(d, scope)
        if col is None:
            return
        c = st.columns(4)
        with c[0]:
            old = ui.field(d, "old", t("Alte Sohle"), 1.5, t("m u. GOK"), low=.1, scope=scope, help=t("Sohle des vorhandenen Fundaments"))
        with c[1]:
            h = ui.field(d, "h", t("Höhe der Unterfangung"), 1.2, "m", low=.2, scope=scope)
        with c[2]:
            thick = ui.field(d, "thick", t("Dicke"), .8, "m", low=.2, scope=scope, help=t("mindestens so dick wie das vorhandene Fundament breit ist"))
        with c[3]:
            embed = ui.field(d, "embed", t("Einbindung vorn"), .5, "m", low=.05, scope=scope, help=t("neue Sohle unter der Baugrubensohle"))
        st.markdown(f"**{t('Lasten, charakteristisch')}**")
        c = st.columns(4)
        with c[0]:
            v_g = ui.field(d, "vg", "V_G", 60.0, "kN/m", step=10, digits=1, scope=scope)
        with c[1]:
            v_q = ui.field(d, "vq", "V_Q", 15.0, "kN/m", step=10, digits=1, scope=scope)
        with c[2]:
            x = ui.field(d, f"x.{num(thick)}", t("Lage der Last"), (thick or 0) / 2, "m", scope=scope, help=t("Abstand von der Vorderkante der Unterfangung"))
        with c[3]:
            p = ui.field(d, "p", t("Auflast hinten"), 15.0, "kN/m²", step=5, digits=1, scope=scope, help=t(
                "auf Höhe der alten Sohle hinter der Unterfangung: Boden über der Sohle, Kellerboden und Nutzlast"))
        c = st.columns(2)
        with c[0]:
            sit = ui.choice(d, "sit", t("Bemessungssituation"), list(SITUATIONS), "BS-P", {k: t(v) for k, v in SITUATIONS.items()}, scope=scope)
        with c[1]:
            raised = _raised(d, scope, .5)
    with right:
        if not _need(old, h, thick, embed, v_g, v_q, x, p):
            return
        layers = soils_of(col)
        try:
            r, w, rules = wall.underpinning(layers, col.water, old, h, thick, embed, v_g, v_q, x, p, sit, raised)
        except Refusal as e:
            st.error(str(e))
            return
        name = [next(la.name for la in layers if la.bottom > z + 1e-6) for z in (old, old + h)]
        rules += [(None, v) for v in (t("Boden unter der neuen Sohle mindestens mitteldicht oder steif"), t("Abschnitte höchstens 1,25 m breit; gleichzeitig offene Abschnitte mindestens 3 Breiten auseinander"),
                                      t("Ohne Nachweis höchstens bis zur Bodenaushubgrenze neben dem Fundament ausheben"), t("Dicke der Unterfangung mindestens gleich der Dicke des alten Fundaments"))]
        marks = {True: "✓", False: "✗", None: "○"}
        r.notes[:0] = [t("Bedingung nach DIN 4123, vor Ort zu prüfen") + ": " + text if ok is None else f"{t('Bedingung nach DIN 4123')} {marks[ok]} {text}" for ok, text in rules]

        def extra():
            for ok, text in rules:
                if ok is False:
                    st.warning(t("Bedingung der DIN 4123 nicht eingehalten: {text}", text=text))
        inputs = [(t("Alte Sohle; Höhe der Unterfangung"), f"{num(old)}; {num(h)} m"), (t("Dicke; Einbindung vorn"), f"{num(thick)}; {num(embed)} m"),
                  (t("V_G; V_Q; Lage der Last"), f"{num(v_g, 1)}; {num(v_q, 1)} kN/m; {num(x)} m"), (t("Auflast hinten"), f"{num(p, 1)} kN/m²"), (t("Bemessungssituation"), t(SITUATIONS[sit]))]
        _outcome(t("Unterfangung"), r, calc_sheets.wall_sheet(w, embed, p, 0.0, 0.0, r, tuple(name)), inputs, [u for u, *_ in col.layers], _base_text(col, d), "underpin", extra)
