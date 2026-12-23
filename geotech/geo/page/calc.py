"""Berechnung: the calculation module. The ground comes from a borehole or a point of the ground model."""
from __future__ import annotations

import json
from dataclasses import asdict, replace

import pandas as pd
import streamlit as st

from geo import ground, i18n, report
from geo.calc import footing, pile, slipline, slope
from geo.calc.trace import FACTORS, NORMS, Refusal, Soil, control, soils_of
from geo.draw import calc_sheets, scene
from geo.i18n import num, t
from geo.page import ui
from geo.page.survey import _num

SITUATIONS = {"BS-P": "BS-P ständig", "BS-T": "BS-T vorübergehend", "BS-A": "BS-A außergewöhnlich"}


def _store(name: str) -> dict:
    return ui.project().calc.setdefault(name, {})


def _place(d: dict, scope: str) -> ground.Column | None:
    """Where the ground is taken from."""
    p = ui.project()
    holes = {h.id: h.name for h in p.borings}
    if not holes or not p.units:
        st.info(t("Es fehlen Bohrungen oder Baugrundschichten: zuerst unter „Baugrund“ eingeben und unter „Schichten & Kennwerte“ "
                  "vorschlagen lassen."))
        return None
    c = st.columns(3)
    with c[0]:
        where = ui.choice(d, "place", t("Baugrund aus"), [*holes, "xy"], next(iter(holes)),
                          {**holes, "xy": t("Punkt im 3D-Modell")}, scope=scope)
    try:
        if where == "xy":
            g = ground.build(p)
            mid = g.xy.mean(axis=0)
            with c[1]:
                x = ui.field(d, "px", t("Rechtswert"), round(float(mid[0]), 2), "m", low=None, scope=scope)
            with c[2]:
                y = ui.field(d, "py", t("Hochwert"), round(float(mid[1]), 2), "m", low=None, scope=scope)
            if x is None or y is None:
                return None
            col = ground.column_at(g, x, y)
            unknown = col.water is None
        else:
            h = p.hole(where)
            col = ground.column_of_hole(p, h)
            unknown = col.water is None and h.water_status != "kein"
    except ground.GroundError as e:
        st.error(str(e))
        return None
    for n in col.notes:
        st.caption(n)
    # the key holds the measured level: a new measurement replaces a level entered for the old one
    k = f"gw.{where}.{num(col.water)}" + (f".{d.get('px')}.{d.get('py')}" if where == "xy" else "")
    c = st.columns([1, 2], vertical_alignment="bottom")
    with c[1]:
        none = ui.switch(d, f"dry.{k}", t("kein Grundwasser im Einflussbereich"), col.water is None and not unknown, scope=scope)
    with c[0]:
        if none:
            level = None
            st.text_input(t("Bemessungswasserstand"), "–", disabled=True, key=f"{ui.gen()}.{scope}.nogw")
        else:
            level = ui.field(d, k, t("Bemessungswasserstand"), None if col.water is None else round(col.water, 2), t("m u. GOK"),
                             low=None, scope=scope, help=t(
                "Vorgeschlagen ist der gemessene Stand. Für die Bemessung gilt in der Regel ein höherer Wasserstand."))
            if level is None:
                st.error(t("Grundwasserstand eingeben oder „kein Grundwasser“ bestätigen."))
                return None
    col.water = max(level, 0.0) if level is not None else None
    with st.expander(t("Kennwerte der Schichten an dieser Stelle")):
        st.dataframe(pd.DataFrame([{t("Schicht"): u.name, t("von [m]"): num(a), t("bis [m]"): num(b), "γ / γ'":
                                    f"{num(u.gamma, 1)} / {num(u.gamma_sub, 1)}", "φ'": num(u.phi, 1), "c'": num(u.c, 1),
                                    "cu": num(u.cu, 0), "Es": num(u.es, 1), "qc": num(u.qc, 1), t("Quelle"): u.source or "–",
                                    t("bestätigt"): u.confirmed} for u, a, b in col.layers]), hide_index=True)
        st.caption(t("Ändern unter Baugrund › Schichten & Kennwerte."))
    return col


