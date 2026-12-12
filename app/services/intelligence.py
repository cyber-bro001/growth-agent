from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.analytics import DailyChannelMetric


def build_channel_insights(db: Session, account_id: UUID) -> list[str]:
    today = date.today()
    recent_start = today - timedelta(days=7)
    previous_start = today - timedelta(days=14)
    rows = db.scalars(
        select(DailyChannelMetric).where(
            DailyChannelMetric.connected_account_id == account_id,
            DailyChannelMetric.metric_date >= previous_start,
            DailyChannelMetric.metric_date < today,
        )
    ).all()

    recent = [row for row in rows if row.metric_date >= recent_start]
    previous = [row for row in rows if row.metric_date < recent_start]
    if not recent:
        return [
            "There is not enough daily analytics yet to identify a trend.",
            "Connect your channel and try again after YouTube has processed recent data.",
        ]

    current_views = sum(row.views for row in recent)
    prior_views = sum(row.views for row in previous)
    net_subscribers = sum(row.subscribers_gained - row.subscribers_lost for row in recent)

    if prior_views:
        change = (current_views - prior_views) / prior_views * 100
        direction = "increased" if change >= 0 else "decreased"
        view_finding = (
            "Views " + direction + " by " + str(round(abs(change), 1))
            + "% over the last 7 days compared with the previous 7 days."
        )
    else:
        view_finding = (
            "The last 7 days generated " + str(current_views)
            + " views; there is not enough previous-period data for comparison."
        )

    return [
        view_finding,
        "Net subscribers over the last 7 days: " + str(net_subscribers) + ".",
        "These are observed changes, not proof of what caused them.",
    ]
