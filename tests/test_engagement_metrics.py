"""Tests for EngagementMetrics."""

from datetime import date

import pandas as pd

from content_dal.metrics.engagement import EngagementMetrics


def test_completion_rate_by_genre_columns(parquet_source):
    eng = EngagementMetrics(parquet_source)
    df = eng.completion_rate_by_genre(lookback_days=365)
    assert "genre" in df.columns
    assert "avg_completion_rate_pct" in df.columns
    assert "title_count" in df.columns


def test_completion_rate_sorted_descending(parquet_source):
    eng = EngagementMetrics(parquet_source)
    df = eng.completion_rate_by_genre(lookback_days=365, min_views=0)
    rates = df["avg_completion_rate_pct"].tolist()
    assert rates == sorted(rates, reverse=True)


def test_top_titles_returns_n_rows(parquet_source):
    eng = EngagementMetrics(parquet_source)
    df = eng.top_titles(n=2, metric="total_views", lookback_days=365)
    assert len(df) <= 2


def test_top_titles_includes_required_columns(parquet_source):
    eng = EngagementMetrics(parquet_source)
    df = eng.top_titles(n=10, lookback_days=365)
    for col in ("content_id", "title", "total_views", "completion_rate_pct"):
        assert col in df.columns


def test_platform_breakdown_sums_to_100(parquet_source):
    eng = EngagementMetrics(parquet_source)
    df = eng.platform_breakdown(lookback_days=365)
    total_share = df["view_share_pct"].sum()
    assert abs(total_share - 100.0) < 0.1


def test_engagement_trend_returns_daily_rows(parquet_source):
    eng = EngagementMetrics(parquet_source)
    df = eng.engagement_trend("C001", lookback_days=365)
    assert len(df) == 2  # two event rows for C001
    assert "rolling_7d_views" in df.columns