def _loads(d: dict, scope: str, horizontal: bool = True, per: str = "") -> tuple[footing.Loads, footing.Loads]:
    st.markdown(f"**{t('Lasten, charakteristisch')}**", help=t(
        "Oberkante Fundament, Mitte. G = ständig, Q = veränderlich. Hx und Mx wirken in Richtung der Seite b, Hy und My in Richtung "
        "der Seite a. Ein positives Mx wirkt im gleichen Drehsinn wie Hx."))
    out = []
    names = [("v", "V", "kN"), ("hx", "Hx", "kN"), ("mx", "Mx", "kNm")]
    if not per:
        names += [("hy", "Hy", "kN"), ("my", "My", "kNm")]
    for part, label in (("g", "G"), ("q", "Q")):
        cols = st.columns(len(names))
        vals = {}
        for col, (key, name, unit) in zip(cols, names):
            with col:
                start = {"gv": 500.0, "qv": 200.0}.get(part + key, 0.0)
                vals[key] = ui.field(d, part + key, f"{name},{label}", start, unit + per, low=0.0 if key == "v" else None, step=10,
                                     digits=1, scope=scope) or 0.0
        out.append(footing.Loads(**vals))
    return out[0], out[1]


def _need(*values) -> bool:
    if any(v is None for v in values):
        st.info(t("Alle Felder ausfüllen."))
        return False
    return True


def _outcome(title: str, result, drawing, inputs: list[tuple[str, str]], units, source: str, name: str, extra=None,
             table_values: bool | None = None) -> None:
    """Answer, checks, drawing, steps, notes and the PDF."""
    open_values = any(not u.confirmed for u in units) if table_values is None else table_values
    if result.checks:
        worst = max(result.checks, key=lambda c: c.mu)
        ok = worst.mu <= 1
        ui.answer(ok, t("Alle Nachweise erfüllt") if ok else t("Nachweis nicht erfüllt"),
                  f"μ {'= ' + num(worst.mu) if worst.mu < 90 else '> 1'} · {worst.name}", warn=open_values)
    else:  # a calculation without a limit state: its main result
        ui.answer(True, result.lead, result.answer, warn=open_values)
    if open_values:
        st.warning(t("Gerechnet mit unbestätigten Kennwerten (Tabellenwerte). Vor der Verwendung unter „Schichten & Kennwerte“ prüfen und "
                     "bestätigen."))
    if extra:
        extra()
    if result.checks:
        ui.checks(result.checks)
    ui.show(drawing)
    p, lang = ui.project(), i18n.language()
    pages = report.calculation(p, title, inputs, result, drawing, source, open_values, control(name))
    with st.container(horizontal=True):
        st.download_button(t("Berechnung als PDF"), lambda: scene.pdf(pages, title), f"{ui.filename(title)}.pdf", "application/pdf",
                           key=f"{ui.gen()}.{name}.pdf", type="primary", icon=":material/picture_as_pdf:", on_click="ignore")
    st.session_state.setdefault("reports", {})[name] = (st.session_state.gen, lang, pages)
    for n in result.notes:
        st.caption("• " + n)
    st.caption(":material/fact_check: " + control(name))
    with st.expander(t("Rechengang mit allen Zwischenwerten"), expanded=False):
        ui.steps(result.trace)


def _base_text(col: ground.Column, d: dict) -> str:
    p = ui.project()
    at = p.hole(d["place"]).name if d["place"] != "xy" else f"x = {num(d.get('px'))}, y = {num(d.get('py'))}"
    water = t("kein Grundwasser") if col.water is None else f"GW {num(col.water)} m u. GOK"
    return f"{t('Baugrund aus')} {at}, {water}"


# ---------------------------------------------------------------- shallow foundation

