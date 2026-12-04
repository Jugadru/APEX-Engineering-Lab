# B1.9 — diagnose remaining recovery windows

Parent 5b4666ca7e08bafd781dbfdf5f2a7e3a92532ca5. Actual B1.8 run 47208411048:
six tests each runtime; 32 comparable, same B1.4 residuals
(2545 mm dry-2, 600 mm each wet transition); no individual regressions,
all twelve additional strict complete. Nine delayed screens, zero
accepted, 35 branches examined, 140808 generated versus 14022
B1.4. Strict job 144645600342 fails only both full-return checks;
B1.4 predecessor gate passes both runtimes. QA run 47208410672
passes 872 tests per runtime (1744 total); historical repair is
validated against unchanged tests. Platform Replay passes.
12/15 workflows green; three behavioral experiments still red.
Do not change historical repair or promote B1.8.

Next investigate the distinction between late physical inability and
a poor planner. Use exact actual visited states from B1.4 and remaining
recorded manual commands/calendar (offline only). Necessary relaxed
integer lateral displacement bound for reaching y=dy=0 within each
remaining horizon, using max step/acceleration and terminal braking
reach. Failing bound proves impossibility under that relaxation;
passing is not a sufficiency proof. Compare factored joint library
with focal-only recovery while freezing all other vehicles to their
actual recorded paths. Include verified centred recorded continuations
as explicit hindsight guides. Independent Fraction sweep and exact
original solver replay on both implementations. Sample every 20 ticks,
around calendar transitions and late ticks. No endpoint knowledge in
live controller, no fixture modification, no claim that finite search
exhaustion proves impossibility. Three scoped tests; separate evidence
workflow, original acceptance unchanged. Local command actually
returned ClientError. New tests and diagnoses NOT_RUN.

Research direction: predictive safety filters require viable fallback
and terminal safe sets, not merely rejection (The Safety Filter,
https://doi.org/10.1146/annurev-control-071723-102940).
Continuous-time CBS/SIPP suggests conflict-local search
(https://ijcai.org/proceedings/2019/6); kinodynamic adaptation is
required (https://ieeexplore.ieee.org/document/9982018/).
If joint but not focal-only witnesses occur, investigate cooperative
gap creation with bounded conflict-directed replans. If witnesses
exist late, improve low-level search and revalidation rather than
further broadening scenario filters. If necessary bound fails early,
act earlier with a causal recoverability objective; use offline
witnesses only to validate research, never as live guides.
Optimization must include deterministic per-state caching and measured
runtime, and new independent holdouts before promotion. No controller
changes in this commit. No release.
