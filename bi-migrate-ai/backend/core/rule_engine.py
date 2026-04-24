import re
from typing import Optional
from pydantic import BaseModel


class RuleTranslationResult(BaseModel):
    dax_formula: str
    confidence_score: float
    translation_source: str = "rule_engine"
    explanation: str


def _extract_inner(formula: str) -> str:
    """Extract content inside outermost parens."""
    m = re.search(r'\((.+)\)', formula, re.DOTALL)
    return m.group(1).strip() if m else formula


def _strip_brackets(name: str) -> str:
    return name.strip().strip('[]')


def _qualify(field_ref: str, table_name: str) -> str:
    """Turn [FieldName] into table_name[FieldName]."""
    stripped = _strip_brackets(field_ref)
    return f"{table_name}[{stripped}]"


def normalize_field_refs(formula: str, table_name: str) -> str:
    """Qualify [FieldName] → table_name[FieldName], but qualify [Parameter N] → Parameters[Parameter N]."""
    PARAM_PATTERN = re.compile(r'^\s*parameter\s+\d+\s*$', re.IGNORECASE)

    def replace_ref(m):
        inner = m.group(1)
        if '.' in inner:  # Already qualified
            return m.group(0)
        # Parameter references get their own table
        if re.match(r'^[Pp]arameter\s+\d+$', inner) or re.match(r'^[Pp]arameter\s*\d*$', inner):
            return f"Parameters[{inner}]"
        return f"{table_name}[{inner}]"
    return re.sub(r'\[([^\]]+)\]', replace_ref, formula)


def _get_field_refs(formula: str) -> list[str]:
    return re.findall(r'\[([^\]]+)\]', formula)


# ─── SAFE patterns ─────────────────────────────────────────────────────────────

