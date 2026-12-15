import uuid
from typing import Any, cast

from sqlalchemy.orm import QueryableAttribute, selectinload
from sqlmodel import Session, col, select

from app.models import Exercise, Workout, WorkoutExercise, WorkoutSet
from app.schemas import WorkoutCreate, WorkoutExerciseCreate, WorkoutSetCreate


class UnknownExerciseError(Exception):
    """A workout referenced an exercise that does not exist or belongs to another user."""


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


def _check_exercises_are_owned(session: Session, user_id: uuid.UUID, input: WorkoutCreate):
    requested_ids = {exercise.exercise_id for exercise in input.exercises}
    if not requested_ids:
        return
    statement = select(Exercise.id).where(
        col(Exercise.id).in_(requested_ids),
        Exercise.user_id == user_id,
    )
    owned_ids = set(session.exec(statement).all())
    if owned_ids != requested_ids:
        raise UnknownExerciseError()


def create_workout(session: Session, user_id: uuid.UUID, input: WorkoutCreate):
    _check_exercises_are_owned(session, user_id, input)
    workout = _build_workout(user_id, input)
    session.add(workout)

    try:
        session.flush()
        
        for exercise in input.exercises:
            workout_exercise = _build_workout_exercise(workout.id, exercise)
            session.add(workout_exercise)
            session.flush()

            for position, set in enumerate(exercise.sets, start=1):
                workout_set = _build_workout_set(workout_exercise.id, position, set)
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


def _build_workout_set(workout_exercise_id: uuid.UUID, position: int, input: WorkoutSetCreate):
    return WorkoutSet(
        position=position,
        reps=input.reps,
        duration=input.duration,
        workout_exercise_id=workout_exercise_id
    )