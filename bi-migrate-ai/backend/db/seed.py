import aiosqlite
import os
import logging
from .models import DATABASE_URL, load_memory_cache

logger = logging.getLogger(__name__)

SEED_PATTERNS = [
    ("SUM([Sales])", "sum([sales])", "SUM(Sales[Sales])"),
    ("AVG([Profit])", "avg([profit])", "AVERAGE(Sales[Profit])"),
    ("COUNT([Order ID])", "count([order id])", "COUNT(Sales[Order ID])"),
    ("COUNTD([Customer ID])", "countd([customer id])", "DISTINCTCOUNT(Sales[Customer ID])"),
    ("MIN([Order Date])", "min([order date])", "MIN(Sales[Order Date])"),
    ("MAX([Ship Date])", "max([ship date])", "MAX(Sales[Ship Date])"),
    ("ZN([Profit])", "zn([profit])", "IF(ISBLANK(Sales[Profit]), 0, Sales[Profit])"),
    ("IFNULL([Discount], 0)", "ifnull([discount], 0)", "IF(ISBLANK(Sales[Discount]), 0, Sales[Discount])"),
    ("[Sales] / [Quantity]", "[sales] / [quantity]", "DIVIDE(Sales[Sales], Sales[Quantity], 0)"),
    ("[Sales] - [Cost]", "[sales] - [cost]", "Sales[Sales] - Sales[Cost]"),
    ("YEAR([Order Date])", "year([order date])", "YEAR(Sales[Order Date])"),
    ("MONTH([Order Date])", "month([order date])", "MONTH(Sales[Order Date])"),
    ("DATEDIFF('day', [Order Date], [Ship Date])", "datediff('day', [order date], [ship date])", "DATEDIFF(Sales[Order Date], Sales[Ship Date], DAY)"),
    ("UPPER([Category])", "upper([category])", "UPPER(Sales[Category])"),
    ("LOWER([Sub-Category])", "lower([sub-category])", "LOWER(Sales[Sub-Category])"),
    ("LEN([Product Name])", "len([product name])", "LEN(Sales[Product Name])"),
    ('CONTAINS([Region], "East")', 'contains([region], "east")', 'CONTAINSSTRING(Sales[Region], "East")'),
    ("ISNULL([Returns])", "isnull([returns])", "ISBLANK(Sales[Returns])"),
    ("[Profit] / [Sales]", "[profit] / [sales]", "DIVIDE(Sales[Profit], Sales[Sales], 0)"),
    ("SUM([Quantity])", "sum([quantity])", "SUM(Sales[Quantity])"),
]


async def seed_translation_memory():
    async with aiosqlite.connect(DATABASE_URL) as db:
        async with db.execute(
            "SELECT COUNT(*) FROM translation_memory WHERE verified = TRUE"
        ) as cursor:
            row = await cursor.fetchone()
            if row and row[0] >= 20:
                logger.info("Translation memory already seeded")
                await load_memory_cache()
                return

        for pattern, normalized, dax_output in SEED_PATTERNS:
            await db.execute(
                """INSERT OR IGNORE INTO translation_memory
                   (tableau_pattern, tableau_pattern_normalized, dax_output, confidence_score, verified, usage_count)
                   VALUES (?, ?, ?, 90, TRUE, 0)""",
                (pattern, normalized, dax_output)
            )
        await db.commit()
        logger.info("Seeded 20 translation patterns")

    await load_memory_cache()