def footing_page() -> None:
    d, scope = _store("footing"), "footing"
    left, right = st.columns([1, 1.1], gap="medium")
    with left:
        col = _place(d, scope)
        if col is None:
            return
        c = st.columns(2)
        with c[0]:
            kind = ui.choice(d, "kind", t("Fundament"), ["pad", "strip"], "pad", {"pad": t("Einzelfundament"), "strip": t("Streifenfundament")},
                             scope=scope, horizontal=True)
        with c[1]:
            sit = ui.choice(d, "sit", t("Bemessungssituation"), list(SITUATIONS), "BS-P", {k: t(v) for k, v in SITUATIONS.items()}, scope=scope)
        c = st.columns(4)
        with c[0]:
            b = ui.field(d, "b", t("Seite b (in x)"), 2.0, "m", low=.1, scope=scope)
        with c[1]:
            a = ui.field(d, "a", t("Seite a (in y)"), 2.0, "m", low=.1, scope=scope) if kind == "pad" else None
        with c[2]:
            depth = ui.field(d, "d", t("Einbindetiefe d"), 1.0, "m", low=.1, scope=scope, help=t("Tiefe der Gründungssohle unter Gelände"))
        with c[3]:
            height = ui.field(d, "h", t("Fundamenthöhe"), .6, "m", low=.05, scope=scope)
        g, q = _loads(d, scope, per="" if kind == "pad" else "/m")
        c = st.columns(3)
        with c[0]:
            quasi = ui.field(d, "quasi", t("Anteil Q für die Setzung"), 1.0, low=0.0, high=1.0, scope=scope,
                             help=t("1 = volle veränderliche Last. Für bindige Schichten genügt oft der quasi-ständige Anteil."))
        with c[1]:
            precast = ui.switch(d, "precast", t("Fertigteil"), False, t("Sohlreibungswinkel 2/3 φ' statt φ' beim Gleiten"), scope)
        with c[2]:
            dep = ui.switch(d, "dep", t("Es spannungsabhängig"), False,
                            t("Es = ve · 100 · (σ/100)^we nach EAU für Schichten mit Tabellenwerten, sonst fester Es"), scope)
    with right:
        if not _need(b, depth, height, quasi) or kind == "pad" and a is None:
            return
        layers = soils_of(col)
        try:
            r = footing.design(layers, col.water, a, b, depth, height, g, q, sit, precast, quasi, dep)
        except Refusal as e:
            st.error(str(e))
            ui.show(calc_sheets.footing_sheet(layers, col.water, a, b, depth, height, g, q))
            return
        drawing = calc_sheets.footing_sheet(layers, col.water, a, b, depth, height, g, q, r)
        title = t("Einzelfundament") if kind == "pad" else t("Streifenfundament")
        inputs = [(t("Seiten b × a"), f"{num(b)} × {num(a) if a else '∞'} m"), (t("Einbindetiefe d"), f"{num(depth)} m"),
                  (t("Fundamenthöhe"), f"{num(height)} m"), (t("Bemessungssituation"), t(SITUATIONS[sit]))]
        for name, lo in (("G", g), ("Q", q)):
            inputs.append((f"V; Hx; Hy; Mx; My ({name})", "; ".join(num(v, 1) for v in (lo.v, lo.hx, lo.hy, lo.mx, lo.my))))

        def extra():
            if r.settlement:
                st.metric(t("Setzung am kennzeichnenden Punkt"), f"{num(r.settlement.s, 1)} cm" + ("" if r.settlement.complete else " +"),
                          help=t("bis zur Grenztiefe {z:.2f} m unter Gelände", z=r.settlement.limit))
        _outcome(title, r, drawing, inputs, [u for u, *_ in col.layers], _base_text(col, d), "footing", extra)


# ---------------------------------------------------------------- slope

def _simple_slope(d: dict, scope: str, col: ground.Column) -> slope.Model | None:
    kind = ui.choice(d, "kind", t("Böschung"), ["cut", "fill"], "cut", {"cut": t("Einschnitt"), "fill": t("Damm")}, scope=scope, horizontal=True,
                     help=t("Einschnitt: Das Gelände der Bohrung ist die Böschungsschulter. Damm: Es ist der Böschungsfuß."))
    c = st.columns(3)
    with c[0]:
        h = ui.field(d, "h", t("Böschungshöhe"), 4.0, "m", low=.5, scope=scope)
    with c[1]:
        n = ui.field(d, "n", t("Neigung 1 : n"), 1.5, low=.1, scope=scope, help=t("n = waagerechte Länge je Meter Höhe"))
    with c[2]:
        depth = ui.field(d, "depth", t("Mindestdicke der Gleitfläche"), .5, "m", low=.1, scope=scope)
    fill = None
    if kind == "fill":
        st.markdown(f"**{t('Dammschüttung')}**")
        c = st.columns(4)
        vals = {}
        for box, (k, name, start, unit) in zip(c, (("fg", "γ", 20.0, "kN/m³"), ("fs", "γ'", 11.0, "kN/m³"), ("fp", "φ'", 32.5, "°"),
                                                   ("fc", "c'", 0.0, "kN/m²"))):
            with box:
                vals[k] = ui.field(d, k, name, start, unit, scope=scope, digits=1)
        if not _need(*vals.values()):
            return None
        fill = Soil(t("Dammschüttung"), 0, h or 1, vals["fg"], vals["fs"], vals["fp"], vals["fc"], colour="#d9c29a")
    c = st.columns(3)
    with c[0]:
        p = ui.field(d, "p", t("Auflast auf der Schulter"), 10.0, "kN/m²", scope=scope, digits=1)
    with c[1]:
        x0 = ui.field(d, "x0", t("Abstand von der Schulterkante"), 1.0, "m", scope=scope)
    with c[2]:
        wide = ui.field(d, "bw", t("Breite der Auflast"), 5.0, "m", low=.1, scope=scope)
    if not _need(h, n, depth, p, x0, wide):
        return None
    d["min_depth"] = depth
    foot, crest = (-h, 0.0) if kind == "cut" else (0.0, h)
    run = h * n
    lo, hi = -max(3 * h, 8.0), run + max(4 * h, x0 + wide + 2 * h, 12.0)
    layers = [(la, [(lo, -la.bottom), (hi, -la.bottom)]) for la in soils_of(col)]
    if kind == "cut" and col.layers[-1][2] <= h + .1:
        raise Refusal(t("Die Erkundung reicht nicht unter den Böschungsfuß."))
    if fill:
        layers.insert(0, (fill, [(lo, 0.0), (hi, 0.0)]))
    water = None
    if col.water is not None:
        zw = -col.water
        water = [(lo, min(zw, foot)), (0.0, min(zw, foot)), (run + 1.5 * h, zw), (hi, zw)] if zw > foot else [(lo, zw), (hi, zw)]
    loads = [slope.Surcharge(run + x0, run + x0 + wide, p)] if p else []
    lake = _lake(d, scope, "lakez", t("Wasserstand über dem Böschungsfuß"), "m", round(h / 2, 2))
    if lake is False:
        return None
    return slope.Model([(lo, foot), (0.0, foot), (run, crest), (hi, crest)], layers, water, loads, lake=None if lake is None else foot + lake)


