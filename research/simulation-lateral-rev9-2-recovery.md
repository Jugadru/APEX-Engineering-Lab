# Recovery REV9.2.1 — profile and order-preserving graph filter

Parent REV9.3 SHA 8b16b0874a767f9cede3d95e29257bfe530aa6ce. QA run
46509879093: 764 tests OK per Python runtime. 13952 omitted option pairs
verified per runtime; wet sparse searches no longer exhaust 4096 nodes, but
all eight frozen episodes remain incomplete. Nine workflows successful,
platform replay queued at initial audit. Original REV9.2 and REV9.3
remain available; no reset or changes to default solver.

Recovery challenger forward_filtered applies the proven conservative graph
as an optional filter inside REV9.2 forward checking. Unlike sparse component
search it retains global MRV ordering, domain ordering, node count and status
(including budget exhaustion). Nonedges reuse the unchanged domain, without
evaluating its pair combinations. Same geometry and collision oracle, manual
authority, cap, boundary guard and 4096 assignment limit.

New tests compare exact assignment/status/node equivalence on 500 seeded
graphs at three budgets, complete independent 4/24-car episodes, and compare
every frame of all eight original Monte Carlo samples. Same-run wall time
for legacy, forward, filtered and sparse; cProfile on wet sample 0 reports
calls, exclusive time and cumulative time by relevant function. Timing is
diagnostic, not a claimed gate pass. Profiled runtimes not compared directly
to unprofiled timings. No claim of complete original scenarios or new
predictive policy. A future step must address late threat anticipation.

Local Python attempt returned ClientError; no local test or profiling
results claimed. CI required. No promotion, no merge.
