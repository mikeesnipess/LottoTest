from __future__ import annotations

from pathlib import Path

import pandas as pd


def fetch_meta_ads_performance(source: str | Path | None = None) -> pd.DataFrame:
    """
    Load Meta Ads performance (CSV today; swap body for Graph API later).

    Returns raw column names as exported from Ads Manager.
    """
    path = Path(source) if source else None
    if path is None or not path.exists():
        raise FileNotFoundError("Meta Ads source path is required and must exist.")
    return pd.read_csv(path, dtype=str, low_memory=False)
