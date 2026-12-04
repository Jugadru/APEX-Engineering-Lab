# APEX Engineering Lab — REV9.2.9.5.3 experimental closure

Decision date: 2026-12-02. PR #86, branch lab/v0.10.6.2-lateral-escape.
Experimental head evaluated: 759d7b880827e8874ccfdc35dc11acf66506726e.
Decision: RESEARCH_LINE_CLOSED / RELEASE_BLOCKED / PROMOTION_NOT_AUTHORIZED.
This closes the heuristic research line, not v0.10.6.2. No merge, no
new release, no default policy change, no acceptance waiver.

## Evidence and disposition

Reference cooperative controller: 5effa00f75d9a76b4ea7e89188f59d442b7fb9d2.
Retain its current implementation and all earlier contracts. The reference
is an experimental comparator, not a homologated sporting release.
Latest integrated release remains v0.10.6.1.

Evidence below distinguishes user-supplied terminal results from native CI.
Local reports were supplied as terminal logs; raw external JSON artifacts
were not independently retrieved or cryptographically attested here.

| Revision / commit | Evidence | Decision |
| --- | --- | --- |
| 5effa00 (.9.5.1) | local 3/3, 28 assists, 5 held, 9810 mm | keep reference |
| 30e6db3 (.9.5.2) | local 2/2, 19.672 s; 130 projected and 139 fixed-peer witness windows, 2 solver overrides | retain diagnostic |
| c2cfad9 (.9.5.3) | local 2/3, 43.652 s; dry-2 65/120, both sandwiches 80/120 | reject |
| 32bdcdb | local 2/2; exhaustive 4370, 7939, 2593 integer pair options at failed states; no feasible pair | retain diagnostic and corrected gate |
| a6f2bf4 | local 3/3, 35.299 s; 20 comparable, 5 held, 9810 mm; three premature stops recovered | conservative experimental fallback |
| f1211cd | local 2/2; 120 comparisons; dv150-nominal 9130 mm, 4 held, but individual regression | reject fixed forecast promotion |
| 72c07a2 | local 3/3; 12 additional cases completed, 4 individual regressions, 2500 -> 8740 mm | preserve identity-aware gate and scenarios |
| 707598b | local 2/2, 8.438 s; 24/24 episodes complete; eligibility of car 4 caused five spillovers on car 1 | preserve causal diagnostic |
| 759d7b8 | local 4/4, 0.295 s; all 32 comparisons; 24 accepted, 39 rejected, 10000 hypothetical steps; unchanged offsets and held counts | archive joint selector as experiment |

No accepted early action on the five original critical vehicles in the
last joint selector. Original comparison 20/20 comparable, 5 held and
9810 mm; additional comparison 12/12 comparable, 2 held and 2500 mm.
Additional cases all completed with zero audited violations. Original
comparison contains pre-existing strict failures and negative controls:
dry-3 immutable manual/manual contact (35 pair-ticks recorded); both
narrow-closing cases stop at 109/120; instantaneous incompatible cap and
fixed-manual negative controls stop at zero as designed. They are not
strict release passes. Comparable does not mean complete or safe.

Final residuals on last reference-matching comparison:
dry-2 car 2 -2895 mm, step 30; dry sandwich cars 1/4 680/2610 mm,
steps -85/-60; wet sandwich 765/2860 mm, steps -90/-35.
Additional wet transitions car 1 1250 mm, step 20, each sign.
Original sum 9810 mm, additional sum 2500 mm. Neither improved.

## Native verification

At 759d7b880827e8874ccfdc35dc11acf66506726e, ten workflows were completed: nine successful, Engineering
Lab QA failed (run 46978365101).
Python 3.13 job 143812166586: 839 tests, 446.618 s, one failure in
test_original_frozen_and_adverse (rejected early controller).
Python 3.10 job 143812165877: cancelled, not a pass. Both job logs
show the corrected EARLY_RETURN_GATE FAIL and protected gate with
unchanged returns. No full suite approval. Keep this known failure
visible, do not skip or convert it to a passing release gate.

## Findings

1. Waiting for a settled displaced state misses earlier nominal windows.
2. A collision-free one-tick action or nominal return is not enough to
   preserve future controllability. The three failed states have
   exhaustive pair-domain certificates in the specified integer model,
   not proof of global impossibility at earlier states.
3. The conservative rear shield recovers prior completion but makes
   no terminal progress. Relaxing its forecast assumptions transfers
   displacement to another car and fails additional cases.
4. Single-car intervention confirms cross-agent effects in this model.
5. The last joint selector compares only a prefiltered novel first
   action against ordinary feedback; it does not search joint future
   plans. Forty-tick conditional rollouts can reject a harmful action
   but cannot discover a coordinated strategy absent from proposals.
6. Fixed-peer offline witnesses are conditional, not closed-loop
   certificates. All results are from a synthetic integer straight
   strip, not calibrated racing dynamics or oriented-track integration.

## Stop rule and handoff

Freeze heuristic changes in this line. Preserve all code and strict
tests in history and current branch. Do not ask the user to rerun the
same experiments. Next engineering activity is the architecture plan
in research/simulation-multiagent-trajectory-architecture.md.
No further experiment is claimed implemented by this closure.
No new runtime tests are needed for documentation-only changes; CI
for the closure commit itself is not yet verified.
