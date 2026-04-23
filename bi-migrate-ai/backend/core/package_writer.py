"""Migration package writer.

Produces a downloadable .zip containing everything needed to open the migrated
report in Power BI Desktop. Uses well-documented, schema-validated formats:

  - data-model.bim        — TMSL (Tabular Model Scripting Language) JSON.
                            Standard format used by SSAS, AAS, Tabular Editor,
                            and Power BI. Importable into PBI Desktop via
                            Tabular Editor's "Save to Folder/.bim" workflow.
  - report-layout.json    — Our visual mappings (informational; user recreates
                            visuals in PBI Desktop).
  - dax-measures.txt      — All DAX measures, one per line, ready to paste.
  - connections.txt       — Source connection strings for the user to recreate.
  - README.md             — Step-by-step instructions.
"""

import json
import os
import tempfile
import zipfile
from typing import Optional
from pydantic import BaseModel
from .layout_mapper import PBIPageLayout
from .data_handler import EmbeddedTable
from . import pbix_writer as _pbix_writer_mod


class DAXMeasure(BaseModel):
    name: str
    expression: str
    table_name: str
    format_string: Optional[str] = None


class DataConnection(BaseModel):
    name: str
    connection_string: str
    provider: str = "System.Data.OleDb"


DATATYPE_MAP = {
    "string": "string",
    "integer": "int64",
    "real": "double",
    "float": "double",
    "date": "dateTime",
    "datetime": "dateTime",
    "boolean": "boolean",
    "bool": "boolean",
}


def _summarize_for(dt: str) -> str:
    return "sum" if dt in ("int64", "double", "decimal") else "none"


