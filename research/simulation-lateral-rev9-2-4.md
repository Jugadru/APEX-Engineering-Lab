# REV9.2.4 — select next experimental baseline, expose terminal evidence

REV9.2.3 SHA 50f98a84f31d77ef959f6ab5cdaba140ba2c93c0; QA run
46532280991 passed all ten workflows, 775 tests per Python runtime.
320 randomized plan comparisons passed per runtime. Cache test 400 requests
and two unique motions. Timing improvements modest and inconsistent:
prepared kernel slower in some workloads. All frozen episodes remain
incomplete. In both Python environments sparse search gives finite-domain
infeasibility rather than SEARCH_BUDGET in all four wet cases; maximum
nodes 27,24,24,24. Filtered forward reaches the same tick counts but exhausts
4096 nodes in three. This is evidence for selecting a research baseline,
not release authorization.

Select sparse + integer audit + original kernel for next anticipation
experiment, retain forward_filtered and prepared kernel as challengers.
Do not change any existing defaults. Named entrypoint fixes this combination
and the original 4096 node budget. Add opt-in terminal diagnostic report
with current flag/weather, domain sizes, empty-domain reason and pair
certificates: all discrete pairs of endpoints conflict under the original
Fraction oracle or non-green crossing rule. No proof of physical
inevitability or continuous infeasibility. Diagnostic inspection is
post-failure only and never changes the executed trajectory. Reference
replay independently checks the same failure evidence. Runtime of diagnosis
is not included in earlier benchmark claims.

Four added tests: cap/physical contradiction, fixed manual pair, independent
complete episodes, frozen diagnostic replay. All original tests preserved.
Local terminal attempted this turn, ClientError. CI must verify new code.
No merge, no promotion; next step is causal predictive policy, not more
micro-optimization. All eight originals remain release blockers.
