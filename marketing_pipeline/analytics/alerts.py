from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd

from marketing_pipeline.transform.unify import build_creative_daily

ACTIVE_STATUSES = {"Active", "ENABLED", "Enabled"}


@dataclass
class AlertBundle:
    """Structured outputs from Step 2 for later Slack JSON (Step 3)."""

    go_dark: list[dict[str, Any]] = field(default_factory=list)
    push_attribution: dict[str, Any] = field(default_factory=dict)
    creative_fatigue: list[dict[str, Any]] = field(default_factory=list)


def detect_go_dark_campaigns(
    unified_daily: pd.DataFrame,
    *,
    lookback_days: int = 7,
) -> list[dict[str, Any]]:
    """
    Flag Active/Enabled campaigns with zero spend after they had been spending
    (sudden stop or weekday drop), avoiding always-idle rows with no history.
    """
    alerts: list[dict[str, Any]] = []
    df = unified_daily.sort_values(["platform", "campaign_name", "date"]).copy()
    df["weekday"] = df["date"].dt.weekday

    for (platform, campaign), g in df.groupby(["platform", "campaign_name"], sort=False):
        g = g.reset_index(drop=True)
        status_series = g["campaign_status_raw"].astype(str)
        spend = g["total_spend_eur"].fillna(0)
        is_active = status_series.isin(ACTIVE_STATUSES)

        for i, row in g.iterrows():
            if not is_active.iloc[i] or spend.iloc[i] > 0:
                continue

            prev_spend = float(spend.iloc[i - 1]) if i > 0 else 0.0
            start = max(0, i - lookback_days)
            recent_max = float(spend.iloc[start:i].max()) if i > start else 0.0
            had_recent_spend = recent_max > 0 or prev_spend > 0
            if not had_recent_spend:
                continue

            reasons: list[str] = ["zero_spend_while_active_after_spend"]
            if prev_spend > 0 and row["weekday"] < 5:
                reasons.append("weekday_drop_from_prior_day")

            alerts.append(
                {
                    "decision": "Campaign may have gone dark — check delivery, budget, and account status",
                    "severity": "high" if prev_spend > 0 else "medium",
                    "platform": platform,
                    "campaign_name": campaign,
                    "date": row["date"].strftime("%Y-%m-%d"),
                    "total_spend_eur": float(spend.iloc[i]),
                    "prior_day_spend_eur": prev_spend,
                    "campaign_status": row["campaign_status_raw"],
                    "reasons": reasons,
                }
            )

    dedup = {}
    for a in alerts:
        key = (a["platform"], a["campaign_name"], a["date"])
        dedup[key] = a
    return list(dedup.values())


def analyze_push_to_purchase(events: pd.DataFrame) -> dict[str, Any]:
    """
    Users who opened from push (CT Source Push or Notification Clicked) vs
    later ticket purchases (any delay).
    """
    ev = events.copy()
    ev["ts"] = pd.to_datetime(ev["ts"].astype(float), unit="s", utc=True, errors="coerce")
    ev = ev.dropna(subset=["ts"])

    push_mask = (ev["CT Source"].astype(str).str.lower() == "push") | (
        ev["evtName"].astype(str) == "Notification Clicked"
    )
    purchase_mask = ev["evtName"].astype(str).isin(["Ticket Purchased", "Purchase Completed"])

    push_users = (
        ev.loc[push_mask]
        .groupby("identity")["ts"]
        .min()
        .rename("first_push_ts")
        .reset_index()
    )
    purchases = (
        ev.loc[purchase_mask].groupby("identity")["ts"].min().rename("first_purchase_ts").reset_index()
    )

    merged = push_users.merge(purchases, on="identity", how="left")
    converted = merged["first_purchase_ts"].notna() & (
        merged["first_purchase_ts"] >= merged["first_push_ts"]
    )
    converters = merged.loc[converted].copy()
    converters["seconds_to_purchase"] = (
        converters["first_purchase_ts"] - converters["first_push_ts"]
    ).dt.total_seconds()

    n_push = int(len(merged))
    n_conv = int(converted.sum())
    rate = (n_conv / n_push) if n_push else 0.0

    ttp = converters["seconds_to_purchase"]
    summary = {
        "decision_summary": (
            f"{n_conv}/{n_push} push openers purchased after the push "
            f"({rate:.1%} conversion)."
        ),
        "push_recipients": n_push,
        "purchases_after_push": n_conv,
        "conversion_rate": round(rate, 4),
        "median_hours_to_purchase": round(float(ttp.median() / 3600), 2) if len(ttp) else None,
        "mean_hours_to_purchase": round(float(ttp.mean() / 3600), 2) if len(ttp) else None,
        "median_days_to_purchase": round(float(ttp.median() / 86400), 2) if len(ttp) else None,
    }
    return summary


def analyze_creative_fatigue(
    meta_norm: pd.DataFrame,
    google_norm: pd.DataFrame,
    *,
    min_impressions_per_day: float = 200.0,
    min_steps: int = 3,
) -> list[dict[str, Any]]:
    """
    Day-over-day CTR down + CPA up for at least `min_steps` consecutive intervals.
    """
    daily = build_creative_daily(meta_norm, google_norm)
    flags: list[dict[str, Any]] = []

    for (platform, campaign, ad_id, ad_name), g in daily.groupby(
        ["platform", "campaign_name", "ad_id", "ad_name"], sort=False
    ):
        g = g.sort_values("date").reset_index(drop=True)
        if len(g) <= min_steps:
            continue

        usable = g["impressions"] >= min_impressions_per_day
        ctr = g["ctr"].astype(float)
        cpa = g["cpa_eur"].astype(float)

        for start in range(0, len(g) - min_steps):
            window = slice(start, start + min_steps + 1)
            if not usable.iloc[window].all():
                continue
            sub_ctr = ctr.iloc[window]
            sub_cpa = cpa.iloc[window]
            if sub_ctr.isna().any() or sub_cpa.isna().any():
                continue

            ctr_falls = all(sub_ctr.iloc[j] > sub_ctr.iloc[j + 1] for j in range(min_steps))
            cpa_rises = all(sub_cpa.iloc[j] < sub_cpa.iloc[j + 1] for j in range(min_steps))
            if not (ctr_falls and cpa_rises):
                continue

            first_d = g["date"].iloc[window.start]
            last_d = g["date"].iloc[window.stop - 1]
            flags.append(
                {
                    "decision": f"Pause or refresh creative '{ad_name}'",
                    "severity": "medium",
                    "platform": platform,
                    "campaign_name": campaign,
                    "creative_id": ad_id,
                    "creative_name": ad_name,
                    "window_start": first_d.strftime("%Y-%m-%d"),
                    "window_end": last_d.strftime("%Y-%m-%d"),
                    "ctr_trend": [float(x) for x in sub_ctr],
                    "cpa_eur_trend": [float(x) for x in sub_cpa],
                }
            )
            break

    return flags


def run_all_alerts(
    unified_daily: pd.DataFrame,
    meta_norm: pd.DataFrame,
    google_norm: pd.DataFrame,
    clevertap_events: pd.DataFrame,
) -> AlertBundle:
    return AlertBundle(
        go_dark=detect_go_dark_campaigns(unified_daily),
        push_attribution=analyze_push_to_purchase(clevertap_events),
        creative_fatigue=analyze_creative_fatigue(meta_norm, google_norm),
    )
