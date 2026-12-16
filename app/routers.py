import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session

from app.core.security import get_current_user
from app.core.database import get_session

from app.schemas import ExerciseCreate, ExerciseFamilyRead, ExerciseRead, WorkoutCreate, WorkoutRead
from app.services import exercises, workouts

router = APIRouter()


@router.get("/workouts", response_model=list[WorkoutRead])
def get_workouts(
    session: Session = Depends(get_session),
    user: dict = Depends(get_current_user)
):
    return workouts.get_workouts(session, user["id"])

@router.get("/workouts/{workout_id}", response_model=WorkoutRead)
def get_workout(
    workout_id: uuid.UUID,
    session: Session = Depends(get_session),
    user: dict = Depends(get_current_user),
):
    # Someone else's workout gets the same 404 as a missing one, so an id
    # never reveals whether it exists.
    workout = workouts.get_workout(session, user["id"], workout_id)
    if workout is None:
        raise HTTPException(status_code=404, detail="Workout not found.")
    return workout

@router.put("/workouts/{workout_id}", response_model=WorkoutRead)
def replace_workout(
    workout_id: uuid.UUID,
    input: WorkoutCreate,
    session: Session = Depends(get_session),
    user: dict = Depends(get_current_user),
):
    # The body is a whole workout, as for POST; it replaces what was saved.
    try:
        workout = workouts.replace_workout(session, user["id"], workout_id, input)
    except workouts.InvalidWorkoutError as error:
        raise HTTPException(status_code=422, detail=str(error))
    if workout is None:
        raise HTTPException(status_code=404, detail="Workout not found.")
    return workout

@router.delete("/workouts/{workout_id}", status_code=204)
def delete_workout(
    workout_id: uuid.UUID,
    session: Session = Depends(get_session),
    user: dict = Depends(get_current_user),
):
    # As with GET, someone else's workout looks the same as a missing one.
    if not workouts.delete_workout(session, user["id"], workout_id):
        raise HTTPException(status_code=404, detail="Workout not found.")

@router.post("/workouts", response_model=WorkoutRead, status_code=201)
def create_workout(
    input: WorkoutCreate,
    session: Session = Depends(get_session),
    user: dict = Depends(get_current_user),
):
    try:
        return workouts.create_workout(session, user["id"], input)
    except workouts.InvalidWorkoutError as error:
        raise HTTPException(status_code=422, detail=str(error))

@router.get("/exercise-families", response_model=list[ExerciseFamilyRead])
def get_exercise_families(
    session: Session = Depends(get_session),
    user: dict = Depends(get_current_user),
):
    return exercises.get_exercise_families(session, user["id"])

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
