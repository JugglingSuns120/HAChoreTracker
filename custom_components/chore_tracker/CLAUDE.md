# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a Home Assistant custom integration called "Chore Tracker" - a family task and chore management system with a points-based reward system. It creates todo lists and point tracking sensors for each family member, allowing parents to assign chores, track completion, and manage rewards.

## Development Commands

Since this is a Home Assistant custom integration running inside a Home Assistant dev container:

```bash
# Restart Home Assistant to pick up changes
ha core restart

# View logs
ha core logs

# Check integration loading
ha core check
```

For code quality (run from the Home Assistant core directory, not the custom_components folder):
```bash
# Lint with ruff
ruff check homeassistant/components/chore_tracker

# Type check
mypy homeassistant/components/chore_tracker

# Format
ruff format homeassistant/components/chore_tracker
```

Tests are in `tests/`. Run them from the root of this repository, in a virtual environment of its own:
```bash
uv venv && uv pip install -r requirements_test.txt
.venv/bin/pytest -n auto
```

## Architecture

### Data Flow
```
Config Flow → Coordinator → Store → Home Assistant Storage
                 ↓
            Platforms (Todo, Sensor)
                 ↓
            Services (for external API calls)
```

### Core Components

**`coordinator.py`** - `ChoreTrackerCoordinator` is the central business logic hub:
- Manages task CRUD operations and points awarding
- Handles recurring task generation (daily/weekly/specific days)
- Controls reward claim workflow (claim → approve/deny)
- Fires confetti events on completion milestones
- Maintains in-memory cache of todo items (`_todo_items` dict)

**`store.py`** - `ChoreTrackerStore` handles persistence:
- Uses Home Assistant's `Store` class for JSON file storage
- Data keyed by config entry ID: `chore_tracker.{entry_id}`
- Four collections: `persons`, `task_metadata`, `rewards`, `reward_claims`
- All write operations use async lock for thread safety

**`models.py`** - Dataclasses with serialization:
- `TaskMetadata` - Extended task info (points, recurrence, assignment)
- `PersonProfile` - Points tracking (total, spent, pending)
- `Reward` / `RewardClaim` - Reward definitions and claim workflow
- `RecurrencePattern` - Task repetition configuration

### Platform Entities

**`todo.py`** - `ChoreTrackerTodoList`:
- One todo list entity per tracked person
- Supports create/update/delete with due dates and descriptions
- Points awarded automatically when task status changes to completed
- Syncs with task metadata from store on coordinator updates

**`sensor.py`** - `ChoreTrackerPointsSensor`:
- Tracks total points per person
- Exposes `points_spent`, `points_pending_approval`, `points_available` as attributes
- Uses `RestoreEntity` to persist points across HA restarts

### Admin Page

**`www/chore-tracker-panel.js`** - Sidebar page for admins, registered in `frontend.py` while the config entry is loaded. It uses the services, and `get_task_definitions` for templates and one-time tasks

### Key Business Rules

1. **Daily task points**: Awarded for all of a day's daily tasks once every one is completed. Unchecking a task takes its points back (for daily tasks, those of the whole day)
2. **Reward claims**: Require parent approval before points are deducted
3. **Recurring tasks**: Coordinator creates an instance per day from a template. Only instances are listed, and a missed one is replaced by the next. Deleting today's open instance also deletes the template. Open instances without a template are not listed, but stay stored so that past days can not be completed without them
4. **Up for grabs**: These tasks have no person (`assigned_to_person` is None) until someone claims them. Each day of a repeating one is claimed separately, daily tasks only count for a person's day once claimed

### Services

The integration exposes 21 services for frontend/automation interaction:
- Task management: `assign_chore`, `create_task`, `get_task`, `get_all_tasks`, `get_up_for_grabs_tasks`, `claim_task`, `update_task`, `delete_task`, `get_task_definitions`
- View services: `get_daily_view`, `get_weekly_view`, `get_person_summary`
- Rewards: `create_reward`, `update_reward`, `delete_reward`, `claim_reward`, `approve_reward`, `deny_reward`, `get_rewards`, `get_reward_claims`
- Points: `adjust_points`

Services with `SupportsResponse.ONLY` return data (for use in templates/scripts).

### Events

- `chore_tracker_confetti_trigger` - Fired on daily completion or reward approval
- `chore_tracker_reward_approved` - Fired when reward claim is approved

## Configuration

Single instance only. Configuration stored in `entry.options`:
- `persons`: List of person entity IDs to track
- Default point values for tasks/chores/rewards
- Confetti animation toggles

## File Dependencies

```
__init__.py → coordinator.py → store.py → models.py
     ↓                              ↓
config_flow.py                   const.py
     ↓
todo.py, sensor.py (platforms)
```

## Integration with Home Assistant

- Depends on `person` domain (required in manifest)
- Uses person entity IDs as primary keys for tracking
- Integration type: `service`, so it is listed on the integrations page and not under helpers
- Quality scale target: Bronze
