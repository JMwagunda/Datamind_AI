"""
Analysis routes — Phase 2 complete implementation.
Replaces Phase 1 stub with real orchestrator integration.
"""
import asyncio
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, Request, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from core.database import get_db
from core.security import decode_token
from models.user import User
from models.dataset import Dataset, DatasetStatus
from models.analysis import AnalysisJob, JobStatus
from api.schemas import AnalysisRequest, AnalysisJobResponse, FollowUpRequest
from api.middleware.auth_middleware import get_current_user
from api.middleware.audit_middleware import log_action

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/analysis", tags=["Analysis"])


@router.post("/run", response_model=AnalysisJobResponse, status_code=status.HTTP_202_ACCEPTED)
async def run_analysis(
    data: AnalysisRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Start an analysis job. Returns immediately — use WS or polling for status."""
    result = await db.execute(
        select(Dataset).where(
            Dataset.id == data.dataset_id,
            Dataset.user_id == current_user.id,
            Dataset.is_deleted == False,
        )
    )
    dataset = result.scalar_one_or_none()

    if not dataset:
        raise HTTPException(status_code=404, detail="Dataset not found")

    if dataset.status == DatasetStatus.ERROR:
        raise HTTPException(status_code=422, detail="Dataset is in error state")

    job = AnalysisJob(
        dataset_id=dataset.id,
        user_id=current_user.id,
        problem_statement=data.problem_statement,
        status=JobStatus.QUEUED,
    )
    db.add(job)
    await db.flush()

    await log_action(
        db, "analysis.started",
        user_id=current_user.id, user_email=current_user.email,
        resource_type="analysis_job", resource_id=job.id, request=request,
        extra_data={"dataset_id": dataset.id, "problem_statement": data.problem_statement[:200]},
    )

    # Launch full orchestration pipeline as background task
    asyncio.create_task(
        _run_orchestration(job.id, dataset.storage_key, data.problem_statement)
    )

    return job


@router.get("/{job_id}/status", response_model=AnalysisJobResponse)
async def get_job_status(
    job_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await db.execute(
        select(AnalysisJob).where(
            AnalysisJob.id == job_id,
            AnalysisJob.user_id == current_user.id,
        )
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.post("/{job_id}/followup")
async def follow_up_question(
    job_id: str,
    data: FollowUpRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Ask a follow-up question on a completed analysis (conversational mode)."""
    result = await db.execute(
        select(AnalysisJob).where(
            AnalysisJob.id == job_id,
            AnalysisJob.user_id == current_user.id,
        )
    )
    job = result.scalar_one_or_none()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    if job.status != JobStatus.COMPLETE:
        raise HTTPException(status_code=422, detail="Analysis must be complete first")

    # Run a lightweight single-agent follow-up
    answer = await _run_followup(data.question, job)
    return {"job_id": job_id, "question": data.question, "answer": answer}


@router.websocket("/ws/{job_id}")
async def analysis_websocket(websocket: WebSocket, job_id: str, token: str):
    """Real-time progress stream for an analysis job."""
    try:
        payload = decode_token(token)
        user_id = payload.get("sub")
    except Exception:
        await websocket.close(code=4001, reason="Invalid token")
        return

    await websocket.accept()

    try:
        while True:
            from core.database import AsyncSessionLocal
            async with AsyncSessionLocal() as db:
                result = await db.execute(
                    select(AnalysisJob).where(
                        AnalysisJob.id == job_id,
                        AnalysisJob.user_id == user_id,
                    )
                )
                job = result.scalar_one_or_none()

            if not job:
                await websocket.send_json({"type": "error", "data": {"message": "Job not found"}})
                break

            if job.status == JobStatus.COMPLETE:
                report_id = None
                if job.report:
                    report_id = job.report.id
                await websocket.send_json({
                    "type": "complete",
                    "data": {"job_id": job_id, "report_id": report_id},
                })
                break
            elif job.status == JobStatus.FAILED:
                await websocket.send_json({
                    "type": "error",
                    "data": {"message": job.error_message or "Analysis failed"},
                })
                break
            else:
                await websocket.send_json({
                    "type": "progress",
                    "data": {
                        "status":  job.status.value,
                        "step":    job.current_step or "Processing...",
                        "pct":     job.progress_pct,
                    },
                })

            await asyncio.sleep(2)

    except WebSocketDisconnect:
        logger.info(f"WebSocket disconnected for job {job_id}")
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        try:
            await websocket.send_json({"type": "error", "data": {"message": str(e)}})
        except Exception:
            pass


# ── Background tasks ──────────────────────────────────────────────

async def _run_orchestration(job_id: str, storage_key: str, problem_statement: str):
    """Launch the full 3-agent pipeline in the background."""
    from orchestration.orchestrator import DataMindOrchestrator

    logger.info(f"[Orchestrator] Starting job {job_id}")
    orch = DataMindOrchestrator()

    try:
        await orch.run_analysis(
            job_id=job_id,
            storage_key=storage_key,
            problem_statement=problem_statement,
        )
    except Exception as e:
        logger.error(f"[Orchestrator] Job {job_id} crashed: {e}", exc_info=True)


async def _run_followup(question: str, job: AnalysisJob) -> str:
    """Single Ollama call for a follow-up question on completed analysis."""
    try:
        from core.config import settings
        import ollama

        context_str = ""
        if job.analysis_result:
            import json
            findings = job.analysis_result.get("findings", [])
            context_str = "\n".join(f"- {f}" for f in findings[:10])

        client = ollama.AsyncClient(host=settings.ollama_host)
        response = await client.chat(
            model=settings.ollama_model_main,
            messages=[
                {
                    "role": "system",
                    "content": "You are a data analyst. Answer follow-up questions concisely based on the analysis findings provided.",
                },
                {
                    "role": "user",
                    "content": f"Analysis findings:\n{context_str}\n\nQuestion: {question}",
                },
            ],
            options={"temperature": 0.2, "num_predict": 512},
        )
        return response["message"]["content"]
    except Exception as e:
        logger.error(f"Follow-up failed: {e}")
        return f"Could not process follow-up: {str(e)}"
