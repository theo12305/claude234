"""Writes ghe_web/page/default_project.json: the project the page starts with (borehole heat exchangers, nothing
changed), exactly as the page writes it, for the warm-up after a restart (ghe_web/page/warmup.py).
Run:  PYTHONPATH=. python -m tools.default_project"""
import os
import pathlib

from streamlit.testing.v1 import AppTest

from ghe_web.page.warmup import DEFAULT_PROJECT

APP = str(pathlib.Path(__file__).resolve().parents[1] / "app.py")


def page_default_project() -> str:
    os.environ["GHE_WARM_UP"] = "0"
    at = AppTest.from_file(APP, default_timeout=600)
    at.run()
    next(b for b in at.button if "Borehole" in b.label).click()
    at.run()
    at.session_state["calc_requested"] = True
    at.run()
    return at.session_state["result_json"]


if __name__ == "__main__":
    DEFAULT_PROJECT.write_text(page_default_project(), encoding="utf-8")
    print("written", DEFAULT_PROJECT)