def _lake(d: dict, scope: str, name: str, label: str, unit: str, start: float) -> float | None | bool:
    """Level of open water in front of the slope; None without water, False while the field is empty."""
    if not ui.switch(d, "lake", t("Freies Wasser vor der Böschung"), False, scope=scope, help=t(
            "See, Fluss oder geflutete Grube vor dem Böschungsfuß. Ohne diese Angabe endet das Grundwasser an der Geländeoberfläche.")):
        return None
    level = ui.field(d, name, label, start, unit, scope=scope, help=t(
        "Das Grundwasser wird mindestens so hoch angesetzt wie das freie Wasser. Für den ungünstigsten Fall den niedrigsten Wasserstand eingeben."))
    return False if level is None else level


def _section_slope(d: dict, scope: str) -> tuple[slope.Model, list] | None:
    p = ui.project()
    names = {s.id: s.name for s in p.sections if len(s.holes) > 1}
    if not names:
        st.info(t("Zuerst unter Baugrund › Schnitte einen Schnitt anlegen."))
        return None
    c = st.columns(2)
    with c[0]:
        sid = ui.choice(d, "section", t("Schnitt"), list(names), next(iter(names)), names, scope=scope)
    with c[1]:
        depth = ui.field(d, "depth", t("Mindestdicke der Gleitfläche"), .5, "m", low=.1, scope=scope)
    sec = next(s for s in p.sections if s.id == sid)
    g = ground.build(p)
    line = ground.cut(p, g, [p.hole(i) for i in sec.holes])
    st.caption(t("Geländelinie des Schnitts: Punkte ändern oder einfügen, um eine geplante Böschung zu rechnen. Boden über dem Gelände der "
                 "Bohrungen ist nicht vorgesehen."))

    def base():
        pts = d.get(f"line.{sid}") or [[round(a, 2), round(b, 2)] for a, b in zip(line.dist, line.ground)]
        return pd.DataFrame(pts, columns=["x", "z"], dtype=float)
    out = ui.table(f"slopeline.{sid}", base, num_rows="dynamic", column_config={
        "x": st.column_config.NumberColumn(t("Station [m]"), format="%.2f", required=True),
        "z": st.column_config.NumberColumn(t("Höhe [m NHN]"), format="%.2f", required=True)})
    pts = sorted((_num(r["x"]), _num(r["z"])) for r in out.to_dict("records") if _num(r["x"]) is not None and _num(r["z"]) is not None)
    d[f"line.{sid}"] = [list(v) for v in pts]
    if len(pts) < 2:
        return None
    if pts[0][0] < -.01 or pts[-1][0] > line.length + .01:
        raise Refusal(t("Die Geländelinie muss innerhalb des Schnitts liegen (0 bis {l:.2f} m).", l=line.length))
    import numpy as np
    if any(z > float(np.interp(x, line.dist, line.ground)) + .02 for x, z in pts):
        raise Refusal(t("Die Geländelinie liegt über dem erkundeten Gelände. Für eine Schüttung das Modul mit „Damm“ verwenden."))
    c = st.columns(3)
    with c[0]:
        q = ui.field(d, "sp", t("Auflast"), 0.0, "kN/m²", scope=scope, digits=1)
    with c[1]:
        a = ui.field(d, "sa", t("von Station"), 0.0, "m", scope=scope)
    with c[2]:
        b = ui.field(d, "sb", t("bis Station"), round(line.length, 1), "m", scope=scope)
    if not _need(q, a, b, depth):
        return None
    d["min_depth"] = depth
    layers = [(replace_soil(u), list(zip(line.dist, bases))) for u, bases in zip(g.units, line.bases)]
    water = None
    if line.water:
        water = [(0.0, line.water[0][1]), *line.water, (line.length, line.water[-1][1])]
        water = list(dict(water).items())
        if len(water) < 2:
            water = [(0.0, line.water[0][1]), (line.length, line.water[-1][1])]
    elif not ui.switch(d, f"dry.{sid}", t("kein Grundwasser im Einflussbereich"), False, scope=scope):
        st.error(t("Im Schnitt fehlen Wasserstände. Grundwasser eingeben oder „kein Grundwasser“ bestätigen."))
        return None
    ends = sorted((pts[0][1], pts[-1][1]))
    lake = _lake(d, scope, f"lakez.{sid}", t("Höhe des freien Wassers"), "m NHN", round(sum(ends) / 2, 2))
    if lake is False:
        return None
    return slope.Model(pts, layers, water, [slope.Surcharge(a, b, q)] if q and b > a else [], lake=lake), g.units


