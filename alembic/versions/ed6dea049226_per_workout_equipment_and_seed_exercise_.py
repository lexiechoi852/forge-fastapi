"""per-workout equipment and seed exercise catalog v1

Revision ID: ed6dea049226
Revises: 74ae62a827b1
Create Date: 2026-12-15 16:11:16.144341

"""
import uuid
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


# revision identifiers, used by Alembic.
revision: str = 'ed6dea049226'
down_revision: Union[str, Sequence[str], None] = '74ae62a827b1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Existing enum types, created by earlier migrations.
load_type_enum = postgresql.ENUM(name="load_type", create_type=False)
muscle_group_enum = postgresql.ENUM(name="muscle_group", create_type=False)
muscle_role_enum = postgresql.ENUM(name="muscle_role", create_type=False)
tracking_type_enum = postgresql.ENUM(name="tracking_type", create_type=False)


# ---------------------------------------------------------------------------
# Catalog v1, frozen. This data must never change once applied: a migration
# has to replay identically on every database. Catalog changes go in new
# migrations (catalog v2, ...).
#
# IDs are derived from names with uuid5, so a built-in has the same id on
# every database.
# ---------------------------------------------------------------------------

CATALOG_NAMESPACE = uuid.UUID("b0f9fa3a-b942-4305-a412-ab0fd9329861")


def family_id(name: str) -> uuid.UUID:
    return uuid.uuid5(CATALOG_NAMESPACE, f"family/{name}")


def exercise_id(name: str) -> uuid.UUID:
    return uuid.uuid5(CATALOG_NAMESPACE, f"exercise/{name}")


FAMILIES = [
    ("Squat", "Knee-dominant lower body: you sit down between your feet."),
    ("Lunge", "Single-leg and knee-dominant: step out or up, then drive through the front foot."),
    ("Hinge", "Hip-dominant: fold at the hips with a long spine, then drive them forward."),
    ("Horizontal push", "Press away from your chest."),
    ("Vertical push", "Press overhead."),
    ("Horizontal pull", "Row toward your torso."),
    ("Vertical pull", "Pull down from overhead, or hang from a bar."),
    ("Core", "Brace and control your trunk."),
]

BW, BB, DB, KB, MACHINE, CABLE, BAND = (
    "bodyweight", "barbell", "dumbbell", "kettlebell", "machine", "cable", "band",
)

# (family, variation, tracking type, equipment with default first, primary muscles, secondary muscles)
VARIATIONS = [
    ("Squat", "Bodyweight squat", "reps", [BW], ["quads", "glutes"], ["adductors", "core", "calves"]),
    ("Squat", "Back squat", "reps", [BB], ["quads", "glutes"], ["adductors", "hamstrings", "lower_back", "core"]),
    ("Squat", "Front squat", "reps", [BB], ["quads"], ["glutes", "upper_back", "core"]),
    ("Squat", "Goblet squat", "reps", [KB, DB], ["quads", "glutes"], ["core", "upper_back", "adductors"]),
    ("Squat", "Bulgarian split squat", "reps", [BW, DB, KB, BB], ["quads", "glutes"], ["adductors", "hamstrings", "calves"]),
    ("Lunge", "Walking lunge", "reps", [BW, DB, KB, BB], ["quads", "glutes"], ["adductors", "hamstrings", "calves"]),
    ("Lunge", "Reverse lunge", "reps", [BW, DB, KB, BB], ["glutes", "quads"], ["hamstrings", "adductors", "core"]),
    ("Lunge", "Step-up", "reps", [BW, DB, KB, BB], ["quads", "glutes"], ["hamstrings", "calves"]),
    ("Hinge", "Deadlift", "reps", [BB, DB, KB], ["glutes", "hamstrings", "lower_back"], ["quads", "upper_back", "forearms", "core"]),
    ("Hinge", "Romanian deadlift", "reps", [BB, DB, KB], ["hamstrings", "glutes"], ["lower_back", "forearms"]),
    ("Hinge", "Single-leg Romanian deadlift", "reps", [BW, DB, KB], ["hamstrings", "glutes"], ["core", "lower_back"]),
    ("Hinge", "Kettlebell swing", "reps", [KB], ["glutes", "hamstrings"], ["core", "lower_back", "shoulders"]),
    ("Hinge", "Hip thrust", "reps", [BW, BB, DB, MACHINE], ["glutes"], ["hamstrings", "core"]),
    ("Horizontal push", "Bench press", "reps", [BB, DB, MACHINE], ["chest", "triceps"], ["shoulders"]),
    ("Horizontal push", "Push-up", "reps", [BW], ["chest", "triceps"], ["shoulders", "core"]),
    ("Horizontal push", "Dip", "reps", [BW], ["chest", "triceps"], ["shoulders"]),
    ("Vertical push", "Overhead press", "reps", [BB, DB, KB, MACHINE], ["shoulders", "triceps"], ["upper_back", "core"]),
    ("Vertical push", "Pike push-up", "reps", [BW], ["shoulders", "triceps"], ["chest", "core"]),
    ("Horizontal pull", "Bent-over row", "reps", [BB, DB], ["upper_back", "lats"], ["biceps", "lower_back", "forearms"]),
    ("Horizontal pull", "One-arm row", "reps", [DB, KB, CABLE], ["lats", "upper_back"], ["biceps", "forearms"]),
    ("Horizontal pull", "Inverted row", "reps", [BW], ["upper_back", "lats"], ["biceps", "core"]),
    ("Horizontal pull", "Seated row", "reps", [CABLE, MACHINE], ["upper_back", "lats"], ["biceps", "forearms"]),
    ("Vertical pull", "Pull-up", "reps", [BW, BAND], ["lats", "biceps"], ["upper_back", "forearms", "core"]),
    ("Vertical pull", "Chin-up", "reps", [BW, BAND], ["lats", "biceps"], ["upper_back", "forearms"]),
    ("Vertical pull", "Lat pulldown", "reps", [CABLE, MACHINE], ["lats"], ["biceps", "upper_back"]),
    ("Vertical pull", "Dead hang", "duration", [BW], ["forearms"], ["lats", "shoulders"]),
    ("Core", "High plank", "duration", [BW], ["core"], ["shoulders", "triceps", "glutes"]),
    ("Core", "Low plank", "duration", [BW], ["core"], ["shoulders", "glutes"]),
    ("Core", "High side plank", "duration", [BW], ["core"], ["shoulders", "triceps", "glutes"]),
    ("Core", "Low side plank", "duration", [BW], ["core"], ["shoulders", "glutes"]),
    ("Core", "Hanging leg raise", "reps", [BW], ["core"], ["forearms"]),
    ("Core", "Dead bug", "reps", [BW], ["core"], []),
    ("Core", "Bird dog", "reps", [BW], ["core"], ["glutes", "lower_back", "shoulders"]),
]

