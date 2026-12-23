"""Drawings and results of the example project, taken from the app's own pages, for the readme. Runs every page once in Streamlit's test runner."""
from __future__ import annotations

import logging
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "tests")]

# module name of the state -> (tab index, module index) of the calculation page
PLACES = {"footing": (0, 0), "group": (0, 1), "time": (0, 2), "pile": (0, 3), "lateral": (0, 4), "beam": (0, 5), "pitwall": (1, 0), "underpin": (1, 1), "uplift": (1, 2), "heave": (1, 3),
          "dewatering": (1, 4), "slope": (2, 0), "wall": (2, 1), "infiltration": (3, 0)}


def collect(lang: str) -> tuple[dict, dict]:
    """Per module: the drawing, and the result object behind it."""
    logging.disable(logging.CRITICAL)
    import test_geo_pages as pages
    at = pages._open(lang)
    ui = sys.modules["geo.page.ui"]     # the start file loads the package afresh
    scenes, results, now = {}, {}, {}
    show = ui.show

    def shown(scene, *a, **k):
        scenes[now["key"]] = scene
        return show(scene, *a, **k)
    ui.show = shown
    for module in [m for n, m in list(sys.modules.items()) if n.startswith("geo.page.") and hasattr(m, "_outcome")]:
        def outcome(title, r, *a, _old=module._outcome, **k):
            results[now["key"]] = r
            return _old(title, r, *a, **k)
        module._outcome = outcome
    places = [p for p in pages._places(lang) if p[0] == "calc"]
    tabs = pages.CALC[lang]
    for key, (tab, mod) in PLACES.items():
        now["key"] = key
        place = next(p for p in places if p[1] == tabs[tab][0] and p[3] == tabs[tab][1][mod])
        pages._go(at, place, lang)
        if key == "slope":
            at.session_state[f"calc.{lang}"] = place[1]
            pages._button(at, "calculate")
    ui.show = show
    return scenes, results


if __name__ == "__main__":
    for language in ("de", "en"):
        s, r = collect(language)
        print(language, {k: (round(v.w), round(v.h)) for k, v in s.items()}, "missing", set(PLACES) - set(s))
        for k, v in r.items():
            print(k, [(c.name, round(c.mu, 2)) for c in v.checks], [getattr(v, "lead", ""), getattr(v, "answer", ""), getattr(v, "values", "")][:3])
