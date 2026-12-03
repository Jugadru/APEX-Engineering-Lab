# Stage A1 — native full-episode evidence

Parent 75f63b4f74628b6cca7b0d08ea3430d54b472e1f. Native QA 47015063246: all three original A1 tests
passed on Python 3.10 and 3.13. Python 3.13 ran 842 tests in
444.173 s; one known failure in rejected early-return experiment.
Python 3.10 overall cancelled. Nine of ten parent workflows passed.
No full-episode A1 evidence yet.

Add four-car fixture with two automatic decision domains and two
manual singletons; independently enumerate every joint combination,
including a rejected closing pair and an accepted combination.
Add persisted witness verifier rebinding original input digest,
width, offsets, duration, hashes, scope and terminal requirements.
Only witnesses are independently validated; library exhaustion
remains scoped diagnostic, not a general impossibility certificate.

Add separate native evidence workflow, exact revision checkout and
Python 3.10/3.13 matrix, 15 minute job timeout, existing 50000 pair
budget, no fail-fast between versions. Reports/replay/hash manifest
archived. Workflow success means evidence was collected and checked,
not that every case has a witness or that release is approved.
No change to existing Engineering Lab QA or release gate.
No change to driving code, original tests, scenarios, or budgets.
Local container ClientError; new tests/workflow NOT_RUN at publication.
Stage A2 remains pending actual full-episode evidence.
