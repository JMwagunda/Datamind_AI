"""
Report Export Tool
──────────────────
Builds a polished HTML report from analysis results and optionally
converts it to PDF using WeasyPrint. 

The HTML report uses a dark-themed template matching the DataMind UI.
Charts are embedded inline as base64 PNGs or Plotly interactive HTML.
"""

from __future__ import annotations
import base64
import json
import logging
import os
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

from jinja2 import Environment, BaseLoader

logger = logging.getLogger(__name__)


# ── Jinja2 HTML report template ───────────────────────────────────

REPORT_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{{ title }}</title>
<style>
  :root {
    --bg-primary:   #0f1117;
    --bg-secondary: #1a1d2e;
    --bg-card:      #252836;
    --accent-blue:  #4F9CF9;
    --accent-green: #00D4AA;
    --accent-amber: #F4A340;
    --text-primary: #f1f5f9;
    --text-muted:   #94a3b8;
    --border:       #2d3748;
  }
  * { box-sizing: border-box; margin: 0; padding: 0; }
  body {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    background: var(--bg-primary);
    color: var(--text-primary);
    line-height: 1.6;
    padding: 0;
  }
  .header {
    background: linear-gradient(135deg, #1a1d2e 0%, #252836 100%);
    border-bottom: 2px solid var(--accent-blue);
    padding: 40px 60px;
  }
  .header h1 { font-size: 2rem; font-weight: 700; color: var(--accent-blue); }
  .header .meta { color: var(--text-muted); margin-top: 8px; font-size: 0.9rem; }
  .header .badge {
    display: inline-block;
    background: rgba(79,156,249,0.15);
    color: var(--accent-blue);
    border: 1px solid var(--accent-blue);
    border-radius: 20px;
    padding: 2px 12px;
    font-size: 0.75rem;
    font-weight: 600;
    margin-right: 8px;
  }
  .container { max-width: 1100px; margin: 0 auto; padding: 40px 60px; }
  .section { margin-bottom: 48px; }
  .section-title {
    font-size: 1.3rem;
    font-weight: 700;
    color: var(--text-primary);
    border-left: 4px solid var(--accent-blue);
    padding-left: 16px;
    margin-bottom: 20px;
  }
  .card {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 12px;
    padding: 24px;
    margin-bottom: 16px;
  }
  .executive-summary {
    background: linear-gradient(135deg, rgba(79,156,249,0.1), rgba(0,212,170,0.05));
    border: 1px solid rgba(79,156,249,0.3);
    border-radius: 12px;
    padding: 28px;
  }
  .executive-summary p { font-size: 1.05rem; color: #cbd5e1; line-height: 1.8; }
  .finding {
    display: flex;
    align-items: flex-start;
    gap: 16px;
    padding: 16px 0;
    border-bottom: 1px solid var(--border);
  }
  .finding:last-child { border-bottom: none; }
  .finding-num {
    background: var(--accent-blue);
    color: #0f1117;
    border-radius: 50%;
    width: 28px; height: 28px;
    display: flex; align-items: center; justify-content: center;
    font-weight: 700; font-size: 0.85rem;
    flex-shrink: 0;
  }
  .finding-text { font-size: 0.95rem; color: #cbd5e1; }
  .recommendation {
    display: flex;
    align-items: flex-start;
    gap: 16px;
    padding: 14px 0;
    border-bottom: 1px solid var(--border);
  }
  .recommendation:last-child { border-bottom: none; }
  .rec-icon { color: var(--accent-green); font-size: 1.2rem; flex-shrink: 0; }
  .rec-text { font-size: 0.95rem; color: #cbd5e1; }
  .chart-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(480px, 1fr)); gap: 20px; }
  .chart-card {
    background: var(--bg-card);
    border: 1px solid var(--border);
    border-radius: 12px;
    overflow: hidden;
  }
  .chart-title {
    padding: 14px 20px;
    font-weight: 600;
    font-size: 0.9rem;
    color: var(--text-muted);
    border-bottom: 1px solid var(--border);
  }
  .chart-body { padding: 8px; }
  .chart-body img { width: 100%; border-radius: 4px; }
  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.875rem;
  }
  th {
    background: #1a1d2e;
    color: var(--accent-blue);
    padding: 10px 14px;
    text-align: left;
    font-weight: 600;
    border-bottom: 2px solid var(--accent-blue);
  }
  td {
    padding: 9px 14px;
    border-bottom: 1px solid var(--border);
    color: #cbd5e1;
  }
  tr:nth-child(even) td { background: rgba(255,255,255,0.02); }
  .footer {
    text-align: center;
    padding: 32px;
    color: var(--text-muted);
    font-size: 0.8rem;
    border-top: 1px solid var(--border);
    margin-top: 40px;
  }
  @media print {
    body { background: white; color: black; }
    .card, .chart-card { border: 1px solid #ccc; background: white; }
  }
</style>
</head>
<body>

<div class="header">
  <h1>{{ title }}</h1>
  <div class="meta">
    <span class="badge">DataMind AI</span>
    <span class="badge">Local Analysis</span>
    Generated on {{ generated_at }}
  </div>
  <div style="margin-top:12px; color: #94a3b8; font-size:0.9rem;">
    <strong>Problem Statement:</strong> {{ problem_statement }}
  </div>
</div>

<div class="container">

  {% if executive_summary %}
  <div class="section">
    <div class="section-title">Executive Summary</div>
    <div class="executive-summary">
      <p>{{ executive_summary }}</p>
    </div>
  </div>
  {% endif %}

  {% if findings %}
  <div class="section">
    <div class="section-title">Key Findings</div>
    <div class="card">
      {% for finding in findings %}
      <div class="finding">
        <div class="finding-num">{{ loop.index }}</div>
        <div class="finding-text">{{ finding }}</div>
      </div>
      {% endfor %}
    </div>
  </div>
  {% endif %}

  {% if charts %}
  <div class="section">
    <div class="section-title">Visualizations</div>
    <div class="chart-grid">
      {% for chart in charts %}
      <div class="chart-card">
        <div class="chart-title">{{ chart.title }}</div>
        <div class="chart-body">
          {% if chart.png_b64 %}
          <img src="data:image/png;base64,{{ chart.png_b64 }}" alt="{{ chart.title }}">
          {% endif %}
        </div>
      </div>
      {% endfor %}
    </div>
  </div>
  {% endif %}

  {% if analysis_tables %}
  <div class="section">
    <div class="section-title">Analysis Details</div>
    {% for table in analysis_tables %}
    <div class="card" style="overflow-x:auto;">
      {% if table.label %}
      <div style="font-weight:600; margin-bottom:12px; color:#94a3b8;">{{ table.label }}</div>
      {% endif %}
      <table>
        <thead>
          <tr>{% for col in table.columns %}<th>{{ col }}</th>{% endfor %}</tr>
        </thead>
        <tbody>
          {% for row in table.rows %}
          <tr>{% for val in row %}<td>{{ val }}</td>{% endfor %}</tr>
          {% endfor %}
        </tbody>
      </table>
    </div>
    {% endfor %}
  </div>
  {% endif %}

  {% if recommendations %}
  <div class="section">
    <div class="section-title">Recommendations</div>
    <div class="card">
      {% for rec in recommendations %}
      <div class="recommendation">
        <div class="rec-icon">→</div>
        <div class="rec-text">{{ rec }}</div>
      </div>
      {% endfor %}
    </div>
  </div>
  {% endif %}

</div>

<div class="footer">
  Report generated by DataMind AI &bull; Fully local &bull; Zero cloud dependency
</div>
</body>
</html>"""


async def build_report(
    title: str,
    problem_statement: str,
    executive_summary: str,
    findings: list[str],
    recommendations: list[str],
    charts: list[dict],
    analysis_results: list[dict],
    output_dir: Optional[str] = None,
) -> dict[str, Any]:
    """
    Build an HTML report and optionally a PDF from analysis results.

    Args:
        title, problem_statement, executive_summary: Report metadata
        findings:         List of finding strings
        recommendations:  List of recommendation strings
        charts:           List of chart dicts from generate_chart()
        analysis_results: List of execution results from run_python_code()
        output_dir:       Directory to save report files

    Returns:
        {
          "report_id": str,
          "html_path": str,
          "pdf_path": str | None,
          "title": str
        }
    """
    report_id = str(uuid.uuid4())[:12]
    out_dir   = output_dir or tempfile.mkdtemp(prefix="datamind_report_")
    os.makedirs(out_dir, exist_ok=True)

    # Encode chart PNGs as base64 for inline embedding
    chart_data = []
    for chart in charts:
        entry = {"title": chart.get("title", ""), "png_b64": None}
        png_path = chart.get("png_path")
        if png_path and os.path.exists(png_path):
            with open(png_path, "rb") as f:
                entry["png_b64"] = base64.b64encode(f.read()).decode()
        chart_data.append(entry)

    # Build analysis tables from dataframe outputs
    analysis_tables = []
    for result in analysis_results:
        for df_output in result.get("dataframes", []):
            records = df_output.get("data", [])
            if records:
                columns = list(records[0].keys())
                rows    = [[str(r.get(c, "")) for c in columns] for r in records[:20]]
                analysis_tables.append({
                    "label": df_output.get("label", ""),
                    "columns": columns,
                    "rows": rows,
                })

    # Render HTML
    env = Environment(loader=BaseLoader())
    template = env.from_string(REPORT_TEMPLATE)
    html_content = template.render(
        title=title,
        problem_statement=problem_statement,
        executive_summary=executive_summary,
        findings=findings,
        recommendations=recommendations,
        charts=chart_data,
        analysis_tables=analysis_tables,
        generated_at=datetime.now(timezone.utc).strftime("%B %d, %Y at %H:%M UTC"),
    )

    html_path = os.path.join(out_dir, f"report_{report_id}.html")
    with open(html_path, "w", encoding="utf-8") as f:
        f.write(html_content)

    logger.info(f"HTML report saved: {html_path}")

    # PDF conversion via WeasyPrint
    pdf_path = None
    try:
        from weasyprint import HTML, CSS
        pdf_path = os.path.join(out_dir, f"report_{report_id}.pdf")
        HTML(filename=html_path).write_pdf(pdf_path)
        logger.info(f"PDF report saved: {pdf_path}")
    except ImportError:
        logger.warning("WeasyPrint not installed — PDF export skipped")
    except Exception as e:
        logger.warning(f"PDF export failed: {e}")

    return {
        "report_id": report_id,
        "html_path": html_path,
        "pdf_path":  pdf_path,
        "title":     title,
    }
