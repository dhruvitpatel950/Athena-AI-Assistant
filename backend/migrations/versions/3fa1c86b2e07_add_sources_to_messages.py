"""add sources to messages

Revision ID: 3fa1c86b2e07
Revises: b7d0f4c2a918
Create Date: 2026-12-26 21:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '3fa1c86b2e07'
down_revision: Union[str, Sequence[str], None] = 'b7d0f4c2a918'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.add_column('messages', sa.Column('sources', postgresql.JSONB(), server_default='[]', nullable=False))


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_column('messages', 'sources')
