"""Limit each Mori user to one connected account per platform."""

from alembic import op
import sqlalchemy as sa

revision = "0003_one_account_per_platform"
down_revision = "0002_last_synced_at"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    duplicates = bind.execute(
        sa.text(
            """
            SELECT user_id, platform, COUNT(*) AS account_count
            FROM connected_accounts
            GROUP BY user_id, platform
            HAVING COUNT(*) > 1
            """
        )
    ).fetchall()
    if duplicates:
        raise RuntimeError(
            "Cannot enforce one account per platform: duplicate connected_accounts "
            "exist for one or more users. Review and disconnect duplicates before "
            "rerunning this migration; no existing account data was deleted."
        )

    op.create_unique_constraint(
        "uq_user_platform", "connected_accounts", ["user_id", "platform"]
    )


def downgrade() -> None:
    op.drop_constraint("uq_user_platform", "connected_accounts", type_="unique")
