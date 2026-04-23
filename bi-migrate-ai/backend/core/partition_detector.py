import re
from typing import Optional
from pydantic import BaseModel
from .parser import CalculatedField, WorksheetInfo, ColumnInfo


class PartitionResult(BaseModel):
    partition_fields: list[str] = []
    order_by_fields: list[str] = []
    confidence: str = "ambiguous"
    manual_reason: Optional[str] = None


def detect_partition(
    field: CalculatedField,
    worksheet: WorksheetInfo,
    all_columns: list[ColumnInfo]
) -> PartitionResult:
    raw = field.compute_using_raw
    if not raw:
        return PartitionResult(
            confidence="ambiguous",
            manual_reason="compute_using not specified — partition cannot be determined automatically"
        )

    raw_upper = raw.upper()
    rows_fields = worksheet.shelf_context.rows_fields
    cols_fields = worksheet.shelf_context.cols_fields

    # Rule 1: Custom addressing
    if "<FIELD" in raw_upper or "<ADDRESSING" in raw_upper:
        addressing_fields = re.findall(r'<field[^>]*name=["\']([^"\']+)["\']', raw, re.IGNORECASE)
        if not addressing_fields:
            addressing_fields = re.findall(r'\[([^\]]+)\]', raw)
        all_shelf = rows_fields + cols_fields
        partition = [f for f in all_shelf if f not in addressing_fields]
        return PartitionResult(
            partition_fields=partition,
            order_by_fields=addressing_fields,
            confidence="deterministic"
        )

    if "TABLE DOWN" in raw_upper:
        return PartitionResult(
            partition_fields=list(cols_fields),
            order_by_fields=list(rows_fields),
            confidence="deterministic"
        )
    if "TABLE ACROSS" in raw_upper:
        return PartitionResult(
            partition_fields=list(rows_fields),
            order_by_fields=list(cols_fields),
            confidence="deterministic"
        )
    if "PANE DOWN" in raw_upper:
        return PartitionResult(
            partition_fields=list(cols_fields),
            order_by_fields=list(rows_fields),
            confidence="deterministic"
        )
    if "PANE ACROSS" in raw_upper:
        return PartitionResult(
            partition_fields=list(rows_fields),
            order_by_fields=list(cols_fields),
            confidence="deterministic"
        )

    return PartitionResult(
        confidence="ambiguous",
        manual_reason="compute_using not specified — partition cannot be determined automatically"
    )
