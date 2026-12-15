"""add exercise families, muscles, load type, set weight and position

Revision ID: 74ae62a827b1
Revises: a49d6f2c02a0
Create Date: 2026-12-15 15:43:32.915189

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = '74ae62a827b1'
down_revision: Union[str, Sequence[str], None] = 'a49d6f2c02a0'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


load_type_enum = postgresql.ENUM(
    "bodyweight",
    "barbell",
    "dumbbell",
    "kettlebell",
    "machine",
    "cable",
    "band",
    name="load_type",
    create_type=False,
)

muscle_group_enum = postgresql.ENUM(
    "quads",
    "glutes",
    "hamstrings",
    "adductors",
    "calves",
    "core",
    "lower_back",
    "upper_back",
    "lats",
    "chest",
    "shoulders",
    "biceps",
    "triceps",
    "forearms",
    name="muscle_group",
    create_type=False,
)

muscle_role_enum = postgresql.ENUM(
    "primary",
    "secondary",
    name="muscle_role",
    create_type=False,
)


def upgrade() -> None:
    """Upgrade schema."""

    # 1. Create the new enum types before any column uses them.
    bind = op.get_bind()
    load_type_enum.create(bind, checkfirst=True)
    muscle_group_enum.create(bind, checkfirst=True)
    muscle_role_enum.create(bind, checkfirst=True)

    # 2. Create exercise_family: Squat, Hinge, Horizontal push, ...
    op.create_table(
        "exercise_family",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("description", sa.TEXT(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("name", name="uq_exercise_family_name"),
    )

    # 3. Turn exercise into a variation: it belongs to a family, has a load
    #    type, and may have no owner (a built-in variation).
    #    family_id and load_type stay nullable here; the catalog seed in the
    #    next migration fills them for every row and then makes them required.
    op.add_column(
        "exercise",
        sa.Column("family_id", sa.Uuid(), nullable=True),
    )
    op.create_index("ix_exercise_family_id", "exercise", ["family_id"])
    op.create_foreign_key(
        "fk_exercise_family_id",
        "exercise",
        "exercise_family",
        ["family_id"],
        ["id"],
    )

    op.add_column(
        "exercise",
        sa.Column("load_type", load_type_enum, nullable=True),
    )

    op.alter_column(
        "exercise",
        "user_id",
        existing_type=sa.Uuid(),
        nullable=True,
    )

    # One name per owner. NULLS NOT DISTINCT makes two built-in rows
    # (user_id NULL) with the same name a duplicate too (Postgres 15+).
    op.create_unique_constraint(
        "uq_exercise_user_id_name",
        "exercise",
        ["user_id", "name"],
        postgresql_nulls_not_distinct=True,
    )

    # 4. Create exercise_muscle: which muscles each variation trains.
    op.create_table(
        "exercise_muscle",
        sa.Column("exercise_id", sa.Uuid(), nullable=False),
        sa.Column("muscle", muscle_group_enum, nullable=False),
        sa.Column("role", muscle_role_enum, nullable=False),
        sa.ForeignKeyConstraint(
            ["exercise_id"],
            ["exercise.id"],
            name="fk_exercise_muscle_exercise_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("exercise_id", "muscle"),
    )
    op.create_index("ix_exercise_muscle_muscle", "exercise_muscle", ["muscle"])

    # 5. Add weight (kilograms) to workout_set.
    op.add_column(
        "workout_set",
        sa.Column("weight_kg", sa.Numeric(6, 2), nullable=True),
    )
    op.create_check_constraint(
        "ck_workout_set_weight_kg_non_negative",
        "workout_set",
        "weight_kg >= 0",
    )

    # 6. Add position to workout_set, nullable first so existing sets can be
    #    numbered. Their original order was never stored, so existing sets are
    #    numbered by id: stable, but not necessarily the order they were logged.
    op.add_column(
        "workout_set",
        sa.Column("position", sa.Integer(), nullable=True),
    )
    op.execute(
        sa.text(
            """
            UPDATE workout_set
            SET position = numbered.position
            FROM (
                SELECT id, row_number() OVER (
                    PARTITION BY workout_exercise_id ORDER BY id
                ) AS position
                FROM workout_set
            ) AS numbered
            WHERE workout_set.id = numbered.id
            """
        )
    )
    op.alter_column(
        "workout_set",
        "position",
        existing_type=sa.Integer(),
        nullable=False,
    )
    op.create_check_constraint(
        "ck_workout_set_position_positive",
        "workout_set",
        "position >= 1",
    )


def downgrade() -> None:
    """Downgrade schema."""

    # Built-in variations have no owner, which the old schema cannot hold.
    # Refuse instead of deleting them; downgrade the catalog seed first.
    op.execute(
        sa.text(
            """
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM exercise WHERE user_id IS NULL) THEN
                    RAISE EXCEPTION 'Downgrade blocked: built-in exercises exist. Downgrade the catalog seed first.';
                END IF;
            END $$;
            """
        )
    )

    op.drop_constraint("ck_workout_set_position_positive", "workout_set", type_="check")
    op.drop_column("workout_set", "position")
    op.drop_constraint("ck_workout_set_weight_kg_non_negative", "workout_set", type_="check")
    op.drop_column("workout_set", "weight_kg")

    op.drop_index("ix_exercise_muscle_muscle", table_name="exercise_muscle")
    op.drop_table("exercise_muscle")

    op.drop_constraint("uq_exercise_user_id_name", "exercise", type_="unique")
    op.alter_column(
        "exercise",
        "user_id",
        existing_type=sa.Uuid(),
        nullable=False,
    )
    op.drop_column("exercise", "load_type")
    op.drop_constraint("fk_exercise_family_id", "exercise", type_="foreignkey")
    op.drop_index("ix_exercise_family_id", table_name="exercise")
    op.drop_column("exercise", "family_id")

    op.drop_table("exercise_family")

    # Drop enum types only after their dependent columns are gone.
    bind = op.get_bind()
    muscle_role_enum.drop(bind, checkfirst=True)
    muscle_group_enum.drop(bind, checkfirst=True)
    load_type_enum.drop(bind, checkfirst=True)
