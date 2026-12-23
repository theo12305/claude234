"""Soil descriptions, import, laboratory, project file and drawings."""
import json
import re

import ezdxf
import pytest

from geo import example, ground, lab, model, params, report, soils, tables
from geo.draw import curves, scene, sheets, view3d
from geo.i18n import set_language


@pytest.mark.parametrize("text,code", [
    ("Feinsand, schwach schluffig", "fS,u'"), ("Ton, stark sandig, humos", "T,s*,h"), ("Kies und Sand", "G/S"),
    ("Mittelsand bis Grobsand", "mS-gS"), ("Schluff, feinsandig, schwach tonig", "U,fs,t'"), ("Torf", "H"),
    ("Geschiebemergel, kiesig", "Mg,g"), ("Mutterboden", "Mu"), ("Mudde, schwach feinsandig", "F,fs'"),
])
def test_descriptions(text, code):
    assert soils.to_code(soils.from_text(text)) == code


@pytest.mark.parametrize("code", ["fS,u'", "G,s*,x'", "mS-gS", "G/S,u", "A[S,g,u']", "T,u,h'", "Mu", "Sst"])
def test_codes_round_trip(code):
    s = soils.parse(code)
    assert not s.unknown and soils.to_code(s) == code


def test_unknown_text_is_not_guessed():
    assert not soils.from_text("Zeug, seltsam").mains


@pytest.mark.parametrize("code", [c for c in soils.KINDS if c not in ("A",)])
def test_every_kind_reads_its_own_name(code):
    assert soils.from_text(soils.KINDS[code].name).main == code


def test_table_import():
    rows = tables.read_rows("a.csv", tables.TEMPLATE.encode("utf-8"))
    holes, notes = tables.read_table(rows)
    assert holes and not notes and all(h.layers for h in holes)
    assert tables.read_table(tables.read_rows("a.csv", tables.TEMPLATE.encode("cp1252")))[0][0].layers[0].text \
        == holes[0].layers[0].text


def test_import_reports_every_bad_row():
    text = "Bohrung;bis;Beschreibung\nB1;1,5;Sand\nB1;1,0;Kies\nB1;abc;Ton\n;3,0;Ton\nB1;4,0;Ton\n"
    holes, notes = tables.read_table(tables.text_rows(text))
    assert [la.bottom for la in holes[0].layers] == [1.5, 4.0]
    assert sum(any(f"{n}" in note for note in notes) for n in (3, 4, 5)) == 3


@pytest.mark.parametrize("text,value", [("1,50", 1.5), ("1.50", 1.5), ("52.400,25", 52400.25), ("", None)])
def test_numbers(text, value):
    assert tables.number(text) == value


def test_layers_from_text():
    found, notes = tables.read_layers("0,00 - 0,40 m Mutterboden, braun\n0,40 - 3,20 m Feinsand, schwach schluffig, mitteldicht\n"
                                      "3,20 - 6,00 m Ton, steif bis halbfest")
    assert not notes and [la.bottom for la in found] == [.4, 3.2, 6.0]
    assert [la.state for la in found] == ["", "mitteldicht", "steif"]


def test_groups_from_the_laboratory():
    sand = lab.grading([(.063, 3), (.2, 30), (.63, 80), (2, 100)])
    assert lab.group(sand, None)[0] == "SE"
    assert lab.group(None, lab.Limits(31, 16, 19))[0] == "TL"
    assert lab.group(None, lab.Limits(70, 25, 30))[0] == "TA"
    assert lab.Limits(31, 16, 19).consistency == "steif"


def test_hazen():
    g = lab.grading([(.063, 0), (.2, 10), (.6, 60), (2, 100)])
    assert lab.kf_hazen(g) == pytest.approx(.0116 * .2 ** 2, rel=.02)


def test_typical_values_are_cautious_and_complete():
    for v in params.table():
        p = v.proposal()
        assert p["gamma"] > p["gamma_sub"] > 0, v
    assert params.typical("HN") is None or params.typical("HN").proposal().get("phi") is None


