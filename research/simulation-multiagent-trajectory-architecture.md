# APEX — Multi-agent trajectory architecture: design baseline

Status: DESIGN_ONLY / NOT_RUN / RELEASE_BLOCKED.
Companion closure: research/simulation-lateral-rev9-2-9-5-3-closure.md.
Target remains v0.10.6.2. This is not REV10 or a new release.
Do not begin another parameter sweep. Advance only by stage evidence.

## Problem and scope

The existing joint solver is an exact discrete one-step feasibility
filter with limited domains. The current return planner selects individual
constant-speed paths and reservations. The last experiment rolls two
first actions forward with ordinary feedback for 40 ticks; it cannot
invent a joint sequence. Replace proposal generation, not collision
constraints, with multi-step joint trajectory search.

Keep the synthetic integer 50 ms model as the first executable domain.
No claim of calibrated tyre dynamics, Frenet geometry, yaw, real racing
physics, or real-time performance. No future actual events or commands
may enter the online controller. Use offline omniscient tools only as
explicitly labelled diagnostic upper bounds.

## Architecture

Layer 0: immutable state and rules.
Use current snapshot, lateral step, integer movement remainder, actual
current weather/flag and current immutable manual requests. Bind model
version, scenario digest, roster, and constraints. Reuse coupled.envelope,
stopping_distance, exact periodic swept oracle and independent replay.
No reduced geometry or safety margins. Preserve current rules and caps.

Layer 1: physically reachable motion primitives.
Generate sequences of acceleration-bounded longitudinal and lateral
actions: continue, settle, escape either reachable side, hold corridor,
return, accelerate/decelerate to create space. Include non-centred
terminal states if needed for safety. Generate from current state, not
templates that teleport. Each action validates coupled envelope,
boundary/stopping guard and flags. Retain integer progress remainder.
Enumerate small exact subproblems to establish completeness *within
their domain*. Distinguish bounded search failure from impossibility.

Layer 2: conflict graph and joint assignment.
Build conservative space-time interaction components including periodic
track images. Enumerate candidate paths for each interacting automatic
vehicle (including centred peers that can react). Select mutually
compatible paths with deterministic conflict-based search or branch
and bound over a time-expanded lattice. Compare both methods in a
small component before selecting. Manual paths are exogenous; current
manual endpoint exact, future possible controls represented explicitly.
No automatic ID priority except reproducible tie-breaking; check
permuted identities and mirrored conditions.

Layer 3: uncertainty and recoverability.
For each forecast branch, keep common first action and verify bounded
continuations. Model observed manual request, constant speed, maximum
admissible acceleration and braking, and independent per-manual
hypotheses; avoid treating synchronized extremes as all combinations.
Represent weather/flag changes as explicit hypothetical disturbances,
never the actual future calendar. Impossible instantaneous caps and
immutable manual/manual collisions must remain explicit infeasibilities.
Compute terminal contingency escape or safe corridor stopping,
not merely terminal centre. Seek a recoverable terminal set. Certify
only within declared disturbance model and integer domain.
If no certified action, distinguish unresolved search/budget/physical
certificate; fallback to existing reference with honest evidence,
not automatic assertion of safety. Revalidate each tick.

Layer 4: objective and policy.
Feasibility/recoverability first. Optimize collective and per-car return
costs with lexicographic/Pareto criteria: completion, centred stable
state, time displaced, accumulated |offset|, projected stopping offset,
unnecessary reversal count, pace and fairness. Compare to reference
and report individual tradeoffs; do not conceal losses by summing.
Maintain a viable suffix and explicit invalidation instead of losing
intent each tick. Commit only next action via unchanged joint solver;
if solver selects a different action, invalidate/revalidate suffix.
No hard-coded scenario ID or car ID eligibility. No permanent green
speed cap or forecast bound presented as a measured physical limit.

Layer 5: evidence and performance.
Record search status, nodes, candidate counts, components, conflict
certificates, action/suffix hashes, accepted/rejected actions, per-car
cost, wall time and peak memory separately from deterministic traces.
Prove cache/key independence across ticks, weather, flags, and remainders.
Use sparse components; exact small workloads first, larger grids later.
Choose budgets based on measured distributions and document failures.
Do not claim real-time operation before timing on representative host.

## Implementation stages (gates, not version numbers)

| Stage | Deliverable | Exit condition |
| --- | --- | --- |
| A — exact offline oracle | finite-horizon joint lattice for 2–4 vehicles; fixed manual continuation known only to oracle | independently checked swept paths, exhaustive tiny domain certificates, feasible witnesses or honest INCONCLUSIVE for five critical vehicles |
| B — nominal joint planner | search joint sequences from immutable current state, no future actual inputs | complete causal replay, original 20 + 12 prior adverse cases, no new automatic contacts or individual regressions; measurable progress |
| C — robust contingency | branch uncertainty and recoverable terminal set, persistent suffix | reject certified unsafe first actions, distinguish impossible inputs, preserve manual controls, no regressions under predeclared disturbances |
| D — performance | sparse decomposition, deterministic pruning, bounded search | exact agreement on small oracle workloads, benchmark 4/24 cars, report budget/time/memory, no silent approximate success |
| E — integration | oriented track projection, engine integration and regression | verified geometry, old 45 criteria per group, full release gate, all CI, then explicitly authorized merge and post-merge regression |

A is the next task: first prove search can produce simultaneous viable
paths on bounded small scenarios. Do not start B if A has not supplied
validated witnesses or a reasoned diagnosis. An exhaustive tiny lattice
does not establish real-world infeasibility. Use fresh independent
holdouts for later selection; all 32 already examined cases are known
validation/regression fixtures, not unseen holdouts.

## Non-negotiable acceptance

Preserve the eight original Monte Carlo inputs, twelve original adverse
fixtures, twelve additional prior adverse cases, and all previous tests
including the rejected early-controller regression. Maintain original
45 legacy criteria in both weather groups. Prior failures remain
blockers, not waivers. A physically contradictory negative control is
a correct rejection only if the original certificate and expectations
match; never count it as a strict completed run. Narrow cases, manual
contact and cap contradictions require explicit classification in
accordance with the existing release gate; do not weaken it.

Require all original release gates plus no new avoidable contacts,
no individual regressions, zero unresolved terminal returns, no
unresolved acceleration conflicts, physically bounded actions,
deterministic independent replay, unchanged manual requests, input
digests, evidence of search bounds and performance, oriented-track
validation and native CI. Preserve the original strict gate and
post-merge requirement; do not equate diagnostics with homologation.

Reference comparison: cooperative controller at 5effa00; current
experimental history at 759d7b880827e8874ccfdc35dc11acf66506726e. Document exact code and artifact hashes.
No merge or promotion until actual evidence justifies the release.
