import uuid

from sqlmodel import Session, select

from app.models import Exercise, ExerciseFamily, ExerciseLoad
from app.schemas import ExerciseCreate


class UnknownFamilyError(Exception):
    """An exercise referenced a family that does not exist."""


def create_exercise(session: Session, user_id: uuid.UUID, input: ExerciseCreate):
    if session.get(ExerciseFamily, input.family_id) is None:
        raise UnknownFamilyError()

    exercise = Exercise(
        user_id=user_id,
        name=input.name,
        description=input.description,
        tracking_type=input.tracking_type,
        family_id=input.family_id,
    )
    session.add(exercise)
    for position, load_type in enumerate(input.load_types, start=1):
        session.add(ExerciseLoad(exercise_id=exercise.id, load_type=load_type, position=position))

    session.commit()
    session.refresh(exercise)

    return exercise

def get_exercises(session: Session, user_id: uuid.UUID) -> list[Exercise]:
    statement = (
        select(Exercise).where(Exercise.user_id == user_id).order_by(Exercise.name)
    )

    return list(session.exec(statement).all())