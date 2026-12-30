"""audit context"""
import sqlalchemy as sa
from alembic import op

revision = "0005"
down_revision = "0004"

def upgrade():
    op.add_column("audit_events", sa.Column("tenant_id", sa.String(64), nullable=True))
    op.add_column("audit_events", sa.Column("request_id", sa.String(32), nullable=True))
    op.create_index("ix_audit_events_tenant_id", "audit_events", ["tenant_id"])

def downgrade():
    op.drop_index("ix_audit_events_tenant_id", "audit_events")
    op.drop_column("audit_events", "request_id")
    op.drop_column("audit_events", "tenant_id")
