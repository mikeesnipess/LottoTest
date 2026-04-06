from __future__ import annotations

from typing import Any

from marketing_pipeline.analytics.alerts import AlertBundle
from marketing_pipeline.analytics.insights import InsightBundle


def _slack_escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _section_mrkdwn(text: str) -> dict[str, Any]:
    return {"type": "section", "text": {"type": "mrkdwn", "text": text}}


def _divider() -> dict[str, Any]:
    return {"type": "divider"}


def build_slack_webhook_payload(
    bundle: AlertBundle,
    insights: InsightBundle,
    *,
    title: str = "Weekly marketing pulse",
    quality_warnings: list[str] | None = None,
    go_dark_limit: int = 8,
    fatigue_limit: int = 8,
    scale_limit: int = 6,
    anomaly_limit: int = 6,
) -> dict[str, Any]:
    """
    Payload for Slack Incoming Webhooks (use text fallback + blocks).
    """
    blocks: list[dict[str, Any]] = [
        {
            "type": "header",
            "text": {"type": "plain_text", "text": title, "emoji": True},
        },
    ]

    qw = quality_warnings or []
    if qw:
        blocks.append(
            _section_mrkdwn(
                ":warning: *Data quality*\n"
                + "\n".join(f"• {_slack_escape(w)}" for w in qw[:8])
                + ("\n_…truncated_" if len(qw) > 8 else "")
            )
        )
        blocks.append(_divider())

    es = insights.executive_summary
    plat = es.get("platform_spend_eur_recent_7d") or {}
    plat_s = ", ".join(f"{k} €{v:,.0f}" for k, v in sorted(plat.items())) or "n/a"
    wow = es.get("wow_spend_change_ratio") or {}
    tw = wow.get("total")
    tw_s = f"{tw:+.0%}" if tw is not None else "n/a (no prior week)"
    lines = [
        f"*Reporting window:* {es.get('period_start', '?')} → {es.get('period_end', '?')}",
        f"*Last 7d spend (approx):* €{es.get('total_spend_eur_recent_7d', 0):,.0f}",
        f"*By platform:* {plat_s}",
        f"*WoW total spend change:* {tw_s}",
    ]
    blocks.append(_section_mrkdwn("\n".join(lines)))
    blocks.append(_divider())

    blocks.append(_section_mrkdwn("*Decisions — delivery*"))
    if not bundle.go_dark:
        blocks.append(_section_mrkdwn("_No go-dark flags in this extract._"))
    else:
        for a in bundle.go_dark[:go_dark_limit]:
            blocks.append(
                _section_mrkdwn(
                    f"• *{a.get('platform', '')}* — `{a.get('campaign_name', '')}` "
                    f"({a.get('date', '')}): spend €{a.get('total_spend_eur', 0):.2f}, "
                    f"prior day €{a.get('prior_day_spend_eur', 0):.2f}\n"
                    f"  _{_slack_escape(str(a.get('decision', '')))}_"
                )
            )
        more = len(bundle.go_dark) - go_dark_limit
        if more > 0:
            blocks.append(_section_mrkdwn(f"_…{more} more go-dark row(s) not shown (see JSON export)._"))
    blocks.append(_divider())

    blocks.append(_section_mrkdwn("*Decisions — creatives (fatigue)*"))
    if not bundle.creative_fatigue:
        blocks.append(_section_mrkdwn("_No fatigue pattern flags._"))
    else:
        for a in bundle.creative_fatigue[:fatigue_limit]:
            blocks.append(
                _section_mrkdwn(
                    f"• *{a.get('platform', '')}* — `{a.get('creative_name', '')}` "
                    f"({a.get('window_start', '')}→{a.get('window_end', '')})\n"
                    f"  _{_slack_escape(str(a.get('decision', '')))}_"
                )
            )
        more = len(bundle.creative_fatigue) - fatigue_limit
        if more > 0:
            blocks.append(
                _section_mrkdwn(f"_…{more} more fatigue flag(s) not shown (see JSON export)._")
            )
    blocks.append(_divider())

    pa = bundle.push_attribution or {}
    blocks.append(_section_mrkdwn("*Push → purchase (correlation, not causal lift)*"))
    blocks.append(
        _section_mrkdwn(
            f"• {pa.get('decision_summary', 'No push cohort.')}\n"
            f"• Median time to purchase: "
            f"{pa.get('median_hours_to_purchase', 'n/a')} h "
            f"({pa.get('median_days_to_purchase', 'n/a')} days)"
        )
    )
    blocks.append(_divider())

    blocks.append(_section_mrkdwn("*Consider scaling*"))
    if not insights.scale_candidates:
        blocks.append(_section_mrkdwn("_No scale suggestions from heuristics._"))
    else:
        for s in insights.scale_candidates[:scale_limit]:
            wr = s.get("wow_results_change_ratio")
            wr_s = f", WoW results {wr:+.0%}" if wr is not None else ""
            blocks.append(
                _section_mrkdwn(
                    f"• `{s.get('campaign_name', '')}` ({s.get('platform', '')}): "
                    f"{s.get('recent_7d_results', 0)} results, "
                    f"CPA €{s.get('cpa_eur', 0):.2f}{wr_s}\n"
                    f"  _{_slack_escape(str(s.get('decision', '')))}_"
                )
            )
        more = len(insights.scale_candidates) - scale_limit
        if more > 0:
            blocks.append(_section_mrkdwn(f"_…{more} more scale hint(s) not shown._"))
    blocks.append(_divider())

    blocks.append(_section_mrkdwn("*Anomalies / watchlist*"))
    if not insights.anomalies:
        blocks.append(_section_mrkdwn("_No anomaly heuristics fired._"))
    else:
        for x in insights.anomalies[:anomaly_limit]:
            blocks.append(
                _section_mrkdwn(f"• _{_slack_escape(str(x.get('decision', '')))}_")
            )
        more = len(insights.anomalies) - anomaly_limit
        if more > 0:
            blocks.append(_section_mrkdwn(f"_…{more} more anomaly(s) not shown._"))

    fallback = (
        f"{title} | go-dark {len(bundle.go_dark)} | fatigue {len(bundle.creative_fatigue)}"
    )
    return {"text": fallback, "blocks": blocks[:49]}
