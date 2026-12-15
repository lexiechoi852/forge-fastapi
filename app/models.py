import datetime
import uuid

from sqlalchemy import TEXT, UUID, Column, Table
from sqlmodel import Field, Relationship, SQLModel
from sqlalchemy import Enum as SAEnum

from app.enums import ActivityType, TrackingType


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

    workout_exercises: list["WorkoutExercise"] = Relationship(back_populates="workout") 
    user_id: uuid.UUID = Field(foreign_key="neon_auth.user.id", index=True)

class Exercise(SQLModel, table=True):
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

    user_id: uuid.UUID = Field(foreign_key="neon_auth.user.id", index=True)
    workout_exercises: list["WorkoutExercise"] = Relationship(back_populates="exercise")


class WorkoutExercise(SQLModel, table=True):
    __tablename__: str = "workout_exercise"

    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    notes: str | None = Field(sa_type=TEXT, default=None)

    workout_id: uuid.UUID = Field(foreign_key="workout.id", index=True)
    workout: "Workout" = Relationship(back_populates="workout_exercises")
    exercise_id: uuid.UUID = Field(foreign_key="exercise.id", index=True)
    exercise: "Exercise" = Relationship(back_populates="workout_exercises")
    workout_sets: list['WorkoutSet'] = Relationship(back_populates="workout_exercise")

class WorkoutSet(SQLModel, table=True):
    __tablename__: str = "workout_set"
    
    id: uuid.UUID = Field(default_factory=uuid.uuid4, primary_key=True)
    reps: int | None = Field(default=None)
    duration: int | None = Field(default=None)

    workout_exercise_id: uuid.UUID = Field(foreign_key="workout_exercise.id", index=True)
    workout_exercise: "WorkoutExercise" = Relationship(back_populates="workout_sets")



neon_auth_user = Table(
    "user",
    SQLModel.metadata,
    Column("id", UUID, primary_key=True),
    schema="neon_auth",
)