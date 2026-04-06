from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import pandas as pd


@dataclass
class InsightBundle:
    """Scale / anomaly signals for Slack and JSON export."""

    executive_summary: dict[str, Any] = field(default_factory=dict)
    scale_candidates: list[dict[str, Any]] = field(default_factory=list)
    anomalies: list[dict[str, Any]] = field(default_factory=list)


def _split_recent_weeks(unified: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    if unified.empty or "date" not in unified.columns:
        return unified.iloc[0:0], unified.iloc[0:0]
    mx = unified["date"].max()
    if pd.isna(mx):
        return unified.iloc[0:0], unified.iloc[0:0]
    w1 = unified[unified["date"] > mx - pd.Timedelta(days=7)]
    w0 = unified[
        (unified["date"] <= mx - pd.Timedelta(days=7))
        & (unified["date"] > mx - pd.Timedelta(days=14))
    ]
    return w0, w1


def build_executive_summary(unified: pd.DataFrame) -> dict[str, Any]:
    if unified.empty:
        return {"headline": "No unified rows in range.", "platform_spend_eur": {}}

    w0, w1 = _split_recent_weeks(unified)
    mx = unified["date"].max()
    mn = unified["date"].min()

    def plat_spend(df: pd.DataFrame) -> dict[str, float]:
        if df.empty:
            return {}
        return df.groupby("platform")["total_spend_eur"].sum().astype(float).to_dict()

    cur = plat_spend(w1 if not w1.empty else unified)
    prev = plat_spend(w0)

    wow: dict[str, Any] = {}
    for p in set(cur) | set(prev):
        a, b = cur.get(p, 0.0), prev.get(p, 0.0)
        if b > 0:
            wow[p] = round((a - b) / b, 3)
        elif a > 0:
            wow[p] = None

    total_cur = sum(cur.values())
    total_prev = sum(prev.values())
    total_wow = round((total_cur - total_prev) / total_prev, 3) if total_prev > 0 else None

    return {
        "period_start": mn.strftime("%Y-%m-%d"),
        "period_end": mx.strftime("%Y-%m-%d"),
        "total_spend_eur_recent_7d": round(total_cur, 2) if not w1.empty else round(
            float(unified["total_spend_eur"].sum()), 2
        ),
        "platform_spend_eur_recent_7d": {k: round(v, 2) for k, v in cur.items()},
        "wow_spend_change_ratio": {"by_platform": wow, "total": total_wow},
    }


def detect_anomalies(unified: pd.DataFrame) -> list[dict[str, Any]]:
    """Lightweight WoW and mix-shift flags (not statistical tests)."""
    flags: list[dict[str, Any]] = []
    w0, w1 = _split_recent_weeks(unified)
    if w0.empty or w1.empty:
        return flags

    def plat_spend(df: pd.DataFrame) -> dict[str, float]:
        return df.groupby("platform")["total_spend_eur"].sum().astype(float).to_dict()

    cur, prev = plat_spend(w1), plat_spend(w0)
    for p in set(cur) | set(prev):
        a, b = cur.get(p, 0.0), prev.get(p, 0.0)
        if b <= 0:
            continue
        ch = (a - b) / b
        if abs(ch) >= 0.35:
            flags.append(
                {
                    "decision": f"Review {p}: spend moved ~{ch:+.0%} vs prior week",
                    "severity": "medium",
                    "type": "wow_spend_shift",
                    "platform": p,
                    "current_7d_spend_eur": round(a, 2),
                    "prior_7d_spend_eur": round(b, 2),
                    "change_ratio": round(ch, 3),
                }
            )

    tot_c = sum(cur.values())
    tot_p = sum(prev.values())
    if tot_p > 0:
        meta_share_c = cur.get("meta", 0) / tot_c if tot_c else 0
        meta_share_p = prev.get("meta", 0) / tot_p
        if tot_c > 100 and abs(meta_share_c - meta_share_p) >= 0.12:
            flags.append(
                {
                    "decision": "Meta vs Google mix shifted materially week over week",
                    "severity": "low",
                    "type": "platform_mix_shift",
                    "meta_share_recent": round(meta_share_c, 3),
                    "meta_share_prior": round(meta_share_p, 3),
                }
            )

    return flags


def suggest_scale_candidates(unified: pd.DataFrame, *, top_n: int = 5) -> list[dict[str, Any]]:
    """
    Heuristic 'consider scaling': strong results, reasonable CPA vs peers, recent activity.
    """
    w0, w1 = _split_recent_weeks(unified)
    base = w1 if not w1.empty else unified
    if base.empty:
        return []

    g = (
        base.groupby(["platform", "campaign_name"], as_index=False)
        .agg(
            spend=("total_spend_eur", "sum"),
            results=("results", "sum"),
            impressions=("impressions", "sum"),
        )
        .query("results > 5 and spend >= 20")
    )
    if g.empty:
        return []

    g["cpa"] = g["spend"] / g["results"].replace(0, float("nan"))
    med = float(g["cpa"].median())
    if med <= 0 or pd.isna(med):
        return []

    good = g[g["cpa"] <= med * 1.15].copy()
    good = good.sort_values(["results", "spend"], ascending=[False, False]).head(top_n)

    prev_map: dict[tuple[str, str], float] = {}
    if not w0.empty:
        p0 = w0.groupby(["platform", "campaign_name"])["results"].sum()
        for k, v in p0.items():
            prev_map[(k[0], k[1])] = float(v)

    out: list[dict[str, Any]] = []
    for _, row in good.iterrows():
        key = (row["platform"], row["campaign_name"])
        pr = prev_map.get(key)
        momentum = None
        if pr is not None and pr > 0:
            momentum = round((float(row["results"]) - pr) / pr, 3)
        out.append(
            {
                "decision": f"Consider scaling {row['campaign_name']} ({row['platform']})",
                "severity": "low",
                "platform": row["platform"],
                "campaign_name": row["campaign_name"],
                "recent_7d_results": int(row["results"]),
                "recent_7d_spend_eur": round(float(row["spend"]), 2),
                "cpa_eur": round(float(row["cpa"]), 3),
                "peer_median_cpa_eur": round(med, 3),
                "wow_results_change_ratio": momentum,
            }
        )
    return out


def run_all_insights(unified: pd.DataFrame) -> InsightBundle:
    return InsightBundle(
        executive_summary=build_executive_summary(unified),
        scale_candidates=suggest_scale_candidates(unified),
        anomalies=detect_anomalies(unified),
    )
