import uuid

from sqlalchemy import ColumnElement, or_
from sqlalchemy.orm import selectinload
from sqlmodel import Session, col, select

from app.enums import MuscleGroup, MuscleRole
from app.models import Exercise, ExerciseFamily, ExerciseLoad
from app.schemas import ExerciseCreate, ExerciseFamilyRead, VariationRead
from app.services.orm import relationship_attr


class UnknownFamilyError(Exception):
    """An exercise referenced a family that does not exist."""


def visible_to(user_id: uuid.UUID) -> ColumnElement[bool]:
    """Built-in variations (no owner) plus the caller's own; never another user's."""
    return or_(col(Exercise.user_id) == user_id, col(Exercise.user_id).is_(None))


_MUSCLE_ORDER = {muscle: index for index, muscle in enumerate(MuscleGroup)}


def _muscles(exercise: Exercise, role: MuscleRole) -> list[MuscleGroup]:
    muscles = [link.muscle for link in exercise.muscles if link.role == role]
    return sorted(muscles, key=_MUSCLE_ORDER.__getitem__)


def _variation_read(exercise: Exercise) -> VariationRead:
    return VariationRead(
        id=exercise.id,
        name=exercise.name,
        description=exercise.description,
        tracking_type=exercise.tracking_type,
        is_custom=exercise.user_id is not None,
        load_types=[load.load_type for load in sorted(exercise.loads, key=lambda load: load.position)],
        primary_muscles=_muscles(exercise, MuscleRole.PRIMARY),
        secondary_muscles=_muscles(exercise, MuscleRole.SECONDARY),
    )


def get_exercise_families(session: Session, user_id: uuid.UUID) -> list[ExerciseFamilyRead]:
    statement = (
        select(Exercise)
        .join(ExerciseFamily)
        .where(visible_to(user_id))
        .order_by(col(ExerciseFamily.position), col(Exercise.name))
        .options(
            selectinload(relationship_attr(Exercise.family)),
            selectinload(relationship_attr(Exercise.muscles)),
            selectinload(relationship_attr(Exercise.loads)),
        )
    )

    # Rows arrive in family order, so grouping keeps that order.
    families: dict[uuid.UUID, ExerciseFamilyRead] = {}
    for exercise in session.exec(statement).all():
        family = exercise.family
        entry = families.setdefault(
            family.id,
            ExerciseFamilyRead(id=family.id, name=family.name, description=family.description, variations=[]),
        )
        entry.variations.append(_variation_read(exercise))
    return list(families.values())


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