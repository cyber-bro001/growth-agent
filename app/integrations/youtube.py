from datetime import date, timedelta
import logging
from urllib.parse import urlencode

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

YOUTUBE_READONLY = "https://www.googleapis.com/auth/youtube.readonly"
YOUTUBE_ANALYTICS_READONLY = "https://www.googleapis.com/auth/yt-analytics.readonly"


def build_google_oauth_url(state: str) -> str:
    if not settings.google_client_id:
        raise RuntimeError("Set GOOGLE_CLIENT_ID in the backend environment.")
    params = {
        "client_id": settings.google_client_id,
        "redirect_uri": settings.google_redirect_uri,
        "response_type": "code",
        "scope": YOUTUBE_READONLY + " " + YOUTUBE_ANALYTICS_READONLY,
        "access_type": "offline",
        "prompt": "consent",
        "include_granted_scopes": "true",
        "state": state,
    }
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)


def exchange_code(code: str) -> dict:
    if not settings.google_client_id or not settings.google_client_secret:
        raise RuntimeError("Google OAuth is not configured.")
    response = httpx.post(
        "https://oauth2.googleapis.com/token",
        data={
            "code": code,
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret.get_secret_value(),
            "redirect_uri": settings.google_redirect_uri,
            "grant_type": "authorization_code",
        },
        timeout=20,
    )
    response.raise_for_status()
    return response.json()


def refresh_access_token(refresh_token: str) -> dict:
    if not settings.google_client_id or not settings.google_client_secret:
        raise RuntimeError("Google OAuth is not configured.")
    response = httpx.post(
        "https://oauth2.googleapis.com/token",
        data={
            "client_id": settings.google_client_id,
            "client_secret": settings.google_client_secret.get_secret_value(),
            "refresh_token": refresh_token,
            "grant_type": "refresh_token",
        },
        timeout=20,
    )
    response.raise_for_status()
    return response.json()


def get_channel(access_token: str) -> dict:
    response = httpx.get(
        "https://www.googleapis.com/youtube/v3/channels",
        params={"part": "id,snippet,statistics", "mine": "true"},
        headers={"Authorization": "Bearer " + access_token},
        timeout=20,
    )
    response.raise_for_status()
    items = response.json().get("items", [])
    if not items:
        raise ValueError("No YouTube channel was returned for this Google account.")
    return items[0]


def get_daily_analytics(access_token: str, days: int = 14) -> list[dict]:
    # YouTube Analytics data is not necessarily complete for yesterday.
    end_date = date.today() - timedelta(days=2)
    start_date = end_date - timedelta(days=days - 1)
    try:
        response = httpx.get(
            "https://youtubeanalytics.googleapis.com/v2/reports",
            params={
                "ids": "channel==MINE",
                "startDate": start_date.isoformat(),
                "endDate": end_date.isoformat(),
                "metrics": (
                    "views,estimatedMinutesWatched,averageViewDuration,"
                    "subscribersGained,subscribersLost"
                ),
                "dimensions": "day",
                "sort": "day",
            },
            headers={"Authorization": "Bearer " + access_token},
            timeout=30,
        )
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        logger.warning(
            "YouTube Analytics API returned HTTP %s for report window %s through %s",
            exc.response.status_code,
            start_date.isoformat(),
            end_date.isoformat(),
        )
        raise
    except httpx.RequestError as exc:
        logger.warning(
            "YouTube Analytics API request failed (%s) for report window %s through %s",
            type(exc).__name__,
            start_date.isoformat(),
            end_date.isoformat(),
        )
        raise

    payload = response.json()
    headers = [column["name"] for column in payload.get("columnHeaders", [])]
    rows = [dict(zip(headers, row)) for row in payload.get("rows", [])]
    logger.info(
        "YouTube Analytics report completed for window %s through %s with %s rows",
        start_date.isoformat(),
        end_date.isoformat(),
        len(rows),
    )
    return rows
