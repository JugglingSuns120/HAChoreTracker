# TODO

## Bugs

- [ ] Stop the points sensor from restoring older values over the stored ones after a crash (not reproduced yet)
- [ ] Make these settings work:
  - [ ] Default points for daily tasks, chores and reward goals
  - [ ] Require approval for reward claims
- [ ] Update the version in the card URLs after an upgrade, so browsers load the new cards (not reproduced yet)
- [ ] Hide the approve and deny buttons on the reward approval card from users who are not admins, they only get an error
- [ ] Check that the reward claim and approval cards only list tracked people, and remove their fallback to everyone

## Before publishing to the Marketplace

- [ ] Add an icon at `custom_components/chore_tracker/brand/icon.png`
- [ ] Check the minimum Home Assistant version in `hacs.json`: it says 2025.1.0, but the tests only run on 2026.12.3
- [ ] Update the README, which still describes installing through HACS
- [ ] Replace the placeholder documentation links in the cards
- [ ] Test `bugfixes` and merge it into `main` (this should also clear the license check)
- [ ] Raise the version in the manifest and publish a GitHub release with the same tag
- [ ] Submit the repository to the Marketplace catalog (optional)

## Improvements

- [ ] Let edits to a repeating task from the to-do list apply to the days after it too, as they do from the admin page
- [ ] Decide on reward goals: build them out or remove them, they work like chores now
- [ ] Decide how completed tasks get cleaned up, only an admin can clear them now
- [ ] Add tests for the cards, which need Node
- [ ] Clean up the remaining Ruff warnings

## Done

- [x] Add an admin page to manage tasks, rewards, claims and points
- [x] Clear missed copies of repeating tasks after an upgrade, and after a task stops repeating
- [x] List the integration on the integrations page and not under helpers
- [x] Keep tasks that are added from the to-do list
- [x] Keep due dates and descriptions across restarts
- [x] Pay out all daily tasks once the day is complete, and take points back when a task is unchecked
- [x] Stop completed repeating tasks from reopening
- [x] List repeating tasks once
- [x] Repeat weekly tasks on the day they start and not always on Monday
- [x] Fix the blocking manifest read at startup
- [x] Add the task type to the assign card
- [x] Only list tracked people on the assign card
- [x] Limit approving rewards and adjusting points to admins
- [x] Limit creating, editing and deleting tasks, and creating rewards, to admins
- [x] Remove the auto-delete setting, which had no effect
- [x] Add translations, the MIT license, and the GitHub description and topics
- [x] Add regression tests, and run them on GitHub with hassfest and the Marketplace check
