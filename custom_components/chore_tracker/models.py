"""Data models for the Chore Tracker integration."""

from dataclasses import dataclass, field
from datetime import date, datetime

from homeassistant.util import dt as dt_util

from .const import RecurrenceFrequency, TaskType


@dataclass
class RecurrencePattern:
    """Recurrence pattern for tasks."""

    frequency: RecurrenceFrequency
    days_of_week: list[int] | None = None  # 0=Monday, 6=Sunday
    end_date: date | None = None

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "frequency": self.frequency,
            "days_of_week": self.days_of_week,
            "end_date": self.end_date.isoformat() if self.end_date else None,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "RecurrencePattern":
        """Create from dictionary."""
        return cls(
            frequency=RecurrenceFrequency(data["frequency"]),
            days_of_week=data.get("days_of_week"),
            end_date=date.fromisoformat(data["end_date"]) if data.get("end_date") else None,
        )


@dataclass
class TaskMetadata:
    """Extended metadata for todo items."""

    uid: str
    name: str
    task_type: TaskType
    points: int
    recurrence: RecurrencePattern | None
    assigned_to_person: str | None  # None while the task is up for grabs
    assigned_by_person: str | None = None
    up_for_grabs: bool = False
    created_at: datetime = field(default_factory=dt_util.now)
    completed_at: datetime | None = None
    due: date | None = None
    description: str | None = None
    points_awarded: int = 0  # Paid out for this task so far
    last_instance: date | None = None  # Last day a repeating task was created for

    @property
    def repeats(self) -> bool:
        """Return if this is the template that daily instances are created from."""
        if not self.recurrence:
            return False
        if self.recurrence.frequency == RecurrenceFrequency.SPECIFIC_DAYS:
            return bool(self.recurrence.days_of_week)
        return self.recurrence.frequency != RecurrenceFrequency.ONE_TIME

    @property
    def generated_description(self) -> str:
        """Description shown for tasks without one of their own."""
        parts = [f"Type: {self.task_type}", f"Points: {self.points}"]
        if self.recurrence:
            parts.append(f"Recurrence: {self.recurrence.frequency}")
        if self.assigned_by_person:
            parts.append(f"Assigned by: {self.assigned_by_person}")
        if self.up_for_grabs:
            parts.append("Up for grabs!")
        return " | ".join(parts)

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "uid": self.uid,
            "name": self.name,
            "task_type": self.task_type,
            "points": self.points,
            "recurrence": self.recurrence.to_dict() if self.recurrence else None,
            "assigned_to_person": self.assigned_to_person,
            "assigned_by_person": self.assigned_by_person,
            "up_for_grabs": self.up_for_grabs,
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "due": self.due.isoformat() if self.due else None,
            "description": self.description,
            "points_awarded": self.points_awarded,
            "last_instance": (
                self.last_instance.isoformat() if self.last_instance else None
            ),
        }

    @classmethod
    def from_dict(cls, data: dict) -> "TaskMetadata":
        """Create from dictionary."""
        return cls(
            uid=data["uid"],
            name=data.get("name", f"Task {data['uid'][:8]}"),  # Fallback for old data
            task_type=TaskType(data["task_type"]),
            points=data["points"],
            recurrence=RecurrencePattern.from_dict(data["recurrence"]) if data.get("recurrence") else None,
            assigned_to_person=data["assigned_to_person"],
            assigned_by_person=data.get("assigned_by_person"),
            up_for_grabs=data.get("up_for_grabs", False),
            created_at=datetime.fromisoformat(data["created_at"]),
            completed_at=datetime.fromisoformat(data["completed_at"]) if data.get("completed_at") else None,
            due=date.fromisoformat(data["due"]) if data.get("due") else None,
            description=data.get("description"),
            # Older data only has completed_at set on tasks that were paid out
            points_awarded=data.get(
                "points_awarded", data["points"] if data.get("completed_at") else 0
            ),
            last_instance=(
                date.fromisoformat(data["last_instance"])
                if data.get("last_instance")
                else None
            ),
        )


@dataclass
class PersonProfile:
    """Profile for a person in the system."""

    person_entity_id: str
    display_name: str
    total_points: int = 0
    points_spent: int = 0
    points_pending_approval: int = 0

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "person_entity_id": self.person_entity_id,
            "display_name": self.display_name,
            "total_points": self.total_points,
            "points_spent": self.points_spent,
            "points_pending_approval": self.points_pending_approval,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "PersonProfile":
        """Create from dictionary."""
        return cls(
            person_entity_id=data["person_entity_id"],
            display_name=data["display_name"],
            total_points=data.get("total_points", 0),
            points_spent=data.get("points_spent", 0),
            points_pending_approval=data.get("points_pending_approval", 0),
        )


@dataclass
class Reward:
    """A reward that can be claimed."""

    uid: str
    name: str
    description: str
    point_cost: int
    created_by_person: str | None
    available: bool = True
    repeatable: bool = True  # If False, reward becomes unavailable after approval

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "uid": self.uid,
            "name": self.name,
            "description": self.description,
            "point_cost": self.point_cost,
            "created_by_person": self.created_by_person,
            "available": self.available,
            "repeatable": self.repeatable,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Reward":
        """Create from dictionary."""
        return cls(
            uid=data["uid"],
            name=data["name"],
            description=data["description"],
            point_cost=data["point_cost"],
            created_by_person=data["created_by_person"],
            available=data.get("available", True),
            repeatable=data.get("repeatable", True),
        )


@dataclass
class RewardClaim:
    """A claim for a reward."""

    uid: str
    reward_uid: str
    claimant_person: str
    claimed_at: datetime
    approved: bool = False
    approved_by_person: str | None = None
    approved_at: datetime | None = None
    # As they were when claiming, the reward can change or be deleted later
    reward_name: str | None = None
    point_cost: int | None = None

    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "uid": self.uid,
            "reward_uid": self.reward_uid,
            "claimant_person": self.claimant_person,
            "claimed_at": self.claimed_at.isoformat(),
            "approved": self.approved,
            "approved_by_person": self.approved_by_person,
            "approved_at": self.approved_at.isoformat() if self.approved_at else None,
            "reward_name": self.reward_name,
            "point_cost": self.point_cost,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "RewardClaim":
        """Create from dictionary."""
        return cls(
            uid=data["uid"],
            reward_uid=data["reward_uid"],
            claimant_person=data["claimant_person"],
            claimed_at=datetime.fromisoformat(data["claimed_at"]),
            approved=data.get("approved", False),
            approved_by_person=data.get("approved_by_person"),
            approved_at=datetime.fromisoformat(data["approved_at"]) if data.get("approved_at") else None,
            reward_name=data.get("reward_name"),
            point_cost=data.get("point_cost"),
        )
