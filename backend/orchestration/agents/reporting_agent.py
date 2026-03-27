"""
Reporting Agent
───────────────
Final agent. Synthesizes all analysis outputs into a polished,
executive-ready report with:
  - Plain-English executive summary
  - Ranked key findings (data-backed)
  - Specific, actionable recommendations
  - Full HTML + PDF report file

Uses the main language model for its writing quality.
"""

from __future__ import annotations
import json
from orchestration.base import BaseAgent, OrchestratorContext, Tool


class ReportingAgent(BaseAgent):

    def system_prompt(self) -> str:
        return """You are a senior business analyst and data storyteller at DataMind AI.
Your writing is clear, precise, and executive-ready. You translate data findings into business insights.

CRITICAL RESPONSE FORMAT:

Tool call:
{"tool": "build_report", "args": {...}, "reasoning": "..."}

Done signal:
{"done": true, "output": {"executive_summary": "...", "findings": [...], "recommendations": [...]}}

WRITING STANDARDS:
- Executive summary: 3-4 sentences, business impact focused, no jargon
- Findings: 4-6 specific statements, each referencing actual numbers
- Recommendations: 3-5 actionable items, each starting with an action verb
- Avoid vague language: say "Revenue declined 23% in Q3" not "Revenue went down"

REPORT TOOL:
Call build_report with all data, then signal done."""

    def build_task_prompt(self, ctx: OrchestratorContext) -> str:
        findings_json = json.dumps(ctx.analysis_results, indent=2)[:3000]
        charts_json   = json.dumps([{"title": c.get("title"), "chart_id": c.get("chart_id")} for c in ctx.charts], indent=2)

        return f"""Write an executive report for this analysis.

PROBLEM STATEMENT: {ctx.problem_statement}

ANALYSIS FINDINGS:
{findings_json}

CHARTS GENERATED:
{charts_json}

INSTRUCTIONS:
1. Distill the findings into 4-6 specific, numbered data points
2. Write an executive summary (3-4 sentences, business-focused)
3. Write 3-5 actionable recommendations based on the findings
4. Call build_report with title, executive_summary, findings, recommendations, charts, analysis_results
5. After build_report completes, signal done with the summary, findings, and recommendations

Important: Reference specific numbers from the analysis. Be concrete.

Call build_report now."""


def create_reporting_agent(ollama_client, model: str) -> ReportingAgent:
    from orchestration.tools.exporter import build_report

    tools = [
        Tool(
            name="build_report",
            description="Build HTML + PDF report from analysis results. Returns file paths.",
            func=build_report,
            parameters={
                "title": "string",
                "problem_statement": "string",
                "executive_summary": "string",
                "findings": "list of strings",
                "recommendations": "list of strings",
                "charts": "list of chart dicts from generate_chart",
                "analysis_results": "list of execution result dicts",
            },
        ),
    ]
    return ReportingAgent(
        name="ReportingAgent",
        model=model,
        ollama_client=ollama_client,
        tools=tools,
    )
