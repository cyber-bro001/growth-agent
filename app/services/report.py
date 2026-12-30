from datetime import date, datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decrypt_token
from app.integrations.youtube import get_recent_videos
from app.models.analytics import ChannelSnapshot, DailyChannelMetric
from app.models.social import ConnectedAccount, OAuthCredential
from app.services.youtube import sync_youtube_analytics


def analyse_videos(videos: list[dict], today: date | None = None) -> dict:
    """Rank recent uploads using transparent, age-adjusted public signals."""
    today = today or date.today()
    analysed = []
    for video in videos:
        try:
            published = datetime.fromisoformat(
                str(video["published_at"]).replace("Z", "+00:00")
            ).date()
        except (KeyError, TypeError, ValueError):
            continue
        age_days = max((today - published).days, 1)
        if (today - published).days < 2:
            continue
        views = max(int(video.get("views") or 0), 0)
        likes = max(int(video.get("likes") or 0), 0)
        comments = max(int(video.get("comments") or 0), 0)
        analysed.append({
            "id": video.get("id"),
            "title": video.get("title") or "Untitled video",
            "published_at": published.isoformat(),
            "age_days": age_days,
            "views": views,
            "likes": likes,
            "comments": comments,
            "views_per_day": round(views / age_days, 1),
            "engagement_rate": round((likes + comments) / views * 100, 2) if views else None,
        })
    ranked = sorted(analysed, key=lambda item: (item["views_per_day"], item["views"]), reverse=True)
    if ranked:
        median_velocity = sorted(item["views_per_day"] for item in ranked)[len(ranked) // 2]
        for item in ranked:
            item["relative_performance"] = (
                "above sample median" if item["views_per_day"] > median_velocity
                else "at or below sample median"
            )
    else:
        median_velocity = 0
    return {
        "sample_size": len(ranked),
        "median_views_per_day": median_velocity,
        "videos": ranked,
        "top_videos": ranked[:5],
    }


def build_creator_report(db: Session, account: ConnectedAccount) -> dict:
    """Refresh available YouTube data and build a cautious creator diagnosis."""
    sync_youtube_analytics(db, account)
    credential = db.get(OAuthCredential, account.id)
    if credential is None:
        raise RuntimeError("No stored YouTube credentials.")
    token = decrypt_token(credential.access_token_ciphertext)
    videos = get_recent_videos(token, limit=20)
    video_analysis = analyse_videos(videos)

    snapshot = db.scalar(
        select(ChannelSnapshot)
        .where(ChannelSnapshot.connected_account_id == account.id)
        .order_by(ChannelSnapshot.captured_at.desc())
    )
    metrics = list(db.scalars(
        select(DailyChannelMetric)
        .where(DailyChannelMetric.connected_account_id == account.id)
        .order_by(DailyChannelMetric.metric_date.desc())
        .limit(14)
    ))
    views = sum(item.views or 0 for item in metrics)
    watch_minutes = sum(item.estimated_minutes_watched or 0 for item in metrics)
    duration_weight = sum(
        (item.average_view_duration_seconds or 0) * (item.views or 0)
        for item in metrics
    )
    average_duration = duration_weight / views if views else None

    if video_analysis["sample_size"] >= 4:
        top = video_analysis["top_videos"][:3]
        titles = "; ".join(item["title"] for item in top)
        diagnosis = (
            "The strongest recent uploads by views per day are: " + titles
            + ". Compare their topics, openings and formats with the rest of the sample; "
            "these signals show association, not proof of what caused performance."
        )
    elif video_analysis["sample_size"]:
        diagnosis = (
            "There are only " + str(video_analysis["sample_size"])
            + " eligible recent uploads, so Mori cannot yet make a dependable comparison. "
            "Treat the ranking as an early signal."
        )
    else:
        diagnosis = "There are not enough eligible recent uploads to compare yet."

    if average_duration is None:
        retention_note = "Channel-level average view duration is not available for this period."
    else:
        retention_note = (
            "Channel-level average view duration was "
            + str(round(average_duration)) + " seconds across the available daily data. "
            "This is not video-level retention or a retention curve."
        )

    recommendations = []
    if video_analysis["top_videos"]:
        recommendations.append(
            "Review the top-ranked uploads for repeatable topic, format and opening patterns before committing more production effort."
        )
    if not recommendations:
        recommendations.append(
            "Publish and measure more comparable uploads so Mori has enough evidence to identify useful patterns."
        )

    return {
        "channel_name": snapshot.channel_name if snapshot else account.account_name,
        "subscribers": snapshot.subscriber_count if snapshot else None,
        "channel_views_14d": views,
        "watch_minutes_14d": round(watch_minutes, 1),
        "average_view_duration_seconds": round(average_duration, 1) if average_duration is not None else None,
        "video_sample_size": video_analysis["sample_size"],
        "median_views_per_day": video_analysis["median_views_per_day"],
        "videos": video_analysis["videos"],
        "diagnosis": diagnosis,
        "retention_note": retention_note,
        "recommendations": recommendations,
        "limitations": [
            "Ranking uses public views per day, not video-level retention.",
            "Likes and comments are partial engagement signals; shares and other signals are not included.",
            "Recent uploads have different ages and may have different audiences or formats.",
            "Observed patterns are associations, not causal proof.",
        ],
        "generated_at": datetime.now(timezone.utc).isoformat(),
    }


def format_creator_report(report: dict) -> str:
    lines = [
        "Mori creator report — " + report["channel_name"],
        "",
        "DIAGNOSIS",
        report["diagnosis"],
        "",
        "CHANNEL SIGNALS (latest available 14 days)",
        "Views: " + f'{report["channel_views_14d"]:,}',
        "Watch time: " + str(report["watch_minutes_14d"]) + " minutes",
        "Average view duration: " + (
            str(round(report["average_view_duration_seconds"])) + " seconds"
            if report["average_view_duration_seconds"] is not None else "not available"
        ),
        report["retention_note"],
        "",
        "RECENT VIDEO RANKING (views per day)",
    ]
    if report["videos"]:
        for index, video in enumerate(report["videos"][:5], 1):
            lines.append(
                f'{index}. {video["title"]} — {video["views_per_day"]:,.1f}/day; '
                f'{video["views"]:,} views; engagement {video["engagement_rate"] if video["engagement_rate"] is not None else "n/a"}%'
            )
    else:
        lines.append("Not enough eligible uploads to rank.")
    lines.extend(["", "WHAT TO INVESTIGATE", *["• " + item for item in report["recommendations"]], "", "LIMITATIONS"])
    lines.extend("• " + item for item in report["limitations"])
    return "\n".join(lines)
