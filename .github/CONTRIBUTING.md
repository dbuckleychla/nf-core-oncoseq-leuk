# Contributing

This fork targets `main`. Describe the changed behavior and its relationship to parent Oncoseq v1.0.2, link the Beads issue, and record validation evidence and limitations in the PR. Keep module source revisions, container pins and parameter documentation consistent.

The release tree excludes tests, fixtures and generated reports. Recover the development suite from commit `903c34c` into an isolated checkout or ignored local paths when needed. Validate changed behavior with synthetic inputs and record the exact commands and outcomes. Never place clinical inputs or outputs in the repository.

Run `python3 scripts/check_release.py`, the configured public-content and Gitleaks pre-commit hooks, and `python3 scripts/check_outgoing_secrets.py` before publishing. Follow `AGENTS.md` for repository and issue-tracking policy.

Before marking a PR ready, fetch `origin` and check the proposed merge with
`git merge-tree --write-tree origin/main HEAD`. If `main` advances with conflicting
changes, merge `origin/main` into the PR branch and resolve each conflict by
preserving current runtime interfaces, upstream provenance and the lean release
layout. Review configuration/schema and image lock/generated configuration
changes together. Do not choose one side wholesale. Rerun affected synthetic
checks, runtime startup, release integrity and content scans before pushing the
resolution. Record any unresolved behavior decision in the PR.
