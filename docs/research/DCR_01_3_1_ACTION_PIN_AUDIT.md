# DCR.01.3.1 — Action pin investigation

Frozen candidate base b4e2aa8ef50ee37fb7d7e97f9722e1dfbe6f0aa4; 16 mutable reference occurrences confirmed in 10 files. On 2026-12-07 each upstream major tag was resolved through the official GitHub commits API; GitHub reported commit verification=true. Action manifests at resolved SHAs were retrieved. This verifies the tag resolution at observation time, not a complete review or proof of safety. No workflow edited, no runtime upgrade, no activation, no merge. Candidate replacements below preserve the observed major-tag target, not necessarily earlier historical executions.

| File and blob | Line | Mutable ref | Candidate SHA |
|---|---:|---|---|
| .github/workflows/code-intelligence.yml (b183e6926b91d58c1c1aa70f006bf7220e947d4c) | 29 | actions/upload-artifact@v4 | ea165f8d65b6e75b540449e92b4886f43607fa02 |
| .github/workflows/experiments.yml (2db3a073ae846354f6ff56402bdbb0a0fe9f78a3) | 110 | actions/upload-artifact@v4 | ea165f8d65b6e75b540449e92b4886f43607fa02 |
| .github/workflows/native-engine-comparison.yml (b8a282b7d440ee1b85b31c22e554289aaa2419f9) | 54 | actions/upload-artifact@v4 | ea165f8d65b6e75b540449e92b4886f43607fa02 |
| .github/workflows/physics.yml (f7886e020e52ccae506fa7fcf967a5c3468861dc) | 20 | actions/upload-artifact@v4 | ea165f8d65b6e75b540449e92b4886f43607fa02 |
| .github/workflows/qa.yml (d58fc4ad22b329265f8b3033116f8c325d6057d9) | 25 | actions/setup-python@v5 | a26af69be951a213d495a4c3e4e4022e16d87065 |
| .github/workflows/qa.yml (d58fc4ad22b329265f8b3033116f8c325d6057d9) | 78 | actions/upload-artifact@v4 | ea165f8d65b6e75b540449e92b4886f43607fa02 |
| .github/workflows/racecraft-historical-pace.yml (728bd6d30b709177bef99d95dfab10e5341631fb) | 24 | actions/setup-python@v5 | a26af69be951a213d495a4c3e4e4022e16d87065 |
| .github/workflows/racecraft-historical-pace.yml (728bd6d30b709177bef99d95dfab10e5341631fb) | 54 | actions/upload-artifact@v4 | ea165f8d65b6e75b540449e92b4886f43607fa02 |
| .github/workflows/racecraft-outline-evidence.yml (bc4ee72f985905934cfe38f03c1cf547df15794e) | 24 | actions/setup-python@v5 | a26af69be951a213d495a4c3e4e4022e16d87065 |
| .github/workflows/racecraft-outline-evidence.yml (bc4ee72f985905934cfe38f03c1cf547df15794e) | 34 | actions/upload-artifact@v4 | ea165f8d65b6e75b540449e92b4886f43607fa02 |
| .github/workflows/racecraft-platform.yml (26670cf8231ada9d8d974d98dddfe0d9fed41ed4) | 27 | actions/setup-python@v5 | a26af69be951a213d495a4c3e4e4022e16d87065 |
| .github/workflows/racecraft-platform.yml (26670cf8231ada9d8d974d98dddfe0d9fed41ed4) | 32 | actions/upload-artifact@v4 | ea165f8d65b6e75b540449e92b4886f43607fa02 |
| .github/workflows/racecraft-platform.yml (26670cf8231ada9d8d974d98dddfe0d9fed41ed4) | 46 | actions/setup-python@v5 | a26af69be951a213d495a4c3e4e4022e16d87065 |
| .github/workflows/racecraft-platform.yml (26670cf8231ada9d8d974d98dddfe0d9fed41ed4) | 49 | actions/download-artifact@v4 | d3f86a106a0bac45b974a628896c90dbdf5c8093 |
| .github/workflows/racecraft-track-evidence.yml (c2929623628a19fd2718a1a732c6c39647bc0a2a) | 30 | actions/upload-artifact@v4 | ea165f8d65b6e75b540449e92b4886f43607fa02 |
| .github/workflows/racecraft.yml (b7ba98aeb5ec67f0861778991fb277ca6f575f00) | 20 | actions/upload-artifact@v4 | ea165f8d65b6e75b540449e92b4886f43607fa02 |

Provenance: https://api.github.com/repos/actions/setup-python/commits/v5 ; https://api.github.com/repos/actions/upload-artifact/commits/v4 ; https://api.github.com/repos/actions/download-artifact/commits/v4 ; https://api.github.com/repos/actions/checkout/commits/v4 ; https://api.github.com/repos/github/codeql-action/commits/v4 . Only applicable entries above. Review release notes, runner compatibility (Node20 or Node24 as applicable), permissions, artifact protocol, CodeQL availability, and exact SHA CI before applying pins. Do not invoke self-hosted runners or unrelated/full QA; no changes to #213. Rollback: discard proposal branch. Status: investigated; integration and exact candidate workflow regressions NOT_RUN.
