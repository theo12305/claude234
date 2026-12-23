"""Look and small parts shared by the pages. The colours and the app bar follow GHEtool & Co."""
from __future__ import annotations

import html

import streamlit as st

from geo.draw.scene import Scene
from geo.i18n import num, t
from geo.model import Project

PALETTE = {
    "light": {"card": "#ffffff", "line": "#e2e8f0", "muted": "#64748b", "bar": "#13294b", "bar_text": "#e2e8f0",
              "accent": "#0e7490", "answer": "linear-gradient(90deg,#ecfeff 0%,#ffffff 70%)",
              "shadow": "0 1px 3px rgba(15,23,42,.08),0 4px 14px rgba(15,23,42,.05)"},
    "dark": {"card": "#162133", "line": "#2b3a52", "muted": "#94a3b8", "bar": "#16294a", "bar_text": "#e2e8f0",
             "accent": "#22a3c4", "answer": "linear-gradient(90deg,#123040 0%,#162133 70%)",
             "shadow": "0 1px 3px rgba(0,0,0,.4)"},
}


def dark() -> bool:
    try:
        return st.context.theme.type == "dark"
    except Exception:
        return False


def css() -> None:
    c = PALETTE["dark" if dark() else "light"]
    st.html(f"""<style>
:root {{--card:{c['card']};--line:{c['line']};--muted:{c['muted']};--accent:{c['accent']};--bar:{c['bar']};
  --bar-text:{c['bar_text']};--answer:{c['answer']};--shadow:{c['shadow']};}}
.block-container {{padding-top: 4.6rem; padding-bottom: 4rem; max-width: 2400px;
  padding-left: clamp(1rem, 2.5vw, 3.5rem); padding-right: clamp(1rem, 2.5vw, 3.5rem);}}
h1, h2, h3, h4, h5 {{letter-spacing: -0.01em;}}
.st-key-appbar {{background: var(--bar); color: var(--bar-text); border-radius: 16px; padding: 12px 18px; margin-bottom: 4px;
  gap: 10px;}}
.st-key-appbar p, .st-key-appbar label {{color: var(--bar-text) !important;}}
.st-key-appbar button {{background: rgba(255,255,255,.06); color: var(--bar-text); border-color: rgba(255,255,255,.22);}}
.st-key-appbar button:hover {{border-color: #fff; color: #fff;}}
.st-key-appbar button[data-selected="true"] {{background: #fff !important; color: #13294b !important;
  border-color: #fff !important;}}
.st-key-appbar button[data-selected="true"] p {{color: #13294b !important; font-weight: 600;}}
.logo {{flex: none; width: 38px; height: 38px; border-radius: 10px; overflow: hidden; display: flex; flex-direction: column;}}
.logo i {{display: block; flex: 1;}}
.logo i:nth-child(1) {{background: #b39152; flex: .5;}} .logo i:nth-child(2) {{background: #f5a94a;}}
.logo i:nth-child(3) {{background: #9a76b5;}} .logo i:nth-child(4) {{background: #f7e463;}}
.appbrand {{display: flex; align-items: center; gap: 12px; min-width: 0;}}
.appbrand .n {{font-weight: 700; font-size: 1.15rem; line-height: 1.2; color: #fff;}}
.appbrand .s {{font-size: .85rem; color: #94a3b8; line-height: 1.2;}}
[role="tab"] {{padding: 6px 12px; border-radius: 10px 10px 0 0;}}
[role="tab"][aria-selected="true"] {{background: color-mix(in srgb, var(--accent) 9%, transparent);}}
.sheet {{background: #fff; border: 1px solid var(--line); border-radius: 12px; padding: 8px; display: flex;
  justify-content: center; box-shadow: var(--shadow);}}
.sheet img {{display: block;}}
.answer {{display: flex; align-items: center; gap: 22px; background: var(--answer); border: 1px solid var(--line);
  border-radius: 16px; padding: 16px 22px; box-shadow: var(--shadow); margin-bottom: 10px;}}
.answer .mark {{flex: none; width: 58px; height: 58px; border-radius: 50%; display: grid; place-items: center;
  font-size: 30px; color: #fff; font-weight: 700;}}
.answer .mark.ok {{background: #16a34a;}} .answer .mark.bad {{background: #dc2626;}} .answer .mark.warn {{background: #d97706;}}
.answer .lead {{font-size: .85rem; color: var(--muted);}}
.answer .big {{font-size: 1.7rem; font-weight: 800; line-height: 1.15; margin: 2px 0;}}
.checks {{width: 100%; border-collapse: collapse; font-size: .92rem; margin-bottom: 8px;}}
.checks td, .checks th {{padding: 6px 8px; border-bottom: 1px solid var(--line); text-align: left; vertical-align: top;}}
.checks td.r {{text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap;}}
.checks .d {{color: var(--muted); font-size: .82rem;}} .checks tr.h td {{font-weight: 650; padding-top: 14px;}}
.meter {{width: 110px; height: 8px; border-radius: 4px; background: var(--line); overflow: hidden; display: inline-block;}}
.meter i {{display: block; height: 8px;}}
.ok-t {{color: #16a34a; font-weight: 600;}} .bad-t {{color: #dc2626; font-weight: 600;}}
.start h2 {{text-align: center; font-size: 2rem; margin: 18px 0 4px;}}
.start p {{text-align: center; color: var(--muted); max-width: 720px; margin: 0 auto 14px;}}
@media (max-width: 640px) {{.appbrand .s {{display: none;}} .answer {{padding: 12px; gap: 12px;}}
  .answer .big {{font-size: 1.3rem;}} .meter {{display: none;}}}}
</style>""")


