#!/usr/bin/env python3
"""
Build the weekly marketing report and optionally post to Slack.

Slack posting uses an Incoming Webhook URL (set SLACK_WEBHOOK_URL).
App configuration tokens (xoxe-...) from api.slack.com are for managing apps only;
they expire quickly and cannot post messages — create an app → Incoming Webhooks → URL.

Usage:
  python deliver_weekly_report.py --test-slack          # ping Slack (reads ./.env)
  MARKETING_DATA_DIR=./data python deliver_weekly_report.py --dry-run
  python deliver_weekly_report.py --post-slack          # full report (uses SLACK_WEBHOOK_URL from .env or env)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from marketing_pipeline.config import PipelinePaths, default_paths, paths_from_env
from marketing_pipeline.env_loader import load_dotenv_files
from marketing_pipeline.output.slack_delivery import post_slack_incoming_webhook
from marketing_pipeline.output.slack_payload import build_slack_webhook_payload
from marketing_pipeline.pipeline import run_pipeline


def _validate_paths(paths: PipelinePaths) -> list[str]:
    missing: list[str] = []
    for label, p in (
        ("meta", paths.meta_csv),
        ("google", paths.google_csv),
        ("clevertap", paths.clevertap_csv),
    ):
        if not p.exists():
            missing.append(f"{label}: {p}")
    return missing


def _slack_url() -> str:
    return os.environ.get("SLACK_WEBHOOK_URL", "").strip()


def main(argv: list[str] | None = None) -> int:
    argv = argv if argv is not None else sys.argv[1:]
    ap = argparse.ArgumentParser(description="Marketing weekly report → Slack / JSON")
    ap.add_argument(
        "--test-slack",
        action="store_true",
        help="Send a minimal test message (no CSVs). Uses SLACK_WEBHOOK_URL.",
    )
    ap.add_argument("--dry-run", action="store_true", help="Print Slack payload JSON only")
    ap.add_argument("--post-slack", action="store_true", help="POST to SLACK_WEBHOOK_URL")
    ap.add_argument("--json-out", type=Path, help="Write full machine-readable report")
    ap.add_argument("--title", default="Weekly marketing pulse", help="Slack header title")
    ap.add_argument(
        "--no-dotenv",
        action="store_true",
        help="Do not load .env from project root",
    )
    ap.add_argument("paths", nargs="*", help="Optional: meta.csv google.csv clevertap.csv")
    args = ap.parse_args(argv)

    if not args.no_dotenv:
        loaded = load_dotenv_files()
        if loaded:
            print("Loaded environment from .env", file=sys.stderr)

    if args.test_slack:
        url = _slack_url()
        if not url:
            print(
                "SLACK_WEBHOOK_URL is not set. Add it to .env or export it.",
                file=sys.stderr,
            )
            return 1
        ping = {
            "text": "LottoTest marketing pipeline: webhook connection OK :white_check_mark:",
            "blocks": [
                {
                    "type": "section",
                    "text": {
                        "type": "mrkdwn",
                        "text": "*LottoTest pipeline*\nWebhook test succeeded — you can run `--post-slack` for the full report.",
                    },
                }
            ],
        }
        try:
            body = post_slack_incoming_webhook(url, ping)
            print("Slack response:", body, file=sys.stderr)
        except Exception as e:
            print(f"Slack test failed: {e}", file=sys.stderr)
            return 1
        print("OK — check your Slack channel for the test message.")
        return 0

    if len(args.paths) >= 3:
        paths = PipelinePaths(
            meta_csv=Path(args.paths[0]),
            google_csv=Path(args.paths[1]),
            clevertap_csv=Path(args.paths[2]),
        )
    elif os.environ.get("MARKETING_DATA_DIR"):
        paths = paths_from_env()
    else:
        paths = default_paths()

    miss = _validate_paths(paths)
    if miss:
        print("Missing CSV files:", file=sys.stderr)
        for m in miss:
            print(f"  {m}", file=sys.stderr)
        print(
            "\nSet MARKETING_DATA_DIR to the folder containing the three exports, "
            "or pass paths as arguments.",
            file=sys.stderr,
        )
        return 2

    unified, bundle, insights, quality_warnings = run_pipeline(paths)

    st = insights.executive_summary.get("period_start")
    en = insights.executive_summary.get("period_end")
    slack_title = f"{args.title} · {st}–{en}" if st and en else args.title

    slack_payload = build_slack_webhook_payload(
        bundle,
        insights,
        title=slack_title,
        quality_warnings=quality_warnings,
    )

    report = {
        "paths": {k: str(v) for k, v in paths.__dict__.items()},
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
            "go_dark": bundle.go_dark,
            "push_attribution": bundle.push_attribution,
            "creative_fatigue": bundle.creative_fatigue,
        },
        "slack_payload": slack_payload,
    }

    if args.json_out:
        args.json_out.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    if args.post_slack:
        url = _slack_url()
        if not url:
            print("SLACK_WEBHOOK_URL is not set.", file=sys.stderr)
            return 1
        try:
            body = post_slack_incoming_webhook(url, slack_payload)
            print("Slack response:", body)
        except Exception as e:
            print(f"Slack post failed: {e}", file=sys.stderr)
            return 1
        return 0

    if args.dry_run or not args.post_slack:
        print(json.dumps(slack_payload, indent=2, ensure_ascii=False))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
