"""
Chart Generation Tool
─────────────────────
Generates Plotly charts from analysis results.
Charts are saved as:
  • Interactive HTML files (for embedded viewing)
  • Static PNG files (for PDF report embedding)

Supports: bar, line, scatter, histogram, box, heatmap, pie, area
"""

from __future__ import annotations
import json
import logging
import os
import tempfile
import uuid
from pathlib import Path
from typing import Any, Optional

logger = logging.getLogger(__name__)

# Dark theme palette matching DataMind UI
DARK_PALETTE = [
    "#4F9CF9", "#00D4AA", "#F4A340", "#E85D75",
    "#A78BFA", "#34D399", "#FB923C", "#60A5FA",
]

PLOTLY_DARK_TEMPLATE = {
    "layout": {
        "paper_bgcolor": "#1a1d2e",
        "plot_bgcolor":  "#1a1d2e",
        "font":          {"color": "#e2e8f0", "family": "Inter, sans-serif"},
        "gridcolor":     "#2d3748",
        "colorway":      DARK_PALETTE,
        "title":         {"font": {"size": 16, "color": "#f1f5f9"}},
        "xaxis":         {"gridcolor": "#2d3748", "linecolor": "#4a5568"},
        "yaxis":         {"gridcolor": "#2d3748", "linecolor": "#4a5568"},
        "legend":        {"bgcolor": "#252836", "bordercolor": "#4a5568"},
    }
}


async def generate_chart(
    chart_type: str,
    data: dict,
    title: str,
    x_col: Optional[str] = None,
    y_col: Optional[str] = None,
    color_col: Optional[str] = None,
    output_dir: Optional[str] = None,
) -> dict[str, Any]:
    """
    Generate a Plotly chart and save it as HTML + PNG.

    Args:
        chart_type:  "bar" | "line" | "scatter" | "histogram" | "box" | "heatmap" | "pie" | "area"
        data:        Dict with "records" key (list of row dicts) or direct values
        title:       Chart title
        x_col:       Column name for X axis
        y_col:       Column name for Y axis (or values for pie)
        color_col:   Optional column for color grouping
        output_dir:  Directory to save files (uses tempdir if not set)

    Returns:
        {
          "chart_id": str,
          "html_path": str,
          "png_path": str,
          "plotly_json": dict,   # Full Plotly figure spec for embedding
          "title": str
        }
    """
    try:
        import plotly.express as px
        import plotly.graph_objects as go
        import pandas as pd
    except ImportError as e:
        return {"error": f"Plotly not available: {e}"}

    chart_id = str(uuid.uuid4())[:8]
    out_dir = output_dir or tempfile.gettempdir()
    os.makedirs(out_dir, exist_ok=True)

    # Build DataFrame from data
    try:
        if "records" in data:
            df = pd.DataFrame(data["records"])
        elif isinstance(data, dict) and all(isinstance(v, list) for v in data.values()):
            df = pd.DataFrame(data)
        else:
            return {"error": "Data must have 'records' key or be a dict of lists"}
    except Exception as e:
        return {"error": f"Could not build DataFrame from data: {e}"}

    # Generate the figure
    try:
        fig = _build_figure(chart_type, df, title, x_col, y_col, color_col)
    except Exception as e:
        logger.error(f"Chart generation failed: {e}")
        return {"error": f"Chart generation failed: {str(e)}"}

    # Apply dark theme
    fig.update_layout(**PLOTLY_DARK_TEMPLATE["layout"])
    fig.update_layout(
        title=title,
        margin={"t": 60, "l": 60, "r": 30, "b": 60},
        height=400,
    )

    # Save HTML
    html_path = os.path.join(out_dir, f"chart_{chart_id}.html")
    fig.write_html(
        html_path,
        include_plotlyjs="cdn",
        full_html=False,
        config={"displayModeBar": True, "scrollZoom": True},
    )

    # Save PNG (requires kaleido)
    png_path = os.path.join(out_dir, f"chart_{chart_id}.png")
    try:
        fig.write_image(png_path, width=900, height=450, scale=2)
    except Exception as e:
        logger.warning(f"PNG export failed (kaleido may not be installed): {e}")
        png_path = None

    # Serialize figure spec
    plotly_json = json.loads(fig.to_json())

    logger.info(f"Chart generated: {chart_id} ({chart_type}) → {html_path}")

    return {
        "chart_id": chart_id,
        "html_path": html_path,
        "png_path": png_path,
        "plotly_json": plotly_json,
        "title": title,
        "chart_type": chart_type,
    }


def _build_figure(
    chart_type: str,
    df,
    title: str,
    x_col: Optional[str],
    y_col: Optional[str],
    color_col: Optional[str],
):
    """Build a Plotly figure based on chart type."""
    import plotly.express as px

    common = {"title": title, "color_discrete_sequence": DARK_PALETTE}
    if color_col and color_col in df.columns:
        common["color"] = color_col

    if chart_type == "bar":
        return px.bar(df, x=x_col, y=y_col, **common)

    elif chart_type == "line":
        return px.line(df, x=x_col, y=y_col, markers=True, **common)

    elif chart_type == "area":
        return px.area(df, x=x_col, y=y_col, **common)

    elif chart_type == "scatter":
        return px.scatter(df, x=x_col, y=y_col, **common)

    elif chart_type == "histogram":
        col = x_col or (df.select_dtypes("number").columns[0] if len(df.select_dtypes("number").columns) else df.columns[0])
        return px.histogram(df, x=col, nbins=30, **common)

    elif chart_type == "box":
        return px.box(df, x=x_col, y=y_col, **common)

    elif chart_type == "pie":
        names_col = x_col or df.columns[0]
        vals_col  = y_col or (df.select_dtypes("number").columns[0] if len(df.select_dtypes("number").columns) else df.columns[-1])
        return px.pie(df, names=names_col, values=vals_col, title=title,
                      color_discrete_sequence=DARK_PALETTE)

    elif chart_type == "heatmap":
        import plotly.graph_objects as go
        # Expect a correlation-style square matrix
        num_df = df.select_dtypes("number")
        corr = num_df.corr() if len(num_df.columns) > 1 else num_df
        fig = go.Figure(data=go.Heatmap(
            z=corr.values.tolist(),
            x=list(corr.columns),
            y=list(corr.index),
            colorscale="RdBu",
            zmid=0,
            text=[[f"{v:.2f}" for v in row] for row in corr.values],
            texttemplate="%{text}",
        ))
        fig.update_layout(title=title)
        return fig

    else:
        # Default: bar chart
        if x_col and y_col:
            return px.bar(df, x=x_col, y=y_col, **common)
        return px.bar(df, **common)
