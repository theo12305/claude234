"""Tabs that are drawn only while they are open (Streamlit's ``tab.open``), for the tabs full of charts: the results
and the further analysis. Without this every change of an input redraws all result charts in the hidden tab, about
half a second per change.

Streamlit forgets the value of a widget that is not drawn in a run (the report title, the years shown, ...). So the
keys of the widgets a lazy tab drew are remembered, and while the tab is closed their values are kept in the session
state; the widgets pick them up again when the tab opens."""
from __future__ import annotations

from contextlib import contextmanager

import streamlit as st

_KEYS = "lazy_tab_keys"  # tab name -> {widget key: True when its value can be kept}
# widgets whose value cannot be set through the session state (Streamlit raises): buttons, uploads
_NOT_SETTABLE = {"trigger_value", "string_trigger_value", "file_uploader_state_value", "chat_input_value"}


def is_open(tab) -> bool:
    """True when the tab is open, or when Streamlit does not say (then it is drawn as before)."""
    return getattr(tab, "open", None) is not False


def _settable(key: str) -> bool:
    """False for the widgets whose value Streamlit refuses to set (buttons, file uploads). Asks Streamlit's widget
    registry; when that is not available, only plain values (text, numbers, choices, ranges) are kept."""
    try:
        from streamlit.runtime.state.session_state_proxy import get_session_state
        state = get_session_state()._state
        meta = state._new_widget_state.widget_metadata.get(state._key_id_mapping.get(key))
        if meta is not None:
            return meta.value_type not in _NOT_SETTABLE
    except Exception:  # internals changed: fall back on the type of the value
        pass
    value = st.session_state.get(key)
    return isinstance(value, (str, int, float, tuple, list)) and not isinstance(value, bool)


@contextmanager
def drawn(name: str):
    """Around the drawing of a lazy tab's content: remembers which widgets it drew."""
    before = set(st.session_state.keys())
    yield
    known = st.session_state.setdefault(_KEYS, {}).setdefault(name, {})
    for key in set(st.session_state.keys()) - before - known.keys():
        known[key] = _settable(key)


def keep(name: str) -> None:
    """While a lazy tab is closed: keeps the values of its widgets for when it opens again."""
    for key, settable in st.session_state.get(_KEYS, {}).get(name, {}).items():
        if settable and key in st.session_state:
            st.session_state[key] = st.session_state[key]
