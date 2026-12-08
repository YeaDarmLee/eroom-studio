"""Record changes made to monthly rent payment checks."""
from alembic import op
import sqlalchemy as sa


revision = 'e12f02rentlog'
down_revision = 'a8c3e5f1ownaddr01'
branch_labels = None
depends_on = None


def upgrade():
    bind = op.get_bind()
    schema = sa.inspect(bind)
    table = 'rent_payment_history'
    if not schema.has_table(table):
        # MySQL requires the foreign key to match the deployed ID's signedness.
        contract_id_type = next(c['type'] for c in schema.get_columns('contracts') if c['name'] == 'id')
        admin_id_type = next(c['type'] for c in schema.get_columns('users') if c['name'] == 'id')
        op.create_table(
            table,
            sa.Column('id', sa.Integer(), primary_key=True),
            sa.Column('contract_id', contract_id_type, nullable=False),
            sa.Column('month', sa.String(7), nullable=False),
            sa.Column('is_paid', sa.Boolean(), nullable=False),
            sa.Column('admin_id', admin_id_type, nullable=False),
            sa.Column('admin_name', sa.String(64)),
            sa.Column('changed_at', sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(['contract_id'], ['contracts.id'], name='fk_rent_payment_history_contract'),
        )
    index = 'ix_rent_payment_history_contract_id'
    if not any(item['name'] == index for item in schema.get_indexes(table)):
        op.create_index(index, table, ['contract_id'])


def downgrade():
    op.drop_table('rent_payment_history')
