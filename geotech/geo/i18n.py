"""Languages. The German text is the key: ``t("Bohrung")``. English texts are in ``en.py`` and ``en_modules.py``; a text without an entry
stays German. Values are keywords and get the number format of the language: ``t("{x:.2f} m", x=1.5)`` -> "1,50 m".
"""
from __future__ import annotations

import contextvars
import string

from geo.en import EN as _BASE
from geo.en_modules import EN as _MODULES

EN = {**_BASE, **_MODULES}

LANGUAGES = {"de": "Deutsch", "en": "English"}
_current: contextvars.ContextVar[str] = contextvars.ContextVar("geo_language", default="de")
_SWAP = str.maketrans({",": ".", ".": ","})


def set_language(code: str | None) -> str:
    code = code if code in LANGUAGES else "de"
    _current.set(code)
    return code


def language() -> str:
    return _current.get()


class _Formatter(string.Formatter):
    def format_field(self, value, spec):
        text = super().format_field(value, spec)
        if isinstance(value, float) and text.startswith("-") and not text.strip("-0.,"):
            text = text[1:]  # no "-0,00"
        if language() == "de" and isinstance(value, (int, float)) and not isinstance(value, bool):
            text = text.translate(_SWAP)
        return text


_FORMATTER = _Formatter()


def t(text: str, /, **values) -> str:
    out = EN.get(text, text) if language() == "en" else text
    return _FORMATTER.format(out, **values) if values else out


def num(value: float | None, digits: int = 2) -> str:
    """A number in the format of the language; an en dash for a missing value."""
    if value is None:
        return "–"
    return _FORMATTER.format("{v:.%df}" % digits, v=float(value))
