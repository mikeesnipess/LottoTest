from __future__ import annotations

import re
from typing import Any

import pandas as pd


def parse_percent_series(s: pd.Series) -> pd.Series:
    """Parse values like '3.01%' or '3,01%' to float fraction (0.0301)."""

    def one(v: Any) -> float:
        if pd.isna(v) or v == "":
            return float("nan")
        t = str(v).strip().replace("%", "").replace(",", ".")
        try:
            return float(t) / 100.0
        except ValueError:
            return float("nan")

    return s.map(one)


def parse_euro_series(s: pd.Series) -> pd.Series:
    """Parse currency strings like '€1.23', '€0,00', '1.23' to float."""

    def one(v: Any) -> float:
        if pd.isna(v) or v == "":
            return float("nan")
        t = str(v).strip()
        t = re.sub(r"^[€$£]\s*", "", t)
        t = t.replace(",", ".")
        t = re.sub(r"[^\d.\-]", "", t)
        if t in ("", "-", "."):
            return 0.0
        try:
            return float(t)
        except ValueError:
            return float("nan")

    return s.map(one)


def parse_numeric_series(s: pd.Series) -> pd.Series:
    """Coerce ints/floats/strings with commas to numeric."""

    def one(v: Any) -> float:
        if pd.isna(v) or v == "":
            return float("nan")
        if isinstance(v, (int, float)):
            return float(v)
        t = str(v).strip().replace(",", "")
        try:
            return float(t)
        except ValueError:
            return float("nan")

    return s.map(one)
