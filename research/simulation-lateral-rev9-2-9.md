# REV9.2.9 — strict release evidence gate

Parent 0225a89e868b2252e53378f19719fa230627db7b. QA 46720297422:
799 tests per runtime; both original robustness profiles passed 45 criteria
each on both Python 3.10 and 3.13. Replay workflow 46720297468 succeeded
after retry; macOS 168 tests, Windows/Linux/macOS comparison and numeric
steering PASS, exact legacy digest 08bbb17ef1a59092ef291cabb0d7a5a664d36bc58fc80119522abac7d6bf7822.
The comparison is the existing platform replay, not cross-platform proof
of the new full fleet controller.

Prior strict frozen gate 7/8; dry 3 stops at 85 (fixed manual pair 1,3).
Adverse stress 4/6; narrow cases 109/120 with scoped upper bound reached.
Terminal return: dry 2 car 2 at -3000 mm with peer 1 only 687 mm behind,
sandwich wrap both weather cases retain two offset autos. Current projection
does not prove an earlier return impossible.

New module binds verified legacy registry result and plan to exact source
scenario, config and current revision, checks all 45 unchanged criteria,
collects fresh strict candidate evidence over 8 frozen + 12 adverse cases.
No certificate converts incomplete strict status to PASS. Negative controls
have separate expectation checks. Report distinguishes incomplete return
evidence, unexecuted oriented track integration and post-merge regression.
Legacy passes are not proof of new controller satisfying those criteria.
Explicitly BLOCKED / NOT_AUTHORIZED; --require-pass exits nonzero.
CI collects and uploads JSON without presenting an evidence-collection
success as release success; existing tests and commands intact. Two new
unit tests for coverage and fail-closed strict aggregation. No controller
change, no scenario change, no merge. Local container invocation failed
ClientError. New integration and artifact output await CI.
