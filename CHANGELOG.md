# nf-core/oncoseq: Changelog

## 1.0.2-leuk.1-dev

- Retain the inherited agent/Claude specifications and name fork-specific presets, reference provenance and documentation explicitly as CHLA_CPM (PR #1).

- Document additions relative to parent v1.0.2 and retain a lean runtime release tree; archive tests/fixtures, remove stale automation and development artifacts, and remove unreachable/redundant code.
- Add sampled-tag-validated streaming uBAM input, extended cellular-DNA QC and genome-wide CpG bedMethyl publication.
- Add blood-focused Classy execution and native classification, pharmacogenomics, provenance and references in review reports.
- Pin the clinical Dorado 2.2.0 runtime.

- Add an optional offline molecular review report with exact allele annotation, COSMIC evidence, conservative breakpoint consensus and readable event plots.
- Add immutable reference preflight and complete native caller evidence exports.
- Retain both aligned BAMs and consolidated all-read uBAMs while suppressing shard, FASTQ and diagnostic BAM publication by default.

- Add deterministic POD5 file-group sharding, default 32 in clinical mode, and per-sample/project unaligned BAM consolidation before existing downstream processing.
- Add an independent CHLA_CPM AWS Batch Terraform stack and launch profile.
- Align example capacity with the CHLA_CPM stack and make GHCR authentication optional for public images.
- Extend exclusive BAM routing, add clinical step budgets and bounded resource retries, and set ClairS-TO/DeepSomatic indel minimum AF to 0.05.
- Reuse CHLA_CPM FASTA, panel and Dorado model paths through separate cache parameters.
- Pin clinical candidate container digests and runtime versions, require versioned cached models, and correct S3 path handling.
- Document FrankONTstein settings and reporting differences and Dorado SUP v5.2.0 compatibility.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/)
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## v1.0.0dev - [date]

Initial release of nf-core/oncoseq, created with the [nf-core](https://nf-co.re/) template.
