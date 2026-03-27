"""
Intake Agent
────────────
First agent in the pipeline. Its job:
  1. Call profile_dataset to understand the data
  2. Interpret the schema in the context of the problem statement
  3. Select the 3 most appropriate analysis methods
  4. Output a structured analysis plan for the Analysis Agent

Input:  problem_statement + dataset_path
Output: dataset_profile + analysis_plan
"""

from __future__ import annotations
import json
from orchestration.base import BaseAgent, OrchestratorContext, Tool


class IntakeAgent(BaseAgent):

    def system_prompt(self) -> str:
        return """You are a senior data intake specialist for DataMind AI. 
Your role is to profile datasets and create precise analysis plans.

CRITICAL RESPONSE FORMAT:
Every response must be a single valid JSON object — no prose, no markdown, no backticks.

Either call a tool:
{"tool": "profile_dataset", "args": {"dataset_path": "..."}, "reasoning": "why"}

Or signal completion:
{"done": true, "output": {"analysis_plan": [...], "profile_summary": "...", "column_mapping": {...}}}

You have ONE tool: profile_dataset. Call it once, then produce your output.
Be precise. Be concise. Focus on what will answer the problem statement."""

    def build_task_prompt(self, ctx: OrchestratorContext) -> str:
        return f"""Profile this dataset and build an analysis plan.

Dataset path: {ctx.dataset_path}
Problem statement: {ctx.problem_statement}

Steps:
1. Call profile_dataset with the dataset path
2. Review the profile — identify relevant columns for the problem
3. Select the 3 best analysis approaches from the suggested_analyses
4. Map each approach to specific columns

Output must include:
- analysis_plan: list of {{
    "method": str,
    "description": str, 
    "columns": [str],
    "chart_type": "bar|line|scatter|histogram|box|heatmap|pie",
    "python_hint": str  (brief hint for the analysis agent)
  }}
- profile_summary: 2-sentence plain English summary of the dataset
- column_mapping: {{role: column_name}} e.g. {{"date_col": "OrderDate", "value_col": "Revenue"}}

Call profile_dataset now."""


def create_intake_agent(ollama_client, model: str) -> IntakeAgent:
    from orchestration.tools.profiler import profile_dataset

    tools = [
        Tool(
            name="profile_dataset",
            description="Load and profile a dataset file. Returns schema, statistics, and analysis suggestions.",
            func=profile_dataset,
            parameters={"dataset_path": "string — absolute path to the dataset file"},
        )
    ]
    return IntakeAgent(
        name="IntakeAgent",
        model=model,
        ollama_client=ollama_client,
        tools=tools,
    )