def replace_soil(u) -> Soil:
    return Soil(u.name, 0, 0, u.gamma, u.gamma_sub, u.phi, u.c, u.cu, u.es, u.ve, u.we, u.qc, u.cohesive, u.colour)


@st.cache_data(max_entries=40, show_spinner=False)
def _slope_run(_model: slope.Model, stamp: str, sit: str, undrained: bool, depth: float, lang: str, method: str = "circle", layer: int | None = None, given=None):
    if method != "circle":
        return slipline.design(_model, sit, undrained, layer, given)
    return slope.design(_model, sit, undrained, depth)


def _slope_method(d: dict, scope: str, m: slope.Model):
    """Shape of the slip surface: method, index of the weak layer, given line."""
    method = ui.choice(d, "method", t("Gleitfläche"), ["circle", "block", "line"], "circle",
                       {"circle": t("Kreis (Bishop)"), "block": t("Blockgleiten (Janbu)"), "line": t("vorgegeben (Janbu)")}, scope=scope, horizontal=True,
                       help=t("Blockgleiten: Rutschung auf einer schwachen Schicht oder Schichtgrenze, sucht die ungünstigste Lage. Vorgegeben: bekannte Gleitfläche, zum Beispiel aus "
                              "Inklinometern."))
    if method == "block":
        names = [la.name for la, _ in m.layers]
        i = ui.choice(d, "weak", t("Gleiten auf der Unterkante von"), list(range(len(names))), next((i for i, (la, _) in enumerate(m.layers) if la.cohesive), 0), names.__getitem__, scope=scope)
        return method, i, None
    if method == "line":
        x0, x1 = m.surface[0][0], m.surface[-1][0]

        def base():
            zs = dict(x=[x0 + (x1 - x0) * v for v in (.25, .4, .6, .75)])
            top = [slope.height(m, x) for x in zs["x"]]
            return pd.DataFrame(d.get("own_line") or [[round(x, 2), round(z - dz, 2)] for x, z, dz in zip(zs["x"], top, (0, 2, 2, 0))], columns=["x", "z"], dtype=float)
        out = ui.table(f"slipline.{d['mode']}", base, num_rows="dynamic", column_config={
            "x": st.column_config.NumberColumn("x [m]", format="%.2f", required=True), "z": st.column_config.NumberColumn("z [m]", format="%.2f", required=True)})
        pts = sorted((_num(r["x"]), _num(r["z"])) for r in out.to_dict("records") if _num(r["x"]) is not None and _num(r["z"]) is not None)
        st.caption(t("Punkte der Gleitlinie. Der erste und der letzte Punkt liegen auf dem Gelände. Koordinaten wie in der Zeichnung: x = 0 am Böschungsfuß, z = 0 am Gelände der Bohrung; "
                     "bei Schnitten Station und Höhe."))
        d["own_line"] = [list(v) for v in pts]
        return method, None, pts
    return method, None, None


