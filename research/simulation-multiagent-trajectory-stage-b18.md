# B1.8 — delayed commands and historical repair

Parent 0fac484b61b920ec4713029eeaa3c82be200611f. B1.7 native run 47204146517 Python 3.13:
three unit tests pass, original 20/20 comparable, same 2545 mm
residual as B1.4, prior adverse 12/12 strict complete but new mirrored
rear-surge residuals 442 mm, two transitions 600 mm each. Nine
contingency attempts, four accepted, 22 examined branches, six
repairs, two repaired; zero recourse adoptions. Python 3.10 still
running at inspection. QA 47204146696, 869 tests 408.942 s one
historical early-return failure 120 -> 65 ticks. Platform Replay
47204147033 fully passes all three OS and comparison. No release.

B1.8 separate candidate: test constant independent manual increments
and delayed switches (16/40 ticks) for each manual while others keep
observed increment. Compare from exact same live observation using
cloned B1.4 controller feedback, including its real replanning after
suffix invalidation, rather than ordinary feedback alone. No recursive
challenger simulation; no future actual calendar or commands.
80 hypothetical ticks, at most 32 branches. Immutable predicted
manual/manual conflict limits both to identical safe hypothetical
prefix, at least 20 ticks; report explicit limit and reject unresolved
short prefix. Actual episode never truncated or waived. All tested
branches must be complete and nonworse on lateral costs (or candidate
complete when reference cannot); still only a finite conditional
screen, no recursive feasibility proof or guarantee. More expensive;
new candidate could reject all changes. B1.7 retained, no claim of
recourse adoption. B1.4 remains best nonregressing reference.
No fixture IDs or future episode length consulted.

Historical QA repair: preserve exact old controller as RejectedController
and route historical diagnosis explicitly to rejected_stream; original
acceptance tests unchanged. Current historical controller prefers
ordinary cooperative planner; novel early maneuver only if all-peer
longitudinal reachable intervals remain separated across 140 ticks,
using widest dry [-500,+300] speed increments, periodic wrap and
existing preventive margin including carry uncertainty. Check actual
path length and revalidate early active plans; abort on loss of isolation.
This deliberately restricts the old rejected behavior in traffic,
not a fix for full multi-agent recovery. It may still fail original QA;
no pass asserted before native test.

Three new contracts plus unchanged historical tests in dedicated B1.8
workflow, full 32 comparisons against B1.4 on both runtimes,
strict original and predecessor gates. Existing B1.5/B1.7 checks
remain visible as historical research; do not call those green.
Current local container ClientError; Python alternate also failed.
All new code NOT_RUN; no promotion. No thresholds weakened.
