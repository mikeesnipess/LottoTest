from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

import pandas as pd

from marketing_pipeline.config import PipelinePaths
from marketing_pipeline.extract.clevertap import fetch_clevertap_events
from marketing_pipeline.extract.google_ads import fetch_google_ads_performance
from marketing_pipeline.extract.meta_ads import fetch_meta_ads_performance


class MarketingDataSource(Protocol):
    """Swap CSV files for API-backed loaders by implementing this protocol."""

    def load_meta_ads_raw(self) -> pd.DataFrame: ...

    def load_google_ads_raw(self) -> pd.DataFrame: ...

    def load_clevertap_raw(self) -> pd.DataFrame: ...


@dataclass(frozen=True)
class CsvFileMarketingSource:
    """Default source: three export files on disk."""

    paths: PipelinePaths

    def load_meta_ads_raw(self) -> pd.DataFrame:
        return fetch_meta_ads_performance(self.paths.meta_csv)

    def load_google_ads_raw(self) -> pd.DataFrame:
        return fetch_google_ads_performance(self.paths.google_csv)

    def load_clevertap_raw(self) -> pd.DataFrame:
        return fetch_clevertap_events(self.paths.clevertap_csv)
