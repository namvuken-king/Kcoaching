"""Names that match the specification. Values are the wire strings."""

from enum import StrEnum


class Mode(StrEnum):
    SIMULATOR = "simulator"
    REPLAY = "replay"
    LIVE_ADVISOR = "live_advisor"


class Phase(StrEnum):
    LOBBY = "LOBBY"
    LOADING = "LOADING"
    PLANNING = "PLANNING"
    AUGMENT_SELECT = "AUGMENT_SELECT"
    COMBAT = "COMBAT"
    CAROUSEL = "CAROUSEL"
    GAME_OVER = "GAME_OVER"
    UNKNOWN = "UNKNOWN"


class SessionState(StrEnum):
    IDLE = "IDLE"
    INITIALIZING = "INITIALIZING"
    QUEUEING = "QUEUEING"
    LOADING = "LOADING"
    IN_GAME = "IN_GAME"
    PLANNING = "PLANNING"
    AUGMENT_SELECT = "AUGMENT_SELECT"
    COMBAT = "COMBAT"
    CAROUSEL = "CAROUSEL"
    GAME_OVER = "GAME_OVER"
    RECORDING = "RECORDING"
    RECOVERING = "RECOVERING"
    SESSION_END = "SESSION_END"
    ERROR = "ERROR"
    STOPPED = "STOPPED"


class PolicyProfile(StrEnum):
    STUDY_ONLY = "study_only"
    PERSONAL_LOCAL = "personal_local"
    RIOT_APPROVED = "riot_approved"


class AdvisorFeature(StrEnum):
    STATIC_REFERENCE = "static_reference"
    POST_GAME_REPORT = "post_game_report"
    AUGMENT_HINT = "augment_hint"
    SHOP_MARKS = "shop_marks"
    ITEM_CRAFT = "item_craft"
    BOARD_HINT = "board_hint"
    ECONOMY_HINT = "economy_hint"
    CAROUSEL = "carousel"
    ITEM_SELECT = "item_select"
    MILESTONE_NOTICE = "milestone_notice"


class EnvironmentName(StrEnum):
    DEV = "dev"
    TEST = "test"
    SIM = "sim"
    LIVE_ADVISOR = "live-advisor"


class ErrorClass(StrEnum):
    TRANSIENT = "TRANSIENT"
    RECOVERABLE = "RECOVERABLE"
    FATAL = "FATAL"


class ErrorCode(StrEnum):
    CFG_INVALID = "CFG_INVALID"
    SAFETY_VIOLATION = "SAFETY_VIOLATION"
    SCENARIO_INVALID = "SCENARIO_INVALID"
    CATALOG_MISSING = "CATALOG_MISSING"
    DATASET_NOT_FOUND = "DATASET_NOT_FOUND"
    CLIP_UNREADABLE = "CLIP_UNREADABLE"
    ADAPTER_TIMEOUT = "ADAPTER_TIMEOUT"
    ADAPTER_UNAVAILABLE = "ADAPTER_UNAVAILABLE"
    FRAME_CAPTURE_FAILED = "FRAME_CAPTURE_FAILED"
    RECOGNITION_LOW_CONFIDENCE = "RECOGNITION_LOW_CONFIDENCE"
    STATE_INCONSISTENT = "STATE_INCONSISTENT"
    STATE_STALE = "STATE_STALE"
    ILLEGAL_TRANSITION = "ILLEGAL_TRANSITION"
    QUEUE_TIMEOUT = "QUEUE_TIMEOUT"
    MATCH_LOAD_TIMEOUT = "MATCH_LOAD_TIMEOUT"
    INTENT_REJECTED_STALE = "INTENT_REJECTED_STALE"
    INTENT_REJECTED_PRECONDITION = "INTENT_REJECTED_PRECONDITION"
    INTENT_REJECTED_RATE_LIMIT = "INTENT_REJECTED_RATE_LIMIT"
    RECOVERY_EXHAUSTED = "RECOVERY_EXHAUSTED"
    STORAGE_WRITE_FAILED = "STORAGE_WRITE_FAILED"
    SIM_INVARIANT_BROKEN = "SIM_INVARIANT_BROKEN"
    STOP_REQUESTED = "STOP_REQUESTED"
    MODEL_CONTRACT_MISMATCH = "MODEL_CONTRACT_MISMATCH"
    INFERENCE_TIMEOUT = "INFERENCE_TIMEOUT"
    INFERENCE_WORKER_CRASHED = "INFERENCE_WORKER_CRASHED"
    NO_VALID_STATE = "NO_VALID_STATE"


class Level(StrEnum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARN = "WARN"
    ERROR = "ERROR"


class ActionType(StrEnum):
    BUY_CHAMPION = "BUY_CHAMPION"
    SELL_CHAMPION = "SELL_CHAMPION"
    PLACE_UNIT = "PLACE_UNIT"
    REROLL_SHOP = "REROLL_SHOP"
    BUY_XP = "BUY_XP"
    EQUIP_ITEM = "EQUIP_ITEM"
    SELECT_AUGMENT = "SELECT_AUGMENT"
    PICK_CAROUSEL = "PICK_CAROUSEL"
    PICK_ITEM_CHOICE = "PICK_ITEM_CHOICE"
    SURRENDER = "SURRENDER"
    NOOP = "NOOP"


class MatchEndReason(StrEnum):
    ELIMINATED = "ELIMINATED"
    VICTORY = "VICTORY"
    SURRENDERED = "SURRENDERED"
    STOPPED = "STOPPED"
    ERROR = "ERROR"
    CLIP_END = "CLIP_END"


class SessionEndReason(StrEnum):
    COMPLETED = "COMPLETED"
    LIMIT_REACHED = "LIMIT_REACHED"
    ADVISE_LIMIT = "ADVISE_LIMIT"
    STOPPED = "STOPPED"
    ERROR = "ERROR"


class ExecutionMode(StrEnum):
    EXECUTE = "EXECUTE"
    SUGGEST_ONLY = "SUGGEST_ONLY"


class StateMachineMode(StrEnum):
    DRIVE = "drive"
    OBSERVE = "observe"


class StopSource(StrEnum):
    DASHBOARD = "dashboard"
    HOTKEY = "hotkey"
    API = "api"
    SIGNAL = "signal"
    INTERNAL = "internal"


class ReadingSource(StrEnum):
    VISION = "vision"
    GEP = "gep"
    DERIVED = "derived"
    SIMULATOR = "simulator"


class MilestoneKind(StrEnum):
    ROUND_RESULT = "ROUND_RESULT"
    LEVEL_UP = "LEVEL_UP"
    AUGMENT_CHOSEN = "AUGMENT_CHOSEN"
    SURRENDER = "SURRENDER"
    MATCH_END = "MATCH_END"


class SourceModule(StrEnum):
    ITEM_MANAGEMENT = "item_management"
    RESOURCE_MANAGEMENT = "resource_management"
    AUGMENT_SELECTION = "augment_selection"
    GAMEPLAY_SCENARIO = "gameplay_scenario"


class RunLimitStatus(StrEnum):
    OK = "OK"
    LIMIT_REACHED = "LIMIT_REACHED"
