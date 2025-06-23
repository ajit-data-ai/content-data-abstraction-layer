"""
Engagement metrics layer.

Provides named, documented metric methods so downstream consumers (notebooks,
dashboards, data science pipelines) can request pre-defined views without
writing SQL or pandas logic themselves.

Usage:
    from content_dal.sources import BigQuerySource
    from content_dal.metrics import EngagementMetrics

    source = BigQuerySource(project="my-project")
    eng = EngagementMetrics(source)

    df = eng.completion_rate_by_genre(lookback_days=90)
    df = eng.top_titles(n=20, metric="total_views")
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Literal, Optional

import numpy as np
import pandas as pd

from content_dal.base import ContentDataSource


class EngagementMetrics:
    """Named engagement metric methods over any ContentDataSource backend."""

    def __init__(self, source: ContentDataSource) -> None:
        self._source = source

    def completion_rate_by_genre(
        self,
        lookback_days: int = 90,
        end_date: Optional[date] = None,
        min_views: int = 1000,
    ) -> pd.DataFrame:
        """
        Average completion rate grouped by genre, filtered to titles with
        sufficient view volume to be statistically meaningful.

        Returns:
            DataFrame with columns: genre, avg_completion_rate_pct,
            total_views, title_count.
        """
        end = end_date or date.today()
        start = end - timedelta(days=lookback_days)

        catalog = self._source.get_content_catalog()
        events = self._source.get_engagement_events(start_date=start, end_date=end)

        event_agg = (
            events.groupby("content_id")
            .agg(
                total_views=("total_views", "sum"),
                completed_views=("completed_views", "sum"),
            )
            .reset_index()
        )

        merged = catalog[["content_id", "genre"]].merge(event_agg, on="content_id", how="inner")
        merged = merged[merged["total_views"] >= min_views]
        merged["completion_rate_pct"] = (
            merged["completed_views"] / merged["total_views"] * 100
        ).round(2)

        return (
            merged.groupby("genre")
            .agg(
                avg_completion_rate_pct=("completion_rate_pct", "mean"),
                total_views=("total_views", "sum"),
                title_count=("content_id", "nunique"),
            )
            .round(2)
            .reset_index()
            .sort_values("avg_completion_rate_pct", ascending=False)
        )

    def top_titles(
        self,
        n: int = 20,
        metric: Literal["total_views", "completion_rate_pct", "total_shares"] = "total_views",
        lookback_days: int = 30,
        end_date: Optional[date] = None,
    ) -> pd.DataFrame:
        """
        Top N titles ranked by the chosen metric over the lookback window.

        Returns:
            DataFrame with columns: content_id, title, genre, region,
            total_views, completion_rate_pct, total_shares, <metric rank>.
        """
        end = end_date or date.today()
        start = end - timedelta(days=lookback_days)

        combined = self._source.get_content_with_engagement(
            start_date=start, end_date=end
        )

        if metric == "completion_rate_pct":
            combined = combined[combined["total_views"] >= 500]

        return (
            combined.nlargest(n, metric)[
                ["content_id", "title", "genre", "region", "content_type",
                 "total_views", "completion_rate_pct", "total_shares"]
            ]
            .reset_index(drop=True)
        )

    def engagement_trend(
        self,
        content_id: str,
        lookback_days: int = 60,
    ) -> pd.DataFrame:
        """
        Daily engagement trend for a single title.  Useful for detecting
        decay curves after premiere week or spikes following marketing pushes.

        Returns:
            DataFrame with columns: event_date, total_views,
            completion_rate_pct, rolling_7d_views.
        """
        end = date.today()
        start = end - timedelta(days=lookback_days)

        events = self._source.get_engagement_events(
            start_date=start, end_date=end, content_ids=[content_id]
        )

        daily = (
            events.groupby("event_date")
            .agg(
                total_views=("total_views", "sum"),
                completed_views=("completed_views", "sum"),
            )
            .reset_index()
            .sort_values("event_date")
        )

        daily["completion_rate_pct"] = (
            daily["completed_views"] / daily["total_views"].replace(0, np.nan) * 100
        ).round(2)

        daily["rolling_7d_views"] = (
            daily["total_views"].rolling(7, min_periods=1).mean().round(0)
        )

        return daily

    def platform_breakdown(
        self,
        lookback_days: int = 30,
        end_date: Optional[date] = None,
    ) -> pd.DataFrame:
        """
        Engagement split by platform: share of views and completion rate.

        Returns:
            DataFrame with columns: platform, total_views, view_share_pct,
            avg_completion_rate_pct.
        """
        end = end_date or date.today()
        start = end - timedelta(days=lookback_days)

        events = self._source.get_engagement_events(start_date=start, end_date=end)

        agg = (
            events.groupby("platform")
            .agg(
                total_views=("total_views", "sum"),
                completed_views=("completed_views", "sum"),
            )
            .reset_index()
        )

        agg["completion_rate_pct"] = (
            agg["completed_views"] / agg["total_views"].replace(0, np.nan) * 100
        ).round(2)

        agg["view_share_pct"] = (
            agg["total_views"] / agg["total_views"].sum() * 100
        ).round(2)

        return agg.sort_values("total_views", ascending=False).reset_index(drop=True)
