import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.api.v1.schemas import TelegramCommandRequest, TelegramCommandResponse
from app.core.config import settings
from app.core.security import verify_internal_token
from app.db.session import get_db
from app.services.telegram_commands import dispatch_command

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/telegram", tags=["telegram"])


@router.post(
    "/command",
    response_model=TelegramCommandResponse,
    dependencies=[Depends(verify_internal_token)],
)
def telegram_command(
    payload: TelegramCommandRequest,
    db: Session = Depends(get_db),
) -> TelegramCommandResponse:
    try:
        text = dispatch_command(db, payload)
        command = payload.command.lower().split("@", 1)[0]
        url = settings.mini_app_url if command in {"/start", "/help", "/connections"} else None
        return TelegramCommandResponse(text=text, mini_app_url=url)
    except SQLAlchemyError as exc:
        # Do not log database URLs, credentials, or raw driver exception messages.
        logger.error(
            "Telegram command unavailable because database access failed (%s).",
            type(exc).__name__,
        )
        raise HTTPException(
            status_code=503,
            detail="Database is temporarily unavailable. Please retry shortly.",
        ) from exc
