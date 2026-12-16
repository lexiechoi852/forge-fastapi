import datetime
import re
import uuid
from decimal import Decimal

import pytest

from app.core.database import get_session
from sqlalchemy.dialects import postgresql

from app.enums import ActivityType, LoadType, MuscleGroup, MuscleRole, TrackingType
from app.main import app
from app.models import (
    Exercise,
    ExerciseFamily,
    ExerciseLoad,
    ExerciseMuscle,
    Workout,
    WorkoutExercise,
    WorkoutSet,
)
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


def test_exercises_are_no_longer_listed(client, make_token):
    # GET /exercise-families replaced the listing; POST /exercises remains.
    response = client.get("/exercises", headers=auth(make_token()))

    assert response.status_code == 405


def make_exercise(
    exercise_id=None,
    name="Back squat",
    tracking_type=TrackingType.REPS,
    load_types=(LoadType.BODYWEIGHT,),
    user_id=None,
    family=None,
    muscles=(),
):
    """A variation as the database would return it; user_id None means built-in."""
    family = family or ExerciseFamily(id=uuid.uuid4(), name="Squat", position=1)
    exercise_id = exercise_id or uuid.uuid4()
    return Exercise(
        id=exercise_id,
        name=name,
        description=None,
        tracking_type=tracking_type,
        family_id=family.id,
        family=family,
        user_id=user_id,
        loads=[
            ExerciseLoad(exercise_id=exercise_id, load_type=load, position=position)
            for position, load in enumerate(load_types, start=1)
        ],
        muscles=[ExerciseMuscle(exercise_id=exercise_id, muscle=m, role=r) for m, r in muscles],
    )


class RecordingSession:
    def __init__(self, known_exercises=(), family_ids=(), workouts=None):
        self.added = []
        self.statements = []
        # What any SELECT returns: the variations the query is allowed to see.
        self.known_exercises = list(known_exercises)
        # When given, queries on the workout table see these instead.
        self.workouts = None if workouts is None else list(workouts)
        self.family_ids = set(family_ids)
        self.committed = False

    def _rows_for(self, statement):
        # "FROM workout" followed by a non-word character, so workout_exercise does not count.
        if self.workouts is not None and re.search(r"FROM workout\b", compiled(statement)):
            return self.workouts
        return self.known_exercises

    def get(self, model, id):
        if model is ExerciseFamily and id in self.family_ids:
            return ExerciseFamily(id=id, name="Squat", position=1)
        return None

    def exec(self, statement):
        self.statements.append(statement)
        rows = self._rows_for(statement)
        return type(
            "Result",
            (),
            {
                "all": lambda self: rows,
                "first": lambda self: rows[0] if rows else None,
                # For DELETE/UPDATE: how many rows matched.
                "rowcount": len(rows),
            },
        )()

    def add(self, obj):
        self.added.append(obj)

    def flush(self):
        pass

    def commit(self):
        self.committed = True

    def refresh(self, obj):
        pass

    def rollback(self):
        pass


@pytest.fixture
def use_session(client):
    def _install(known_exercises=(), family_ids=(), workouts=None):
        session = RecordingSession(known_exercises, family_ids, workouts)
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
    session = use_session(known_exercises=[])

    response = client.post("/workouts", headers=auth(make_token()), json=workout_body(uuid.uuid4()))

    assert response.status_code == 422
    assert response.json() == {"detail": "One or more exercises were not found."}
    assert session.added == []


def compiled(statement):
    return str(statement.compile(dialect=postgresql.dialect()))


def test_one_workout_is_returned_by_id(client, make_token, use_session):
    user_id = uuid.uuid4()
    workout = build_workout(user_id)
    use_session(known_exercises=[workout])

    response = client.get(f"/workouts/{workout.id}", headers=auth(make_token(sub=str(user_id))))

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == str(workout.id)
    assert "user_id" not in body
    [entry] = body["exercises"]
    assert entry["exercise"]["name"] == "Bench press"
    assert [s["reps"] for s in entry["sets"]] == [8, 6]


def test_workout_lookup_is_limited_to_the_callers_own_workouts(client, make_token, use_session):
    # Guards against IDOR: the id in the URL alone must never be enough.
    user_id = uuid.uuid4()
    workout_id = uuid.uuid4()
    session = use_session(known_exercises=[])

    client.get(f"/workouts/{workout_id}", headers=auth(make_token(sub=str(user_id))))

    [query] = session.statements
    params = set(query.compile().params.values())
    assert {user_id, workout_id} <= params
    assert "workout.user_id =" in compiled(query)
    assert "workout.id =" in compiled(query)