def _nails(d: dict, scope: str, m: slope.Model) -> None:
    if not ui.switch(d, "nailed", t("Bodennägel"), False, scope=scope):
        return
    zs = [z for _, z in m.surface]
    lo, hi = min(zs), max(zs)

    def base():
        return pd.DataFrame(d.get("nails") or [[round(lo + (hi - lo) * v, 2), 6.0] for v in (.8, .5, .2)], columns=["z", "l"], dtype=float)
    out = ui.table(f"nails.{d['mode']}", base, num_rows="dynamic", column_config={
        "z": st.column_config.NumberColumn(t("Höhe des Nagelkopfs z [m]"), format="%.2f", required=True), "l": st.column_config.NumberColumn(t("Nagellänge [m]"), format="%.2f", min_value=.5, required=True)})
    rows = [(_num(r["z"]), _num(r["l"])) for r in out.to_dict("records")]
    d["nails"] = [list(v) for v in rows if None not in v]
    c = st.columns(5)
    vals = []
    for box, (k, name, start, unit, text) in zip(c, (("ni", t("Neigung"), 10.0, "°", t("abwärts in den Boden")), ("ns", t("Abstand"), 1.5, "m", t("waagerecht, entlang der Böschung")),
                                                      ("nt", "R_t,d", 180.0, "kN", t("Bemessungswiderstand des Stahls je Nagel")),
                                                      ("nb", "T_d", 20.0, "kN/m", t("Bemessungswert des Herausziehwiderstands je Meter Nagel, aus Probebelastungen durch γ geteilt")),
                                                      ("np", t("Kopf"), 50.0, "kN", t("Bemessungswiderstand von Kopfplatte und Außenhaut je Nagel")))):
        with box:
            vals.append(ui.field(d, k, name, start, unit, digits=1, scope=scope, help=text))
    if None in vals:
        raise Refusal(t("Alle Felder ausfüllen."))
    m.nails = [slope.Nail(z, le, *vals) for z, le in d["nails"]]
    m.place_nails()


def slope_page() -> None:
    d, scope = _store("slope"), "slope"
    left, right = st.columns([1, 1.1], gap="medium")
    with left:
        mode = ui.choice(d, "mode", t("Geometrie"), ["simple", "section"], "simple",
                         {"simple": t("Einfache Böschung"), "section": t("Aus einem Schnitt")}, scope=scope, horizontal=True)
        try:
            if mode == "simple":
                col = _place(d, scope)
                if col is None:
                    return
                m = _simple_slope(d, scope, col)
                units, source = [u for u, *_ in col.layers], _base_text(col, d)
            else:
                got = _section_slope(d, scope)
                m, units = got or (None, [])
                source = t("Baugrund aus dem Schnitt")
        except (Refusal, ground.GroundError) as e:
            st.error(str(e))
            return
        if m is None:
            return
        c = st.columns(2)
        with c[0]:
            sit = ui.choice(d, "sit", t("Bemessungssituation"), list(SITUATIONS), "BS-P", {k: t(v) for k, v in SITUATIONS.items()}, scope=scope)
        with c[1]:
            fine = any(la.cohesive for la, _ in m.layers)
            state = ui.choice(d, "state", t("Festigkeit bindiger Schichten"), ["both", "end", "start"], "both",
                              {"both": t("beide, ungünstigere"), "end": t("Endzustand (φ', c')"), "start": t("Anfangszustand (cu)")}, scope=scope)
        stamp = json.dumps([m.surface, [(asdict(la), b) for la, b in m.layers], m.water, m.lake, [asdict(o) for o in m.loads], sit, state,
                            d["min_depth"]], default=float)
        try:
            method, layer, given = _slope_method(d, scope, m)
            _nails(d, scope, m)
        except Refusal as e:
            st.error(str(e))
            return
        stamp += json.dumps([method, layer, given, [asdict(n) for n in m.nails]])
        go = st.button(t("Gleitkreis suchen") if method == "circle" else t("Rechnen"), type="primary", icon=":material/calculate:")
    with right:
        if go:
            st.session_state.slope_stamp = stamp
        if st.session_state.get("slope_stamp") != stamp:
            ui.show(calc_sheets.slope_sheet(m, line=given))
            st.info(t("Mit „Gleitkreis suchen“ oder „Rechnen“ starten. Nach einer Änderung der Eingaben neu rechnen."))
            return
        runs = [False] if not fine else {"both": [False, True], "end": [False], "start": [True]}[state]
        try:
            with st.spinner(t("Suche die ungünstigste Gleitfläche …")):
                results = [_slope_run(m, stamp, sit, u, d["min_depth"], i18n.language(), method, layer, given) for u in runs]
        except Refusal as e:
            st.error(str(e))
            ui.show(calc_sheets.slope_sheet(m))
            return
        r = max(results, key=lambda v: v.checks[0].mu)
        drawing = calc_sheets.slope_sheet(m, r)      # of the governing state
        r = replace(r, checks=[c for v in results for c in v.checks])
        _outcome(t("Böschung"), r, drawing, [(t("Bemessungssituation"), t(SITUATIONS[sit]))] + _slope_inputs(m), units,
                 source, "slope")


