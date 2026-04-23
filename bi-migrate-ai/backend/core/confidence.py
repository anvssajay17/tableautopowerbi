from pydantic import BaseModel


class ConfidenceBreakdown(BaseModel):
    complexity_signal: float
    pattern_match_signal: float
    source_signal: float
    total: float


class ConfidenceResult(BaseModel):
    score: float
    band: str  # HIGH | MEDIUM | REVIEW | MANUAL
    breakdown: ConfidenceBreakdown


def compute_confidence(
    formula: str,
    formula_type: str,
    classifier_bucket: str,
    translation_source: str,
    memory_match: bool,
    memory_usage_count: int,
    memory_rejection_count: int,
) -> ConfidenceResult:
    # MANUAL always → MANUAL band
    if classifier_bucket == "MANUAL":
        bd = ConfidenceBreakdown(complexity_signal=0, pattern_match_signal=0, source_signal=0, total=0)
        return ConfidenceResult(score=0.0, band="MANUAL", breakdown=bd)

    # Complexity signal
    complexity = 0.0
    formula_upper = formula.upper()

    if classifier_bucket == "SAFE":
        if any(op in formula for op in ['+', '-', '*', '/']):
            complexity += 65.0   # arithmetic SAFE → easy to get to HIGH with rule_engine
        else:
            complexity += 50.0   # simple SAFE (single function, field ref, etc.)
    elif classifier_bucket == "CHECK":
        complexity += 25.0
    elif classifier_bucket == "COMPLEX":
        complexity -= 25.0

    if '{' in formula:
        complexity -= 30.0
    if formula.upper().count('(') > 3:
        complexity -= 15.0
    if 'CUSTOM_SQL' in formula_upper:
        complexity -= 25.0
    if 'PARAMETERS.' in formula_upper or '[PARAMETERS.' in formula_upper:
        complexity -= 10.0

    complexity = max(-40.0, complexity)

    # Pattern match signal
    pattern_match = 0.0
    if memory_match:
        if memory_usage_count >= 50 and memory_rejection_count == 0:
            pattern_match = 20.0
        elif memory_usage_count >= 10:
            pattern_match = 15.0
        else:
            pattern_match = 10.0

    # Source signal
    source_signal_map = {
        "rule_engine": 15.0,
        "seed_memory": 12.0,
        "placeholder": -20.0,
    }
    source = source_signal_map.get(translation_source, 0.0)

    total = complexity + pattern_match + source

    if total >= 75:
        band = "HIGH"
    elif total >= 50:
        band = "MEDIUM"
    elif total >= 25:
        band = "REVIEW"
    else:
        band = "MANUAL"

    breakdown = ConfidenceBreakdown(
        complexity_signal=complexity,
        pattern_match_signal=pattern_match,
        source_signal=source,
        total=total,
    )
    return ConfidenceResult(score=total, band=band, breakdown=breakdown)
