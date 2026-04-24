import uuid
from typing import Optional
from pydantic import BaseModel
from .parser import WorksheetInfo
from .styling_extractor import CompleteVisualStyle

VISUAL_TYPE_MAP = {
    "Bar": "columnChart",    # may be overridden to barChart based on shelf roles
    "HorizontalBar": "barChart",
    "Line": "lineChart",
    "Area": "areaChart",
    "Scatter": "scatterChart",
    "Pie": "pieChart",
    "Map": "map",
    "Treemap": "treemap",
    "Crosstab": "tableEx",
    "Shape": "scatterChart",
    "Gantt": "manual",
    "Density": "manual",
    "Box Plot": "manual",
    # Square mark (heatmap-style) → matrix
    "Square": "matrix",
}
# Horizontal bar override if rows has more categorical than cols
MARK_TO_VISUAL = {
    **VISUAL_TYPE_MAP,
    "horizontal_bar": "barChart",
}


class FieldMapping(BaseModel):
    tableau_shelf: str
    tableau_field: str
    pbi_role: str


class VisualMapping(BaseModel):
    tableau_chart_type: str
    pbi_visual_type: str
    pbi_visual_config: dict
    field_mappings: list[FieldMapping] = []
    confidence: str = "high"
    notes: list[str] = []


def _build_projections(worksheet: WorksheetInfo, visual_type: str, col_roles: Optional[dict] = None) -> dict:
    proj: dict[str, list] = {}
    sc = worksheet.shelf_context

    if visual_type == "pieChart":
        # Pie: Category (Legend slice labels) = dimension, Values = measure
        # In Tableau pie charts: dimension on Color encoding / Cols, measure on Rows / marks
        all_pie = sc.rows_fields + sc.cols_fields + sc.marks_fields
        dim_fields = [f for f in all_pie if col_roles and col_roles.get(f) == "dimension"]
        meas_fields = [f for f in all_pie if col_roles and col_roles.get(f) == "measure"]
        # Fallback: color encoding for slice label, first numeric for value
        if not dim_fields and worksheet.color_encoding:
            dim_fields = [worksheet.color_encoding.field_name]
        if not meas_fields:
            # Use remaining fields as measure
            meas_fields = [f for f in all_pie if f not in dim_fields][:1]
        if not dim_fields and not meas_fields:
            meas_fields = all_pie[:1]
            dim_fields = all_pie[1:2]
        for f in dim_fields:
            proj.setdefault("Category", []).append({"queryRef": f})
        for f in meas_fields:
            proj.setdefault("Y", []).append({"queryRef": f})
        # Final fallback — at least put something
        if not proj and all_pie:
            proj["Y"] = [{"queryRef": all_pie[0]}]

    elif visual_type == "matrix":
        # Matrix (heatmap): Rows = row fields, Columns = col fields, Values = size/color encoding
        for f in sc.rows_fields:
            proj.setdefault("Rows", []).append({"queryRef": f})
        for f in sc.cols_fields:
            proj.setdefault("Columns", []).append({"queryRef": f})
        if worksheet.size_encoding:
            proj.setdefault("Values", []).append({"queryRef": worksheet.size_encoding.field_name})
        elif worksheet.color_encoding:
            proj.setdefault("Values", []).append({"queryRef": worksheet.color_encoding.field_name})
        elif sc.marks_fields:
            for f in sc.marks_fields:
                proj.setdefault("Values", []).append({"queryRef": f})

    elif visual_type == "scatterChart":
        if sc.rows_fields:
            proj.setdefault("Y", []).append({"queryRef": sc.rows_fields[0]})
        if sc.cols_fields:
            proj.setdefault("X", []).append({"queryRef": sc.cols_fields[0]})
        for f in sc.marks_fields:
            proj.setdefault("Details", []).append({"queryRef": f})

    elif visual_type == "map":
        for f in sc.rows_fields + sc.cols_fields:
            proj.setdefault("Location", []).append({"queryRef": f})

    elif visual_type == "tableEx":
        for f in sc.rows_fields:
            proj.setdefault("Rows", []).append({"queryRef": f})
        for f in sc.cols_fields:
            proj.setdefault("Columns", []).append({"queryRef": f})
        for f in sc.marks_fields:
            proj.setdefault("Values", []).append({"queryRef": f})

    elif visual_type == "barChart":
        # Horizontal bar: dimension on Category, measure on Y (same as columnChart)
        # In Tableau, horizontal bar has dimension on Rows and measure on Cols
        for f in sc.rows_fields:
            if col_roles and col_roles.get(f) == "measure":
                proj.setdefault("Y", []).append({"queryRef": f})
            else:
                proj.setdefault("Category", []).append({"queryRef": f})
        for f in sc.cols_fields:
            if col_roles and col_roles.get(f) == "measure":
                proj.setdefault("Y", []).append({"queryRef": f})
            else:
                proj.setdefault("Category", []).append({"queryRef": f})

    else:
        # columnChart, lineChart, areaChart
        # In Tableau: Cols shelf = dimension (X axis) → PBI Category
        #             Rows shelf = measure (Y axis)   → PBI Y
        # Use col_roles to correctly identify which is which regardless of shelf
        all_default = sc.cols_fields + sc.rows_fields
        for f in all_default:
            if col_roles and col_roles.get(f) == "measure":
                proj.setdefault("Y", []).append({"queryRef": f})
            else:
                proj.setdefault("Category", []).append({"queryRef": f})
        # If col_roles not available fall back to shelf position
        if not proj:
            for f in sc.cols_fields:
                proj.setdefault("Category", []).append({"queryRef": f})
            for f in sc.rows_fields:
                proj.setdefault("Y", []).append({"queryRef": f})


    # Color encoding → Legend (don’t duplicate if already added for pie)
    if worksheet.color_encoding and visual_type != "pieChart":
        existing_legend = [e["queryRef"] for e in proj.get("Legend", [])]
        if worksheet.color_encoding.field_name not in existing_legend:
            proj.setdefault("Legend", []).append({"queryRef": worksheet.color_encoding.field_name})
    if worksheet.size_encoding and visual_type not in ("matrix",):
        proj.setdefault("Size", []).append({"queryRef": worksheet.size_encoding.field_name})
    for tf in worksheet.tooltip_fields:
        proj.setdefault("Tooltips", []).append({"queryRef": tf})

    return proj


