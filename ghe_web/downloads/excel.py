"""Results export: an Excel workbook with every table, and a zip with workbook, PDF report and project file."""
from __future__ import annotations

import io
import re
import zipfile

import pandas as pd

from ghe_web import i18n
from ghe_web.core import analysis, model
from ghe_web.downloads import pdf_report
from ghe_web.downloads.pdf_report import METHOD
from ghe_web.i18n import t
from ghe_web.inputs import SectionInput
from ghe_web.inputs import registry as input_registry


_NUMBER = re.compile(r"^([+-]?\d[\d.,]*)(?:\s*(\S.*))?$")


def split_value(text: str) -> tuple[object, str]:
    """A formatted key result as (number, unit), e.g. "325.7 m" -> (325.7, "m"), "1.234,5 MWh" (German) ->
    (1234.5, "MWh"), so the workbook holds numbers that can be calculated with. Other text stays as it is."""
    match = _NUMBER.match(text.strip())
    unit = (match.group(2) or "") if match else ""
    if not match or any(c.isdigit() for c in unit):
        return text, ""
    number = match.group(1)
    thousands, decimal = (".", ",") if i18n.language() == "de" else (",", ".")
    try:
        value = float(number.replace(thousands, "").replace(decimal, "."))
    except ValueError:
        return text, ""
    return (int(value) if value.is_integer() and decimal not in number else value), unit


def summary_table(result: model.SizingResult, inputs: dict[str, SectionInput], name: str = "") -> pd.DataFrame:
    """The answer and the key results, numbers in their own column next to the unit."""
    key = analysis.key_results(result, inputs)
    project, field = t("Project"), t("Borefield")
    rows = [(project, t("Name"), name.strip() or "-", "", ""),
            (project, t("Date"), pdf_report._today(), "", ""),
            (project, t("Calculation"), t(METHOD[result.sizing_method]), "", ""),
            (field, t("Borehole length"), round(float(result.borehole_length), 2), "m", ""),
            (field, t("Number of boreholes"), int(result.number_of_boreholes), "", ""),
            (field, t("Total borehole length"), round(float(result.total_length), 1), "m", "")]
    rows += [(group, label, *split_value(value), note) for group, (label, value, note) in zip(key.groups, key.rows)]
    rows += [(t("Warning"), "", w, "", "") for w in key.warnings]
    return pd.DataFrame(rows, columns=[t("Group"), t("Item"), t("Value"), t("Unit"), t("Note")])


def inputs_table(inputs: dict[str, SectionInput], sized: bool = False) -> pd.DataFrame:
    """One row per scalar input. Tables (monthly loads, positions, hourly profiles) get their own sheets.
    ``sized``: the borehole length is the one the sizing found (``model.as_sized``)."""
    rows = []
    for section in input_registry.sections(model.system(inputs)):
        chosen = inputs.get(section.key)
        if chosen is None:
            continue
        variant = section.variant(chosen.variant)
        label = t(section.label)
        rows.append((label, t("Type"), t(variant.label), ""))
        for p in variant.properties:
            if p.kind in ("monthly", "points", "hourly"):
                continue
            if p.kind == "layers":
                layers = chosen.values.get(p.key) or {}
                rows.append((label, t(p.label), t("{n} layers, used in the calculation", n=len(layers.get("rows") or ()))
                             if layers.get("use") else t("{n} layers, not used", n=len(layers.get("rows") or ())), ""))
                continue
            value = chosen.values.get(p.key)
            if isinstance(value, bool):
                value = t("yes") if value else t("no")
            elif isinstance(value, str):
                value = t(value)
            name = t("Borehole length (sized)") if sized and (section.key, p.key) == ("borefield", "H") else t(p.label)
            rows.append((label, name, value, t(p.unit)))
    return pd.DataFrame(rows, columns=[t("Section"), t("Input"), t("Value"), t("Unit")])


def _table_inputs(inputs: dict[str, SectionInput]) -> dict[str, pd.DataFrame]:
    sheets = {}
    for section in input_registry.sections(model.system(inputs)):
        chosen = inputs.get(section.key)
        if chosen is None:
            continue
        variant = section.variant(chosen.variant)
        monthly = {f"{t(p.label)} [{p.unit}]": chosen.values[p.key] for p in variant.properties if p.kind == "monthly"}
        if monthly:
            sheets[t("Input {section}", section=t(section.label))[:31]] = pd.DataFrame(
                monthly, index=pd.Index(i18n.months(), name=t("Month")))
        for p in variant.properties:
            if p.kind == "points":
                sheets[t("Input borehole positions")[:31]] = pd.DataFrame(
                    list(chosen.values[p.key]), columns=["x [m]", "y [m]"],
                    index=pd.RangeIndex(1, len(chosen.values[p.key]) + 1, name=t("Borehole")))
            elif p.kind == "layers" and (chosen.values[p.key] or {}).get("rows"):
                sheets[t("Input ground layers")[:31]] = layer_table(chosen.values[p.key]["rows"])
            elif p.kind == "hourly":
                prof = chosen.values[p.key]
                sheets[t("Input hourly demand")[:31]] = pd.DataFrame(
                    {t("Heating [kW]"): prof["heating"], t("Cooling [kW]"): prof["cooling"]},
                    index=pd.RangeIndex(1, len(prof["heating"]) + 1, name=t("Hour")))
    return sheets


