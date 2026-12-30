import pytest
from sqlalchemy.exc import IntegrityError

from app.models.social import ConnectedAccount
from app.services.identity import get_or_create_telegram_user


def test_user_can_connect_only_one_account_per_platform(db_session):
    user = get_or_create_telegram_user(db_session, "platform-limit-user")
    db_session.add(
        ConnectedAccount(
            user_id=user.id,
            platform="youtube",
            platform_account_id="youtube-channel-one",
            account_name="YouTube One",
        )
    )
    db_session.commit()

    db_session.add(
        ConnectedAccount(
            user_id=user.id,
            platform="youtube",
            platform_account_id="youtube-channel-two",
            account_name="YouTube Two",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_user_can_connect_different_platforms(db_session):
    user = get_or_create_telegram_user(db_session, "multi-platform-user")
    db_session.add_all(
        [
            ConnectedAccount(
                user_id=user.id,
                platform="youtube",
                platform_account_id="youtube-channel",
                account_name="YouTube",
            ),
            ConnectedAccount(
                user_id=user.id,
                platform="tiktok",
                platform_account_id="tiktok-account",
                account_name="TikTok",
            ),
        ]
    )
    db_session.commit()
