from __future__ import annotations

import csv
from pathlib import Path

import pandas as pd


def fetch_google_ads_performance(source: str | Path | None = None) -> pd.DataFrame:
    """
    Load Google Ads export, dropping appended keyword-level rows.

    Keyword blocks reuse campaign/ad group columns but emit fewer fields
    (match type + query metrics). Those rows are excluded by requiring
    row width to match the header width.
    """
    path = Path(source) if source else None
    if path is None or not path.exists():
        raise FileNotFoundError("Google Ads source path is required and must exist.")

    rows: list[list[str]] = []
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        header = next(reader)
        ncols = len(header)
        for parts in reader:
            if len(parts) == ncols:
                rows.append(parts)

    return pd.DataFrame(rows, columns=header, dtype=str)
