import os
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from db.models import get_job

router = APIRouter()


@router.get("/download/{job_id}")
async def download(job_id: str):
    job = await get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.get("status") != "completed":
        raise HTTPException(status_code=404, detail="Job not complete")

    output_path = job.get("output_path")
    if not output_path or not os.path.exists(output_path):
        raise HTTPException(status_code=404, detail="Output file not found")

    original_filename = job.get("filename", "workbook")
    base = original_filename.rsplit(".", 1)[0] if "." in original_filename else original_filename
    download_name = f"{base}-pbi-package.zip"

    return FileResponse(
        path=output_path,
        media_type="application/octet-stream",
        filename=download_name,
        headers={"Content-Disposition": f'attachment; filename="{download_name}"'},
    )
