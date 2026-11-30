# Recovery REV9.2.2 — exact integer collision audit

REV9.2.1 QA run 46514428296: 10/10 workflows, 767 tests per runtime.
Profiling wet sample 0 (Python 3.13) found 8004 Fraction oracle calls,
0.54385888 s inclusive of 0.674221562 s total profiled self time in
forward_filtered. The optimized forward search itself preserved exact
frames and node counts, but all eight frozen episodes still stop early.

New opt-in audit="integer" uses exact rational boundary events represented
by numerator/positive denominator integer pairs. Compare via cross products,
evaluate periodic geometry using scaled integers, reduce the earliest
fraction by gcd. Reject only disjoint inclusive coordinate bounds. Batch
validates each motion once using the original endpoint contract and checks
all unordered pairs. No change to margin, dimensions, interpolation or
controller, no new tolerance. The default remains Fraction; reference replay
always uses the original full Fraction oracle on every pair.

Added exact first-contact tests (2500 seeded and seven explicit cases),
batch oracle comparisons on 4/24 cars, invalid input checks, full independent
episodes and all eight frozen samples with both candidate search variants.
Timing uses three same-workload measurements per audit, alternating order;
reports medians and raw samples, no performance claim before execution.
No original tests or criteria removed. Unfinished episodes remain blockers.
Local container command returned ClientError; CI pending. No merge or release.
