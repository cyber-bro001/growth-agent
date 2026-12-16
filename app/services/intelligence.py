from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.analytics import DailyChannelMetric


def _weighted_average_duration(rows: list[DailyChannelMetric]) -> float | None:
    total_views = sum(row.views for row in rows)
    if total_views <= 0:
        return None
    return sum(row.average_view_duration_seconds * row.views for row in rows) / total_views


def _format_duration(seconds: float | None) -> str:
    if seconds is None:
        return "not available"
    total_seconds = max(0, round(seconds))
    minutes, remaining_seconds = divmod(total_seconds, 60)
    if minutes:
        return f"{minutes}m {remaining_seconds}s"
    return f"{remaining_seconds}s"


def _change_description(current: float, previous: float, unit: str = "%") -> str:
    if previous == 0:
        return "no comparison available because the previous period was zero"
    change = (current - previous) / previous * 100
    direction = "increased" if change >= 0 else "decreased"
    return f"{direction} by {abs(change):.1f}{unit}"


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
    current_watch_minutes = sum(row.estimated_minutes_watched for row in recent)
    current_average_duration = _weighted_average_duration(recent)
    current_gained = sum(row.subscribers_gained for row in recent)
    current_lost = sum(row.subscribers_lost for row in recent)
    current_net = current_gained - current_lost
    current_subscriber_rate = (
        current_net / current_views * 1000 if current_views > 0 else None
    )

    if previous_coverage < 7:
        return [
            (
                f"Reach: {current_views:,} views in the latest 7 complete reporting days. "
                f"Comparison withheld because the previous period has records for "
                f"{previous_coverage} of 7 dates."
            ),
            (
                f"Viewing depth: average view duration was "
                f"{_format_duration(current_average_duration)}; total watch time was "
                f"{current_watch_minutes:.1f} minutes."
            ),
            (
                f"Subscriber outcome: {current_gained} gained, {current_lost} lost, "
                f"net change {current_net:+d}."
            ),
            "Missing dates are not assumed to represent zero activity.",
        ]

    previous_views = sum(row.views for row in previous)
    previous_watch_minutes = sum(row.estimated_minutes_watched for row in previous)
    previous_average_duration = _weighted_average_duration(previous)
    previous_gained = sum(row.subscribers_gained for row in previous)
    previous_lost = sum(row.subscribers_lost for row in previous)
    previous_net = previous_gained - previous_lost
    previous_subscriber_rate = (
        previous_net / previous_views * 1000 if previous_views > 0 else None
    )

    if previous_views > 0:
        view_change = (current_views - previous_views) / previous_views * 100
        direction = "increased" if view_change >= 0 else "decreased"
        reach_finding = (
            f"Reach: Views {direction} by {abs(view_change):.1f}% "
            f"({current_views:,} vs {previous_views:,}) over the latest 7 complete "
            "reporting days."
        )
    else:
        reach_finding = (
            f"Reach: {current_views:,} views in the latest 7 complete reporting days; "
            "the previous period had zero views, so a percentage comparison is unavailable."
        )

    duration_comparison = (
        _change_description(current_average_duration, previous_average_duration)
        if current_average_duration is not None and previous_average_duration is not None
        else "comparison unavailable because one period had no views"
    )
    watch_comparison = _change_description(current_watch_minutes, previous_watch_minutes)
    viewing_finding = (
        f"Viewing depth: average view duration was {_format_duration(current_average_duration)} "
        f"({duration_comparison}); total watch time was {current_watch_minutes:.1f} minutes "
        f"({watch_comparison} vs {previous_watch_minutes:.1f} minutes)."
    )

    subscriber_finding = (
        f"Subscriber outcome: {current_gained} gained, {current_lost} lost, "
        f"net change {current_net:+d}."
    )
    if current_subscriber_rate is not None:
        subscriber_finding += (
            f" Net change per 1,000 views: {current_subscriber_rate:.1f}"
        )
        if previous_subscriber_rate is not None:
            subscriber_finding += f" vs {previous_subscriber_rate:.1f} previously"
        subscriber_finding += "."
    else:
        subscriber_finding += " A per-view rate is unavailable because there were no views."

    if (
        current_average_duration is not None
        and previous_average_duration is not None
        and current_views > previous_views
        and current_average_duration < previous_average_duration
    ):
        interpretation = (
            "Interpretation: reach rose while average viewing time fell. "
            "Review recent uploads and traffic sources; these channel-level totals "
            "cannot identify which content caused the pattern."
        )
    elif (
        current_average_duration is not None
        and previous_average_duration is not None
        and current_views < previous_views
        and current_average_duration > previous_average_duration
    ):
        interpretation = (
            "Interpretation: reach fell while average viewing time rose. "
            "Review discovery and traffic sources; these channel-level totals "
            "cannot identify which content caused the pattern."
        )
    else:
        interpretation = (
            "Interpretation: these are channel-level performance signals, not proof "
            "of what caused the changes. Use video-level and traffic-source reports "
            "to investigate specific drivers."
        )

    return [reach_finding, viewing_finding, subscriber_finding, interpretation]
