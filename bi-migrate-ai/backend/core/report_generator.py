from datetime import datetime, timezone
from typing import Optional
from pydantic import BaseModel
from .parser import ParsedWorkbook
from .translation_engine import TranslationResult
from .visual_mapper import VisualMapping
from .filter_mapper import FilterMapping


class MigrationReport(BaseModel):
    job_id: str
    filename: str
    generated_at: str
    total_worksheets: int
    total_dashboards: int
    total_calculated_fields: int
    translated_count: int
    manual_count: int
    high_confidence_count: int
    medium_confidence_count: int
    review_count: int
    translation_source_breakdown: dict
    visual_mapping_summary: list[dict]
    manual_items: list[dict]
    parse_warnings: list[str]
    approved_translations: list[dict]
    v1_coverage_note: str


class ReportGenerator:
    def generate(
        self,
        job_id: str,
        parsed_workbook: ParsedWorkbook,
        translation_results: list[TranslationResult],
        visual_mappings: list[VisualMapping],
        filter_mappings: list[FilterMapping],
        confidence_bands: Optional[list[str]] = None,
    ) -> MigrationReport:
        total_calculated_fields = len(translation_results)
        translated_count = sum(1 for t in translation_results if t.translation_source != "placeholder")
        manual_count = sum(1 for t in translation_results if t.needs_manual_review)

        bands = confidence_bands or []
        high_count = bands.count("HIGH")
        medium_count = bands.count("MEDIUM")
        review_count = bands.count("REVIEW")

        source_breakdown: dict[str, int] = {}
        for tr in translation_results:
            source_breakdown[tr.translation_source] = source_breakdown.get(tr.translation_source, 0) + 1

        visual_summary = [
            {
                "worksheet": vm.tableau_chart_type,
                "pbi_type": vm.pbi_visual_type,
                "confidence": vm.confidence,
                "notes": vm.notes,
            }
            for vm in visual_mappings
        ]

        manual_items = [
            {"name": item.name, "reason": item.reason}
            for item in parsed_workbook.manual_items
        ]
        # Also add manual translations
        for tr in translation_results:
            if tr.needs_manual_review:
                manual_items.append({
                    "name": tr.reproducibility_id,
                    "reason": tr.explanation,
                    "formula": tr.dax_formula,
                })

        approved_translations = [
            {
                "reproducibility_id": tr.reproducibility_id,
                "dax_formula": tr.dax_formula,
                "confidence_label": tr.confidence_label,
                "source": tr.translation_source,
            }
            for tr in translation_results
            if not tr.needs_manual_review
        ]

        return MigrationReport(
            job_id=job_id,
            filename=parsed_workbook.file_type,
            generated_at=datetime.now(timezone.utc).isoformat(),
            total_worksheets=len(parsed_workbook.worksheets),
            total_dashboards=len(parsed_workbook.dashboards),
            total_calculated_fields=total_calculated_fields,
            translated_count=translated_count,
            manual_count=manual_count,
            high_confidence_count=high_count,
            medium_confidence_count=medium_count,
            review_count=review_count,
            translation_source_breakdown=source_breakdown,
            visual_mapping_summary=visual_summary,
            manual_items=manual_items,
            parse_warnings=parsed_workbook.parse_warnings,
            approved_translations=approved_translations,
            v1_coverage_note=(
                f"V1 Rule Engine translated {translated_count} of {total_calculated_fields} calculated fields automatically. "
                f"{manual_count} fields require manual DAX authoring in Power BI Desktop. "
                "Upgrade to V2 for LLM-assisted translation of complex expressions."
            ),
        )
