from fastapi import APIRouter, HTTPException
from api.routes.migrate import get_reports, get_review_items

router = APIRouter()


@router.get("/report/{job_id}")
async def get_report(job_id: str):
    reports = get_reports()
    if job_id not in reports:
        raise HTTPException(status_code=404, detail="Report not found — job may still be running")
    return reports[job_id]


@router.get("/review-items/{job_id}")
async def get_review_items_endpoint(job_id: str):
    items = get_review_items()
    if job_id not in items:
        raise HTTPException(status_code=404, detail="Review items not found")
    return {"items": items[job_id]}
