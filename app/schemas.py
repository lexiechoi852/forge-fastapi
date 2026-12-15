import datetime
import uuid
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.enums import ActivityType, LoadType, MuscleGroup, TrackingType

class WorkoutSetCreate(BaseModel):
    reps: int | None = Field(default=None, gt=0)
    duration: int | None = Field(default=None, gt=0)
    weight_kg: Decimal | None = Field(default=None, ge=0, max_digits=6, decimal_places=2)

class WorkoutExerciseCreate(BaseModel):
    exercise_id: uuid.UUID
    notes: str | None = None
    # The equipment used this time; must be one the variation allows.
    load_type: LoadType | None = None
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
    family_id: uuid.UUID
    # Equipment this variation can be done with; the first one is the default.
    load_types: list[LoadType] = Field(min_length=1)

    @field_validator("load_types")
    @classmethod
    def load_types_are_unique(cls, value: list[LoadType]) -> list[LoadType]:
        if len(set(value)) != len(value):
            raise ValueError("Each load type may appear only once.")
        return value

class ExerciseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    tracking_type: TrackingType

class VariationRead(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    tracking_type: TrackingType
    is_custom: bool
    load_types: list[LoadType]
    primary_muscles: list[MuscleGroup]
    secondary_muscles: list[MuscleGroup]

class ExerciseFamilyRead(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    variations: list[VariationRead]

class WorkoutSetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    position: int
    reps: int | None
    duration: int | None
    # Sent as a JSON number (pydantic would send a Decimal as a string).
    weight_kg: float | None

class WorkoutExerciseRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    notes: str | None
    load_type: LoadType | None
    exercise: ExerciseRead
    sets: list[WorkoutSetRead] = Field(validation_alias="workout_sets")

class WorkoutRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    date: datetime.date
    notes: str | None
    activity_type: ActivityType
    exercises: list[WorkoutExerciseRead] = Field(validation_alias="workout_exercises")

