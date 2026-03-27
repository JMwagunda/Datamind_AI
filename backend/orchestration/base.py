"""
Base classes and shared types for the DataMind AI orchestration layer.

The orchestration layer uses a simple but powerful pattern:
  - Each Agent has: a system prompt, a set of Tools, and an Ollama model
  - Each Tool is a Python function the agent can call by name
  - The Orchestrator chains agents sequentially, passing context forward
  - All state lives in an OrchestratorContext dict — fully serializable

ReAct loop (per agent):
  1. Agent reasons about current state
  2. Agent decides which tool to call and with what arguments
  3. Tool executes, result appended to context
  4. Agent reasons again until it signals DONE
"""

from __future__ import annotations
import json
import logging
import re
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Callable, Optional
from enum import Enum

logger = logging.getLogger(__name__)


# ── Tool definition ───────────────────────────────────────────────

@dataclass
class Tool:
    """
    A callable tool the agent can invoke.
    name        : used in prompts and JSON calls, e.g. "run_python_code"
    description : shown to LLM so it knows when/how to use it
    func        : async Python coroutine that does the actual work
    parameters  : JSON-schema style dict describing arguments
    """
    name: str
    description: str
    func: Callable
    parameters: dict = field(default_factory=dict)

    async def call(self, **kwargs) -> Any:
        return await self.func(**kwargs)


# ── Agent response signals ────────────────────────────────────────

class AgentSignal(str, Enum):
    TOOL_CALL = "tool_call"   # Agent wants to call a tool
    DONE      = "done"        # Agent has finished its task
    ERROR     = "error"       # Agent encountered an unrecoverable error


@dataclass
class AgentStep:
    signal: AgentSignal
    tool_name: Optional[str] = None
    tool_args: Optional[dict] = None
    output: Optional[Any] = None
    reasoning: Optional[str] = None
    raw_response: Optional[str] = None


# ── Orchestrator context ─────────────────────────────────────────

@dataclass
class OrchestratorContext:
    """
    Shared mutable context passed between all agents.
    Everything stored here must be JSON-serializable so it can be
    persisted to the AnalysisJob record in the database.
    """
    job_id: str
    dataset_path: str          # Path to dataset on local filesystem (downloaded from MinIO)
    problem_statement: str
    dataset_profile: dict = field(default_factory=dict)
    analysis_results: list  = field(default_factory=list)
    charts: list             = field(default_factory=list)   # List of chart file paths
    findings: list           = field(default_factory=list)
    recommendations: list    = field(default_factory=list)
    executive_summary: str   = ""
    errors: list             = field(default_factory=list)

    # Progress callback — set by the orchestrator, called at each step
    progress_callback: Optional[Callable] = field(default=None, repr=False)

    async def emit(self, step: str, pct: int):
        """Emit a progress update via callback (WebSocket)."""
        if self.progress_callback:
            await self.progress_callback(step, pct)

    def to_dict(self) -> dict:
        return {
            "job_id": self.job_id,
            "dataset_path": self.dataset_path,
            "problem_statement": self.problem_statement,
            "dataset_profile": self.dataset_profile,
            "analysis_results": self.analysis_results,
            "charts": self.charts,
            "findings": self.findings,
            "recommendations": self.recommendations,
            "executive_summary": self.executive_summary,
            "errors": self.errors,
        }


# ── Base Agent ────────────────────────────────────────────────────

