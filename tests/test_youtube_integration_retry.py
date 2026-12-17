import httpx
import pytest

from app.integrations import youtube


def test_channel_fetch_retries_transient_server_error(monkeypatch):
    calls = []
    responses = [
        httpx.Response(503, request=httpx.Request("GET", "https://youtube.test")),
        httpx.Response(
            200,
            json={"items": [{"id": "channel-1"}]},
            request=httpx.Request("GET", "https://youtube.test"),
        ),
    ]

    def fake_get(*args, **kwargs):
        calls.append((args, kwargs))
        return responses.pop(0)

    monkeypatch.setattr(youtube.httpx, "get", fake_get)
    monkeypatch.setattr(youtube.time, "sleep", lambda delay: None)

    result = youtube.get_channel("test-access-token")

    assert result == {"id": "channel-1"}
    assert len(calls) == 2


def test_channel_fetch_does_not_retry_permission_failure(monkeypatch):
    calls = []

    def fake_get(*args, **kwargs):
        calls.append((args, kwargs))
        return httpx.Response(
            403,
            request=httpx.Request("GET", "https://youtube.test"),
        )

    monkeypatch.setattr(youtube.httpx, "get", fake_get)
    monkeypatch.setattr(youtube.time, "sleep", lambda delay: None)

    with pytest.raises(httpx.HTTPStatusError):
        youtube.get_channel("test-access-token")

    assert len(calls) == 1


def test_analytics_report_rejects_rows_without_headers(monkeypatch):
    response = httpx.Response(
        200,
        json={"rows": [["2026-12-01", 5]]},
        request=httpx.Request("GET", "https://youtubeanalytics.test"),
    )
    monkeypatch.setattr(youtube, "_get_with_retry", lambda *args, **kwargs: response)

    with pytest.raises(ValueError, match="without column headers"):
        youtube.get_daily_analytics("test-access-token")