def project() -> Project:
    return st.session_state.project


def gen() -> str:
    """Prefix of all widget keys: a new project gets new widgets."""
    return f"p{st.session_state.get('gen', 0)}"


def load(p: Project) -> None:
    st.session_state.project = p
    st.session_state.gen = st.session_state.get("gen", 0) + 1


def bump(name: str) -> None:
    """New widgets for the table ``name``: after the app itself changed the data shown in it."""
    revs = st.session_state.setdefault("revs", {})
    revs[name] = revs.get(name, 0) + 1


def key(name: str) -> str:
    return f"{gen()}.{name}.{st.session_state.get('revs', {}).get(name, 0)}"


def table(name: str, base, **kwargs):
    """A data editor whose base table stays the same while it is on screen. Feeding the edited rows back as the new base
    makes Streamlit lose edits, so ``base`` (a function) is called only when the editor appears."""
    k = key(name)
    store = st.session_state.setdefault("tables", {})
    if k not in st.session_state or k not in store:
        for old in [o for o in store if o.rsplit(".", 1)[0] == k.rsplit(".", 1)[0]]:
            del store[old]
        store[k] = base()
    return st.data_editor(store[k], key=k, hide_index=True, width="stretch", placeholder="", **kwargs)


def field(d: dict, name: str, label: str, default: float | None, unit: str = "", low: float | None = 0.0,
          high: float | None = None, step: float = .1, digits: int = 2, help: str | None = None, scope: str = "") -> float | None:
    """A number input that keeps its value in the project (``d``), also while it is not on screen."""
    value = d.get(name, default)
    d[name] = st.number_input(f"{label} [{unit}]" if unit else label, value=None if value is None else float(value),
                              min_value=None if low is None else float(low), max_value=None if high is None else float(high), step=float(step), format=f"%.{digits}f", help=help,
                              key=f"{gen()}.{scope}.{name}")
    return d[name]


def choice(d: dict, name: str, label: str, options: list, default, names=None, help: str | None = None, scope: str = "",
           horizontal: bool = False):
    value = d.get(name, default)
    if value not in options:
        value = default if default in options else options[0]
    show = (lambda o: names[o]) if isinstance(names, dict) else names or str
    fn = st.segmented_control if horizontal else st.selectbox
    extra = {"default": value, "required": True} if horizontal else {"index": options.index(value)}
    d[name] = fn(label, options, format_func=show, help=help, key=f"{gen()}.{scope}.{name}", **extra)
    return d[name]


def switch(d: dict, name: str, label: str, default: bool, help: str | None = None, scope: str = "") -> bool:
    d[name] = st.checkbox(label, bool(d.get(name, default)), help=help, key=f"{gen()}.{scope}.{name}")
    return d[name]


def show(s: Scene) -> None:
    st.html(s.img())


def downloads(s: Scene, name: str, k: str, dxf: bool = True) -> None:
    """Buttons under a drawing. The files are made when a button is pressed."""
    with st.container(horizontal=True, gap="small"):
        st.download_button("PDF", s.pdf, f"{name}.pdf", "application/pdf", key=f"{k}.pdf", icon=":material/picture_as_pdf:",
                           on_click="ignore")
        st.download_button("SVG", lambda: s.svg().encode(), f"{name}.svg", "image/svg+xml", key=f"{k}.svg",
                           icon=":material/image:", on_click="ignore")
        if dxf:
            st.download_button("DXF", s.dxf, f"{name}.dxf", "image/vnd.dxf", key=f"{k}.dxf",
                               icon=":material/architecture:", on_click="ignore",
                               help=t("Zeichnung in Papiermillimetern mit Ebenen, zum Beispiel für AutoCAD"))


def filename(text: str) -> str:
    keep = "".join(c if c.isalnum() or c in "-_" else "_" for c in text)
    return keep.strip("_") or "geotechnik"


def answer(ok: bool, lead: str, big: str, warn: bool = False) -> None:
    kind = "bad" if not ok else "warn" if warn else "ok"
    st.html(f"<div class='answer'><div class='mark {kind}'>{'✕' if not ok else '!' if warn else '✓'}</div><div>"
            f"<div class='lead'>{html.escape(lead)}</div><div class='big'>{html.escape(big)}</div></div></div>")


def checks(items) -> None:
    rows = ""
    for c in items:
        colour = "#dc2626" if c.mu > 1 else "#d97706" if c.mu > .95 else "#16a34a"
        mu = num(c.mu, 2) if c.mu < 90 else "> 1"
        rows += (f"<tr><td>{html.escape(c.name)}<div class='d'>{html.escape(c.detail)}</div></td><td><span class='meter'>"
                 f"<i style='width:{min(100, c.mu * 100):.0f}%;background:{colour}'></i></span></td><td class='r'>{mu}</td>"
                 f"<td class='{'ok-t' if c.ok else 'bad-t'}'>{t('erfüllt') if c.ok else t('nicht erfüllt')}</td></tr>")
    st.html(f"<table class='checks'><tr><th>{t('Nachweis')}</th><th></th><th style='text-align:right'>μ</th><th></th></tr>"
            f"{rows}</table>")


def steps(trace) -> None:
    rows = ""
    for s in trace.steps:
        if not s.formula and not s.value:
            rows += f"<tr class='h'><td colspan='3'>{html.escape(s.label)}</td></tr>"
        else:
            rows += (f"<tr><td>{html.escape(s.label)}</td><td class='d'>{html.escape(s.formula)}</td>"
                     f"<td class='r'>{html.escape(s.value)}</td></tr>")
    st.html(f"<table class='checks'>{rows}</table>")