class PbixWriter:
    """Public interface kept the same as before for backward compatibility.
    Now writes a .zip migration package instead of a .pbit / .pbix.
    """

    def write(
        self,
        pages: list[PBIPageLayout],
        dax_measures: list[DAXMeasure],
        data_connections: list[DataConnection],
        embedded_tables: list[EmbeddedTable],
        output_path: str,
        source_columns: Optional[list] = None,
    ) -> str:
        os.makedirs(os.path.dirname(output_path) if os.path.dirname(output_path) else ".", exist_ok=True)

        bim_model = self._build_bim_model(dax_measures, embedded_tables, source_columns or [])
        layout = self._build_layout(pages)
        measures_txt = self._format_measures_txt(dax_measures)
        connections_txt = self._format_connections_txt(data_connections)
        readme_md = self._readme(len(dax_measures), len(pages), len(data_connections))

        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("data-model.bim", json.dumps(bim_model, ensure_ascii=False, indent=2))
            zf.writestr("report-layout.json", json.dumps(layout, ensure_ascii=False, indent=2))
            zf.writestr("dax-measures.txt", measures_txt)
            zf.writestr("connections.txt", connections_txt)
            zf.writestr("README.md", readme_md)

            # Also generate a .pbit (Power BI Template) so the user can double-click to open
            # in Power BI Desktop. If generation fails for any reason, the manual-assembly
            # files above still let the user complete the migration via Tabular Editor.
            try:
                pbit_bytes = self._build_pbit_bytes(
                    pages, dax_measures, data_connections, embedded_tables, source_columns or []
                )
                zf.writestr("report.pbit", pbit_bytes)
            except Exception as e:  # pragma: no cover - defensive
                zf.writestr("report.pbit.ERROR.txt",
                            f"Could not generate .pbit automatically: {e}\n"
                            "Use the data-model.bim + Tabular Editor flow described in README.md.\n")

        return output_path

    def _build_pbit_bytes(self, pages, dax_measures, data_connections, embedded_tables, source_columns) -> bytes:
        """Generate a .pbit in memory using the dedicated pbit writer and return raw bytes."""
        tmp_path = os.path.join(tempfile.gettempdir(), f"_bma_{os.getpid()}_{id(self)}.pbit")
        try:
            pbit_writer = _pbix_writer_mod.PbixWriter()
            # Map our DAXMeasure / DataConnection to the pbit_writer's equivalents (same shape)
            pbit_measures = [
                _pbix_writer_mod.DAXMeasure(
                    name=m.name, expression=m.expression,
                    table_name=m.table_name, format_string=m.format_string,
                ) for m in dax_measures
            ]
            pbit_conns = [
                _pbix_writer_mod.DataConnection(
                    name=c.name, connection_string=c.connection_string, provider=c.provider,
                ) for c in data_connections
            ]
            pbit_writer.write(pages, pbit_measures, pbit_conns, embedded_tables, tmp_path,
                              source_columns=source_columns)
            with open(tmp_path, "rb") as f:
                return f.read()
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass

    def _build_bim_model(self, dax_measures, embedded_tables, source_columns):
        tables: dict[str, dict] = {}

        for et in embedded_tables:
            tables[et.table_name] = {"name": et.table_name, "columns": [], "measures": []}
            for col in et.columns:
                dt = DATATYPE_MAP.get(col.datatype.lower(), "string")
                tables[et.table_name]["columns"].append({
                    "name": col.name, "dataType": dt,
                    "sourceColumn": col.name, "summarizeBy": _summarize_for(dt),
                })

        for col in source_columns:
            if getattr(col, 'is_calculated', False):
                continue
            tn = getattr(col, 'datasource_name', '') or 'Table'
            if tn not in tables:
                tables[tn] = {"name": tn, "columns": [], "measures": []}
            cn = col.name.strip('[]')
            if any(c["name"] == cn for c in tables[tn]["columns"]):
                continue
            dt = DATATYPE_MAP.get((col.datatype or 'string').lower(), "string")
            tables[tn]["columns"].append({
                "name": cn, "dataType": dt,
                "sourceColumn": cn, "summarizeBy": _summarize_for(dt),
                "isHidden": getattr(col, 'is_hidden', False),
            })

        for m in dax_measures:
            if m.table_name not in tables:
                tables[m.table_name] = {"name": m.table_name, "columns": [], "measures": []}
            tables[m.table_name]["measures"].append({
                "name": m.name,
                "expression": m.expression,
                "formatString": m.format_string or "",
            })

        if not tables:
            tables["Query"] = {"name": "Query", "columns": [], "measures": []}

        for t in tables.values():
            if not t["columns"]:
                t["columns"].append({"name": "Placeholder", "dataType": "string",
                                     "sourceColumn": "Placeholder", "summarizeBy": "none"})

        bim_tables = []
        for t in tables.values():
            col_decls = ", ".join(f'{c["name"]} = text' for c in t["columns"])
            m_expr = (
                "let\n"
                f"    Source = #table(type table [{col_decls}], {{}})\n"
                "in\n"
                "    Source"
            )
            bim_tables.append({
                "name": t["name"],
                "columns": t["columns"],
                "measures": t["measures"],
                "partitions": [{
                    "name": t["name"],
                    "mode": "import",
                    "source": {"type": "m", "expression": m_expr.split("\n")},
                }],
            })

        return {
            "name": "SemanticModel",
            "compatibilityLevel": 1567,
            "model": {
                "culture": "en-US",
                "dataAccessOptions": {"legacyRedirects": True, "returnErrorValuesAsNull": True},
                "defaultPowerBIDataSourceVersion": "powerBI_V3",
                "sourceQueryCulture": "en-US",
                "tables": bim_tables,
                "relationships": [],
                "cultures": [{
                    "name": "en-US",
                    "linguisticMetadata": {
                        "content": {"Version": "1.0.0", "Language": "en-US"},
                        "contentType": "json",
                    }
                }],
                "annotations": [
                    {"name": "PBI_QueryOrder", "value": json.dumps([t["name"] for t in bim_tables])},
                    {"name": "__PBI_TimeIntelligenceEnabled", "value": "1"},
                ],
            },
        }

    def _build_layout(self, pages):
        out = {"pages": []}
        for p in pages:
            out["pages"].append({
                "name": p.display_name,
                "width": p.width,
                "height": p.height,
                "background_color": p.background_color,
                "visuals": [
                    {
                        "x": v.x, "y": v.y,
                        "width": v.width, "height": v.height,
                        "z_index": v.z_index,
                        "config": v.visual_config,
                    } for v in p.visuals
                ],
            })
        return out

    def _format_measures_txt(self, measures):
        lines = ["# DAX Measures", "# Copy each measure into Power BI Desktop via Modeling > New Measure", ""]
        for m in measures:
            lines.append(f"-- Table: {m.table_name}")
            if m.format_string:
                lines.append(f"-- Format: {m.format_string}")
            lines.append(f"{m.name} = {m.expression}")
            lines.append("")
        return "\n".join(lines)

    def _format_connections_txt(self, connections):
        if not connections:
            return "(No data connections — workbook used embedded data only.)\n"
        lines = ["# Source Data Connections", "# Recreate these via Power BI Desktop > Get Data", ""]
        for c in connections:
            lines.append(f"Name: {c.name}")
            lines.append(f"Provider: {c.provider}")
            lines.append(f"Connection: {c.connection_string}")
            lines.append("")
        return "\n".join(lines)

    def _readme(self, n_measures, n_pages, n_conns):
        return f"""# Power BI Migration Package

Generated by **BI Migrate AI** from your Tableau workbook.

## Quick start (recommended)

1. **Double-click `report.pbit`** to open it in Power BI Desktop.
2. When prompted for parameters, click **Load** (defaults are fine).
3. Connect your real data source (`Home > Transform data > Data source settings`)
   matching the table names you see in the model.
4. **Refresh** (`Home > Refresh`) to populate the {n_pages} report page(s).
5. **Save As** `.pbix` to keep the data-bound version.

> If Power BI Desktop says the `.pbit` is incompatible, update Power BI Desktop
> from the Microsoft Store (free) and try again, or fall back to the manual
> path below using `data-model.bim`.

## Contents

| File | Purpose |
|------|---------|
| `report.pbit`        | Power BI Template — open directly in Power BI Desktop. |
| `data-model.bim`     | Tabular data model (TMSL JSON) — for Tabular Editor users. |
| `report-layout.json` | Visual layout reference for {n_pages} report page(s). |
| `dax-measures.txt`   | All {n_measures} DAX measures in plain text (one per measure). |
| `connections.txt`    | Source data connection strings ({n_conns} connection(s)). |

## Manual path — using Tabular Editor (free)

Use this if `report.pbit` does not open in your version of Power BI Desktop.

1. **Install Tabular Editor 2** (free, open source):
   <https://github.com/TabularEditor/TabularEditor/releases/latest>

2. **Open Power BI Desktop** and create a new blank report.

3. **Set up data sources** as listed in `connections.txt`
   (`Home > Get Data`). Import at least one table — this initializes the model.

4. **Open Tabular Editor** from PBI Desktop:
   `External Tools > Tabular Editor` (appears once Tabular Editor is installed).

5. In Tabular Editor: `File > Import > .bim file` and select `data-model.bim`.

6. **File > Save** in Tabular Editor — this writes the model into your PBIX.

7. Back in Power BI Desktop: refresh the model (`Home > Refresh`).

8. Recreate the visuals using `report-layout.json` as a guide
   (visual positions, types, and field bindings are documented there).

## Alternative — manual DAX paste

1. Open Power BI Desktop with your data sources connected.
2. Open `dax-measures.txt`.
3. For each measure: `Modeling > New Measure`, paste the expression, save.
"""
