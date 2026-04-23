from typing import Optional
from pydantic import BaseModel
from .parser import WorksheetInfo

DEFAULT_PALETTE = [
    "#4E79A7", "#F28E2B", "#E15759", "#76B7B2",
    "#59A14F", "#EDC948", "#B07AA1", "#FF9DA7",
    "#9C755F", "#BAB0AC"
]
COLOR_BLIND_PALETTE = [
    "#1170AA", "#FC7D0B", "#A3ACB9", "#57606C",
    "#5FA2CE", "#C85200", "#7B848F", "#A3CDE9",
    "#FFB6A0", "#D9E4EE"
]
SEATTLE_GRAYS_PALETTE = [
    "#767F8B", "#B3B7BE", "#5C6371", "#E0E2E6",
    "#444952", "#C3C7CE", "#898E96", "#CCCED3",
    "#333840", "#DADDE0"
]
TABLEAU_PALETTE_MAP = {
    "Color Blind": COLOR_BLIND_PALETTE,
    "color_blind": COLOR_BLIND_PALETTE,
    "Seattle Grays": SEATTLE_GRAYS_PALETTE,
    "seattle_grays": SEATTLE_GRAYS_PALETTE,
}
FONT_MAP = {
    "Tableau Book": "Segoe UI",
    "tableau book": "Segoe UI",
    "Tableau Light": "Segoe UI Light",
    "tableau light": "Segoe UI Light",
    "Tableau Medium": "Segoe UI Semibold",
    "tableau medium": "Segoe UI Semibold",
}


class CompleteVisualStyle(BaseModel):
    background_color: str = "#FFFFFF"
    plot_area_color: str = "#FFFFFF"
    font_family: str = "Segoe UI"
    font_size: int = 10
    title_text: Optional[str] = None
    title_font_family: str = "Segoe UI"
    title_font_size: int = 12
    title_font_color: str = "#333333"
    title_background: Optional[str] = None
    axis_x_title: Optional[str] = None
    axis_x_font_size: int = 10
    axis_x_font_color: str = "#666666"
    axis_x_show_gridlines: bool = True
    axis_x_gridline_color: str = "#DDDDDD"
    axis_x_min: Optional[float] = None
    axis_x_max: Optional[float] = None
    axis_x_reverse: bool = False
    axis_x_format: Optional[str] = None
    axis_y_title: Optional[str] = None
    axis_y_font_size: int = 10
    axis_y_font_color: str = "#666666"
    axis_y_show_gridlines: bool = True
    axis_y_gridline_color: str = "#DDDDDD"
    axis_y_min: Optional[float] = None
    axis_y_max: Optional[float] = None
    axis_y_reverse: bool = False
    axis_y_format: Optional[str] = None
    legend_visible: bool = True
    legend_position: str = "right"
    legend_font_size: int = 10
    legend_font_color: str = "#333333"
    marks_color: str = "#4E79A7"
    marks_opacity: float = 1.0
    marks_size: int = 3
    data_label_visible: bool = False
    data_label_font_size: int = 9
    data_label_font_color: str = "#333333"
    color_palette: list[str] = []
    zero_line_visible: bool = True
    zero_line_color: str = "#AAAAAA"
    border_visible: bool = False
    border_color: Optional[str] = None
    tooltip_fields: list[str] = []


class StylingExtractor:
    def extract(self, worksheet: WorksheetInfo, raw_xml_element=None) -> CompleteVisualStyle:
        style = CompleteVisualStyle()
        style.title_text = worksheet.title or worksheet.name
        style.tooltip_fields = worksheet.tooltip_fields

        fmt = worksheet.formatting

        if fmt.background_color:
            style.background_color = fmt.background_color
            style.plot_area_color = fmt.background_color

        if fmt.font_family:
            style.font_family = FONT_MAP.get(fmt.font_family, fmt.font_family)
        if fmt.font_size:
            style.font_size = fmt.font_size

        if fmt.title_font_family:
            style.title_font_family = FONT_MAP.get(fmt.title_font_family, fmt.title_font_family)
        if fmt.title_font_size:
            style.title_font_size = fmt.title_font_size
        if fmt.title_font_color:
            style.title_font_color = fmt.title_font_color

        af = fmt.axis_formatting
        style.axis_x_title = af.x_axis_title
        style.axis_x_font_size = af.x_axis_font_size
        style.axis_x_show_gridlines = af.x_show_grid_lines
        style.axis_x_min = af.x_axis_min
        style.axis_x_max = af.x_axis_max
        style.axis_x_reverse = af.x_axis_reverse
        style.axis_x_format = af.x_axis_format

        style.axis_y_title = af.y_axis_title
        style.axis_y_font_size = af.y_axis_font_size
        style.axis_y_show_gridlines = af.y_show_grid_lines
        style.axis_y_min = af.y_axis_min
        style.axis_y_max = af.y_axis_max
        style.axis_y_reverse = af.y_axis_reverse
        style.axis_y_format = af.y_axis_format

        lf = fmt.legend_formatting
        style.legend_visible = lf.show_legend
        style.legend_position = lf.legend_position

        if fmt.marks_color:
            style.marks_color = fmt.marks_color
        style.marks_opacity = fmt.marks_opacity
        style.marks_size = fmt.marks_size
        style.data_label_visible = fmt.show_marks_labels

        if worksheet.color_encoding and worksheet.color_encoding.color_palette:
            palette_name = worksheet.color_encoding.color_palette
            style.color_palette = TABLEAU_PALETTE_MAP.get(palette_name, DEFAULT_PALETTE)
        else:
            style.color_palette = DEFAULT_PALETTE

        gf = fmt.grid_lines
        style.zero_line_visible = gf.show_zero_line
        if gf.row_divider_color:
            style.axis_y_gridline_color = gf.row_divider_color
        if gf.col_divider_color:
            style.axis_x_gridline_color = gf.col_divider_color

        return style
