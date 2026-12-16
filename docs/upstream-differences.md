# Changes from the parent Oncoseq release

This fork starts from [chusj-pigu/nf-core-oncoseq v1.0.2](https://github.com/chusj-pigu/nf-core-oncoseq/tree/a663a10012e467ded972f1b98ded372d5f5ef2fa), commit `a663a10012e467ded972f1b98ded372d5f5ef2fa`. The fork's `main` branch points to that release at PR preparation. The comparison is against that release, not subsequent upstream development.

## What comes from the parent

The parent already provides Dorado basecalling and demultiplexing, minimap2 mapping, adaptive/WGS, realtime, time-series and cfDNA paths; ClairS-TO, DeepSomatic and Clair3 small-variant calling; Sniffles, Severus and Stellerator structural analysis; QDNAseq, Delly, IchorCNA and NASVAR copy-number analysis; VEP annotation, WhatsHap phasing, PharmCAT, methylation classification and Quarto reports. These are retained capabilities, not new callers introduced by this fork. Existing upstream submodule revisions remain pinned.

## Additions and their purpose

| Addition                                 | What it does                                                                                                                                                                                                                             | Entry point or output                                                                                                                           |
| ---------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ----------------------------------------------------------------------------------------------------------------------------------------------- |
| Independent AWS Batch deployment         | Provisions separate CPU, basecalling GPU, general GPU and high/low BAM queues. Whole-worker reservations for BAM jobs limit competing disk staging; thread controls separate tool concurrency from placement reservations.               | `terraform/aws/`, `-profile aws,clinical`; [deployment](aws.md), [resources](resource-allocation.md)                                            |
| Reproducible clinical execution settings | Pins Nextflow 26.04.6, plugins and Linux amd64 container digests; applies memory ceilings and bounded resource/interruption retries. Requires pre-staged reference/model caches.                                                         | `images.lock.json`, clinical configuration, `scripts/check_release.py`                                                                          |
| Parallel POD5 basecalling                | Divides existing POD5 files into deterministic groups, runs Dorado per group and consolidates uBAMs per sample/project before downstream processing. It does not split individual POD5 files.                                            | `--basecall_shards` defaults to 1, or 32 with `clinical`; [sharding](pod5-sharding.md)                                                          |
| Tagged uBAM input                        | Samples required tags, filters read quality and streams reset BAM through FASTQ conversion, mapping and sorting without writing an intermediate alignment FASTQ. Retains the existing FASTQ and mapped-BAM paths.                        | `--input_ubam`, `--ubam_min_qscore`; [input contract](ubam-input.md)                                                                            |
| Extended cellular-DNA QC                 | Adds primary-read alignment, whole-reference and exact-target coverage, read distributions, enrichment summaries and independent methylation metrics. Coverage breadth includes 150× and 200×. Unavailable measurements remain explicit. | Enabled by `--qc_extended`; `qc_extended/` metrics and report panels; [QC definitions](extended-qc.md)                                          |
| Genome-wide CpG output                   | Publishes the independent full-BAM modkit pileup as BGZF bedMethyl, with separate 5mC/5hmC calls and combined strands. This is distinct from classifier-specific preprocessing.                                                          | `methylation/<sample>.genomewide.cpg.bedmethyl.gz` when methylation QC succeeds                                                                 |
| Blood-focused Classy execution           | Adds MARLIN, Lamprey, OPTiC and ALMA3.1 through the private blood runtime. Preserves native scores, cutoffs and accepted-call decisions. Legacy Classy still runs.                                                                       | `--classy_blood` defaults to true; new `methylation/tumor_classifiers/`, legacy `methylation/classy_legacy/`; [classification](classy-blood.md) |
| Offline molecular review                 | Annotates exact small alleles with VEP 115, ClinVar, gnomAD and COSMIC evidence; groups exact caller agreement and conservatively matches oriented structural junctions. Preserves native filters/support and exports complete evidence. | `--report_review`, `--review_references`; `result/<sample>.review.html` and review exports; [setup](review-report.md)                           |
| Leukemia review presentation             | Prioritizes COSMIC blood/lymphoid evidence, separates expanded findings, integrates native classifier plots and adds provenance and publication references. Ambiguous structural matches remain separate.                                | Bundled leukemia panel and portable review HTML                                                                                                 |
| Pharmacogenomics reporting               | Brings existing PharmCAT and NASVAR outputs into a dedicated review tab, preserving distinct sources, missing-input status and genotype ambiguity. It does not add a new pharmacogenomic caller.                                         | [Pharmacogenomics tab](pharmacogenomics.md)                                                                                                     |
| Publication controls                     | Retains consolidated all-read uBAMs and aligned BAMs while making FASTQ and intermediate BAM publication opt-in. Adds stable artifact ordering for review task resume.                                                                   | `--publish_ubam true`, `--publish_fastq false`, `--publish_intermediate_bams false`                                                             |
| Public-content checks                    | Checks tracked content and outgoing commit history for recognizable clinical identifiers and credentials before publication.                                                                                                             | Pre-commit hooks and `scripts/check_outgoing_secrets.py`                                                                                        |

## Changed defaults and operating requirements

- Clinical basecalling uses the pinned Dorado 2.2.0 image. The supplied CHLA_CPM model selection uses SUP v5.2.0; GPU/model pairing and representative biological concordance remain acceptance work.
- ClairS-TO and DeepSomatic receive explicit 0.05 indel candidate-generation thresholds. These are separate from annotation and report selection rules.
- VEP defaults to release 115. The optional molecular review requires hg38/GRCh38 and VEP 115. Clinical mode enables review and selects the CHLA_CPM development reference mapping; ordinary execution leaves review disabled.
- Extended QC is on by default for cellular DNA. Its default exact-target BED is a CHLA_CPM hg38 S3 resource. Override `--qc_targets_bed` for local execution, another target panel or another assembly.
- Blood Classy and its ALMA3.1 option default to enabled. ALMA3.1 is labeled **native approximation**, with numerical parity unestablished. Use `--classy_blood false` to select legacy classification or `--classy_blood_enable_alma3 false` to omit ALMA3.1. The private runtime must be available to the executor.
- Legacy Classy's missing OPTiC assets are not made available by the separate blood execution. Its disabled output declaration has been removed; the generic parser retains support for operator-supplied compatible images.
- Runtime reference checks establish required paths and selected versions. The bundled development review mapping allows unpinned assets; it is not a fully checksum-locked clinical reference release.

## Fork-specific alterations after the initial release cleanup

- **2026-12-06 — default methylation depth cap:** the independent genome-wide
  QC pileup now uses `--high-depth --max-depth 60000`. The pinned modkit 0.6.1
  optimized processor can saturate coverage and component counters at 65,535,
  yielding inconsistent combined-strand bedMethyl counts at extreme depth.
  The new default limits accumulated observations per combined CpG in processing
  order; it is not uniform random sampling. Counts/fractions above the cap can
  change. Alignment and coverage QC continue to measure the full mapping BAM.
- The producer writes a policy sidecar, which is passed to methylation aggregation
  and embedded in the final QC provenance. High-depth warnings now describe the
  enabled cap. Strict bedMethyl consistency validation is retained.
- Synthetic execution of the official modkit 0.6.1 Linux binary reproduced the
  uncapped failure at 70,000 observations and produced consistent 60,000-capped
  output. Rows at 10,000 and 59,999 observations matched the uncapped output
  exactly in the tested fixtures. See [QC definitions](extended-qc.md) for scope.

## Release-tree cleanup and code audit

Repository-owned tests, snapshots, synthetic fixtures, test profiles and nf-test configuration are excluded from the tracked release tree. They remain recoverable from commit `903c34c` and local ignored copies. Tests within pinned external submodules remain upstream-owned. Test-dependent and upstream-only automation, generated report previews, benchmark artifacts, development plans, editor scaffolding and obsolete audit narratives have been removed. Operator documentation, licences, source provenance, module metadata, container build recipes, deployment configuration, inherited agent/Claude specifications and content checks remain.

The code audit followed imports recursively from `main.nf`, checked call sites and script references, and used Python static analysis. It removed:

- Disconnected `WGS_REPORT` and `SPLIT_BAMS_TIME_FASTQ` subworkflows. The active unified workflow retains WGS and time-series behavior.
- The unused vendored minimap2 wrapper; the active uBAM-aware wrapper retains its source revision and checksum.
- Ten unused local imports, three unused BED helpers, and three unused MultiQC methods/citation helpers with their templates.
- Dead local variables and deprecated implicit closure parameters in repository-owned QC/report orchestration.
- The old pairwise structural compatibility helper, superseded by indexed junction matching; constant-true conditionals in small-variant review.
- A duplicate QDNAseq submodule declaration, an unused placeholder, unused generated container override/Conda lock files, unused report/plot assets and the retired Gitpod profile.

Conditional paths and public interfaces inside pinned upstream submodules are retained. An unused local import does not establish that the underlying upstream process is obsolete.

## Validation boundary

The release tree no longer bundles the `test*` profiles or fixtures. Lightweight checks cover container/submodule consistency and startup through `--version` using a bundled local BED. PR evidence records the archived synthetic regression suites exercised during cleanup. These checks do not establish full biological pipeline execution, GPU inference, AWS deployment or clinical validity. Representative end-to-end runs, reference identity and model concordance remain required before clinical acceptance.
