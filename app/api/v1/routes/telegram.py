from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.v1.schemas import TelegramCommandRequest, TelegramCommandResponse
from app.core.security import verify_internal_token
from app.db.session import get_db
from app.services.telegram_commands import dispatch_command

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
    return TelegramCommandResponse(text=dispatch_command(db, payload))
