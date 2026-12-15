import uuid

from sqlmodel import Session, select

from app.models import Exercise
from app.schemas import ExerciseCreate


def create_exercise(session: Session, user_id: uuid.UUID, input: ExerciseCreate):
    exercise = Exercise(
        user_id=user_id,
        name=input.name,
        description=input.description, 
        tracking_type=input.tracking_type
    )

    session.add(exercise)
    session.commit()
    session.refresh(exercise)

    return exercise

def get_exercises(session: Session, user_id: uuid.UUID) -> list[Exercise]:
    statement = (
        select(Exercise).where(Exercise.user_id == user_id).order_by(Exercise.name)
    )

    return list(session.exec(statement).all())