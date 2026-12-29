"""Storage management for the Chore Tracker integration."""

import asyncio
import logging
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store

from .const import DOMAIN
from .models import PersonProfile, Reward, RewardClaim, TaskMetadata

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1
STORAGE_MINOR_VERSION = 1


class ChoreTrackerStore:
    """Manage persistent storage for chore tracker data."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        """Initialize the store."""
        self._hass = hass
        self._store = Store(
            hass,
            version=STORAGE_VERSION,
            minor_version=STORAGE_MINOR_VERSION,
            key=f"{DOMAIN}.{entry_id}",
            atomic_writes=True,
        )
        self._data: dict[str, Any] = {
            "persons": {},
            "task_metadata": {},
            "rewards": {},
            "reward_claims": {},
        }
        self._lock = asyncio.Lock()

    async def async_load(self) -> None:
        """Load data from storage."""
        async with self._lock:
            if (data := await self._store.async_load()) is not None:
                self._data = data
                self._unassign_up_for_grabs_tasks()
                _LOGGER.debug("Loaded chore tracker data from storage")
            else:
                _LOGGER.debug("No existing data found, starting with empty storage")

    def _unassign_up_for_grabs_tasks(self) -> None:
        """Update up-for-grabs tasks from when these still had a person."""
        for data in self._data["task_metadata"].values():
            if data.get("up_for_grabs") and data.get("assigned_to_person"):
                if data.get("completed_at"):
                    data["up_for_grabs"] = False
                else:
                    data["assigned_to_person"] = None

    async def async_save(self) -> None:
        """Save data to storage."""
        async with self._lock:
            await self._store.async_save(self._data)
            _LOGGER.debug("Saved chore tracker data to storage")

    def get_all_data(self) -> dict[str, Any]:
        """Get all data."""
        return self._data

    # Person Profile methods
    def get_person_profile(self, person_entity_id: str) -> PersonProfile | None:
        """Get person profile by entity ID."""
        data = self._data["persons"].get(person_entity_id)
        return PersonProfile.from_dict(data) if data else None

    def get_all_person_profiles(self) -> list[PersonProfile]:
        """Get all person profiles."""
        return [
            PersonProfile.from_dict(data)
            for data in self._data["persons"].values()
        ]

    async def async_add_person_profile(self, profile: PersonProfile) -> None:
        """Add or update a person profile."""
        self._data["persons"][profile.person_entity_id] = profile.to_dict()
        await self.async_save()

    async def async_update_person_profile(self, profile: PersonProfile) -> None:
        """Update a person profile."""
        self._data["persons"][profile.person_entity_id] = profile.to_dict()
        await self.async_save()

    async def async_remove_person_profile(self, person_entity_id: str) -> None:
        """Remove a person profile."""
        if person_entity_id in self._data["persons"]:
            del self._data["persons"][person_entity_id]
            await self.async_save()

    # Task Metadata methods
    def get_task_metadata(self, uid: str) -> TaskMetadata | None:
        """Get task metadata by UID."""
        data = self._data["task_metadata"].get(uid)
        return TaskMetadata.from_dict(data) if data else None

    def get_all_task_metadata(self) -> list[TaskMetadata]:
        """Get all task metadata."""
        return [
            TaskMetadata.from_dict(data)
            for data in self._data["task_metadata"].values()
        ]

    def get_person_task_metadata(
        self, person_entity_id: str | None
    ) -> list[TaskMetadata]:
        """Get all task metadata for a person, or of unassigned tasks for None."""
        return [
            TaskMetadata.from_dict(data)
            for data in self._data["task_metadata"].values()
            if data.get("assigned_to_person") == person_entity_id
        ]

    async def async_add_task_metadata(self, metadata: TaskMetadata) -> None:
        """Add task metadata."""
        self._data["task_metadata"][metadata.uid] = metadata.to_dict()
        await self.async_save()

    async def async_update_task_metadata(self, metadata: TaskMetadata) -> None:
        """Update task metadata."""
        self._data["task_metadata"][metadata.uid] = metadata.to_dict()
        await self.async_save()

    async def async_remove_task_metadata(self, uid: str) -> None:
        """Remove task metadata."""
        if uid in self._data["task_metadata"]:
            del self._data["task_metadata"][uid]
            await self.async_save()

    # Reward methods
    def get_reward(self, uid: str) -> Reward | None:
        """Get reward by UID."""
        data = self._data["rewards"].get(uid)
        return Reward.from_dict(data) if data else None

    def get_all_rewards(self) -> list[Reward]:
        """Get all rewards."""
        return [
            Reward.from_dict(data)
            for data in self._data["rewards"].values()
        ]

    def get_available_rewards(self) -> list[Reward]:
        """Get all available rewards."""
        return [
            Reward.from_dict(data)
            for data in self._data["rewards"].values()
            if data.get("available", True)
        ]

    async def async_add_reward(self, reward: Reward) -> None:
        """Add a reward."""
        self._data["rewards"][reward.uid] = reward.to_dict()
        await self.async_save()

    async def async_update_reward(self, reward: Reward) -> None:
        """Update a reward."""
        self._data["rewards"][reward.uid] = reward.to_dict()
        await self.async_save()

    async def async_remove_reward(self, uid: str) -> None:
        """Remove a reward."""
        if uid in self._data["rewards"]:
            del self._data["rewards"][uid]
            await self.async_save()

    # Reward Claim methods
    def get_reward_claim(self, uid: str) -> RewardClaim | None:
        """Get reward claim by UID."""
        data = self._data["reward_claims"].get(uid)
        return RewardClaim.from_dict(data) if data else None

    def get_all_reward_claims(self) -> list[RewardClaim]:
        """Get all reward claims."""
        return [
            RewardClaim.from_dict(data)
            for data in self._data["reward_claims"].values()
        ]

    def get_pending_reward_claims(self) -> list[RewardClaim]:
        """Get all pending reward claims."""
        return [
            RewardClaim.from_dict(data)
            for data in self._data["reward_claims"].values()
            if not data.get("approved", False)
        ]

    def get_person_reward_claims(self, person_entity_id: str) -> list[RewardClaim]:
        """Get all reward claims for a specific person."""
        return [
            RewardClaim.from_dict(data)
            for data in self._data["reward_claims"].values()
            if data.get("claimant_person") == person_entity_id
        ]

    async def async_add_reward_claim(self, claim: RewardClaim) -> None:
        """Add a reward claim."""
        self._data["reward_claims"][claim.uid] = claim.to_dict()
        await self.async_save()

    async def async_update_reward_claim(self, claim: RewardClaim) -> None:
        """Update a reward claim."""
        self._data["reward_claims"][claim.uid] = claim.to_dict()
        await self.async_save()

    async def async_remove_reward_claim(self, uid: str) -> None:
        """Remove a reward claim."""
        if uid in self._data["reward_claims"]:
            del self._data["reward_claims"][uid]
            await self.async_save()