def test_project_file():
    p = example.project()
    p.calc = {"footing": {"b": 2.0}}
    assert model.from_json(model.to_json(p)) == p


@pytest.mark.parametrize("text", ["", "{}", "[]", '{"format": "x"}', "\x00"])
def test_foreign_files_are_refused(text):
    with pytest.raises(model.ProjectError):
        model.from_json(text)


def test_damaged_number_is_refused():
    data = json.loads(model.to_json(example.project()))
    data["project"]["holes"][0]["z"] = "hoch"
    with pytest.raises(model.ProjectError):
        model.from_json(json.dumps(data))


def test_check_finds_the_mistakes():
    p = example.project()
    assert not [f for f in model.check(p) if f.level == "bad"]
    p.holes[0].layers[1].bottom = .2
    p.holes[1].name = p.holes[2].name
    p.holes[3].layers[2].text = "Zeug"
    p.holes[3].layers[2].code = ""
    assert len([f for f in model.check(p) if f.level == "bad"]) >= 4


@pytest.mark.parametrize("lang", ["de", "en"])
def test_drawings(lang):
    set_language(lang)
    p = example.project()
    g = ground.build(p)
    all_ = [sheets.profile(p, h) for h in p.holes] + [sheets.section(p, g, p.sections[0]), sheets.site_plan(p), sheets.legend(),
                                                      curves.grading_sheet([("P1", [tuple(v) for v in p.lab[0].curve])])]
    all_.append(sheets.profile(p, p.holes[0], 50, soundings=p.holes[5]))
    for s in all_:
        for op in s.ops:  # nothing outside the sheet
            if op[0] == "poly":
                assert all(-.5 <= x <= s.w + .5 and -.5 <= y <= s.h + .5 for x, y in op[1]), op
        assert s.svg().startswith("<svg") and s.pdf().startswith(b"%PDF")
    import io
    doc = ezdxf.read(io.StringIO(all_[0].dxf().decode()))
    assert not doc.audit().errors
    assert len(view3d.figure(g, 5, set(), .9, 0, False).data) > 6
    assert len(scene.pdf(report.survey(p))) > 10000


def test_profile_is_to_scale():
    p = example.project()
    s = sheets.profile(p, p.holes[0], 100)
    ys = [y for op in s.ops if op[0] == "poly" for x, y in op[1] if x == 70.0]
    assert max(ys) - min(ys) == pytest.approx(150, abs=.01)  # 15 m at 1:100


def test_no_forbidden_imports():
    import pathlib
    root = pathlib.Path(soils.__file__).parent
    for f in root.rglob("*.py"):
        text = f.read_text()
        assert "ghe_web" not in text, f
        if f.parent.name != "page":
            assert not re.search(r"^\s*(import|from) streamlit", text, re.M), f


def test_english_logs_and_example():
    """An English log is read like a German one, and the example gives the same ground in both languages."""
    code = lambda text: soils.to_code(soils.from_text(text))  # noqa: E731
    assert [code(v) for v in ("Fine sand, slightly silty", "very silty fine sand", "silty clay", "Fill (sand, gravelly)", "Glacial till", "Gravel to sand")] == ["fS,u'", "fS,u*", "T,u", "A[S,g]", "Lg", "G-S"]
    layers, notes = tables.read_layers("0.00 - 0.40 m Topsoil\n0.4 to 2 m Sand, medium dense\n5 m Clay, stiff to very stiff\n7 m Clay, very soft")
    assert [la.state for la in layers] == ["", "mitteldicht", "steif", "breiig"] and not notes
    seen = {}
    for lang in ("de", "en"):
        set_language(lang)
        p = example.project()
        seen[lang] = [(la.soil, la.soil_group, la.state) for h in p.holes for la in h.layers], [(u.code, u.group, u.kf, u.qc, u.phi) for u in p.units]
        holes, notes = tables.read_table(tables.text_rows(tables.template()))
        assert not notes and [la.state for la in holes[0].layers] == ["", "mitteldicht", "steif"]
        if lang == "en":
            assert not set(model.to_json(p)) & set("äöüßÄÖÜ")
    set_language("de")
    assert seen["de"] == seen["en"]
