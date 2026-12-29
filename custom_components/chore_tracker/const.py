"""Constants for the Chore Tracker integration."""

from enum import StrEnum

DOMAIN = "chore_tracker"
CONF_PERSONS = "persons"

# Service names
SERVICE_ASSIGN_CHORE = "assign_chore"
SERVICE_CREATE_TASK = "create_task"
SERVICE_CREATE_REWARD = "create_reward"
SERVICE_CLAIM_REWARD = "claim_reward"
SERVICE_APPROVE_REWARD = "approve_reward"
SERVICE_DENY_REWARD = "deny_reward"
SERVICE_ADJUST_POINTS = "adjust_points"
SERVICE_GET_DAILY_VIEW = "get_daily_view"
SERVICE_GET_WEEKLY_VIEW = "get_weekly_view"
SERVICE_GET_TASK = "get_task"
SERVICE_GET_ALL_TASKS = "get_all_tasks"
SERVICE_GET_REWARDS = "get_rewards"
SERVICE_GET_REWARD_CLAIMS = "get_reward_claims"
SERVICE_GET_PERSON_SUMMARY = "get_person_summary"
SERVICE_GET_UP_FOR_GRABS_TASKS = "get_up_for_grabs_tasks"
SERVICE_CLAIM_TASK = "claim_task"
SERVICE_GET_TASK_DEFINITIONS = "get_task_definitions"
SERVICE_UPDATE_TASK = "update_task"
SERVICE_DELETE_TASK = "delete_task"
SERVICE_UPDATE_REWARD = "update_reward"
SERVICE_DELETE_REWARD = "delete_reward"

# Service fields
ATTR_NAME = "name"
ATTR_POINTS = "points"
ATTR_PERSON = "person"
ATTR_ASSIGNED_BY = "assigned_by"
ATTR_DUE_DATE = "due_date"
ATTR_RECURRENCE = "recurrence"
ATTR_DESCRIPTION = "description"
ATTR_POINT_COST = "point_cost"
ATTR_REWARD_UID = "reward_uid"
ATTR_CLAIM_UID = "claim_uid"
ATTR_APPROVER = "approver"
ATTR_AMOUNT = "amount"
ATTR_DATE = "date"
ATTR_START_DATE = "start_date"
ATTR_TASK_TYPE = "task_type"
ATTR_FREQUENCY = "frequency"
ATTR_DAYS_OF_WEEK = "days_of_week"
ATTR_END_DATE = "end_date"
ATTR_RECURRENCE_FREQUENCY = "recurrence_frequency"
ATTR_RECURRENCE_DAYS_OF_WEEK = "recurrence_days_of_week"
ATTR_RECURRENCE_END_DATE = "recurrence_end_date"
ATTR_UP_FOR_GRABS = "up_for_grabs"
ATTR_TASK_UID = "task_uid"
ATTR_STATUS = "status"
ATTR_INCLUDE_COMPLETED = "include_completed"
ATTR_AVAILABLE_ONLY = "available_only"
ATTR_CREATED_BY = "created_by"
ATTR_PENDING_ONLY = "pending_only"
ATTR_REPEATABLE = "repeatable"
ATTR_AVAILABLE = "available"

# Events
EVENT_CONFETTI_TRIGGER = "chore_tracker_confetti_trigger"
EVENT_REWARD_APPROVED = "chore_tracker_reward_approved"

# Configuration options
CONF_DEFAULT_DAILY_TASK_POINTS = "default_daily_task_points"
CONF_DEFAULT_CHORE_POINTS = "default_chore_points"
CONF_DEFAULT_REWARD_GOAL_POINTS = "default_reward_goal_points"
CONF_UPDATE_INTERVAL = "update_interval"
CONF_ENABLE_CONFETTI = "enable_confetti"
CONF_CONFETTI_DAILY_COMPLETION = "confetti_daily_completion"
CONF_CONFETTI_REWARD_APPROVAL = "confetti_reward_approval"
CONF_REQUIRE_REWARD_APPROVAL = "require_reward_approval"

# Default values
DEFAULT_DAILY_TASK_POINTS = 5
DEFAULT_CHORE_POINTS = 10
DEFAULT_REWARD_GOAL_POINTS = 20
DEFAULT_UPDATE_INTERVAL = 5  # minutes
DEFAULT_ENABLE_CONFETTI = True
DEFAULT_CONFETTI_DAILY_COMPLETION = True
DEFAULT_CONFETTI_REWARD_APPROVAL = True
DEFAULT_REQUIRE_REWARD_APPROVAL = True


class TaskType(StrEnum):
    """Task types."""

    DAILY_TASK = "daily_task"
    CHORE = "chore"
    REWARD_GOAL = "reward_goal"


class RecurrenceFrequency(StrEnum):
    """Recurrence frequency options."""

    DAILY = "daily"
    WEEKLY = "weekly"
    SPECIFIC_DAYS = "specific_days"
    ONE_TIME = "one_time"
