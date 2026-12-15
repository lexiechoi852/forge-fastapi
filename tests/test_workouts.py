import datetime
import uuid

import pytest

from app.core.database import get_session
from app.enums import ActivityType, LoadType, TrackingType
from app.main import app
from app.models import Exercise, ExerciseFamily, Workout, WorkoutExercise, WorkoutSet
from app.services import exercises, workouts


def auth(token):
    return {"Authorization": f"Bearer {token}"}


def build_workout(user_id):
    bench = Exercise(
        id=uuid.uuid4(),
        name="Bench press",
        description=None,
        tracking_type=TrackingType.REPS,
        family_id=uuid.uuid4(),
        user_id=user_id,
    )
    workout_id = uuid.uuid4()
    entry_id = uuid.uuid4()
    return Workout(
        id=workout_id,
        date=datetime.date(2026, 12, 15),
        notes="Felt strong",
        activity_type=ActivityType.STRENGTH_TRAINING,
        user_id=user_id,
        workout_exercises=[
            WorkoutExercise(
                id=entry_id,
                notes=None,
                workout_id=workout_id,
                exercise_id=bench.id,
                exercise=bench,
                workout_sets=[
                    WorkoutSet(id=uuid.uuid4(), position=1, reps=8, workout_exercise_id=entry_id),
                    WorkoutSet(id=uuid.uuid4(), position=2, reps=6, workout_exercise_id=entry_id),
                ],
            )
        ],
    )


def test_workouts_are_returned_with_nested_exercises_and_sets(client, make_token, monkeypatch):
    user_id = uuid.uuid4()
    monkeypatch.setattr(workouts, "get_workouts", lambda session, uid: [build_workout(uid)])

    response = client.get("/workouts", headers=auth(make_token(sub=str(user_id))))

    assert response.status_code == 200
    [workout] = response.json()
    assert workout["date"] == "2026-12-15"
    assert workout["activity_type"] == "strength_training"
    assert "user_id" not in workout
    [entry] = workout["exercises"]
    assert entry["exercise"]["name"] == "Bench press"
    assert entry["exercise"]["tracking_type"] == "reps"
    assert "user_id" not in entry["exercise"]
    assert [s["reps"] for s in entry["sets"]] == [8, 6]


def test_exercises_are_listed_without_user_id(client, make_token, monkeypatch):
    user_id = uuid.uuid4()
    squat = Exercise(
        id=uuid.uuid4(),
        name="Squat",
        description="Back squat",
        tracking_type=TrackingType.REPS,
        family_id=uuid.uuid4(),
        user_id=user_id,
    )
    monkeypatch.setattr(exercises, "get_exercises", lambda session, uid: [squat] if uid == user_id else [])

    response = client.get("/exercises", headers=auth(make_token(sub=str(user_id))))

    assert response.status_code == 200
    assert response.json() == [
        {"id": str(squat.id), "name": "Squat", "description": "Back squat", "tracking_type": "reps"}
    ]


class RecordingSession:
    def __init__(self, owned_exercise_ids=(), family_ids=()):
        self.added = []
        self.statements = []
        self.owned_exercise_ids = list(owned_exercise_ids)
        self.family_ids = set(family_ids)

    def get(self, model, id):
        if model is ExerciseFamily and id in self.family_ids:
            return ExerciseFamily(id=id, name="Squat")
        return None

    def exec(self, statement):
        self.statements.append(statement)
        owned = self.owned_exercise_ids
        return type("Result", (), {"all": lambda self: owned})()

    def add(self, obj):
        self.added.append(obj)

    def flush(self):
        pass

    def commit(self):
        pass

    def refresh(self, obj):
        pass

    def rollback(self):
        pass


@pytest.fixture
def use_session(client):
    def _install(owned_exercise_ids=(), family_ids=()):
        session = RecordingSession(owned_exercise_ids, family_ids)
        app.dependency_overrides[get_session] = lambda: session
        return session

    return _install


def workout_body(*exercise_ids):
    return {
        "date": "2026-12-15",
        "activity_type": "bouldering",
        "exercises": [{"exercise_id": str(i), "sets": [{"reps": 5}]} for i in exercise_ids],
    }


