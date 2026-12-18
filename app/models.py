import datetime
import uuid
from decimal import Decimal
from enum import Enum

from sqlalchemy import TEXT, UUID, CheckConstraint, Column, Table, UniqueConstraint
from sqlmodel import Field, Relationship, SQLModel
from sqlalchemy import Enum as SAEnum

from app.enums import ActivityType, LoadType, MuscleGroup, MuscleRole, TrackingType


def _pg_enum(enum_cls: type[Enum], name: str) -> SAEnum:
    """A Postgres enum that stores each member's value, like the enums above."""
    return SAEnum(
        enum_cls,
        name=name,
        values_callable=lambda members: [member.value for member in members],
    )


class Workout(SQLModel, table=True):
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    date: datetime.date
    notes: str | None = Field(sa_type=TEXT, default=None)
    activity_type: ActivityType = Field(
        default=ActivityType.STRENGTH_TRAINING,
        index=True,
        sa_type=SAEnum(
            ActivityType,
            name="activity_type",
            values_callable=lambda enum_cls: [
                member.value for member in enum_cls
            ],
        ),
    )

    # Postgres removes a workout's exercises and sets (ON DELETE CASCADE); the ORM
    # leaves that to it instead of loading the children first.
    workout_exercises: list["WorkoutExercise"] = Relationship(
        back_populates="workout", passive_deletes="all"
    )
    user_id: uuid.UUID = Field(foreign_key="neon_auth.user.id", index=True)

class ExerciseFamily(SQLModel, table=True):
    __tablename__ = "exercise_family"  # pyright: ignore[reportAssignmentType]  (SQLModel types this as declared_attr)
    __table_args__ = (
        UniqueConstraint("name", name="uq_exercise_family_name"),
        UniqueConstraint("position", name="uq_exercise_family_position"),
        CheckConstraint("position >= 1", name="ck_exercise_family_position_positive"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str
    description: str | None = Field(default=None, sa_type=TEXT)
    # Display order: training order (Squat, Lunge, Hinge, pushes, pulls, Core).
    position: int

    exercises: list["Exercise"] = Relationship(back_populates="family")

class Exercise(SQLModel, table=True):
    # A variation inside a family. user_id NULL marks a built-in variation shared by everyone.
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "name",
            name="uq_exercise_user_id_name",
            postgresql_nulls_not_distinct=True,
        ),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    name: str = Field(index=True)
    description: str | None = Field(default=None, sa_type=TEXT)
    tracking_type: TrackingType = Field(
        index=True,
        sa_type=SAEnum(
            TrackingType,
            name="tracking_type",
            values_callable=lambda enum_cls: [
                member.value for member in enum_cls
            ],
        ),
    )

    family_id: uuid.UUID = Field(foreign_key="exercise_family.id", index=True)
    family: "ExerciseFamily" = Relationship(back_populates="exercises")

    user_id: uuid.UUID | None = Field(default=None, foreign_key="neon_auth.user.id", index=True)
    workout_exercises: list["WorkoutExercise"] = Relationship(back_populates="exercise")
    muscles: list["ExerciseMuscle"] = Relationship(back_populates="exercise", cascade_delete=True)
    loads: list["ExerciseLoad"] = Relationship(
        back_populates="exercise",
        cascade_delete=True,
        sa_relationship_kwargs={"order_by": "ExerciseLoad.position"},
    )


class ExerciseLoad(SQLModel, table=True):
    # Equipment a variation can be done with. Position 1 is the default.
    __tablename__ = "exercise_load"  # pyright: ignore[reportAssignmentType]  (SQLModel types this as declared_attr)
    __table_args__ = (
        UniqueConstraint("exercise_id", "position", name="uq_exercise_load_exercise_id_position"),
        CheckConstraint("position >= 1", name="ck_exercise_load_position_positive"),
    )

    exercise_id: uuid.UUID = Field(foreign_key="exercise.id", primary_key=True, ondelete="CASCADE")
    load_type: LoadType = Field(primary_key=True, sa_type=_pg_enum(LoadType, "load_type"))
    position: int

    exercise: "Exercise" = Relationship(back_populates="loads")


class ExerciseMuscle(SQLModel, table=True):
    __tablename__ = "exercise_muscle"  # pyright: ignore[reportAssignmentType]  (SQLModel types this as declared_attr)

    exercise_id: uuid.UUID = Field(foreign_key="exercise.id", primary_key=True, ondelete="CASCADE")
    muscle: MuscleGroup = Field(primary_key=True, index=True, sa_type=_pg_enum(MuscleGroup, "muscle_group"))
    role: MuscleRole = Field(sa_type=_pg_enum(MuscleRole, "muscle_role"))

    exercise: "Exercise" = Relationship(back_populates="muscles")


class WorkoutExercise(SQLModel, table=True):
    __tablename__ = "workout_exercise"  # pyright: ignore[reportAssignmentType]  (SQLModel types this as declared_attr)

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    notes: str | None = Field(sa_type=TEXT, default=None)

    workout_id: uuid.UUID = Field(foreign_key="workout.id", index=True, ondelete="CASCADE")
    workout: "Workout" = Relationship(back_populates="workout_exercises")
    exercise_id: uuid.UUID = Field(foreign_key="exercise.id", index=True)
    exercise: "Exercise" = Relationship(back_populates="workout_exercises")
    # The equipment used this time; NULL when it was not recorded.
    load_type: LoadType | None = Field(default=None, sa_type=_pg_enum(LoadType, "load_type"))
    workout_sets: list['WorkoutSet'] = Relationship(
        back_populates="workout_exercise",
        passive_deletes="all",
        sa_relationship_kwargs={"order_by": "WorkoutSet.position"},
    )

class WorkoutSet(SQLModel, table=True):
    __tablename__ = "workout_set"  # pyright: ignore[reportAssignmentType]  (SQLModel types this as declared_attr)
    __table_args__ = (
        CheckConstraint("weight_kg >= 0", name="ck_workout_set_weight_kg_non_negative"),
        CheckConstraint("position >= 1", name="ck_workout_set_position_positive"),
    )

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    position: int
    reps: int | None = Field(default=None)
    duration: int | None = Field(default=None)
    weight_kg: Decimal | None = Field(default=None, max_digits=6, decimal_places=2)

    workout_exercise_id: uuid.UUID = Field(
        foreign_key="workout_exercise.id", index=True, ondelete="CASCADE"
    )
    workout_exercise: "WorkoutExercise" = Relationship(back_populates="workout_sets")



neon_auth_user = Table(
    "user",
    SQLModel.metadata,
    Column("id", UUID, primary_key=True),
    schema="neon_auth",
)