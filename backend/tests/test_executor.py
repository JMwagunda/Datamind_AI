"""
Tests for the sandboxed code executor.
"""
import pytest
import os

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
SALES_CSV = os.path.join(FIXTURES, "sales_data.csv")


# ── Security scanner tests ────────────────────────────────────────

def test_scan_allows_safe_code():
    from orchestration.tools.executor import scan_code
    code = "result = df.groupby('region')['revenue'].sum()"
    safe, violations = scan_code(code)
    assert safe
    assert violations == []


def test_scan_blocks_os_import():
    from orchestration.tools.executor import scan_code
    code = "import os; os.system('rm -rf /')"
    safe, violations = scan_code(code)
    assert not safe
    assert any("os" in v for v in violations)


def test_scan_blocks_subprocess():
    from orchestration.tools.executor import scan_code
    code = "import subprocess; subprocess.run(['ls'])"
    safe, violations = scan_code(code)
    assert not safe


def test_scan_blocks_socket():
    from orchestration.tools.executor import scan_code
    code = "import socket; s = socket.socket()"
    safe, violations = scan_code(code)
    assert not safe


def test_scan_blocks_eval():
    from orchestration.tools.executor import scan_code
    code = "eval('__import__(\"os\").system(\"id\")')"
    safe, violations = scan_code(code)
    assert not safe


def test_scan_blocks_exec():
    from orchestration.tools.executor import scan_code
    code = "exec('import os')"
    safe, violations = scan_code(code)
    assert not safe


def test_scan_allows_pandas():
    from orchestration.tools.executor import scan_code
    code = """
import pandas as pd
import numpy as np
import plotly.express as px

result = df.describe()
fig = px.bar(df, x='region', y='revenue')
"""
    safe, violations = scan_code(code)
    assert safe


def test_scan_blocks_builtins_escape():
    from orchestration.tools.executor import scan_code
    code = "x = ().__class__.__bases__[0].__subclasses__()"
    safe, violations = scan_code(code)
    assert not safe


# ── Execution tests ───────────────────────────────────────────────

@pytest.mark.asyncio
async def test_execute_basic_aggregation():
    from orchestration.tools.executor import run_python_code
    code = """
summary = df.groupby('region')['revenue'].sum().reset_index()
summary.columns = ['Region', 'Total Revenue']
_capture('regional_summary', summary)
"""
    result = await run_python_code(code, SALES_CSV)
    assert result["success"] is True
    assert len(result.get("dataframes", [])) > 0


@pytest.mark.asyncio
async def test_execute_text_output():
    from orchestration.tools.executor import run_python_code
    code = """
total = df['revenue'].sum()
_text_outputs.append({"label": "total_revenue", "value": f"${total:,.2f}"})
"""
    result = await run_python_code(code, SALES_CSV)
    assert result["success"] is True
    assert len(result.get("text_outputs", [])) > 0


@pytest.mark.asyncio
async def test_execute_blocks_network_code():
    from orchestration.tools.executor import run_python_code
    code = "import socket; socket.connect(('google.com', 80))"
    result = await run_python_code(code, SALES_CSV)
    assert result["success"] is False
    assert result.get("blocked") is True


@pytest.mark.asyncio
async def test_execute_timeout():
    from orchestration.tools.executor import run_python_code
    code = "import time; time.sleep(999)"
    result = await run_python_code(code, SALES_CSV, timeout=2)
    assert result["success"] is False
    assert "timed out" in result.get("error", "").lower()


@pytest.mark.asyncio
async def test_execute_syntax_error():
    from orchestration.tools.executor import run_python_code
    code = "this is not valid python !!!"
    result = await run_python_code(code, SALES_CSV)
    assert result["success"] is False


@pytest.mark.asyncio
async def test_execute_plotly_figure():
    from orchestration.tools.executor import run_python_code
    code = """
import plotly.express as px
fig = px.bar(df.groupby('region')['revenue'].sum().reset_index(), x='region', y='revenue')
"""
    result = await run_python_code(code, SALES_CSV)
    assert result["success"] is True
    # Should capture plotly figures named fig*
    assert len(result.get("figure_specs", [])) > 0
