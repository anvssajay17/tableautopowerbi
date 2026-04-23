import sys, os, zipfile, tempfile
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from core.pbix_writer import PbixWriter, DAXMeasure, DataConnection
from core.layout_mapper import PBIPageLayout, PBIVisual
from core.visual_mapper import VisualMapping


def _make_page() -> PBIPageLayout:
    visual_config = {
        "name": "test-visual",
        "layouts": [{"id": 0, "position": {"x": 0, "y": 0, "width": 400, "height": 300, "tabOrder": 0}}],
        "singleVisual": {
            "visualType": "columnChart",
            "projections": {"Category": [{"queryRef": "Region"}], "Values": [{"queryRef": "Sales"}]},
            "prototypeQuery": {"Select": []},
            "vcObjects": {
                "background": [{"properties": {"color": {"solid": {"color": {"expr": {"Literal": {"Value": "'#FFFFFF'"}}}}}}}],
            }
        }
    }
    vis = PBIVisual(x=20, y=20, width=400, height=300, z_index=1, visual_config=visual_config)
    return PBIPageLayout(page_name="Sheet1", display_name="Sheet1", width=1280, height=720, background_color="#FFFFFF", visuals=[vis])


def test_write_produces_valid_zip():
    pages = [_make_page()]
    measures = [DAXMeasure(name="Total Sales", expression="SUM(Sales[Sales])", table_name="Sales")]
    writer = PbixWriter()
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "test.pbix")
        result = writer.write(pages, measures, [], [], out)
        assert zipfile.is_zipfile(result)


def test_zip_has_required_entries():
    pages = [_make_page()]
    writer = PbixWriter()
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "test.pbix")
        writer.write(pages, [], [], [], out)
        with zipfile.ZipFile(out) as zf:
            names = zf.namelist()
        required = {"[Content_Types].xml", "Version", "SecurityBindings", "DataModel", "Connections", "Report/Layout"}
        assert required.issubset(set(names))


def test_data_model_has_measures():
    pages = [_make_page()]
    measures = [DAXMeasure(name="Total Sales", expression="SUM(Sales[Sales])", table_name="Sales")]
    writer = PbixWriter()
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "test.pbix")
        writer.write(pages, measures, [], [], out)
        import json
        with zipfile.ZipFile(out) as zf:
            dm = json.loads(zf.read("DataModel"))
        tables_with_measures = [t for t in dm["tables"] if t.get("measures")]
        assert tables_with_measures
        assert tables_with_measures[0]["measures"][0]["name"] == "Total Sales"


def test_layout_has_visual_containers():
    pages = [_make_page()]
    writer = PbixWriter()
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "test.pbix")
        writer.write(pages, [], [], [], out)
        import json
        with zipfile.ZipFile(out) as zf:
            layout = json.loads(zf.read("Report/Layout"))
        assert layout["sections"]
        section = layout["sections"][0]
        assert section["visualContainers"]


def test_visual_container_has_styling():
    pages = [_make_page()]
    writer = PbixWriter()
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, "test.pbix")
        writer.write(pages, [], [], [], out)
        import json
        with zipfile.ZipFile(out) as zf:
            layout = json.loads(zf.read("Report/Layout"))
        vc = layout["sections"][0]["visualContainers"][0]
        cfg = json.loads(vc["config"])
        assert "singleVisual" in cfg
        assert "vcObjects" in cfg["singleVisual"]
