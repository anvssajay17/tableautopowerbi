import logging
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
from db.models import DATABASE_URL
import aiosqlite

logger = logging.getLogger(__name__)
router = APIRouter()

# Promotion alert threshold
REJECTION_ALERT_THRESHOLD = 3


class FeedbackRequest(BaseModel):
    reproducibility_id: str
    action: str  # approve | reject | edit
    corrected_dax: Optional[str] = None
    user_note: Optional[str] = None


@router.post("/feedback")
async def submit_feedback(body: FeedbackRequest):
    if body.action in ("reject", "edit"):
        # Record failure
        async with aiosqlite.connect(DATABASE_URL) as db:
            await db.execute(
                """INSERT INTO failure_records
                   (reproducibility_id, original_formula, original_dax, corrected_dax, user_note)
                   VALUES (?, '', '', ?, ?)""",
                (body.reproducibility_id, body.corrected_dax or "", body.user_note or "")
            )
            await db.execute(
                """UPDATE translation_memory
                   SET rejection_count = rejection_count + 1
                   WHERE id IN (
                       SELECT id FROM translation_memory ORDER BY usage_count DESC LIMIT 1
                   )"""
            )
            await db.commit()

            # Check if we need to alert
            async with db.execute(
                "SELECT SUM(1) FROM failure_records WHERE reproducibility_id = ?",
                (body.reproducibility_id,)
            ) as cursor:
                row = await cursor.fetchone()
                count = row[0] if row else 0
                if count >= REJECTION_ALERT_THRESHOLD:
                    logger.warning(
                        f"MAINTAINER ALERT: formula {body.reproducibility_id} has been rejected {count} times — review needed"
                    )

    elif body.action == "approve":
        async with aiosqlite.connect(DATABASE_URL) as db:
            await db.execute(
                """UPDATE translation_memory SET usage_count = usage_count + 1
                   WHERE id IN (
                       SELECT id FROM translation_memory ORDER BY usage_count DESC LIMIT 1
                   )"""
            )
            await db.commit()

    return {"status": "ok"}
