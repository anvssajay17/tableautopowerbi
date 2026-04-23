import hashlib
import re
from typing import Optional
from pydantic import BaseModel
from .rule_engine import translate_safe, translate_check
from db.models import lookup_translation_memory, increment_usage

# In-process translation cache: reproducibility_id -> TranslationResult
_translation_cache: dict[str, "TranslationResult"] = {}


class TranslationResult(BaseModel):
    dax_formula: str
    confidence_label: str  # straightforward | ambiguous | manual
    translation_source: str  # rule_engine | seed_memory | placeholder
    confidence_score: float
    warnings: list[str] = []
    explanation: str = ""
    reproducibility_id: str = ""
    needs_manual_review: bool = False


def _normalize_formula(formula: str) -> str:
    return re.sub(r'\s+', ' ', formula.lower()).strip()


def _compute_repro_id(field_name: str, formula: str, table_name: str) -> str:
    return hashlib.sha256(f"{field_name}:{formula}:{table_name}".encode()).hexdigest()[:16]


class TranslationEngine:
    def translate(
        self,
        formula: str,
        field_name: str,
        table_name: str,
        available_columns: list[str],
        classifier_bucket: str,
    ) -> TranslationResult:
        repro_id = _compute_repro_id(field_name, formula, table_name)

        # Cache check
        if repro_id in _translation_cache:
            return _translation_cache[repro_id]

        result = self._do_translate(formula, field_name, table_name, available_columns, classifier_bucket, repro_id)
        result.reproducibility_id = repro_id
        _translation_cache[repro_id] = result
        return result

    def _do_translate(
        self,
        formula: str,
        field_name: str,
        table_name: str,
        available_columns: list[str],
        classifier_bucket: str,
        repro_id: str,
    ) -> TranslationResult:
        # Priority 1: MANUAL bucket
        if classifier_bucket == "MANUAL":
            return TranslationResult(
                dax_formula=f"/* NEEDS MANUAL TRANSLATION — Field: {field_name} | Original Tableau formula: {formula} */",
                confidence_label="manual",
                translation_source="placeholder",
                confidence_score=0.0,
                needs_manual_review=True,
                explanation="This formula contains unsupported features (cycles, custom SQL, or unresolvable references) and must be written manually in Power BI Desktop.",
                reproducibility_id=repro_id,
            )

        # Priority 2: Seed memory lookup (sync lookup from cache)
        normalized = _normalize_formula(formula)
        from db.models import lookup_memory_cache_sync
        mem_row = lookup_memory_cache_sync(normalized)
        if mem_row and mem_row.get("confidence_score", 0) >= 70:
            return TranslationResult(
                dax_formula=mem_row["dax_output"],
                confidence_label="straightforward",
                translation_source="seed_memory",
                confidence_score=float(mem_row.get("confidence_score", 80)),
                explanation="Matched from verified translation memory.",
                reproducibility_id=repro_id,
                needs_manual_review=False,
            )

        # Priority 3: Rule engine SAFE
        if classifier_bucket == "SAFE":
            result = translate_safe(formula, field_name, table_name, available_columns)
            if result:
                return TranslationResult(
                    dax_formula=result.dax_formula,
                    confidence_label="straightforward",
                    translation_source="rule_engine",
                    confidence_score=result.confidence_score,
                    explanation=result.explanation,
                    reproducibility_id=repro_id,
                    needs_manual_review=False,
                )

        # Priority 4: Rule engine CHECK
        if classifier_bucket == "CHECK":
            result = translate_check(formula, field_name, table_name, available_columns)
            if result:
                return TranslationResult(
                    dax_formula=result.dax_formula,
                    confidence_label="ambiguous",
                    translation_source="rule_engine",
                    confidence_score=result.confidence_score,
                    warnings=["Translated by rule engine — verify COUNT/DATE behavior matches your data."],
                    explanation=result.explanation,
                    reproducibility_id=repro_id,
                    needs_manual_review=False,
                )

        # Priority 5: COMPLEX or rule miss
        return TranslationResult(
            dax_formula=f"/* NEEDS MANUAL TRANSLATION — Field: {field_name} | Original Tableau formula: {formula} */",
            confidence_label="manual",
            translation_source="placeholder",
            confidence_score=15.0,
            warnings=["V1 rule engine does not cover this pattern. Add it to translation memory or upgrade to V2 with LLM support."],
            explanation="This formula uses LOD expressions, table calculations, or patterns not covered by the V1 rule engine. Translate manually in Power BI Desktop.",
            reproducibility_id=repro_id,
            needs_manual_review=True,
        )
