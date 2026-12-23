"""A drawing sheet in paper millimetres (origin top left, y down) with a few primitives. The same scene gives the SVG on
the page, the vector PDF at true scale and the DXF for CAD. No Streamlit."""
from __future__ import annotations

import base64
import html
import io
import pathlib
from dataclasses import dataclass, field

FONTS = pathlib.Path(__file__).resolve().parents[2] / "fonts"
PT = 72 / 25.4  # points per mm
INK, BLUE, GREY = "#1c2430", "#1f6fb5", "#7b8794"


def _fonts() -> None:
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    if "DejaVu" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("DejaVu", str(FONTS / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(FONTS / "DejaVuSans-Bold.ttf")))


def text_width(text: str, size: float, bold: bool = False) -> float:
    """Width in mm of a text with the font size in mm."""
    from reportlab.pdfbase import pdfmetrics
    _fonts()
    return pdfmetrics.stringWidth(text, "DejaVu-Bold" if bold else "DejaVu", size)


def wrap(text: str, size: float, width: float, bold: bool = False) -> list[str]:
    lines, line = [], ""
    for word in str(text).split():
        trial = f"{line} {word}".strip()
        if line and text_width(trial, size, bold) > width:
            lines.append(line)
            line = word
        else:
            line = trial
    return lines + [line] if line else lines


