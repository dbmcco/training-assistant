"""alert_log.id gets the database default every other id has

The morning alert writer failed in July because alert_log.id carried no database
default; the table was created out-of-band without the gen_random_uuid() default
the other tables took in f59ae60687df. The ORM model sets a client-side uuid4, so
ORM inserts worked and nothing else did. A database default makes a raw insert
safe too.

Revision ID: b7c4d5e6f7a8
Revises: a1b2c3d4e5f6
Create Date: 2026-12-24
"""
from alembic import op

revision = "b7c4d5e6f7a8"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("alter table alert_log alter column id set default gen_random_uuid()")


def downgrade() -> None:
    op.execute("alter table alert_log alter column id drop default")