def translate_safe(
    formula: str,
    field_name: str,
    table_name: str,
    available_columns: list[str]
) -> Optional[RuleTranslationResult]:
    f = formula.strip()
    fu = f.upper()

    # SUM/MIN/MAX single arg
    for func, dax_func in [("SUM", "SUM"), ("MIN", "MIN"), ("MAX", "MAX")]:
        m = re.match(rf'^{func}\(\s*\[([^\]]+)\]\s*\)$', f, re.IGNORECASE)
        if m:
            return RuleTranslationResult(
                dax_formula=f"{dax_func}({table_name}[{m.group(1)}])",
                confidence_score=85.0,
                explanation=f"Direct {func} aggregation."
            )

    # AVG
    m = re.match(r'^AVG\(\s*\[([^\]]+)\]\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"AVERAGE({table_name}[{m.group(1)}])",
            confidence_score=85.0,
            explanation="Tableau AVG maps to DAX AVERAGE."
        )

    # MIN two args
    m = re.match(r'^MIN\(\s*\[([^\]]+)\]\s*,\s*\[([^\]]+)\]\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"MIN({table_name}[{m.group(1)}], {table_name}[{m.group(2)}])",
            confidence_score=85.0, explanation="MIN with two arguments."
        )

    # MAX two args
    m = re.match(r'^MAX\(\s*\[([^\]]+)\]\s*,\s*\[([^\]]+)\]\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"MAX({table_name}[{m.group(1)}], {table_name}[{m.group(2)}])",
            confidence_score=85.0, explanation="MAX with two arguments."
        )

    # YEAR/MONTH/DAY/LEN/UPPER/LOWER/TRIM/ABS/INT/SQRT/NOT/STR(FORMAT)/FLOAT(CONVERT)
    single_map = {
        "YEAR": "YEAR", "MONTH": "MONTH", "DAY": "DAY",
        "LEN": "LEN", "UPPER": "UPPER", "LOWER": "LOWER",
        "TRIM": "TRIM", "ABS": "ABS", "INT": "INT", "SQRT": "SQRT"
    }
    for func, dax_func in single_map.items():
        m = re.match(rf'^{func}\(\s*\[([^\]]+)\]\s*\)$', f, re.IGNORECASE)
        if m:
            return RuleTranslationResult(
                dax_formula=f"{dax_func}({table_name}[{m.group(1)}])",
                confidence_score=85.0,
                explanation=f"Tableau {func} maps to DAX {dax_func}."
            )

    # NOT
    m = re.match(r'^NOT\s+\[([^\]]+)\]$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"NOT({table_name}[{m.group(1)}])",
            confidence_score=85.0, explanation="NOT operator."
        )

    # STR function
    m = re.match(r'^STR\(\s*\[([^\]]+)\]\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f'FORMAT({table_name}[{m.group(1)}], "General")',
            confidence_score=85.0,
            explanation='Tableau STR → DAX FORMAT with "General".'
        )

    # FLOAT function
    m = re.match(r'^FLOAT\(\s*\[([^\]]+)\]\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"CONVERT({table_name}[{m.group(1)}], DOUBLE)",
            confidence_score=85.0, explanation="Tableau FLOAT → DAX CONVERT DOUBLE."
        )

    # LEFT([field], n)
    m = re.match(r'^LEFT\(\s*\[([^\]]+)\]\s*,\s*(\d+)\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"LEFT({table_name}[{m.group(1)}], {m.group(2)})",
            confidence_score=85.0, explanation="Tableau LEFT maps to DAX LEFT."
        )

    # RIGHT([field], n)
    m = re.match(r'^RIGHT\(\s*\[([^\]]+)\]\s*,\s*(\d+)\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"RIGHT({table_name}[{m.group(1)}], {m.group(2)})",
            confidence_score=85.0, explanation="Tableau RIGHT maps to DAX RIGHT."
        )

    # MID([field], start, length)
    m = re.match(r'^MID\(\s*\[([^\]]+)\]\s*,\s*(\d+)\s*,\s*(\d+)\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"MID({table_name}[{m.group(1)}], {m.group(2)}, {m.group(3)})",
            confidence_score=85.0, explanation="Tableau MID maps to DAX MID."
        )

    # CONTAINS([field], "str")
    m = re.match(r'^CONTAINS\(\s*\[([^\]]+)\]\s*,\s*(".*?")\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"CONTAINSSTRING({table_name}[{m.group(1)}], {m.group(2)})",
            confidence_score=85.0,
            explanation="Tableau CONTAINS → DAX CONTAINSSTRING."
        )

    # ROUND([field], n)
    m = re.match(r'^ROUND\(\s*\[([^\]]+)\]\s*,\s*(\d+)\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"ROUND({table_name}[{m.group(1)}], {m.group(2)})",
            confidence_score=85.0, explanation="ROUND."
        )

    # POWER([field], n)
    m = re.match(r'^POWER\(\s*\[([^\]]+)\]\s*,\s*(\d+)\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"POWER({table_name}[{m.group(1)}], {m.group(2)})",
            confidence_score=85.0, explanation="POWER."
        )

    # TODAY() / NOW()
    if re.match(r'^TODAY\(\)$', f, re.IGNORECASE):
        return RuleTranslationResult(dax_formula="TODAY()", confidence_score=85.0, explanation="TODAY.")
    if re.match(r'^NOW\(\)$', f, re.IGNORECASE):
        return RuleTranslationResult(dax_formula="NOW()", confidence_score=85.0, explanation="NOW.")

    # TRUE / FALSE literals
    if re.match(r'^TRUE$', f, re.IGNORECASE):
        return RuleTranslationResult(dax_formula="TRUE()", confidence_score=85.0, explanation="TRUE literal.")
    if re.match(r'^FALSE$', f, re.IGNORECASE):
        return RuleTranslationResult(dax_formula="FALSE()", confidence_score=85.0, explanation="FALSE literal.")

    # AND / OR simple [f1] AND/OR [f2]
    m = re.match(r'^\[([^\]]+)\]\s+AND\s+\[([^\]]+)\]$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"AND({table_name}[{m.group(1)}], {table_name}[{m.group(2)}])",
            confidence_score=85.0, explanation="AND."
        )
    m = re.match(r'^\[([^\]]+)\]\s+OR\s+\[([^\]]+)\]$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"OR({table_name}[{m.group(1)}], {table_name}[{m.group(2)}])",
            confidence_score=85.0, explanation="OR."
        )

    # Arithmetic: [field] op [field]
    m = re.match(r'^\[([^\]]+)\]\s*\+\s*\[([^\]]+)\]$', f)
    if m:
        return RuleTranslationResult(
            dax_formula=f"{table_name}[{m.group(1)}] + {table_name}[{m.group(2)}]",
            confidence_score=85.0, explanation="Addition."
        )
    m = re.match(r'^\[([^\]]+)\]\s*-\s*\[([^\]]+)\]$', f)
    if m:
        return RuleTranslationResult(
            dax_formula=f"{table_name}[{m.group(1)}] - {table_name}[{m.group(2)}]",
            confidence_score=85.0, explanation="Subtraction."
        )
    m = re.match(r'^\[([^\]]+)\]\s*\*\s*\[([^\]]+)\]$', f)
    if m:
        return RuleTranslationResult(
            dax_formula=f"{table_name}[{m.group(1)}] * {table_name}[{m.group(2)}]",
            confidence_score=85.0, explanation="Multiplication."
        )
    m = re.match(r'^\[([^\]]+)\]\s*/\s*\[([^\]]+)\]$', f)
    if m:
        return RuleTranslationResult(
            dax_formula=f"DIVIDE({table_name}[{m.group(1)}], {table_name}[{m.group(2)}], 0)",
            confidence_score=85.0,
            explanation="Tableau division → DIVIDE for safe zero denominator."
        )

    # [field] + number
    m = re.match(r'^\[([^\]]+)\]\s*\+\s*(\d+[\.\d]*)$', f)
    if m:
        return RuleTranslationResult(
            dax_formula=f"{table_name}[{m.group(1)}] + {m.group(2)}",
            confidence_score=85.0, explanation="Field plus number literal."
        )

    # String concat [field] + "str" or "str" + [field]
    m = re.match(r'^\[([^\]]+)\]\s*\+\s*(".*?")$', f)
    if m:
        return RuleTranslationResult(
            dax_formula=f"CONCATENATE({table_name}[{m.group(1)}], {m.group(2)})",
            confidence_score=85.0, explanation="String concatenation."
        )
    m = re.match(r'^(".*?")\s*\+\s*\[([^\]]+)\]$', f)
    if m:
        return RuleTranslationResult(
            dax_formula=f"CONCATENATE({m.group(1)}, {table_name}[{m.group(2)}])",
            confidence_score=85.0, explanation="String concatenation."
        )

    # SUM([a]) / SUM([b])
    m = re.match(r'^SUM\(\s*\[([^\]]+)\]\s*\)\s*/\s*SUM\(\s*\[([^\]]+)\]\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"DIVIDE(SUM({table_name}[{m.group(1)}]), SUM({table_name}[{m.group(2)}]), 0)",
            confidence_score=85.0, explanation="SUM ratio."
        )

    # Simple IF [field] op value THEN val ELSE val END
    m = re.match(
        r'^IF\s+\[([^\]]+)\]\s*(=|>|<|>=|<=|<>)\s*(.+?)\s+THEN\s+(.+?)\s+ELSE\s+(.+?)\s+END$',
        f, re.IGNORECASE
    )
    if m:
        field_ref = f"{table_name}[{m.group(1)}]"
        op = m.group(2)
        cond_val = m.group(3).strip()
        then_val = m.group(4).strip()
        else_val = m.group(5).strip()
        # Qualify if references
        if re.match(r'^\[', cond_val):
            cond_val = normalize_field_refs(cond_val, table_name)
        if re.match(r'^\[', then_val):
            then_val = normalize_field_refs(then_val, table_name)
        if re.match(r'^\[', else_val):
            else_val = normalize_field_refs(else_val, table_name)
        return RuleTranslationResult(
            dax_formula=f"IF({field_ref} {op} {cond_val}, {then_val}, {else_val})",
            confidence_score=85.0,
            explanation="Simple IF with single condition and ELSE branch."
        )

    # Bin pattern: INT([field]/n)*n  — static bin width (generated by parser)
    m = re.match(r'^INT\(\s*\[([^\]]+)\]\s*/\s*([\d\.]+)\s*\)\s*\*\s*([\d\.]+)$', f, re.IGNORECASE)
    if m:
        field = m.group(1)
        bin_w = m.group(2)
        return RuleTranslationResult(
            dax_formula=f"INT({table_name}[{field}] / {bin_w}) * {bin_w}",
            confidence_score=88.0,
            explanation=f"Tableau bin field → DAX INT bucketing with bin width {bin_w}."
        )

    # Bin pattern: INT([field]/[param])*[param]  — dynamic parameter-driven bin width
    m = re.match(r'^INT\(\s*\[([^\]]+)\]\s*/\s*\[([^\]]+)\]\s*\)\s*\*\s*\[([^\]]+)\]$', f, re.IGNORECASE)
    if m:
        field = m.group(1)
        param = m.group(2)
        # Parameters are always in the Parameters table in Power BI
        return RuleTranslationResult(
            dax_formula=f"INT({table_name}[{field}] / Parameters[{param}]) * Parameters[{param}]",
            confidence_score=82.0,
            explanation=f"Tableau dynamic bin field (parameter-driven width Parameters[{param}]) → DAX INT bucketing."
        )

    # SUM([a]) - SUM([b])
    m = re.match(r'^SUM\(\s*\[([^\]]+)\]\s*\)\s*-\s*SUM\(\s*\[([^\]]+)\]\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"SUM({table_name}[{m.group(1)}]) - SUM({table_name}[{m.group(2)}])",
            confidence_score=85.0, explanation="SUM difference."
        )

    # SUM([a]) + SUM([b])
    m = re.match(r'^SUM\(\s*\[([^\]]+)\]\s*\)\s*\+\s*SUM\(\s*\[([^\]]+)\]\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"SUM({table_name}[{m.group(1)}]) + SUM({table_name}[{m.group(2)}])",
            confidence_score=85.0, explanation="SUM addition."
        )

    # SUM([a]) * SUM([b])
    m = re.match(r'^SUM\(\s*\[([^\]]+)\]\s*\)\s*\*\s*SUM\(\s*\[([^\]]+)\]\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"SUM({table_name}[{m.group(1)}]) * SUM({table_name}[{m.group(2)}])",
            confidence_score=85.0, explanation="SUM product."
        )

    # SUM([a]) / number
    m = re.match(r'^SUM\(\s*\[([^\]]+)\]\s*\)\s*/\s*([\d\.]+)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"DIVIDE(SUM({table_name}[{m.group(1)}]), {m.group(2)}, 0)",
            confidence_score=85.0, explanation="SUM divided by constant."
        )

    # (SUM([a]) - SUM([b])) / SUM([b])
    m = re.match(
        r'^\(\s*SUM\(\s*\[([^\]]+)\]\s*\)\s*-\s*SUM\(\s*\[([^\]]+)\]\s*\)\s*\)\s*/\s*SUM\(\s*\[([^\]]+)\]\s*\)$',
        f, re.IGNORECASE
    )
    if m:
        return RuleTranslationResult(
            dax_formula=f"DIVIDE(SUM({table_name}[{m.group(1)}]) - SUM({table_name}[{m.group(2)}]), SUM({table_name}[{m.group(3)}]), 0)",
            confidence_score=85.0, explanation="Percentage change formula."
        )

    # [field] - number
    m = re.match(r'^\[([^\]]+)\]\s*-\s*(\d+[\.\d]*)$', f)
    if m:
        return RuleTranslationResult(
            dax_formula=f"{table_name}[{m.group(1)}] - {m.group(2)}",
            confidence_score=85.0, explanation="Field minus number literal."
        )

    # [field] * number
    m = re.match(r'^\[([^\]]+)\]\s*\*\s*(\d+[\.\d]*)$', f)
    if m:
        return RuleTranslationResult(
            dax_formula=f"{table_name}[{m.group(1)}] * {m.group(2)}",
            confidence_score=85.0, explanation="Field multiplied by number literal."
        )

    # [field] / number
    m = re.match(r'^\[([^\]]+)\]\s*/\s*(\d+[\.\d]*)$', f)
    if m:
        return RuleTranslationResult(
            dax_formula=f"DIVIDE({table_name}[{m.group(1)}], {m.group(2)}, 0)",
            confidence_score=85.0, explanation="Field divided by number literal → DIVIDE."
        )

    # number * [field]
    m = re.match(r'^(\d+[\.\d]*)\s*\*\s*\[([^\]]+)\]$', f)
    if m:
        return RuleTranslationResult(
            dax_formula=f"{m.group(1)} * {table_name}[{m.group(2)}]",
            confidence_score=85.0, explanation="Number multiplied by field."
        )

    # IIF([condition], true_val, false_val)
    m = re.match(r'^IIF\(\s*(.+?)\s*,\s*(.+?)\s*,\s*(.+?)\s*\)$', f, re.IGNORECASE | re.DOTALL)
    if m:
        cond = normalize_field_refs(m.group(1).strip(), table_name)
        tv = normalize_field_refs(m.group(2).strip(), table_name)
        fv = normalize_field_refs(m.group(3).strip(), table_name)
        return RuleTranslationResult(
            dax_formula=f"IF({cond}, {tv}, {fv})",
            confidence_score=82.0, explanation="Tableau IIF → DAX IF."
        )

    # CASE [field] WHEN val THEN result ... ELSE default END
    case_m = re.match(r'^CASE\s+\[([^\]]+)\](.*?)ELSE\s+(.+?)\s+END$', f, re.IGNORECASE | re.DOTALL)
    if case_m:
        case_field = f"{table_name}[{case_m.group(1)}]"
        when_body = case_m.group(2)
        else_val = normalize_field_refs(case_m.group(3).strip(), table_name)
        when_clauses = re.findall(r'WHEN\s+(.+?)\s+THEN\s+(.+?)(?=\s+WHEN|\s+ELSE|$)', when_body, re.IGNORECASE | re.DOTALL)
        if when_clauses:
            switch_pairs = ", ".join(f"{normalize_field_refs(wv.strip(), table_name)}, {normalize_field_refs(tv.strip(), table_name)}" for wv, tv in when_clauses)
            return RuleTranslationResult(
                dax_formula=f"SWITCH({case_field}, {switch_pairs}, {else_val})",
                confidence_score=82.0, explanation="Tableau CASE WHEN → DAX SWITCH."
            )

    # IF ... THEN ... END (no ELSE — implies BLANK)
    m = re.match(
        r'^IF\s+\[([^\]]+)\]\s*(=|>|<|>=|<=|<>)\s*(.+?)\s+THEN\s+(.+?)\s+END$',
        f, re.IGNORECASE
    )
    if m:
        field_ref = f"{table_name}[{m.group(1)}]"
        op = m.group(2)
        cond_val = normalize_field_refs(m.group(3).strip(), table_name) if re.match(r'^\[', m.group(3).strip()) else m.group(3).strip()
        then_val = normalize_field_refs(m.group(4).strip(), table_name) if re.match(r'^\[', m.group(4).strip()) else m.group(4).strip()
        return RuleTranslationResult(
            dax_formula=f"IF({field_ref} {op} {cond_val}, {then_val}, BLANK())",
            confidence_score=83.0,
            explanation="IF without ELSE → returns BLANK when condition is false."
        )

    # Purely a field reference [FieldName]  →  table_name[FieldName]
    m = re.match(r'^\[([^\]]+)\]$', f)
    if m:
        return RuleTranslationResult(
            dax_formula=f"{table_name}[{m.group(1)}]",
            confidence_score=80.0, explanation="Direct field reference."
        )

    return None


