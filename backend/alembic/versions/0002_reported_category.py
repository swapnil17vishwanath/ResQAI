"""Preserve the incident type selected by the reporter."""

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("incidents", sa.Column("reported_category", sa.String(), nullable=True))


def downgrade():
    op.drop_column("incidents", "reported_category")
