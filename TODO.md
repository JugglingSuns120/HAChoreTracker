# TODO

## Before publishing to the Marketplace

- [ ] Add an icon at `custom_components/chore_tracker/brand/icon.png`
- [ ] Test `bugfixes` and merge it into `main` (this should also clear the license check)
- [ ] Publish a GitHub release whose tag matches the manifest version
- [ ] Submit the repository to the Marketplace catalog (optional)

## Bugs

- [x] Limit task creation to admins, so nobody can award themselves points
- [x] Limit editing and deleting tasks, and creating rewards, to admins
- [ ] Make these settings work, or remove them:
  - [ ] Default points for daily tasks, chores and reward goals
  - [ ] Require approval for reward claims
  - [ ] Auto-delete completed tasks
- [ ] Stop the points sensor from restoring older values over the stored ones after a crash (not reproduced yet)
- [ ] Update the version in the card URLs after an upgrade, so browsers load the new cards (not reproduced yet)
- [ ] Only list tracked people on the assign card (not reproduced yet)

## Improvements

- [ ] Let edits to a repeating task apply to the days after it too
- [ ] Decide on reward goals: build them out or remove them, they work like chores now
- [ ] Add the regression tests to the repository
- [ ] Update the README, which still describes installing through HACS
- [ ] Replace the placeholder documentation links in the cards
- [ ] Clean up the remaining Ruff warnings
