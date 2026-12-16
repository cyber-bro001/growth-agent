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


def _add_metric(db_session, account, metric_date, views=100):
    db_session.add(
        DailyChannelMetric(
            connected_account_id=account.id,
            metric_date=metric_date,
            views=views,
            subscribers_gained=3,
            subscribers_lost=1,
            estimated_minutes_watched=10.0,
            average_view_duration_seconds=30.0,
        )
    )


def test_insights_compare_two_complete_seven_day_reporting_periods(db_session):
    account = _create_account(db_session)
    report_end = date.today() - timedelta(days=2)

    for offset in range(14):
        metric_date = report_end - timedelta(days=offset)
        views = 200 if offset < 7 else 100
        _add_metric(db_session, account, metric_date, views)
    db_session.commit()

    findings = build_channel_insights(db_session, account.id)

    assert "increased by 100.0%" in findings[0]
    assert "Net subscribers over the latest 7 complete reporting days: 14." in findings[1]
    assert "not proof of what caused them" in findings[2]


def test_insights_withhold_trend_when_recent_period_has_missing_dates(db_session):
    account = _create_account(db_session)
    report_end = date.today() - timedelta(days=2)

    # Only five of the seven dates in the latest reporting period are present.
    for offset in range(5):
        _add_metric(db_session, account, report_end - timedelta(days=offset))
    db_session.commit()

    findings = build_channel_insights(db_session, account.id)

    assert "5 of 7 dates" in findings[0]
    assert "not enough daily analytics" in findings[0]
    assert "not assumed to represent zero activity" in findings[1]


def test_insights_withhold_comparison_when_previous_period_is_incomplete(db_session):
    account = _create_account(db_session)
    report_end = date.today() - timedelta(days=2)

    for offset in range(7):
        _add_metric(db_session, account, report_end - timedelta(days=offset), 200)
    # Only five dates are available in the previous period.
    for offset in range(9, 14):
        _add_metric(db_session, account, report_end - timedelta(days=offset), 100)
    db_session.commit()

    findings = build_channel_insights(db_session, account.id)

    assert "generated 1400 views" in findings[0]
    assert "comparison is withheld" in findings[0]
    assert "5 of 7 dates" in findings[0]


def test_insights_explain_when_no_recent_data_exists(db_session):
    findings = build_channel_insights(db_session, uuid.uuid4())

    assert len(findings) == 2
    assert "not enough daily analytics" in findings[0]
    assert "0 of 7 dates" in findings[0]
