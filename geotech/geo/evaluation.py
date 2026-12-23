"""What the evaluations of laboratory and field trials share: the result with all steps, the input form and small helpers. No Streamlit."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from geo.calc.trace import Refusal, Trace
from geo.i18n import t


@dataclass
class Evaluation:
    lead: str
    answer: str
    values: list[tuple[str, str]]
    trace: Trace
    notes: list[str] = field(default_factory=list)
    apply: dict[str, float] = field(default_factory=dict)  # parameters for a unit
    figure: dict = field(default_factory=dict)             # what the drawing needs
    checks: list = field(default_factory=list)             # none; same shape as the results of the calculations


def full_rows(rows, columns: int, least: int) -> list[list[float]]:
    """The complete rows; a row with a gap is left out."""
    out = [r[:columns] for r in rows if len(r) >= columns and all(v is not None for v in r[:columns])]
    if len(out) < least:
        raise Refusal(t("Mindestens {n} vollständige Zeilen eingeben.", n=least))
    return out


def line(xy: list[tuple[float, float]]) -> tuple[float, float, float]:
    """Straight line by least squares: slope, intercept, coefficient of determination."""
    x, y = np.array(xy, float).T
    if np.ptp(x) < 1e-9:
        raise Refusal(t("Die Normalspannungen müssen sich unterscheiden."))
    m, b = np.polyfit(x, y, 1)
    rest, total = ((y - m * x - b) ** 2).sum(), ((y - y.mean()) ** 2).sum()
    return float(m), float(b), float(1 - rest / total) if total > 0 else 1.0


@dataclass
class Spec:
    """Input of a trial: columns (key, label, format) and single values (key, label, unit, default, digits)."""
    columns: tuple
    singles: tuple
    run: object
