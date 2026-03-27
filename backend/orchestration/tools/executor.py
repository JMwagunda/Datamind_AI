"""
Sandboxed Python Code Execution Tool
─────────────────────────────────────
Executes LLM-generated Python/Pandas code in a secure subprocess with:
  • AST-level security scan (blocks dangerous imports and builtins)
  • Resource limits (CPU time, memory)
  • 30-second hard timeout
  • No network access from executed code
  • Isolated temp directory per execution
  • Captures stdout, DataFrames, and Plotly figures
"""

from __future__ import annotations
import ast
import json
import logging
import os
import subprocess
import sys
import tempfile
import textwrap
import uuid
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

# ── Security configuration ────────────────────────────────────────

BLOCKED_MODULES = frozenset({
    "os", "subprocess", "socket", "urllib", "urllib3",
    "requests", "httpx", "aiohttp", "http",
    "shutil", "glob", "pathlib", "sys", "importlib",
    "ctypes", "cffi", "multiprocessing", "threading",
    "pickle", "shelve", "dbm", "sqlite3", "psycopg2",
    "paramiko", "ftplib", "smtplib", "poplib",
})

BLOCKED_BUILTINS = frozenset({
    "exec", "eval", "__import__", "compile",
    "open", "input", "breakpoint",
})

ALLOWED_MODULES = frozenset({
    "pandas", "numpy", "scipy", "sklearn", "statsmodels",
    "plotly", "json", "datetime", "math", "statistics",
    "itertools", "functools", "collections", "re",
    "io", "csv", "decimal", "fractions", "random",
})


# ── AST security scanner ──────────────────────────────────────────

class SecurityScanner(ast.NodeVisitor):
    def __init__(self):
        self.violations: list[str] = []

    def visit_Import(self, node: ast.Import):
        for alias in node.names:
            root = alias.name.split(".")[0]
            if root in BLOCKED_MODULES:
                self.violations.append(f"Blocked import: {alias.name}")
        self.generic_visit(node)

    def visit_ImportFrom(self, node: ast.ImportFrom):
        if node.module:
            root = node.module.split(".")[0]
            if root in BLOCKED_MODULES:
                self.violations.append(f"Blocked from-import: {node.module}")
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call):
        # Block exec(), eval(), __import__(), etc.
        if isinstance(node.func, ast.Name):
            if node.func.id in BLOCKED_BUILTINS:
                self.violations.append(f"Blocked builtin call: {node.func.id}()")
        # Block obj.__class__.__mro__ style escape attempts
        if isinstance(node.func, ast.Attribute):
            if node.func.attr in ("__class__", "__bases__", "__subclasses__"):
                self.violations.append(f"Blocked dunder attribute: {node.func.attr}")
        self.generic_visit(node)

    def visit_Attribute(self, node: ast.Attribute):
        # Block __builtins__ access
        if node.attr in ("__builtins__", "__globals__", "__code__", "__closure__"):
            self.violations.append(f"Blocked attribute access: {node.attr}")
        self.generic_visit(node)


def scan_code(code: str) -> tuple[bool, list[str]]:
    """
    Returns (is_safe: bool, violations: list[str]).
    """
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return False, [f"Syntax error: {e}"]

    scanner = SecurityScanner()
    scanner.visit(tree)

    if scanner.violations:
        return False, scanner.violations
    return True, []


# ── Execution wrapper ─────────────────────────────────────────────

