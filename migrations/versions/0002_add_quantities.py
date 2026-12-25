"""Add the quantity at home and the amount last bought"""

import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"


def upgrade():
    for name in ("quantity", "last_added"):
        op.add_column(
            "items", sa.Column(name, sa.Float, nullable=False, server_default="0")
        )


def downgrade():
    with op.batch_alter_table("items") as table:
        table.drop_column("last_added")
        table.drop_column("quantity")
