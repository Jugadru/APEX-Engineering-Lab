# Stage A2.1 — factored unguided lattice exploration

Parent 31d9fa0237ae7fa052c89cdd803e519abc33931c. Native run 47114002370, Python 3.10 job
144279957261 and Python 3.13 job 144279957766: seven tests each passed;
A1 and guided A2 verified all three 120-tick witnesses, identical
hashes in both environments, original solver replay 3/3. Guided
search used 480 partial-action attempts and 720 pair checks per case.
Unseeded DFS exhausted 3000 attempts in each case (0/3). No
independent discovery by that DFS. Ten of eleven workflows passed;
full QA still failed. No causal planner is validated.

A2.1 addresses depth-first combinatorial exploration through a
factored finite subdomain, not a larger DFS budget or use of A1
witnesses. Enumerate deterministic lateral side/start/release
schedules and constant speed targets from initial observations.
Backward cap-reachability for fixed lateral steps uses the recorded
calendar OFFLINE. Each speed is an original A2 unseeded endpoint or
current speed; every lateral action and transition is checked against
A2. Reject incompatible paths against immutable manual trajectories
before joint assignment. Use existing exact assignment and independent
rational verification; require original solver replay, and reverify
persisted JSON. No access to A1 reports, reference traces, or case
specific policy. Finite schedule count and separate bounded 50000
pair compatibility search; report generation/prefilter separately.
These budgets are not comparable to the DFS partial-action budget.

If a witness is found it is an independent offline construction in
the unguided A2 lattice, not a complete search of that lattice or a
causal discovery. No result yet on the three critical episodes.
Exhaustion remains INCONCLUSIVE. Choices of finite schedules and
speed targets are research design, not calibrated sporting rules.
Full real-time viability, robust uncertainty and preventive
projection margins still need later validation. No controller,
existing tests, release criteria or original workflows weakened.
New tests and workflow steps NOT_RUN at publication; local container
returned ClientError. Stage B not authorized by publication alone.
