"""
Abstract base class for all content data sources.

Every backend (BigQuery, GCS, Parquet) subclasses ContentDataSource and
implements the four abstract methods.  Callers — metric classes, notebooks,
pipeline jobs — only ever depend on this interface, so swapping backends
for tests or environment changes requires no changes upstream.
"""

from __future__ import annotations

import abc
from dataclasses import dataclass, field
from datetime import date
from typing import Optional

import pandas as pd


@dataclass
class SourceConfig:
    """Common configuration shared by all source implementations."""

    timeout_seconds: int = 120
    max_rows: Optional[int] = None
    cache_ttl_seconds: int = 0  # 0 = no caching
    labels: dict[str, str] = field(default_factory=dict)


class ContentDataSource(abc.ABC):
    """
    Abstract interface over a content analytics data store.

    Subclasses must implement:
        - get_content_catalog()
        - get_engagement_events()
        - get_cost_data()
        - get_predictions()
    """

    def __init__(self, config: Optional[SourceConfig] = None) -> None:
        self._config = config or SourceConfig()

    @property
    def config(self) -> SourceConfig:
        return self._config

    @abc.abstractmethod
    def get_content_catalog(
        self,
        content_ids: Optional[list[str]] = None,
        content_types: Optional[list[str]] = None,
    ) -> pd.DataFrame:
        """
        Return content metadata.

        Columns guaranteed: content_id, title, content_type, genre,
        language, region, release_date, runtime_minutes,
        production_budget_usd, marketing_budget_usd.
        """

    @abc.abstractmethod
    def get_engagement_events(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        content_ids: Optional[list[str]] = None,
        platforms: Optional[list[str]] = None,
    ) -> pd.DataFrame:
        """
        Return daily engagement events.

        Columns guaranteed: content_id, event_date, platform, country,
        total_views, completed_views, total_watch_minutes, avg_rating,
        rating_count, shares, downloads.
        """

    @abc.abstractmethod
    def get_cost_data(
        self,
        content_ids: Optional[list[str]] = None,
        cost_categories: Optional[list[str]] = None,
    ) -> pd.DataFrame:
        """
        Return itemised cost rows.

        Columns guaranteed: content_id, cost_category, amount_usd,
        fiscal_quarter.
        """

    @abc.abstractmethod
    def get_predictions(
        self,
        score_date: Optional[date] = None,
    ) -> pd.DataFrame:
        """
        Return latest model predictions.

        Columns guaranteed: content_id, predicted_label, confidence,
        prob_high, prob_medium, prob_low, score_date.
        """

    # ------------------------------------------------------------------
    # Convenience helpers (not abstract — work on top of the abstract API)
    # ------------------------------------------------------------------

    def get_content_with_engagement(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
    ) -> pd.DataFrame:
        """Join catalog and engagement, returning a title-grain summary."""
        catalog = self.get_content_catalog()
        events = self.get_engagement_events(start_date=start_date, end_date=end_date)

        agg = (
            events.groupby("content_id")
            .agg(
                total_views=("total_views", "sum"),
                completed_views=("completed_views", "sum"),
                total_watch_minutes=("total_watch_minutes", "sum"),
                total_shares=("shares", "sum"),
                country_count=("country", "nunique"),
                platform_count=("platform", "nunique"),
            )
            .reset_index()
        )

        agg["completion_rate_pct"] = (
            agg["completed_views"] / agg["total_views"].replace(0, float("nan")) * 100
        ).round(2)

        return catalog.merge(agg, on="content_id", how="left")
