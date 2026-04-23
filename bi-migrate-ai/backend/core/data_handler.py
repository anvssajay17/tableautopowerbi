from typing import Optional
from pydantic import BaseModel
from .parser import DatasourceInfo
import logging

logger = logging.getLogger(__name__)

CONNECTION_STRINGS = {
    "sqlserver": "Provider=SQLNCLI11;Data Source={server};Initial Catalog={dbname};",
    "mssql": "Provider=SQLNCLI11;Data Source={server};Initial Catalog={dbname};",
    "mysql": "Driver=MySQL ODBC 8.0 ANSI Driver;Server={server};Database={dbname};",
    "postgres": "Driver=PostgreSQL Unicode;Server={server};Database={dbname};Port={port};",
    "postgresql": "Driver=PostgreSQL Unicode;Server={server};Database={dbname};Port={port};",
}


class ColumnDefinition(BaseModel):
    name: str
    datatype: str


class EmbeddedTable(BaseModel):
    table_name: str
    columns: list[ColumnDefinition] = []
    rows: list[dict] = []
    row_count: int = 0


class DataResult(BaseModel):
    connection_type: str  # directquery | import | manual
    connection_string: Optional[str] = None
    embedded_tables: list[EmbeddedTable] = []
    manual_reason: Optional[str] = None


class DataHandler:
    async def process(
        self,
        datasource: DatasourceInfo,
        embedded_data_sources: list[str],
        workbook_bytes: bytes,
    ) -> DataResult:
        ds_type = (datasource.type or "").lower()

        # .hyper or .tde files
        for eds in embedded_data_sources:
            if eds.lower().endswith(".tde"):
                return DataResult(
                    connection_type="manual",
                    manual_reason=".tde extract files are not supported in V1. Use Power BI to connect directly."
                )
            if eds.lower().endswith(".hyper"):
                try:
                    return await self._import_hyper(eds, workbook_bytes)
                except Exception as e:
                    return DataResult(
                        connection_type="manual",
                        manual_reason=f"tableauhyperapi not available — install it to enable .hyper extraction. ({e})"
                    )

        # Published / Tableau Server
        if datasource.server and not datasource.dbname:
            return DataResult(
                connection_type="manual",
                manual_reason="Published Tableau Server data source — configure connection manually in Power BI."
            )

        # Live database
        for key, template in CONNECTION_STRINGS.items():
            if key in ds_type:
                conn_str = template.format(
                    server=datasource.server,
                    dbname=datasource.dbname,
                    port=datasource.port or "5432"
                )
                return DataResult(
                    connection_type="directquery",
                    connection_string=conn_str,
                )

        # CSV / Excel / file-based
        if ds_type in ("csv", "excel", "text", ""):
            table_name = datasource.tables[0] if datasource.tables else (datasource.caption or datasource.name)
            return DataResult(
                connection_type="import",
                embedded_tables=[
                    EmbeddedTable(
                        table_name=table_name,
                        columns=[],
                        rows=[],
                        row_count=0,
                    )
                ]
            )

        # Tableau extract (.hyper/.tde) with a known server/dbname — build a connection string
        # so the user sees which server to reconnect to in Power BI Desktop.
        if datasource.server and datasource.dbname:
            # Try to find a matching driver template from partial type string
            conn_str = None
            for key, template in CONNECTION_STRINGS.items():
                if key in ds_type:
                    conn_str = template.format(
                        server=datasource.server,
                        dbname=datasource.dbname,
                        port=datasource.port or "5432"
                    )
                    break
            if conn_str is None:
                # Generic ODBC fallback with the server info preserved
                conn_str = (
                    f"Provider=MSOLEDBSQL;Data Source={datasource.server};"
                    f"Initial Catalog={datasource.dbname};"
                )
            return DataResult(connection_type="directquery", connection_string=conn_str)

        # Fallback — still return a manual result but include whatever info we have
        reason = f"Data source type '{datasource.type}' not automatically handled — configure manually in Power BI."
        if datasource.server:
            reason += f" Server hint: {datasource.server}."
        if datasource.dbname:
            reason += f" Database hint: {datasource.dbname}."
        return DataResult(
            connection_type="manual",
            manual_reason=reason,
        )

    async def _import_hyper(self, filename: str, workbook_bytes: bytes) -> DataResult:
        try:
            import tableauhyperapi  # noqa
        except ImportError:
            raise RuntimeError("tableauhyperapi not installed")
        return DataResult(
            connection_type="manual",
            manual_reason="tableauhyperapi not available — install it to enable .hyper extraction."
        )
