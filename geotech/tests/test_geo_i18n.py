"""Every text of the page has an English version with the same placeholders, and no entry is left over."""
import ast
import pathlib
import string

import geo
from geo import cpt, lab, model, params, series, soils
from geo.calc import consolidation, infiltration, pile
from geo.draw import calc_sheets, sheets
from geo import en, en_modules, trials
from geo.i18n import EN

ROOT = pathlib.Path(geo.__file__).parent


def _used() -> set[str]:
    out = set()
    for f in ROOT.rglob("*.py"):
        for n in ast.walk(ast.parse(f.read_text())):
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "t" and n.args:
                a = n.args[0]
                out |= {v.value for v in ([a.body, a.orelse] if isinstance(a, ast.IfExp) else [a]) if isinstance(v, ast.Constant)}
    return out


def _data() -> set[str]:
    from geo import benchmarks
    from geo.page import calc
    out = {k.name for k in soils.KINDS.values()} | {k.adjective for k in soils.KINDS.values()} | set(soils.STATES)
    out |= {g for g in soils.GRADES.values()} | set(calc.SITUATIONS.values()) | {pile.SOURCE, sheets.STANDARD}
    for d in (model.HOLE_KINDS, model.WATER_KINDS, model.WATER_STATUS, model.SAMPLE_KINDS):
        out |= set(d.values())
    out |= {lab.density_name(v) for v in (.1, .3, .5, .7, .9)} | {r["name"] for r in benchmarks.run()} | {"Ton", "Schluff", "Sand", "Kies"}
    out |= {name for name, _ in consolidation.PATTERNS.values()}
    out |= set(infiltration.KINDS.values()) | {name for name, _ in infiltration.METHODS.values()}
    out |= {name for name, _ in trials.KINDS.values()}
    for spec in trials.SPECS.values():  # labels that are not only symbols
        out |= {label for _, label, _ in spec.columns if label[0] not in "wρστ"} | {label for _, label, *_ in spec.singles}
    out |= {name for name, *_ in series.KINDS.values()} | set(cpt.NAMES.values())
    return out - {""}


def test_translations():
    want = _used() | _data()
    assert not sorted(want - set(EN)), "missing in en.py"
    assert not sorted(set(EN) - want), "not used any more"


def test_no_text_twice():
    assert not set(en.EN) & set(en_modules.EN)


def test_placeholders():
    def names(s):
        return sorted((f, spec) for _, f, spec, _ in string.Formatter().parse(s) if f)
    assert not [k for k, v in EN.items() if names(k) != names(v)]


def test_source_is_kept():
    assert params.SOURCE.startswith("EAU")
