import hashlib
import logging
import secrets
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decrypt_token, encrypt_token
from app.integrations.youtube import (
    build_google_oauth_url,
    exchange_code,
    get_channel,
    get_daily_analytics,
    refresh_access_token,
)
from app.models.analytics import ChannelSnapshot, DailyChannelMetric
from app.models.identity import OAuthState
from app.models.social import ConnectedAccount, OAuthCredential

logger = logging.getLogger(__name__)


def create_youtube_authorization_url(db: Session, user_id: uuid.UUID) -> str:
    raw_state = secrets.token_urlsafe(32)
    db.add(
        OAuthState(
            id=uuid.uuid4(),
            user_id=user_id,
            state_hash=hashlib.sha256(raw_state.encode()).hexdigest(),
            expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
        )
    )
    db.commit()
    return build_google_oauth_url(raw_state)


def complete_youtube_oauth(db: Session, code: str, raw_state: str) -> str:
    state_hash = hashlib.sha256(raw_state.encode()).hexdigest()
    state_row = db.scalar(
        select(OAuthState).where(OAuthState.state_hash == state_hash).with_for_update()
    )
    now = datetime.now(timezone.utc)
    if state_row is None or state_row.consumed_at is not None or state_row.expires_at <= now:
        raise ValueError("This connection link expired or was already used. Send /connect again.")

    # Commit consumption before contacting Google so the same state cannot be replayed.
    state_row.consumed_at = now
    db.commit()

    token_data = exchange_code(code)
    access_token = token_data.get("access_token")
    if not access_token:
        raise RuntimeError("Google did not return an access token.")

    channel = get_channel(access_token)
    channel_id = str(channel["id"])
    channel_name = channel.get("snippet", {}).get("title", "YouTube channel")
    account = db.scalar(
        select(ConnectedAccount).where(
            ConnectedAccount.platform == "youtube",
            ConnectedAccount.platform_account_id == channel_id,
        )
    )
    if account is not None and account.user_id != state_row.user_id:
        raise ValueError("That YouTube channel is already connected to another Growth Agent account.")

    if account is None:
        account = ConnectedAccount(
            id=uuid.uuid4(),
            user_id=state_row.user_id,
            platform="youtube",
            platform_account_id=channel_id,
            account_name=channel_name,
        )
        db.add(account)
        db.flush()

    credential = db.get(OAuthCredential, account.id)
    if credential is None:
        credential = OAuthCredential(
            account_id=account.id,
            access_token_ciphertext=encrypt_token(access_token),
        )
        db.add(credential)
    else:
        credential.access_token_ciphertext = encrypt_token(access_token)

    refresh_token = token_data.get("refresh_token")
    if refresh_token:
        credential.refresh_token_ciphertext = encrypt_token(refresh_token)
    credential.token_expires_at = now + timedelta(seconds=int(token_data.get("expires_in", 3600)))
    credential.scopes = token_data.get("scope", "").split()

    statistics = channel.get("statistics", {})
    db.add(
        ChannelSnapshot(
            id=uuid.uuid4(),
            connected_account_id=account.id,
            channel_name=channel_name,
            subscriber_count=_int_or_none(statistics.get("subscriberCount")),
            total_view_count=_int_or_none(statistics.get("viewCount")),
            video_count=_int_or_none(statistics.get("videoCount")),
        )
    )
    db.commit()
    return channel_name


