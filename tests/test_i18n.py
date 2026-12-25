"""Every text on the page, in the reports and in the input definitions has a German translation, with the same
placeholders, and the language switch changes numbers and words."""
import ast
import pathlib
import string

import pytest

from ghe_web import i18n
from ghe_web.charts import input_drawings, palette
from ghe_web.core import analysis, catalog, model
from ghe_web.downloads import pdf_report
from ghe_web.i18n import fmt, t
from ghe_web.inputs import registry as input_registry
from ghe_web import learn  # noqa: F401 (registers the German of Learn mode)
from ghe_web import strata  # noqa: F401 (registers the German of the ground layers panel)
from ghe_web.district import network as district_network
from ghe_web.district import page as district_page
from ghe_web.materials import page as materials_page
from ghe_web.materials import quantities as materials
from ghe_web.page import guidance
from ghe_web.results import registry as results_registry

DE = i18n.table("de")  # i18n/de.py and the de.py of the feature packages
from ghe_web.siteplan import page as siteplan_page  # noqa: E402
from ghe_web.siteplan import states  # noqa: E402
from ghe_web.strata import rocks, sources  # noqa: E402
from ghe_web.wells import page as wells_page  # noqa: E402
from ghe_web.wells import plots as wells_plots  # noqa: E402
from ghe_web.wells import sources as wells_sources  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parents[1]


def _literal_calls() -> set[str]:
    """First arguments of t(...) / i18n.t(...) / translate(...) that are plain strings, in all source files."""
    found = set()
    for path in [ROOT / "app.py", *(ROOT / "ghe_web").rglob("*.py")]:
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Call) or not node.args:
                continue
            name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
            if name in ("t", "translate") and isinstance(node.args[0], ast.Constant) \
                    and isinstance(node.args[0].value, str):
                found.add(node.args[0].value)
    return found


def _app_tables() -> set[str]:
    """Dictionaries of labels in the page parts and the result views (tabs, chart choices, ...) translated with t()."""
    texts = set()
    files = [ROOT / "app.py", *(ROOT / "ghe_web" / "page").rglob("*.py"), *(ROOT / "ghe_web" / "results").rglob("*.py")]
    for path in files:
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Dict) and node.targets[0].id.isupper():
                texts |= {v.value for v in node.value.values if isinstance(v, ast.Constant) and isinstance(v.value, str)}
    texts |= {v.title for v in results_registry.all_views()}
    from ghe_web.results import sheet
    texts |= {title for parts in sheet.PARTS.values() for _, title, _ in parts}
    return texts


def _registry_texts() -> set[str]:
    texts = set()
    for section in input_registry.sections():
        texts |= {section.label, section.help}
        for variant in section.variants:
            texts |= {variant.label, variant.help}
            for p in variant.properties:
                texts |= {p.label, p.help, p.unit}
                texts |= {o for o in p.options if isinstance(o, str)}
            for group in variant.presets:
                texts |= {group.label, group.help, *group.options}
    return texts


