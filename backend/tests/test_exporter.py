"""
Tests for the HTML/PDF report exporter.
"""
import pytest
import os
import tempfile


@pytest.mark.asyncio
async def test_build_html_report():
    from orchestration.tools.exporter import build_report

    out_dir = tempfile.mkdtemp()
    result = await build_report(
        title="Q4 Sales Analysis",
        problem_statement="Identify top-performing regions in Q4 2024",
        executive_summary="Revenue grew 15% YoY driven by the East region. Three regions underperformed targets by more than 20%.",
        findings=[
            "East region generated $1.2M, representing 34% of total revenue",
            "Product Widget A had the highest margin at 42%",
            "South region declined 23% vs Q3",
        ],
        recommendations=[
            "Allocate additional marketing budget to East region to sustain momentum",
            "Investigate South region underperformance — review staffing and pricing",
            "Expand Widget A production capacity given strong margin performance",
        ],
        charts=[],
        analysis_results=[],
        output_dir=out_dir,
    )

    assert "error" not in result
    assert result["html_path"]
    assert os.path.exists(result["html_path"])

    # Check HTML content
    with open(result["html_path"]) as f:
        content = f.read()
    assert "Q4 Sales Analysis" in content
    assert "East region" in content
    assert "DataMind AI" in content


@pytest.mark.asyncio
async def test_report_embeds_charts():
    from orchestration.tools.visualizer import generate_chart
    from orchestration.tools.exporter import build_report

    out_dir = tempfile.mkdtemp()

    # Generate a real chart first
    chart = await generate_chart(
        chart_type="bar",
        data={"records": [{"region": "East", "revenue": 50000}, {"region": "West", "revenue": 42000}]},
        title="Regional Revenue",
        x_col="region", y_col="revenue",
        output_dir=out_dir,
    )

    result = await build_report(
        title="Test Report",
        problem_statement="Test",
        executive_summary="Test summary.",
        findings=["Finding 1"],
        recommendations=["Recommendation 1"],
        charts=[chart],
        analysis_results=[],
        output_dir=out_dir,
    )

    assert os.path.exists(result["html_path"])


@pytest.mark.asyncio
async def test_report_includes_dataframe_table():
    from orchestration.tools.exporter import build_report

    out_dir = tempfile.mkdtemp()
    analysis_results = [{
        "dataframes": [{
            "label": "Top Regions",
            "data": [
                {"region": "East",  "revenue": 50000},
                {"region": "West",  "revenue": 42000},
                {"region": "North", "revenue": 38000},
            ]
        }]
    }]

    result = await build_report(
        title="Report with Table",
        problem_statement="Analyze regions",
        executive_summary="Summary.",
        findings=["East is top region"],
        recommendations=["Focus on East"],
        charts=[],
        analysis_results=analysis_results,
        output_dir=out_dir,
    )

    with open(result["html_path"]) as f:
        content = f.read()
    assert "East" in content
    assert "<table" in content
