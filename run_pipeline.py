#!/usr/bin/env python3
"""Load exports, unify, run alerts + insights; print JSON (no Slack)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

from marketing_pipeline.config import PipelinePaths, default_paths, paths_from_env
from marketing_pipeline.env_loader import load_dotenv_files
from marketing_pipeline.pipeline import run_pipeline


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    load_dotenv_files()
    if len(argv) >= 3:
        paths = PipelinePaths(
            meta_csv=Path(argv[0]),
            google_csv=Path(argv[1]),
            clevertap_csv=Path(argv[2]),
        )
    elif os.environ.get("MARKETING_DATA_DIR"):
        paths = paths_from_env()
    else:
        paths = default_paths()

    unified, bundle, insights, quality_warnings = run_pipeline(paths)

    out = {
        "unified_rows": int(len(unified)),
        "date_range": {
            "min": unified["date"].min().strftime("%Y-%m-%d") if len(unified) else None,
            "max": unified["date"].max().strftime("%Y-%m-%d") if len(unified) else None,
        },
        "quality_warnings": quality_warnings,
        "executive_summary": insights.executive_summary,
        "scale_candidates": insights.scale_candidates,
        "anomalies": insights.anomalies,
        "alerts": {
            "go_dark": bundle.go_dark[:50],
            "go_dark_truncated": len(bundle.go_dark) > 50,
            "push_attribution": bundle.push_attribution,
            "creative_fatigue": bundle.creative_fatigue[:30],
            "creative_fatigue_truncated": len(bundle.creative_fatigue) > 30,
        },
    }
    print(json.dumps(out, indent=2, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
