"""order exercise families

Revision ID: ffea943d93b5
Revises: ed6dea049226
Create Date: 2026-12-15 16:20:24.156259

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ffea943d93b5'
down_revision: Union[str, Sequence[str], None] = 'ed6dea049226'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


TRAINING_ORDER = [
    "Squat",
    "Lunge",
    "Hinge",
    "Horizontal push",
    "Vertical push",
    "Horizontal pull",
    "Vertical pull",
    "Core",
]


def upgrade() -> None:
    """Upgrade schema."""

    # 1. Add position as nullable first, so existing families can be numbered.
    op.add_column(
        "exercise_family",
        sa.Column("position", sa.Integer(), nullable=True),
    )

    # 2. Number families in training order; any family not in the list
    #    follows, alphabetically. The list is a constant written into the SQL
    #    (not a bound parameter) so that `alembic upgrade --sql` can print it.
    training_order = ", ".join("'" + name.replace("'", "''") + "'" for name in TRAINING_ORDER)
    op.execute(
        f"""
        UPDATE exercise_family
        SET position = numbered.position
        FROM (
            SELECT id, row_number() OVER (
                ORDER BY array_position(ARRAY[{training_order}]::text[], name) NULLS LAST, name
            ) AS position
            FROM exercise_family
        ) AS numbered
        WHERE exercise_family.id = numbered.id
        """
    )

    # 3. Make it required, unique and positive.
    op.alter_column(
        "exercise_family",
        "position",
        existing_type=sa.Integer(),
        nullable=False,
    )
    op.create_unique_constraint("uq_exercise_family_position", "exercise_family", ["position"])
    op.create_check_constraint(
        "ck_exercise_family_position_positive",
        "exercise_family",
        "position >= 1",
    )


def downgrade() -> None:
    """Downgrade schema."""

    op.drop_constraint("ck_exercise_family_position_positive", "exercise_family", type_="check")
    op.drop_constraint("uq_exercise_family_position", "exercise_family", type_="unique")
    op.drop_column("exercise_family", "position")
