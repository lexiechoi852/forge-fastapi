from enum import Enum


class ActivityType(str, Enum):
    STRENGTH_TRAINING = "strength_training"
    BOULDERING = "bouldering"
    BADMINTON = "badminton"

class TrackingType(str, Enum):
    REPS = "reps"
    DURATION = "duration"
class LoadType(str, Enum):
    BODYWEIGHT = "bodyweight"
    BARBELL = "barbell"
    DUMBBELL = "dumbbell"
    KETTLEBELL = "kettlebell"
    MACHINE = "machine"
    CABLE = "cable"
    BAND = "band"

class MuscleGroup(str, Enum):
    QUADS = "quads"
    GLUTES = "glutes"
    HAMSTRINGS = "hamstrings"
    ADDUCTORS = "adductors"
    CALVES = "calves"
    CORE = "core"
    LOWER_BACK = "lower_back"
    UPPER_BACK = "upper_back"
    LATS = "lats"
    CHEST = "chest"
    SHOULDERS = "shoulders"
    BICEPS = "biceps"
    TRICEPS = "triceps"
    FOREARMS = "forearms"

class MuscleRole(str, Enum):
    PRIMARY = "primary"
    SECONDARY = "secondary"