def test_a_workout_that_is_missing_or_not_yours_is_not_found(client, make_token, use_session):
    use_session(known_exercises=[])

    response = client.get(f"/workouts/{uuid.uuid4()}", headers=auth(make_token()))

    assert response.status_code == 404
    assert response.json() == {"detail": "Workout not found."}


def test_a_malformed_workout_id_is_rejected(client, make_token, use_session):
    use_session()

    response = client.get("/workouts/abc", headers=auth(make_token()))

    assert response.status_code == 422


def test_workout_check_sees_the_callers_and_built_in_exercises(client, make_token, use_session):
    user_id = uuid.uuid4()
    exercise = make_exercise()
    exercise_id = exercise.id
    session = use_session(known_exercises=[exercise])

    response = client.post(
        "/workouts", headers=auth(make_token(sub=str(user_id))), json=workout_body(exercise_id)
    )

    assert response.status_code == 201
    [visibility_query] = session.statements
    assert user_id in visibility_query.compile().params.values()
    assert "exercise.user_id IS NULL" in compiled(visibility_query)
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
    exercise = make_exercise()
    session = use_session(known_exercises=[exercise])
    body = workout_body(exercise.id)
    body["exercises"][0]["sets"] = [{"reps": 10}, {"reps": 8}, {"reps": 6}]

    response = client.post("/workouts", headers=auth(make_token()), json=body)

    assert response.status_code == 201
    saved_sets = [obj for obj in session.added if isinstance(obj, WorkoutSet)]
    assert [(s.position, s.reps) for s in saved_sets] == [(1, 10), (2, 8), (3, 6)]


def test_equipment_and_weight_are_saved(client, make_token, use_session):
    split_squat = make_exercise(name="Bulgarian split squat", load_types=(LoadType.BODYWEIGHT, LoadType.DUMBBELL))
    session = use_session(known_exercises=[split_squat])
    body = workout_body(split_squat.id)
    body["exercises"][0]["load_type"] = "dumbbell"
    body["exercises"][0]["sets"] = [{"reps": 8, "weight_kg": 22.5}, {"reps": 8}]

    response = client.post("/workouts", headers=auth(make_token()), json=body)

    assert response.status_code == 201
    [entry] = [obj for obj in session.added if isinstance(obj, WorkoutExercise)]
    assert entry.load_type == LoadType.DUMBBELL
    saved_sets = [obj for obj in session.added if isinstance(obj, WorkoutSet)]
    assert [s.weight_kg for s in saved_sets] == [Decimal("22.5"), None]


def test_equipment_the_variation_does_not_allow_is_rejected(client, make_token, use_session):
    split_squat = make_exercise(name="Bulgarian split squat", load_types=(LoadType.BODYWEIGHT, LoadType.DUMBBELL))
    session = use_session(known_exercises=[split_squat])
    body = workout_body(split_squat.id)
    body["exercises"][0]["load_type"] = "machine"

    response = client.post("/workouts", headers=auth(make_token()), json=body)

    assert response.status_code == 422
    assert response.json() == {"detail": "Bulgarian split squat can't be done with machine."}
    assert session.added == []


@pytest.mark.parametrize("weight_kg", [-1, 10000, 22.555])
def test_invalid_weights_are_rejected(client, make_token, use_session, weight_kg):
    exercise = make_exercise()
    session = use_session(known_exercises=[exercise])
    body = workout_body(exercise.id)
    body["exercises"][0]["sets"] = [{"reps": 5, "weight_kg": weight_kg}]

    response = client.post("/workouts", headers=auth(make_token()), json=body)

    assert response.status_code == 422
    assert session.added == []


