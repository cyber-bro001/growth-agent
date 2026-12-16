from datetime import date, timedelta
import uuid

from app.models.analytics import DailyChannelMetric
from app.models.identity import User
from app.models.social import ConnectedAccount
from app.services.intelligence import build_channel_insights


def _create_account(db_session):
    account = ConnectedAccount(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        platform="youtube",
        platform_account_id="yt-channel-" + uuid.uuid4().hex,
        account_name="Test channel",
    )
    db_session.add(User(id=account.user_id, status="active"))
    db_session.add(account)
    db_session.flush()
    return account


def _add_metric(
    db_session,
    account,
    metric_date,
    views=100,
    average_duration=30.0,
    watch_minutes=10.0,
    gained=3,
    lost=1,
):
    db_session.add(
        DailyChannelMetric(
            connected_account_id=account.id,
            metric_date=metric_date,
            views=views,
            subscribers_gained=gained,
            subscribers_lost=lost,
            estimated_minutes_watched=watch_minutes,
            average_view_duration_seconds=average_duration,
        )
    )


def test_insights_report_reach_viewing_depth_and_subscriber_outcomes(db_session):
    account = _create_account(db_session)
    report_end = date.today() - timedelta(days=2)

    for offset in range(14):
        metric_date = report_end - timedelta(days=offset)
        views = 200 if offset < 7 else 100
        _add_metric(db_session, account, metric_date, views=views)
    db_session.commit()

    findings = build_channel_insights(db_session, account.id)

    assert "Views increased by 100.0%" in findings[0]
    assert "1,400 vs 700" in findings[0]
    assert "average view duration was 30s" in findings[1]
    assert "70.0 minutes" in findings[1]
    assert "21 gained, 7 lost, net change +14" in findings[2]
    assert "10.0 vs 20.0 previously" in findings[2]
    assert "not proof of what caused" in findings[3]


def test_average_view_duration_is_weighted_by_views(db_session):
    account = _create_account(db_session)
    report_end = date.today() - timedelta(days=2)

    for offset in range(7):
        _add_metric(
            db_session,
            account,
            report_end - timedelta(days=offset),
            views=100 if offset == 0 else 0,
            average_duration=60.0 if offset == 0 else 10.0,
            watch_minutes=10.0,
        )
    for offset in range(7, 14):
        _add_metric(db_session, account, report_end - timedelta(days=offset))
    db_session.commit()

    findings = build_channel_insights(db_session, account.id)

    assert "average view duration was 1m 0s" in findings[1]


def test_insights_withhold_trend_when_recent_period_has_missing_dates(db_session):
    account = _create_account(db_session)
    report_end = date.today() - timedelta(days=2)

    for offset in range(5):
        _add_metric(db_session, account, report_end - timedelta(days=offset))
    db_session.commit()

    findings = build_channel_insights(db_session, account.id)

    assert len(findings) == 2
    assert "5 of 7 dates" in findings[0]
    assert "not enough daily analytics" in findings[0]
    assert "not assumed to represent zero activity" in findings[1]


def test_insights_report_current_metrics_but_withhold_comparison_when_previous_period_is_incomplete(
    db_session,
):
    account = _create_account(db_session)
    report_end = date.today() - timedelta(days=2)

    for offset in range(7):
        _add_metric(db_session, account, report_end - timedelta(days=offset), views=200)
    for offset in range(9, 14):
        _add_metric(db_session, account, report_end - timedelta(days=offset), views=100)
    db_session.commit()

    findings = build_channel_insights(db_session, account.id)

    assert "1,400 views" in findings[0]
    assert "5 of 7 dates" in findings[0]
    assert "average view duration was 30s" in findings[1]
    assert "net change +14" in findings[2]
    assert "Missing dates are not assumed" in findings[3]


def test_insights_explain_when_no_recent_data_exists(db_session):
    findings = build_channel_insights(db_session, uuid.uuid4())

    assert len(findings) == 2
    assert "not enough daily analytics" in findings[0]
    assert "0 of 7 dates" in findings[0]
