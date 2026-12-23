"""The frame: app bar with workspace, language and menu, the start page, and the tabs."""
from __future__ import annotations

import streamlit as st

from geo import example, i18n, report
from geo.draw import scene
from geo.i18n import t
from geo.model import Project, ProjectError, check, from_json, to_json
from geo.page import bending, calc, lab, model, pit, pitwall, series, settle, survey, ui, units, walls, water


def bar():
    with st.container(key="appbar", horizontal=True, vertical_alignment="center", gap="small"):
        brand = st.empty()
        st.space("stretch")
        space = st.empty()
        lang = st.segmented_control("Sprache · Language", list(i18n.LANGUAGES), format_func=str.upper, default="de", required=True,
                                    key="language", label_visibility="collapsed")
        menu = st.popover("", icon=":material/menu:")
    i18n.set_language(lang)
    if st.session_state.get("shown_language", lang) != lang:  # drop-downs come back with labels of the other language
        st.session_state.gen = st.session_state.get("gen", 0) + 1
    st.session_state.shown_language = lang
    mode = "ground"
    if "project" in st.session_state:
        names = {"ground": t("Baugrund"), "calc": t("Berechnung")}
        with space:
            mode = st.segmented_control(t("Bereich"), list(names), format_func=names.get, default="ground", required=True, key="mode",
                                        label_visibility="collapsed")
    p = st.session_state.get("project")
    import html
    brand.html("<div class='appbrand'><div class='logo'><i></i><i></i><i></i><i></i></div><div><div class='n'>"
               f"{t('Baugrund & Co.')}</div><div class='s'>{html.escape(p.name or t('Unbenanntes Projekt')) if p else t('Geotechnische Planung')}"
               "</div></div></div>")
    return mode, menu


def _open(where: str) -> None:
    n = st.session_state.get("open_no", 0)
    up = st.file_uploader(t("Projektdatei öffnen"), ["json"], key=f"open.{where}.{n}")
    if up is not None:
        try:
            ui.load(from_json(up.getvalue()))
        except ProjectError as e:
            st.error(str(e))
            return
        st.session_state.open_no = n + 1
        st.rerun()


def start() -> None:
    st.html(f"<div class='start'><h2>{t('Vom Bohrprofil zur Berechnung')}</h2><p>"
            + t("Bohrungen und Sondierungen eingeben. Die App zeichnet die Profile, verbindet die Schichten zu Schnitten und einem 3D-Modell und "
                "rechnet damit Gründungen, Böschungen, Stützwände und Pfähle.") + "</p></div>")
    c = st.columns(3, gap="medium")
    with c[0].container(border=True, height="stretch"):
        st.markdown(f"#### {t('Neues Projekt')}")
        st.write(t("Mit einer leeren Bohrung beginnen oder eine Tabelle einfügen."))
        if st.button(t("Neu beginnen"), type="primary", icon=":material/add:"):
            ui.load(Project())
            survey.add()
            st.rerun()
    with c[1].container(border=True, height="stretch"):
        st.markdown(f"#### {t('Beispiel ansehen')}")
        st.write(t("Fünf Bohrungen und eine Rammsondierung mit erfundenen Daten."))
        if st.button(t("Beispielprojekt öffnen"), icon=":material/visibility:"):
            ui.load(example.project())
            st.rerun()
    with c[2].container(border=True, height="stretch"):
        st.markdown(f"#### {t('Weiterarbeiten')}")
        _open("start")


