"""PDF report: every calculation as pages with drawing, inputs, checks and all steps, plus the parameter table. All pages
are scenes in paper millimetres. No Streamlit."""
from __future__ import annotations

import datetime

from geo import __version__, ground
from geo.calc.trace import NORMS, Trace
from geo.draw import scene, sheets
from geo.draw.scene import GREY, INK, Scene, wrap
from geo.i18n import num, t
from geo.model import Project

W, H, LEFT, RIGHT, FOOT = 210.0, 297.0, 20.0, 196.0, 282.0
OK, BAD = "#15803d", "#b91c1c"


class Pages:
    """A4 pages that fill from top to bottom."""

    def __init__(self, p: Project, title: str):
        self.p, self.title, self.pages = p, title, []
        self.new()

    def new(self) -> None:
        self.s = Scene(W, H)
        self.pages.append(self.s)
        self.s.text(LEFT, 14, " ".join(v for v in (self.p.number, self.p.name) if v) or t("Projekt"), 2.6, bold=True)
        self.s.text(RIGHT, 14, self.title, 2.6, anchor="end")
        self.s.line(LEFT, 16, RIGHT, 16, .2)
        self.s.text(LEFT, 289, f"{NORMS} · Geotechnik-App {__version__} · {datetime.date.today():%d.%m.%Y}", 1.9, colour=GREY)
        self.s.text(RIGHT, 289, t("Seite {n}", n=len(self.pages)), 1.9, anchor="end", colour=GREY)
        self.y = 24.0

    def room(self, h: float) -> None:
        if self.y + h > FOOT:
            self.new()

    def head(self, text: str, size: float = 3.2) -> None:
        self.room(14)
        self.y += 3
        self.s.text(LEFT, self.y + 2, text, size, bold=True)
        self.y += 5.6

    def para(self, text: str, size: float = 2.4, colour: str = INK) -> None:
        for line in wrap(text, size, RIGHT - LEFT):
            self.room(4)
            self.s.text(LEFT, self.y + 2, line, size, colour=colour)
            self.y += 3.7

    def drawing(self, d: Scene) -> None:
        k = min((RIGHT - LEFT) / d.w, (FOOT - 40) / d.h, 1.0)
        self.room(d.h * k + 2)
        scene.embed(self.s, d, LEFT, self.y, k)
        self.y += d.h * k + 3

    def table(self, header: list[str], rows: list[list[str]], widths: list[float], colours: list[str | None] | None = None) -> None:
        def line(cells, bold=False, colour=INK):
            parts = [wrap(c, 2.2, w - 2, bold) or [""] for c, w in zip(cells, widths)]
            h = max(len(v) for v in parts) * 3.2 + 1.4
            self.room(h)
            x = LEFT
            for v, w in zip(parts, widths):
                for i, txt in enumerate(v):
                    self.s.text(x + 1, self.y + 3 + i * 3.2, txt, 2.2, bold=bold, colour=colour)
                x += w
            self.y += h
            self.s.line(LEFT, self.y, LEFT + sum(widths), self.y, .08, GREY)
        line(header, True)
        for i, row in enumerate(rows):
            line(row, colour=(colours[i] if colours else None) or INK)
        self.y += 2

    def steps(self, tr: Trace) -> None:
        for st in tr.steps:
            if not st.formula and not st.value:
                self.head(st.label, 2.8)
                continue
            parts = [wrap(st.label, 2.2, 50), wrap(st.formula, 2.2, 78), wrap(st.value, 2.2, 44)]
            h = max(1, *(len(v) for v in parts)) * 3.2 + .8
            self.room(h)
            for v, x, bold in zip(parts, (LEFT, LEFT + 52, LEFT + 132), (False, False, True)):
                for i, txt in enumerate(v):
                    self.s.text(x, self.y + 2.6 + i * 3.2, txt, 2.2, bold=bold)
            self.y += h


def calculation(p: Project, title: str, inputs: list[tuple[str, str]], result, drawing: Scene | None, source: str,
                table_values: bool, control: str = "") -> list[Scene]:
    """The pages of one calculation."""
    pg = Pages(p, title)
    pg.head(title, 4.2)
    pg.para(source, 2.3, GREY)
    if table_values:
        pg.para(t("Achtung: Die Rechnung verwendet unbestätigte Kennwerte (Tabellenwerte). Sie sind durch Versuche oder "
                  "örtliche Erfahrung zu bestätigen."), 2.4, BAD)
    if drawing is not None:
        pg.drawing(drawing)
    if getattr(result, "values", None):
        pg.head(t("Ergebnis"))
        pg.table([t("Größe"), t("Wert")], [[a, b] for a, b in result.values], [90, 86])
    if result.checks:
        pg.head(t("Nachweise"))
        pg.table([t("Nachweis"), "μ = E/R", "", t("Bemerkung")],
                 [[c.name, num(c.mu, 2) if c.mu < 90 else "> 1", t("erfüllt") if c.ok else t("nicht erfüllt"), c.detail]
                  for c in result.checks], [66, 20, 26, 64], [OK if c.ok else BAD for c in result.checks])
    if inputs:
        pg.head(t("Eingaben"))
        pg.table([t("Größe"), t("Wert")], [[a, b] for a, b in inputs], [90, 86])
    pg.head(t("Rechengang"))
    pg.steps(result.trace)
    notes = [*result.notes, *([control] if control else [])]
    if notes:
        pg.head(t("Hinweise"))
        for n in notes:
            pg.para("• " + n)
    return pg.pages


def parameters(p: Project) -> list[Scene]:
    pg = Pages(p, t("Kennwerte"))
    pg.head(t("Baugrundschichten und charakteristische Kennwerte"), 4.2)
    rows, colours = [], []
    for u in p.units:
        rows.append([u.name, u.group, num(u.gamma, 1), num(u.gamma_sub, 1), num(u.phi, 1), num(u.c, 1), num(u.cu, 0),
                     num(u.es, 1), f"{u.kf:.0e}" if u.kf else "–", (u.source or "–") + ("" if u.confirmed else " *")])
        colours.append(None)
    pg.table([t("Schicht"), t("Gruppe"), "γ [kN/m³]", "γ'", "φ' [°]", "c' [kN/m²]", "cu", "Es [MN/m²]", "kf [m/s]", t("Quelle")],
             rows, [34, 14, 14, 12, 13, 15, 11, 17, 16, 30], colours)
    if any(not u.confirmed for u in p.units):
        pg.para(t("* nicht bestätigt. Erfahrungswerte ersetzen keine Versuche."), 2.2, GREY)
    return pg.pages


def survey(p: Project) -> list[Scene]:
    """Site plan, profiles, sections and parameters."""
    pages = []
    if any(h.x is not None and h.y is not None for h in p.holes):
        pg = Pages(p, t("Lageplan"))
        pg.head(t("Lage der Aufschlüsse"), 4.2)
        pg.drawing(sheets.site_plan(p))
        pages += pg.pages
    pages += [sheets.profile(p, h) for h in p.holes if h.layers or h.probe]
    try:
        g = ground.build(p)
        for sec in p.sections:
            if len([i for i in sec.holes if any(h.id == i for h in g.holes)]) > 1:
                pages.append(sheets.section(p, g, sec))
    except ground.GroundError:
        pass
    if p.units:
        pages += parameters(p)
    pg = Pages(p, t("Legende"))
    pg.drawing(sheets.legend())
    return pages + pg.pages
