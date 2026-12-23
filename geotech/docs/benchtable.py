"""The table of the page "Prüfung" and the list of limits, as the app shows them."""
from __future__ import annotations

import inspect
import re

from geo import benchmarks
from geo.i18n import num, t


def rows() -> list[list[str]]:
    return [[r["name"], num(r["want"], r["digits"]), num(r["got"], r["digits"]), num(r["off"], 1), r["source"]] for r in benchmarks.run()]


def limits() -> list[str]:
    """The lines under "Verfahren und Grenzen": read from the page, so that both say the same."""
    from geo.page import calc
    source = inspect.getsource(calc.verification_page).split("for line in (")[1]
    return [t("".join(re.findall(r'"((?:[^"\\]|\\.)*)"', part))) for part in re.findall(r't\(((?:\s*"(?:[^"\\]|\\.)*")+)\s*\)', source)]
