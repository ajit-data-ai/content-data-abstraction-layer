"""Tests for ParquetSource."""

from datetime import date

import pytest

from content_dal.sources.parquet import ParquetSource


def test_get_content_catalog_returns_all_rows(parquet_source):
    df = parquet_source.get_content_catalog()
    assert len(df) == 3
    assert set(df.columns) >= {"content_id", "title", "genre", "region"}


def test_get_content_catalog_filter_by_ids(parquet_source):
    df = parquet_source.get_content_catalog(content_ids=["C001"])
    assert len(df) == 1
    assert df.iloc[0]["content_id"] == "C001"


def test_get_content_catalog_filter_by_type(parquet_source):
    df = parquet_source.get_content_catalog(content_types=["movie"])
    assert len(df) == 1
    assert df.iloc[0]["content_type"] == "movie"


def test_get_engagement_events_date_filter(parquet_source):
    df = parquet_source.get_engagement_events(
        start_date=date(2024, 3, 1), end_date=date(2024, 3, 31)
    )
    assert len(df) == 1
    assert df.iloc[0]["content_id"] == "C002"


def test_get_engagement_events_platform_filter(parquet_source):
    df = parquet_source.get_engagement_events(platforms=["tv"])
    assert len(df) == 1
    assert df.iloc[0]["platform"] == "tv"


def test_get_cost_data_category_filter(parquet_source):
    df = parquet_source.get_cost_data(cost_categories=["production"])
    assert (df["cost_category"] == "production").all()
    assert len(df) == 3


def test_get_predictions_date_filter(parquet_source):
    df = parquet_source.get_predictions(score_date=date(2024, 7, 1))
    assert len(df) == 3


def test_parquet_source_missing_dir(tmp_path):
    source = ParquetSource(base_path=str(tmp_path))
    with pytest.raises(FileNotFoundError):
        source.get_content_catalog()


def test_get_content_with_engagement(parquet_source):
    df = parquet_source.get_content_with_engagement()
    assert "completion_rate_pct" in df.columns
    assert len(df) == 3
    # C001 has two event rows — views should be summed
    c001 = df[df["content_id"] == "C001"].iloc[0]
    assert c001["total_views"] == 92_000
