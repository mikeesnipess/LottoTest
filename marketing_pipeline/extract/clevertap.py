from __future__ import annotations

from pathlib import Path

import pandas as pd


def fetch_clevertap_events(source: str | Path | None = None) -> pd.DataFrame:
    """
    Load CleverTap event export (CSV today; swap for CleverTap API / S3 later).
    """
    path = Path(source) if source else None
    if path is None or not path.exists():
        raise FileNotFoundError("CleverTap source path is required and must exist.")
    return pd.read_csv(path, dtype=str, low_memory=False)
