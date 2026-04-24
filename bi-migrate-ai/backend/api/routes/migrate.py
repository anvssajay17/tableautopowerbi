import os
import re
import uuid
import traceback
import logging
from fastapi import APIRouter, UploadFile, File, BackgroundTasks, HTTPException
from pydantic import BaseModel

from core.parser import TwbParser, ParsedWorkbook
from core.styling_extractor import StylingExtractor
from core.partition_detector import detect_partition
from core.dependency_graph import DependencyGraph
from core.classifier import classify
from core.translation_engine import TranslationEngine
from core.validator import HeuristicValidator
from core.visual_mapper import map_visual
from core.filter_mapper import map_filter
from core.layout_mapper import map_layout, PBIPageLayout, PBIVisual
from core.data_handler import DataHandler
from core.package_writer import PbixWriter, DAXMeasure, DataConnection
from core.confidence import compute_confidence
from core.report_generator import ReportGenerator
from db.models import create_job, update_job, log_classification

logger = logging.getLogger(__name__)
router = APIRouter()

# In-process store for reports and review items
_reports: dict[str, dict] = {}
_review_items: dict[str, list] = {}

OUTPUT_DIR = os.getenv("OUTPUT_DIR", "./outputs")
os.makedirs(OUTPUT_DIR, exist_ok=True)


def _sanitize_table_name(raw: str) -> str:
    """Return a clean Power BI-compatible table name from a raw datasource name/caption."""
    if not raw:
        return "Table"
    # Strip known connection-string prefixes like 'sqlproxy.xxxxxxx'
    # If it looks like a connection string (contains dots with no spaces), take the first segment
    # unless that segment is also alphanumeric garbage
    parts = raw.split(".")
    if len(parts) > 1:
        # Use the first human-readable part (has spaces or mixed case letters)
        for part in parts:
            stripped = part.strip()
            if stripped and re.search(r'[a-zA-Z]', stripped) and not re.match(r'^[a-z0-9]+$', stripped):
                raw = stripped
                break
        else:
            # All parts look like identifiers; just use the first part
            raw = parts[0].strip()
    # Keep letters, digits, spaces and hyphens; replace everything else with space
    clean = re.sub(r'[^\w\s\-]', ' ', raw).strip()
    clean = re.sub(r'\s+', ' ', clean).strip()
    return clean[:64] or "Table"


class MigrateResponse(BaseModel):
    job_id: str
    status: str
    filename: str


