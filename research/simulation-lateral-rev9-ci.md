# REV9.1 — CI execution timeout correction

REV9 SHA 8682800795a701e1e141007fb802482e508e42bb, QA run 46334735635.
Both Python jobs completed 756 unit tests with OK. Python 3.13 completed
all subsequent checks. Python 3.10 job started at 01:24:56 UTC and was
canceled at 01:29:57 UTC in the final wet robustness verification. The
workflow job timeout was 5 minutes, consistent with the observed cancellation.
The configured job wall-clock allowance is increased to 10 minutes only.
No test, command, criteria, algorithm node budget or benchmark threshold
is removed or relaxed. A targeted retry of the original canceled job was
also requested. New SHA requires its own full CI.

Separate unresolved engineering blocker: all eight frozen joint episodes
terminated before 120 ticks (dry 44,30,19,77; wet 28,60,59,25).
The wet cases exhausted 4096 search nodes; dry cases reported three
NO_FEASIBLE_DISCRETE_OPTION and one EMPTY_DOMAIN. Zero audited contacts
before termination is not evidence of a completed safe episode. No merge
or promotion. REV9.1 is an infrastructure-only correction; future solver
work must preserve old variants and record completion and performance.
