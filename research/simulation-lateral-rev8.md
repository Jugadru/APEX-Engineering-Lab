# REV8 — bounded joint multi-agent endpoint selection

REV7 CI 46323375177: all 10 workflows, 747 tests per runtime; six new
width cases complete return, wet intermediate widths 54 -> 0 pair-ticks,
no frozen pair regressions. Remaining 6 m wet conditional conflict and
sudden SC incompatibility are not resolved.

REV8 is a separate one-tick experimental adapter, not yet wired into the
focal-controller simulation stream. Reuses integer envelope, periodic
swept collision and existing frozen snapshots. Enumerates physically
bounded automatic speed and lateral step alternatives; manual requests
are immutable singleton domains. Canonical bounded backtracking tests
simultaneous endpoints, caches pair conflicts and reports empty domain,
fixed manual contact, discrete infeasibility or exhausted search budget
without partially committing state. Retains actual flag cap and no-pass
constraint. This is a feasibility search, not a global optimum or proof
of continuous physical safety.

Local Python 3.13 executed the standalone joint search against 500 seeded
exhaustive abstract comparisons, permutation, budget and 24-agent cases.
The repository clone was blocked by DNS, so the integrated geometry
adapter and full suite require CI. New fixtures check lateral convergence
across the finish line, manual contacts, sudden SC and 24-car grids.
No original tests, criteria, controller variants or scenario files changed.
No merge, promotion, curvature or horizon claim.
