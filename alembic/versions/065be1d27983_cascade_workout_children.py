"""cascade workout children

Deleting a workout now removes its exercises, and deleting a workout
exercise removes its sets, inside Postgres (ON DELETE CASCADE). Before,
both foreign keys used NO ACTION, so a workout with exercises could not be
deleted at all. This changes constraints only; no rows are touched.

Revision ID: 065be1d27983
Revises: ffea943d93b5
Create Date: 2026-12-16

"""
from typing import Sequence, Union

from alembic import op


revision: str = "065be1d27983"
down_revision: Union[str, Sequence[str], None] = "ffea943d93b5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# (constraint, child table, child column, parent table), named as Postgres
# named them when the tables were created.
FOREIGN_KEYS = [
    ("workout_exercise_workout_id_fkey", "workout_exercise", "workout_id", "workout"),
    ("workout_set_workout_exercise_id_fkey", "workout_set", "workout_exercise_id", "workout_exercise"),
]


def _recreate(ondelete: str | None) -> None:
    for name, table, column, parent in FOREIGN_KEYS:
        op.drop_constraint(name, table, type_="foreignkey")
        op.create_foreign_key(name, table, parent, [column], ["id"], ondelete=ondelete)


def upgrade() -> None:
    _recreate(ondelete="CASCADE")


def downgrade() -> None:
    # Back to the default, NO ACTION: a parent with children cannot be deleted.
    _recreate(ondelete=None)
