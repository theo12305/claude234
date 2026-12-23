"""Builds the readme PDF (physics and sources of every module):  python docs/build.py de out.pdf   |   en

The text lives in text_de.py and text_en.py, block by block in the same order. Numbers and drawings come from the app itself."""
from __future__ import annotations

import importlib
import math
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]

from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_CENTER  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import ParagraphStyle  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Flowable, Frame, KeepTogether, NextPageTemplate, PageBreak, PageTemplate, Paragraph,  # noqa: E402
                                Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents  # noqa: E402

import figures  # noqa: E402

TEAL, INK, GREY, PALE, WARM, SAND = "#0f7490", "#1c2430", "#5b6672", "#eef5f7", "#fff6e6", "#f6f7f9"
WIDTH = 170.0   # mm


def _styles() -> dict:
    base = dict(fontName="DejaVu", fontSize=9, leading=13.6, textColor=INK)
    s = {"p": ParagraphStyle("p", **base, spaceAfter=2.2 * mm)}
    s["li"] = ParagraphStyle("li", parent=s["p"], leftIndent=5 * mm, bulletIndent=1 * mm, spaceAfter=1.1 * mm)
    s["h1"] = ParagraphStyle("h1", parent=s["p"], fontName="DejaVu-Bold", fontSize=16, leading=21, textColor=TEAL, spaceAfter=3.5 * mm)
    s["h2"] = ParagraphStyle("h2", parent=s["p"], fontName="DejaVu-Bold", fontSize=11.5, leading=15.5, spaceBefore=5 * mm, spaceAfter=1.8 * mm)
    s["h3"] = ParagraphStyle("h3", parent=s["p"], fontName="DejaVu-Bold", fontSize=9.2, leading=13, textColor=TEAL, spaceBefore=1.5 * mm, spaceAfter=.8 * mm)
    s["f"] = ParagraphStyle("f", parent=s["p"], fontSize=10, leading=15.5, alignment=TA_CENTER, spaceAfter=0)
    s["w"] = ParagraphStyle("w", parent=s["p"], fontSize=8, leading=11.6, textColor=GREY, spaceAfter=0)
    s["box"] = ParagraphStyle("box", parent=s["p"], fontSize=8.7, leading=13, spaceAfter=1 * mm)
    s["src"] = ParagraphStyle("src", parent=s["p"], fontSize=7.8, leading=11.2, textColor=GREY, spaceAfter=3 * mm)
    s["cap"] = ParagraphStyle("cap", parent=s["p"], fontSize=7.8, leading=11, textColor=GREY, alignment=TA_CENTER, spaceAfter=3 * mm)
    s["td"] = ParagraphStyle("td", parent=s["p"], fontSize=7.8, leading=10.8, spaceAfter=0)
    s["th"] = ParagraphStyle("th", parent=s["td"], fontName="DejaVu-Bold")
    s["ref"] = ParagraphStyle("ref", parent=s["p"], fontSize=7.8, leading=11.2, leftIndent=9 * mm, bulletIndent=0, spaceAfter=1.3 * mm)
    return s


def _power(front: str, sign: str, exponent: str) -> str:
    from geo.i18n import language
    front = front.replace(".", ",") if language() == "de" else front
    return ("" if float(front.replace(",", ".")) == 1 else f"{front} · ") + f"10^{{{'−' if sign == '-' else ''}{exponent}}}"


def plain_index(text: str) -> str:
    """Labels of the app such as ``ρ_Pr`` with a real index."""
    return re.sub(r"(?<=[A-Za-zρ])_([A-Za-z0-9]+(?:,[A-Za-z0-9]+)?)", r"_{\1}", text)


def rich(text: str) -> str:
    """``a_{b}`` and ``a^{b}``: index and exponent; ``**bold**``; ``[7]``: link to the source list."""
    text = re.sub(r"&(?!\w+;)", "&amp;", text)
    text = re.sub(r"(\d(?:[.,]\d+)?)e([+-])0?(\d+)", lambda m: _power(m[1], m[2], m[3]), text)
    text = text.replace("  ", "\u00a0 ")
    text = re.sub(r"<(?!/?(?:b|i|a|font|br)\b)", "&lt;", text)
    text = re.sub(r"_\{([^}]*)\}", r'<sub rise="2.2" size="6.6">\1</sub>', text)
    text = re.sub(r"\^\{([^}]*)\}", r'<super rise="3.4" size="6.6">\1</super>', text)
    text = re.sub(r"\*\*(.+?)\*\*", r'<font name="DejaVu-Bold">\1</font>', text)
    return re.sub(r"\[(\d+)\]", r'<a href="#ref\1" color="' + TEAL + r'">[\1]</a>', text)


