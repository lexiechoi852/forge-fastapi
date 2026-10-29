
"""add exercise table and enums

Revision ID: a49d6f2c02a0
Revises: 5790ab55fc90
Create Date: 2026-10-27 19:10:20.251557
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = "a49d6f2c02a0"
down_revision: Union[str, Sequence[str], None] = "5790ab55fc90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


activity_type_enum = postgresql.ENUM(
    "strength_training",
    "bouldering",
    "badminton",
    name="activity_type",
    create_type=False,
)

tracking_type_enum = postgresql.ENUM(
    "reps",
    "duration",
    name="tracking_type",
    create_type=False,
)


def upgrade() -> None:
    """Upgrade schema."""

    # 1. Create PostgreSQL enum types before using them.
    bind = op.get_bind()
    activity_type_enum.create(bind, checkfirst=True)
    tracking_type_enum.create(bind, checkfirst=True)

    # 2. Add activity_type as nullable first, so existing
    #    workout records can be backfilled.
    op.add_column(
        "workout",
        sa.Column(
            "activity_type",
            activity_type_enum,
            nullable=True,
        ),
    )

    op.execute(
        sa.text(
            """
            UPDATE workout
            SET activity_type = 'strength_training'
            WHERE activity_type IS NULL
            """
        )
    )

    op.alter_column(
        "workout",
        "activity_type",
        existing_type=activity_type_enum,
        nullable=False,
    )

    op.create_index(
        "ix_workout_activity_type",
        "workout",
        ["activity_type"],
        unique=False,
    )

    # 3. Create the exercise table.
    op.create_table(
        "exercise",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("description", sa.TEXT(), nullable=True),
        sa.Column(
            "tracking_type",
            tracking_type_enum,
            nullable=False,
        ),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["neon_auth.user.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_index("ix_exercise_name", "exercise", ["name"])
    op.create_index(
        "ix_exercise_tracking_type",
        "exercise",
        ["tracking_type"],
    )
    op.create_index("ix_exercise_user_id", "exercise", ["user_id"])

    # 4. Add exercise_id to workout_exercise.
    #    This assumes the table currently contains no rows.
    op.add_column(
        "workout_exercise",
        sa.Column("exercise_id", sa.Uuid(), nullable=False),
    )

    op.create_index(
        "ix_workout_exercise_exercise_id",
        "workout_exercise",
        ["exercise_id"],
    )

    op.create_foreign_key(
        "fk_workout_exercise_exercise_id",
        "workout_exercise",
        "exercise",
        ["exercise_id"],
        ["id"],
    )


def downgrade() -> None:
    """Downgrade schema."""

    op.drop_constraint(
        "fk_workout_exercise_exercise_id",
        "workout_exercise",
        type_="foreignkey",
    )

    op.drop_index(
        "ix_workout_exercise_exercise_id",
        table_name="workout_exercise",
    )
    op.drop_column("workout_exercise", "exercise_id")

    op.drop_index(
        "ix_workout_activity_type",
        table_name="workout",
    )
    op.drop_column("workout", "activity_type")

    op.drop_index("ix_exercise_user_id", table_name="exercise")
    op.drop_index("ix_exercise_tracking_type", table_name="exercise")
    op.drop_index("ix_exercise_name", table_name="exercise")
    op.drop_table("exercise")

    # Drop enum types only after their dependent columns are gone.
    bind = op.get_bind()
    tracking_type_enum.drop(bind, checkfirst=True)
    activity_type_enum.drop(bind, checkfirst=True)
