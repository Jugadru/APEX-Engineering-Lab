# REV9.2.9.5.3 — failure investigation, no promotion

Parent c2cfad9fe8a541729184a0c1735caa91fe0b4169 rejected.
User local test: 2/3 PASS in 43.652 s; dry-2 stopped at 65/120,
both sandwich cases stopped at 80/120. Python 3.13 CI QA
46949856084 reproduced failure (823 tests, 481.270 s); Python
3.10 cancelled. Other nine workflows passed. No new contacts in
committed prefix; no evidence of complete safety.

Correct misleading comparative gate: noncomparable status/tick/metric,
replay or input changes block improvement. Existing strict assertions
unchanged; rejected early controller still fails until actually fixed.

Add offline CLI diagnosis: exact first physical divergence, full
critical vehicle and blocker histories, failed-state discrete domain
and pair certificates, baseline same tick. For each blocked pair,
enumerate integer physical options including lateral stopping guard,
speed ellipse, immutable manual actions, flags and exact rational
sweep; budget 20000 pairs. Pair witness is not global feasibility;
exhaustion is scoped to integer single-tick pair domain. No controller
changes or weaker acceptance. Not executed locally (ClientError).

Run python3 -m engineering_lab.simulation_early_return_failure --output
/path/outside/repo/early-failure.json (single line).
