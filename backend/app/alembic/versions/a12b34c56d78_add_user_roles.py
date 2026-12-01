"""Backfill roles without changing existing privileges or user data."""

from alembic import op
import sqlalchemy as sa

revision = "a12b34c56d78"
down_revision = "fe56fa70289e"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("user", sa.Column("role", sa.String(16), nullable=True))
    op.execute(
        "UPDATE \"user\" SET role = CASE WHEN is_superuser THEN 'admin' ELSE 'member' END"
    )
    op.alter_column("user", "role", nullable=False, server_default="member")
    op.create_check_constraint(
        "user_role_valid", "user", "role IN ('admin', 'manager', 'member')"
    )
    op.create_check_constraint(
        "user_role_superuser", "user", "is_superuser = (role = 'admin')"
    )


def downgrade():
    # Managers become ordinary legacy users; never promote on downgrade.
    op.drop_constraint("user_role_superuser", "user", type_="check")
    op.drop_constraint("user_role_valid", "user", type_="check")
    op.drop_column("user", "role")
