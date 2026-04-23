import aiosqlite
import os
import logging

logger = logging.getLogger(__name__)

DATABASE_URL = os.getenv("DATABASE_URL", "./bi_migrate.db")

# In-process memory cache: normalized_pattern -> row dict
_memory_cache: dict[str, dict] = {}


async def init_db():
    async with aiosqlite.connect(DATABASE_URL) as db:
        await db.executescript("""
            CREATE TABLE IF NOT EXISTS translation_memory (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                tableau_pattern TEXT NOT NULL,
                tableau_pattern_normalized TEXT NOT NULL,
                dax_output TEXT NOT NULL,
                confidence_score REAL DEFAULT 0,
                usage_count INTEGER DEFAULT 0,
                rejection_count INTEGER DEFAULT 0,
                verified BOOLEAN DEFAULT FALSE,
                version INTEGER DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS failure_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reproducibility_id TEXT,
                original_formula TEXT,
                original_dax TEXT,
                corrected_dax TEXT,
                user_note TEXT,
                promotion_count INTEGER DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS classification_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                field_name TEXT,
                formula_snippet TEXT,
                bucket TEXT,
                reason TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS migration_jobs (
                id TEXT PRIMARY KEY,
                filename TEXT,
                status TEXT,
                current_stage INTEGER DEFAULT 0,
                stage_name TEXT,
                total_formulas INTEGER DEFAULT 0,
                translated_formulas INTEGER DEFAULT 0,
                manual_items INTEGER DEFAULT 0,
                output_path TEXT,
                error_message TEXT,
                report_json TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            );
        """)
        await db.commit()
    logger.info("Database initialized")


async def load_memory_cache():
    """Load all verified patterns into in-memory dict for sync lookups"""
    global _memory_cache
    async with aiosqlite.connect(DATABASE_URL) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM translation_memory WHERE verified = TRUE AND confidence_score >= 70"
        ) as cursor:
            rows = await cursor.fetchall()
            for row in rows:
                _memory_cache[row["tableau_pattern_normalized"]] = dict(row)
    logger.info(f"Loaded {len(_memory_cache)} patterns into memory cache")


def lookup_memory_cache_sync(normalized: str) -> dict | None:
    return _memory_cache.get(normalized)


async def lookup_translation_memory(normalized_formula: str) -> dict | None:
    row = _memory_cache.get(normalized_formula)
    if row:
        return row
    async with aiosqlite.connect(DATABASE_URL) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            """SELECT * FROM translation_memory
               WHERE tableau_pattern_normalized = ? AND confidence_score >= 70 AND verified = TRUE
               ORDER BY usage_count DESC LIMIT 1""",
            (normalized_formula,)
        ) as cursor:
            result = await cursor.fetchone()
            if result:
                return dict(result)
    return None


async def increment_usage(pattern_id: int):
    async with aiosqlite.connect(DATABASE_URL) as db:
        await db.execute(
            "UPDATE translation_memory SET usage_count = usage_count + 1 WHERE id = ?",
            (pattern_id,)
        )
        await db.commit()
    # Update cache
    for key, val in _memory_cache.items():
        if val.get("id") == pattern_id:
            _memory_cache[key]["usage_count"] = val.get("usage_count", 0) + 1


async def increment_rejection(normalized_pattern: str):
    async with aiosqlite.connect(DATABASE_URL) as db:
        await db.execute(
            "UPDATE translation_memory SET rejection_count = rejection_count + 1 WHERE tableau_pattern_normalized = ?",
            (normalized_pattern,)
        )
        await db.commit()


async def log_classification(field_name: str, formula_snippet: str, bucket: str, reason: str):
    async with aiosqlite.connect(DATABASE_URL) as db:
        await db.execute(
            "INSERT INTO classification_log (field_name, formula_snippet, bucket, reason) VALUES (?, ?, ?, ?)",
            (field_name, formula_snippet[:200], bucket, reason)
        )
        await db.commit()


async def create_job(job_id: str, filename: str):
    async with aiosqlite.connect(DATABASE_URL) as db:
        await db.execute(
            "INSERT INTO migration_jobs (id, filename, status, current_stage, stage_name) VALUES (?, ?, 'pending', 0, 'Queued')",
            (job_id, filename)
        )
        await db.commit()


async def update_job(job_id: str, **kwargs):
    if not kwargs:
        return
    set_clauses = ", ".join(f"{k} = ?" for k in kwargs.keys())
    set_clauses += ", updated_at = CURRENT_TIMESTAMP"
    values = list(kwargs.values()) + [job_id]
    async with aiosqlite.connect(DATABASE_URL) as db:
        await db.execute(
            f"UPDATE migration_jobs SET {set_clauses} WHERE id = ?",
            values
        )
        await db.commit()


async def get_job(job_id: str) -> dict | None:
    async with aiosqlite.connect(DATABASE_URL) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM migration_jobs WHERE id = ?", (job_id,)) as cursor:
            row = await cursor.fetchone()
            if row:
                return dict(row)
    return None
