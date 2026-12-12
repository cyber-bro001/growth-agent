from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.youtube import complete_youtube_oauth

router = APIRouter(prefix="/youtube", tags=["youtube"])


@router.get("/oauth/callback", response_class=HTMLResponse)
def youtube_oauth_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    if error:
        return HTMLResponse(
            "<h2>YouTube connection was not completed.</h2>"
            "<p>Return to Telegram and try /connect again.</p>",
            status_code=400,
        )
    if not code or not state:
        raise HTTPException(status_code=400, detail="Missing OAuth callback parameters.")
    try:
        channel_name = complete_youtube_oauth(db, code=code, raw_state=state)
    except ValueError:
        return HTMLResponse(
            "<h2>Connection could not be completed.</h2>"
            "<p>The link expired or could not be verified. Return to Telegram and retry /connect.</p>",
            status_code=400,
        )
    except RuntimeError:
        return HTMLResponse(
            "<h2>Connection could not be completed.</h2>"
            "<p>Please retry from Telegram with /connect.</p>",
            status_code=502,
        )
    return HTMLResponse(
        "<h2>YouTube connected</h2><p>Channel: "
        + _escape_html(channel_name)
        + "</p><p>Return to Telegram and send /overview.</p>"
    )


def _escape_html(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
        .replace("'", "&#x27;")
    )
