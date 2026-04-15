"""add tag column to nickname_lookup

Lets a nickname resolve to a *category* (a retrieval_documents.tags filter)
instead of a single show — needed for one-to-many concepts like Tweezerfest
where the term applies to dozens of shows. Show-pinning nicknames continue
to use show_id; either column may be set, but at least one must be.

Revision ID: fc86757adc34
Revises: bf8238491889
Create Date: 2026-04-14 20:48:30.340389

"""
from collections.abc import Sequence
from typing import Union

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "fc86757adc34"
down_revision: Union[str, Sequence[str], None] = "bf8238491889"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "nickname_lookup",
        sa.Column("tag", sa.String(length=64), nullable=True),
    )
    op.create_check_constraint(
        "nickname_lookup_target_present",
        "nickname_lookup",
        "performance_id IS NOT NULL OR show_id IS NOT NULL OR tag IS NOT NULL",
    )


def downgrade() -> None:
    op.drop_constraint("nickname_lookup_target_present", "nickname_lookup", type_="check")
    op.drop_column("nickname_lookup", "tag")
