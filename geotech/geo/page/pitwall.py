"""Baugrube: excavation wall."""
from __future__ import annotations

import streamlit as st

from geo import i18n
from geo.calc import pitwall
from geo.calc.trace import Refusal, soils_of
from geo.draw import pitwall_sheets
from geo.i18n import num, t
from geo.page import ui
from geo.page.calc import SITUATIONS, _base_text, _need, _outcome, _place, _store
from geo.page.pit import situation


@st.cache_data(max_entries=60, show_spinner=False)
def _run(_layers, _pit, stamp: str, sit: str, lang: str) -> pitwall.Result:
    return pitwall.design(_layers, _pit, sit)


def wall_page() -> None:
    d, scope = _store("pitwall"), "pitwall"
    left, right = st.columns([1, 1.1], gap="medium")
    with left:
        col = _place(d, scope)
        if col is None:
            return
        layers = soils_of(col)
        kind = ui.choice(d, "kind", t("Wandart"), ["sheet", "soldier"], "sheet", {"sheet": t("Spundwand, Ortbetonwand"), "soldier": t("Trägerbohlwand")}, scope=scope, horizontal=True)
        system = ui.choice(d, "system", t("Statisches System"), ["none", "free", "fixed"], "free",
                           {"none": t("nicht gestützt"), "free": t("ein Anker, frei aufgelagert"), "fixed": t("ein Anker, im Boden eingespannt")}, scope=scope)
        c = st.columns(3)
        with c[0]:
            h = ui.field(d, "h", t("Aushubtiefe H"), 4.0, "m", low=.5, scope=scope)
        with c[1]:
            p = ui.field(d, "p", t("Auflast"), 10.0, "kN/m²", step=5, digits=1, scope=scope, help=t("Unbegrenzte Flächenlast. Bis 10 kN/m² zählt sie nach EAB als ständig, der Rest als veränderlich."))
        with c[2]:
            sit = situation(d, scope)
        spec: list = [h, p]
        pit = pitwall.Pit(kind, support="free" if system == "none" else system)
        pit.anchor = None
        if system != "none":
            c = st.columns(4)
            with c[0]:
                pit.anchor = ui.field(d, "anchor", t("Ankertiefe"), 1.0, "m", scope=scope, help=t("Ankerkopf unter Gelände"))
            with c[1]:
                pit.incline = ui.field(d, "incline", t("Ankerneigung"), 15.0, "°", high=45.0, step=5, digits=0, scope=scope)
            with c[2]:
                pit.a_spacing = ui.field(d, "a_spacing", t("Ankerabstand"), 2.5, "m", low=.5, scope=scope)
            with c[3]:
                pit.grout = ui.field(d, "grout", t("Verpresskörper"), 4.0, "m", low=1.0, step=.5, scope=scope, help=t("Länge des Verpresskörpers"))
            spec += [pit.anchor, pit.incline, pit.a_spacing, pit.grout]
        if kind == "soldier":
            c = st.columns(2)
            with c[0]:
                pit.spacing = ui.field(d, "spacing", t("Trägerabstand"), 2.0, "m", low=.5, scope=scope)
            with c[1]:
                pit.girder = ui.field(d, "girder", t("Trägerbreite im Boden"), .3, "m", low=.05, step=.05, scope=scope, help=t("Flanschbreite, bei einbetoniertem Fuß der Bohrdurchmesser"))
            spec += [pit.spacing, pit.girder]
        else:
            # the level is the one of the ground column; the inner level follows the excavation
            if col.water is not None:
                c = st.columns(2, vertical_alignment="bottom")
                with c[0]:
                    pit.water_in = ui.field(d, f"inside.{h}.{num(col.water)}", t("Innenwasserstand"), max(h or 0, col.water), t("m u. GOK"), scope=scope, help=t("höchstens bis zur Baugrubensohle, tiefer bei einer Wasserhaltung in der Grube"))
                with c[1]:
                    pit.seep = ui.switch(d, "seep", t("Wandfuß umströmt"), True, t("Druckabbau entlang der Wand. Ohne Haken: Der Fuß bindet in eine dichte Schicht ein, der Wasserdruck wirkt beidseits hydrostatisch."), scope)
                spec.append(pit.water_in)
        c = st.columns(2, vertical_alignment="bottom")
        with c[0]:
            if ui.switch(d, "own_t", t("Einbindetiefe vorgeben"), False, scope=scope):
                pit.embed = ui.field(d, "embed", t("Einbindetiefe t"), 3.0, "m", low=.3, scope=scope)
                spec.append(pit.embed)
        with c[1]:
            if system != "none" and ui.switch(d, "own_l", t("Ankerlänge vorgeben"), False, scope=scope):
                pit.length = ui.field(d, "length", t("Ankerlänge"), 12.0, "m", low=2.0, step=.5, scope=scope, help=t("Kopf bis Ende des Verpresskörpers"))
                spec.append(pit.length)
        with st.expander(t("Weitere Eingaben")):
            c = st.columns(3)
            with c[0]:
                pit.weight = ui.field(d, f"weight.{kind}", t("Eigengewicht der Wand"), 1.0 if kind == "sheet" else .5, "kN/m²", scope=scope)
                pit.delta_a = ui.field(d, "delta_a", "δ_a / φ", .67, low=0.0, high=.67, step=.05, scope=scope, help=t("Wandreibung des aktiven Erddrucks: 2/3 bei Spund- und Trägerbohlwänden, 1/2 bei glatten Wänden, 0 bei Schmierschicht"))
            with c[1]:
                if kind == "sheet":
                    pit.delta_p = ui.field(d, "delta_p", "|δ_p| / φ", .67, low=0.0, high=.67, step=.05, scope=scope, help=t("Größter Wandreibungswinkel des Erdwiderstands. Das Programm verringert ihn, bis das vertikale Gleichgewicht erfüllt ist."))
                if system == "free":
                    pit.kappa = ui.field(d, "kappa", t("Lage des Erdauflagers κ"), .6, low=.5, high=.67, step=.05, scope=scope, help=t("Abstand der Auflagerkraft von der Baugrubensohle geteilt durch t"))
            with c[2]:
                pit.foot = ui.field(d, "foot", t("Vertikaler Widerstand R_k"), None, "kN/m", step=10, digits=0, scope=scope, help=t("Charakteristischer Widerstand des Wandfußes, zum Beispiel aus dem Modul Bohrpfahl geteilt durch den Trägerabstand"))
                if system != "none":
                    pit.pull = ui.field(d, "pull", t("Herausziehwiderstand R_a,k"), None, "kN", step=10, digits=0, scope=scope, help=t("Je Anker, aus der Eignungsprüfung"))
            if system != "none":
                pit.redistribute = ui.switch(d, "move", t("Erddruckumlagerung nach EAB"), True, t("Bei nachgiebig gestützten Wänden wandert der Erddruck zum Anker hin."), scope)
            spec += [pit.weight, pit.delta_a, pit.delta_p, pit.kappa]
    with right:
        if not _need(*spec):
            return
        pit.depth, pit.p, pit.water_out = h, p, col.water
        if abs(pit.delta_a - .67) < 1e-9:
            pit.delta_a = 2 / 3
        if abs(pit.delta_p - .67) < 1e-9:
            pit.delta_p = 2 / 3
        try:
            r = _run(layers, pit, repr((layers, pit)), sit, i18n.language())
        except Refusal as e:
            st.error(str(e))
            if pit.anchor is None or pit.anchor < h:
                ui.show(pitwall_sheets.wall(layers, pit))
            return

        def extra():
            c = st.columns(3)
            c[0].metric(t("Einbindetiefe t"), f"{num(r.embed)} m", help=t("erforderlich {x} m", x=num(r.needed)) if r.needed else None)
            if r.plane:
                c[1].metric(t("Ankerkraft A_d"), f"{num(r.anchor_d, 0)} kN/m", help=t("{x} kN je Anker", x=num(r.anchor_d * pit.a_spacing, 0)))
                c[2].metric(t("Ankerlänge"), f"{num(r.plane.length)} m")
            c = st.columns(3)
            c[0].metric("max M_d", f"{num(float(abs(r.moment).max()), 0)} kNm/m")
            c[1].metric(t("Wandlänge"), f"{num(pit.depth + r.embed)} m")
            c[2].metric("V_d", f"{num(r.vertical_d, 0)} kN/m", help=t("Vertikalkraft am Wandfuß"))
        inputs = [(t("Aushubtiefe H"), f"{num(h)} m"), (t("Auflast"), f"{num(p, 1)} kN/m²"), (t("Bemessungssituation"), t(SITUATIONS[sit]))]
        if pit.anchor is not None:
            inputs.append((t("Ankertiefe; Neigung; Abstand; Verpresskörper"), f"{num(pit.anchor)} m; {num(pit.incline, 0)}°; {num(pit.a_spacing)} m; {num(pit.grout)} m"))
        if kind == "soldier":
            inputs.append((t("Trägerabstand; Trägerbreite im Boden"), f"{num(pit.spacing)}; {num(pit.girder)} m"))
        elif col.water is not None:
            inputs.append((t("Innenwasserstand"), f"{num(pit.water_in)} m u. GOK" + (f", {t('Wandfuß umströmt')}" if pit.seep else "")))
        inputs.append(("δ_a / φ; |δ_p| / φ; κ", f"{num(pit.delta_a)}; {num(pit.delta_p if kind == 'sheet' else pitwall.D_GIRDER)}; {num(pit.kappa)}"))
        _outcome(t("Trägerbohlwand") if kind == "soldier" else t("Baugrubenwand"), r, pitwall_sheets.wall(layers, pit, r), inputs, [u for u, *_ in col.layers], _base_text(col, d), "pitwall", extra)
