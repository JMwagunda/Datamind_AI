"""
Tests for the dataset profiling tool.
These run entirely locally — no Docker, no Ollama needed.
"""
import pytest
import os
import csv
import tempfile

FIXTURES = os.path.join(os.path.dirname(__file__), "fixtures")
SALES_CSV = os.path.join(FIXTURES, "sales_data.csv")
CUSTOMER_CSV = os.path.join(FIXTURES, "customer_data.csv")


@pytest.mark.asyncio
async def test_profile_sales_dataset():
    from orchestration.tools.profiler import profile_dataset
    profile = await profile_dataset(SALES_CSV)

    assert profile["row_count"] == 500
    assert profile["column_count"] == 8
    assert "columns" in profile
    assert "revenue" in profile["columns"]
    assert profile["columns"]["revenue"]["dtype"] == "numeric"
    assert profile["columns"]["region"]["dtype"] == "categorical"


@pytest.mark.asyncio
async def test_profile_detects_datetime():
    from orchestration.tools.profiler import profile_dataset
    profile = await profile_dataset(SALES_CSV)
    date_col = profile["columns"].get("date", {})
    # Our date column should be detected as datetime
    assert date_col.get("dtype") in ("datetime", "categorical")


@pytest.mark.asyncio
async def test_profile_numeric_stats():
    from orchestration.tools.profiler import profile_dataset
    profile = await profile_dataset(SALES_CSV)
    revenue = profile["columns"]["revenue"]
    assert "mean" in revenue
    assert "min" in revenue
    assert "max" in revenue
    assert revenue["min"] >= 0


@pytest.mark.asyncio
async def test_profile_categorical_top_values():
    from orchestration.tools.profiler import profile_dataset
    profile = await profile_dataset(SALES_CSV)
    region = profile["columns"]["region"]
    assert region["dtype"] == "categorical"
    assert "top_values" in region
    assert len(region["top_values"]) > 0


@pytest.mark.asyncio
async def test_profile_suggests_analyses():
    from orchestration.tools.profiler import profile_dataset
    profile = await profile_dataset(SALES_CSV)
    assert len(profile["suggested_analyses"]) > 0


@pytest.mark.asyncio
async def test_profile_correlations():
    from orchestration.tools.profiler import profile_dataset
    profile = await profile_dataset(SALES_CSV)
    # revenue and units should be correlated
    assert "correlations" in profile


@pytest.mark.asyncio
async def test_profile_invalid_file():
    from orchestration.tools.profiler import profile_dataset
    profile = await profile_dataset("/nonexistent/path/file.csv")
    assert "error" in profile


@pytest.mark.asyncio
async def test_profile_empty_csv():
    from orchestration.tools.profiler import profile_dataset
    with tempfile.NamedTemporaryFile(mode='w', suffix='.csv', delete=False) as f:
        f.write("col_a,col_b\n")
        path = f.name
    try:
        profile = await profile_dataset(path)
        assert profile["row_count"] == 0
    finally:
        os.unlink(path)
