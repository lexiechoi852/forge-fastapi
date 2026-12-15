from fastapi import APIRouter, Depends
from sqlmodel import Session

from app.core.security import get_current_user
from app.core.database import get_session

from app.schemas import ExerciseCreate, WorkoutCreate
from app.services import exercises, workouts

router = APIRouter()


@router.get("/workouts")
def get_workouts(
    session: Session = Depends(get_session),
    user: dict = Depends(get_current_user)
):
    return workouts.get_workouts(session, user["id"])

@router.post("/workouts")
def create_workout(
    input: WorkoutCreate,
    session: Session = Depends(get_session),
    user: dict = Depends(get_current_user),
):
    return workouts.create_workout(session, user["id"], input)

@router.post("/exercises")
def create_exercise(
    input: ExerciseCreate,
    session: Session = Depends(get_session),
    user: dict = Depends(get_current_user),
):
    return exercises.create_exercise(session, user["id"], input)
