"""Tests for ROIMetrics."""

import pandas as pd
import pytest

from content_dal.metrics.roi import ROIMetrics


def test_cost_per_view_by_genre_columns(parquet_source):
    roi = ROIMetrics(parquet_source)
    df = roi.cost_per_view_by_genre(lookback_days=365, min_titles=1)
    assert "genre" in df.columns
    assert "avg_cost_per_view_usd" in df.columns
    assert "total_investment_usd" in df.columns


def test_cost_per_view_sorted_ascending(parquet_source):
    roi = ROIMetrics(parquet_source)
    df = roi.cost_per_view_by_genre(lookback_days=365, min_titles=1)
    costs = df["avg_cost_per_view_usd"].dropna().tolist()
    assert costs == sorted(costs)


def test_payback_efficiency_rank_starts_at_1(parquet_source):
    roi = ROIMetrics(parquet_source)
    df = roi.payback_efficiency(top_n=10, lookback_days=365)
    if not df.empty:
        assert df.iloc[0]["efficiency_rank"] == 1


def test_payback_efficiency_top_n_respected(parquet_source):
    roi = ROIMetrics(parquet_source)
    df = roi.payback_efficiency(top_n=2, lookback_days=365)
    assert len(df) <= 2


def test_budget_vs_performance_summary_tiers(parquet_source):
    roi = ROIMetrics(parquet_source)
    df = roi.budget_vs_performance_summary()
    assert "investment_tier" in df.columns
    assert "avg_cost_per_view_usd" in df.columns
    # three titles → three tiers (one each)
    assert len(df) <= 3
