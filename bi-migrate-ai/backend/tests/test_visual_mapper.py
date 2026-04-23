import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from core.visual_mapper import map_visual
from core.styling_extractor import StylingExtractor
from core.parser import WorksheetInfo, ShelfContext, WorksheetFormatting


def _make_ws(chart_type: str, rows=None, cols=None) -> WorksheetInfo:
    sc = ShelfContext(
        rows_fields=rows or ["Sales"],
        cols_fields=cols or ["Category"]
    )
    return WorksheetInfo(name="Test", chart_type=chart_type, shelf_context=sc)


def _style(ws):
    e = StylingExtractor()
    return e.extract(ws)


def test_bar_maps_to_column_chart():
    ws = _make_ws("Bar")
    style = _style(ws)
    vm = map_visual(ws, style)
    assert vm.pbi_visual_type == "columnChart"


def test_line_maps_to_line_chart():
    ws = _make_ws("Line")
    style = _style(ws)
    vm = map_visual(ws, style)
    assert vm.pbi_visual_type == "lineChart"


def test_pie_maps_to_pie_chart():
    ws = _make_ws("Pie")
    style = _style(ws)
    vm = map_visual(ws, style)
    assert vm.pbi_visual_type == "pieChart"


def test_map_maps_to_map():
    ws = _make_ws("Map")
    style = _style(ws)
    vm = map_visual(ws, style)
    assert vm.pbi_visual_type == "map"


def test_crosstab_maps_to_tableex():
    ws = _make_ws("Crosstab")
    style = _style(ws)
    vm = map_visual(ws, style)
    assert vm.pbi_visual_type == "tableEx"


def test_gantt_is_manual():
    ws = _make_ws("Gantt")
    style = _style(ws)
    vm = map_visual(ws, style)
    assert vm.confidence == "manual"
    assert any("manual" in n.lower() or "no direct" in n.lower() for n in vm.notes)


def test_vcobjects_has_background_and_marks_color():
    ws = _make_ws("Bar")
    ws.formatting.background_color = "#FF0000"
    ws.formatting.marks_color = "#00FF00"
    style = _style(ws)
    vm = map_visual(ws, style)
    vc = vm.pbi_visual_config["singleVisual"]["vcObjects"]
    assert "background" in vc
    bg_val = vc["background"][0]["properties"]["color"]["solid"]["color"]["expr"]["Literal"]["Value"]
    assert "#FF0000" in bg_val
