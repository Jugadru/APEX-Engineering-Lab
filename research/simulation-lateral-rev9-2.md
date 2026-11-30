# REV9.2 — forward checking / dynamic MRV challenger

REV9 froze eight joint episodes before completion. REV9.1 corrects the QA
wall-clock timeout; full CI not yet complete when this slice was created.

Optional forward solver preserves the exact original domains and pairwise
constraints, the 4096 attempted-assignment budget, deterministic preference
order inside each domain, and transactional failure. It prunes unsupported
future options after each assignment and uses dynamic minimum remaining
values to choose the next variable. Cache hits do not count as new pair
evaluations. Pair evaluations are counted separately from assignment nodes;
runtime must also be compared. Legacy solver remains the default.
Not all pathological orderings are solved by forward checking alone.

Tests include 500 seeded exhaustive comparisons, permutation, an adversarial
24-agent conflict, node budget exhaustion, independent 4/24-car return
episodes and all eight original Monte Carlo samples with timing and completion
diagnostics. The original frozen tests and criteria are unchanged. A stopped
episode is not a pass of the release gate. No future event access.
No local Python result: container invocation returned ClientError.
CI evidence required. No merge or release.
