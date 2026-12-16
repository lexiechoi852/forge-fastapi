import uuid

from sqlalchemy.orm import selectinload
from sqlmodel import Session, col, delete, select

from app.enums import TrackingType
from app.models import Exercise, Workout, WorkoutExercise, WorkoutSet
from app.schemas import WorkoutCreate, WorkoutExerciseCreate, WorkoutSetCreate
from app.services.exercises import visible_to
from app.services.orm import relationship_attr


class InvalidWorkoutError(Exception):
    """The workout breaks a rule of the exercises it uses; the message says which."""


class UnknownExerciseError(InvalidWorkoutError):
    """A workout referenced an exercise that does not exist or belongs to another user."""

    def __init__(self):
        super().__init__("One or more exercises were not found.")


def _with_exercises_and_sets():
    workout_exercises = selectinload(relationship_attr(Workout.workout_exercises))
    return (
        workout_exercises.selectinload(relationship_attr(WorkoutExercise.exercise)),
        workout_exercises.selectinload(relationship_attr(WorkoutExercise.workout_sets)),
    )


def get_workouts(session: Session, user_id: uuid.UUID) -> list[Workout]:
    statement = (
        select(Workout)
        .where(Workout.user_id == user_id)
        .order_by(col(Workout.date).desc())
        .options(*_with_exercises_and_sets())
    )
    return list(session.exec(statement).all())


def get_workout(session: Session, user_id: uuid.UUID, workout_id: uuid.UUID) -> Workout | None:
    """One of the caller's workouts, or None if it does not exist or belongs to someone else."""
    statement = (
        select(Workout)
        .where(Workout.id == workout_id, Workout.user_id == user_id)
        .options(*_with_exercises_and_sets())
    )
    return session.exec(statement).first()


def delete_workout(session: Session, user_id: uuid.UUID, workout_id: uuid.UUID) -> bool:
    """Delete one of the caller's workouts; False if it does not exist or belongs to someone else.

    Postgres removes the workout's exercises and sets with it (ON DELETE CASCADE).
    """
    statement = delete(Workout).where(
        col(Workout.id) == workout_id, col(Workout.user_id) == user_id
    )
    result = session.exec(statement)
    session.commit()
    return result.rowcount > 0


def _check_against_exercises(session: Session, user_id: uuid.UUID, input: WorkoutCreate):
    requested_ids = {exercise.exercise_id for exercise in input.exercises}
    if not requested_ids:
        return
    statement = (
        select(Exercise)
        .where(col(Exercise.id).in_(requested_ids), visible_to(user_id))
        .options(selectinload(relationship_attr(Exercise.loads)))
    )
    found = {exercise.id: exercise for exercise in session.exec(statement).all()}
    if set(found) != requested_ids:
        raise UnknownExerciseError()

    for entry in input.exercises:
        exercise = found[entry.exercise_id]
        allowed_loads = {load.load_type for load in exercise.loads}
        if entry.load_type is not None and entry.load_type not in allowed_loads:
            raise InvalidWorkoutError(f"{exercise.name} can't be done with {entry.load_type.value}.")

        for number, workout_set in enumerate(entry.sets, start=1):
            if exercise.tracking_type == TrackingType.REPS:
                if workout_set.reps is None or workout_set.duration is not None:
                    raise InvalidWorkoutError(f"{exercise.name} set {number}: enter reps, not a time.")
            elif workout_set.duration is None or workout_set.reps is not None:
                raise InvalidWorkoutError(f"{exercise.name} set {number}: enter a time in seconds, not reps.")


def create_workout(session: Session, user_id: uuid.UUID, input: WorkoutCreate):
    _check_against_exercises(session, user_id, input)
    workout = _build_workout(user_id, input)
    session.add(workout)

    try:
        session.flush()
        _add_exercises(session, workout.id, input.exercises)
        session.commit()
        session.refresh(workout)
    except Exception:
        session.rollback()
        raise

    return workout


def replace_workout(
    session: Session, user_id: uuid.UUID, workout_id: uuid.UUID, input: WorkoutCreate
) -> Workout | None:
    """Overwrite one of the caller's workouts with input; None if it does not exist or belongs to someone else.

    The workout keeps its id. Its exercises and sets are deleted and inserted afresh,
    all in one transaction, and only after every rule has passed.
    """
    statement = select(Workout).where(Workout.id == workout_id, Workout.user_id == user_id)
    workout = session.exec(statement).first()
    if workout is None:
        return None
    _check_against_exercises(session, user_id, input)

    try:
        workout.date = input.date
        workout.activity_type = input.activity_type
        workout.notes = input.notes
        # Postgres removes each exercise's sets with it (ON DELETE CASCADE).
        session.exec(delete(WorkoutExercise).where(col(WorkoutExercise.workout_id) == workout.id))
        _add_exercises(session, workout.id, input.exercises)
        session.commit()
        session.refresh(workout)
    except Exception:
        session.rollback()
        raise

    return workout


def _add_exercises(session: Session, workout_id: uuid.UUID, exercises: list[WorkoutExerciseCreate]):
    for exercise in exercises:
        workout_exercise = _build_workout_exercise(workout_id, exercise)
        session.add(workout_exercise)
        session.flush()

        for position, set in enumerate(exercise.sets, start=1):
            workout_set = _build_workout_set(workout_exercise.id, position, set)
            session.add(workout_set)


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
        load_type=input.load_type,
        workout_id=workout_id
    )


def _build_workout_set(workout_exercise_id: uuid.UUID, position: int, input: WorkoutSetCreate):
    return WorkoutSet(
        position=position,
        reps=input.reps,
        duration=input.duration,
        weight_kg=input.weight_kg,
        workout_exercise_id=workout_exercise_id
    )