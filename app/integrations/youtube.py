from datetime import date, timedelta
import logging
import time
from urllib.parse import urlencode

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)

YOUTUBE_READONLY = "https://www.googleapis.com/auth/youtube.readonly"
YOUTUBE_ANALYTICS_READONLY = "https://www.googleapis.com/auth/yt-analytics.readonly"
RETRYABLE_STATUS_CODES = {429, 500, 502, 503, 504}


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
    if not settings.google_client_id:
        raise RuntimeError("GOOGLE_CLIENT_ID is not configured in the backend environment.")
    if not settings.google_client_secret:
        raise RuntimeError("GOOGLE_CLIENT_SECRET is not configured in the backend environment.")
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
    if not settings.google_client_id:
        raise RuntimeError("GOOGLE_CLIENT_ID is not configured in the backend environment.")
    if not settings.google_client_secret:
        raise RuntimeError("GOOGLE_CLIENT_SECRET is not configured in the backend environment.")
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


def _get_with_retry(
    url: str,
    *,
    params: dict,
    headers: dict,
    timeout: float,
    max_attempts: int = 3,
) -> httpx.Response:
    """Retry safe YouTube GETs on transient network, rate-limit, and server failures."""
    for attempt in range(max_attempts):
        try:
            response = httpx.get(
                url,
                params=params,
                headers=headers,
                timeout=timeout,
            )
        except httpx.RequestError:
            if attempt + 1 >= max_attempts:
                raise
            time.sleep(0.5 * (2**attempt))
            continue

        if response.status_code in RETRYABLE_STATUS_CODES and attempt + 1 < max_attempts:
            retry_after = response.headers.get("Retry-After")
            try:
                delay = min(max(float(retry_after), 0.0), 5.0) if retry_after else 0.5 * (2**attempt)
            except ValueError:
                delay = 0.5 * (2**attempt)
            time.sleep(delay)
            continue

        response.raise_for_status()
        return response

    raise RuntimeError("YouTube request exhausted its retry attempts.")


def get_channel(access_token: str) -> dict:
    response = _get_with_retry(
        "https://www.googleapis.com/youtube/v3/channels",
        params={"part": "id,snippet,statistics", "mine": "true"},
        headers={"Authorization": "Bearer " + access_token},
        timeout=20,
    )
    items = response.json().get("items", [])
    if not items:
        raise ValueError("No YouTube channel was returned for this Google account.")
    return items[0]


def get_daily_analytics(access_token: str, days: int = 14) -> list[dict]:
    if days < 1 or days > 90:
        raise ValueError("Analytics report window must be between 1 and 90 days.")

    # YouTube Analytics data is not necessarily complete for yesterday.
    end_date = date.today() - timedelta(days=2)
    start_date = end_date - timedelta(days=days - 1)
    try:
        response = _get_with_retry(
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
    column_headers = payload.get("columnHeaders", [])
    raw_rows = payload.get("rows", [])
    if not isinstance(column_headers, list) or not isinstance(raw_rows, list):
        raise ValueError("YouTube Analytics returned an invalid report structure.")

    headers = [
        column.get("name")
        for column in column_headers
        if isinstance(column, dict) and isinstance(column.get("name"), str)
    ]
    if raw_rows and not headers:
        raise ValueError("YouTube Analytics returned rows without column headers.")
    if any(not isinstance(row, list) or len(row) != len(headers) for row in raw_rows):
        raise ValueError("YouTube Analytics returned a row that does not match its column headers.")

    rows = [dict(zip(headers, row)) for row in raw_rows]
    logger.info(
        "YouTube Analytics report completed for window %s through %s with %s rows",
        start_date.isoformat(),
        end_date.isoformat(),
        len(rows),
    )
    return rows


def revoke_token(token: str) -> None:
    """Ask Google to revoke a grant."""
    httpx.post("https://oauth2.googleapis.com/revoke", data={"token": token}, timeout=10).raise_for_status()

def get_recent_videos(access_token: str, limit: int = 20) -> list[dict]:
    """Return recent public uploads with their current public statistics."""
    if limit < 1 or limit > 50:
        raise ValueError("Recent video limit must be between 1 and 50.")
    headers = {"Authorization": "Bearer " + access_token}
    channel_response = _get_with_retry(
        "https://www.googleapis.com/youtube/v3/channels",
        params={"part": "contentDetails", "mine": "true"},
        headers=headers,
        timeout=20,
    )
    channels = channel_response.json().get("items", [])
    if not channels:
        raise ValueError("No YouTube channel was returned for this Google account.")
    uploads_id = channels[0].get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
    if not uploads_id:
        return []
    playlist_response = _get_with_retry(
        "https://www.googleapis.com/youtube/v3/playlistItems",
        params={"part": "contentDetails,snippet", "playlistId": uploads_id, "maxResults": limit},
        headers=headers,
        timeout=20,
    )
    playlist_items = playlist_response.json().get("items", [])
    ids = [item.get("contentDetails", {}).get("videoId") for item in playlist_items]
    ids = [video_id for video_id in ids if video_id]
    if not ids:
        return []
    videos_response = _get_with_retry(
        "https://www.googleapis.com/youtube/v3/videos",
        params={"part": "snippet,statistics,contentDetails", "id": ",".join(ids)},
        headers=headers,
        timeout=20,
    )
    videos = videos_response.json().get("items", [])
    return [
        {
            "id": video.get("id"),
            "title": video.get("snippet", {}).get("title", "Untitled video"),
            "published_at": video.get("snippet", {}).get("publishedAt"),
            "views": int(video.get("statistics", {}).get("viewCount", 0) or 0),
            "likes": int(video.get("statistics", {}).get("likeCount", 0) or 0),
            "comments": int(video.get("statistics", {}).get("commentCount", 0) or 0),
            "duration": video.get("contentDetails", {}).get("duration"),
        }
        for video in videos
    ]
