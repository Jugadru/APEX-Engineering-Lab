# B1.6 investigation — contingency branches, not a new controller

Parent a48cff15dcf637029c3e91d1c76f808412b3fc22; real B1.5 run 47174339457, both Python runtimes
14 tests each. Original 20/20 comparable, 4/5 returned, dry-2 -30/20
vs B1.4 -2545/65. Additional 12/12 comparable and strict complete,
wet rear surge L/R newly held +442/-69 and -442/69; wet transition
L/R remain -600/-75. B1.5 rejected, B1.4 retained as nonregressing
experimental reference. 125624 vs 14022 generated candidates;
9 accepted of 60 extended searches. No release.

Observed code selects per-car nominal dominance, then executes suffix
until observed state/command mismatch; no independent contingency
certificate, so nominal dominance does not imply actual dominance.
Hypothesis (not established cause): early-return choices reduce
recoverability after a change in manual acceleration. Also nominal
terminal centering is not recursively feasible. Earlier failed
single-hypothesis/rear shield experiments should not be repeated blindly.

Research references:
- Alsterda et al., Contingency Model Predictive Control for Automated
  Vehicles, IEEE 2019, https://ieeexplore.ieee.org/document/8815260/
- The Safety Filter: A Unified View of Safety-Critical Control in
  Autonomous Systems, https://doi.org/10.1146/annurev-control-071723-102940
- Andreychuk et al., Multi-Agent Pathfinding with Continuous Time,
  https://doi.org/10.24963/ijcai.2019/6
- Kinodynamic CBS, https://ieeexplore.ieee.org/document/9982018/

First run observational branch diagnosis on seven known cases
(three original critical, wet rear surge and wet transitions mirrored).
Check observed stream equals uninstrumented B1.5. Capture accepted
early-settle plans only; reconstruct B1.4 local alternative at same
state; never compare to a future actual trace. 40 hypothetical ticks,
first manual request exact, later each manual independently repeats
observed increment or -500, 0, +300 mm/s per tick; fixed observed
weather/flag. Persist suffix only when exact state and request agree,
then ordinary feedback. Compare per-car offset/stopping offset/exposure
only when both branches complete, report incomplete separately. This is
a bounded counterfactual of specific policies, not exhaustive robustness,
no guarantee, and not full B1.4 replan simulation. No accepted-plan
probes for cases without accepted early-settle decisions: explicitly
record zero; later need trigger/cost/domain diagnosis there.
No actual controller or prior strict CI changes. Separate native
diagnostic workflow and three unit tests; local pwd/list/python attempt
returned ClientError in this turn. New tests NOT_RUN at publication.

Next design if evidence supports: common first-action nominal and
contingency suffix with branch-specific recourse after observation,
a short recoverability horizon plus a separately checked terminal
escape/stop set. Handle predicted exogenous manual/manual conflicts
as forecast limits, not pass certificates. Separate classification of
nominal infeasibility, budget exhaustion and physical infeasibility.
Preserve original solver and all 32 acceptance fixtures; also fresh
holdouts including independent manual acceleration/brake, flag and
grip transitions. CBS/SIPP-like conflict-local pruning, exact carry,
deterministic ordering and cache equality before runtime claims.
No promotion, no new version until evidence.
