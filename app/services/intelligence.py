from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.analytics import DailyChannelMetric


def build_channel_insights(db: Session, account_id: UUID) -> list[str]:
    # The ingestion query intentionally ends two days before today because
    # YouTube Analytics data has processing latency.
    report_end = date.today() - timedelta(days=2)
    recent_start = report_end - timedelta(days=6)
    previous_end = recent_start - timedelta(days=1)
    previous_start = previous_end - timedelta(days=6)

    rows = db.scalars(
        select(DailyChannelMetric).where(
            DailyChannelMetric.connected_account_id == account_id,
            DailyChannelMetric.metric_date >= previous_start,
            DailyChannelMetric.metric_date <= report_end,
        )
    ).all()

    recent = [row for row in rows if recent_start <= row.metric_date <= report_end]
    previous = [row for row in rows if previous_start <= row.metric_date <= previous_end]
    recent_coverage = len({row.metric_date for row in recent})
    previous_coverage = len({row.metric_date for row in previous})

    if recent_coverage < 7:
        return [
            (
                "There is not enough daily analytics to identify a reliable seven-day trend: "
                + str(recent_coverage)
                + " of 7 dates have returned records for "
                + recent_start.isoformat()
                + " through "
                + report_end.isoformat()
                + "."
            ),
            "Missing dates are not assumed to represent zero activity.",
        ]

    current_views = sum(row.views for row in recent)
    net_subscribers = sum(row.subscribers_gained - row.subscribers_lost for row in recent)

    if previous_coverage == 7:
        prior_views = sum(row.views for row in previous)
        if prior_views:
            change = (current_views - prior_views) / prior_views * 100
            direction = "increased" if change >= 0 else "decreased"
            view_finding = (
                "Views "
                + direction
                + " by "
                + str(round(abs(change), 1))
                + "% over the latest 7 complete reporting days compared with the previous 7 days."
            )
        else:
            view_finding = (
                "The latest 7 complete reporting days generated "
                + str(current_views)
                + " views; the previous period has no views to calculate a percentage change."
            )
    else:
        view_finding = (
            "The latest 7 complete reporting days generated "
            + str(current_views)
            + " views. A comparison is withheld because the previous period has records for "
            + str(previous_coverage)
            + " of 7 dates."
        )

    return [
        view_finding,
        "Net subscribers over the latest 7 complete reporting days: " + str(net_subscribers) + ".",
        "These are observed changes, not proof of what caused them.",
    ]
