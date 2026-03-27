"""
Integration tests for the full orchestration pipeline.
These mock Ollama to test the flow without a running LLM.
"""
import pytest
import os
import json
from unittest.mock import AsyncMock, patch, MagicMock

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
SALES_CSV = os.path.join(FIXTURES, "sales_data.csv")


# ── Mock Ollama responses ─────────────────────────────────────────

def make_intake_response(dataset_path):
    """Simulates Intake Agent calling profile_dataset then signalling done."""
    return {
        "message": {
            "content": json.dumps({
                "done": True,
                "output": {
                    "analysis_plan": [
                        {
                            "method": "Revenue by Region",
                            "description": "Aggregate total revenue by region",
                            "columns": ["region", "revenue"],
                            "chart_type": "bar",
                            "python_hint": "df.groupby('region')['revenue'].sum()"
                        }
                    ],
                    "profile_summary": "500-row sales dataset with revenue, region, and product columns.",
                    "column_mapping": {"category_col": "region", "value_col": "revenue"}
                }
            })
        }
    }

def make_analysis_response():
    return {
        "message": {
            "content": json.dumps({
                "done": True,
                "output": {
                    "findings": [
                        "East region leads with $245,000 in total revenue (34% of total)",
                        "Widget A is the top-selling product at $180,000",
                        "Revenue shows upward trend through Q3 before declining in Q4",
                    ],
                    "charts_generated": [],
                    "text_outputs": []
                }
            })
        }
    }

def make_reporting_response():
    return {
        "message": {
            "content": json.dumps({
                "done": True,
                "output": {
                    "executive_summary": "Sales analysis reveals strong East region performance with 34% revenue share. Corrective action needed in South region.",
                    "findings": ["East region: $245K (34%)", "Widget A top product: $180K"],
                    "recommendations": ["Double down on East region", "Investigate South decline"],
                    "html_path": "/tmp/test_report.html",
                    "pdf_path": None,
                    "report_id": "test-report-001",
                }
            })
        }
    }


@pytest.mark.asyncio
async def test_base_agent_react_loop():
    """Test the ReAct loop parses tool calls and DONE signals correctly."""
    from orchestration.base import BaseAgent, OrchestratorContext, Tool, AgentSignal

    class MockAgent(BaseAgent):
        def system_prompt(self): return "Test agent"
        def build_task_prompt(self, ctx): return "Do something"

    call_count = 0
    async def mock_tool(value):
        return {"result": f"processed: {value}"}

    async def mock_chat(model, messages, options=None):
        nonlocal call_count
        call_count += 1
        if call_count == 1:
            return {"message": {"content": json.dumps({
                "tool": "mock_tool", "args": {"value": "test"}, "reasoning": "testing"
            })}}
        else:
            return {"message": {"content": json.dumps({
                "done": True, "output": {"result": "done"}
            })}}

    mock_ollama = MagicMock()
    mock_ollama.chat = mock_chat

    tools = [Tool("mock_tool", "A test tool", mock_tool, {})]
    agent = MockAgent("TestAgent", "test-model", mock_ollama, tools)

    ctx = OrchestratorContext(
        job_id="test-job",
        dataset_path=SALES_CSV,
        problem_statement="Test problem",
    )

    result = await agent.run(ctx)
    assert result == {"result": "done"}
    assert call_count == 2


@pytest.mark.asyncio
async def test_agent_handles_invalid_json_gracefully():
    """Agent should recover from malformed LLM output."""
    from orchestration.base import BaseAgent, OrchestratorContext, Tool

    class MockAgent(BaseAgent):
        def system_prompt(self): return "Test agent"
        def build_task_prompt(self, ctx): return "Do something"

    call_count = 0
    async def mock_chat(model, messages, options=None):
        nonlocal call_count
        call_count += 1
        if call_count <= 2:
            return {"message": {"content": "This is not JSON at all"}}
        return {"message": {"content": json.dumps({"done": True, "output": {"recovered": True}})}}

    mock_ollama = MagicMock()
    mock_ollama.chat = mock_chat

    agent = MockAgent("TestAgent", "test", mock_ollama, [])
    ctx = OrchestratorContext(job_id="x", dataset_path=SALES_CSV, problem_statement="test")
    result = await agent.run(ctx)
    assert result.get("recovered") is True


@pytest.mark.asyncio
async def test_security_scan_called_before_execution():
    """Ensure that run_python_code calls the AST scanner."""
    from orchestration.tools.executor import run_python_code

    malicious = "import os; os.system('cat /etc/passwd')"
    result = await run_python_code(malicious, SALES_CSV)
    assert result["success"] is False
    assert result.get("blocked") is True


@pytest.mark.asyncio
async def test_profiler_feeds_analysis_agent():
    """End-to-end test: profile → analysis code executes correctly."""
    from orchestration.tools.profiler import profile_dataset
    from orchestration.tools.executor import run_python_code

    profile = await profile_dataset(SALES_CSV)
    assert profile["row_count"] == 500

    # Use a known-good column from the profile to run analysis
    numeric_cols = [c for c, v in profile["columns"].items() if v["dtype"] == "numeric"]
    cat_cols     = [c for c, v in profile["columns"].items() if v["dtype"] == "categorical"]

    assert len(numeric_cols) > 0
    assert len(cat_cols) > 0

    # Simulate what Analysis Agent would generate
    code = f"""
summary = df.groupby('{cat_cols[0]}')['{numeric_cols[0]}'].sum().reset_index()
summary.columns = ['Group', 'Total']
_capture('group_summary', summary)
_text_outputs.append({{"label": "row_count", "value": str(len(df))}})
"""
    result = await run_python_code(code, SALES_CSV)
    assert result["success"] is True
    assert len(result["dataframes"]) > 0
    assert result["dataframes"][0]["data"][0]["Total"] > 0
