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
ATTR_UP_FOR_GRABS = "up_for_grabs"

# Events
EVENT_CONFETTI_TRIGGER = "chore_tracker_confetti_trigger"
EVENT_REWARD_APPROVED = "chore_tracker_reward_approved"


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
