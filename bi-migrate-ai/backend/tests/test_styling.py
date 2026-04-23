import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from core.styling_extractor import StylingExtractor
from core.visual_mapper import map_visual
from core.parser import WorksheetInfo, WorksheetFormatting, AxisFormatting, ShelfContext


def _ws_with_bg(color: str) -> WorksheetInfo:
    fmt = WorksheetFormatting(background_color=color)
    ws = WorksheetInfo(name="Test", chart_type="Bar", shelf_context=ShelfContext(rows_fields=["Sales"], cols_fields=["Category"]), formatting=fmt)
    return ws


def test_red_background_in_vcobjects():
    ws = _ws_with_bg("#FF0000")
    style = StylingExtractor().extract(ws)
    vm = map_visual(ws, style)
    bg = vm.pbi_visual_config["singleVisual"]["vcObjects"]["background"][0]["properties"]["color"]["solid"]["color"]["expr"]["Literal"]["Value"]
    assert "#FF0000" in bg


def test_font_mapping():
    ws = _ws_with_bg("#FFFFFF")
    ws.formatting.title_font_family = "Tableau Book"
    style = StylingExtractor().extract(ws)
    assert style.title_font_family == "Segoe UI"


def test_axis_range():
    ws = _ws_with_bg("#FFFFFF")
    ws.formatting.axis_formatting = AxisFormatting(y_axis_min=0.0, y_axis_max=100.0)
    style = StylingExtractor().extract(ws)
    assert style.axis_y_min == 0.0
    assert style.axis_y_max == 100.0


def test_color_palette():
    ws = _ws_with_bg("#FFFFFF")
    style = StylingExtractor().extract(ws)
    vm = map_visual(ws, style)
    vc = vm.pbi_visual_config["singleVisual"]["vcObjects"]
    assert "dataColors" in vc
    dp = vc["dataColors"][0]["properties"]["dataPoint"]
    assert len(dp) >= 1
    # Check a color value exists
    val = dp[0]["value"]["solid"]["color"]["expr"]["Literal"]["Value"]
    assert "#" in val
