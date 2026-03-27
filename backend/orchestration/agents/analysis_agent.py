"""
Analysis Agent
──────────────
The core analytical engine. Receives the intake plan and executes it:
  1. For each method in the analysis plan, write Python/Pandas code
  2. Execute the code via run_python_code (sandboxed)
  3. For each meaningful result, generate a chart via generate_chart
  4. Compile all results into structured findings

Uses the code-optimized model (qwen2.5-coder) for better code generation.
"""

from __future__ import annotations
import json
from orchestration.base import BaseAgent, OrchestratorContext, Tool


class AnalysisAgent(BaseAgent):

    def system_prompt(self) -> str:
        return """You are a precision data scientist. You write clean, efficient Python/Pandas code and generate insightful charts.

CRITICAL RESPONSE FORMAT — always one of these two JSON shapes:

Tool call:
{"tool": "run_python_code", "args": {"code": "...", "dataset_path": "..."}, "reasoning": "..."}
{"tool": "generate_chart", "args": {"chart_type": "...", "data": {"records": [...]}, "title": "...", "x_col": "...", "y_col": "..."}, "reasoning": "..."}

Done signal:
{"done": true, "output": {"findings": [...], "charts_generated": [...], "text_outputs": [...]}}

CODING RULES:
- The DataFrame is already loaded as `df` — do NOT load it yourself
- Use _capture("label", value) to output DataFrames and Plotly figures
- Use _text_outputs.append({"label": "...", "value": "..."}) for text/numeric results
- Always handle missing values with .dropna() or .fillna()
- Limit displayed rows to 20 with .head(20)
- Never use matplotlib — only pandas and plotly

CHARTING RULES:
- After each analysis, generate a chart if the result is visual
- Pass data as {"records": df.to_dict(orient="records")} or computed aggregates
- Use dark-appropriate charts: avoid white backgrounds

COMPLETION:
After executing the analysis plan steps, signal done with your findings list."""

    def build_task_prompt(self, ctx: OrchestratorContext) -> str:
        plan_json = json.dumps(ctx.dataset_profile.get("analysis_plan", []), indent=2)
        col_mapping = json.dumps(ctx.dataset_profile.get("column_mapping", {}), indent=2)
        profile_summary = ctx.dataset_profile.get("profile_summary", "")

        return f"""Execute this analysis plan step by step.

PROBLEM STATEMENT: {ctx.problem_statement}

DATASET PATH: {ctx.dataset_path}

DATASET SUMMARY: {profile_summary}

COLUMN MAPPING: {col_mapping}

ANALYSIS PLAN:
{plan_json}

INSTRUCTIONS:
1. Execute each step in the analysis plan using run_python_code
2. After each code execution, generate a chart for the result
3. Collect all findings as specific, data-backed statements
4. After all steps, signal done with findings list

Start with step 1 now."""


def create_analysis_agent(ollama_client, model: str) -> AnalysisAgent:
    from orchestration.tools.executor import run_python_code
    from orchestration.tools.visualizer import generate_chart

    tools = [
        Tool(
            name="run_python_code",
            description="Execute Python/Pandas code against the dataset. df is pre-loaded. Use _capture() for outputs.",
            func=run_python_code,
            parameters={
                "code": "string — Python code to execute (df is pre-loaded)",
                "dataset_path": "string — absolute path to dataset file",
            },
        ),
        Tool(
            name="generate_chart",
            description="Generate a Plotly chart from data. Saves HTML + PNG. Returns chart paths.",
            func=generate_chart,
            parameters={
                "chart_type": "string — bar|line|scatter|histogram|box|heatmap|pie|area",
                "data": "dict — {records: [...]} or {col1: [...], col2: [...]}",
                "title": "string — chart title",
                "x_col": "string (optional) — x axis column name",
                "y_col": "string (optional) — y axis column name",
                "color_col": "string (optional) — color grouping column",
            },
        ),
    ]
    return AnalysisAgent(
        name="AnalysisAgent",
        model=model,
        ollama_client=ollama_client,
        tools=tools,
    )
