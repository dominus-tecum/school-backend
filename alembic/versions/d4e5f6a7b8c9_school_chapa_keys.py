"""school chapa keys

Revision ID: d4e5f6a7b8c9
Revises: b3c1d2e3f4a5
Create Date: 2026-12-31 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'd4e5f6a7b8c9'
down_revision: Union[str, Sequence[str], None] = 'b3c1d2e3f4a5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('schools', sa.Column('chapa_secret_key', sa.String(length=255), nullable=True))
    op.add_column('schools', sa.Column('chapa_webhook_secret', sa.String(length=255), nullable=True))


def downgrade() -> None:
    op.drop_column('schools', 'chapa_webhook_secret')
    op.drop_column('schools', 'chapa_secret_key')