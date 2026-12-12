from datetime import date, timedelta
import uuid

from app.models.analytics import DailyChannelMetric
from app.models.social import ConnectedAccount
from app.services.intelligence import build_channel_insights


def test_insights_compare_recent_seven_days_with_previous_seven(db_session):
    account = ConnectedAccount(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        platform="youtube",
        platform_account_id="yt-channel-1",
        account_name="Test channel",
    )
    # A real user row is required by the account foreign key.
    from app.models.identity import User
    user = User(id=account.user_id, status="active")
    db_session.add(user)
    db_session.add(account)
    today = date.today()

    for offset in range(1, 15):
        views = 200 if offset <= 7 else 100
        db_session.add(
            DailyChannelMetric(
                connected_account_id=account.id,
                metric_date=today - timedelta(days=offset),
                views=views,
                subscribers_gained=3,
                subscribers_lost=1,
                estimated_minutes_watched=10.0,
                average_view_duration_seconds=30.0,
            )
        )
    db_session.commit()

    findings = build_channel_insights(db_session, account.id)

    assert "increased by 100.0%" in findings[0]
    assert "Net subscribers over the last 7 days: 14." in findings[1]
    assert "not proof of what caused them" in findings[2]


def test_insights_explain_when_no_recent_data_exists(db_session):
    findings = build_channel_insights(db_session, uuid.uuid4())

    assert len(findings) == 2
    assert "not enough daily analytics" in findings[0]
