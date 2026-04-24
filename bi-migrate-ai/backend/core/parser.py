import io
import zipfile
import logging
import re
from typing import Optional
from lxml import etree
from pydantic import BaseModel

logger = logging.getLogger(__name__)


# ── Pydantic models ────────────────────────────────────────────────────────────

class DatasourceInfo(BaseModel):
    name: str
    caption: str = ""
    type: str = ""
    server: str = ""
    dbname: str = ""
    schema_name: str = ""
    port: str = ""
    username: str = ""
    tables: list[str] = []
    extract_filename: Optional[str] = None


class ColumnInfo(BaseModel):
    name: str
    caption: str = ""
    datatype: str = "string"
    role: str = "dimension"
    is_hidden: bool = False
    is_calculated: bool = False
    formula: Optional[str] = None
    datasource_name: str = ""
    default_format: Optional[str] = None


class CalculatedField(BaseModel):
    name: str
    formula: str
    worksheet_name: Optional[str] = None
    partition_by: list[str] = []
    order_by: list[str] = []
    compute_using_raw: Optional[str] = None
    datasource_name: str = ""


class ShelfContext(BaseModel):
    rows_fields: list[str] = []
    cols_fields: list[str] = []
    marks_fields: list[str] = []


class AxisFormatting(BaseModel):
    x_axis_title: Optional[str] = None
    y_axis_title: Optional[str] = None
    x_axis_min: Optional[float] = None
    x_axis_max: Optional[float] = None
    y_axis_min: Optional[float] = None
    y_axis_max: Optional[float] = None
    x_axis_reverse: bool = False
    y_axis_reverse: bool = False
    x_axis_font_size: int = 10
    y_axis_font_size: int = 10
    x_show_grid_lines: bool = True
    y_show_grid_lines: bool = True
    x_axis_format: Optional[str] = None
    y_axis_format: Optional[str] = None


class LegendFormatting(BaseModel):
    show_legend: bool = True
    legend_position: str = "right"
    legend_title: Optional[str] = None


class GridLineFormatting(BaseModel):
    row_divider_color: Optional[str] = None
    col_divider_color: Optional[str] = None
    show_zero_line: bool = True


class WorksheetFormatting(BaseModel):
    background_color: Optional[str] = None
    font_family: Optional[str] = None
    font_size: Optional[int] = None
    axis_formatting: AxisFormatting = AxisFormatting()
    legend_formatting: LegendFormatting = LegendFormatting()
    grid_lines: GridLineFormatting = GridLineFormatting()
    marks_color: Optional[str] = None
    marks_opacity: float = 1.0
    marks_size: int = 3
    show_marks_labels: bool = False
    label_font_size: Optional[int] = None
    label_font_color: Optional[str] = None
    title_font_size: Optional[int] = None
    title_font_family: Optional[str] = None
    title_font_color: Optional[str] = None


class FilterInfo(BaseModel):
    field_name: str
    filter_type: str = "categorical"
    values: Optional[list] = None
    range_min: Optional[float] = None
    range_max: Optional[float] = None
    relative_date_period: Optional[str] = None
    is_context_filter: bool = False
    apply_to_worksheets: list[str] = []
    show_all_option: bool = True


class EncodingInfo(BaseModel):
    field_name: str
    encoding_type: str
    color_palette: Optional[str] = None
    color_range_min: Optional[str] = None
    color_range_max: Optional[str] = None


class WorksheetInfo(BaseModel):
    name: str
    chart_type: str = "Bar"
    shelf_context: ShelfContext = ShelfContext()
    filters: list[FilterInfo] = []
    calculated_fields_used: list[str] = []
    color_encoding: Optional[EncodingInfo] = None
    size_encoding: Optional[EncodingInfo] = None
    tooltip_fields: list[str] = []
    dual_axis: bool = False
    title: Optional[str] = None
    formatting: WorksheetFormatting = WorksheetFormatting()


class DashboardSize(BaseModel):
    width: int = 1000
    height: int = 800
    sizing_mode: str = "automatic"


