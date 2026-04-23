import re
from pydantic import BaseModel


class ClassificationResult(BaseModel):
    bucket: str  # SAFE, CHECK, COMPLEX, MANUAL
    reason: str
    why_not_safe: str | None = None


# Patterns
_LOD_PATTERN = re.compile(r'\{', re.IGNORECASE)
_RUNNING_SUM = re.compile(r'\bRUNNING_SUM\b', re.IGNORECASE)
_WINDOW_ = re.compile(r'\bWINDOW_', re.IGNORECASE)
_RANK_PAREN = re.compile(r'\bRANK\(', re.IGNORECASE)
_RANK_UNDER = re.compile(r'\bRANK_', re.IGNORECASE)
_FIRST = re.compile(r'\bFIRST\(\)', re.IGNORECASE)
_LAST = re.compile(r'\bLAST\(\)', re.IGNORECASE)
_INDEX = re.compile(r'\bINDEX\(\)', re.IGNORECASE)
_SIZE = re.compile(r'\bSIZE\(\)', re.IGNORECASE)
_PREVIOUS_VALUE = re.compile(r'\bPREVIOUS_VALUE\b', re.IGNORECASE)
_LOOKUP = re.compile(r'\bLOOKUP\(', re.IGNORECASE)
_ATTR = re.compile(r'\bATTR\(', re.IGNORECASE)
_ELSEIF = re.compile(r'\bELSEIF\b', re.IGNORECASE)
_CUSTOM_SQL = re.compile(r'custom_sql_ref', re.IGNORECASE)

_CHECK_PATTERNS = re.compile(
    r'\b(COUNT|COUNTD|ZN|IFNULL|ISNULL|DATEDIFF|DATEADD|DATETRUNC|DATEPART|'
    r'STARTSWITH|ENDSWITH|FIND|REPLACE|ISDATE|MAKEDATE|COUNTA)\(',
    re.IGNORECASE
)


def _nesting_depth(formula: str) -> int:
    depth = max_depth = 0
    for ch in formula:
        if ch == '(':
            depth += 1
            if depth > max_depth:
                max_depth = depth
        elif ch == ')':
            depth -= 1
    return max_depth


def classify(formula: str, field_name: str, flags: list[str]) -> ClassificationResult:
    # MANUAL
    if any(str(f).startswith("MANUAL") for f in flags) or _CUSTOM_SQL.search(formula):
        return ClassificationResult(
            bucket="MANUAL",
            reason="Field flagged as MANUAL or contains custom SQL reference"
        )

    formula_upper = formula.upper()

    # COMPLEX checks
    complex_reasons = []
    if _LOD_PATTERN.search(formula):
        complex_reasons.append("LOD expression (curly brace)")
    if _RUNNING_SUM.search(formula):
        complex_reasons.append("RUNNING_SUM")
    if _WINDOW_.search(formula):
        complex_reasons.append("WINDOW_ function")
    if _RANK_PAREN.search(formula):
        complex_reasons.append("RANK(")
    if _RANK_UNDER.search(formula):
        complex_reasons.append("RANK_ prefix")
    if _FIRST.search(formula):
        complex_reasons.append("FIRST()")
    if _LAST.search(formula):
        complex_reasons.append("LAST()")
    if _INDEX.search(formula):
        complex_reasons.append("INDEX()")
    if _SIZE.search(formula):
        complex_reasons.append("SIZE()")
    if _PREVIOUS_VALUE.search(formula):
        complex_reasons.append("PREVIOUS_VALUE")
    if _LOOKUP.search(formula):
        complex_reasons.append("LOOKUP(")
    if _ATTR.search(formula):
        complex_reasons.append("ATTR(")
    if _nesting_depth(formula) > 3:
        complex_reasons.append("nesting depth > 3")
    if _ELSEIF.search(formula):
        complex_reasons.append("ELSEIF")

    if complex_reasons:
        return ClassificationResult(
            bucket="COMPLEX",
            reason=f"Complex patterns detected: {', '.join(complex_reasons)}",
            why_not_safe=", ".join(complex_reasons)
        )

    # CHECK
    if _CHECK_PATTERNS.search(formula):
        return ClassificationResult(
            bucket="CHECK",
            reason="Formula uses check-level functions (COUNT/DATE/NULL handling)"
        )

    # SAFE
    return ClassificationResult(
        bucket="SAFE",
        reason="Formula uses only basic arithmetic or string/aggregation functions"
    )