def _slope_inputs(m: slope.Model) -> list[tuple[str, str]]:
    out = [(t("Geländelinie (x; z)"), "  ".join(f"({num(x)}; {num(z)})" for x, z in m.surface[:12]))]
    if m.lake is not None:
        out.append((t("Freies Wasser, Höhe z"), f"{num(m.lake)} m"))
    if m.nails:
        n = m.nails[0]
        out.append((t("Bodennägel: Höhe z; Länge [m]"), "  ".join(f"({num(v.z)}; {num(v.length)})" for v in m.nails)))
        out.append((t("Neigung; Abstand; R_t,d; T_d; Kopf"), f"{num(n.incline, 1)}°; {num(n.spacing)} m; {num(n.tendon, 0)} kN; {num(n.bond, 1)} kN/m; {num(n.plate, 0)} kN"))
    return out + [(t("Auflast"), f"{num(o.p, 1)} kN/m², x = {num(o.x0)} … {num(o.x1)} m") for o in m.loads]


# ---------------------------------------------------------------- pile

def pile_page() -> None:
    d, scope = _store("pile"), "pile"
    left, right = st.columns([1, 1.1], gap="medium")
    with left:
        col = _place(d, scope)
        if col is None:
            return
        c = st.columns(3)
        with c[0]:
            dia = ui.field(d, "dia", t("Durchmesser D"), .9, "m", low=.3, high=3.0, scope=scope, step=.05)
        with c[1]:
            length = ui.field(d, "len", t("Pfahllänge"), 10.0, "m", low=.5, scope=scope, step=.5)
        with c[2]:
            head = ui.field(d, "head", t("Pfahlkopf unter GOK"), .5, "m", scope=scope)
        c = st.columns(3)
        with c[0]:
            g = ui.field(d, "g", "F_G,k", 1000.0, "kN", scope=scope, step=50, digits=0)
        with c[1]:
            q = ui.field(d, "q", "F_Q,k", 400.0, "kN", scope=scope, step=50, digits=0)
        with c[2]:
            neg = ui.field(d, "neg", t("Negative Mantelreibung"), 0.0, "kN", scope=scope, step=10, digits=0,
                           help=t("charakteristisch, zählt als ständige Last"))
        c = st.columns(2)
        with c[0]:
            sit = ui.choice(d, "sit", t("Bemessungssituation"), list(SITUATIONS), "BS-P", {k: t(v) for k, v in SITUATIONS.items()}, scope=scope)
        with c[1]:
            share = ui.choice(d, "share", t("Erfahrungswerte"), [0.0, .5, 1.0], 0.0, {0.0: t("untere Werte (empfohlen)"), .5: t("Mittelwerte"),
                                                                                         1.0: t("obere Werte")}, scope=scope)
        st.caption(t("Grundlage: {source}. Nichtbindige Schichten brauchen den mittleren Spitzenwiderstand qc aus Drucksondierungen, "
                     "bindige Schichten cu. Beides steht unter Schichten & Kennwerte.", source=t(pile.SOURCE)))
    with right:
        if not _need(dia, length, head, g, q, neg):
            return
        layers = soils_of(col)
        try:
            r = pile.design(layers, head, length, dia, g, q, sit, share, neg)
        except Refusal as e:
            st.error(str(e))
            return
        drawing = calc_sheets.pile_sheet(layers, col.water, head, length, dia, r)
        inputs = [(t("Durchmesser; Länge; Kopf unter GOK"), f"{num(dia)}; {num(length)}; {num(head)} m"),
                  ("F_G,k; F_Q,k; " + t("Negative Mantelreibung"), f"{num(g, 0)}; {num(q, 0)}; {num(neg, 0)} kN"),
                  (t("Bemessungssituation"), t(SITUATIONS[sit]))]

        def extra():
            c = st.columns(3)
            c[0].metric("R_c,d", f"{num(r.capacity.total / FACTORS[sit]['pile'], 0)} kN")
            c[1].metric(t("Setzung unter G + Q"), f"{num(r.settlement, 1)} cm" if r.settlement is not None else "–")
            c[2].metric(t("Erforderliche Länge"), f"{num(r.needed)} m" if r.needed else "–", help=t("kürzeste Länge in Schritten von 0,25 m"))
        _outcome(t("Bohrpfahl"), r, drawing, inputs, [u for u, *_ in col.layers], _base_text(col, d), "pile", extra)


