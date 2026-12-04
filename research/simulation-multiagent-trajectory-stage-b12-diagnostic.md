# B1.2 — suffix failure diagnosis, no policy change

Parent cbf13b0ce07bca690ed93220234b74bd6f787c26. Native B1.1 run 47131271109: both
Python versions five tests passed. Strict behavioral job
144356387944 failed for five criteria. Original 19/20 comparable,
dry sandwich still 105/120 with pair [1,2] nine of nine blocked,
wet sandwich recovered two, dry-2 unchanged. Additional 12/12
strict complete, two residuals 2500 mm unchanged. 15 plans,
594 suffix ticks, 12 renewals, four accepted, eight retained.
Each sandwich tried four renewals; none accepted. 10/12 workflows
green; historical QA still red.

Do not tune renewal intervals again without evidence. B1.2 observes
unchanged B1.1 build calls, binds each to its actual tick, checks
identical full stream with/without observer, stores starting joint
state and proposals, then probes the same nominal problem without
reference-cost restriction, and a fixed 140-tick nominal horizon
without that restriction. The latter is an explicitly offline
counterfactual; the actual future calendar and episode endpoint
are not provided to the probes. Also probe continuation from each
accepted nominal terminal state and report first constant-speed
coast conflict. Coast conflict is not proof of impossibility.
A witness is conditional on the nominal manual/environment model;
no witness remains inconclusive in this finite schedule library.
Removing a cost restriction here is diagnosis only, not weakening
acceptance or changing production behavior. Probe first/last,
first failed after accepted, up to three accepted attempts.
Two unit tests and native diagnostic in both evidence jobs;
artifact bound to same SHA manifest. Existing strict check unchanged.
Local container returned ClientError. New tests/diagnostic NOT_RUN.
No promotion or additional controller revision until evidence.
