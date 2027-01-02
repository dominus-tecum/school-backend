"""authority fields (KHDA / ADEK / SPEA / MoE)

Revision ID: c9d0e1f2a3b4
Revises: b8c9d0e1f2a3
Create Date: 2027-01-02 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'c9d0e1f2a3b4'
down_revision: Union[str, Sequence[str], None] = 'b8c9d0e1f2a3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # students
    op.add_column('students', sa.Column('full_name_arabic', sa.String(length=200), nullable=True))
    op.add_column('students', sa.Column('emirates_id', sa.String(length=15), nullable=True))
    op.add_column('students', sa.Column('nationality', sa.String(length=100), nullable=True))
    op.add_column('students', sa.Column('religion', sa.String(length=50), nullable=True))
    op.add_column('students', sa.Column('place_of_birth', sa.String(length=100), nullable=True))
    op.add_column('students', sa.Column('country_of_birth', sa.String(length=100), nullable=True))
    op.add_column('students', sa.Column('passport_number', sa.String(length=50), nullable=True))
    op.add_column('students', sa.Column('passport_expiry', sa.Date(), nullable=True))
    op.add_column('students', sa.Column('address', sa.Text(), nullable=True))
    op.add_column('students', sa.Column('is_student_of_determination', sa.Boolean(), nullable=True))
    op.add_column('students', sa.Column('sen_category', sa.String(length=100), nullable=True))
    op.add_column('students', sa.Column('sen_sub_category', sa.String(length=100), nullable=True))
    op.add_column('students', sa.Column('sen_severity', sa.String(length=50), nullable=True))
    op.add_column('students', sa.Column('has_iep', sa.Boolean(), nullable=True))

    # guardians
    op.add_column('guardians', sa.Column('emirates_id', sa.String(length=15), nullable=True))
    op.add_column('guardians', sa.Column('nationality', sa.String(length=100), nullable=True))
    op.add_column('guardians', sa.Column('contract_signed', sa.Boolean(), nullable=True))
    op.add_column('guardians', sa.Column('contract_signed_at', sa.DateTime(timezone=True), nullable=True))

    # staff
    op.add_column('staff', sa.Column('emirates_id', sa.String(length=15), nullable=True))
    op.add_column('staff', sa.Column('nationality', sa.String(length=100), nullable=True))
    op.add_column('staff', sa.Column('gender', sa.String(length=10), nullable=True))
    op.add_column('staff', sa.Column('birth_date', sa.Date(), nullable=True))
    op.add_column('staff', sa.Column('qualification', sa.String(length=200), nullable=True))
    op.add_column('staff', sa.Column('license_number', sa.String(length=100), nullable=True))
    op.add_column('staff', sa.Column('license_expiry', sa.Date(), nullable=True))
    op.add_column('staff', sa.Column('joining_date', sa.Date(), nullable=True))


def downgrade() -> None:
    for tbl, cols in [
        ('staff', ['joining_date', 'license_expiry', 'license_number', 'qualification',
                   'birth_date', 'gender', 'nationality', 'emirates_id']),
        ('guardians', ['contract_signed_at', 'contract_signed', 'nationality', 'emirates_id']),
        ('students', ['has_iep', 'sen_severity', 'sen_sub_category', 'sen_category',
                      'is_student_of_determination', 'address', 'passport_expiry',
                      'passport_number', 'country_of_birth', 'place_of_birth', 'religion',
                      'nationality', 'emirates_id', 'full_name_arabic']),
    ]:
        for c in cols:
            op.drop_column(tbl, c)