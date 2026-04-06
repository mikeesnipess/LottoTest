from __future__ import annotations

import pandas as pd

META_REQUIRED = (
    "Reporting starts",
    "Campaign name",
    "Amount spent (EUR)",
    "Impressions",
    "Link clicks",
    "Results",
    "CTR (link click-through rate)",
    "Delivery",
    "Ad name",
    "Ad ID",
)

GOOGLE_REQUIRED = (
    "Day",
    "Campaign",
    "Cost",
    "Impressions",
    "Clicks",
    "Conversions",
    "CTR",
    "Campaign status",
    "Ad group",
)

CLEVERTAP_REQUIRED = (
    "identity",
    "ts",
    "evtName",
    "CT Source",
)


def validate_raw_inputs(
    meta_raw: pd.DataFrame,
    google_raw: pd.DataFrame,
    clevertap_raw: pd.DataFrame,
) -> list[str]:
    """
    Non-blocking checks before transform. Returns human-readable warnings for Slack / logs.
    """
    warnings: list[str] = []

    def check(name: str, df: pd.DataFrame, required: tuple[str, ...]) -> None:
        if df is None or df.empty:
            warnings.append(f"{name} export has no rows.")
            return
        missing = [c for c in required if c not in df.columns]
        if missing:
            warnings.append(f"{name} export missing column(s): {', '.join(missing)}.")

    check("Meta", meta_raw, META_REQUIRED)
    check("Google Ads", google_raw, GOOGLE_REQUIRED)
    check("CleverTap", clevertap_raw, CLEVERTAP_REQUIRED)

    if not meta_raw.empty and len(meta_raw) < 10:
        warnings.append(f"Meta export unusually small ({len(meta_raw)} rows).")
    if not google_raw.empty and len(google_raw) < 10:
        warnings.append(f"Google export unusually small ({len(google_raw)} rows).")
    if not clevertap_raw.empty and len(clevertap_raw) < 50:
        warnings.append(f"CleverTap export unusually small ({len(clevertap_raw)} rows).")

    return warnings
