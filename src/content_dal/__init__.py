"""
content-dal: Data abstraction layer for cross-team content analytics.

Provides a uniform interface over heterogeneous backends (BigQuery, GCS,
local Parquet) so that FP&A, strategy, and data science teams can query
content performance metrics without caring about the underlying storage.

    from content_dal import ContentDataSource
    from content_dal.sources import BigQuerySource
    from content_dal.metrics import EngagementMetrics, ROIMetrics

    source = BigQuerySource(project="my-project", dataset="content_analytics")
    eng = EngagementMetrics(source)
    df = eng.completion_rate_by_genre(lookback_days=90)
"""

from content_dal.base import ContentDataSource, SourceConfig

__all__ = ["ContentDataSource", "SourceConfig"]
__version__ = "0.4.1"
