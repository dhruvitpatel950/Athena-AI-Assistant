"""create login sessions

Revision ID: 9c31d7a5e204
Revises: e47f2b0a428d
Create Date: 2026-12-26 15:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel


# revision identifiers, used by Alembic.
revision: str = '9c31d7a5e204'
down_revision: Union[str, Sequence[str], None] = 'e47f2b0a428d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_table('login_sessions',
    sa.Column('token_hash', sa.Text(), nullable=False),
    sa.Column('user_id', sa.BigInteger(), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('token_hash')
    )
    op.create_index(op.f('ix_login_sessions_user_id'), 'login_sessions', ['user_id'], unique=False)
    op.add_column('users', sa.Column('password_hash', sa.Text(), nullable=True))
    op.add_column('users', sa.Column('email', sa.Text(), nullable=True))
    op.create_index('ix_users_name', 'users', [sa.literal_column('lower(display_name)')], unique=True)
    op.create_index('ix_users_email', 'users', [sa.literal_column('lower(email)')], unique=True)
    # Before the login, the first user made every call.
    op.add_column('model_calls', sa.Column('user_id', sa.BigInteger(), nullable=True))
    op.execute("UPDATE model_calls SET user_id = (SELECT min(id) FROM users)")
    op.alter_column('model_calls', 'user_id', nullable=False)
    op.create_foreign_key('model_calls_user_id_fkey', 'model_calls', 'users', ['user_id'], ['id'])
    op.create_index(op.f('ix_model_calls_user_id'), 'model_calls', ['user_id'], unique=False)


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_index(op.f('ix_model_calls_user_id'), table_name='model_calls')
    op.drop_column('model_calls', 'user_id')
    op.drop_index('ix_users_email', table_name='users')
    op.drop_index('ix_users_name', table_name='users')
    op.drop_column('users', 'email')
    op.drop_column('users', 'password_hash')
    op.drop_index(op.f('ix_login_sessions_user_id'), table_name='login_sessions')
    op.drop_table('login_sessions')