def menu_content(slot) -> None:
    """Filled at the end of the run, so that the saved file holds what is on the page."""
    p = ui.project()
    with slot:
        d = vars(p)
        for key, label in (("name", t("Projekt")), ("number", t("Projektnummer")), ("client", t("Auftraggeber")), ("author", t("Bearbeiter")),
                           ("crs", t("Lagesystem")), ("height_system", t("Höhensystem"))):
            d[key] = st.text_input(label, d[key], key=f"{ui.gen()}.meta.{key}")
        st.download_button(t("Projekt speichern"), to_json(p), ui.filename(p.name or "projekt") + ".json", "application/json", type="primary",
                           icon=":material/save:", on_click="ignore", width="stretch",
                           help=t("Das Projekt liegt nur in dieser Browsersitzung. Die Datei ist die einzige Sicherung."))
        lang = i18n.language()

        def whole() -> bytes:
            i18n.set_language(lang)  # the download runs in a thread of its own
            pages = report.survey(p)
            for g, la, own in st_reports.values():
                if (g, la) == (gen, lang):
                    pages += own
            return scene.pdf(pages, p.name)
        st_reports, gen = dict(st.session_state.get("reports", {})), st.session_state.gen
        st.download_button(t("Gesamtbericht (PDF)"), whole, ui.filename(p.name or "bericht") + ".pdf", "application/pdf",
                           icon=":material/picture_as_pdf:", on_click="ignore", width="stretch",
                           help=t("Lageplan, Profile, Schnitte, Kennwerte und die in dieser Sitzung geöffneten Berechnungen"))
        _open("menu")
        if st.button(t("Projekt schließen"), icon=":material/close:", type="tertiary"):
            _close()


@st.dialog(" ")
def _close() -> None:
    st.write(t("Nicht gespeicherte Änderungen gehen verloren."))
    if st.button(t("Projekt schließen"), type="primary", key="close.yes"):
        del st.session_state.project
        st.session_state.pop("reports", None)
        st.rerun()


def tabs(key: str, items: list[tuple[str, object]]) -> None:
    """Tabs of which only the open one is computed."""
    for tab, (_, fn) in zip(st.tabs([name for name, _ in items], key=f"{key}.{i18n.language()}", on_change="rerun"), items):
        if tab.open:
            with tab:
                fn()


def _modules(group: int, items: list[tuple[str, object]]) -> None:
    """The modules of one group; only the chosen one is computed."""
    names = [name for name, _ in items]
    pick = names[0]
    if len(items) > 1:
        k = f"module.{group}.{i18n.language()}"
        if st.session_state.get(k) not in names:
            st.session_state[k] = names[0]
        pick = st.pills(t("Modul"), names, key=k, required=True, label_visibility="collapsed")
    dict(items)[pick]()


def main() -> None:
    ui.css()
    mode, menu = bar()
    if "project" not in st.session_state:
        with menu:
            _open("menu0")
        start()
        return
    if mode == "ground":
        tabs("ground", [(t("Aufschlüsse"), survey.page), (t("Schichten & Kennwerte"), units.page), (t("Schnitte"), model.sections),
                        (t("3D-Modell"), model.model3d), (t("Labor"), lab.page), (t("Feldversuche"), lab.field),
                        (t("Messreihen"), series.page)])
        found = check(ui.project())
        bad = [f for f in found if f.level == "bad"]
        if found:
            with st.expander(t("Prüfliste: {bad} Fehler, {warn} Hinweise", bad=len(bad), warn=len(found) - len(bad))):
                for f in found:
                    (st.error if f.level == "bad" else st.warning)(f"**{f.where}** · {f.text}")
    else:
        tabs("calc", [(name, lambda items=items, i=i: _modules(i, items)) for i, (name, items) in enumerate((
            (t("Gründung"), [(t("Flachgründung"), calc.footing_page), (t("Mehrere Fundamente"), settle.group_page), (t("Zeitsetzung"), settle.time_page), (t("Bohrpfahl"), calc.pile_page), (t("Pfahl quer belastet"), bending.lateral_page), (t("Balken auf Boden"), bending.beam_page)]),
            (t("Baugrube"), [(t("Baugrubenwand"), pitwall.wall_page), (t("Unterfangung"), walls.underpin_page), (t("Auftrieb"), pit.uplift_page), (t("Hydraulischer Grundbruch"), pit.heave_page), (t("Wasserhaltung"), pit.dewatering_page)]),
            (t("Böschung & Stützwand"), [(t("Böschung"), calc.slope_page), (t("Stützwand"), walls.wall_page)]),
            (t("Versickerung"), [(t("Versickerung"), water.infiltration_page)]),
            (t("Prüfung"), [(t("Prüfung"), calc.verification_page)])))])
    menu_content(menu)
