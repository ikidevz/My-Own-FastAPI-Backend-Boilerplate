"""verification, lockout, one-time tokens, audit"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
COLUMNS = ["verified", "token_version", "failed_logins", "locked_until"]

def upgrade():
    for name in COLUMNS:
        kind = sa.Boolean if name == "verified" else sa.Integer
        default = sa.false() if name == "verified" else "0"
        op.add_column("users", sa.Column(name, kind, nullable=False, server_default=default))
    op.create_table("email_tokens",
        sa.Column("digest", sa.String(64), primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("purpose", sa.String(10), nullable=False),
        sa.Column("expires_at", sa.Integer, nullable=False),
        sa.Column("used", sa.Boolean, nullable=False))
    op.create_index("ix_email_tokens_user_id", "email_tokens", ["user_id"])
    op.create_table("audit_events",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("at", sa.DateTime, nullable=False, server_default=sa.func.now()),
        sa.Column("user_id", sa.Integer, nullable=False),
        sa.Column("action", sa.String(40), nullable=False))
    op.create_index("ix_audit_events_user_id", "audit_events", ["user_id"])

def downgrade():
    op.drop_table("audit_events")
    op.drop_table("email_tokens")
    for name in COLUMNS:
        op.drop_column("users", name)
