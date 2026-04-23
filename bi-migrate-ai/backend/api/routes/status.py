import asyncio
import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException
from db.models import get_job

router = APIRouter()


@router.get("/status/{job_id}")
async def get_status(job_id: str):
    job = await get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.websocket("/ws/status/{job_id}")
async def ws_status(websocket: WebSocket, job_id: str):
    await websocket.accept()
    last_status = None
    retries = 0
    try:
        while True:
            job = await get_job(job_id)
            if not job:
                await websocket.send_json({"error": "Job not found"})
                break

            job_str = json.dumps(job, default=str)
            if job_str != last_status:
                await websocket.send_text(job_str)
                last_status = job_str

            if job.get("status") in ("completed", "failed"):
                break

            await asyncio.sleep(0.5)
    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.send_json({"error": str(e)})
        except Exception:
            pass
    finally:
        try:
            await websocket.close()
        except Exception:
            pass
