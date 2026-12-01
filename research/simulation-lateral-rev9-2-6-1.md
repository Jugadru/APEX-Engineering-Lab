# REV9.2.6.1 — correct independent test fixture

Parent e54e5c56c1c8c19d5e0ee4b6de460e7138aa6bfe, QA run 46547265820.
Nine workflows passed. Python 3.13 job 142301194334 ran 787 tests in
234.902 s, one error in test_complete_recorded_episode. Python 3.10
job 142301193894 cancelled. Exact exception: ValueError: automatic focal
car required, simulation_competition.normalize line 16. The independent
fixture defaults to focal 1, but this test sets cars 1 and 2 manual.
Set metadata focal_car_id to 3, already automatic. No change to scenario
motions, collision expectations, assertions, production code, frozen
Monte Carlo inputs, strict behavior or release criteria.

Both original QA logs printed MANUAL_CONTACT_FULL_REPLAY: 8/8 diagnostic
episodes completed 120 ticks (960 total), dry index 3 recorded 35 fixed
manual pair-ticks (1,3), ticks 85–119, matching independent manual oracle.
All other contacts and audited errors zero. Strict release still 7/8;
kinematic diagnostic continuation does not model impact response and is
not a collision-free release pass. Full new CI required. No merge.
