"""Add last_synced_at to connected accounts."""
from alembic import op
import sqlalchemy as sa

revision = "0002_last_synced_at"
down_revision = "0001_mvp_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("connected_accounts", sa.Column("last_synced_at", sa.DateTime(timezone=True)))


def downgrade() -> None:
    op.drop_column("connected_accounts", "last_synced_at")