class Part:
    """The canvas without its page functions: a sheet becomes a part of a page."""
    def __init__(self, c):
        self._c = c

    def __getattr__(self, name):
        return (lambda *a: None) if name in ("setPageSize", "showPage") else getattr(self._c, name)


class Drawing(Flowable):
    """A drawing sheet of the app, scaled to a width in mm."""
    def __init__(self, scene, width=WIDTH, most=112.0):
        super().__init__()
        self.scene, self.k = scene, min(width / scene.w, most / scene.h)
        self.width, self.height = WIDTH * mm, scene.h * self.k * mm

    def draw(self):
        c = self.canv
        c.saveState()
        c.translate((WIDTH - self.scene.w * self.k) / 2 * mm, 0)
        c.scale(self.k, self.k)
        self.scene.to_canvas(Part(c))
        c.restoreState()


class Heading(Paragraph):
    """Reports itself to the table of contents and to the outline."""
    def __init__(self, text, style, level):
        super().__init__(rich(text), style)
        self.level, self.plain = level, re.sub(r"[_^]\{([^}]*)\}", r"\1", text)


class Doc(BaseDocTemplate):
    def afterFlowable(self, flowable):
        if isinstance(flowable, Heading):
            key = f"h{self.page}-{id(flowable)}"
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(flowable.plain, key, flowable.level, flowable.level > 0)
            self.notify("TOCEntry", (flowable.level, flowable.plain, self.page, key))


def boxed(content, colour, bar=None, pad=3.0):
    t = Table([[content]], colWidths=[WIDTH * mm])
    style = [("BACKGROUND", (0, 0), (-1, -1), colour), ("LEFTPADDING", (0, 0), (-1, -1), (pad + 1) * mm), ("RIGHTPADDING", (0, 0), (-1, -1), pad * mm),
             ("TOPPADDING", (0, 0), (-1, -1), pad * .8 * mm), ("BOTTOMPADDING", (0, 0), (-1, -1), pad * .8 * mm)]
    if bar:
        style.append(("LINEBEFORE", (0, 0), (0, -1), 2.2, bar))
    t.setStyle(TableStyle(style))
    return t


def table(rows, widths, s, head=True):
    data = [[Paragraph(rich(plain_index(str(c))), s["th"] if head and i == 0 else s["td"]) for c in row] for i, row in enumerate(rows)]
    total = sum(widths)
    t = Table(data, colWidths=[w / total * WIDTH * mm for w in widths], repeatRows=1 if head else 0)
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LINEBELOW", (0, 0), (-1, -1), .3, colors.HexColor("#d5dbe1")), ("LEFTPADDING", (0, 0), (-1, -1), 2 * mm),
                           ("RIGHTPADDING", (0, 0), (-1, -1), 1.5 * mm), ("TOPPADDING", (0, 0), (-1, -1), 1.1 * mm), ("BOTTOMPADDING", (0, 0), (-1, -1), 1.3 * mm),
                           *([("BACKGROUND", (0, 0), (-1, 0), PALE)] if head else [])]))
    return t


