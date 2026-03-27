"""
Tests for the chart generation tool.
"""
import pytest
import os
import tempfile


@pytest.mark.asyncio
async def test_bar_chart_generation():
    from orchestration.tools.visualizer import generate_chart
    data = {
        "records": [
            {"region": "East",    "revenue": 50000},
            {"region": "West",    "revenue": 42000},
            {"region": "North",   "revenue": 38000},
            {"region": "South",   "revenue": 45000},
            {"region": "Central", "revenue": 31000},
        ]
    }
    out_dir = tempfile.mkdtemp()
    result = await generate_chart(
        chart_type="bar",
        data=data,
        title="Revenue by Region",
        x_col="region",
        y_col="revenue",
        output_dir=out_dir,
    )
    assert "error" not in result
    assert os.path.exists(result["html_path"])
    assert result["chart_id"]
    assert result["plotly_json"]


@pytest.mark.asyncio
async def test_line_chart_generation():
    from orchestration.tools.visualizer import generate_chart
    data = {"records": [{"month": f"2024-{i:02d}", "sales": i * 1000 + 5000} for i in range(1, 13)]}
    out_dir = tempfile.mkdtemp()
    result = await generate_chart("line", data, "Monthly Sales Trend", x_col="month", y_col="sales", output_dir=out_dir)
    assert "error" not in result
    assert os.path.exists(result["html_path"])


@pytest.mark.asyncio
async def test_histogram_generation():
    from orchestration.tools.visualizer import generate_chart
    import pandas as pd
    import numpy as np
    values = np.random.normal(100, 20, 200).tolist()
    data = {"records": [{"value": v} for v in values]}
    out_dir = tempfile.mkdtemp()
    result = await generate_chart("histogram", data, "Distribution", x_col="value", output_dir=out_dir)
    assert "error" not in result


@pytest.mark.asyncio
async def test_pie_chart_generation():
    from orchestration.tools.visualizer import generate_chart
    data = {"records": [{"segment": "Premium", "count": 45}, {"segment": "Standard", "count": 35}, {"segment": "Basic", "count": 20}]}
    out_dir = tempfile.mkdtemp()
    result = await generate_chart("pie", data, "Customer Segments", x_col="segment", y_col="count", output_dir=out_dir)
    assert "error" not in result


@pytest.mark.asyncio
async def test_invalid_data_returns_error():
    from orchestration.tools.visualizer import generate_chart
    result = await generate_chart("bar", {"bad_key": "no_records"}, "Test")
    assert "error" in result
