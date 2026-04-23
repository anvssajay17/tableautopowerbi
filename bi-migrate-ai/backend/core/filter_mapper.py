import uuid
from typing import Optional
from pydantic import BaseModel
from .parser import FilterInfo, WorksheetInfo, ColumnInfo
from .styling_extractor import CompleteVisualStyle


class FilterMapping(BaseModel):
    tableau_filter_type: str
    pbi_filter_type: str
    pbi_slicer_config: dict
    pbi_filter_json: dict
    confidence: str = "high"
    notes: list[str] = []


def _slicer_style(style: str, field_caption: str, font_color: str = "#333333", entity_name: str = "Table") -> dict:
    qualified = f"{entity_name}.{field_caption}"
    return {
        "visualType": "slicer",
        "projections": {"Values": [{"queryRef": qualified, "active": True}]},
        "prototypeQuery": {
            "Version": 2,
            "From": [{"Name": "t", "Entity": entity_name, "Type": 0}],
            "Select": [{
                "Column": {
                    "Expression": {"SourceRef": {"Source": "t"}},
                    "Property": field_caption,
                },
                "Name": qualified,
                "NativeReferenceName": field_caption,
            }],
        },
        "columnProperties": {},
        "drillFilterOtherVisuals": True,
        "vcObjects": {
            "slicer": [{"properties": {
                "outline": {"expr": {"Literal": {"Value": "'Frame'"}}},
            }}],
            "data": [{"properties": {
                "fontColor": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{font_color}'"}}}}},
                "fontSize": {"expr": {"Literal": {"Value": "10"}}},
                "background": {"solid": {"color": {"expr": {"Literal": {"Value": "'#FFFFFF'"}}}}}
            }}],
            "title": [{"properties": {
                "show": {"expr": {"Literal": {"Value": "true"}}},
                "text": {"expr": {"Literal": {"Value": f"'{field_caption}'"}}},
                "fontSize": {"expr": {"Literal": {"Value": "11"}}},
                "fontColor": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{font_color}'"}}}}}
            }}],
            "general": [{"properties": {
                "filter": {"expr": {"Literal": {"Value": f"'{style}'"}}}
            }}],
        }
    }


def map_filter(
    filter_info: FilterInfo,
    worksheet: WorksheetInfo,
    style: CompleteVisualStyle,
    all_columns: list[ColumnInfo],
    entity_name: str = "Table",
) -> FilterMapping:
    field_name = filter_info.field_name.strip("[]")
    notes: list[str] = []
    confidence = "high"

    # Determine slicer type
    if filter_info.filter_type == "relative-date":
        pbi_filter_type = "relative_date_slicer"
        slicer_style_str = "RelativeDate"
    elif filter_info.filter_type == "range":
        pbi_filter_type = "slicer_between"
        slicer_style_str = "Between"
    elif filter_info.is_context_filter:
        pbi_filter_type = "page_level_filter"
        slicer_style_str = "List"
        notes.append("Context filter converted to page-level filter — verify scope in Power BI.")
        confidence = "medium"
    elif filter_info.filter_type == "top-n":
        pbi_filter_type = "visual_level_filter"
        slicer_style_str = "TopN"
    else:
        vals = filter_info.values or []
        if len(vals) > 20:
            pbi_filter_type = "slicer_dropdown"
            slicer_style_str = "Dropdown"
        else:
            pbi_filter_type = "slicer_list"
            slicer_style_str = "List"

    slicer_config = _slicer_style(slicer_style_str, field_name, entity_name=entity_name)

    # Basic pbi filter json
    pbi_filter_json: dict = {
        "field": field_name,
        "type": pbi_filter_type,
        "filterType": filter_info.filter_type,
    }
    if filter_info.values:
        pbi_filter_json["values"] = filter_info.values
    if filter_info.range_min is not None:
        pbi_filter_json["min"] = filter_info.range_min
    if filter_info.range_max is not None:
        pbi_filter_json["max"] = filter_info.range_max
    if filter_info.relative_date_period:
        pbi_filter_json["relativeDatePeriod"] = filter_info.relative_date_period

    return FilterMapping(
        tableau_filter_type=filter_info.filter_type,
        pbi_filter_type=pbi_filter_type,
        pbi_slicer_config=slicer_config,
        pbi_filter_json=pbi_filter_json,
        confidence=confidence,
        notes=notes,
    )