# ---------------------------------------------------------------- verification

def verification_page() -> None:
    from geo import benchmarks
    st.markdown(t("Die App rechnet hier Beispiele mit bekannter Lösung und vergleicht. Normgrundlage: {norms}.", norms=NORMS))
    rows = benchmarks.run()
    ui.answer(all(r["ok"] for r in rows), t("Vergleich mit bekannten Lösungen"), t("{a} von {n} stimmen überein", a=sum(r["ok"] for r in rows), n=len(rows)))
    st.dataframe(pd.DataFrame([{t("Beispiel"): r["name"], t("Soll"): num(r["want"], r["digits"]), t("App"): num(r["got"], r["digits"]),
                                t("Abweichung [%]"): num(r["off"], 2), t("zulässig [%]"): num(r["tol"], 1), "": "✓" if r["ok"] else "✗",
                                t("Quelle"): r["source"]} for r in rows]), hide_index=True, height=38 * len(rows) + 40)
    st.markdown(f"**{t('Verfahren und Grenzen')}**")
    st.markdown("\n".join(f"- {line}" for line in (
        t("Grundbruch: Beiwerte und Mittelung im Grundbruchkörper nach DIN 4017:2006-03. Seit 2026-02 gibt es eine neue Ausgabe; der Abgleich "
          "mit ihr steht aus."),
        t("Setzung: DIN 4019, Spannungen nach Steinbrenner, kennzeichnender Punkt, Grenztiefe bei 20 % der Überlagerungsspannung, ohne "
          "Korrekturbeiwert."),
        t("Böschung: DIN 4084, GEO-3; Kreise nach Bishop, Blockgleiten und vorgegebene Gleitlinien nach Janbu, Bodennägel."),
        t("Erddruck: aktiv nach Coulomb/Müller-Breslau, Mindesterddruck, DIN 4085. Kein Erdwiderstand."),
        t("Bohrpfahl: Erfahrungswerte der EA-Pfähle, axialer Druck; quer belastet mit dem Bettungsmodulverfahren, Bodenreaktion auf den Erdwiderstand begrenzt."),
        t("Balken auf elastischem Boden: Bettungsmodulverfahren ohne Zug in der Sohle."),
        t("Gabionen und Unterfangung: Erddruck nach DIN 4085, Sohle wie Flachgründung; Bedingungen der DIN 4123 nach BG BAU C 467 und C 468."),
        t("Teilsicherheitsbeiwerte: DIN 1054:2010-12, Tabellen A 2.1 bis A 2.3. Spätere Änderungen prüfen."),
        t("Mehrere Fundamente: Überlagerung nach Boussinesq/Steinbrenner, starre Einzelfundamente."),
        t("Zeitsetzung: Terzaghi, geschichtet mit finiten Elementen; Dräns nach Barron und Hansbo."),
        t("Auftrieb: DIN 1054, Grenzzustand UPL."),
        t("Hydraulischer Grundbruch: ebene Strömung mit finiten Volumen, Grundbruchkörper nach Terzaghi, Beiwerte nach DIN 1054/A2."),
        t("Wasserhaltung: Dupuit/Thiem, Sichardt, Weyrauch, Brunnengruppe nach Forchheimer."),
        t("Versickerung: DWA-A 138 (2005) und DWA-A 138-1 (2024); die neue Ausgabe ist nur aus veröffentlichten Bemessungen bekannt."),
        t("Baugrubenwand: DIN 4085, DIN 1054, EAB; Fußeinspannung nach Blum, Trägerbohlwand nach Weißenbach, tiefe Gleitfuge nach Kranz. Höchstens eine Ankerlage."),
        t("Drucksondierung: Bodenverhaltenstyp und Kennwerte nach Robertson; keine Auswertung nach DIN EN 1997-2, Anhang D."),
        t("Filter: Terzaghi, NRCS (NEH 633, Kap. 26), Kenney und Lau."),
        t("Pumpversuche: Thiem, Theis, Cooper-Jacob; Slugtest nach Hvorslev. Plattendruckversuch nach DIN 18134."),
        t("Messreihen: Endsetzung nach dem Hyperbelverfahren, ohne Kriechen."),
        t("Nicht enthalten: Erdbeben, Pfahlgruppen, mehrfach gestützte Wände, Bemessung von Beton und Stahl."))))
