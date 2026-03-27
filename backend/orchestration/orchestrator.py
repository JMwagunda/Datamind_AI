"""
DataMind AI — Main Orchestrator
────────────────────────────────
Chains the three agents (Intake → Analysis → Reporting) and manages:
  • Dataset download from MinIO to local temp filesystem
  • Job status updates in PostgreSQL
  • Real-time WebSocket progress events
  • Error handling and cleanup
  • Final report storage back to MinIO

Called from:
  api/routes/analysis.py → _run_orchestration() background task
"""

from __future__ import annotations
import asyncio
import logging
import os
import tempfile
from datetime import datetime, timezone
from typing import Callable, Optional

logger = logging.getLogger(__name__)


class DataMindOrchestrator:
    """
    Main orchestration controller. Instantiated once per analysis job.
    """

    def __init__(self):
        from core.config import settings
        import ollama

        self.settings = settings
        # Create async Ollama client pointed at local instance
        self.ollama = ollama.AsyncClient(host=settings.ollama_host)

        # Lazy-init agents (avoids import cost at startup)
        self._intake_agent   = None
        self._analysis_agent = None
        self._reporting_agent = None

    def _get_intake_agent(self):
        if not self._intake_agent:
            from orchestration.agents.intake_agent import create_intake_agent
            self._intake_agent = create_intake_agent(
                self.ollama,
                self.settings.ollama_model_main,
            )
        return self._intake_agent

    def _get_analysis_agent(self):
        if not self._analysis_agent:
            from orchestration.agents.analysis_agent import create_analysis_agent
            self._analysis_agent = create_analysis_agent(
                self.ollama,
                self.settings.ollama_model_code,
            )
        return self._analysis_agent

    def _get_reporting_agent(self):
        if not self._reporting_agent:
            from orchestration.agents.reporting_agent import create_reporting_agent
            self._reporting_agent = create_reporting_agent(
                self.ollama,
                self.settings.ollama_model_main,
            )
        return self._reporting_agent

    async def run_analysis(
        self,
        job_id: str,
        storage_key: str,
        problem_statement: str,
        progress_callback: Optional[Callable] = None,
    ) -> dict:
        """
        Execute the full 3-agent analysis pipeline.

        Args:
            job_id:             Database ID of the AnalysisJob
            storage_key:        MinIO object key for the dataset file
            problem_statement:  User's natural language question
            progress_callback:  async fn(step: str, pct: int) for WebSocket updates

        Returns:
            {
              "status": "complete" | "failed",
              "report_id": str,
              "executive_summary": str,
              "findings": [...],
              "recommendations": [...],
              "html_path": str,
              "pdf_path": str,
            }
        """
        from orchestration.base import OrchestratorContext

        dataset_path = None

        try:
            # ── 1. Update job: RUNNING ────────────────────────────
            await self._update_job(job_id, status="running", step="Downloading dataset...", pct=5)
            if progress_callback:
                await progress_callback("Downloading dataset...", 5)

            # ── 2. Download dataset from MinIO to local tmp ───────
            dataset_path = await self._download_dataset(storage_key)
            logger.info(f"[Job {job_id}] Dataset downloaded to {dataset_path}")

            # ── 3. Build shared context ───────────────────────────
            ctx = OrchestratorContext(
                job_id=job_id,
                dataset_path=dataset_path,
                problem_statement=problem_statement,
                progress_callback=progress_callback,
            )

            # ── 4. AGENT 1: Intake ────────────────────────────────
            await self._update_job(job_id, step="Profiling dataset...", pct=15)
            logger.info(f"[Job {job_id}] Starting Intake Agent")

            intake_result = await self._get_intake_agent().run(ctx)

            # Merge intake output into context
            ctx.dataset_profile = {
                "analysis_plan":    intake_result.get("analysis_plan", []),
                "profile_summary":  intake_result.get("profile_summary", ""),
                "column_mapping":   intake_result.get("column_mapping", {}),
            }

            await self._update_job(
                job_id,
                step="Running analysis...",
                pct=35,
                intake_result=intake_result,
            )
            logger.info(f"[Job {job_id}] Intake complete. Plan: {len(ctx.dataset_profile['analysis_plan'])} steps")

            # ── 5. AGENT 2: Analysis ──────────────────────────────
            if progress_callback:
                await progress_callback("Running analysis...", 35)

            analysis_result = await self._get_analysis_agent().run(ctx)

            # Extract findings and charts from analysis output
            ctx.analysis_results = analysis_result.get("text_outputs", [])
            ctx.charts           = analysis_result.get("charts_generated", [])
            ctx.findings         = analysis_result.get("findings", [])

            await self._update_job(
                job_id,
                step="Generating report...",
                pct=70,
                analysis_result=analysis_result,
            )
            logger.info(f"[Job {job_id}] Analysis complete. {len(ctx.charts)} charts, {len(ctx.findings)} findings")

            # ── 6. AGENT 3: Reporting ─────────────────────────────
            if progress_callback:
                await progress_callback("Generating report...", 70)

            # Populate charts list for the reporting agent
            # (charts were saved to temp files by the analysis agent's tools)
            all_charts = []
            for step_result in ctx.analysis_results:
                if isinstance(step_result, dict) and "figure_specs" in step_result:
                    all_charts.extend(step_result.get("figure_specs", []))

            reporting_result = await self._get_reporting_agent().run(ctx)

            executive_summary = reporting_result.get("executive_summary", "")
            findings          = reporting_result.get("findings", ctx.findings)
            recommendations   = reporting_result.get("recommendations", [])
            html_path         = reporting_result.get("html_path", "")
            pdf_path          = reporting_result.get("pdf_path", "")
            report_id         = reporting_result.get("report_id", "")

            logger.info(f"[Job {job_id}] Report generated: {report_id}")

            # ── 7. Upload report files to MinIO ───────────────────
            await self._update_job(job_id, step="Saving report...", pct=85)
            if progress_callback:
                await progress_callback("Saving report...", 85)

            pdf_storage_key  = None
            html_storage_key = None

            if pdf_path and os.path.exists(pdf_path):
                pdf_storage_key = await self._upload_report(pdf_path, report_id, "pdf")
            if html_path and os.path.exists(html_path):
                html_storage_key = await self._upload_report(html_path, report_id, "html")

            # ── 8. Save Report record to DB ───────────────────────
            db_report_id = await self._save_report(
                job_id=job_id,
                report_id=report_id,
                executive_summary=executive_summary,
                findings=findings,
                recommendations=recommendations,
                pdf_storage_key=pdf_storage_key,
                html_storage_key=html_storage_key,
            )

            # ── 9. Mark job COMPLETE ──────────────────────────────
            await self._update_job(job_id, status="complete", step="Complete", pct=100)
            if progress_callback:
                await progress_callback("Analysis complete!", 100)

            logger.info(f"[Job {job_id}] ✓ Analysis pipeline complete. Report: {db_report_id}")

            return {
                "status":            "complete",
                "report_id":         db_report_id,
                "executive_summary": executive_summary,
                "findings":          findings,
                "recommendations":   recommendations,
            }

        except Exception as e:
            logger.error(f"[Job {job_id}] Pipeline failed: {e}", exc_info=True)
            await self._update_job(
                job_id,
                status="failed",
                step="Failed",
                pct=0,
                error=str(e),
            )
            if progress_callback:
                await progress_callback(f"Analysis failed: {str(e)}", 0)
            return {"status": "failed", "error": str(e)}

        finally:
            # Clean up temp dataset file
            if dataset_path and os.path.exists(dataset_path):
                try:
                    os.unlink(dataset_path)
                except Exception:
                    pass

    # ── Private helpers ───────────────────────────────────────────

    async def _download_dataset(self, storage_key: str) -> str:
        """Download dataset from MinIO to a local temp file. Returns path."""
        from core.storage import storage

        # Run sync MinIO download in thread pool to avoid blocking event loop
        loop = asyncio.get_event_loop()
        file_bytes = await loop.run_in_executor(None, storage.download_dataset, storage_key)

        # Determine extension from storage key
        ext = storage_key.rsplit(".", 1)[-1] if "." in storage_key else "csv"

        with tempfile.NamedTemporaryFile(
            suffix=f".{ext}",
            delete=False,
            prefix="datamind_ds_",
        ) as f:
            f.write(file_bytes)
            return f.name

    async def _upload_report(self, file_path: str, report_id: str, file_type: str) -> str:
        """Upload a report file to MinIO. Returns storage key."""
        from core.storage import storage

        with open(file_path, "rb") as f:
            data = f.read()

        loop = asyncio.get_event_loop()
        storage_key = await loop.run_in_executor(
            None,
            storage.upload_report,
            data, report_id, file_type,
        )
        return storage_key

    async def _update_job(
        self,
        job_id: str,
        status: Optional[str] = None,
        step: Optional[str] = None,
        pct: Optional[int] = None,
        intake_result: Optional[dict] = None,
        analysis_result: Optional[dict] = None,
        error: Optional[str] = None,
    ):
        """Update AnalysisJob record in the database."""
        from core.database import AsyncSessionLocal
        from models.analysis import AnalysisJob, JobStatus
        from sqlalchemy import update

        updates: dict = {}
        if status:
            updates["status"] = JobStatus(status)
        if step:
            updates["current_step"] = step
        if pct is not None:
            updates["progress_pct"] = pct
        if intake_result:
            updates["intake_result"] = intake_result
        if analysis_result:
            updates["analysis_result"] = analysis_result
        if error:
            updates["error_message"] = error
        if status == "running" and "started_at" not in updates:
            updates["started_at"] = datetime.now(timezone.utc)
        if status in ("complete", "failed"):
            updates["completed_at"] = datetime.now(timezone.utc)

        if not updates:
            return

        try:
            async with AsyncSessionLocal() as db:
                await db.execute(
                    update(AnalysisJob).where(AnalysisJob.id == job_id).values(**updates)
                )
                await db.commit()
        except Exception as e:
            logger.error(f"Failed to update job {job_id}: {e}")

    async def _save_report(
        self,
        job_id: str,
        report_id: str,
        executive_summary: str,
        findings: list,
        recommendations: list,
        pdf_storage_key: Optional[str],
        html_storage_key: Optional[str],
    ) -> str:
        """Create Report record in the database. Returns DB report ID."""
        from core.database import AsyncSessionLocal
        from models.analysis import AnalysisJob, Report
        from sqlalchemy import select

        async with AsyncSessionLocal() as db:
            # Get job to find user_id
            result = await db.execute(
                select(AnalysisJob).where(AnalysisJob.id == job_id)
            )
            job = result.scalar_one_or_none()
            if not job:
                raise ValueError(f"Job {job_id} not found")

            report = Report(
                job_id=job_id,
                user_id=job.user_id,
                title=f"Analysis: {job.problem_statement[:60]}{'...' if len(job.problem_statement) > 60 else ''}",
                executive_summary=executive_summary,
                findings_json={"findings": findings},
                recommendations_json={"recommendations": recommendations},
                pdf_storage_key=pdf_storage_key,
                html_storage_key=html_storage_key,
            )
            db.add(report)
            await db.commit()
            await db.refresh(report)
            return report.id