@pytest.mark.parametrize(
    ("tracking_type", "workout_set", "detail"),
    [
        (TrackingType.REPS, {"duration": 30}, "Back squat set 1: enter reps, not a time."),
        (TrackingType.REPS, {"reps": 5, "duration": 30}, "Back squat set 1: enter reps, not a time."),
        (TrackingType.REPS, {}, "Back squat set 1: enter reps, not a time."),
        (TrackingType.DURATION, {"reps": 5}, "Back squat set 1: enter a time in seconds, not reps."),
        (TrackingType.DURATION, {}, "Back squat set 1: enter a time in seconds, not reps."),
    ],
)
def test_sets_must_match_how_the_variation_is_tracked(
    client, make_token, use_session, tracking_type, workout_set, detail
):
    exercise = make_exercise(tracking_type=tracking_type)
    session = use_session(known_exercises=[exercise])
    body = workout_body(exercise.id)
    body["exercises"][0]["sets"] = [workout_set]

    response = client.post("/workouts", headers=auth(make_token()), json=body)

    assert response.status_code == 422
    assert response.json() == {"detail": detail}
    assert session.added == []


def test_timed_sets_are_accepted_for_timed_variations(client, make_token, use_session):
    plank = make_exercise(name="High plank", tracking_type=TrackingType.DURATION)
    session = use_session(known_exercises=[plank])
    body = workout_body(plank.id)
    body["exercises"][0]["sets"] = [{"duration": 45}]

    response = client.post("/workouts", headers=auth(make_token()), json=body)

    assert response.status_code == 201
    [saved_set] = [obj for obj in session.added if isinstance(obj, WorkoutSet)]
    assert (saved_set.reps, saved_set.duration) == (None, 45)


def test_exercise_families_group_variations_with_muscles_and_equipment(client, make_token, use_session):
    user_id = uuid.uuid4()
    squat = ExerciseFamily(id=uuid.uuid4(), name="Squat", description="Sit down.", position=1)
    core = ExerciseFamily(id=uuid.uuid4(), name="Core", description=None, position=8)
    split_squat = make_exercise(
        name="Bulgarian split squat",
        family=squat,
        load_types=(LoadType.BODYWEIGHT, LoadType.DUMBBELL),
        muscles=[
            (MuscleGroup.CALVES, MuscleRole.SECONDARY),
            (MuscleGroup.GLUTES, MuscleRole.PRIMARY),
            (MuscleGroup.QUADS, MuscleRole.PRIMARY),
        ],
    )
    my_squat = make_exercise(name="Tempo squat", family=squat, user_id=user_id)
    plank = make_exercise(name="High plank", family=core, tracking_type=TrackingType.DURATION)
    # The query orders rows by family position, then name.
    session = use_session(known_exercises=[split_squat, my_squat, plank])

    response = client.get("/exercise-families", headers=auth(make_token(sub=str(user_id))))

    assert response.status_code == 200
    [squat_body, core_body] = response.json()
    assert (squat_body["name"], squat_body["description"]) == ("Squat", "Sit down.")
    assert [v["name"] for v in squat_body["variations"]] == ["Bulgarian split squat", "Tempo squat"]
    assert squat_body["variations"][0] == {
        "id": str(split_squat.id),
        "name": "Bulgarian split squat",
        "description": None,
        "tracking_type": "reps",
        "is_custom": False,
        "load_types": ["bodyweight", "dumbbell"],
        "primary_muscles": ["quads", "glutes"],
        "secondary_muscles": ["calves"],
    }
    assert squat_body["variations"][1]["is_custom"] is True
    assert [v["name"] for v in core_body["variations"]] == ["High plank"]
    assert "user_id" not in response.text

    [catalog_query] = session.statements
    assert user_id in catalog_query.compile().params.values()
    assert "exercise.user_id IS NULL" in compiled(catalog_query)
    assert "ORDER BY exercise_family.position, exercise.name" in compiled(catalog_query)


def test_deleting_your_workout_returns_no_content(client, make_token, use_session):
    user_id = uuid.uuid4()
    workout = build_workout(user_id)
    session = use_session(known_exercises=[workout])

    response = client.delete(f"/workouts/{workout.id}", headers=auth(make_token(sub=str(user_id))))

    assert response.status_code == 204
    assert response.content == b""
    assert session.committed


def test_delete_is_limited_to_the_callers_own_workouts(client, make_token, use_session):
    # Guards against IDOR: one DELETE that matches the id and the owner together.
    user_id = uuid.uuid4()
    workout_id = uuid.uuid4()
    session = use_session(known_exercises=[])

    client.delete(f"/workouts/{workout_id}", headers=auth(make_token(sub=str(user_id))))

    [statement] = session.statements
    sql = compiled(statement)
    assert sql.startswith("DELETE FROM workout ")
    assert "workout.id =" in sql
    assert "workout.user_id =" in sql
    assert {user_id, workout_id} <= set(statement.compile().params.values())


