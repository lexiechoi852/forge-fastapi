import uuid
from typing import Any, cast

from sqlalchemy.orm import QueryableAttribute, selectinload
from sqlmodel import Session, col, select

from app.models import Workout, WorkoutExercise, WorkoutSet
from app.schemas import WorkoutCreate, WorkoutExerciseCreate, WorkoutSetCreate



def _relationship(attribute: object) -> QueryableAttribute[Any]:
    # SQLModel types a relationship as its loaded value (list[...] or a model),
    # but on the class it is the SQLAlchemy attribute that loader options need.
    return cast(QueryableAttribute[Any], attribute)


def get_workouts(session: Session, user_id: uuid.UUID) -> list[Workout]:
    workout_exercises = selectinload(_relationship(Workout.workout_exercises))
    statement = (
        select(Workout)
        .where(Workout.user_id == user_id)
        .order_by(col(Workout.date).desc())
        .options(
            workout_exercises.selectinload(_relationship(WorkoutExercise.exercise)),
            workout_exercises.selectinload(_relationship(WorkoutExercise.workout_sets)),
        )
    )
    return list(session.exec(statement).all())


def create_workout(session: Session, user_id: uuid.UUID, input: WorkoutCreate):
    workout = _build_workout(user_id, input)
    session.add(workout)

    try:
        session.flush()
        
        for exercise in input.exercises:
            workout_exercise = _build_workout_exercise(workout.id, exercise)
            session.add(workout_exercise)
            session.flush()

            for set in exercise.sets:
                workout_set = _build_workout_set(workout_exercise.id, set)
                session.add(workout_set)

        session.commit()
        session.refresh(workout)
    except Exception:
        session.rollback()
        raise

    return workout

    

def _build_workout(user_id: uuid.UUID, input: WorkoutCreate) -> Workout:
    return Workout(
        date=input.date,
        notes=input.notes,
        activity_type=input.activity_type,
        user_id=user_id
    )


def _build_workout_exercise(workout_id: uuid.UUID, input: WorkoutExerciseCreate):
    return WorkoutExercise(
        exercise_id=input.exercise_id,
        notes=input.notes,
        workout_id=workout_id
    )


def _build_workout_set(workout_exercise_id: uuid.UUID, input: WorkoutSetCreate):
    return WorkoutSet(
        reps=input.reps,
        duration=input.duration,
        workout_exercise_id=workout_exercise_id
    )