"""G-functions kept between sizings, and one sizing at a time.

Most of a sizing is spent on g-functions (pygfunction), and they depend only on the borefield geometry, the ground's
thermal diffusivity and the borehole length, not on the loads, the fluid limits or the heat pump. GHEtool already
keeps the g-functions it computed during one sizing and interpolates between them (within 0.25 % of the length). This
module hands those stored g-functions on to the next sizing of the same borefield, so changing a load or a limit
re-sizes in a fraction of the time. GHEtool itself checks that the geometry and the diffusivity match and recalculates
when they do not, so a stored set can never be used for another field.

GHEtool's interpolation tolerance applies as before: a sizing can come out up to about 1 % different depending on
which lengths it had g-functions for (tests/test_speed.py compares with a sizing that calculates every g-function).

Sizings run one after another (``LOCK``): they are pure Python and numpy under the GIL, so three at once each take as
long as all three in a row, while a queue gives the first visitor the result after one sizing.
"""
from __future__ import annotations

import threading
from collections import OrderedDict

import numpy as np

LOCK = threading.RLock()  # re-entrant: a sizing may call another one (for example the analyses)
MAX_FIELDS = 12  # borefields remembered (a few hundred kB each)
_DATA = ("borefield", "alpha", "borehole_length_array", "time_array", "previous_gfunctions")
_store: OrderedDict[tuple, dict] = OrderedDict()


def _key(borefield) -> tuple | None:
    """What the g-functions of a borefield depend on, apart from the length and the diffusivity (which GHEtool
    checks itself). None when GHEtool does not store g-functions for this field (boreholes of unequal length)."""
    gf = borefield.gfunction_calculation_object
    field = getattr(borefield, "borefield", None)
    if field is None or not gf.store_previous_values or getattr(borefield, "custom_gfunction", None) is not None:
        return None
    arrays = tuple(np.round(np.asarray(getattr(field, name), dtype=float), 6).tobytes()
                   for name in ("x", "y", "D", "r_b", "tilt", "orientation"))
    return arrays + (repr(sorted(gf.options.items())), type(gf).__name__)


def reuse(borefield) -> None:
    """Gives the borefield the g-functions stored for the same field, if there are any."""
    key = _key(borefield)
    if key is None or key not in _store:
        return
    _store.move_to_end(key)
    gf = borefield.gfunction_calculation_object
    for name, value in _store[key].items():
        setattr(gf, name, value.copy() if isinstance(value, np.ndarray) else value)


def keep(borefield) -> None:
    """Stores the g-functions the borefield has computed, for the next sizing of the same field."""
    key = _key(borefield)
    gf = borefield.gfunction_calculation_object
    if key is None or not np.size(gf.borehole_length_array):
        return
    _store[key] = {name: (np.copy(getattr(gf, name)) if isinstance(getattr(gf, name), np.ndarray)
                          else getattr(gf, name)) for name in _DATA}
    _store.move_to_end(key)
    while len(_store) > MAX_FIELDS:
        _store.popitem(last=False)


def clear() -> None:
    _store.clear()
