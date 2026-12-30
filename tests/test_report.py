from datetime import date, timedelta

from app.services.report import analyse_videos, format_creator_report


def test_video_analysis_ranks_by_views_per_day_and_excludes_new_uploads():
    today = date(2026, 12, 30)
    videos = [
        {
            "id": "older", "title": "Older strong upload",
            "published_at": (today - timedelta(days=10)).isoformat() + "T12:00:00Z",
            "views": 1000, "likes": 50, "comments": 10,
        },
        {
            "id": "recent", "title": "Recent fast upload",
            "published_at": (today - timedelta(days=5)).isoformat() + "T12:00:00Z",
            "views": 750, "likes": 30, "comments": 5,
        },
        {
            "id": "too-new", "title": "Too new",
            "published_at": (today - timedelta(days=1)).isoformat() + "T12:00:00Z",
            "views": 5000, "likes": 100, "comments": 10,
        },
    ]

    result = analyse_videos(videos, today=today)

    assert result["sample_size"] == 2
    assert result["videos"][0]["id"] == "recent"
    assert result["videos"][0]["views_per_day"] == 150
    assert result["videos"][0]["engagement_rate"] == 4.67
    assert all(item["id"] != "too-new" for item in result["videos"])


def test_video_analysis_handles_zero_views_without_division_error():
    today = date(2026, 12, 30)
    result = analyse_videos(
        [{
            "id": "zero", "title": "No views",
            "published_at": (today - timedelta(days=3)).isoformat() + "T00:00:00Z",
            "views": 0, "likes": 0, "comments": 0,
        }],
        today=today,
    )

    assert result["videos"][0]["views_per_day"] == 0
    assert result["videos"][0]["engagement_rate"] is None


def test_report_format_discloses_retention_limitations():
    report = {
        "channel_name": "Test channel",
        "diagnosis": "The strongest recent uploads are X.",
        "channel_views_14d": 1000,
        "watch_minutes_14d": 25.0,
        "average_view_duration_seconds": 30.0,
        "retention_note": "Channel-level average view duration is not video-level retention.",
        "videos": [],
        "recommendations": ["Review comparable uploads."],
        "limitations": ["Ranking uses public views per day."],
    }

    formatted = format_creator_report(report)

    assert "DIAGNOSIS" in formatted
    assert "not video-level retention" in formatted
    assert "LIMITATIONS" in formatted
    assert "Not enough eligible uploads to rank." in formatted
