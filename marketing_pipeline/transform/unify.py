from __future__ import annotations

import pandas as pd

from marketing_pipeline.utils import parse_euro_series, parse_numeric_series, parse_percent_series


def normalize_meta_ads(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    df["date"] = pd.to_datetime(df["Reporting starts"], errors="coerce").dt.normalize()
    df["campaign_name"] = df["Campaign name"].astype(str)
    df["total_spend_eur"] = parse_numeric_series(df["Amount spent (EUR)"])
    df["impressions"] = parse_numeric_series(df["Impressions"])
    df["clicks"] = parse_numeric_series(df["Link clicks"])
    df["results"] = parse_numeric_series(df["Results"])
    df["ctr"] = parse_percent_series(df["CTR (link click-through rate)"])
    df["campaign_status_raw"] = df["Delivery"].astype(str)
    df["ad_name"] = df["Ad name"].astype(str)
    df["ad_id"] = df["Ad ID"].astype(str)
    df["platform"] = "meta"
    return df


def normalize_google_ads(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    df["date"] = pd.to_datetime(df["Day"], errors="coerce").dt.normalize()
    df["campaign_name"] = df["Campaign"].astype(str)
    df["total_spend_eur"] = parse_euro_series(df["Cost"])
    df["impressions"] = parse_numeric_series(df["Impressions"])
    df["clicks"] = parse_numeric_series(df["Clicks"])
    df["results"] = parse_numeric_series(df["Conversions"])
    df["ctr"] = parse_percent_series(df["CTR"])
    df["campaign_status_raw"] = df["Campaign status"].astype(str)
    df["ad_name"] = df["Ad group"].astype(str)
    df["ad_id"] = df["Ad group"].astype(str) + "::" + df["Campaign"].astype(str)
    df["platform"] = "google"
    return df


def build_unified_campaign_daily(
    meta_norm: pd.DataFrame,
    google_norm: pd.DataFrame,
) -> pd.DataFrame:
    """
    One row per (date, platform, campaign) with summed delivery metrics.
    """
    pieces = []
    for part in (meta_norm, google_norm):
        g = (
            part.groupby(["date", "platform", "campaign_name"], dropna=False)
            .agg(
                total_spend_eur=("total_spend_eur", "sum"),
                impressions=("impressions", "sum"),
                clicks=("clicks", "sum"),
                results=("results", "sum"),
            )
            .reset_index()
        )
        status = (
            part.groupby(["date", "platform", "campaign_name"], dropna=False)["campaign_status_raw"]
            .agg(lambda s: s.dropna().mode().iloc[0] if len(s.dropna().mode()) else "")
            .reset_index(name="campaign_status_raw")
        )
        g = g.merge(status, on=["date", "platform", "campaign_name"], how="left")
        pieces.append(g)

    out = pd.concat(pieces, ignore_index=True)
    out["ctr"] = out["clicks"] / out["impressions"].replace(0, float("nan"))
    out["cpa_eur"] = out["total_spend_eur"] / out["results"].replace(0, float("nan"))
    return out.sort_values(["date", "platform", "campaign_name"]).reset_index(drop=True)


def build_creative_daily(meta_norm: pd.DataFrame, google_norm: pd.DataFrame) -> pd.DataFrame:
    """Ad-level (Meta) and ad-group-level (Google) daily series for fatigue detection."""
    meta_c = (
        meta_norm.groupby(["date", "platform", "campaign_name", "ad_id", "ad_name"], dropna=False)
        .agg(
            total_spend_eur=("total_spend_eur", "sum"),
            impressions=("impressions", "sum"),
            clicks=("clicks", "sum"),
            results=("results", "sum"),
        )
        .reset_index()
    )
    google_c = (
        google_norm.groupby(["date", "platform", "campaign_name", "ad_id", "ad_name"], dropna=False)
        .agg(
            total_spend_eur=("total_spend_eur", "sum"),
            impressions=("impressions", "sum"),
            clicks=("clicks", "sum"),
            results=("results", "sum"),
        )
        .reset_index()
    )
    out = pd.concat([meta_c, google_c], ignore_index=True)
    out["ctr"] = out["clicks"] / out["impressions"].replace(0, float("nan"))
    out["cpa_eur"] = out["total_spend_eur"] / out["results"].replace(0, float("nan"))
    return out.sort_values(["platform", "campaign_name", "ad_id", "date"]).reset_index(drop=True)
