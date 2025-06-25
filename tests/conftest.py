"""Shared fixtures for the test suite."""

import os
import tempfile
from datetime import date

import pandas as pd
import pytest

from content_dal.sources.parquet import ParquetSource


@pytest.fixture()
def sample_catalog() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "content_id": ["C001", "C002", "C003"],
            "title": ["Dark Horizons", "The Last Signal", "Monsoon Tales"],
            "content_type": ["series", "movie", "series"],
            "genre": ["thriller", "sci-fi", "drama"],
            "language": ["english", "english", "hindi"],
            "region": ["US", "US", "IN"],
            "release_date": ["2024-01-15", "2024-03-01", "2024-06-10"],
            "runtime_minutes": [45, 112, 40],
            "season_count": [2, 0, 1],
            "episode_count": [16, 0, 10],
            "production_budget_usd": [8_000_000, 5_000_000, 3_000_000],
            "marketing_budget_usd": [2_000_000, 1_500_000, 800_000],
        }
    )


@pytest.fixture()
def sample_events() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "content_id": ["C001", "C001", "C002", "C003"],
            "event_date": [
                date(2024, 2, 1),
                date(2024, 2, 2),
                date(2024, 3, 15),
                date(2024, 7, 1),
            ],
            "platform": ["web", "mobile", "web", "tv"],
            "country": ["US", "US", "US", "IN"],
            "total_views": [50_000, 42_000, 120_000, 30_000],
            "completed_views": [35_000, 29_000, 96_000, 18_000],
            "total_watch_minutes": [2_250_000, 1_890_000, 13_440_000, 1_200_000],
            "avg_rating": [8.2, 8.1, 7.6, 8.9],
            "rating_count": [3000, 2800, 8000, 1500],
            "shares": [1200, 980, 4500, 600],
            "downloads": [500, 430, 0, 200],
        }
    )


@pytest.fixture()
def sample_costs() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "content_id": ["C001", "C001", "C002", "C003"],
            "cost_category": ["production", "marketing", "production", "marketing"],
            "amount_usd": [8_000_000, 2_000_000, 5_000_000, 800_000],
            "fiscal_quarter": ["Q1-2024", "Q1-2024", "Q1-2024", "Q2-2024"],
        }
    )


@pytest.fixture()
def sample_predictions() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "content_id": ["C001", "C002", "C003"],
            "predicted_label": ["high", "high", "medium"],
            "confidence": [0.82, 0.77, 0.65],
            "prob_high": [0.82, 0.77, 0.21],
            "prob_medium": [0.12, 0.15, 0.65],
            "prob_low": [0.06, 0.08, 0.14],
            "score_date": [date(2024, 7, 1)] * 3,
        }
    )


@pytest.fixture()
def parquet_source(
    sample_catalog, sample_events, sample_costs, sample_predictions, tmp_path
) -> ParquetSource:
    """Write fixtures to Parquet files and return a configured ParquetSource."""
    for subdir, df in [
        ("content_catalog", sample_catalog),
        ("content_events", sample_events),
        ("cost_data", sample_costs),
        ("predictions", sample_predictions),
    ]:
        out = tmp_path / subdir
        out.mkdir()
        df.to_parquet(out / "data.parquet", index=False)

    return ParquetSource(base_path=str(tmp_path))
