import datetime
import uuid

from pydantic import BaseModel, Field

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
    name: str
    description: str | None = None
    tracking_type: TrackingType

class WorkoutRead(BaseModel):
    id: uuid.UUID