def _data_texts() -> set[str]:
    """Names that come from data tables or result columns and are translated where they are shown."""
    texts = set(rocks.NAMES) | set(catalog.FLUIDS) | set(catalog.MONTHLY_PROFILES)
    texts |= {s.border_note for s in states.STATES} | set(sources.EPSG_CHOICES) | set(sources.LOG_SERVICES.values())
    texts |= {s.label for s in sources.POINT_SERVICES.values()} | {s.link_note for s in sources.POINT_SERVICES.values()}
    texts |= {note for _, _, note in sources.PORTALS.values()}
    texts |= set(siteplan_page.HOW.values())
    texts |= set(analysis.OBJECTIVES.values()) | set(pdf_report.METHOD.values())
    texts |= {title for title, _ in input_drawings.DRAWINGS.values()} | set(palette.SERIES_COLORS)
    texts |= {"Ground conductivity ±15 %", "Ground temperature ±1 K", "Building load ±10 %",
              "Grout conductivity ±25 %", "Borehole resistance ±15 %"}  # analysis.sensitivity
    texts |= {"L-shape", "U-shape", "Box", "Rectangle", "Staggered", "Layout", "Boreholes", "Grid", "Spacing [m]",
              "Length each [m]", "Total length [m]"}  # analysis.optimise_layout
    texts |= {"Variant", "Lowest temp. [°C]", "Highest temp. [°C]", "Rb [m·K/W]"}  # kept variants in results/views/analysis.py
    texts |= {"heating", "cooling", "cadastre", "OpenStreetMap", "Parcel", "State", "quick", "normal", "thorough",
              "outside-in rows", "nothing fits", "hexagonal grid at {angle}", "square grid at {angle}",
              "extrapolated", "geological map", "assumed", "entered", "above groundwater"}
    texts |= {f"{what} [MWh]" for what in ("Heating demand", "Cooling demand", "Hot water demand", "Electricity heating",
                                          "Electricity cooling", "Electricity hot water")}  # model.heat_pump_table
    texts |= {"Year", "SPF heating", "SEER"}
    for who in ("Building", "Ground", "External"):
        for kind in ("heating", "cooling"):
            texts.add(f"{who} {kind} [MWh]")
    texts |= {"Month", "Heating demand", "Cooling demand", "Ground extraction", "Ground injection"}
    texts |= {s.source for s in guidance.TYPICAL.values()} | {"VDI 4640 for {rock}", "yearly mean in Germany"}
    texts |= {x for _, label, text in guidance.HEAT_SOURCES.values() for x in (label, text)}
    texts |= set(wells_page.VIEWS.values()) | set(wells_plots.COMPASS) | {"problem", "warning", "fine"}
    texts |= {text for topic, method, _ in wells_sources.SOURCES for text in (topic, method)}
    for prop in district_network.PROPERTIES:  # district heating inputs
        texts |= {prop.label, prop.help, prop.unit, *(o for o in prop.options if isinstance(o, str))}
    texts |= set(district_page.COLUMNS.values()) | set(district_page.LINES.values()) | {district_page.STEP_LABEL}
    texts |= set(materials_page.TOOLS.values()) | set(materials.MANIFOLD_MODES.values()) | {"Parcel", "Building"}
    texts |= {"Drilling", "Borehole heat exchangers", "Grouting", "Horizontal piping", "Heat transfer fluid",
              "Tests and documentation", "pcs", "m", "m³", "l", "kg", "LS"}  # groups and units of the material list
    texts |= {x for label, unit in analysis.SWEEP_INPUTS.values() for x in (label, unit)}  # "Vary one input"
    from ghe_web.learn import page as learn_page
    texts |= set(learn_page.TABS.values()) | set(learn_page.STUDIES.values())  # Learn mode
    return texts


def english_texts() -> set[str]:
    return {x for x in _literal_calls() | _app_tables() | _registry_texts() | _data_texts() if x and x.strip()}


def _fields(text: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(text) if name}


def test_everything_is_translated():
    missing = sorted(english_texts() - set(DE))
    assert not missing, "No German translation for:\n" + "\n".join(missing)


def test_placeholders_match():
    wrong = [en for en, de in DE.items() if _fields(en) != _fields(de)]
    assert not wrong, wrong


def test_no_unused_translations():
    unused = sorted(set(DE) - english_texts())
    assert not unused, "Translations that are no longer used:\n" + "\n".join(unused)


def test_number_format_follows_the_language():
    assert fmt("{x:,.1f} m", x=1234.56) == "1,234.6 m"
    with i18n.using("de"):
        assert fmt("{x:,.1f} m", x=1234.56) == "1.234,6 m"
        assert t("{n} boreholes", n=12) == "12 Sonden"
        assert t("Not a known text") == "Not a known text"
        assert i18n.months()[2] == "Mär"
    assert t("{n} boreholes", n=12) == "12 boreholes"


@pytest.mark.parametrize("code", list(i18n.LANGUAGES))
def test_validation_messages_in_both_languages(code):
    inputs = model.default_inputs()
    inputs["limits"].values["T_max"] = -5.0
    with i18n.using(code):
        errors = model.validate(inputs)
    assert errors["limits"]
    if code == "de":
        assert "Fluidtemperatur" in " ".join(errors["limits"])


def test_project_file_keeps_the_language():
    text = model.to_json(model.default_inputs(), "Test", language="de")
    assert model.saved_language(text) == "de"
    assert model.from_json(text)[0] == "Test"
    assert model.saved_language(model.to_json(model.default_inputs())) is None
