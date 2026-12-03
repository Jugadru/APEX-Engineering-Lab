# Stage A1 — offline joint trajectory primitive library

Parent 4e462e91e04820823f1314f70ab24474775eb712. This implements the first bounded component of Stage A,
not the complete time-expanded integer lattice, and does not advance
a release or implement a causal controller. Previous source untouched.

Scope: 2–4 vehicles, 50 ms, original full horizon, original physical
envelope, lateral stopping guard, hard periodic collision geometry,
flag caps/non-green crossing, immutable manual actions. The preventive
projection margins remain unchanged in the existing controllers; this
offline oracle checks the original hard geometric constraints rather
than claiming a robust preventive certificate.

Enumerate constant/reference speed targets plus seven offsets and
side/return schedules (10-tick hold grid up to 100). The entire known
calendar and manual continuation are used offline. Independent path
generation is followed by exact joint assignment of all cars, including
manual singleton paths. Deterministic MRV backtracking, lazy scoped
pair cache, exact periodic interval test and independent Fraction
boundary-event replay of every selected segment. Complete only within
the declared candidate library, not all possible tick actions. Search
budget 50000 pair compatibility probes; no feasible path is an
INCONCLUSIVE result outside this scope. First witness, not optimum.

Tests: tiny product vs backtracking, exhaustive negative and budget
negative, remainder tamper, wrap contact, mirrored reachable paths.
CLI evaluates all three original critical episodes (five held vehicles),
with every automatic required centred and settled at terminal tick.
Witness sequences and digest included in report. No future information
may cross into a later online controller. No changes to baseline, existing
test failures, acceptance rules or default policy.

Local container returned ClientError. New tests and original episode
search NOT_RUN. Native parent CI 9/10, prior early-return QA failure.
Stage A1 is a design step; a full time-expanded lattice oracle and
additional independent cross-checks remain required before Stage B.

CLI:
python3 -m engineering_lab.simulation_joint_trajectory_oracle --output /path/to/stage-a.json
