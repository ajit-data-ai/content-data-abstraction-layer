"""
Google Cloud Storage source adapter.

Reads Parquet files from a GCS bucket.  Delegates filtering to the
ParquetSource after downloading files to a local temp directory.
Intended for use in Cloud Run and Vertex AI workloads where BigQuery
direct reads are not cost-effective for small result sets.
"""

from __future__ import annotations

import os
import tempfile
from datetime import date
from typing import Optional

import pandas as pd

from content_dal.base import ContentDataSource, SourceConfig
from content_dal.sources.parquet import ParquetSource

try:
    from google.cloud import storage
except ImportError as e:
    raise ImportError(
        "GCS extra not installed. Run: pip install content-dal[gcs]"
    ) from e

_SUBDIRS = ["content_catalog", "content_events", "cost_data", "predictions"]


class GCSSource(ContentDataSource):
    """
    Read content analytics data from a GCS bucket.

    Files are expected under:
        gs://<bucket>/<prefix>/content_catalog/*.parquet
        gs://<bucket>/<prefix>/content_events/*.parquet
        gs://<bucket>/<prefix>/cost_data/*.parquet
        gs://<bucket>/<prefix>/predictions/*.parquet

    Args:
        bucket: GCS bucket name (without gs:// prefix).
        prefix: Path prefix within the bucket (default: "content_dal").
        project: GCP project ID.
        config: Optional shared SourceConfig.
    """

    def __init__(
        self,
        bucket: str,
        prefix: str = "content_dal",
        project: Optional[str] = None,
        config: Optional[SourceConfig] = None,
    ) -> None:
        super().__init__(config)
        self._bucket_name = bucket
        self._prefix = prefix.rstrip("/")
        self._client = storage.Client(project=project)
        self._bucket = self._client.bucket(bucket)

    def _download_to_local(self, tmpdir: str) -> str:
        """Download all Parquet files from GCS to a local temp tree."""
        for subdir in _SUBDIRS:
            local_dir = os.path.join(tmpdir, subdir)
            os.makedirs(local_dir, exist_ok=True)
            gcs_prefix = f"{self._prefix}/{subdir}/"
            blobs = self._client.list_blobs(self._bucket_name, prefix=gcs_prefix)
            for blob in blobs:
                if blob.name.endswith(".parquet"):
                    filename = os.path.basename(blob.name)
                    blob.download_to_filename(os.path.join(local_dir, filename))
        return tmpdir

    def _as_parquet_source(self) -> ParquetSource:
        tmpdir = tempfile.mkdtemp(prefix="content_dal_gcs_")
        self._download_to_local(tmpdir)
        return ParquetSource(base_path=tmpdir, config=self._config)

    def get_content_catalog(
        self,
        content_ids: Optional[list[str]] = None,
        content_types: Optional[list[str]] = None,
    ) -> pd.DataFrame:
        return self._as_parquet_source().get_content_catalog(content_ids, content_types)

    def get_engagement_events(
        self,
        start_date: Optional[date] = None,
        end_date: Optional[date] = None,
        content_ids: Optional[list[str]] = None,
        platforms: Optional[list[str]] = None,
    ) -> pd.DataFrame:
        return self._as_parquet_source().get_engagement_events(
            start_date, end_date, content_ids, platforms
        )

    def get_cost_data(
        self,
        content_ids: Optional[list[str]] = None,
        cost_categories: Optional[list[str]] = None,
    ) -> pd.DataFrame:
        return self._as_parquet_source().get_cost_data(content_ids, cost_categories)

    def get_predictions(self, score_date: Optional[date] = None) -> pd.DataFrame:
        return self._as_parquet_source().get_predictions(score_date)
