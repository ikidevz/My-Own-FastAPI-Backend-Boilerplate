"""indexes for lookups, cleanup and foreign keys"""
import sqlalchemy as sa
from alembic import op

revision = "0006"
down_revision = "0005"
INDEXES = {"ix_refresh_tokens_expires_at": ("refresh_tokens", ["expires_at"]),
           "ix_email_tokens_expires_at": ("email_tokens", ["expires_at"]),
           "ix_api_keys_expires_at": ("api_keys", ["expires_at"]),
           "ix_audit_events_at": ("audit_events", ["at"]),
           "ix_deliveries_due": ("deliveries", ["status", "next_attempt_at"]),
           "ix_deliveries_event_id": ("deliveries", ["event_id"]),
           "ix_memberships_user_id": ("memberships", ["user_id"])}
FOREIGN_KEYS = {"ix_deliveries_event_id", "ix_memberships_user_id"}  # MySQL will not drop these

def _existing(table):
    return {i["name"] for i in sa.inspect(op.get_bind()).get_indexes(table)}

def upgrade():
    for name, (table, columns) in INDEXES.items():
        if name not in _existing(table):
            op.create_index(name, table, columns)

def downgrade():
    for name, (table, _) in INDEXES.items():
        if not (op.get_bind().dialect.name == "mysql" and name in FOREIGN_KEYS):
            op.drop_index(name, table)