def test_created_workout_keeps_its_activity_type(client, make_token, use_session):
    session = use_session()

    response = client.post("/workouts", headers=auth(make_token()), json=workout_body())

    assert response.status_code == 201
    assert response.json()["activity_type"] == "bouldering"
    assert "user_id" not in response.json()
    [workout] = session.added
    assert workout.activity_type == ActivityType.BOULDERING


def test_workout_with_an_unowned_exercise_is_rejected(client, make_token, use_session):
    session = use_session(owned_exercise_ids=[])

    response = client.post("/workouts", headers=auth(make_token()), json=workout_body(uuid.uuid4()))

    assert response.status_code == 422
    assert response.json() == {"detail": "One or more exercises were not found."}
    assert session.added == []


def test_ownership_check_queries_only_the_callers_exercises(client, make_token, use_session):
    user_id = uuid.uuid4()
    exercise_id = uuid.uuid4()
    session = use_session(owned_exercise_ids=[exercise_id])

    response = client.post(
        "/workouts", headers=auth(make_token(sub=str(user_id))), json=workout_body(exercise_id)
    )

    assert response.status_code == 201
    [ownership_query] = session.statements
    assert user_id in ownership_query.compile().params.values()
    assert any(
        isinstance(obj, WorkoutExercise) and obj.exercise_id == exercise_id for obj in session.added
    )


SQUAT_FAMILY_ID = uuid.uuid4()


def exercise_body(name="Split squat", family_id=SQUAT_FAMILY_ID, load_types=("bodyweight", "dumbbell")):
    return {
        "name": name,
        "tracking_type": "reps",
        "family_id": str(family_id),
        "load_types": list(load_types),
    }


def test_created_exercise_is_trimmed_and_hides_user_id(client, make_token, use_session):
    session = use_session(family_ids=[SQUAT_FAMILY_ID])

    response = client.post("/exercises", headers=auth(make_token()), json=exercise_body(name="  Squat  "))

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Squat"
    assert "user_id" not in body
    [exercise, *loads] = session.added
    assert exercise.name == "Squat"
    assert exercise.family_id == SQUAT_FAMILY_ID
    assert [(l.exercise_id, l.load_type, l.position) for l in loads] == [
        (exercise.id, LoadType.BODYWEIGHT, 1),
        (exercise.id, LoadType.DUMBBELL, 2),
    ]


def test_exercise_in_an_unknown_family_is_rejected(client, make_token, use_session):
    session = use_session(family_ids=[])

    response = client.post("/exercises", headers=auth(make_token()), json=exercise_body())

    assert response.status_code == 422
    assert response.json() == {"detail": "Exercise family not found."}
    assert session.added == []


@pytest.mark.parametrize("load_types", [[], ["dumbbell", "dumbbell"], ["anvil"]])
def test_invalid_load_types_are_rejected(client, make_token, use_session, load_types):
    session = use_session(family_ids=[SQUAT_FAMILY_ID])

    response = client.post(
        "/exercises", headers=auth(make_token()), json=exercise_body(load_types=load_types)
    )

    assert response.status_code == 422
    assert session.added == []


@pytest.mark.parametrize("name", ["", "   ", "x" * 101])
def test_invalid_exercise_names_are_rejected(client, make_token, use_session, name):
    session = use_session(family_ids=[SQUAT_FAMILY_ID])

    response = client.post("/exercises", headers=auth(make_token()), json=exercise_body(name=name))

    assert response.status_code == 422
    assert session.added == []


def test_sets_are_numbered_in_the_order_they_were_sent(client, make_token, use_session):
    exercise_id = uuid.uuid4()
    session = use_session(owned_exercise_ids=[exercise_id])
    body = workout_body(exercise_id)
    body["exercises"][0]["sets"] = [{"reps": 10}, {"reps": 8}, {"reps": 6}]

    response = client.post("/workouts", headers=auth(make_token()), json=body)

    assert response.status_code == 201
    saved_sets = [obj for obj in session.added if isinstance(obj, WorkoutSet)]
    assert [(s.position, s.reps) for s in saved_sets] == [(1, 10), (2, 8), (3, 6)]
