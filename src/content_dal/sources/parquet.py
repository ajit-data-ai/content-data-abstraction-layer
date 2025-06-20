"""
Local Parquet source adapter.

Reads data from a directory of Parquet files.  Primarily used in tests,
local development, and CI environments where BigQuery is not available.
The expected directory layout mirrors the output of the dbt project:

    base_path/
        content_catalog/    *.parquet
        content_events/     *.parquet
        cost_data/          *.parquet
        predictions/        *.parquet
"""

from __future__ import annotations

import os
from datetime import date
from typing import Optional

import pandas as pd

from content_dal.base import ContentDataSource, SourceConfig


class ParquetSource(ContentDataSource):
    """
    Read content analytics data from local Parquet files.

    Args:
        base_path: Root directory containing the four subdirectories.
        config: Optional shared SourceConfig.
    """

    def __init__(self, base_path: str, config: Optional[SourceConfig] = None) -> None:
        super().__init__(config)
        self._base = base_path

    def _read(self, subdir: str) -> pd.DataFrame:
        path = os.path.join(self._base, subdir)
        if not os.path.isdir(path):
            raise FileNotFoundError(f"Expected directory not found: {path}")

        parts = [
            pd.read_parquet(os.path.join(path, f))
            for f in sorted(os.listdir(path))
            if f.endswith(".parquet")
        ]
        if not parts:
            raise FileNotFoundError(f"No Parquet files found in {path}")

        df = pd.concat(parts, ignore_index=True)
        if self._config.max_rows:
            df = df.head(self._config.max_rows)
        return df

    def get_content_catalog(
        self,
        content_ids: Optional[list[str]] = None,
        content_types: Optional[list[str]] = None,
    ) -> pd.DataFrame:
        df = self._read("content_catalog")
        if content_ids:
            df = df[df["content_id"].isin(content_ids)]
        if content_types:
            df = df[df["content_type"].isin(content_types)]
        return df.reset_index(drop=True)

    def get_engagement_events(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        content_ids: Optional[list[str]] = None,
        platforms: Optional[list[str]] = None,
    ) -> pd.DataFrame:
        df = self._read("content_events")
        df["event_date"] = pd.to_datetime(df["event_date"]).dt.date

        if start_date:
            df = df[df["event_date"] >= start_date]
        if end_date:
            df = df[df["event_date"] <= end_date]
        if content_ids:
            df = df[df["content_id"].isin(content_ids)]
        if platforms:
            df = df[df["platform"].isin(platforms)]
        return df.reset_index(drop=True)

    def get_cost_data(
        self,
        content_ids: Optional[list[str]] = None,
        cost_categories: Optional[list[str]] = None,
    ) -> pd.DataFrame:
        df = self._read("cost_data")
        if content_ids:
            df = df[df["content_id"].isin(content_ids)]
        if cost_categories:
            df = df[df["cost_category"].isin(cost_categories)]
        return df.reset_index(drop=True)

    def get_predictions(self, score_date: Optional[date] = None) -> pd.DataFrame:
        df = self._read("predictions")
        if score_date:
            df["score_date"] = pd.to_datetime(df["score_date"]).dt.date
            df = df[df["score_date"] == score_date]
        return df.reset_index(drop=True)