def story(blocks, scenes, s, words) -> list:
    out = []
    for kind, *a in blocks:
        if kind == "h1":
            out += [PageBreak() if len(a) == 1 else CondPageBreak(a[1] * mm), *([] if len(a) == 1 else [Spacer(0, 9 * mm)]), Heading(a[0], s["h1"], 0)]
        elif kind == "h2":
            out += [CondPageBreak(45 * mm), Heading(a[0], s["h2"], 1)]
        elif kind == "h3":
            out += [CondPageBreak(20 * mm), Paragraph(rich(a[0]), s["h3"])]
        elif kind == "p":
            out.append(Paragraph(rich(a[0]), s["p"]))
        elif kind == "li":
            out += [Paragraph(rich(x), s["li"], bulletText="•") for x in a] + [Spacer(0, 1.2 * mm)]
        elif kind == "f":       # formula lines, last argument: what the symbols mean
            out += [KeepTogether([boxed([Paragraph(rich(x), s["f"]) for x in a[:-1]] + ([Spacer(0, 1 * mm), Paragraph(rich(a[-1]), s["w"])] if a[-1] else []), SAND)]), Spacer(0, 2.6 * mm)]
        elif kind in ("example", "care"):
            colour, bar = (PALE, TEAL) if kind == "example" else (WARM, "#d98a1f")
            out += [KeepTogether([boxed([Paragraph(f'<font name="DejaVu-Bold">{words[kind]}</font>', s["box"])] + [Paragraph(rich(plain_index(x)), s["box"]) for x in a], colour, bar)]), Spacer(0, 2.6 * mm)]
        elif kind == "src":
            note = Paragraph(f'<font name="DejaVu-Bold">{words["src"]}:</font> ' + rich(a[0]), s["src"])
            keep = 2 if isinstance(out[-1], Spacer) else 1      # never alone on the next page
            before = [x for f in out[-keep:] for x in (f._content if isinstance(f, KeepTogether) else [f])]
            out[-keep:] = [KeepTogether([*before, note])]
        elif kind == "fig":
            out.append(KeepTogether([Drawing(scenes[a[0]], *a[2:]), Spacer(0, 1 * mm), Paragraph(rich(a[1]), s["cap"])]))
        elif kind == "table":
            out += [table(a[0], a[1], s), Spacer(0, 3 * mm)]
        elif kind == "ref":
            out += [Paragraph(f'<a name="ref{n}"/>' + rich(x), s["ref"], bulletText=f"[{n}]") for n, x in a[0]]
        else:
            raise ValueError(kind)
    return out


def build(lang: str, path: str) -> None:
    text = importlib.import_module(f"text_{lang}")
    scenes, results = figures.collect(lang)
    from geo import i18n       # only now: the app loads the package afresh
    from geo.draw.scene import _fonts
    _fonts()
    i18n.set_language(lang)
    import own_figures
    scenes |= own_figures.make(lang)
    values = own_figures.Values(results)
    s = _styles()
    words = text.WORDS

    def foot(c, d):
        c.saveState()
        c.setFont("DejaVu", 7)
        c.setFillColor(GREY)
        c.drawString(20 * mm, 11 * mm, words["foot"])
        c.drawRightString(190 * mm, 11 * mm, str(d.page))
        c.restoreState()

    def cover(c, d):
        c.saveState()
        c.setFillColor("#12284b")
        c.rect(0, 187 * mm, 210 * mm, 110 * mm, stroke=0, fill=1)
        for i, colour in enumerate(("#b39152", "#f5a94a", "#c79ac8", "#f7e463")):
            c.setFillColor(colour)
            p = c.beginPath()
            y = 187 - 4.5 * i
            p.moveTo(0, y * mm)
            for j in range(43):
                p.lineTo(j * 5 * mm, (y + 1.6 * math.sin(j / 5 + i)) * mm)
            for j in range(42, -1, -1):
                p.lineTo(j * 5 * mm, (y - 4.5 + 1.6 * math.sin(j / 5 + i + 1)) * mm)
            p.close()
            c.drawPath(p, stroke=0, fill=1)
        c.setFillColor("#ffffff")
        c.setFont("DejaVu-Bold", 27)
        c.drawString(20 * mm, 246 * mm, "Baugrund & Co.")
        c.setFont("DejaVu", 14)
        for i, line in enumerate(words["title"]):
            c.drawString(20 * mm, (233 - 8 * i) * mm, line)
        c.setFont("DejaVu", 9)
        c.drawString(20 * mm, 200 * mm, words["date"])
        c.restoreState()
    doc = Doc(path, pagesize=A4, title=words["meta"], author="Baugrund & Co.", lang=lang)
    doc.addPageTemplates([PageTemplate("cover", [Frame(20 * mm, 18 * mm, 170 * mm, 140 * mm, 0, 0, 0, 0)], onPage=cover),
                          PageTemplate("page", [Frame(20 * mm, 18 * mm, 170 * mm, 262 * mm, 0, 0, 0, 0)], onPage=foot)])
    toc = TableOfContents()
    toc.levelStyles = [ParagraphStyle("t0", parent=s["p"], fontName="DejaVu-Bold", spaceBefore=1.5 * mm, spaceAfter=0, fontSize=8.8, leading=11.5),
                       ParagraphStyle("t1", parent=s["p"], leftIndent=6 * mm, spaceAfter=0, fontSize=7.9, leading=10.6)]
    first = [Paragraph(rich(x), s["p"]) for x in words["intro"]]
    parts = first + [NextPageTemplate("page"), PageBreak(), Paragraph(words["toc"], s["h1"]), toc] + story(text.blocks(values), scenes, s, words)
    doc.multiBuild(parts)


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
