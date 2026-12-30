import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, Header, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.telegram_auth import verify_init_data
from app.db.session import get_db
from app.models.identity import User
from app.services.connections import disconnect, list_connections
from app.services.identity import get_or_create_telegram_user
from app.services.youtube import create_youtube_authorization_url
from app.services.report import build_creator_report
from app.models.social import ConnectedAccount
from sqlalchemy import select

router = APIRouter(prefix="/miniapp", tags=["miniapp"])
PAGE = Path(__file__).resolve().parents[3] / "static" / "miniapp.html"


def current_user(authorization: str = Header(default=""), db: Session = Depends(get_db)) -> User:
    token = settings.telegram_bot_token
    if not token or not authorization.startswith("tma "):
        raise HTTPException(401, "Open this screen from Telegram.")
    try:
        sender = verify_init_data(authorization[4:], token.get_secret_value())
    except ValueError:
        raise HTTPException(401, "Session expired. Close and reopen this screen.")
    return get_or_create_telegram_user(db, str(sender["id"]), sender.get("username"), sender.get("first_name"))


@router.get("", include_in_schema=False)
def page() -> FileResponse:
    return FileResponse(PAGE, media_type="text/html")


@router.get("/connections")
def connections(user: User = Depends(current_user), db: Session = Depends(get_db)) -> list[dict]:
    return [
        {
            "id": str(a.id), "platform": a.platform, "name": a.account_name,
            "status": a.status,
            "last_synced_at": a.last_synced_at.isoformat() if a.last_synced_at else None,
        }
        for a in list_connections(db, user.id)
    ]


@router.delete("/connections/{account_id}")
def remove(account_id: uuid.UUID, user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    revoked = disconnect(db, user.id, account_id)
    if revoked is None:
        raise HTTPException(404, "Connection not found.")
    return {"revoked": revoked}


@router.post("/connect/youtube")
def connect(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    try:
        return {"url": create_youtube_authorization_url(db, user.id)}
    except RuntimeError:
        raise HTTPException(503, "YouTube connection is not configured yet.")


@router.get("/report")
def report(user: User = Depends(current_user), db: Session = Depends(get_db)) -> dict:
    account = db.scalar(
        select(ConnectedAccount).where(
            ConnectedAccount.user_id == user.id,
            ConnectedAccount.platform == "youtube",
            ConnectedAccount.status == "active",
        )
    )
    if account is None:
        raise HTTPException(404, "Connect a YouTube channel before generating a report.")
    try:
        return build_creator_report(db, account)
    except Exception:
        raise HTTPException(503, "Mori could not generate the report right now. Please retry.")
