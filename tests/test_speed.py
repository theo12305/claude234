"""Speed and memory (ghe_web/core/gfunctions.py, ghe_web/page/lazy.py, ghe_web/__init__.py): kept g-functions give
the same lengths, GHEtool is imported without PyTorch, and the lazy result tabs keep their widget values."""
import copy
import pathlib
import subprocess
import sys
import threading
import time

import pytest
from streamlit.testing.v1 import AppTest

from ghe_web.core import gfunctions, model

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _exact_length(inputs):
    """The length with every g-function calculated (no interpolation between stored ones)."""
    borefield = model.build_borefield(inputs)
    gf = borefield.gfunction_calculation_object
    gf.store_previous_values = gf._store_previous_values_backup = False
    return borefield.size()


def test_kept_gfunctions_give_the_same_length():
    """GHEtool interpolates between g-functions it computed during a sizing, so a fresh sizing can be off by up
    to about 1 % depending on the lengths it tried; with kept g-functions the length stays as accurate."""
    inputs = model.default_inputs()
    gfunctions.clear()
    model.size(inputs)  # the store now holds this field
    changed = copy.deepcopy(inputs)
    changed["limits"].values["T_min"] += 1
    reused = model.size(changed).borehole_length
    gfunctions.clear()
    fresh = model.size(changed).borehole_length
    exact = _exact_length(changed)
    assert abs(reused - exact) <= max(abs(fresh - exact), 0.005 * exact)


def test_another_field_does_not_use_the_kept_gfunctions():
    inputs = model.default_inputs()
    gfunctions.clear()
    model.size(inputs)
    wider = copy.deepcopy(inputs)
    wider["borefield"].values["B_1"] = wider["borefield"].values["B_2"] = 9.0
    reused = model.size(wider).borehole_length
    gfunctions.clear()
    assert reused == pytest.approx(model.size(wider).borehole_length, rel=1e-9)


def test_sizings_run_one_after_another():
    inputs = model.default_inputs()
    running, most = [0], [0]
    original = model._size

    def counting(*args):
        running[0] += 1
        most[0] = max(most[0], running[0])
        time.sleep(0.05)
        try:
            return original(*args)
        finally:
            running[0] -= 1

    model._size = counting
    try:
        threads = [threading.Thread(target=model.size, args=(inputs,)) for _ in range(3)]
        [th.start() for th in threads]
        [th.join() for th in threads]
    finally:
        model._size = original
    assert most[0] == 1


def test_ghetool_is_imported_without_pytorch():
    code = "import sys, ghe_web.core.model, GHEtool; print('torch' in sys.modules)"
    out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "False"


@pytest.mark.slow
def test_result_widgets_keep_their_values_while_the_tab_is_closed():
    at = AppTest.from_file(str(ROOT / "app.py"), default_timeout=600)
    at.run()
    next(b for b in at.button if "Borehole" in b.label).click()
    at.run()
    at.session_state["calc_requested"] = True
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    at.text_input(key="rep_author").input("Theo").run()
    results = at.session_state["step"]
    at.session_state["step"] = next(tab.label for tab in at.tabs if tab.label != results)
    at.run()
    at.run()  # two runs with the results closed: Streamlit would have forgotten the value by now
    assert all(w.key != "rep_author" for w in at.text_input)  # not drawn while closed
    at.session_state["step"] = results
    at.run()
    assert not at.exception, [e.value for e in at.exception]
    assert at.text_input(key="rep_author").value == "Theo"


@pytest.mark.slow
def test_warm_up_project_is_the_page_start_project():
    """The warm-up sizes ghe_web/page/default_project.json; it must be what the page sizes first (the cache key).
    If this fails, rewrite the file:  PYTHONPATH=. python -m tools.default_project"""
    from ghe_web.page.warmup import DEFAULT_PROJECT
    from tools.default_project import page_default_project
    assert page_default_project() == DEFAULT_PROJECT.read_text(encoding="utf-8")


def test_quick_trial_check_agrees_with_the_sizing():
    """The search for the number of boreholes tests each field at the maximum length instead of sizing it."""
    inputs = model.default_inputs()
    length = model.size(inputs).borehole_length
    assert model.fits_at_length(inputs, length * 1.03)
    assert not model.fits_at_length(inputs, length * 0.97)
