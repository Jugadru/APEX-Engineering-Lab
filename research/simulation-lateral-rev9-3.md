# REV9.3 — sparse constraint graph challenger

REV9.2 CI 46397899541: 10/10 workflows, 760 tests per Python runtime.
Forward checking reduced nodes in several cases but wet episode elapsed time
increased about 5–6x; zero of eight original episodes completed. Retain both
old solvers; do not promote either as a release solution.

The optional sparse solver builds a conservative interaction graph from the
full range of discrete endpoint options. Inclusive periodic longitudinal and
lateral swept bounds plus non-green forward crossing bounds guarantee that
omitted pairs cannot conflict in the declared linear interpolation model.
Independent components share the original 4096 assignment budget. Within
each component dynamic MRV and forward checking use only actual graph edges.
No committed partial state, no reduced safety margin or flag cap. This is
a change in search ordering, not a change in physical alternatives. Exact
oracle checks every committed pair as before; separate randomized tests
check omitted pairs against the independent oracle and crossing rule.

Benchmarks and completion diagnostics compare the eight unchanged frozen
samples with legacy; the earlier forward comparison is retained. No claim
that improved computation alone resolves late tactical response or sudden
flag conflicts. Local container returned ClientError. CI required.
No merge or promotion.
