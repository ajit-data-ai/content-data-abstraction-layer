# content-dal

A Python package that provides a uniform data access interface for content analytics teams. Instead of every team writing their own BigQuery queries or Parquet readers, `content-dal` exposes a consistent API over heterogeneous backends so FP&A, strategy, and data science can share the same metric definitions.

## The Problem

In a content analytics platform you typically have:
- A **data engineering team** writing dbt models into BigQuery
- A **data science team** reading Parquet files from GCS for training
- An **FP&A team** pulling CSVs into spreadsheets
- A **strategy team** querying through Looker

Everyone ends up with slightly different definitions of "completion rate" or "cost per view" because each team re-derives it from whatever backend they have access to.

`content-dal` solves this by defining metric logic once in Python and letting each team plug in the backend they have access to.

## Architecture

```
┌──────────────────────────────────┐
│         metric consumers         │
│  (notebooks / dashboards / jobs) │
└──────────────┬───────────────────┘
               │  EngagementMetrics / ROIMetrics
               ▼
┌──────────────────────────────────┐
│       ContentDataSource (ABC)    │
│  get_content_catalog()           │
│  get_engagement_events()         │
│  get_cost_data()                 │
│  get_predictions()               │
└──────┬──────────────┬────────────┘
       │              │
  BigQuerySource  ParquetSource  GCSSource
  (production)    (dev / CI)     (Vertex AI)
```

## Installation

```bash
# Core (local Parquet only)
pip install content-dal

# With BigQuery support
pip install content-dal[bigquery]

# With GCS support
pip install content-dal[gcs]

# Everything
pip install content-dal[all]
```

## Quick Start

```python
from content_dal.sources import BigQuerySource
from content_dal.metrics import EngagementMetrics, ROIMetrics

source = BigQuerySource(project="my-gcp-project", dataset="content_analytics")

eng = EngagementMetrics(source)
roi = ROIMetrics(source)

# Top 20 titles by views in the last 30 days
top_titles = eng.top_titles(n=20, metric="total_views", lookback_days=30)

# Completion rate by genre over the last quarter
completion_by_genre = eng.completion_rate_by_genre(lookback_days=90)

# Which genres deliver the lowest cost per view?
cpv = roi.cost_per_view_by_genre(lookback_days=90)

# Budget efficiency analysis for FP&A
efficiency = roi.payback_efficiency(top_n=30)
```

## Swapping Backends

In CI or local development, swap BigQuery for local Parquet files — no other code changes needed:

```python
from content_dal.sources import ParquetSource

# point at the dbt project's output or a sample data directory
source = ParquetSource(base_path="./sample_data")
```

The metric methods (`EngagementMetrics`, `ROIMetrics`) work identically regardless of which source is injected.

## Project Structure

```
src/content_dal/
├── base.py                  # Abstract base class (ContentDataSource)
├── sources/
│   ├── bigquery.py          # BigQuery adapter
│   ├── gcs.py               # Google Cloud Storage adapter
│   └── parquet.py           # Local Parquet adapter (dev/CI)
└── metrics/
    ├── engagement.py        # completion rate, top titles, platform breakdown
    └── roi.py               # cost per view, payback efficiency, budget analysis

tests/
├── conftest.py              # Parquet fixtures
├── test_parquet_source.py
├── test_engagement_metrics.py
└── test_roi_metrics.py
```

## Available Metrics

### EngagementMetrics

| Method | Description |
|---|---|
| `completion_rate_by_genre(lookback_days, min_views)` | Average completion rate per genre |
| `top_titles(n, metric, lookback_days)` | Top N titles by views, completion, or shares |
| `engagement_trend(content_id, lookback_days)` | Daily trend with 7-day rolling average |
| `platform_breakdown(lookback_days)` | View share and completion rate by platform |

### ROIMetrics

| Method | Description |
|---|---|
| `cost_per_view_by_genre(lookback_days, min_titles)` | Investment efficiency by genre |
| `payback_efficiency(top_n, lookback_days)` | Views per $1M invested, title-level |
| `budget_vs_performance_summary()` | Low/mid/high investment tier comparison |

## Development Setup

```bash
git clone https://github.com/ajit4518/content-data-abstraction-layer.git
cd content-data-abstraction-layer
pip install -e ".[dev]"

# run tests
pytest

# lint
ruff check src/ tests/

# type check
mypy src/
```

## Extending with a New Backend

1. Subclass `ContentDataSource` from `content_dal.base`
2. Implement the four abstract methods (`get_content_catalog`, `get_engagement_events`, `get_cost_data`, `get_predictions`)
3. Add to `src/content_dal/sources/__init__.py`

All metric methods inherit automatically — no changes needed in `EngagementMetrics` or `ROIMetrics`.
