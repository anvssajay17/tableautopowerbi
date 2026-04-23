from pydantic import BaseModel
from .parser import DashboardInfo


class PBIVisual(BaseModel):
    x: int
    y: int
    width: int
    height: int
    z_index: int
    visual_config: dict


class PBIPageLayout(BaseModel):
    page_name: str
    display_name: str
    width: int
    height: int
    background_color: str
    visuals: list[PBIVisual] = []


def map_layout(
    dashboard: DashboardInfo,
    visual_mappings: dict,   # worksheet_name -> VisualMapping
    filter_mappings: dict,   # field_name -> FilterMapping
    slicer_positions: dict,  # field_name -> (x, y)
) -> PBIPageLayout:
    orig_w = dashboard.size.width or 1000
    orig_h = dashboard.size.height or 800
    sizing_mode = dashboard.size.sizing_mode

    # Use the Tableau dashboard's actual pixel dimensions for the PBI canvas.
    # This preserves the exact aspect ratio and visual proportions.
    out_w, out_h = orig_w, orig_h

    # Tableau zone x/y/w/h are stored in 1/100th-pixel units — divide by 100.
    # No additional scaling is needed since the canvas size matches.
    TABLEAU_COORD_SCALE = 100  # Tableau raw units → actual pixels

    bg_color = dashboard.background_color or "#FFFFFF"
    visuals: list[PBIVisual] = []

    # Deduplicate zones: only one visual per worksheet (first occurrence wins).
    # The Tableau zone hierarchy (.//zone) produces multiple entries for the same
    # worksheet when layout containers nest zones at multiple depths.
    known_worksheets = set(visual_mappings.keys())
    seen_worksheets: set[str] = set()

    for zone in dashboard.zones:
        ws_name = zone.worksheet_name
        # Skip container/layout zones (no worksheet name or not in our visual mappings)
        if not ws_name or ws_name.strip() == '' or ws_name not in known_worksheets:
            continue
        # First occurrence of each worksheet wins — discard all duplicates
        if ws_name in seen_worksheets:
            continue
        seen_worksheets.add(ws_name)

        # Convert from Tableau 1/100th-pixel units to actual pixels
        x = max(0, int(zone.x / TABLEAU_COORD_SCALE))
        y = max(0, int(zone.y / TABLEAU_COORD_SCALE))
        w = max(50, int(zone.w / TABLEAU_COORD_SCALE))
        h = max(50, int(zone.h / TABLEAU_COORD_SCALE))
        z = (10 + zone.id) if zone.float else zone.id

        vm = visual_mappings[ws_name]
        config = dict(vm.pbi_visual_config)
        # Update layout position inside the visual config
        if config.get("layouts"):
            config["layouts"][0]["position"].update({
                "x": 0, "y": 0, "width": w, "height": h
            })
        visuals.append(PBIVisual(x=x, y=y, width=w, height=h, z_index=z, visual_config=config))

    # Place slicers at right edge (10px margin)
    slicer_x = max(0, out_w - 210)
    slicer_y = 20
    for field_name, fm in filter_mappings.items():
        # Use provided position if available
        if field_name in slicer_positions:
            sx, sy = slicer_positions[field_name]
        else:
            sx, sy = slicer_x, slicer_y
            slicer_y += 160 + 10

        slicer_config = fm.pbi_slicer_config
        visuals.append(PBIVisual(
            x=int(sx), y=int(sy), width=190, height=150,
            z_index=100,
            visual_config={"singleVisual": slicer_config}
        ))

    return PBIPageLayout(
        page_name=dashboard.name,
        display_name=dashboard.name,
        width=out_w,
        height=out_h,
        background_color=bg_color,
        visuals=visuals,
    )
