from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class PipelinePaths:
    """Default CSV locations; override for tests or API-backed extractors later."""

    meta_csv: Path
    google_csv: Path
    clevertap_csv: Path


def default_paths(
    meta_csv: str | Path | None = None,
    google_csv: str | Path | None = None,
    clevertap_csv: str | Path | None = None,
) -> PipelinePaths:
    base = Path.home() / "Downloads"
    return PipelinePaths(
        meta_csv=Path(meta_csv) if meta_csv else base / "meta_ads_manager_export.csv",
        google_csv=Path(google_csv) if google_csv else base / "google_ads_export.csv",
        clevertap_csv=Path(clevertap_csv) if clevertap_csv else base / "clevertap_events_export.csv",
    )


def paths_from_env() -> PipelinePaths:
    """Resolve CSV paths under MARKETING_DATA_DIR (default: ~/Downloads)."""
    raw = os.environ.get("MARKETING_DATA_DIR", "").strip()
    base = Path(raw).expanduser() if raw else Path.home() / "Downloads"
    return PipelinePaths(
        meta_csv=base / "meta_ads_manager_export.csv",
        google_csv=base / "google_ads_export.csv",
        clevertap_csv=base / "clevertap_events_export.csv",
    )
