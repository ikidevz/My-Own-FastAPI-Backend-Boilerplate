"""custom roles"""
import sqlalchemy as sa
from alembic import op

revision = "0007"
down_revision = "0006"

def upgrade():
    op.create_table("roles",
        sa.Column("tenant_id", sa.String(64), primary_key=True),
        sa.Column("name", sa.String(30), primary_key=True),
        sa.Column("permissions", sa.JSON, nullable=False))

def downgrade():
    op.drop_table("roles")