def _build_vcObjects(worksheet: WorksheetInfo, style: CompleteVisualStyle) -> dict:
    palette_data_points = [
        {"value": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{c}'"}}}}}}
        for c in (style.color_palette or ["#4E79A7"])
    ]

    obj: dict = {
        "title": [{"properties": {
            "text": {"expr": {"Literal": {"Value": f"'{style.title_text or worksheet.name}'"}}},
            "show": {"expr": {"Literal": {"Value": "true"}}},
            "fontSize": {"expr": {"Literal": {"Value": str(style.title_font_size)}}},
            "fontColor": {"expr": {"Literal": {"Value": f"'{style.title_font_color}'"}}},
        }}],
        "background": [{"properties": {
            "show": {"expr": {"Literal": {"Value": "true"}}},
            "color": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{style.background_color}'"}}}}}
        }}],
        "plotArea": [{"properties": {
            "color": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{style.plot_area_color}'"}}}}}
        }}],
        "categoryAxis": [{"properties": {
            "show": {"expr": {"Literal": {"Value": "true"}}},
            "titleText": {"expr": {"Literal": {"Value": f"'{style.axis_x_title or ''}'"}}},
            "fontSize": {"expr": {"Literal": {"Value": str(style.axis_x_font_size)}}},
            "labelColor": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{style.axis_x_font_color}'"}}}}},
            "showAxisTitle": {"expr": {"Literal": {"Value": "true" if style.axis_x_title else "false"}}},
            "axisScale": {"expr": {"Literal": {"Value": "'reversed'" if style.axis_x_reverse else "'linear'"}}},
        }}],
        "valueAxis": [{"properties": {
            "show": {"expr": {"Literal": {"Value": "true"}}},
            "titleText": {"expr": {"Literal": {"Value": f"'{style.axis_y_title or ''}'"}}},
            "fontSize": {"expr": {"Literal": {"Value": str(style.axis_y_font_size)}}},
            "labelColor": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{style.axis_y_font_color}'"}}}}},
            "showAxisTitle": {"expr": {"Literal": {"Value": "true" if style.axis_y_title else "false"}}},
            **({"start": {"expr": {"Literal": {"Value": str(style.axis_y_min)}}}} if style.axis_y_min is not None else {}),
            **({"end": {"expr": {"Literal": {"Value": str(style.axis_y_max)}}}} if style.axis_y_max is not None else {}),
            **({"position": {"expr": {"Literal": {"Value": "'Top'"}}}} if style.axis_y_reverse else {}),
        }}],
        "legend": [{"properties": {
            "show": {"expr": {"Literal": {"Value": "true" if style.legend_visible else "false"}}},
            "position": {"expr": {"Literal": {"Value": f"'{style.legend_position}'"}}},
            "fontSize": {"expr": {"Literal": {"Value": str(style.legend_font_size)}}},
            "labelColor": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{style.legend_font_color}'"}}}}}
        }}],
        "dataColors": [{"properties": {
            "dataPoint": palette_data_points
        }}],
        "dataLabels": [{"properties": {
            "show": {"expr": {"Literal": {"Value": "true" if style.data_label_visible else "false"}}},
            "fontSize": {"expr": {"Literal": {"Value": str(style.data_label_font_size)}}},
            "labelColor": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{style.data_label_font_color}'"}}}}}
        }}],
        "gridlines": [{"properties": {
            "show": {"expr": {"Literal": {"Value": "true"}}},
            "color": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{style.axis_y_gridline_color}'"}}}}}
        }}],
    }
    if style.zero_line_visible:
        obj["referenceLine"] = [{"properties": {
            "value": {"expr": {"Literal": {"Value": "0"}}},
            "color": {"solid": {"color": {"expr": {"Literal": {"Value": f"'{style.zero_line_color}'"}}}}}
        }}]

    return obj


def map_visual(
    worksheet: WorksheetInfo,
    style: CompleteVisualStyle,
    entity_name: str = "Table",
    col_roles: Optional[dict] = None,  # {field_name: "dimension"|"measure"}
    available_columns: Optional[list] = None,  # actual TMSL column names; used to filter prototypeQuery
) -> VisualMapping:
    chart_type = worksheet.chart_type
    visual_type = VISUAL_TYPE_MAP.get(chart_type, "columnChart")

    sc = worksheet.shelf_context

    # Detect horizontal bar: in Tableau, a horizontal bar has the measure on the
    # Cols shelf and the dimension on the Rows shelf. Use col_roles if available.
    if chart_type == "Bar":
        is_horizontal = False
        if col_roles and sc.cols_fields:
            is_horizontal = any(col_roles.get(f, "dimension") == "measure" for f in sc.cols_fields)
        elif not col_roles and sc.cols_fields and sc.rows_fields:
            # Fallback heuristic: both shelves populated → typical Tableau horizontal bar layout
            is_horizontal = True
        if is_horizontal:
            visual_type = "barChart"

    notes: list[str] = []
    confidence = "high"

    if visual_type == "manual":
        notes.append("This chart type has no direct Power BI equivalent and requires manual reconstruction.")
        confidence = "manual"
        visual_type = "tableEx"  # fallback

    projections = _build_projections(worksheet, visual_type, col_roles=col_roles)
    vcObjects = _build_vcObjects(worksheet, style)

    # ── Auto-populate axis titles from field names if style has none ──────────
    if projections.get("Category") and not style.axis_x_title:
        first_cat = projections["Category"][0]["queryRef"]
        vcObjects["categoryAxis"][0]["properties"]["titleText"] = {
            "expr": {"Literal": {"Value": f"'{first_cat}'"}}}
        vcObjects["categoryAxis"][0]["properties"]["showAxisTitle"] = {
            "expr": {"Literal": {"Value": "true"}}}
    if projections.get("Values") and not style.axis_y_title:
        first_val = projections["Values"][0]["queryRef"]
        vcObjects["valueAxis"][0]["properties"]["titleText"] = {
            "expr": {"Literal": {"Value": f"'{first_val}'"}}}
        vcObjects["valueAxis"][0]["properties"]["showAxisTitle"] = {
            "expr": {"Literal": {"Value": "true"}}}

    # ── Pie: force data labels on ─────────────────────────────────────────────
    if visual_type == "pieChart":
        vcObjects["dataLabels"][0]["properties"]["show"] = {
            "expr": {"Literal": {"Value": "true"}}}
    sc = worksheet.shelf_context
    all_fields = sc.rows_fields + sc.cols_fields + sc.marks_fields
    if worksheet.color_encoding and worksheet.color_encoding.field_name not in all_fields:
        all_fields = all_fields + [worksheet.color_encoding.field_name]
    if worksheet.size_encoding and worksheet.size_encoding.field_name not in all_fields:
        all_fields = all_fields + [worksheet.size_encoding.field_name]

    # PBI Power Query Semantic DSL — proper Select/From shape.
    # The Name MUST match the queryRef used in projections, otherwise PBI's
    # report renderer fails with "Cannot read properties of undefined (reading 'kind')".
    source_alias = "t"
    unique_fields = list(dict.fromkeys(all_fields))

    # Filter to only fields that exist as TMSL columns — any extra field from Tableau's
    # shelf qualifiers (e.g. the table-name part of [Orders].[Sales]) or computed fields
    # that didn't land as columns would cause "Missing_References" in PBI Desktop.
    if available_columns:
        known = {c.strip('[]').lower() for c in available_columns}
        unique_fields = [f for f in unique_fields if f.strip('[]').lower() in known]

    select_items = [
        {
            "Column": {
                "Expression": {"SourceRef": {"Source": source_alias}},
                "Property": f,
            },
            "Name": f"{entity_name}.{f}",
            "NativeReferenceName": f,
        }
        for f in unique_fields
    ]
    from_clause = [{"Name": source_alias, "Entity": entity_name, "Type": 0}]

    # Rewrite projection queryRefs to the qualified Name PBI expects.
    # Also drop any projection entry whose field was filtered out (not in select_items).
    valid_select_names = {item["Name"] for item in select_items}
    qualified_projections: dict[str, list] = {}
    for role, items in projections.items():
        new_items = []
        for it in items:
            qref = it.get("queryRef", "")
            qualified = qref if "." in qref else f"{entity_name}.{qref}"
            if available_columns and qualified not in valid_select_names:
                continue  # drop references to non-existent columns
            new_items.append({"queryRef": qualified, "active": True})
        if new_items:
            qualified_projections[role] = new_items

    visual_id = str(uuid.uuid4())
    pbi_config = {
        "name": visual_id,
        "layouts": [{"id": 0, "position": {"x": 0, "y": 0, "width": 400, "height": 300, "tabOrder": 0}}],
        "singleVisual": {
            "visualType": visual_type,
            "projections": qualified_projections,
            "prototypeQuery": {
                "Version": 2,
                "From": from_clause,
                "Select": select_items,
            },
            "columnProperties": {},
            "vcObjects": vcObjects,
            "drillFilterOtherVisuals": True,
        }
    }

    field_mappings: list[FieldMapping] = []
    for f in sc.rows_fields:
        field_mappings.append(FieldMapping(tableau_shelf="Rows", tableau_field=f, pbi_role="Values"))
    for f in sc.cols_fields:
        field_mappings.append(FieldMapping(tableau_shelf="Cols", tableau_field=f, pbi_role="Category"))
    if worksheet.color_encoding:
        field_mappings.append(FieldMapping(
            tableau_shelf="Color", tableau_field=worksheet.color_encoding.field_name, pbi_role="Legend"
        ))

    return VisualMapping(
        tableau_chart_type=chart_type,
        pbi_visual_type=visual_type,
        pbi_visual_config=pbi_config,
        field_mappings=field_mappings,
        confidence=confidence,
        notes=notes,
    )
