from __future__ import annotations

import pandas as pd

from marketing_pipeline.analytics.alerts import AlertBundle, run_all_alerts
from marketing_pipeline.analytics.insights import InsightBundle, run_all_insights
from marketing_pipeline.config import PipelinePaths
from marketing_pipeline.extract.sources import CsvFileMarketingSource, MarketingDataSource
from marketing_pipeline.quality import validate_raw_inputs
from marketing_pipeline.transform.unify import (
    build_unified_campaign_daily,
    normalize_google_ads,
    normalize_meta_ads,
)


def run_pipeline_from_source(
    source: MarketingDataSource,
) -> tuple[pd.DataFrame, AlertBundle, InsightBundle, list[str]]:
    """Load via any MarketingDataSource, validate, unify, alerts + insights."""
    meta_raw = source.load_meta_ads_raw()
    google_raw = source.load_google_ads_raw()
    ct_raw = source.load_clevertap_raw()
    quality_warnings = validate_raw_inputs(meta_raw, google_raw, ct_raw)

    meta_norm = normalize_meta_ads(meta_raw)
    google_norm = normalize_google_ads(google_raw)
    unified = build_unified_campaign_daily(meta_norm, google_norm)

    bundle = run_all_alerts(unified, meta_norm, google_norm, ct_raw)
    insights = run_all_insights(unified)
    return unified, bundle, insights, quality_warnings


def run_pipeline(paths: PipelinePaths) -> tuple[pd.DataFrame, AlertBundle, InsightBundle, list[str]]:
    """Convenience: CSV files from PipelinePaths."""
    return run_pipeline_from_source(CsvFileMarketingSource(paths))
