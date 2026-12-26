"""make documents searchable

Revision ID: b7d0f4c2a918
Revises: 9c31d7a5e204
Create Date: 2026-12-26 18:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


# revision identifiers, used by Alembic.
revision: str = 'b7d0f4c2a918'
down_revision: Union[str, Sequence[str], None] = '9c31d7a5e204'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    # These were uploaded when nothing left the machine, so the user must start the next step.
    op.execute(
        "UPDATE documents SET status = 'failed', error_message = "
        "'This PDF is not searchable yet. If you continue, Athena sends its text to OpenAI.' "
        "WHERE status <> 'failed'"
    )


def downgrade() -> None:
    """Downgrade schema."""
