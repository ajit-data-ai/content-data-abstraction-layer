"""
ROI metrics layer.

Bridges the cost data from the finance side and engagement data from
analytics to compute investment efficiency metrics used by FP&A and
strategy teams.

Usage:
    from content_dal.sources import BigQuerySource
    from content_dal.metrics import ROIMetrics

    source = BigQuerySource(project="my-project")
    roi = ROIMetrics(source)

    df = roi.cost_per_view_by_genre()
    df = roi.payback_efficiency(top_n=30)
"""

from __future__ import annotations

from datetime import date, timedelta
from typing import Optional

import numpy as np
import pandas as pd

from content_dal.base import ContentDataSource


class ROIMetrics:
    """Named ROI and cost-efficiency metric methods over any ContentDataSource."""

    def __init__(self, source: ContentDataSource) -> None:
        self._source = source

    def cost_per_view_by_genre(
        self,
        lookback_days: int = 90,
        end_date: Optional[date] = None,
        min_titles: int = 2,
    ) -> pd.DataFrame:
        """
        Average cost per view grouped by genre.

        Lower cost_per_view_usd indicates more efficient titles within a
        genre.  Genres with fewer than min_titles are excluded to avoid
        single-title distortion.

        Returns:
            DataFrame with columns: genre, avg_cost_per_view_usd,
            total_investment_usd, total_views, title_count.
        """
        end = end_date or date.today()
        start = end - timedelta(days=lookback_days)

        catalog = self._source.get_content_catalog()
        costs = self._source.get_cost_data()
        events = self._source.get_engagement_events(start_date=start, end_date=end)

        cost_agg = (
            costs.groupby("content_id")["amount_usd"]
            .sum()
            .reset_index()
            .rename(columns={"amount_usd": "total_cost_usd"})
        )

        event_agg = (
            events.groupby("content_id")["total_views"]
            .sum()
            .reset_index()
        )

        merged = (
            catalog[["content_id", "genre", "production_budget_usd", "marketing_budget_usd"]]
            .merge(cost_agg, on="content_id", how="left")
            .merge(event_agg, on="content_id", how="left")
        )

        merged["effective_cost_usd"] = merged["total_cost_usd"].fillna(
            merged["production_budget_usd"].fillna(0) + merged["marketing_budget_usd"].fillna(0)
        )
        merged["total_views"] = merged["total_views"].fillna(0)

        merged["cost_per_view_usd"] = (
            merged["effective_cost_usd"] / merged["total_views"].replace(0, np.nan)
        ).round(6)

        result = (
            merged.groupby("genre")
            .agg(
                avg_cost_per_view_usd=("cost_per_view_usd", "mean"),
                total_investment_usd=("effective_cost_usd", "sum"),
                total_views=("total_views", "sum"),
                title_count=("content_id", "nunique"),
            )
            .reset_index()
        )

        return (
            result[result["title_count"] >= min_titles]
            .round({"avg_cost_per_view_usd": 6, "total_investment_usd": 0})
            .sort_values("avg_cost_per_view_usd")
            .reset_index(drop=True)
        )

    def payback_efficiency(
        self,
        top_n: int = 30,
        lookback_days: int = 90,
        end_date: Optional[date] = None,
    ) -> pd.DataFrame:
        """
        Title-level efficiency table: views per million dollars invested.

        Used by FP&A to identify which titles are generating viewership
        above their investment weight, as an input to amortisation reviews.

        Returns:
            DataFrame with columns: content_id, title, genre, region,
            total_cost_usd, total_views, views_per_million_usd,
            completion_rate_pct, efficiency_rank.
        """
        end = end_date or date.today()
        start = end - timedelta(days=lookback_days)

        combined = self._source.get_content_with_engagement(
            start_date=start, end_date=end
        )
        costs = self._source.get_cost_data()
        cost_agg = (
            costs.groupby("content_id")["amount_usd"]
            .sum()
            .reset_index()
            .rename(columns={"amount_usd": "total_cost_usd"})
        )

        df = combined.merge(cost_agg, on="content_id", how="left")
        df["total_cost_usd"] = df["total_cost_usd"].fillna(
            df.get("production_budget_usd", 0).fillna(0)
            + df.get("marketing_budget_usd", 0).fillna(0)
        )

        df["views_per_million_usd"] = (
            df["total_views"] / df["total_cost_usd"].replace(0, np.nan) * 1_000_000
        ).round(2)

        df = df.nlargest(top_n, "views_per_million_usd")
        df["efficiency_rank"] = range(1, len(df) + 1)

        cols = [
            "content_id", "title", "genre", "region",
            "total_cost_usd", "total_views", "views_per_million_usd",
            "completion_rate_pct", "efficiency_rank",
        ]
        return df[[c for c in cols if c in df.columns]].reset_index(drop=True)

    def budget_vs_performance_summary(self) -> pd.DataFrame:
        """
        Cross-sectional summary correlating investment tier with performance.

        Bins titles into three investment tiers (low / mid / high) based on
        total cost, then shows average engagement metrics per tier.  Useful
        for strategy presentations on whether bigger budgets drive proportional
        viewership.

        Returns:
            DataFrame with columns: investment_tier, title_count,
            avg_total_views, avg_completion_rate_pct, avg_cost_per_view_usd.
        """
        catalog = self._source.get_content_catalog()
        costs = self._source.get_cost_data()
        events = self._source.get_engagement_events()

        cost_agg = (
            costs.groupby("content_id")["amount_usd"]
            .sum()
            .reset_index()
            .rename(columns={"amount_usd": "total_cost_usd"})
        )
        event_agg = events.groupby("content_id").agg(
            total_views=("total_views", "sum"),
            completed_views=("completed_views", "sum"),
        ).reset_index()

        df = (
            catalog[["content_id"]]
            .merge(cost_agg, on="content_id", how="left")
            .merge(event_agg, on="content_id", how="left")
        )
        df["total_cost_usd"] = df["total_cost_usd"].fillna(0)
        df["total_views"] = df["total_views"].fillna(0)
        df["completed_views"] = df["completed_views"].fillna(0)
        df["completion_rate_pct"] = (
            df["completed_views"] / df["total_views"].replace(0, np.nan) * 100
        ).round(2)
        df["cost_per_view_usd"] = (
            df["total_cost_usd"] / df["total_views"].replace(0, np.nan)
        ).round(6)

        df["investment_tier"] = pd.qcut(
            df["total_cost_usd"], q=3, labels=["low", "mid", "high"]
        )

        return (
            df.groupby("investment_tier", observed=True)
            .agg(
                title_count=("content_id", "count"),
                avg_total_views=("total_views", "mean"),
                avg_completion_rate_pct=("completion_rate_pct", "mean"),
                avg_cost_per_view_usd=("cost_per_view_usd", "mean"),
            )
            .round(2)
            .reset_index()
        )