def sync_youtube_channel(db: Session, account: ConnectedAccount) -> None:
    """Refresh and persist channel-level statistics without requiring Analytics API access."""
    stage = "credential_lookup"
    try:
        credential = db.get(OAuthCredential, account.id)
        if credential is None:
            raise RuntimeError("No stored YouTube credentials.")

        now = datetime.now(timezone.utc)
        stage = "access_token_decryption"
        access_token = decrypt_token(credential.access_token_ciphertext)

        expires_at = credential.token_expires_at
        if expires_at is not None and expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)

        if expires_at is None or expires_at <= now + timedelta(minutes=2):
            if not credential.refresh_token_ciphertext:
                stage = "refresh_token_missing"
                raise RuntimeError("YouTube authorization has no refresh token. Please reconnect.")

            stage = "refresh_token_decryption"
            refresh_token = decrypt_token(credential.refresh_token_ciphertext)

            stage = "access_token_refresh"
            refreshed = refresh_access_token(refresh_token)
            access_token = refreshed["access_token"]
            credential.access_token_ciphertext = encrypt_token(access_token)
            credential.token_expires_at = now + timedelta(
                seconds=int(refreshed.get("expires_in", 3600))
            )
            db.commit()

        stage = "youtube_channel_fetch"
        channel = get_channel(access_token)

        stage = "channel_snapshot_persistence"
        stats = channel.get("statistics", {})
        name = channel.get("snippet", {}).get("title", account.account_name)
        db.add(
            ChannelSnapshot(
                id=uuid.uuid4(),
                connected_account_id=account.id,
                channel_name=name,
                subscriber_count=_int_or_none(stats.get("subscriberCount")),
                total_view_count=_int_or_none(stats.get("viewCount")),
                video_count=_int_or_none(stats.get("videoCount")),
            )
        )
        db.commit()
    except Exception as exc:
        db.rollback()
        status_code = getattr(getattr(exc, "response", None), "status_code", None)
        if status_code is not None:
            logger.error(
                "YouTube channel refresh failed at stage=%s; exception_type=%s; http_status=%s",
                stage,
                type(exc).__name__,
                status_code,
            )
        else:
            logger.error(
                "YouTube channel refresh failed at stage=%s; exception_type=%s",
                stage,
                type(exc).__name__,
            )
        raise


def sync_youtube_analytics(db: Session, account: ConnectedAccount) -> None:
    # Channel statistics are committed independently. An Analytics API failure
    # must not erase a valid channel snapshot or prevent /overview from working.
    sync_youtube_channel(db, account)

    stage = "analytics_credential_lookup"
    try:
        credential = db.get(OAuthCredential, account.id)
        if credential is None:
            raise RuntimeError("No stored YouTube credentials.")

        stage = "analytics_access_token_decryption"
        access_token = decrypt_token(credential.access_token_ciphertext)

        stage = "youtube_analytics_fetch"
        rows = get_daily_analytics(access_token)

        stage = "analytics_persistence"
        for row in rows:
            raw_day = row.get("day")
            if not raw_day:
                continue
            metric_date = datetime.strptime(str(raw_day), "%Y-%m-%d").date()
            metric = db.scalar(
                select(DailyChannelMetric).where(
                    DailyChannelMetric.connected_account_id == account.id,
                    DailyChannelMetric.metric_date == metric_date,
                )
            )
            if metric is None:
                metric = DailyChannelMetric(
                    id=uuid.uuid4(),
                    connected_account_id=account.id,
                    metric_date=metric_date,
                )
                db.add(metric)
            metric.views = int(row.get("views") or 0)
            metric.estimated_minutes_watched = float(
                row.get("estimatedMinutesWatched") or 0
            )
            metric.average_view_duration_seconds = float(
                row.get("averageViewDuration") or 0
            )
            metric.subscribers_gained = int(row.get("subscribersGained") or 0)
            metric.subscribers_lost = int(row.get("subscribersLost") or 0)

        db.commit()
    except Exception as exc:
        db.rollback()
        status_code = getattr(getattr(exc, "response", None), "status_code", None)
        if status_code is not None:
            logger.error(
                "YouTube Analytics sync failed at stage=%s; exception_type=%s; http_status=%s",
                stage,
                type(exc).__name__,
                status_code,
            )
        else:
            logger.error(
                "YouTube Analytics sync failed at stage=%s; exception_type=%s",
                stage,
                type(exc).__name__,
            )
        raise


def _int_or_none(value: object) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None
