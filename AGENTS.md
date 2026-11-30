# Repository Guidelines

## Public repository: PHI and credentials

Under no circumstances may PHI, real clinical sample/patient identifiers, or
access keys/credentials be committed or pushed to this public repository.
This applies to code, fixtures, reports, logs, filenames, commit messages,
PR text, and the public Beads/Dolt tracker. Do not copy real run outputs or
samplesheets into tracked files. Use explicitly synthetic fixtures and sample
names only; clinical outputs must remain in private runtime storage.

Reference-data paths, reference names, releases, public reference assets,
container digests, and non-secret infrastructure identifiers are allowed.
References to environment variables or GitHub Actions secrets are allowed;
the actual values are never allowed. Keep credentials in the standard AWS
credential chain, environment or Secrets Manager, never in repository files.

Before every commit/push, review staged content and run the public-content and
Gitleaks checks configured in `.pre-commit-config.yaml`. Before a routine
current-branch push, run `python3 scripts/check_outgoing_secrets.py`: it scans
every outgoing commit, including intermediate changes later removed. Use
`--full-history` for audits, tag/multi-branch pushes, or changed trust baselines;
a missing upstream automatically triggers a full-history scan. Do not rescan
already-audited history on every routine push. Never bypass the checks or
add broad exclusions to hide a finding. Inspect generated/binary assets and
commit/issue text manually as well: automated scans cannot identify every form
of PHI. If exposure is found, stop pushing, remove it from pending changes,
and report the need for credential rotation/history cleanup without repeating
the sensitive value.

## Inherited agent specifications

Keep `.agents/`, `.claude/` and the standalone `CLAUDE.md` in the release tree.
Use `CHLA_CPM` for fork-specific site labels and preset filenames. Preserve
existing external resource addresses and upstream nf-core site-config interfaces.
Explicit user instructions take precedence over inherited template conventions.

## Project Structure & Module Organization

`main.nf` is the pipeline entrypoint. Top-level workflows live in
`workflows/`, reusable orchestration is in `subworkflows/`, and tool wrappers
are split between `modules/local/` and `modules/nf-core/`. Configuration is
under `conf/`, including resource presets and execution profiles such as
`conf/profiles/clinical.config`. Static inputs and templates live in `assets/`,
helper scripts in `bin/`. Development sample data is kept outside the release tree.

Development tests and fixtures are excluded from the tracked release tree. The
suite is recoverable from commit `903c34c`; local copies in ignored paths may be
used for validation. Do not reintroduce generated test artifacts into releases.

## Build, Test, and Development Commands

Check retained container pins and submodule revisions with
`python3 scripts/check_release.py`. Compile the main entrypoint without launching
analysis using:

```bash
NXF_OFFLINE=true nextflow run . -profile docker --version \
    --qc_targets_bed assets/v2.0.1-pre-merge-panel-20kb-pad.bed \
    --input assets/NOFILE --basecall_model sup --outdir /tmp/oncoseq-startup
```

Use Nextflow 26.04.6 and preinstall `nf-schema@2.7.2` for offline startup.
Exercise changed behavior with synthetic inputs in an isolated or ignored local
suite, and record commands, outcomes and limitations in the PR.

## Coding Style & Naming Conventions

Use 4-space indentation in `.nf` and `.config` files. Keep comments short and
focused on workflow intent. Follow existing channel naming patterns such as
`ch_input`, `ch_ref`, and `ch_<source>_for_<target>`. Name tests after the file
they cover, for example `tests/subworkflows/local/variant_calling/phasing.nf.test`.

When adding parameters, update `conf/params.config`,
`nextflow_schema.json`, and relevant docs in `README.md` or `docs/`.

## Testing Guidelines

Use the archived nf-test/Python suites or private acceptance inputs to validate
behavior. Run affected synthetic checks and a Nextflow entrypoint that exercises
the changed path. A startup/version check does not establish biological validity.
Keep tests, fixtures and real run outputs outside the tracked release tree.

## Commit & Pull Request Guidelines

Recent history favors short, imperative commit messages such as `Updated
whatshap`, `Corrected snp calling...`, or issue-linked prefixes like
`NO-54 added option to index single bam file input`. Keep commits scoped to one
change.

Open PRs against `main`. Include a concise summary, linked issue, test evidence,
and any config or schema updates. If output structure or reports change, note
the user-facing impact clearly.

<!-- BEGIN BEADS INTEGRATION v:1 profile:minimal hash:ca08a54f -->

## Beads Issue Tracker

This project uses **bd (beads)** for issue tracking. Run `bd prime` to see full workflow context and commands.

### Quick Reference

```bash
bd ready              # Find available work
bd show <id>          # View issue details
bd update <id> --claim  # Claim work
bd close <id>         # Complete work
```

### Rules

- Use `bd` for ALL task tracking — do NOT use TodoWrite, TaskCreate, or markdown TODO lists
- Run `bd prime` for detailed command reference and session close protocol
- Use `bd remember` for persistent knowledge — do NOT use MEMORY.md files

## Session Completion

**When ending a work session**, you MUST complete ALL steps below. Work is NOT complete until `git push` succeeds.

**MANDATORY WORKFLOW:**

1. **File issues for remaining work** - Create issues for anything that needs follow-up
2. **Run quality gates** (if code changed) - Tests, linters, builds
3. **Update issue status** - Close finished work, update in-progress items
4. **PUSH TO REMOTE** - This is MANDATORY:
   ```bash
   git pull --rebase
   bd dolt push
   git push
   git status  # MUST show "up to date with origin"
   ```
5. **Clean up** - Clear stashes, prune remote branches
6. **Verify** - All changes committed AND pushed
7. **Hand off** - Provide context for next session

**CRITICAL RULES:**

- Work is NOT complete until `git push` succeeds
- NEVER stop before pushing - that leaves work stranded locally
- NEVER say "ready to push when you are" - YOU must push
- If push fails, resolve and retry until it succeeds
<!-- END BEADS INTEGRATION -->