@router.post("/migrate", response_model=MigrateResponse)
async def migrate(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    filename = file.filename or "workbook"
    ext = filename.lower().split(".")[-1]
    if ext not in ("twb", "twbx"):
        raise HTTPException(status_code=400, detail="Only .twb and .twbx files are supported")

    job_id = str(uuid.uuid4())
    await create_job(job_id, filename)

    file_bytes = await file.read()
    background_tasks.add_task(run_pipeline, job_id, file_bytes, filename)
    return MigrateResponse(job_id=job_id, status="pending", filename=filename)


async def run_pipeline(job_id: str, file_bytes: bytes, filename: str):
    # ── Pre-initialise all variables so later stages don't crash on NameError ──
    parsed = ParsedWorkbook(file_type="twb")
    styles: dict = {}
    dep_graph = DependencyGraph()
    classifications: dict = {}
    primary_ds_name = "Query"
    primary_table_name = "Table"
    ds_table_name_map: dict[str, str] = {}
    available_columns: list[str] = []
    ordered_fields: list = []
    translation_results: list = []
    confidence_bands: list[str] = []
    translated_count = 0
    manual_count = 0
    review_items: list[dict] = []
    visual_mappings_list: list = []
    visual_mappings_by_ws: dict = {}
    filter_mappings_by_field: dict = {}
    filter_mappings_list: list = []
    pages: list = []
    data_connections: list[DataConnection] = []
    embedded_tables: list = []
    dax_measures: list[DAXMeasure] = []
    extractor = StylingExtractor()
    engine = TranslationEngine()
    validator = HeuristicValidator()
    out_path = os.path.join(OUTPUT_DIR, f"{job_id}.zip")

    try:
        # ── Stage 1: Parse XML ───────────────────────────────────────────────
        try:
            await update_job(job_id, status="running", current_stage=1,
                             stage_name="Parsing Tableau XML")
            parser = TwbParser()
            parsed = parser.parse(file_bytes, filename)
            primary_ds_name = parsed.datasources[0].name if parsed.datasources else "Query"
            # Build a mapping from internal datasource name → clean table name using caption
            ds_table_name_map: dict[str, str] = {}
            for _ds in parsed.datasources:
                caption = _ds.caption if (_ds.caption and _ds.caption != _ds.name) else _ds.name
                ds_table_name_map[_ds.name] = _sanitize_table_name(caption)
            primary_table_name = ds_table_name_map.get(primary_ds_name, _sanitize_table_name(primary_ds_name))
            available_columns = [c.name for c in parsed.columns]
            logger.info(
                f"Job {job_id} stage 1 OK — "
                f"{len(parsed.calculated_fields)} calc fields, "
                f"{len(parsed.worksheets)} worksheets"
            )
        except Exception as e:
            logger.error(f"Job {job_id} stage 1 error: {e}")
            await update_job(job_id, error_message=f"Parse warning: {e}")

        # ── Stage 2: Styling ─────────────────────────────────────────────────
        try:
            await update_job(job_id, current_stage=2,
                             stage_name="Extracting visual styles and encodings")
            for ws in parsed.worksheets:
                styles[ws.name] = extractor.extract(ws)
        except Exception as e:
            logger.warning(f"Job {job_id} stage 2 warning: {e}")

        # ── Stage 3: Partition detection ─────────────────────────────────────
        try:
            await update_job(job_id, current_stage=3,
                             stage_name="Detecting table calculation partitions")
            for cf in parsed.calculated_fields:
                for ws in parsed.worksheets:
                    try:
                        detect_partition(cf, ws, parsed.columns)
                    except Exception:
                        pass
                    break  # only first worksheet needed
        except Exception as e:
            logger.warning(f"Job {job_id} stage 3 warning: {e}")

        # ── Stage 4: Dependency graph ────────────────────────────────────────
        try:
            await update_job(job_id, current_stage=4,
                             stage_name="Building formula dependency graph")
            dep_graph.build(parsed.columns, parsed.calculated_fields)
            # Register parameters so formulas that reference them aren't flagged unresolvable
            if parsed.parameters:
                dep_graph.register_parameters(parsed.parameters)
        except Exception as e:
            logger.warning(f"Job {job_id} stage 4 warning: {e}")

        # ── Stage 5: Classify ────────────────────────────────────────────────
        try:
            await update_job(job_id, current_stage=5, stage_name="Classifying formulas")
            for cf in parsed.calculated_fields:
                try:
                    flags: list[str] = []
                    if dep_graph.is_in_cycle(cf.name):
                        flags.append("MANUAL_cycle")
                    if dep_graph.has_calc_dependencies(cf.name):
                        flags.append("dependency_on_calc")
                    if dep_graph.is_unresolvable(cf.name, cf.formula):
                        flags.append("MANUAL_unresolvable")
                    result = classify(cf.formula, cf.name, flags)
                    classifications[cf.name] = result
                    await log_classification(cf.name, cf.formula[:200], result.bucket, result.reason)
                except Exception as inner_e:
                    logger.warning(f"Job {job_id} classify field {cf.name!r}: {inner_e}")
        except Exception as e:
            logger.warning(f"Job {job_id} stage 5 warning: {e}")

        # ── Stage 6: Translate to DAX ────────────────────────────────────────
        try:
            await update_job(job_id, current_stage=6,
                             stage_name="Translating calculated fields to DAX (rule engine)",
                             total_formulas=len(parsed.calculated_fields))

            # Build translation order from dependency graph
            translation_order = dep_graph.get_translation_order()
            for norm_name in translation_order:
                for cf in parsed.calculated_fields:
                    cf_norm = re.sub(r'[\[\]\s]+', '', cf.name).lower()
                    if cf_norm == norm_name:
                        ordered_fields.append(cf)
                        break
            for cf in parsed.calculated_fields:
                if cf not in ordered_fields:
                    ordered_fields.append(cf)

            for cf in ordered_fields:
                try:
                    classification = classifications.get(cf.name)
                    bucket = classification.bucket if classification else "SAFE"
                    ds_name = cf.datasource_name or primary_ds_name
                    # Use clean caption-based table name for DAX output
                    table_name = ds_table_name_map.get(ds_name, _sanitize_table_name(ds_name))

                    tr = engine.translate(cf.formula, cf.name, table_name, available_columns, bucket)
                    vr = validator.validate(tr.dax_formula, cf.formula, bucket)

                    mem_match = tr.translation_source == "seed_memory"
                    cr = compute_confidence(cf.formula, bucket, bucket, tr.translation_source,
                                           mem_match, 0, 0)
                    confidence_bands.append(cr.band)

                    if not tr.needs_manual_review:
                        translated_count += 1
                    else:
                        manual_count += 1

                    # Deduplicate warnings: merge translation warnings + validator warnings, remove dupes
                    all_warnings = list(dict.fromkeys(
                        tr.warnings + [w.message for w in vr.warnings if w.severity != "info"]
                    ))

                    review_items.append({
                        "id": tr.reproducibility_id,
                        "item_type": "formula",
                        "field_name": cf.name,
                        "tableau_formula": cf.formula,
                        "dax_formula": tr.dax_formula,
                        "confidence_label": tr.confidence_label,
                        "confidence_score": cr.score,
                        "confidence_band": cr.band,
                        "confidence_breakdown": cr.breakdown.model_dump(),
                        "translation_source": tr.translation_source,
                        "warnings": all_warnings,
                        "explanation": tr.explanation,
                        "needs_manual_review": tr.needs_manual_review,
                        "bucket": bucket,
                    })
                    translation_results.append(tr)
                except Exception as inner_e:
                    logger.warning(f"Job {job_id} translate field {cf.name!r}: {inner_e}")
                    manual_count += 1

            await update_job(job_id, translated_formulas=translated_count, manual_items=manual_count)
            logger.info(f"Job {job_id} stage 6 OK — {translated_count} translated, {manual_count} manual")
        except Exception as e:
            logger.warning(f"Job {job_id} stage 6 warning: {e}")

        # ── Stage 7: Map visuals ─────────────────────────────────────────────
        try:
            await update_job(job_id, current_stage=7,
                             stage_name="Mapping visual types and styling")
            for ws in parsed.worksheets:
                try:
                    style = styles.get(ws.name) or extractor.extract(ws)
                    # Build field-role lookup so visual_mapper can detect horizontal bars
                    col_roles = {
                        c.name.strip("[]"): c.role
                        for c in parsed.columns
                        if c.role in ("dimension", "measure")
                    }
                    # Only non-calculated columns land as TMSL columns; pass them so
                    # visual_mapper can filter prototypeQuery.Select to avoid Missing_References
                    tmsl_cols = [c.name.strip("[]") for c in parsed.columns if not getattr(c, 'is_calculated', False)]
                    vm = map_visual(ws, style, entity_name=primary_table_name, col_roles=col_roles, available_columns=tmsl_cols)
                    visual_mappings_list.append(vm)
                    visual_mappings_by_ws[ws.name] = vm
                    review_items.append({
                        "id": f"visual-{ws.name}",
                        "item_type": "visual",
                        "worksheet_name": ws.name,
                        "tableau_chart_type": vm.tableau_chart_type,
                        "pbi_visual_type": vm.pbi_visual_type,
                        "confidence": vm.confidence,
                        "manual_review_required": vm.pbi_visual_type in ("manual", "tableEx"),
                        "notes": "; ".join(vm.notes) if vm.notes else "",
                        "field_mappings": {fm.tableau_field: fm.pbi_role for fm in vm.field_mappings},
                    })
                except Exception as inner_e:
                    logger.warning(f"Job {job_id} map visual {ws.name!r}: {inner_e}")
        except Exception as e:
            logger.warning(f"Job {job_id} stage 7 warning: {e}")

        # ── Stage 8: Map filters ─────────────────────────────────────────────
        try:
            await update_job(job_id, current_stage=8,
                             stage_name="Mapping filters to slicers")
            seen_filter_ids: set[str] = set()
            for ws in parsed.worksheets:
                style = styles.get(ws.name) or extractor.extract(ws)
                for f in ws.filters:
                    try:
                        fid = f"filter-{f.field_name}-{ws.name}"
                        fm = map_filter(f, ws, style, parsed.columns, entity_name=primary_table_name)
                        filter_mappings_by_field[f.field_name] = fm
                        filter_mappings_list.append(fm)
                        if fid not in seen_filter_ids:
                            seen_filter_ids.add(fid)
                            review_items.append({
                                "id": fid,
                                "item_type": "filter",
                                "field_name": f.field_name,
                                "worksheet_name": ws.name,
                                "tableau_filter_type": fm.tableau_filter_type,
                                "pbi_slicer_type": fm.pbi_filter_type,
                                "confidence": fm.confidence,
                                "notes": "; ".join(fm.notes) if fm.notes else "",
                            })
                    except Exception as inner_e:
                        logger.warning(f"Job {job_id} map filter {f.field_name!r}: {inner_e}")
        except Exception as e:
            logger.warning(f"Job {job_id} stage 8 warning: {e}")

        # Store all review items — done after both visuals and filters are appended
        _review_items[job_id] = review_items
        logger.info(f"Job {job_id} review items: {len(review_items)} total "
                    f"({sum(1 for i in review_items if i['item_type']=='formula')} formulas, "
                    f"{sum(1 for i in review_items if i['item_type']=='visual')} visuals, "
                    f"{sum(1 for i in review_items if i['item_type']=='filter')} filters)")

        # ── Stage 9: Layout ──────────────────────────────────────────────────
        try:
            await update_job(job_id, current_stage=9,
                             stage_name="Reconstructing dashboard layout")
            if parsed.dashboards:
                for db in parsed.dashboards:
                    page = map_layout(db, visual_mappings_by_ws, filter_mappings_by_field, {})
                    pages.append(page)
            else:
                for i, ws in enumerate(parsed.worksheets):
                    vm = visual_mappings_by_ws.get(ws.name)
                    if vm:
                        pages.append(PBIPageLayout(
                            page_name=ws.name, display_name=ws.name,
                            width=1280, height=720, background_color="#FFFFFF",
                            visuals=[PBIVisual(x=20, y=20, width=800, height=500,
                                               z_index=i, visual_config=dict(vm.pbi_visual_config))]
                        ))
        except Exception as e:
            logger.warning(f"Job {job_id} stage 9 warning: {e}")

        # ── Stage 10: Data connections ───────────────────────────────────────
        try:
            await update_job(job_id, current_stage=10,
                             stage_name="Processing data connections")
            data_handler = DataHandler()
            for ds in parsed.datasources:
                try:
                    dr = await data_handler.process(ds, parsed.embedded_data_sources, file_bytes)
                    if dr.connection_type == "directquery" and dr.connection_string:
                        data_connections.append(DataConnection(
                            name=ds.name,
                            connection_string=dr.connection_string,
                            provider="System.Data.OleDb"
                        ))
                    elif dr.connection_type == "import" and dr.embedded_tables:
                        embedded_tables.extend(dr.embedded_tables)
                except Exception as inner_e:
                    logger.warning(f"Job {job_id} data connection {ds.name!r}: {inner_e}")
        except Exception as e:
            logger.warning(f"Job {job_id} stage 10 warning: {e}")

        # Build DAX measures
        for cf, tr in zip(ordered_fields, translation_results):
            ds_name = cf.datasource_name or primary_ds_name
            table_name = ds_table_name_map.get(ds_name, _sanitize_table_name(ds_name))
            dax_measures.append(DAXMeasure(
                name=cf.name.strip("[]"),
                expression=tr.dax_formula,
                table_name=table_name,
            ))

        # ── Auto-generate implicit SUM/DISTINCTCOUNT measures ──────────────
        # In Tableau, dragging a measure field onto a shelf implicitly applies SUM.
        # Power BI best practice uses explicit DAX measures. Scan every worksheet's
        # shelf fields and create a "Total {Field}" measure for any measure-role
        # column that doesn't already have an explicit calculated field measure.
        try:
            existing_measure_names = {m.name.lower() for m in dax_measures}
            # Build a lookup: clean field name → ColumnInfo
            col_by_name: dict[str, object] = {}
            for col in parsed.columns:
                col_by_name[col.name.strip("[]").lower()] = col
                if col.caption:
                    col_by_name[col.caption.lower()] = col

            for ws in parsed.worksheets:
                sc = ws.shelf_context
                all_shelf = sc.rows_fields + sc.cols_fields + sc.marks_fields
                for field_name in dict.fromkeys(all_shelf):
                    col_info = col_by_name.get(field_name.lower())
                    if col_info is None:
                        continue
                    if getattr(col_info, 'is_calculated', False):
                        continue  # already has an explicit DAX measure
                    if getattr(col_info, 'role', 'dimension') != 'measure':
                        continue  # dimensions don't need implicit SUM
                    measure_name = f"Total {field_name}"
                    if measure_name.lower() in existing_measure_names:
                        continue  # already created
                    existing_measure_names.add(measure_name.lower())
                    ds_name = getattr(col_info, 'datasource_name', primary_ds_name) or primary_ds_name
                    tbl = ds_table_name_map.get(ds_name, _sanitize_table_name(ds_name))
                    dax_measures.append(DAXMeasure(
                        name=measure_name,
                        expression=f"SUM('{tbl}'[{field_name}])",
                        table_name=tbl,
                        format_string="#,##0.00",
                    ))
                    logger.info(f"Job {job_id} auto-generated measure: {measure_name!r}")
        except Exception as e:
            logger.warning(f"Job {job_id} auto-measure generation warning: {e}")

        # ── Stage 11: Write .pbix ────────────────────────────────────────────
        try:
            await update_job(job_id, current_stage=11,
                             stage_name="Assembling Power BI file")
            writer = PbixWriter()
            # Remap column datasource_name to clean table names before writing
            clean_columns = []
            for col in parsed.columns:
                import copy
                c = copy.copy(col)
                c.datasource_name = ds_table_name_map.get(col.datasource_name, col.datasource_name)
                clean_columns.append(c)
            writer.write(pages, dax_measures, data_connections, embedded_tables, out_path,
                         source_columns=clean_columns)
        except Exception as e:
            logger.warning(f"Job {job_id} stage 11 warning: {e}")
            out_path = ""

        # ── Generate report ──────────────────────────────────────────────────
        try:
            report_gen = ReportGenerator()
            report = report_gen.generate(
                job_id=job_id,
                parsed_workbook=parsed,
                translation_results=translation_results,
                visual_mappings=visual_mappings_list,
                filter_mappings=filter_mappings_list,
                confidence_bands=confidence_bands,
            )
            _reports[job_id] = report.model_dump()
        except Exception as e:
            logger.warning(f"Job {job_id} report generation warning: {e}")
            _reports[job_id] = {
                "job_id": job_id,
                "v1_coverage_note": "Report generation encountered an error. Core migration completed.",
                "total_fields": len(parsed.calculated_fields),
                "translated_count": translated_count,
                "manual_count": manual_count,
                "manual_items": [],
                "warnings": [str(e)],
            }

        await update_job(
            job_id,
            status="completed",
            current_stage=11,
            stage_name="Completed",
            output_path=out_path,
            translated_formulas=translated_count,
            manual_items=manual_count,
        )
        logger.info(f"Job {job_id} completed successfully")

    except Exception as e:
        tb = traceback.format_exc()
        logger.error(f"Pipeline fatal error for job {job_id}: {tb}")
        _review_items.setdefault(job_id, review_items)
        await update_job(job_id, status="failed", error_message=str(e))


def get_reports() -> dict:
    return _reports


def get_review_items() -> dict:
    return _review_items