# Decision 2a: user exercises that become built-ins (user's name -> built-in name).
MERGE_INTO_CATALOG = {
    "Bench press": "Bench press",
    "Squat": "Back squat",
}


family_table = sa.table(
    "exercise_family",
    sa.column("id", sa.Uuid()),
    sa.column("name", sa.String()),
    sa.column("description", sa.TEXT()),
)
exercise_table = sa.table(
    "exercise",
    sa.column("id", sa.Uuid()),
    sa.column("name", sa.String()),
    sa.column("description", sa.TEXT()),
    sa.column("tracking_type", tracking_type_enum),
    sa.column("family_id", sa.Uuid()),
    sa.column("user_id", sa.Uuid()),
)
muscle_table = sa.table(
    "exercise_muscle",
    sa.column("exercise_id", sa.Uuid()),
    sa.column("muscle", muscle_group_enum),
    sa.column("role", muscle_role_enum),
)
load_table = sa.table(
    "exercise_load",
    sa.column("exercise_id", sa.Uuid()),
    sa.column("load_type", load_type_enum),
    sa.column("position", sa.Integer()),
)


def upgrade() -> None:
    """Upgrade schema."""

    # 1. Replace the single exercise.load_type with a list of allowed
    #    equipment. Any value in the old column becomes that exercise's
    #    default (position 1) before the column is dropped.
    op.create_table(
        "exercise_load",
        sa.Column("exercise_id", sa.Uuid(), nullable=False),
        sa.Column("load_type", load_type_enum, nullable=False),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["exercise_id"],
            ["exercise.id"],
            name="fk_exercise_load_exercise_id",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("exercise_id", "load_type"),
        sa.UniqueConstraint("exercise_id", "position", name="uq_exercise_load_exercise_id_position"),
        sa.CheckConstraint("position >= 1", name="ck_exercise_load_position_positive"),
    )
    op.execute(
        sa.text(
            """
            INSERT INTO exercise_load (exercise_id, load_type, position)
            SELECT id, load_type, 1 FROM exercise WHERE load_type IS NOT NULL
            """
        )
    )
    op.drop_column("exercise", "load_type")

    # 2. Record which equipment was used in each workout (NULL = not recorded).
    op.add_column(
        "workout_exercise",
        sa.Column("load_type", load_type_enum, nullable=True),
    )

    # 3. Seed catalog v1: families, variations, muscles and equipment.
    op.bulk_insert(
        family_table,
        [{"id": family_id(name), "name": name, "description": description} for name, description in FAMILIES],
    )
    op.bulk_insert(
        exercise_table,
        [
            {
                "id": exercise_id(name),
                "name": name,
                "description": None,
                "tracking_type": tracking,
                "family_id": family_id(family),
                "user_id": None,
            }
            for family, name, tracking, _, _, _ in VARIATIONS
        ],
    )
    op.bulk_insert(
        muscle_table,
        [
            {"exercise_id": exercise_id(name), "muscle": muscle, "role": role}
            for _, name, _, _, primary, secondary in VARIATIONS
            for role, muscles in (("primary", primary), ("secondary", secondary))
            for muscle in muscles
        ],
    )
    op.bulk_insert(
        load_table,
        [
            {"exercise_id": exercise_id(name), "load_type": load, "position": position}
            for _, name, _, loads, _, _ in VARIATIONS
            for position, load in enumerate(loads, start=1)
        ],
    )

    # 4. Decision 2a: point workouts at the built-in variation, then delete
    #    the user's duplicate rows.
    for user_name, builtin_name in MERGE_INTO_CATALOG.items():
        op.execute(
            sa.text(
                """
                UPDATE workout_exercise
                SET exercise_id = :builtin_id
                FROM exercise
                WHERE workout_exercise.exercise_id = exercise.id
                  AND exercise.user_id IS NOT NULL
                  AND exercise.name = :user_name
                """
            ).bindparams(builtin_id=exercise_id(builtin_name), user_name=user_name)
        )
        op.execute(
            sa.text(
                "DELETE FROM exercise WHERE user_id IS NOT NULL AND name = :user_name"
            ).bindparams(user_name=user_name)
        )

    # 5. Every exercise now has a family; make it required. If a user had
    #    another exercise without a family, stop rather than guess one.
    op.execute(
        sa.text(
            """
            DO $$
            BEGIN
                IF EXISTS (SELECT 1 FROM exercise WHERE family_id IS NULL) THEN
                    RAISE EXCEPTION 'Some exercises have no family; assign one before this migration.';
                END IF;
            END $$;
            """
        )
    )
    op.alter_column(
        "exercise",
        "family_id",
        existing_type=sa.Uuid(),
        nullable=False,
    )


