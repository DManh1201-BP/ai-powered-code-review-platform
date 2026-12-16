import sqlalchemy as sa
from alembic import op

revision = "001"
down_revision = None


def upgrade() -> None:
    op.create_table(
        "reviews",
        sa.Column("id", sa.Integer, primary_key=True),
        *(
            sa.Column(k, sa.String, nullable=False)
            for k in ("repo", "key", "sha", "summary")
        ),
        *(
            sa.Column(k, sa.Integer, nullable=False)
            for k in ("number", "tokens", "calls", "errors")
        ),
        sa.Column("started", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished", sa.DateTime(timezone=True)),
        sa.Column("cost", sa.Float, nullable=False),
        sa.Column("rows", sa.JSON, nullable=False),
        sa.UniqueConstraint("repo", "number", "key"),
    )


def downgrade() -> None:
    op.drop_table("reviews")