def layer_table(rows) -> pd.DataFrame:
    return pd.DataFrame([{t("From [m]"): r["top"], t("To [m]"): r["bottom"], t("Rock"): t(r.get("rock", "")),
                          t("Thermal conductivity [W/(m·K)]"): r["k_s"],
                          t("Volumetric heat capacity [MJ/(m³·K)]"): r["C"],
                          t("Confidence"): r.get("confidence"), t("Basis"): basis(r.get("basis", ""))} for r in rows],
                        index=pd.RangeIndex(1, len(rows) + 1, name=t("Layer")))


def basis(text: str) -> str:
    """Where a layer comes from ("4 logs, above groundwater"), in the current language."""
    from ghe_web.strata.predict import describe_basis
    return describe_basis(text)


def monthly_temperatures(result: model.SizingResult) -> pd.DataFrame:
    table = result.temperatures.reset_index(drop=True)
    names = [c for c in table.columns]
    table.insert(0, t("Month"), [i18n.month(i % 12) for i in range(len(table))])
    table.insert(0, t("Year"), [i // 12 + 1 for i in range(len(table))])
    return table.rename(columns={c: f"{t(c)} [°C]" for c in names})


def excel_workbook(result: model.SizingResult, inputs: dict[str, SectionInput], name: str = "",
                   extra: dict[str, pd.DataFrame] | None = None) -> bytes:
    """All results in one workbook: summary, inputs, monthly/yearly/hourly tables and any extra analysis."""
    shown = model.as_sized(result, inputs)
    sheets: dict[str, tuple[pd.DataFrame, bool]] = {  # name: (table, write the index)
        t("Summary"): (summary_table(result, inputs, name), False),
        t("Inputs"): (inputs_table(shown, sized=shown is not inputs), False),
    }
    sheets.update({k: (v, True) for k, v in _table_inputs(inputs).items()})
    sheets[t("Monthly temperatures")[:31]] = (monthly_temperatures(result), False)
    extremes = analysis.yearly_extremes(result).rename(columns={
        "Year": t("Year"), "Lowest": t("Lowest [°C]"), "Highest": t("Highest [°C]")})
    sheets[t("Yearly min-max")[:31]] = (extremes, False)
    energy = analysis.monthly_ground_energy(result)
    energy["Month"] = list(i18n.months())
    energy = energy.rename(columns={"Month": t("Month"), "Extraction": t("Extraction [MWh]"),
                                    "Injection": t("Injection [MWh]")})
    sheets[t("Ground energy")[:31]] = (energy, False)
    if result.heat_pump is not None:
        sheets[t("Heat pump")[:31]] = (result.heat_pump.round(3).rename(columns=t), False)
    if result.hourly_temperatures is not None:
        hourly = result.hourly_temperatures.round(3).rename(columns=lambda c: f"{t(c)} [°C]")
        hourly.index.name = t("Hour")
        sheets[t("Hourly temperatures")[:31]] = (hourly, True)
    for title, table in (extra or {}).items():
        if table is not None and len(table):
            sheets[title[:31]] = (table, False)

    return _workbook(sheets)


def tables_workbook(tables: dict[str, pd.DataFrame]) -> bytes:
    """A workbook with one sheet per table, e.g. the material list on its own."""
    return _workbook({title[:31]: (table, False) for title, table in tables.items()})


def _workbook(sheets: dict[str, tuple[pd.DataFrame, bool]]) -> bytes:
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        for title, (table, index) in sheets.items():
            table.to_excel(writer, sheet_name=title, index=index)
            ws = writer.sheets[title]
            ws.freeze_panes = "A2"
            for col in ws.columns:  # rough auto width from the first 200 rows
                width = max(len(str(c.value)) if c.value is not None else 0 for c in col[:200])
                ws.column_dimensions[col[0].column_letter].width = min(max(10, width + 2), 70)
    return buf.getvalue()


def zip_bundle(result: model.SizingResult, inputs: dict[str, SectionInput], name: str = "",
               extra: dict[str, pd.DataFrame] | None = None, report_options: pdf_report.ReportOptions | None = None,
               report_extras: dict | None = None, project_text: str | None = None) -> bytes:
    """Workbook, PDF report and the project file, so a design can be archived or shared in one file.
    ``project_text``: the project file as "Save project" writes it (with language, mode and view settings);
    without it the file holds the inputs only."""
    stem = name.strip() or "ghetool-project"
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr(f"{stem}.xlsx", excel_workbook(result, inputs, name, extra))
        z.writestr(f"{stem}.pdf", pdf_report.make_pdf(result, inputs, name, report_options, report_extras))
        z.writestr(f"{stem}.json", project_text or model.to_json(inputs, name))
    return buf.getvalue()