def downgrade() -> None:
    """Downgrade schema."""

    # 1. Restore exercise.load_type from each variation's default equipment.
    op.add_column(
        "exercise",
        sa.Column("load_type", load_type_enum, nullable=True),
    )
    op.execute(
        sa.text(
            """
            UPDATE exercise
            SET load_type = exercise_load.load_type
            FROM exercise_load
            WHERE exercise_load.exercise_id = exercise.id
              AND exercise_load.position = 1
            """
        )
    )
    op.alter_column(
        "exercise",
        "family_id",
        existing_type=sa.Uuid(),
        nullable=True,
    )

    # 2. Keep logged workouts: copy each built-in a user has logged into a
    #    row that user owns, and point their workouts at it.
    op.execute(
        sa.text(
            """
            INSERT INTO exercise (id, name, description, tracking_type, family_id, load_type, user_id)
            SELECT DISTINCT ON (workout.user_id, builtin.id)
                gen_random_uuid(), builtin.name, builtin.description, builtin.tracking_type,
                NULL, builtin.load_type, workout.user_id
            FROM workout_exercise
            JOIN workout ON workout.id = workout_exercise.workout_id
            JOIN exercise AS builtin ON builtin.id = workout_exercise.exercise_id
            WHERE builtin.user_id IS NULL
            ON CONFLICT ON CONSTRAINT uq_exercise_user_id_name DO NOTHING
            """
        )
    )
    op.execute(
        sa.text(
            """
            UPDATE workout_exercise
            SET exercise_id = mine.id
            FROM workout, exercise AS builtin, exercise AS mine
            WHERE workout.id = workout_exercise.workout_id
              AND builtin.id = workout_exercise.exercise_id
              AND builtin.user_id IS NULL
              AND mine.user_id = workout.user_id
              AND mine.name = builtin.name
            """
        )
    )

    # 3. Detach user variations from catalog families, then remove the
    #    catalog (muscles and equipment go with it via ON DELETE CASCADE).
    op.execute(sa.text("UPDATE exercise SET family_id = NULL WHERE user_id IS NOT NULL"))
    op.execute(sa.text("DELETE FROM exercise WHERE user_id IS NULL"))
    op.execute(
        sa.text("DELETE FROM exercise_family WHERE id = ANY(:ids)").bindparams(
            sa.bindparam("ids", [family_id(name) for name, _ in FAMILIES], type_=postgresql.ARRAY(sa.Uuid()))
        )
    )

    # 4. Drop the equipment structures.
    op.drop_column("workout_exercise", "load_type")
    op.drop_table("exercise_load")