class BaseAgent(ABC):
    """
    Abstract base agent. Subclasses implement system_prompt() and
    build_task_prompt() — the ReAct loop is handled here.
    """

    MAX_ITERATIONS = 10   # Safety cap — prevents infinite loops

    def __init__(
        self,
        name: str,
        model: str,
        ollama_client,
        tools: list[Tool],
    ):
        self.name = name
        self.model = model
        self.ollama_client = ollama_client
        self.tools: dict[str, Tool] = {t.name: t for t in tools}
        self.logger = logging.getLogger(f"datamind.agent.{name}")

    @abstractmethod
    def system_prompt(self) -> str:
        """Return the system prompt for this agent."""

    @abstractmethod
    def build_task_prompt(self, ctx: OrchestratorContext) -> str:
        """Build the initial task prompt from the current context."""

    def _tools_description(self) -> str:
        """Format all available tools for the LLM prompt."""
        lines = ["Available tools (call exactly one per response):\n"]
        for tool in self.tools.values():
            lines.append(f"Tool: {tool.name}")
            lines.append(f"  Description: {tool.description}")
            if tool.parameters:
                lines.append(f"  Parameters: {json.dumps(tool.parameters, indent=2)}")
            lines.append("")
        return "\n".join(lines)

    def _parse_response(self, text: str) -> AgentStep:
        """
        Parse the LLM response to extract either a tool call or a DONE signal.

        Expected formats:
          TOOL_CALL: {"tool": "tool_name", "args": {...}}
          DONE: {"done": true, "output": {...}}
        """
        text = text.strip()

        # Try to find JSON block
        json_match = re.search(r'\{[\s\S]*\}', text)
        if not json_match:
            return AgentStep(
                signal=AgentSignal.ERROR,
                reasoning=text,
                raw_response=text,
            )

        try:
            data = json.loads(json_match.group())
        except json.JSONDecodeError:
            return AgentStep(
                signal=AgentSignal.ERROR,
                reasoning=f"Could not parse JSON: {text[:200]}",
                raw_response=text,
            )

        # Check for DONE signal
        if data.get("done"):
            return AgentStep(
                signal=AgentSignal.DONE,
                output=data.get("output"),
                reasoning=data.get("reasoning", ""),
                raw_response=text,
            )

        # Check for tool call
        if "tool" in data:
            tool_name = data["tool"]
            if tool_name not in self.tools:
                return AgentStep(
                    signal=AgentSignal.ERROR,
                    reasoning=f"Unknown tool: {tool_name}",
                    raw_response=text,
                )
            return AgentStep(
                signal=AgentSignal.TOOL_CALL,
                tool_name=tool_name,
                tool_args=data.get("args", {}),
                reasoning=data.get("reasoning", ""),
                raw_response=text,
            )

        return AgentStep(
            signal=AgentSignal.ERROR,
            reasoning=f"Unrecognized response format: {text[:200]}",
            raw_response=text,
        )

    async def run(self, ctx: OrchestratorContext) -> dict:
        """
        Execute the ReAct loop for this agent.
        Returns the final output dict when DONE or after MAX_ITERATIONS.
        """
        messages = [
            {"role": "system", "content": self.system_prompt()},
            {"role": "user",   "content": self.build_task_prompt(ctx)},
        ]

        tool_descriptions = self._tools_description()
        messages[0]["content"] += f"\n\n{tool_descriptions}"

        for iteration in range(self.MAX_ITERATIONS):
            self.logger.debug(f"[{self.name}] Iteration {iteration + 1}/{self.MAX_ITERATIONS}")

            response = await self.ollama_client.chat(
                model=self.model,
                messages=messages,
                options={"temperature": 0.1, "num_predict": 2048},
            )
            raw = response["message"]["content"]
            self.logger.debug(f"[{self.name}] Raw response: {raw[:300]}...")

            step = self._parse_response(raw)

            if step.signal == AgentSignal.DONE:
                self.logger.info(f"[{self.name}] Completed after {iteration + 1} iterations")
                return step.output or {}

            if step.signal == AgentSignal.ERROR:
                self.logger.warning(f"[{self.name}] Error: {step.reasoning}")
                # Give the model one chance to correct itself
                messages.append({"role": "assistant", "content": raw})
                messages.append({
                    "role": "user",
                    "content": f"Your response was not valid JSON. Error: {step.reasoning}\n"
                               "Please respond with exactly one valid JSON object.",
                })
                continue

            # Execute tool call
            tool = self.tools[step.tool_name]
            self.logger.info(f"[{self.name}] Calling tool: {step.tool_name}")
            try:
                tool_result = await tool.call(**step.tool_args)
                result_str = json.dumps(tool_result, default=str)[:4000]  # Truncate huge results
            except Exception as e:
                result_str = json.dumps({"error": str(e)})
                self.logger.error(f"[{self.name}] Tool {step.tool_name} failed: {e}")

            # Append exchange to conversation
            messages.append({"role": "assistant", "content": raw})
            messages.append({
                "role": "user",
                "content": f"Tool result for {step.tool_name}:\n{result_str}\n\n"
                           "Continue with the next step or signal DONE if complete.",
            })

        # Max iterations hit — return what we have
        self.logger.warning(f"[{self.name}] Hit max iterations ({self.MAX_ITERATIONS})")
        return {"warning": "Max iterations reached", "partial": True}
