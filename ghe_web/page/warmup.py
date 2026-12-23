"""Warm-up after a restart: once per server process, a background thread sizes the project the page starts with
and the three Learn examples, so the first visitor after a reboot or a sleep gets them from the cache instead of
waiting for the g-functions (6 s for the start project, 9 s for the Learn quarter example).

``default_project.json`` is the start project exactly as the page writes it (the cache key); tests/test_speed.py
checks that it still matches the page. Rewrite it with:  PYTHONPATH=. python -m tools.default_project"""
from __future__ import annotations

import os
import pathlib
import threading

import streamlit as st

DEFAULT_PROJECT = pathlib.Path(__file__).with_name("default_project.json")


def start() -> None:
    """Starts the warm-up once per server process. The tests switch it off (GHE_WARM_UP=0, tests/conftest.py)."""
    if os.environ.get("GHE_WARM_UP", "1") != "0":
        _start()


@st.cache_resource(show_spinner=False)
def _start() -> threading.Thread:
    thread = threading.Thread(target=_run, name="ghe-warm-up", daemon=True)
    thread.start()
    return thread


def _run() -> None:
    from ghe_web.learn import page as learn_page
    from ghe_web.learn import projects
    from ghe_web.results.cache import cached_size
    jobs = [lambda: cached_size(DEFAULT_PROJECT.read_text(encoding="utf-8"))]
    jobs += [lambda key=p.key: learn_page._sized((key, ())) for p in projects.PROJECTS]
    for job in jobs:  # one after another, through the sizing queue: a visitor's sizing is never held up for long
        try:
            job()
        except Exception:  # a warm-up never breaks the page; the visitor's own run reports any error
            pass