class DashboardZone(BaseModel):
    id: int = 0
    zone_type: str = "worksheet"
    worksheet_name: Optional[str] = None
    x: int = 0
    y: int = 0
    w: int = 400
    h: int = 300
    float: bool = False
    background_color: Optional[str] = None
    border_color: Optional[str] = None
    padding: int = 0


class DashboardInfo(BaseModel):
    name: str
    size: DashboardSize = DashboardSize()
    zones: list[DashboardZone] = []
    title: Optional[str] = None
    background_color: Optional[str] = None


class ParameterInfo(BaseModel):
    name: str
    datatype: str = "string"
    default_value: str = ""
    allowable_values: list = []
    range_min: Optional[float] = None
    range_max: Optional[float] = None
    display_format: Optional[str] = None


class ManualItem(BaseModel):
    name: str
    reason: str


class ParsedWorkbook(BaseModel):
    file_type: str
    datasources: list[DatasourceInfo] = []
    columns: list[ColumnInfo] = []
    calculated_fields: list[CalculatedField] = []
    worksheets: list[WorksheetInfo] = []
    dashboards: list[DashboardInfo] = []
    parameters: list[ParameterInfo] = []
    parse_warnings: list[str] = []
    manual_items: list[ManualItem] = []
    embedded_data_sources: list[str] = []


# ── Constants ──────────────────────────────────────────────────────────────────

MARK_TYPE_MAP = {
    "square": "Square",
    "bar": "Bar",
    "line": "Line",
    "area": "Area",
    "circle": "Scatter",
    "shape": "Shape",
    "text": "Crosstab",
    "map": "Map",
    "pie": "Pie",
    "treemap": "Treemap",
    "gantt": "Gantt",
    "density": "Density",
    "polygon": "Map",
    "automatic": "Bar",
}


# ── Parser ─────────────────────────────────────────────────────────────────────

