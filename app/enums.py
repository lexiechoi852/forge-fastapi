from enum import Enum


class ActivityType(str, Enum):
    STRENGTH_TRAINING = "strength_training"
    BOULDERING = "bouldering"
    BADMINTON = "badminton"

class TrackingType(str, Enum):
    REPS = "reps"
    DURATION = "duration"