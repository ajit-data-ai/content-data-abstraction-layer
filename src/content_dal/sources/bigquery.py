"""
BigQuery source adapter.

Wraps google-cloud-bigquery and implements the ContentDataSource interface.
All queries are parameterised to prevent injection.  The client is created
once at construction time and reused across method calls.
"""

from __future__ import annotations

from datetime import date
from typing import Optional

import pandas as pd

from content_dal.base import ContentDataSource, SourceConfig

try:
    from google.cloud import bigquery
except ImportError as e:
    raise ImportError(
        "BigQuery extra not installed. Run: pip install content-dal[bigquery]"
    ) from e


_CATALOG_COLUMNS = """
    content_id, title, content_type, genre, language, region,
    release_date, runtime_minutes, season_count, episode_count,
    production_budget_usd, marketing_budget_usd
"""

_EVENTS_COLUMNS = """
    content_id, event_date, platform, country,
    total_views, completed_views, total_watch_minutes,
    avg_rating, rating_count, shares, downloads
"""


class BigQuerySource(ContentDataSource):
    """
    Read content analytics data from BigQuery.

    Args:
        project: GCP project ID.
        dataset: BigQuery dataset containing the mart tables.
        location: BQ location (default: US).
        config: Optional shared SourceConfig.
    """

    def __init__(
        self,
        project: str,
        dataset: str = "content_analytics",
        location: str = "US",
        config: Optional[SourceConfig] = None,
    ) -> None:
        super().__init__(config)
        self._project = project
        self._dataset = dataset
        self._client = bigquery.Client(project=project)
        self._location = location

    def _table(self, name: str) -> str:
        return f"`{self._project}.{self._dataset}.{name}`"

    def _run(self, query: str, params: Optional[list] = None) -> pd.DataFrame:
        job_config = bigquery.QueryJobConfig(
            query_parameters=params or [],
            labels=self._config.labels,
        )
        job = self._client.query(query, job_config=job_config, location=self._location)
        return job.to_dataframe(
            dtypes={"event_date": "object", "release_date": "object"}
        )

    def get_content_catalog(
        self,
        content_ids: Optional[list[str]] = None,
        content_types: Optional[list[str]] = None,
    ) -> pd.DataFrame:
        where_clauses = []
        params: list = []

        if content_ids:
            placeholders = ", ".join(f"@id_{i}" for i in range(len(content_ids)))
            where_clauses.append(f"content_id IN ({placeholders})")
            params += [
                bigquery.ScalarQueryParameter(f"id_{i}", "STRING", v)
                for i, v in enumerate(content_ids)
            ]

        if content_types:
            placeholders = ", ".join(f"@ct_{i}" for i in range(len(content_types)))
            where_clauses.append(f"content_type IN ({placeholders})")
            params += [
                bigquery.ScalarQueryParameter(f"ct_{i}", "STRING", v)
                for i, v in enumerate(content_types)
            ]

        where = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        query = f"SELECT {_CATALOG_COLUMNS} FROM {self._table('mart_content_performance')} {where}"
        return self._run(query, params)

    def get_engagement_events(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        content_ids: Optional[list[str]] = None,
        platforms: Optional[list[str]] = None,
    ) -> pd.DataFrame:
        where_clauses = []
        params: list = []

        if start_date:
            where_clauses.append("event_date >= @start_date")
            params.append(bigquery.ScalarQueryParameter("start_date", "DATE", str(start_date)))
        if end_date:
            where_clauses.append("event_date <= @end_date")
            params.append(bigquery.ScalarQueryParameter("end_date", "DATE", str(end_date)))
        if content_ids:
            placeholders = ", ".join(f"@id_{i}" for i in range(len(content_ids)))
            where_clauses.append(f"content_id IN ({placeholders})")
            params += [
                bigquery.ScalarQueryParameter(f"id_{i}", "STRING", v)
                for i, v in enumerate(content_ids)
            ]
        if platforms:
            placeholders = ", ".join(f"@pl_{i}" for i in range(len(platforms)))
            where_clauses.append(f"platform IN ({placeholders})")
            params += [
                bigquery.ScalarQueryParameter(f"pl_{i}", "STRING", v)
                for i, v in enumerate(platforms)
            ]

        where = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        limit = f"LIMIT {self._config.max_rows}" if self._config.max_rows else ""
        query = (
            f"SELECT {_EVENTS_COLUMNS} "
            f"FROM {self._table('stg_content_events')} {where} {limit}"
        )
        return self._run(query, params)

    def get_cost_data(
        self,
        content_ids: Optional[list[str]] = None,
        cost_categories: Optional[list[str]] = None,
    ) -> pd.DataFrame:
        where_clauses = []
        params: list = []

        if content_ids:
            placeholders = ", ".join(f"@id_{i}" for i in range(len(content_ids)))
            where_clauses.append(f"content_id IN ({placeholders})")
            params += [
                bigquery.ScalarQueryParameter(f"id_{i}", "STRING", v)
                for i, v in enumerate(content_ids)
            ]
        if cost_categories:
            placeholders = ", ".join(f"@cc_{i}" for i in range(len(cost_categories)))
            where_clauses.append(f"cost_category IN ({placeholders})")
            params += [
                bigquery.ScalarQueryParameter(f"cc_{i}", "STRING", v)
                for i, v in enumerate(cost_categories)
            ]

        where = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""
        query = (
            f"SELECT content_id, cost_category, amount_usd, fiscal_quarter "
            f"FROM {self._table('stg_cost_data')} {where}"
        )
        return self._run(query, params)

    def get_predictions(self, score_date: Optional[date] = None) -> pd.DataFrame:
        where = ""
        params: list = []
        if score_date:
            where = "WHERE score_date = @score_date"
            params = [bigquery.ScalarQueryParameter("score_date", "DATE", str(score_date))]

        query = (
            f"SELECT content_id, predicted_label, confidence, "
            f"prob_high, prob_medium, prob_low, score_date "
            f"FROM {self._table('content_launch_predictions')} {where} "
            f"ORDER BY score_date DESC"
        )
        return self._run(query, params)