class TwbParser:
    def parse(self, file_bytes: bytes, filename: str) -> ParsedWorkbook:
        file_type = "twb"
        twb_content = file_bytes
        embedded_data_sources: list[str] = []
        warnings: list[str] = []

        if filename.lower().endswith(".twbx"):
            file_type = "twbx"
            try:
                with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
                    for name in zf.namelist():
                        if name.lower().endswith(".twb"):
                            twb_content = zf.read(name)
                        elif name.lower().endswith((".hyper", ".tde")):
                            embedded_data_sources.append(name)
            except Exception as e:
                warnings.append(f"Failed to extract twbx: {e}")
                return ParsedWorkbook(
                    file_type=file_type,
                    parse_warnings=warnings,
                    embedded_data_sources=embedded_data_sources
                )

        try:
            xml_parser = etree.XMLParser(recover=True, remove_comments=True)
            # Strip UTF-8 BOM if present
            content = twb_content
            if content.startswith(b'\xef\xbb\xbf'):
                content = content[3:]
            root = etree.fromstring(content, xml_parser)
        except Exception as e:
            # Last resort: re-encode as utf-8 with replacement
            try:
                text = twb_content.decode('utf-8', errors='replace')
                xml_parser2 = etree.XMLParser(recover=True, encoding='utf-8')
                root = etree.fromstring(text.encode('utf-8'), xml_parser2)
            except Exception as e2:
                warnings.append(f"XML parse error: {e2}")
                return ParsedWorkbook(
                    file_type=file_type,
                    parse_warnings=warnings,
                    embedded_data_sources=embedded_data_sources
                )

        workbook = ParsedWorkbook(
            file_type=file_type,
            embedded_data_sources=embedded_data_sources
        )

        workbook.datasources = self._parse_datasources(root, warnings)
        columns, calculated_fields = self._parse_columns(root, workbook.datasources, warnings)
        workbook.columns = columns
        workbook.calculated_fields = calculated_fields
        workbook.worksheets = self._parse_worksheets(root, warnings)
        workbook.dashboards = self._parse_dashboards(root, warnings)
        workbook.parameters = self._parse_parameters(root, warnings)
        workbook.parse_warnings = warnings

        logger.info(
            f"Parsed workbook: {len(workbook.datasources)} datasources, "
            f"{len(workbook.calculated_fields)} calc fields, "
            f"{len(workbook.worksheets)} worksheets, "
            f"{len(workbook.dashboards)} dashboards"
        )
        return workbook

    # ── Datasources ────────────────────────────────────────────────────────────

    def _parse_datasources(self, root, warnings: list) -> list[DatasourceInfo]:
        datasources: list[DatasourceInfo] = []
        for ds_elem in root.findall(".//datasource"):
            try:
                name = ds_elem.get("name", "Unknown")
                caption = ds_elem.get("caption", name)
                if name == "Parameters":
                    continue

                ds_type = ds_elem.get("type", "")
                server = dbname = schema_name = port = username = ""

                conn_elem = ds_elem.find(".//connection")
                if conn_elem is not None:
                    server = conn_elem.get("server", "")
                    dbname = conn_elem.get("dbname", "")
                    schema_name = conn_elem.get("schema", "")
                    port = conn_elem.get("port", "")
                    username = conn_elem.get("username", "")
                    ds_type = conn_elem.get("class", ds_type)

                tables: list[str] = []
                for rel_elem in ds_elem.findall(".//relation"):
                    tbl = rel_elem.get("table", rel_elem.get("name", ""))
                    if tbl and tbl not in tables:
                        tables.append(tbl)

                extract_filename: Optional[str] = None
                extract_elem = ds_elem.find(".//extract")
                if extract_elem is not None:
                    extract_filename = extract_elem.get("source")

                datasources.append(DatasourceInfo(
                    name=name, caption=caption, type=ds_type,
                    server=server, dbname=dbname, schema_name=schema_name,
                    port=port, username=username, tables=tables,
                    extract_filename=extract_filename
                ))
            except Exception as e:
                warnings.append(f"Error parsing datasource: {e}")
        return datasources

    # ── Columns / Calculated fields ────────────────────────────────────────────

    def _parse_columns(
        self, root, datasources: list[DatasourceInfo], warnings: list
    ) -> tuple[list[ColumnInfo], list[CalculatedField]]:
        columns: list[ColumnInfo] = []
        calculated_fields: list[CalculatedField] = []
        primary_ds_name = datasources[0].name if datasources else "Query"

        for ds_elem in root.findall(".//datasource"):
            ds_name = ds_elem.get("name", primary_ds_name)
            ds_caption = ds_elem.get("caption", ds_name)
            # Skip the Tableau Parameters pseudo-datasource (case-insensitive, by name or caption)
            if ds_name.lower() == "parameters" or ds_caption.lower() == "parameters":
                continue

            for col_elem in ds_elem.findall(".//column"):
                try:
                    name = col_elem.get("name", "")
                    if not name:
                        continue

                    caption = col_elem.get("caption", name.strip("[]"))
                    datatype = col_elem.get("datatype", "string")
                    role = col_elem.get("role", "dimension")
                    is_hidden = col_elem.get("hidden", "false").lower() == "true"
                    formula: Optional[str] = None
                    is_calculated = False

                    calc_elem = col_elem.find("calculation")
                    if calc_elem is not None:
                        calc_class = calc_elem.get("class", "tableau").lower()
                        is_calculated = True

                        compute_using_raw: Optional[str] = None
                        tableau_calc = calc_elem.find("tableau-calc")
                        if tableau_calc is not None:
                            compute_using_raw = etree.tostring(tableau_calc, encoding="unicode")

                        if calc_class == "bin":
                            # Tableau bin field: generate INT([field]/binWidth)*binWidth formula
                            # The source column may come from 'column', 'formula', or 'sourcecolumn' attrs
                            bin_col = calc_elem.get("column", "").strip()
                            if not bin_col:
                                bin_col = calc_elem.get("sourcecolumn", "").strip()
                            if not bin_col:
                                # Tableau sometimes stores the base field in 'formula' attr for bins
                                bin_col = calc_elem.get("formula", "").strip()
                            # Fallback: infer from field name by stripping " (bin)" suffix
                            if not bin_col:
                                inferred = re.sub(r'\s*\(bin\)\s*$', '', name.strip('[]'), flags=re.IGNORECASE).strip()
                                if inferred:
                                    bin_col = f"[{inferred}]"

                            # Check for dynamic parameter-driven bin size: size-parameter="[Parameters].[Param]"
                            size_param = calc_elem.get("size-parameter", "").strip()
                            if size_param:
                                # Extract just the parameter name from "[Parameters].[Parameter 2]" → "[Parameter 2]"
                                param_match = re.search(r'\]\.\[([^\]]+)\]', size_param)
                                if param_match:
                                    param_ref = f"[{param_match.group(1)}]"
                                else:
                                    param_ref = size_param
                                logger.debug(f"Bin field {name!r}: dynamic size via parameter {param_ref!r}")
                                formula = f"INT({bin_col}/{param_ref})*{param_ref}"
                            else:
                                # Static bin width — try multiple known attribute names
                                raw_bw = (
                                    calc_elem.get("binwidth") or
                                    calc_elem.get("bin-width") or
                                    calc_elem.get("granularity") or
                                    calc_elem.get("size") or
                                    None
                                )
                                # Fallback: scan all attributes for a purely numeric value (skip 0)
                                if raw_bw is None or raw_bw == "0":
                                    for attr_name, attr_val in calc_elem.attrib.items():
                                        if attr_name.lower() not in ("class", "column", "sourcecolumn", "formula", "decimals", "peg"):
                                            v = attr_val.strip()
                                            if re.match(r'^[\d\.]+$', v) and float(v) > 0:
                                                raw_bw = v
                                                break
                                raw_bw = raw_bw or "1"
                                try:
                                    bin_width_f = float(raw_bw)
                                    bin_width = int(bin_width_f) if bin_width_f == int(bin_width_f) else bin_width_f
                                    if bin_width == 0:
                                        bin_width = 1
                                except (ValueError, TypeError):
                                    bin_width = 1
                                logger.debug(f"Bin field {name!r}: col={bin_col!r}, width={bin_width}, attrs={dict(calc_elem.attrib)}")
                                formula = f"INT({bin_col}/{bin_width})*{bin_width}"
                        elif calc_class == "group":
                            # Tableau group field: build a SWITCH-style description
                            group_col = calc_elem.get("group-column", "")
                            # Collect group members (alias -> list of original values)
                            member_lines: list[str] = []
                            for grp_elem in calc_elem.findall("group"):
                                alias = grp_elem.get("name", "")
                                members = [m.get("value", "") for m in grp_elem.findall("member") if m.get("value")]
                                if alias and members:
                                    quoted = ", ".join(f'"{v}"' for v in members[:5])
                                    member_lines.append(f'IF {group_col} IN ({quoted}) THEN "{alias}"')
                            if member_lines:
                                # Build pseudo-IF chain that the rule engine can recognise as COMPLEX/manual
                                formula = " ELSEIF ".join(member_lines) + ' ELSE "Other" END'
                            else:
                                formula = f'{group_col}'  # fallback: reference base column
                        elif calc_class in ("set", ):
                            # Tableau sets: IN/OUT calculated field
                            set_col = calc_elem.get("column", "")
                            formula = f"/* Tableau SET based on {set_col} — translate manually */"
                        else:
                            # Regular tableau calculation
                            formula = calc_elem.get("formula", "")
                            # Skip pure literal-value parameter columns (formula is just a number/string)
                            if formula and re.match(r'^[\d\.\-]+$', formula.strip()):
                                # This looks like a parameter default value, not a real formula
                                # Don't add it as a calculated field to avoid false MANUAL items
                                is_calculated = False
                                formula = None

                        if is_calculated and formula is not None:
                            calculated_fields.append(CalculatedField(
                                name=name,
                                formula=formula,
                                datasource_name=ds_name,
                                compute_using_raw=compute_using_raw
                            ))

                    columns.append(ColumnInfo(
                        name=name, caption=caption, datatype=datatype,
                        role=role, is_hidden=is_hidden, is_calculated=is_calculated,
                        formula=formula, datasource_name=ds_name,
                        default_format=col_elem.get("default-format")
                    ))
                except Exception as e:
                    warnings.append(f"Error parsing column: {e}")

        return columns, calculated_fields

    # ── Worksheets ─────────────────────────────────────────────────────────────

    def _get_shelf_fields(self, text: str) -> list[str]:
        if not text:
            return []
        # Use negative lookahead to skip qualifier parts in [Table].[Field] patterns.
        # [Orders].[Sales] → only 'Sales' is captured; [Orders] is followed by '.' so skipped.
        raw = re.findall(r'\[([^\]]+)\](?!\s*\.)', text)
        cleaned: list[str] = []
        seen: set[str] = set()
        for item in raw:
            # Skip datasource reference identifiers (e.g. sqlproxy.xxxx or similar internal names)
            # They contain dots and no spaces, looking like connection string identifiers
            if re.match(r'^[\w]+\.', item) and ' ' not in item and not item.startswith('['):
                continue
            # Parse Tableau shelf encoding: agg:FieldName:code  e.g. "sum:Sales:qk" → "Sales"
            parts = item.split(':')
            if len(parts) == 3 and not parts[0].startswith('['):
                field = parts[1].strip()
            else:
                field = item.strip()

            # ── Filter Tableau-internal field names ──────────────────────────
            # 1. Tableau's internal row-level tracking field added to every view
            if field == '__tableau_internal_object_id__':
                continue
            # 2. Tableau hashed field names: BaseName_<32-char hex> e.g.
            #    Orders_ECFCA1FB690A41FE803BC071773BA862 → use "Orders" as the base
            hash_m = re.match(r'^(.+?)_([A-F0-9]{32})$', field, re.IGNORECASE)
            if hash_m:
                field = hash_m.group(1).strip()
                if not field:
                    continue
            # 3. Pure hex IDs (no readable name component)
            if re.match(r'^[A-F0-9]{32}$', field, re.IGNORECASE):
                continue
            if field and field not in seen:
                seen.add(field)
                cleaned.append(field)
        return cleaned

    def _parse_worksheets(self, root, warnings: list) -> list[WorksheetInfo]:
        worksheets: list[WorksheetInfo] = []
        # Try standard <worksheets><worksheet> structure, fall back to flat search
        worksheets_elem = root.find(".//worksheets")
        ws_elements = worksheets_elem.findall("worksheet") if worksheets_elem is not None else []
        if not ws_elements:
            ws_elements = root.findall(".//worksheet")

        for ws_elem in ws_elements:
            try:
                name = ws_elem.get("name", "Unnamed")

                # Chart type
                chart_type = "Bar"
                for mark_path in [".//mark", ".//marks/mark"]:
                    marks_elem = ws_elem.find(mark_path)
                    if marks_elem is not None:
                        mark_class = marks_elem.get("class", "bar").lower()
                        chart_type = MARK_TYPE_MAP.get(mark_class, "Bar")
                        break

                # Shelf context
                shelf_context = ShelfContext()
                rows_elem = ws_elem.find(".//rows")
                if rows_elem is not None and rows_elem.text:
                    shelf_context.rows_fields = self._get_shelf_fields(rows_elem.text)
                cols_elem = ws_elem.find(".//cols")
                if cols_elem is not None and cols_elem.text:
                    shelf_context.cols_fields = self._get_shelf_fields(cols_elem.text)

                # Filters
                filters = self._parse_worksheet_filters(ws_elem, name, warnings)

                # Encodings
                color_encoding: Optional[EncodingInfo] = None
                size_encoding: Optional[EncodingInfo] = None
                for enc_elem in ws_elem.findall(".//encoding"):
                    enc_type = enc_elem.get("type", "")
                    field = enc_elem.get("field", enc_elem.get("column", ""))
                    if enc_type == "color" and field:
                        color_encoding = EncodingInfo(
                            field_name=field, encoding_type="color",
                            color_palette=enc_elem.get("palette")
                        )
                    elif enc_type == "size" and field:
                        size_encoding = EncodingInfo(field_name=field, encoding_type="size")

                # Tooltips
                tooltip_fields: list[str] = []
                for tt_elem in ws_elem.findall(".//tooltip//field"):
                    tf = tt_elem.get("name", "")
                    if tf:
                        tooltip_fields.append(tf)

                # Title
                title: Optional[str] = None
                title_elem = ws_elem.find(".//title")
                if title_elem is not None:
                    title = "".join(title_elem.itertext()).strip() or None

                formatting = self._parse_worksheet_formatting(ws_elem)

                worksheets.append(WorksheetInfo(
                    name=name, chart_type=chart_type,
                    shelf_context=shelf_context, filters=filters,
                    color_encoding=color_encoding, size_encoding=size_encoding,
                    tooltip_fields=tooltip_fields, title=title,
                    formatting=formatting
                ))
            except Exception as e:
                warnings.append(f"Error parsing worksheet {ws_elem.get('name', 'unknown')}: {e}")

        return worksheets

    def _parse_worksheet_filters(self, ws_elem, ws_name: str, warnings: list) -> list[FilterInfo]:
        filters: list[FilterInfo] = []
        for f_elem in ws_elem.findall(".//filter"):
            try:
                field_name = f_elem.get("column", f_elem.get("field", ""))
                if not field_name:
                    continue

                filter_type = "categorical"
                values: list = []
                range_min: Optional[float] = None
                range_max: Optional[float] = None
                relative_date_period: Optional[str] = None
                is_context = f_elem.get("context", "false").lower() == "true"

                if f_elem.find("relative-date") is not None:
                    filter_type = "relative-date"
                    rd = f_elem.find("relative-date")
                    relative_date_period = rd.get("period", "year") if rd is not None else "year"
                elif f_elem.find("range") is not None:
                    filter_type = "range"
                    r = f_elem.find("range")
                    if r is not None:
                        try:
                            range_min = float(r.get("min", 0))
                        except Exception:
                            pass
                        try:
                            range_max = float(r.get("max", 100))
                        except Exception:
                            pass
                else:
                    for v_elem in f_elem.findall(".//member"):
                        v = v_elem.get("value", "")
                        if v:
                            values.append(v)

                filters.append(FilterInfo(
                    field_name=field_name, filter_type=filter_type,
                    values=values if values else None,
                    range_min=range_min, range_max=range_max,
                    relative_date_period=relative_date_period,
                    is_context_filter=is_context,
                    apply_to_worksheets=[ws_name]
                ))
            except Exception as e:
                warnings.append(f"Error parsing filter: {e}")
        return filters

    def _parse_worksheet_formatting(self, ws_elem) -> WorksheetFormatting:
        formatting = WorksheetFormatting()

        for style_elem in ws_elem.findall(".//style-rule[@element='pane']"):
            for fmt in style_elem.findall("format[@field='background-color']"):
                formatting.background_color = fmt.get("value")

        for fmt_elem in ws_elem.findall(".//format[@field='font-family']"):
            formatting.font_family = fmt_elem.get("value")

        for fmt_elem in ws_elem.findall(".//format[@field='font-size']"):
            try:
                formatting.font_size = int(fmt_elem.get("value", 10))
            except Exception:
                pass

        axis_fmt = AxisFormatting()
        for axis_elem in ws_elem.findall(".//axis"):
            axis_type = axis_elem.get("type", "")
            title_elem = axis_elem.find("title")
            if title_elem is not None:
                title_text = "".join(title_elem.itertext()).strip()
                if axis_type in ("rows", "y"):
                    axis_fmt.y_axis_title = title_text
                else:
                    axis_fmt.x_axis_title = title_text
            try:
                min_val = axis_elem.get("min")
                max_val = axis_elem.get("max")
                if min_val:
                    if axis_type in ("rows", "y"):
                        axis_fmt.y_axis_min = float(min_val)
                    else:
                        axis_fmt.x_axis_min = float(min_val)
                if max_val:
                    if axis_type in ("rows", "y"):
                        axis_fmt.y_axis_max = float(max_val)
                    else:
                        axis_fmt.x_axis_max = float(max_val)
            except Exception:
                pass

            reverse = axis_elem.get("reversed", "false").lower() == "true"
            if axis_type in ("rows", "y"):
                axis_fmt.y_axis_reverse = reverse
            else:
                axis_fmt.x_axis_reverse = reverse

        formatting.axis_formatting = axis_fmt

        legend_fmt = LegendFormatting()
        for legend_elem in ws_elem.findall(".//legend"):
            legend_fmt.show_legend = legend_elem.get("visible", "true").lower() != "false"
            legend_fmt.legend_position = legend_elem.get("position", "right")
        formatting.legend_formatting = legend_fmt

        return formatting

    # ── Dashboards ─────────────────────────────────────────────────────────────

    def _parse_dashboards(self, root, warnings: list) -> list[DashboardInfo]:
        dashboards: list[DashboardInfo] = []
        dashboards_elem = root.find(".//dashboards")
        if dashboards_elem is None:
            return dashboards

        for db_elem in dashboards_elem.findall("dashboard"):
            try:
                name = db_elem.get("name", "Dashboard")
                width, height, sizing_mode = 1000, 800, "automatic"
                size_elem = db_elem.find("size")
                if size_elem is not None:
                    try:
                        width = int(size_elem.get("maxwidth", size_elem.get("width", 1000)))
                        height = int(size_elem.get("maxheight", size_elem.get("height", 800)))
                        sizing_mode = size_elem.get("sizing-mode", "automatic")
                    except Exception:
                        pass

                zones: list[DashboardZone] = []
                for zone_id, zone_elem in enumerate(db_elem.findall(".//zone")):
                    try:
                        zones.append(DashboardZone(
                            id=zone_id,
                            zone_type=zone_elem.get("type", "worksheet"),
                            worksheet_name=zone_elem.get("name"),
                            x=int(float(zone_elem.get("x", 0))),
                            y=int(float(zone_elem.get("y", 0))),
                            w=int(float(zone_elem.get("w", 400))),
                            h=int(float(zone_elem.get("h", 300))),
                            float=zone_elem.get("is-floating", "false").lower() == "true"
                        ))
                    except Exception as e:
                        warnings.append(f"Error parsing zone: {e}")

                bg_color: Optional[str] = None
                title: Optional[str] = None
                title_elem = db_elem.find(".//title")
                if title_elem is not None:
                    title = "".join(title_elem.itertext()).strip() or None

                dashboards.append(DashboardInfo(
                    name=name,
                    size=DashboardSize(width=width, height=height, sizing_mode=sizing_mode),
                    zones=zones, title=title, background_color=bg_color
                ))
            except Exception as e:
                warnings.append(f"Error parsing dashboard: {e}")

        return dashboards

    # ── Parameters ─────────────────────────────────────────────────────────────

    def _parse_parameters(self, root, warnings: list) -> list[ParameterInfo]:
        parameters: list[ParameterInfo] = []
        for ds_elem in root.findall(".//datasource[@name='Parameters']"):
            for col_elem in ds_elem.findall(".//column"):
                try:
                    name = col_elem.get("name", "")
                    if not name:
                        continue
                    datatype = col_elem.get("datatype", "string")
                    default_value = col_elem.get("value", col_elem.get("default-value", ""))
                    display_format = col_elem.get("default-format")
                    allowable_values: list = []
                    range_min: Optional[float] = None
                    range_max: Optional[float] = None

                    for av_tag in ("aliases", "members"):
                        av_elem = col_elem.find(av_tag)
                        if av_elem is not None:
                            for m in av_elem.findall("member"):
                                v = m.get("value", "")
                                if v:
                                    allowable_values.append(v)
                            break

                    range_elem = col_elem.find("range")
                    if range_elem is not None:
                        try:
                            range_min = float(range_elem.get("min", 0))
                            range_max = float(range_elem.get("max", 100))
                        except Exception:
                            pass

                    parameters.append(ParameterInfo(
                        name=name, datatype=datatype, default_value=str(default_value),
                        allowable_values=allowable_values, range_min=range_min,
                        range_max=range_max, display_format=display_format
                    ))
                except Exception as e:
                    warnings.append(f"Error parsing parameter: {e}")
        return parameters

