# Stage A2 — bounded time-expanded joint lattice

Parent e469aac581b8b00dd93086100b827af060c3c395. A1 native workflow 47018581675:
both Python 3.10/3.13 jobs successful; four tests each, three verified
120-tick witnesses, matching hashes. Pair probes 91/278/299 (668).
Dry-2 cd8df951a6a372f5fd71a7fefa0cb60ccb02bed06a84123ecbee7b555b4cac04
Dry sandwich 1961a86c341528904149d77407f0d952c2f8018bcbbae1abbf0cc6db97e5c256
Wet sandwich 19391fa9111f507a8cab679a13950ff38979fdd200e8a9c963d52cdc3690938b
All automatics centred and settled; five previously held recovered
offline only. Original hard constraints verified; preventive robust
margin certificate and live control not established. Native full QA
still failed; ten of eleven workflows successful at parent.

A2 searches successive joint integer states, with per-tick domains,
all lateral integer steps under existing acceleration constraints,
longitudinal endpoints/current speed, optional guide action. Full
integer speeds only for tiny horizon <=2. State includes carry and
time. Dead-state memoization only after exhaustive local failure;
partial-action budget charged for rejected combinations too.
Necessary terminal reach pruning, exact pair collision and flag
checks. Independent rational witness replay, then original joint
solver must select the same actions in both reference and candidate
modes. A solver mismatch is reported, not silently treated as success.

For critical full episodes run 3000 partial-action budget unseeded,
20000 guided by independently validated A1 paths. Guided domain
includes guide speed and uses it as first-order hint; this is NOT
independent discovery or exhaustive full integer episode search.
Explicit budget/exhaustion results remain inconclusive beyond domain.
A1 artifact regenerated at same commit; no future data in live policy.

Three tests added: full integer one-tick independent enumeration,
two-tick replay/budget, two-auto four-car and roster permutation.
Extended native evidence workflow only; main QA and prior failures
unchanged. Runtime unavailable locally (ClientError), new tests
and A2 searches NOT_RUN. No Stage B or release authorization.
