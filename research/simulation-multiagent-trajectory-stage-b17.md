# B1.7 — bounded conditional recourse

Parent 13f20e2df74c4fe1668e3b3e35b905dba3ca3a9c. Actual B1.6 native run 47192501583,
3 tests each Python 3.10/3.13. Identical 57 branch outcomes:
19 improvement, 17 equal, 7 cost regression, 1 candidate incomplete,
13 both incomplete. Nine accepted early-settle plans in seven cases.
Wet rear-surge physical divergence at tick 20, each with one cost
regression branch then an improving accepted plan at 55. Wet transition
mirrors no accepted early-settle plans, so the branch audit does not
diagnose those remaining returns. Both-incomplete is not a proof of
infeasibility; B1.6 uses only specific fallback policy. B1.5 remains
rejected. B1.4 remains experimental comparator. 10/13 workflows green;
Platform Replay run 47192501823 records Ubuntu and Windows success,
macOS cancelled, compare skipped; not established physics mismatch.
Historical QA and B1 strict still fail.

B1.7 opt-in controller: screen each B1.5 nominal replacement against
B1.4 local alternative from identical observation and policy state.
All independent constant manual hypotheses, common first observed
manual commands, same 40-tick comparison. On a bad branch try up to
two branch-specific joint recovery tails after exact common first
action. 80 hypothetical tick repair horizon, collision-free prefix
must cover the comparison window, original terminal reserve and
independent rational verification. Replay repaired branch must
complete 40 ticks using exact suffix. Identical immutable manual
conflicts do not warrant a futile automatic repair. Both incomplete
without verified repair rejects novel action; reference-incomplete
candidate-complete is conditional feasibility progress, not a cost
comparison. Require all branches (max 16); reject on first unresolved
branch and report examined/required. Retain accepted repaired suffixes
for exact state/command/environment match only, otherwise ordinary
replanning. No actual future inputs or episode-end knowledge.
This is bounded conditional screening and recourse, not a general
robust MPC guarantee, recursive feasibility certificate or universal
safety claim. Ordinary fallback itself is not certified for all
branches. Conservative screening may lose B1.5 dry-2 progress;
may not resolve wet transition cases; must measure actual results.
Hypothesis horizon, branch/repair budgets experimental. No tuned
case IDs or new speed caps. Original B1.4/B1.5 unchanged.

Three contracts, separate native workflow and strict behavioral job
on all 32 unchanged fixtures and both runtimes. Predecessor gate
against B1.4 plus existing original gate. No release promotion.
Local execution attempt in current turn returned ClientError.
New code and tests NOT_RUN at publication. Next investigate actual
branch evidence, terminal recoverability and transition cases;
performance optimization and fresh holdouts remain pending.
