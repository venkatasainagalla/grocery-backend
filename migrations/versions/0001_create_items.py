"""Create the items table"""

import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None


def upgrade():
    op.create_table(
        "items",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column(
            "name", sa.String(100, collation="NOCASE"), nullable=False, unique=True
        ),
        sa.Column("section", sa.String(50), nullable=False),
        sa.Column("unit", sa.String(10), nullable=False),
    )


def downgrade():
    op.drop_table("items")
