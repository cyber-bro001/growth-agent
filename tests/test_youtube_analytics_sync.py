from datetime import datetime, timedelta, timezone
import uuid

import httpx
import pytest
from sqlalchemy import func, select

from app.models.analytics import ChannelSnapshot, DailyChannelMetric
from app.models.identity import User
from app.models.social import ConnectedAccount, OAuthCredential
from app.services import youtube as youtube_service


def _connected_account(db_session):
    user = User(id=uuid.uuid4(), status="active")
    account = ConnectedAccount(
        id=uuid.uuid4(),
        user_id=user.id,
        platform="youtube",
        platform_account_id="youtube-channel-test",
        account_name="Test channel",
    )
    credential = OAuthCredential(
        account_id=account.id,
        access_token_ciphertext="encrypted-access-token",
        refresh_token_ciphertext=None,
        token_expires_at=datetime.now(timezone.utc) + timedelta(hours=1),
        scopes=[],
    )
    db_session.add_all([user, account, credential])
    db_session.commit()
    return account


def test_channel_sync_persists_overview_without_calling_analytics(db_session, monkeypatch):
    account = _connected_account(db_session)
    monkeypatch.setattr(youtube_service, "decrypt_token", lambda token: "test-access-token")
    monkeypatch.setattr(
        youtube_service,
        "get_channel",
        lambda token: {
            "snippet": {"title": "Test channel"},
            "statistics": {"subscriberCount": "12", "viewCount": "345", "videoCount": "4"},
        },
    )
    monkeypatch.setattr(
        youtube_service,
        "get_daily_analytics",
        lambda token: (_ for _ in ()).throw(AssertionError("Analytics must not run for overview")),
    )

    youtube_service.sync_youtube_channel(db_session, account)

    snapshot = db_session.scalar(select(ChannelSnapshot))
    assert snapshot is not None
    assert snapshot.channel_name == "Test channel"
    assert snapshot.subscriber_count == 12
    assert snapshot.total_view_count == 345
    assert snapshot.video_count == 4


def test_successful_empty_analytics_report_is_a_successful_sync(db_session, monkeypatch):
    account = _connected_account(db_session)
    monkeypatch.setattr(youtube_service, "decrypt_token", lambda token: "test-access-token")
    monkeypatch.setattr(
        youtube_service,
        "get_channel",
        lambda token: {
            "snippet": {"title": "Test channel"},
            "statistics": {"subscriberCount": "12", "viewCount": "345", "videoCount": "4"},
        },
    )
    monkeypatch.setattr(youtube_service, "get_daily_analytics", lambda token: [])

    youtube_service.sync_youtube_analytics(db_session, account)

    snapshot_count = db_session.scalar(select(func.count()).select_from(ChannelSnapshot))
    metric_count = db_session.scalar(select(func.count()).select_from(DailyChannelMetric))
    assert snapshot_count == 1
    assert metric_count == 0


def test_analytics_http_failure_preserves_channel_snapshot(db_session, monkeypatch):
    account = _connected_account(db_session)
    monkeypatch.setattr(youtube_service, "decrypt_token", lambda token: "test-access-token")
    monkeypatch.setattr(
        youtube_service,
        "get_channel",
        lambda token: {
            "snippet": {"title": "Test channel"},
            "statistics": {"subscriberCount": "12", "viewCount": "345", "videoCount": "4"},
        },
    )
    request = httpx.Request("GET", "https://youtubeanalytics.googleapis.com/v2/reports")
    response = httpx.Response(403, request=request)
    error = httpx.HTTPStatusError("forbidden", request=request, response=response)
    monkeypatch.setattr(
        youtube_service,
        "get_daily_analytics",
        lambda token: (_ for _ in ()).throw(error),
    )

    with pytest.raises(httpx.HTTPStatusError):
        youtube_service.sync_youtube_analytics(db_session, account)

    snapshot_count = db_session.scalar(select(func.count()).select_from(ChannelSnapshot))
    metric_count = db_session.scalar(select(func.count()).select_from(DailyChannelMetric))
    assert snapshot_count == 1
    assert metric_count == 0


def test_analytics_report_request_logs_safe_failure_context(monkeypatch, caplog):
    from app.integrations import youtube as youtube_integration

    request = httpx.Request("GET", "https://youtubeanalytics.googleapis.com/v2/reports")
    response = httpx.Response(403, request=request)
    monkeypatch.setattr(youtube_integration.httpx, "get", lambda *args, **kwargs: response)

    with caplog.at_level("WARNING", logger="app.integrations.youtube"):
        with pytest.raises(httpx.HTTPStatusError):
            youtube_integration.get_daily_analytics("do-not-log-this-token")

    assert "HTTP 403" in caplog.text
    assert "do-not-log-this-token" not in caplog.text
    assert "report window" in caplog.text
