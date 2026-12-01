# REV9.2.6 — immutable manual contact replay (diagnostic only)

REV9.2.5 commit 6694eba70261f8449307aa58df7bfc6d8e263232; QA
46541426172: all ten workflows succeeded; 783 tests on each Python version.
Seven of eight frozen samples complete 120 ticks, dry sample 3 stops at
85 due solely to the fixed manual pair (1,3). Total 925/960 committed ticks.
No automatic contact or audited constraint violation in committed ticks.

Keep strict behavior as default and keep all prior tests unchanged.
An explicit record mode permits only immutable manual/manual pair contact
in diagnostic kinematic replay, not an impact simulation. All pairs
involving automatic vehicles remain hard constraints; flag caps, stopping
guard, acceleration envelope, node budget, manual commands unchanged.
Every actual contact remains in raw contacts metric, pair identities and
separate fixed_manual_contacts metric. Any other contact or classification
mismatch is an error. Completed replay with manual contact has distinct
COMPLETE_WITH_FIXED_MANUAL_CONTACTS status and promotion NOT_AUTHORIZED.
No claim of collision-free completion, safety certification or physical
inevitability. No change to frozen inputs or existing release criteria.

New tests check strict/record distinction, automatic contact rejection,
explicit contact counts and full frozen replay against original longitudinal
manual runner and rational swept oracle. The full diagnostic replay
is a new experiment, not a replacement for the strict result. Future
return replanning, adverse scenarios, realistic post-impact response and
integration gate remain open. No merge.

Local Python 3.13.5 and /mnt/data accessible this turn; direct git remote
failed DNS resolution for github.com. No local integrated test result.
CI required.
