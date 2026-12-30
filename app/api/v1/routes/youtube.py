import logging

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import HTMLResponse
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.services.youtube import (
    OAuthStateValidationError,
    PlatformAccountLimitError,
    YouTubeAccountAlreadyConnectedError,
    complete_youtube_oauth,
)

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/youtube", tags=["youtube"])


@router.get("/oauth/callback", response_class=HTMLResponse)
def youtube_oauth_callback(
    code: str | None = Query(default=None),
    state: str | None = Query(default=None),
    error: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> HTMLResponse:
    if error:
        # Do not echo Google's error description or callback parameters to the page.
        logger.warning("Google returned an OAuth callback error.")
        return HTMLResponse(
            "<h2>YouTube connection was not completed.</h2>"
            "<p>Return to Telegram and try /connect again.</p>",
            status_code=400,
        )

    if not code or not state:
        logger.warning(
            "YouTube OAuth callback is missing required parameters; code_present=%s; state_present=%s",
            bool(code),
            bool(state),
        )
        raise HTTPException(
            status_code=400,
            detail="Missing OAuth callback parameters.",
        )

    try:
        channel_name = complete_youtube_oauth(db, code=code, raw_state=state)
    except OAuthStateValidationError:
        return HTMLResponse(
            "<h2>Connection could not be completed.</h2>"
            "<p>The connection link expired or was already used. "
            "Return to Telegram and send /connect again.</p>",
            status_code=400,
        )
    except YouTubeAccountAlreadyConnectedError:
        return HTMLResponse(
            "<h2>YouTube channel is already connected.</h2>"
            "<p>This channel is linked to a different Mori account.</p>",
            status_code=409,
        )
    except PlatformAccountLimitError:
        return HTMLResponse(
            "<h2>You already have a YouTube channel connected.</h2>"
            "<p>Disconnect your current channel in Mori before connecting another.</p>",
            status_code=409,
        )
    except Exception as exc:
        # The service logs the exact failing stage and traceback. Never log
        # authorization codes, OAuth state values, access tokens, or secrets.
        logger.error(
            "YouTube OAuth callback failed; exception_type=%s",
            type(exc).__name__,
            exc_info=True,
        )
        return HTMLResponse(
            "<h2>YouTube connection could not be completed.</h2>"
            "<p>An internal error occurred. Check the backend logs and retry "
            "with a fresh /connect link.</p>",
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
