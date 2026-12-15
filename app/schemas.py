import datetime
import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.enums import ActivityType, TrackingType

class WorkoutSetCreate(BaseModel):
    reps: int | None = Field(default=None, gt=0)
    duration: int | None = Field(default=None, gt=0)

class WorkoutExerciseCreate(BaseModel):
    exercise_id: uuid.UUID
    notes: str | None = None
    sets: list[WorkoutSetCreate] = Field(default_factory=list)

class WorkoutCreate(BaseModel):
    date: datetime.date
    notes: str | None = None
    activity_type: ActivityType = ActivityType.STRENGTH_TRAINING
    exercises: list[WorkoutExerciseCreate] = Field(default_factory=list)

class ExerciseCreate(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    description: str | None = None
    tracking_type: TrackingType

class ExerciseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    tracking_type: TrackingType

class WorkoutSetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    reps: int | None
    duration: int | None

class WorkoutExerciseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    notes: str | None
    exercise: ExerciseRead
    sets: list[WorkoutSetRead] = Field(validation_alias="workout_sets")

class WorkoutRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    date: datetime.date
    notes: str | None
    activity_type: ActivityType
    exercises: list[WorkoutExerciseRead] = Field(validation_alias="workout_exercises")