# ─── CHECK patterns ────────────────────────────────────────────────────────────

def translate_check(
    formula: str,
    field_name: str,
    table_name: str,
    available_columns: list[str]
) -> Optional[RuleTranslationResult]:
    f = formula.strip()

    # COUNT / COUNTA
    for func, dax_func in [("COUNT", "COUNT"), ("COUNTA", "COUNTA")]:
        m = re.match(rf'^{func}\(\s*\[([^\]]+)\]\s*\)$', f, re.IGNORECASE)
        if m:
            return RuleTranslationResult(
                dax_formula=f"{dax_func}({table_name}[{m.group(1)}])",
                confidence_score=78.0,
                explanation=f"Tableau {func} maps to DAX {dax_func}."
            )

    # COUNTD
    m = re.match(r'^COUNTD\(\s*\[([^\]]+)\]\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"DISTINCTCOUNT({table_name}[{m.group(1)}])",
            confidence_score=78.0, explanation="Tableau COUNTD → DAX DISTINCTCOUNT."
        )

    # ZN
    m = re.match(r'^ZN\(\s*\[([^\]]+)\]\s*\)$', f, re.IGNORECASE)
    if m:
        field = m.group(1)
        return RuleTranslationResult(
            dax_formula=f"IF(ISBLANK({table_name}[{field}]), 0, {table_name}[{field}])",
            confidence_score=78.0,
            explanation="Tableau ZN → ISBLANK check returning 0."
        )

    # IFNULL([field], default)
    m = re.match(r'^IFNULL\(\s*\[([^\]]+)\]\s*,\s*(.+?)\s*\)$', f, re.IGNORECASE)
    if m:
        field = m.group(1)
        default = m.group(2).strip()
        return RuleTranslationResult(
            dax_formula=f"IF(ISBLANK({table_name}[{field}]), {default}, {table_name}[{field}])",
            confidence_score=78.0,
            explanation="Tableau IFNULL → ISBLANK IF."
        )

    # ISNULL negated
    m = re.match(r'^NOT\s+ISNULL\(\s*\[([^\]]+)\]\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"NOT(ISBLANK({table_name}[{m.group(1)}]))",
            confidence_score=78.0, explanation="NOT ISNULL → NOT(ISBLANK)."
        )

    # ISNULL
    m = re.match(r'^ISNULL\(\s*\[([^\]]+)\]\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"ISBLANK({table_name}[{m.group(1)}])",
            confidence_score=78.0, explanation="Tableau ISNULL → DAX ISBLANK."
        )

    # DATEDIFF('unit', [start], [end])
    m = re.match(
        r"^DATEDIFF\(\s*'(day|month|year|quarter|week)'\s*,\s*\[([^\]]+)\]\s*,\s*\[([^\]]+)\]\s*\)$",
        f, re.IGNORECASE
    )
    if m:
        unit_map = {"day": "DAY", "month": "MONTH", "year": "YEAR", "quarter": "QUARTER", "week": "WEEK"}
        unit = unit_map.get(m.group(1).lower(), "DAY")
        return RuleTranslationResult(
            dax_formula=f"DATEDIFF({table_name}[{m.group(2)}], {table_name}[{m.group(3)}], {unit})",
            confidence_score=78.0, explanation=f"Tableau DATEDIFF maps to DAX DATEDIFF with {unit}."
        )

    # DATEADD('unit', n, [field])
    m = re.match(
        r"^DATEADD\(\s*'(day|month|year)'\s*,\s*(-?\d+)\s*,\s*\[([^\]]+)\]\s*\)$",
        f, re.IGNORECASE
    )
    if m:
        unit = m.group(1).lower()
        n = m.group(2)
        field = m.group(3)
        if unit == "day":
            dax = f"{table_name}[{field}] + {n}"
        elif unit == "month":
            dax = f"EDATE({table_name}[{field}], {n})"
        else:  # year
            dax = f"EDATE({table_name}[{field}], {n}*12)"
        return RuleTranslationResult(dax_formula=dax, confidence_score=78.0, explanation=f"DATEADD {unit}.")

    # DATETRUNC('unit', [field])
    m = re.match(r"^DATETRUNC\(\s*'(day|month|year)'\s*,\s*\[([^\]]+)\]\s*\)$", f, re.IGNORECASE)
    if m:
        unit = m.group(1).lower()
        field = m.group(2)
        q = f"{table_name}[{field}]"
        if unit == "day":
            dax = f"DATE(YEAR({q}), MONTH({q}), DAY({q}))"
        elif unit == "month":
            dax = f"DATE(YEAR({q}), MONTH({q}), 1)"
        else:
            dax = f"DATE(YEAR({q}), 1, 1)"
        return RuleTranslationResult(dax_formula=dax, confidence_score=78.0, explanation=f"DATETRUNC {unit}.")

    # DATE([field])
    m = re.match(r'^DATE\(\s*\[([^\]]+)\]\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"DATEVALUE({table_name}[{m.group(1)}])",
            confidence_score=78.0, explanation="Tableau DATE → DAX DATEVALUE."
        )

    # DATEPART('unit', [field])
    m = re.match(r"^DATEPART\(\s*'(year|month|day|quarter|weekday)'\s*,\s*\[([^\]]+)\]\s*\)$", f, re.IGNORECASE)
    if m:
        unit_map = {"year": "YEAR", "month": "MONTH", "day": "DAY", "quarter": "QUARTER", "weekday": "WEEKDAY"}
        dax_func = unit_map.get(m.group(1).lower(), "YEAR")
        return RuleTranslationResult(
            dax_formula=f"{dax_func}({table_name}[{m.group(2)}])",
            confidence_score=78.0, explanation=f"DATEPART {m.group(1)} → {dax_func}."
        )

    # MAKEDATE([year], [month], [day])
    m = re.match(r'^MAKEDATE\(\s*\[([^\]]+)\]\s*,\s*\[([^\]]+)\]\s*,\s*\[([^\]]+)\]\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"DATE({table_name}[{m.group(1)}], {table_name}[{m.group(2)}], {table_name}[{m.group(3)}])",
            confidence_score=78.0, explanation="Tableau MAKEDATE → DAX DATE."
        )

    # ISDATE
    m = re.match(r'^ISDATE\(\s*\[([^\]]+)\]\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"ISNUMBER(DATEVALUE({table_name}[{m.group(1)}]))",
            confidence_score=78.0, explanation="ISDATE → ISNUMBER(DATEVALUE)."
        )

    # REPLACE([field], "find", "replace")
    m = re.match(r'^REPLACE\(\s*\[([^\]]+)\]\s*,\s*(".*?")\s*,\s*(".*?")\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"SUBSTITUTE({table_name}[{m.group(1)}], {m.group(2)}, {m.group(3)})",
            confidence_score=78.0, explanation="Tableau REPLACE → DAX SUBSTITUTE."
        )

    # SPACE(n)
    m = re.match(r'^SPACE\(\s*(\d+)\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f'REPT(" ", {m.group(1)})',
            confidence_score=78.0, explanation="Tableau SPACE → DAX REPT."
        )

    # FIND([field], "str")
    m = re.match(r'^FIND\(\s*\[([^\]]+)\]\s*,\s*(".*?")\s*\)$', f, re.IGNORECASE)
    if m:
        return RuleTranslationResult(
            dax_formula=f"SEARCH({m.group(2)}, {table_name}[{m.group(1)}], 1, BLANK())",
            confidence_score=78.0, explanation="Tableau FIND → DAX SEARCH."
        )

    # STARTSWITH([field], "prefix")
    m = re.match(r'^STARTSWITH\(\s*\[([^\]]+)\]\s*,\s*(".*?")\s*\)$', f, re.IGNORECASE)
    if m:
        prefix = m.group(2)
        return RuleTranslationResult(
            dax_formula=f'LEFT({table_name}[{m.group(1)}], LEN({prefix})) = {prefix}',
            confidence_score=78.0, explanation="Tableau STARTSWITH → DAX LEFT comparison."
        )

    # ENDSWITH([field], "suffix")
    m = re.match(r'^ENDSWITH\(\s*\[([^\]]+)\]\s*,\s*(".*?")\s*\)$', f, re.IGNORECASE)
    if m:
        suffix = m.group(2)
        return RuleTranslationResult(
            dax_formula=f'RIGHT({table_name}[{m.group(1)}], LEN({suffix})) = {suffix}',
            confidence_score=78.0, explanation="Tableau ENDSWITH → DAX RIGHT comparison."
        )

    # FIXED LOD: { FIXED [Dim] : AGG([Measure]) } → CALCULATE(AGG(table[Measure]), ALLEXCEPT(table, table[Dim]))
    # Also handles multi-dim: { FIXED [Dim1], [Dim2] : AGG([Measure]) }
    m = re.match(
        r'^\{\s*FIXED\s+((?:\[([^\]]+)\]\s*,?\s*)+):\s*(SUM|AVG|MIN|MAX|COUNT|COUNTD)\(\s*\[([^\]]+)\]\s*\)\s*\}$',
        f, re.IGNORECASE
    )
    if m:
        dims_str = m.group(1)
        agg_func = m.group(3).upper()
        measure = m.group(4)
        dims = re.findall(r'\[([^\]]+)\]', dims_str)
        dax_agg = {"AVG": "AVERAGE", "COUNTD": "DISTINCTCOUNT"}.get(agg_func, agg_func)
        if agg_func == "COUNT":
            agg_expr = f"COUNTROWS({table_name})"
        else:
            agg_expr = f"{dax_agg}({table_name}[{measure}])"
        allexcept_dims = ", ".join(f"{table_name}[{d}]" for d in dims)
        dax_formula = f"CALCULATE({agg_expr}, ALLEXCEPT({table_name}, {allexcept_dims}))"
        return RuleTranslationResult(
            dax_formula=dax_formula,
            confidence_score=78.0,
            explanation="Tableau FIXED LOD → DAX CALCULATE + ALLEXCEPT pattern."
        )

    return None
