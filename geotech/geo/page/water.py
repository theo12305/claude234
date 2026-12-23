"""Versickerung: infiltration of rain water."""
from __future__ import annotations

import pandas as pd
import streamlit as st

from geo.calc import infiltration
from geo.calc.trace import Refusal
from geo.draw import water_sheets
from geo.i18n import num, t
from geo.page import ui
from geo.page.calc import _base_text, _need, _outcome, _place, _store
from geo.page.survey import _num


def infiltration_page() -> None:
    d, scope = _store("infiltration"), "infiltration"
    left, right = st.columns([1, 1.1], gap="medium")
    with left:
        col = _place(d, scope)
        if col is None:
            return
        kind = ui.choice(d, "kind", t("Anlage"), list(infiltration.KINDS), "trough", {k: t(v) for k, v in infiltration.KINDS.items()}, scope=scope, horizontal=True)
        c = st.columns(3)
        with c[0]:
            au = ui.field(d, "au", t("Angeschlossene Fläche"), 500.0, "m²", step=10, digits=0, scope=scope, help=t("befestigte Fläche mal Abflussbeiwert (A_u oder A_C)"))
        with c[1]:
            bottom = ui.field(d, f"bottom.{kind}", t("Sohle der Anlage"), {"trough": .3, "trench": 1.5, "shaft": 2.5, "area": .1}[kind], t("m u. GOK"), low=0.0, scope=scope)
        with c[2]:
            fz = ui.field(d, "fz", t("Zuschlagsfaktor f_Z"), 1.2, low=1.0, high=2.0, step=.05, scope=scope, help=t("meist 1,1 bis 1,2"))
        # topsoil is stripped or replaced: the soil below it counts
        unit = next((u for u, a, b in col.layers if (bottom or 0) < b and u.group != "OH"), col.layers[-1][0])
        c = st.columns(3)
        with c[0]:
            edition = ui.choice(d, "edition", t("Regelwerk"), ["new", "old"], "new", {"new": "DWA-A 138-1 (2024)", "old": "DWA-A 138 (2005)"}, scope=scope)
        with c[1]:
            kf = ui.field(d, f"kf.{unit.id}.{unit.kf}", "kf", None if unit.kf is None else unit.kf * 1e5, "10⁻⁵ m/s", step=.1, digits=3, scope=scope,
                          help=t("Vorgeschlagen ist der Wert der Schicht „{name}“ an der Sohle der Anlage.", name=unit.name))
        f_place, f_method = 1.0, 1.0
        if edition == "new":
            with c[2]:
                f_place = ui.field(d, "f_place", "f_Ort", .3, low=.3, high=1.0, step=.1, scope=scope, help=t("0,3 bei einem einzelnen Versuch bis 1,0 bei vielen Versuchen in gleichmäßigem Boden"))
            method = ui.choice(d, "method", t("kf bestimmt durch"), list(infiltration.METHODS), "grading", {k: f"{t(n)} (f = {num(v, 1)})" for k, (n, v) in infiltration.METHODS.items()}, scope=scope)
            f_method = infiltration.METHODS[method][1]
        kw: dict = {}
        c = st.columns(3)
        if kind == "trough":
            with c[0]:
                kw["area"] = ui.field(d, "area", t("Mittlere Versickerungsfläche"), 50.0, "m²", low=.5, step=5, digits=1, scope=scope)
            with c[1]:
                kw["z_max"] = ui.field(d, "z_max", t("Zulässige Einstauhöhe"), .3, "m", low=.05, step=.05, scope=scope)
        elif kind == "trench":
            with c[0]:
                kw["b"] = ui.field(d, "b", t("Breite"), 1.0, "m", low=.2, scope=scope)
            with c[1]:
                kw["h"] = ui.field(d, "h", t("Nutzbare Höhe"), 1.0, "m", low=.2, scope=scope)
            with c[2]:
                kw["s"] = ui.field(d, "s", t("Speicherkoeffizient s_R"), .35, low=.05, high=1.0, step=.05, scope=scope, help=t("Kies 0,35, Kunststoffblöcke etwa 0,95"))
            c = st.columns(3)
            with c[0]:
                kw["pipes"] = int(ui.field(d, "pipes", t("Anzahl Rohre"), 0, low=0, high=6, step=1, digits=0, scope=scope) or 0)
            if kw["pipes"]:
                with c[1]:
                    kw["di"] = ui.field(d, "di", t("Rohr innen"), .3, "m", low=.05, step=.05, digits=3, scope=scope)
                with c[2]:
                    kw["da"] = ui.field(d, "da", t("Rohr außen"), .32, "m", low=.05, step=.05, digits=3, scope=scope)
        elif kind == "shaft":
            with c[0]:
                kw["di"] = ui.field(d, "sdi", t("Innendurchmesser"), 1.5, "m", low=.8, step=.1, scope=scope)
            with c[1]:
                kw["da"] = ui.field(d, "sda", t("Außendurchmesser"), 1.76, "m", low=.8, step=.1, scope=scope)
            with c[2]:
                kw["depth"] = ui.field(d, "sdepth", t("Verfügbare Einstauhöhe"), 2.0, "m", low=.1, scope=scope)
        else:
            with c[0]:
                kw["area"] = ui.field(d, "aarea", t("Vorhandene Fläche"), 500.0, "m²", low=1.0, step=10, digits=0, scope=scope)
        t_max = 24.0
        if kind in ("trough", "trench"):
            with (c[2] if kind == "trough" else st.columns(3)[0]):
                t_max = ui.field(d, "t_max", t("Zulässige Entleerungszeit"), 24.0, "h", low=1.0, step=6, digits=0, scope=scope, help=t("24 h nach DWA-A 138 (2005) für n = 1/a. Vorgaben der Behörde beachten."))

        def base():
            rows = d.get("rain") or [[v, None] for v in infiltration.DURATIONS]
            return pd.DataFrame(rows, columns=["d", "r"], dtype=float)
        st.markdown(f"**{t('Regenspenden')}**", help=t("Aus KOSTRA-DWD für den Ort und die geforderte Wiederkehrzeit, in Liter je Sekunde und Hektar"))
        out = ui.table("rain", base, num_rows="dynamic", height=300, column_config={"d": st.column_config.NumberColumn(t("Dauer D [min]"), format="%.0f"),
                                                                                       "r": st.column_config.NumberColumn("r_D(n) [l/(s·ha)]", format="%.1f")})
        d["rain"] = [[_num(r["d"]), _num(r["r"])] for r in out.to_dict("records") if _num(r["d"]) is not None]
    with right:
        gw = col.water
        dims = {k: v for k, v in kw.items() if v is not None}
        if not _need(au, bottom, fz, kf, f_place, t_max, *kw.values()):
            return
        try:
            r = infiltration.design(kind, d["rain"], au, kf * 1e-5, infiltration.rate(kf * 1e-5, edition == "old", f_place, f_method), fz, ground_water=gw, bottom=bottom,
                                    t_max=t_max, **kw)
        except Refusal as e:
            st.info(str(e))
            ui.show(water_sheets.infiltration(kind, dims, bottom, gw))
            return
        drawing = water_sheets.infiltration(kind, dims, bottom, gw, r.figure)
        inputs = [(t("Regelwerk"), "DWA-A 138-1 (2024)" if edition == "new" else "DWA-A 138 (2005)"), (t("Angeschlossene Fläche"), f"{num(au, 0)} m²"), ("kf", f"{kf * 1e-5:.2e} m/s")]
        if edition == "new":
            inputs.append(("f_Ort; f_Methode", f"{num(f_place)}; {num(f_method)}"))
        inputs += [(t("Zuschlagsfaktor f_Z"), num(fz)), (t("Sohle der Anlage"), f"{num(bottom)} m u. GOK")]
        inputs.append((t("Regenspenden"), "; ".join(f"{num(v.duration, 0)} min: {num(v.rain, 1)}" for v in r.rows)))

        def extra():
            for i in range(0, len(r.values), 3):
                for box, (name, value) in zip(st.columns(3), r.values[i:i + 3]):
                    box.metric(name, value)
        _outcome(t("Versickerung: {kind}", kind=t(infiltration.KINDS[kind])), r, drawing, inputs, [unit], _base_text(col, d), "infiltration", extra)