@dataclass
class Scene:
    w: float
    h: float
    ops: list[tuple] = field(default_factory=list)

    def line(self, x1, y1, x2, y2, width=.18, colour=INK, dash=None, layer="LINIEN"):
        self.poly([(x1, y1), (x2, y2)], width=width, colour=colour, dash=dash, closed=False, layer=layer)

    def poly(self, pts, fill=None, width=.18, colour=INK, dash=None, closed=True, layer="LINIEN"):
        """``colour=None`` = no outline."""
        self.ops.append(("poly", [(float(x), float(y)) for x, y in pts], fill, width, colour, dash, closed, layer))

    def rect(self, x, y, w, h, fill=None, width=.18, colour=INK, layer="LINIEN"):
        self.poly([(x, y), (x + w, y), (x + w, y + h), (x, y + h)], fill, width, colour, layer=layer)

    def circle(self, x, y, r, fill=None, width=.15, colour=INK, layer="SIGNATUR"):
        self.ops.append(("circle", float(x), float(y), float(r), fill, width, colour, layer))

    def text(self, x, y, text, size=2.2, bold=False, anchor="start", colour=INK, rotate=0, layer="TEXT"):
        """``y`` is the baseline, ``size`` the font size in mm, ``rotate`` in degrees counter-clockwise."""
        if str(text):
            self.ops.append(("text", float(x), float(y), str(text), size, bold, anchor, colour, rotate, layer))

    # ------------------------------------------------------------ output

    def svg(self) -> str:
        f = "{:.3f}".format
        out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{f(self.w)}mm" height="{f(self.h)}mm" '
               f'viewBox="0 0 {f(self.w)} {f(self.h)}" font-family="DejaVu Sans, Verdana, Arial, sans-serif">'
               f'<rect width="100%" height="100%" fill="#fff"/>']
        for op in self.ops:
            if op[0] == "poly":
                _, pts, fill, width, colour, dash, closed, _ = op
                d = " ".join(f"{f(x)},{f(y)}" for x, y in pts)
                tag = "polygon" if closed else "polyline"
                style = f'stroke="{colour}" stroke-width="{width}"' if colour else 'stroke="none"'
                style += f' stroke-dasharray="{" ".join(map(str, dash))}"' if dash else ""
                out.append(f'<{tag} points="{d}" fill="{fill or "none"}" {style} stroke-linejoin="round"/>')
            elif op[0] == "circle":
                _, x, y, r, fill, width, colour, _ = op
                style = f'stroke="{colour}" stroke-width="{width}"' if colour else ""
                out.append(f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="{fill or "none"}" {style}/>')
            else:
                _, x, y, text, size, bold, anchor, colour, rotate, _ = op
                extra = ' font-weight="bold"' if bold else ""
                extra += f' transform="rotate({-rotate} {f(x)} {f(y)})"' if rotate else ""
                out.append(f'<text x="{f(x)}" y="{f(y)}" font-size="{size}" text-anchor="{anchor}" fill="{colour}"'
                           f'{extra}>{html.escape(text)}</text>')
        return "".join(out) + "</svg>"

    def img(self) -> str:
        """HTML of the drawing: fills the column, at most at 1.35 times its paper size."""
        data = base64.b64encode(self.svg().encode()).decode()
        return (f"<div class='sheet'><img src='data:image/svg+xml;base64,{data}' alt='' "
                f"style='width:100%;max-width:{self.w * 1.35:.0f}mm;height:auto'></div>")

    def to_canvas(self, c) -> None:
        """Draws one page on a reportlab canvas, 1 mm on the sheet = 1 mm on paper."""
        from reportlab.lib.colors import HexColor
        _fonts()
        c.setPageSize((self.w * PT, self.h * PT))
        c.setLineJoin(1)
        for op in self.ops:
            if op[0] == "poly":
                _, pts, fill, width, colour, dash, closed, _ = op
                path = c.beginPath()
                path.moveTo(pts[0][0] * PT, (self.h - pts[0][1]) * PT)
                for x, y in pts[1:]:
                    path.lineTo(x * PT, (self.h - y) * PT)
                if closed:
                    path.close()
            elif op[0] == "circle":
                _, x, y, r, fill, width, colour, _ = op
                dash = None
                path = c.beginPath()
                path.circle(x * PT, (self.h - y) * PT, r * PT)
            else:
                _, x, y, text, size, bold, anchor, colour, rotate, _ = op
                c.saveState()
                c.translate(x * PT, (self.h - y) * PT)
                if rotate:
                    c.rotate(rotate)
                c.setFillColor(HexColor(colour))
                c.setFont("DejaVu-Bold" if bold else "DejaVu", size * PT)
                {"start": c.drawString, "middle": c.drawCentredString, "end": c.drawRightString}[anchor](0, 0, text)
                c.restoreState()
                continue
            c.setDash([d * PT for d in dash] if dash else [])
            if fill:
                c.setFillColor(HexColor(fill))
            if colour:
                c.setStrokeColor(HexColor(colour))
                c.setLineWidth(width * PT)
            c.drawPath(path, stroke=1 if colour else 0, fill=1 if fill else 0)
        c.showPage()

    def pdf(self) -> bytes:
        return pdf([self])

    def dxf(self) -> bytes:
        """DXF R2010 in millimetres on paper, y upwards, one layer per kind of content."""
        import ezdxf
        from ezdxf.colors import RGB
        doc = ezdxf.new("R2010", setup=True)
        doc.units = ezdxf.units.MM
        doc.styles.get("Standard").dxf.font = "arial.ttf"
        msp = doc.modelspace()

        def rgb(colour):
            return ezdxf.colors.rgb2int(RGB(*(int(colour[i:i + 2], 16) for i in (1, 3, 5))))
        for op in self.ops:
            layer = op[-1]
            if layer not in doc.layers:
                doc.layers.add(layer)
            if op[0] == "poly":
                _, pts, fill, width, colour, dash, closed, _ = op
                pts = [(x, self.h - y) for x, y in pts]
                if fill:
                    if "FLAECHEN" not in doc.layers:
                        doc.layers.add("FLAECHEN")
                    hatch = msp.add_hatch(dxfattribs={"layer": "FLAECHEN", "true_color": rgb(fill)})
                    hatch.paths.add_polyline_path(pts, is_closed=True)
                if colour:
                    attribs = {"layer": layer, "true_color": rgb(colour), "const_width": 0}
                    if dash:
                        attribs.update(linetype="DASHED", ltscale=.2)
                    msp.add_lwpolyline(pts, close=closed, dxfattribs=attribs)
            elif op[0] == "circle":
                _, x, y, r, fill, width, colour, _ = op
                if fill:
                    hatch = msp.add_hatch(dxfattribs={"layer": layer, "true_color": rgb(fill)})
                    hatch.paths.add_edge_path().add_arc((x, self.h - y), r, 0, 360)
                if colour:
                    msp.add_circle((x, self.h - y), r, dxfattribs={"layer": layer, "true_color": rgb(colour)})
            else:
                _, x, y, text, size, bold, anchor, colour, rotate, _ = op
                from ezdxf.enums import TextEntityAlignment as A
                e = msp.add_text(text, height=size * .72, rotation=rotate,  # cap height of the font
                                 dxfattribs={"layer": layer, "true_color": rgb(colour)})
                e.set_placement((x, self.h - y), align={"start": A.LEFT, "middle": A.CENTER, "end": A.RIGHT}[anchor])
        buf = io.StringIO()
        doc.write(buf)
        return buf.getvalue().encode("utf-8")


def pdf(scenes: list[Scene], title: str = "") -> bytes:
    """All scenes in one PDF, each on a page of its own size."""
    from reportlab.pdfgen.canvas import Canvas
    buf = io.BytesIO()
    c = Canvas(buf)
    c.setTitle(title or "Geotechnik")
    for s in scenes:
        s.to_canvas(c)
    c.save()
    return buf.getvalue()


def spread(wanted: list[float], heights: list[float], top: float, bottom: float) -> list[float]:
    """Top edges for text blocks that want to start at ``wanted`` but must not overlap, kept between the limits."""
    out, y = [], top
    for w, h in zip(wanted, heights):
        y = max(w, y)
        out.append(y)
        y += h
    limit = bottom
    for i in range(len(out) - 1, -1, -1):
        out[i] = min(out[i], limit - heights[i])
        limit = out[i]
    return out


def nice_scale(real_m: float, paper_mm: float, scales=(10, 20, 25, 50, 75, 100, 150, 200, 250, 500, 750, 1000, 2000,
                                                       2500, 5000, 10000, 20000, 25000, 50000)) -> int:
    """The largest usual scale 1:n at which the length fits on the paper."""
    return next((n for n in scales if real_m * 1000 / n <= paper_mm), scales[-1])


def embed(target: Scene, source: Scene, x: float, y: float, k: float = 1.0) -> None:
    """Puts a scene on another one with its top left corner at x, y, scaled by k."""
    for op in source.ops:
        if op[0] == "poly":
            _, pts, fill, width, colour, dash, closed, layer = op
            target.poly([(x + px * k, y + py * k) for px, py in pts], fill, width * k, colour,
                        [d * k for d in dash] if dash else None, closed, layer)
        elif op[0] == "circle":
            _, cx, cy, r, fill, width, colour, layer = op
            target.circle(x + cx * k, y + cy * k, r * k, fill, width * k, colour, layer)
        else:
            _, tx, ty, text, size, bold, anchor, colour, rotate, layer = op
            target.text(x + tx * k, y + ty * k, text, size * k, bold, anchor, colour, rotate, layer)