def test_deleting_a_workout_that_is_missing_or_not_yours_is_not_found(
    client, make_token, use_session
):
    use_session(known_exercises=[])

    response = client.delete(f"/workouts/{uuid.uuid4()}", headers=auth(make_token()))

    assert response.status_code == 404
    assert response.json() == {"detail": "Workout not found."}


def statements_starting_with(session, prefix):
    return [s for s in session.statements if compiled(s).startswith(prefix)]


def test_replacing_a_workout_updates_it_and_swaps_its_exercises(client, make_token, use_session):
    user_id = uuid.uuid4()
    workout = build_workout(user_id)
    squat = make_exercise()
    session = use_session(known_exercises=[squat], workouts=[workout])
    body = workout_body(squat.id)
    body["date"] = "2026-12-14"
    body["notes"] = "Moved to Monday"
    body["exercises"][0]["notes"] = "Knees out"
    body["exercises"][0]["sets"] = [{"reps": 5}, {"reps": 3}]

    response = client.put(
        f"/workouts/{workout.id}", headers=auth(make_token(sub=str(user_id))), json=body
    )

    assert response.status_code == 200
    assert response.json()["id"] == str(workout.id)
    # The workout row keeps its id and takes the new fields.
    assert (workout.date, workout.activity_type, workout.notes) == (
        datetime.date(2026, 12, 14),
        ActivityType.BOULDERING,
        "Moved to Monday",
    )
    # Its old exercises are removed in one statement; their sets go by cascade.
    [removal] = statements_starting_with(session, "DELETE FROM workout_exercise ")
    assert "workout_exercise.workout_id =" in compiled(removal)
    assert workout.id in removal.compile().params.values()
    # The new ones are inserted in their place.
    [entry] = [obj for obj in session.added if isinstance(obj, WorkoutExercise)]
    assert (entry.workout_id, entry.exercise_id, entry.notes) == (workout.id, squat.id, "Knees out")
    saved_sets = [obj for obj in session.added if isinstance(obj, WorkoutSet)]
    assert [(s.workout_exercise_id, s.position, s.reps) for s in saved_sets] == [
        (entry.id, 1, 5),
        (entry.id, 2, 3),
    ]
    assert session.committed


def test_replace_is_limited_to_the_callers_own_workouts(client, make_token, use_session):
    # Guards against IDOR: the workout is looked up by its id and its owner together.
    user_id = uuid.uuid4()
    workout_id = uuid.uuid4()
    session = use_session(workouts=[])

    client.put(f"/workouts/{workout_id}", headers=auth(make_token(sub=str(user_id))), json=workout_body())

    [lookup] = statements_starting_with(session, "SELECT")
    sql = compiled(lookup)
    assert "FROM workout " in sql
    assert "workout.id =" in sql
    assert "workout.user_id =" in sql
    assert {user_id, workout_id} <= set(lookup.compile().params.values())


def test_replacing_a_workout_that_is_missing_or_not_yours_is_not_found(
    client, make_token, use_session
):
    session = use_session(workouts=[])

    response = client.put(f"/workouts/{uuid.uuid4()}", headers=auth(make_token()), json=workout_body())

    assert response.status_code == 404
    assert response.json() == {"detail": "Workout not found."}
    assert statements_starting_with(session, "DELETE") == []
    assert session.added == []
    assert not session.committed


def test_an_invalid_replacement_leaves_the_workout_unchanged(client, make_token, use_session):
    # Every rule is checked before anything is written, so nothing is lost on a 422.
    user_id = uuid.uuid4()
    workout = build_workout(user_id)
    session = use_session(known_exercises=[], workouts=[workout])
    body = workout_body(uuid.uuid4())
    body["date"] = "2026-12-14"

    response = client.put(
        f"/workouts/{workout.id}", headers=auth(make_token(sub=str(user_id))), json=body
    )

    assert response.status_code == 422
    assert response.json() == {"detail": "One or more exercises were not found."}
    assert statements_starting_with(session, "DELETE") == []
    assert session.added == []
    assert workout.date == datetime.date(2026, 12, 15)
    assert not session.committed