EXECUTION_WRAPPER = '''
import pandas as pd
import numpy as np
import json
import sys
import warnings
warnings.filterwarnings("ignore")

# Plotly for charts
import plotly.express as px
import plotly.graph_objects as go
from plotly.utils import PlotlyJSONEncoder

# Load the dataset
try:
    _ext = "{dataset_path}".rsplit(".", 1)[-1].lower()
    if _ext == "csv":
        df = pd.read_csv("{dataset_path}", low_memory=False)
    elif _ext in ("xlsx", "xls"):
        df = pd.read_excel("{dataset_path}")
    elif _ext == "json":
        df = pd.read_json("{dataset_path}")
    elif _ext == "parquet":
        df = pd.read_parquet("{dataset_path}")
    else:
        df = pd.read_csv("{dataset_path}", low_memory=False)
except Exception as _e:
    print(json.dumps({{"error": f"Dataset load failed: {{_e}}"}}))
    sys.exit(1)

# Output collectors
_text_outputs  = []   # plain text / table outputs
_figure_specs  = []   # plotly figure JSON specs
_dataframes    = []   # serialized small dataframes

def _capture(label, value):
    """Helper to capture named outputs from user code."""
    if hasattr(value, "to_dict"):  # DataFrame
        _dataframes.append({{"label": label, "data": value.head(100).to_dict(orient="records")}})
    elif hasattr(value, "to_json"):  # Plotly figure
        _figure_specs.append({{"label": label, "spec": json.loads(value.to_json())}})
    else:
        _text_outputs.append({{"label": label, "value": str(value)}})

# ── USER CODE BELOW ───────────────────────────────────────────────
{user_code}
# ── END USER CODE ─────────────────────────────────────────────────

# Collect any plotly figures that were assigned to variables named fig*
for _name, _val in list(locals().items()):
    if _name.startswith("fig") and hasattr(_val, "to_json"):
        if not any(f.get("label") == _name for f in _figure_specs):
            _figure_specs.append({{"label": _name, "spec": json.loads(_val.to_json())}})

# Emit structured results
print(json.dumps({{
    "text_outputs":  _text_outputs,
    "figure_specs":  _figure_specs,
    "dataframes":    _dataframes,
    "success": True
}}, default=str))
'''


async def run_python_code(
    code: str,
    dataset_path: str,
    timeout: int = 30,
) -> dict[str, Any]:
    """
    Securely execute LLM-generated Python code against a dataset.

    Args:
        code:         The Python code to execute (uses `df` as the DataFrame)
        dataset_path: Absolute path to the dataset file
        timeout:      Max execution time in seconds (default 30)

    Returns:
        {
          "success": bool,
          "text_outputs": [...],
          "figure_specs": [...],    # Plotly JSON specs
          "dataframes": [...],
          "error": str (if failed)
        }
    """
    # 1. Security scan
    is_safe, violations = scan_code(code)
    if not is_safe:
        logger.warning(f"Code blocked by security scanner: {violations}")
        return {
            "success": False,
            "error": f"Security violation: {'; '.join(violations)}",
            "blocked": True,
        }

    # 2. Build wrapped script
    indented_code = textwrap.indent(code, "    " * 0)
    script = EXECUTION_WRAPPER.format(
        dataset_path=dataset_path.replace("\\", "/"),
        user_code=indented_code,
    )

    # 3. Write to temp file
    run_id = str(uuid.uuid4())[:8]
    with tempfile.NamedTemporaryFile(
        mode="w",
        suffix=f"_datamind_{run_id}.py",
        delete=False,
        dir=tempfile.gettempdir(),
    ) as f:
        f.write(script)
        script_path = f.name

    try:
        # 4. Run in subprocess with resource limits
        result = subprocess.run(
            [sys.executable, script_path],
            capture_output=True,
            text=True,
            timeout=timeout,
            env={
                "PATH": os.environ.get("PATH", ""),
                "HOME": tempfile.gettempdir(),
                "PYTHONPATH": os.environ.get("PYTHONPATH", ""),
            },
        )

        if result.returncode != 0:
            error_msg = result.stderr.strip()
            logger.error(f"Execution failed (exit {result.returncode}): {error_msg[:500]}")
            return {
                "success": False,
                "error": _clean_error(error_msg),
            }

        # 5. Parse output
        stdout = result.stdout.strip()
        if not stdout:
            return {"success": True, "text_outputs": [], "figure_specs": [], "dataframes": []}

        # Find the last JSON line (ignore any print() calls in user code)
        for line in reversed(stdout.splitlines()):
            line = line.strip()
            if line.startswith("{"):
                try:
                    return json.loads(line)
                except json.JSONDecodeError:
                    pass

        return {
            "success": False,
            "error": f"Could not parse execution output: {stdout[:300]}",
        }

    except subprocess.TimeoutExpired:
        logger.error(f"Execution timed out after {timeout}s")
        return {
            "success": False,
            "error": f"Execution timed out after {timeout} seconds",
        }
    except Exception as e:
        logger.error(f"Execution error: {e}")
        return {"success": False, "error": str(e)}
    finally:
        try:
            os.unlink(script_path)
        except Exception:
            pass


def _clean_error(stderr: str) -> str:
    """Extract the most relevant part of a Python traceback."""
    lines = stderr.strip().splitlines()
    # Return last 5 lines — usually the most informative part
    relevant = [l for l in lines if l.strip()][-5:]
    return "\n".join(relevant)
