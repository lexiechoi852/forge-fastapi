from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.core.security import get_current_user
from app.core.database import get_session

from app.schemas import ExerciseCreate, ExerciseRead, WorkoutCreate, WorkoutRead
from app.services import exercises, workouts

router = APIRouter()


@router.get("/workouts", response_model=list[WorkoutRead])
def get_workouts(
    session: Session = Depends(get_session),
    user: dict = Depends(get_current_user)
):
    return workouts.get_workouts(session, user["id"])

@router.post("/workouts", response_model=WorkoutRead, status_code=201)
def create_workout(
    input: WorkoutCreate,
    session: Session = Depends(get_session),
    user: dict = Depends(get_current_user),
):
    try:
        return workouts.create_workout(session, user["id"], input)
    except workouts.UnknownExerciseError:
        raise HTTPException(status_code=422, detail="One or more exercises were not found.")

@router.get("/exercises", response_model=list[ExerciseRead])
def get_exercises(
    session: Session = Depends(get_session),
    user: dict = Depends(get_current_user),
):
    return exercises.get_exercises(session, user["id"])

@router.post("/exercises", response_model=ExerciseRead, status_code=201)
def create_exercise(
    input: ExerciseCreate,
    session: Session = Depends(get_session),
    user: dict = Depends(get_current_user),
):
    try:
        return exercises.create_exercise(session, user["id"], input)
    except exercises.UnknownFamilyError:
        raise HTTPException(status_code=422, detail="Exercise family not found.")
