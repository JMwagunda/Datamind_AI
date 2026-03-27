"""
Dataset Profiling Tool
─────────────────────
Reads a dataset file (CSV, Excel, JSON, Parquet) into a Pandas DataFrame
and computes a rich statistical profile. This is the first tool called
in any analysis workflow — it gives the AI a full picture of the data
before writing any analysis code.
"""

from __future__ import annotations
import json
import logging
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)


async def profile_dataset(dataset_path: str) -> dict[str, Any]:
    """
    Load a dataset and return a comprehensive statistical profile.

    Returns:
        {
          "row_count": int,
          "column_count": int,
          "columns": {
            "col_name": {
              "dtype": "numeric|categorical|datetime|boolean|text",
              "null_count": int,
              "null_pct": float,
              "unique_count": int,
              # numeric only:
              "min", "max", "mean", "median", "std", "q25", "q75"
              # categorical only:
              "top_values": [{"value": str, "count": int}, ...]
            }
          },
          "correlations": {col: {col: float}},  # numeric cols only
          "suggested_analyses": [str, ...]
        }
    """
    logger.info(f"Profiling dataset: {dataset_path}")

    # Load based on extension
    path = Path(dataset_path)
    ext = path.suffix.lower()

    try:
        if ext == ".csv":
            df = pd.read_csv(dataset_path, low_memory=False)
        elif ext in (".xlsx", ".xls"):
            df = pd.read_excel(dataset_path)
        elif ext == ".json":
            df = pd.read_json(dataset_path)
        elif ext == ".parquet":
            df = pd.read_parquet(dataset_path)
        else:
            # Try CSV as fallback
            df = pd.read_csv(dataset_path, low_memory=False)
    except Exception as e:
        logger.error(f"Failed to load dataset: {e}")
        return {"error": f"Could not load dataset: {str(e)}"}

    logger.info(f"Loaded {len(df)} rows × {len(df.columns)} columns")

    profile: dict[str, Any] = {
        "row_count": len(df),
        "column_count": len(df.columns),
        "memory_mb": round(df.memory_usage(deep=True).sum() / 1024**2, 2),
        "columns": {},
        "correlations": {},
        "duplicate_row_count": int(df.duplicated().sum()),
        "suggested_analyses": [],
    }

    numeric_cols = []
    datetime_cols = []
    categorical_cols = []

    for col in df.columns:
        series = df[col]
        null_count = int(series.isnull().sum())
        null_pct = round(null_count / len(df) * 100, 1) if len(df) > 0 else 0
        unique_count = int(series.nunique())

        col_profile: dict[str, Any] = {
            "null_count": null_count,
            "null_pct": null_pct,
            "unique_count": unique_count,
        }

        # Detect and profile by type
        if pd.api.types.is_numeric_dtype(series):
            col_profile["dtype"] = "numeric"
            numeric_cols.append(col)
            non_null = series.dropna()
            if len(non_null) > 0:
                col_profile.update({
                    "min":    _safe_float(non_null.min()),
                    "max":    _safe_float(non_null.max()),
                    "mean":   _safe_float(non_null.mean()),
                    "median": _safe_float(non_null.median()),
                    "std":    _safe_float(non_null.std()),
                    "q25":    _safe_float(non_null.quantile(0.25)),
                    "q75":    _safe_float(non_null.quantile(0.75)),
                })

        elif pd.api.types.is_datetime64_any_dtype(series):
            col_profile["dtype"] = "datetime"
            datetime_cols.append(col)
            non_null = series.dropna()
            if len(non_null) > 0:
                col_profile.update({
                    "min": str(non_null.min()),
                    "max": str(non_null.max()),
                    "range_days": (non_null.max() - non_null.min()).days,
                })

        elif pd.api.types.is_bool_dtype(series):
            col_profile["dtype"] = "boolean"
            vc = series.value_counts()
            col_profile["true_count"]  = int(vc.get(True, 0))
            col_profile["false_count"] = int(vc.get(False, 0))

        else:
            # Try to parse as datetime
            try:
                parsed = pd.to_datetime(series, infer_datetime_format=True, errors="coerce")
                if parsed.notna().sum() / len(series) > 0.8:
                    col_profile["dtype"] = "datetime"
                    datetime_cols.append(col)
                    non_null = parsed.dropna()
                    if len(non_null) > 0:
                        col_profile.update({
                            "min": str(non_null.min()),
                            "max": str(non_null.max()),
                        })
                else:
                    raise ValueError("Not datetime")
            except Exception:
                # Categorical or free text
                cardinality_ratio = unique_count / len(df) if len(df) > 0 else 0
                if cardinality_ratio > 0.8 and unique_count > 100:
                    col_profile["dtype"] = "text"
                else:
                    col_profile["dtype"] = "categorical"
                    categorical_cols.append(col)
                    top = series.value_counts().head(10)
                    col_profile["top_values"] = [
                        {"value": str(k), "count": int(v)}
                        for k, v in top.items()
                    ]

        profile["columns"][col] = col_profile

    # Correlation matrix for numeric columns
    if len(numeric_cols) >= 2:
        corr_df = df[numeric_cols].corr()
        # Only store strong correlations (|r| > 0.3) to keep payload small
        corr_dict: dict = {}
        for c1 in numeric_cols:
            corr_dict[c1] = {}
            for c2 in numeric_cols:
                val = corr_df.loc[c1, c2]
                if not np.isnan(val) and abs(val) > 0.3 and c1 != c2:
                    corr_dict[c1][c2] = round(float(val), 3)
        profile["correlations"] = corr_dict

    # Suggest analyses based on what we found
    suggestions = _suggest_analyses(
        numeric_cols, categorical_cols, datetime_cols, len(df)
    )
    profile["suggested_analyses"] = suggestions

    logger.info(f"Profile complete: {len(numeric_cols)} numeric, "
                f"{len(categorical_cols)} categorical, {len(datetime_cols)} datetime cols")
    return profile


def _safe_float(val) -> float:
    """Convert numpy numeric to Python float, handling NaN/Inf."""
    try:
        f = float(val)
        return round(f, 4) if not (np.isnan(f) or np.isinf(f)) else 0.0
    except Exception:
        return 0.0


def _suggest_analyses(
    numeric_cols: list,
    categorical_cols: list,
    datetime_cols: list,
    row_count: int,
) -> list[str]:
    suggestions = []

    if len(numeric_cols) >= 2:
        suggestions.append("Correlation analysis between numeric variables")
        suggestions.append("Distribution analysis (histograms, box plots) for numeric columns")

    if len(categorical_cols) >= 1 and len(numeric_cols) >= 1:
        suggestions.append("Group-by aggregation: compare numeric metrics across categories")
        suggestions.append("Bar chart comparisons by category")

    if len(datetime_cols) >= 1 and len(numeric_cols) >= 1:
        suggestions.append("Time-series trend analysis")
        suggestions.append("Seasonality and period-over-period comparisons")

    if len(categorical_cols) >= 2:
        suggestions.append("Cross-tabulation / pivot table analysis")

    if row_count > 1000 and len(numeric_cols) >= 3:
        suggestions.append("Clustering analysis to identify natural groupings")
        suggestions.append("Outlier detection")

    if len(numeric_cols) >= 1:
        suggestions.append("Summary statistics and descriptive analysis")
        suggestions.append("Top/bottom N analysis")

    return suggestions[:6]  # Return top 6 suggestions
