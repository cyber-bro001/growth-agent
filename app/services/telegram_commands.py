import httpx
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1.schemas import TelegramCommandRequest
from app.models.analytics import ChannelSnapshot
from app.models.social import ConnectedAccount
from app.services.connections import delete_user_data, disconnect, list_connections
from app.services.identity import get_or_create_telegram_user
from app.services.intelligence import build_channel_insights
from app.services.report import build_creator_report, format_creator_report
from app.services.youtube import (
    create_youtube_authorization_url,
    sync_youtube_analytics,
    sync_youtube_channel,
)

REVOKE_FAILED = (
    "Deleted from Mori, but Google did not confirm revocation. "
    "Remove Mori at myaccount.google.com/permissions."
)

HELP_TEXT = (
    "Growth Agent commands\n\n"
    "/start — create or open your account\n"
    "/connect — connect your YouTube channel\n"
    "/overview — refresh and summarize your channel\n"
    "/insights — compare recent channel performance\n"
    "/report — diagnose recent content performance\n"
    "/connections — see or disconnect your channels\n"
    "/deletedata — delete everything Mori holds about you\n"
    "/help — show available commands"
)


def _sync_error_message(exc: Exception) -> str:
    if isinstance(exc, httpx.HTTPStatusError):
        status = exc.response.status_code
        if status == 401:
            return (
                "Google rejected the saved authorization. Send /connect to reconnect "
                "your YouTube channel."
            )
        if status == 403:
            return (
                "Google denied access to YouTube data (HTTP 403). Check that the "
                "YouTube Data API and YouTube Analytics API are enabled and that "
                "the connection has read-only access."
            )
        if status == 429 or status >= 500:
            return "Google is temporarily limiting or failing requests. Please retry shortly."
        return f"Google returned an unexpected response (HTTP {status}). Please retry later."
    if isinstance(exc, httpx.RequestError):
        return "Mori could not reach Google right now. Your connection was not changed; please retry."
    return "YouTube refresh failed. No new data was generated. Please retry shortly."


def dispatch_command(db: Session, payload: TelegramCommandRequest) -> str:
    display_name = " ".join(
        part for part in (payload.first_name, payload.last_name) if part
    ) or None
    user = get_or_create_telegram_user(
        db,
        telegram_user_id=payload.telegram_user_id,
        username=payload.username,
        display_name=display_name,
    )
    command = payload.command.lower().split("@", 1)[0]

    if command in {"/start", "/help"}:
        greeting_name = display_name or payload.username or "there"
        return (
            f"Hi {greeting_name}, I'm Mori. "
            "I help you understand your channel performance.\n\n"
            + HELP_TEXT
        )

    if command == "/connect":
        try:
            authorization_url = create_youtube_authorization_url(db, user.id)
        except RuntimeError as exc:
            return "YouTube connection is not configured yet. " + str(exc)
        return (
            "Connect your YouTube channel using this Google authorization link. "
            "It expires in 10 minutes:\n" + authorization_url
        )

    confirmed = payload.args.strip().lower() == "confirm"

    if command == "/connections":
        accounts = list_connections(db, user.id)
        if not accounts:
            return "No channels connected yet. Send /connect to add YouTube."
        lines = ["Your connections:"]
        for a in accounts:
            synced = a.last_synced_at.strftime("%d %b %Y, %H:%M UTC") if a.last_synced_at else "not yet"
            lines.append(f"{a.account_name} (YouTube), {a.status}. Last synced: {synced}")
        lines.append("\nTo disconnect YouTube, send /disconnect")
        return "\n".join(lines)

    if command == "/disconnect":
        accounts = list_connections(db, user.id)
        if not accounts:
            return "There is nothing to disconnect."
        if not confirmed:
            return "This disconnects YouTube and deletes its saved data. Send /disconnect confirm to continue."
        results = [disconnect(db, user.id, a.id) for a in accounts]
        return "Disconnected." if all(results) else REVOKE_FAILED

    if command == "/deletedata":
        if not confirmed:
            return "This deletes your Mori account, connections and data. Send /deletedata confirm to continue."
        ok = delete_user_data(db, user.id)
        return "Your Mori data has been deleted." if ok else REVOKE_FAILED

    if command in {"/overview", "/insights", "/report"}:
        account = db.scalar(
            select(ConnectedAccount)
            .where(
                ConnectedAccount.user_id == user.id,
                ConnectedAccount.platform == "youtube",
                ConnectedAccount.status == "active",
            )
            .order_by(ConnectedAccount.connected_at.desc())
        )
        if account is None:
            return "You have not connected a YouTube channel yet. Send /connect to begin."

        try:
            if command == "/overview":
                # Basic channel statistics do not depend on Analytics API availability.
                sync_youtube_channel(db, account)
            elif command == "/insights":
                sync_youtube_analytics(db, account)
            else:
                return format_creator_report(build_creator_report(db, account))
        except SQLAlchemyError:
            raise
        except Exception as exc:
            return _sync_error_message(exc)

        snapshot = db.scalar(
            select(ChannelSnapshot)
            .where(ChannelSnapshot.connected_account_id == account.id)
            .order_by(ChannelSnapshot.captured_at.desc())
        )
        if snapshot is None:
            return "Your channel is connected, but no channel statistics are available yet."

        lines = [
            "YouTube channel: " + snapshot.channel_name,
            "Subscribers: " + str(snapshot.subscriber_count if snapshot.subscriber_count is not None else "not available"),
            "Lifetime views: " + str(snapshot.total_view_count if snapshot.total_view_count is not None else "not available"),
            "Videos: " + str(snapshot.video_count if snapshot.video_count is not None else "not available"),
        ]
        if command == "/insights":
            lines.extend(["", *build_channel_insights(db, account.id)])
        return "\n".join(lines)

    return "I do not recognize that command. Send /help to see available commands."
