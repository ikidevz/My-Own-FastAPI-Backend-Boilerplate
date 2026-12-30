"""tenants, outbox, webhooks"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"

def col(name, kind, *args, **kw):
    return sa.Column(name, kind, *args, nullable=kw.pop("nullable", False), **kw)

def upgrade():
    op.drop_column("users", "role")  # roles are now per tenant
    op.create_table("memberships",
        col("tenant_id", sa.String(64), primary_key=True),
        col("user_id", sa.Integer, sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        col("role", sa.String(20)))
    op.create_table("outbox_events",
        col("id", sa.Integer, primary_key=True), col("tenant_id", sa.String(64)),
        col("type", sa.String(64)), col("payload", sa.JSON), col("processed_at", sa.Integer, nullable=True))
    op.create_index("ix_outbox_events_processed_at", "outbox_events", ["processed_at"])
    op.create_table("webhooks",
        col("id", sa.Integer, primary_key=True), col("tenant_id", sa.String(64)),
        col("url", sa.String(500)), col("secret", sa.String(64)))
    op.create_index("ix_webhooks_tenant_id", "webhooks", ["tenant_id"])
    op.create_table("deliveries",
        col("id", sa.Integer, primary_key=True),
        col("event_id", sa.Integer, sa.ForeignKey("outbox_events.id", ondelete="CASCADE")),
        col("target", sa.String(64)), col("status", sa.String(10)), col("attempts", sa.Integer),
        col("next_attempt_at", sa.Integer), col("error", sa.String(100), nullable=True))
    op.create_index("ix_deliveries_status", "deliveries", ["status"])

def downgrade():
    for table in ["deliveries", "webhooks", "outbox_events", "memberships"]:
        op.drop_table(table)
    op.add_column("users", col("role", sa.String(20), server_default="user"))
