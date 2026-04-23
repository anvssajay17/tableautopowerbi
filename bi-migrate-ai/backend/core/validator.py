import re
from pydantic import BaseModel

DAX_WHITELIST = {
    "SUM", "AVERAGE", "MIN", "MAX", "COUNT", "COUNTA", "COUNTROWS", "COUNTBLANK",
    "DISTINCTCOUNT", "CALCULATE", "CALCULATETABLE", "ALL", "ALLEXCEPT", "ALLSELECTED",
    "REMOVEFILTERS", "FILTER", "RELATED", "RELATEDTABLE", "IF", "SWITCH", "AND", "OR",
    "NOT", "TRUE", "FALSE", "BLANK", "ISBLANK", "ISNUMBER", "ISTEXT", "ISERROR",
    "DIVIDE", "ABS", "INT", "ROUND", "ROUNDUP", "ROUNDDOWN", "CEILING", "FLOOR",
    "MOD", "POWER", "SQRT", "SIGN", "LEN", "LEFT", "RIGHT", "MID", "UPPER", "LOWER",
    "TRIM", "SUBSTITUTE", "REPLACE", "CONCATENATE", "FORMAT", "VALUE", "TEXT",
    "DATE", "TIME", "NOW", "TODAY", "YEAR", "MONTH", "DAY", "HOUR", "MINUTE", "SECOND",
    "EDATE", "EOMONTH", "DATEDIFF", "DATEADD", "DATESINPERIOD", "SAMEPERIODLASTYEAR",
    "TOTALYTD", "TOTALQTD", "TOTALMTD", "PREVIOUSYEAR", "PREVIOUSQUARTER",
    "PREVIOUSMONTH", "DATESBETWEEN", "CALENDAR", "CALENDARAUTO", "SUMX", "AVERAGEX",
    "MAXX", "MINX", "COUNTX", "RANKX", "FIRSTNONBLANK", "LASTNONBLANK",
    "HASONEVALUE", "HASONEFILTER", "SELECTEDVALUE", "VALUES", "DISTINCT", "UNION",
    "INTERSECT", "EXCEPT", "CROSSJOIN", "GENERATE", "ROW", "ADDCOLUMNS",
    "SELECTCOLUMNS", "SUMMARIZE", "GROUPBY", "TOPN", "SAMPLE", "VAR", "RETURN",
    "REPT", "SEARCH", "CONTAINSSTRING", "WEEKDAY", "QUARTER", "CONVERT",
    "DATEVALUE", "DOUBLE", "DAY", "MONTH", "YEAR",
}

# Operators and keywords not functions
_NON_FUNCTION_TOKENS = {"IF", "AND", "OR", "NOT", "TRUE", "FALSE", "RETURN", "VAR", "IN", "DAY", "MONTH", "YEAR", "DOUBLE"}


class ValidatorWarning(BaseModel):
    rule_version: str
    message: str
    severity: str  # info | warning | error


class ValidationResult(BaseModel):
    passed: bool
    warnings: list[ValidatorWarning] = []


class HeuristicValidator:
    def validate(self, dax_formula: str, source_formula: str, formula_type: str) -> ValidationResult:
        warnings: list[ValidatorWarning] = []
        dax_upper = dax_formula.upper()
        source_upper = source_formula.upper()

        # Skip for placeholders
        if "NEEDS MANUAL TRANSLATION" in dax_formula:
            return ValidationResult(passed=True, warnings=[])

        # v1.0.1 LOD without filter removal
        if "{" in source_formula and "CALCULATE" in dax_upper:
            filter_removals = ["ALL", "ALLEXCEPT", "ALLSELECTED", "REMOVEFILTERS"]
            if not any(fr in dax_upper for fr in filter_removals):
                warnings.append(ValidatorWarning(
                    rule_version="v1.0.1",
                    message="CALCULATE used for LOD expression but no filter removal function found — verify context behavior.",
                    severity="warning"
                ))

        # v1.0.2 Iterator functions
        iterators = ["SUMX", "AVERAGEX", "MAXX", "MINX", "COUNTX"]
        if any(it in dax_upper for it in iterators):
            warnings.append(ValidatorWarning(
                rule_version="v1.0.2",
                message="Iterator function detected — verify row context is correct for your data model.",
                severity="warning"
            ))

        # v1.0.3 Nested CALCULATE
        if dax_upper.count("CALCULATE") > 1:
            warnings.append(ValidatorWarning(
                rule_version="v1.0.3",
                message="Nested CALCULATE detected — this may cause unexpected filter context.",
                severity="warning"
            ))

        # v1.0.4 Unknown functions
        # Extract uppercase words that aren't in quoted strings, table names, or field refs
        cleaned = re.sub(r'"[^"]*"', '', dax_formula)
        cleaned = re.sub(r"'[^']*'\s*\[[^\]]*\]", '', cleaned)   # 'Table Name'[Field] → remove both
        cleaned = re.sub(r"[\w\.]+\s*\[[^\]]*\]", '', cleaned)   # TableName[Field] → remove both
        cleaned = re.sub(r"'[^']*'", '', cleaned)                 # remaining quoted strings
        cleaned = re.sub(r'\[[^\]]*\]', '', cleaned)              # remaining [Field] refs
        tokens = re.findall(r'\b[A-Z][A-Z0-9_]{1,}\b', cleaned.upper())
        for token in tokens:
            if token not in DAX_WHITELIST and token not in _NON_FUNCTION_TOKENS:
                warnings.append(ValidatorWarning(
                    rule_version="v1.0.4",
                    message=f"Unknown function or keyword: {token} — verify this is valid DAX.",
                    severity="error"
                ))

        # v1.0.5 RUNNING_SUM or WINDOW_ without ALLSELECTED or FILTER
        if ("RUNNING_SUM" in source_upper or "WINDOW_" in source_upper):
            if "ALLSELECTED" not in dax_upper and "FILTER" not in dax_upper:
                warnings.append(ValidatorWarning(
                    rule_version="v1.0.5",
                    message="RUNNING_SUM or WINDOW function converted — verify the aggregation scope matches original Tableau behavior.",
                    severity="warning"
                ))

        # v1.0.6 DIVIDE info
        if "DIVIDE" in dax_upper:
            warnings.append(ValidatorWarning(
                rule_version="v1.0.6",
                message="DIVIDE used for safe division — returns 0 on divide-by-zero by default.",
                severity="info"
            ))

        has_error = any(w.severity == "error" for w in warnings)
        return ValidationResult(passed=not has_error, warnings=warnings)
