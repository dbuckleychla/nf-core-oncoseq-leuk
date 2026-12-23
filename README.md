<h1>
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/nf-core-oncoseq_logo_dark.png">
    <img alt="nf-core/oncoseq" src="docs/images/nf-core-oncoseq_logo_light.png">
  </picture>
</h1>

# Oncoseq for CHLA_CPM

This fork adapts [CHUSJ Oncoseq v1.0.2](https://github.com/chusj-pigu/nf-core-oncoseq/tree/a663a10012e467ded972f1b98ded372d5f5ef2fa) for Children's Hospital Los Angeles, Center for Personalized Medicine (CHLA_CPM). It analyses human Oxford Nanopore sequencing data and adds AWS Batch execution, extended sequencing QC, blood-focused methylation classification and an offline leukaemia review report.

The parent supplies Dorado/minimap2 processing, small-variant and structural-variant callers, copy-number analysis, phasing, PharmCAT and Quarto reporting. This fork retains its adaptive/WGS, realtime, time-series and cfDNA paths. The additions and changed behaviour are summarised here; the [detailed parent comparison](docs/upstream-differences.md) records source provenance and the code audit.

## CHLA_CPM additions

| Addition                         | What it does                                                                                                                                                                                                                       |
| -------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Independent AWS Batch deployment | Separates CPU, basecalling GPU, general GPU and high/low BAM queues. Whole-worker BAM reservations reduce competing disk staging. The `clinical` profile pins runtime/container versions and applies bounded resource retries.     |
| POD5 basecalling shards          | Groups existing POD5 files deterministically, calls each group with Dorado, then consolidates uBAMs per sample/project. The default is 32 groups in `clinical`, or 1 otherwise; individual POD5 files are not split.               |
| Tagged uBAM input                | Accepts sample-separated unaligned BAMs, checks sampled tags and streams quality filtering and alignment without writing an intermediate alignment FASTQ.                                                                          |
| Extended cellular-DNA QC         | Adds primary-read alignment, whole-reference and exact-target coverage, enrichment and read distributions. Breadth includes 150x and 200x. Independent methylation QC supplies metrics and a final genome-wide CpG bedMethyl file. |
| Blood Classy                     | Adds MARLIN, Lamprey, OPTiC and ALMA3.1 through a private runtime. Native scores, cutoffs and accepted-call decisions are preserved. Legacy Classy still runs and its outputs remain available.                                    |
| Offline molecular review         | Adds VEP 115, ClinVar, gnomAD and COSMIC evidence, blood/lymphoid prioritisation, exact-allele caller agreement and conservative structural-junction matching. Complete evidence exports accompany portable HTML.                  |
| Integrated report tabs           | Presents blood classification, separate PharmCAT/NASVAR pharmacogenomics, QC, provenance and publication references. Missing or ambiguous findings remain explicit.                                                                |
| Sample-first results             | Publishes directly to `<outdir>/<sample>/`, with separate run metadata and run-specific work storage. Review bundles preserve analysis/time-window identity.                                                                       |
| Output retention controls        | Publishes consolidated all-read uBAMs and aligned BAMs while making FASTQ and intermediate BAM publication opt-in. Review inputs are ordered consistently for task resume.                                                         |

### Defaults to know before launching

| Setting                                                 | Default behaviour                                                                   | Override or requirement                                                                                                                  |
| ------------------------------------------------------- | ----------------------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------- |
| `--qc_extended`                                         | `true` for cellular DNA; bypassed in cfDNA mode                                     | Set `false` to omit the extra QC branch.                                                                                                 |
| `--qc_targets_bed`                                      | CHLA_CPM exact-target hg38 BED on S3                                                | Supply your own exact-target BED for another panel, assembly or storage location. This is separate from the enrichment/analysis `--bed`. |
| `--qc_methylation`                                      | `true`                                                                              | Set `false` to retain read/coverage QC without the independent pileup.                                                                   |
| `--classy_blood`                                        | `true` when classification runs                                                     | Requires access to the private blood image; set `false` for legacy report selection.                                                     |
| `--classy_blood_enable_alma3`                           | `true`, with `--classy_blood_alma3_modification_mode 5mc`                           | ALMA3.1 is labelled **native approximation**; reference-implementation parity is unestablished. Set `false` to omit it.                  |
| `--report_review`                                       | `false`; `true` with `clinical`                                                     | Requires hg38/GRCh38, VEP 115 and prepared review resources.                                                                             |
| `--review_references`                                   | `clinical` selects `assets/CHLA_CPM_hg38.review.json`                               | Override with your reference manifest. The bundled mapping is a development mapping that permits unpinned assets.                        |
| `--basecall_shards`                                     | `1`; `32` with `clinical`                                                           | Set `1` for a manually supplied partial Dorado resume BAM.                                                                               |
| `--ubam_min_qscore`                                     | `10` for `--input_ubam`                                                             | Set `0` to disable the `qs` filter/requirement; methylation tags remain required.                                                        |
| `--vep_version`                                         | `115`                                                                               | Match the selected assembly and cache.                                                                                                   |
| `--clairsto_indel_min_af`, `--deepsomatic_indel_min_af` | `0.05` each                                                                         | Candidate-generation thresholds, separate from annotation/report filters.                                                                |
| Read publication                                        | `--publish_ubam true`, `--publish_fastq false`, `--publish_intermediate_bams false` | Enable additional publications explicitly when required.                                                                                 |

The `clinical` profile is an execution configuration for validation candidates, not evidence of clinical validation. Its CHLA_CPM defaults require readable reference storage and an accessible private classifier image.

## Dependencies

- [Nextflow](https://www.nextflow.io/) (26.04.6 recommended and required by `clinical`; baseline minimum 26.04.0)
- One of the following container engines:
  - [Docker](https://www.docker.com/)
  - [Singularity](https://sylabs.io/docs/)
  - [Apptainer](https://apptainer.org/)
- [Java](https://www.oracle.com/java/technologies/downloads/) (required by Nextflow — see [Nextflow's Java requirements](https://www.nextflow.io/docs/latest/install.html) for the version matching your Nextflow release)

> [!NOTE]
> Pipeline tools are supplied in per-process containers. The default blood classifier requires access to its private runtime; see [Classy blood setup](docs/classy-blood.md). Use `--classy_blood false` to select legacy classification.

## Installation

Clone this fork with its pinned tool modules:

```bash
git clone --recurse-submodules https://github.com/dbuckleychla/nf-core-oncoseq-leuk.git
cd nf-core-oncoseq-leuk
```

For an existing checkout, run `git submodule update --init --recursive`. See [operator documentation](docs/README.md) for AWS deployment, private classifier images and reference setup. Tests and generated development artifacts are not bundled in this release tree.

Refer to Nextflow documentation for installation instructions: [https://www.nextflow.io/docs/latest/getstarted.html](https://www.nextflow.io/docs/latest/getstarted.html)

## Quick start

### Input selection

Choose one input route for the run. All examples use synthetic identifiers and placeholder paths; substitute your private input locations.

| Samplesheet `input`            | Option               | Behaviour                                                                                |
| ------------------------------ | -------------------- | ---------------------------------------------------------------------------------------- |
| POD5 file or directory         | No skip option       | Basecall, optionally demultiplex, then align. Dorado requires an appropriate NVIDIA GPU. |
| Basecalled FASTQ               | `--skip_basecalling` | Skip Dorado and align the reads. Retain modification tags for methylation analysis.      |
| Sample-separated unaligned BAM | `--input_ubam`       | Validate sampled tags, filter quality and stream into alignment.                         |
| Coordinate-sorted aligned BAM  | `--skip_mapping`     | Skip basecalling and alignment.                                                          |

A POD5 samplesheet:

```csv
sample,input,tumor_type
SYNTHETIC_SAMPLE,/path/to/pod5/,blood
```

For local Docker execution with accessible reference files, a suitable GPU and access to the blood classifier image:

```bash
nextflow run . -profile docker \
    --input samplesheet.csv \
    --outdir results \
    --run_id SYNTHETIC_DEMO \
    --pipeline_metadata_dir /path/to/private/oncoseq_metadata \
    --ref_cache /path/to/reference/cache \
    --vep_cache /path/to/vep-cache \
    --bed /path/to/padded-analysis.bed \
    --padding 10000 \
    --qc_targets_bed /path/to/exact-targets.bed \
    --basecall_model 'dna_r10.4.1_e8.2_400bps_sup@v5.2.0' \
    --m_bases '5mCG_5hmCG@v2'
```

This example assumes 10-kb padding in the analysis BED. Set `--padding` to match your BED, or `0` for an unpadded BED. The exact-target QC BED must contain the actual assay target intervals. Use `--classy_blood false` if selecting legacy classification instead of the private blood runtime.

### Rush-case preliminary analysis

Use `--prelim` for a stable snapshot of completed POD5 files while sequencing continues:

```bash
NXF_VER=26.04.6 nextflow run . -profile aws,clinical \
    -params-file assets/CHLA_CPM_hg38.params.json \
    --input snapshot.samplesheet.csv \
    --run_id SYNTHETIC_DEMO_PRELIM \
    --prelim
```

Preliminary analysis uses HAC `dna_r10.4.1_e8.2_400bps_hac@v5.2.0` with `5mCG_5hmCG@v2`, including when the clinical preset specifies SUP. Stage both exact models in the clinical model cache. It processes all supplied reads, runs blood methylation classification, NASVAR and Sniffles2/Severus/Stellerator fusion/SV calling, and retains SV annotation. It omits small variants, phasing, PharmCAT, QDNAseq/Delly CNV, extended QC and the full review report. Preliminary mode skips legacy `CLASSY_COMBINED` and its report sections. Blood Classy supplies methylation classification; `--classy_blood false` omits classification entirely in preliminary mode.

Compact results publish to `<outdir>/<sample>_PRELIM/`, including a clearly labelled `result/<sample>.prelim.html`, classification scores/plots, NASVAR JSON, SV VCFs/indexes, basic alignment QC and provenance. The HTML uses the full review report layout with classification cards, curated fusion/gene-pair tables, structural caller evidence, NASVAR summaries, QC and provenance. Tabs for omitted analyses are hidden. Fusion selection uses the same GFF breakpoint annotation, curated gene pairs and native support criteria as full review; the clinical review manifest supplies `resources.gff`, and the report stages that reference with the analytical FAI. Reference files and temporary annotation products stay in work storage. BAMs, uBAMs, FASTQ, genome-wide methylation pileups, coverage tracks and generic tool outputs remain unpublished even when other publication flags are enabled. Work storage still holds computational intermediates for resume and needs a separate retention policy.

Supply a stable snapshot of completed POD5 files. This mode runs once and does not watch a live sequencing directory. Use a distinct run ID/work directory for each new snapshot and reuse it with `-resume` only for that snapshot. It supports hg38/GRCh38 POD5 inputs, including demultiplexing, and cannot be combined with cfDNA, realtime, time-series or pre-basecalled input modes.

The completed full SUP analysis publishes to `<outdir>/<sample>/` and supersedes preliminary findings. Preliminary results remain available without automatic deletion. Successive preliminary launches share the `_PRELIM` result directory and preserve execution provenance in the independent run archive. The report inventory identifies the files from its launch. Clinical HAC GPU execution and biological concordance require separate acceptance validation.

### Starting from a tagged uBAM

```csv
sample,input,tumor_type
SYNTHETIC_SAMPLE,/path/to/reads.unaligned.bam,blood
```

Use the same local command with this samplesheet and add `--input_ubam`. Supply the `--basecall_model` that generated the reads; Dorado and its model downloads are skipped. No `--skip_basecalling` flag is needed. Each sample must have one already demultiplexed, trimmed `.bam`; this mode cannot be combined with `--demux` or `--skip_mapping`. The samplesheet `ubam` column remains reserved for a partial Dorado resume BAM, not this input route.

The first 1,000 records, or all records in a smaller BAM, must be unmapped primary reads with sequence, qualities and `MM`/`ML` tags. The default quality filter also requires `qs`; realtime/time-series operation requires `st`. This sampling check does not validate every record. See [the uBAM contract](docs/ubam-input.md).

### CHLA_CPM AWS Batch execution

Use the separate stack in `terraform/aws` and prepare its queues, IAM access, reference/model caches and private classifier image as described in [AWS deployment](docs/aws.md). After provisioning and reviewing the stack outputs:

```bash
python3 scripts/check_release.py
python3 scripts/aws_batch_env.py --terraform-dir terraform/aws > /tmp/oncoseq-aws.env
source /tmp/oncoseq-aws.env
NXF_VER=26.04.6 nextflow run . -profile aws,clinical \
    -params-file assets/CHLA_CPM_hg38.params.json \
    --input samplesheet.csv \
    --run_id SYNTHETIC_DEMO
```

The CHLA_CPM `clinical` profile defaults to these storage roots:

| Storage        | Default URI                                                              |
| -------------- | ------------------------------------------------------------------------ |
| Sample results | `s3://plm-cpm-sandbox-research-usw2/OncoseqLeuk/results/pipeline_output` |
| Nextflow work  | `s3://plm-cpm-sandbox-research-usw2/nxf-work/`                           |
| Run metadata   | `s3://plm-cpm-sandbox-research-usw2/pipeline_metadata/LLR`               |

Work and metadata append `run_id`; results append `<sample>`. Override with `--outdir`, `-work-dir`, and `--pipeline_metadata_dir`. Exported `ONCOSEQ_RESULTS_PREFIX` (with `aws`), `ONCOSEQ_WORK_PREFIX`, and `ONCOSEQ_PIPELINE_METADATA_DIR` also override the site defaults. Older stack exports use legacy storage paths; see [storage migration and queue-only exports](docs/aws.md#existing-stacks-and-storage-migration).

The exported environment supplies queue/role settings and S3 work/results/metadata prefixes; `--run_id` identifies shared analysis outputs and the run metadata directory; work storage remains run-specific. The preset selects the CHLA_CPM hg38 FASTA, 10-kb-padded analysis BED, SUP v5.2.0 models and VEP 115 cache. The clinical profile enables the review report and selects the CHLA_CPM auxiliary cache. Override these paths for another deployment. [Reference setup](docs/CHLA_CPM-references.md) describes the required layout and manifests.

BAM high/low tasks reserve 32/8-vCPU workers; low-tier requests above 48 GB move to the high queue. Multi-shard Dorado uses 8 CPUs, 30 GB and one GPU per shard. Use `-resume` with the same work location to reuse completed tasks; a shared partial Dorado resume BAM cannot be used across several shards. See [resource allocation](docs/resource-allocation.md) and [sharding](docs/pod5-sharding.md).

## Introduction

**nf-core/oncoseq** is a bioinformatics pipeline that calls variants of interest for Oncology research, from raw sequencing data to VCF files and digestible reports.

> [!NOTE]
> This pipeline is currently designed for **human genomes only**, supporting the following reference assemblies:
> | Genome | Aliases |
> |--------|---------|
> | hg38 | GRCh38 |
> | hg19 | GRCh37 |
> | hs1 | CHM13 |

This pipeline is optimized to use with hg38 reference genome. When using hg19 or hs1, some steps will be automatically skipped due to lack of support in the underlying tools.

The inherited diagram shows the parent workflow; the CHLA_CPM additions are described above and incorporated in the overview below.

![Parent nf-core-oncoseq workflow](assets/pipeline_v1.svg)

---

## Pipeline overview

1. **Basecalling**: [Dorado](https://github.com/nanoporetech/dorado) 2.2.0, with deterministic POD5 sharding and consolidated uBAM output
   _(Optional: skip with `--skip_basecalling` if FASTQ input is provided. Demultiplexing is done if kit and barcode are included in the samplesheet.)_
2. **Read QC**: [Seqkit](https://bioinf.shenwei.me/seqkit/)
3. **Alignment**: [minimap2](https://lh3.github.io/minimap2/minimap2.html)
   _(Accepts tagged uBAMs through `--input_ubam`; skip with `--skip_mapping` for coordinate-sorted aligned BAM input.)_
4. **Tumour classification**: blood Classy with MARLIN, Lamprey, OPTiC and ALMA3.1, alongside the retained legacy Classy execution
5. **Alignment and methylation QC**: Cramino plus extended cellular-DNA metrics, exact-target coverage and independent genome-wide modkit CpG output
6. **CNV/cnLOH calling**: [QDNAseq](https://www.bioconductor.org/packages/QDNAseq), [Nasvar](https://github.com/jwanglab/nasvar), [Delly](https://github.com/dellytools/delly), [IchorCNA](https://github.com/broadinstitute/ichorCNA)
7. **SNP calling**: [ClairS-TO](https://github.com/HKU-BAL/ClairS-TO), [Clair3](https://github.com/HKU-BAL/Clair3) and [Deepsomatic](https://github.com/google/deepsomatic)
8. **Structural variants**: [Sniffles2](https://github.com/fritzsedlazeck/Sniffles), [Severus](https://github.com/KolmogorovLab/Severus) and [Stellerator](https://github.com/chusj-pigu/stellerator)
9. **VCF annotation**: [Ensembl VEP](https://www.ensembl.org/info/docs/tools/vep/index.html)
10. **Phasing**: [WhatsHap](https://whatshap.readthedocs.io/) (excluded in `--cfdna` and `--realtime` modes)
11. **Pharmacogenomics**: [PharmCAT](https://pharmcat.clinpgx.org/using/), with separate PharmCAT and NASVAR summaries in the review report
12. **Reporting**: the native [Quarto](https://quarto.org/) report plus optional offline molecular review with evidence, classification, pharmacogenomics, QC, provenance and references

> [!WARNING]
>
> [QDNAseq](https://www.bioconductor.org/packages/QDNAseq), tumor classification and [IchorCNA](https://github.com/broadinstitute/ichorCNA) do not support the CHM13/hs1 reference genome and are automatically skipped when `--genome hs1` is used. [Nasvar](https://github.com/jwanglab/nasvar) does not support hg19.

---

### BED file

The `--bed` file is used as the analysis BED file for all modes. SNPs are called exclusively within regions in the bed file, and structural variants are filtered with it. It can correspond to the enrichment BED file provided to the sequencer for adaptive sampling, or to a custom BED file for analysis. If not provided, the default is a 657-region panel of interest for oncology research. The default padding is 20 kb, which is appropriate for the default panel.

> [!NOTE]
> If the provided BED file does not include padding around regions of interest, use `--padding 0` to avoid cutting into them. The BED file must be in the same coordinate system as the reference genome used for mapping.

---

#### Time Series Breakdown Analysis

To retrospectively run workflows on different timepoints, [Ontime](https://github.com/mbhall88/ontime) is run after the **Alignment** step. To use, specify `--time_series` and `--time_points` (comma-separated list of hours) to downsample the reads to the specified timepoints. The default timepoints are `1,3,6,12,18,24,48,60,72` hours. The downsampled reads are then used for downstream analysis.

---

### Tumor classification

**Methylation classification** requires 5mC/5hmC-modified basecalling (`--m_bases`) or existing methylation tags in the input fastq/bam.

The default blood workflow runs MARLIN, Lamprey, OPTiC and optional ALMA3.1 and supplies both reports. ALMA3.1 uses the explicit native-approximation label and attribution. Model scores and accepted-call decisions remain native; unavailable results are shown as unavailable. Both Classy executions consume the same selected classification BAM.

In standard non-realtime cellular-DNA analysis, samples with on-target coverage of at least 10x are subsampled to the first sequencing hour for classification; lower-coverage samples retain their full BAM. Cellular time-series classification selects the one-hour subset. Realtime and cfDNA paths use their existing mode-specific BAM selection. The independent QC pileup uses the full mapping BAM, separate from classifier preprocessing. See [blood classification](docs/classy-blood.md) for model and input requirements.

With `--classy_blood false`, each sample's `tumor_type` selects legacy classifier results for the report. Legacy selections include:

| `tumor_type` value | Classifiers shown                                                                                                                                      |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `blood`            | [Alma](https://github.com/f-marchi/ALMA-classifier) [Marlin](https://github.com/hovestadt/MARLIN) and Lamprey                                          |
| `brain`            | [CrossNN Caper](https://gitlab.com/euskirchen-lab/crossNN) [MPACT](https://github.com/kylessmith/MethylVerse), Sturgeon Brainstem and Sturgeon General |
| `solid`            | [CrossNN PanCancer](https://gitlab.com/euskirchen-lab/crossNN) and Tucan                                                                               |
| `other`            | All classifiers                                                                                                                                        |

The legacy pinned image lacks Optic model assets; the separate blood runtime supplies OPTiC. Legacy cfDNA outputs also include [Nanomix](https://github.com/Jonbroad15/nanomix) tissue-of-origin results. With blood report selection enabled, legacy outputs remain under `methylation/classy_legacy/`.

> [!NOTE]
> The legacy execution is retained for samples selected for classification. Its `tumor_type` column controls report selection, not which models execute. The default blood execution selects its own blood-focused model set.

> [!WARNING]
> These classifiers are run within a Rust integration called Classy, and use liftovers when `--genome` does not match the program probes. Results may differ slightly from the original programs.

---

#### cf-DNA specific

This mode is functional but experimental. It is designed for cf-DNA analysis, and requires a `purity` column in the samplesheet. The analyses differ in the following ways:

- **Read length filtering**: filter out reads longer than `--max_length` (default 700 bp) to enrich for tumor cf-DNA fragments.
- **CNV calling**: uses IchorCNA on top of the other CNV callers (QDNAseq, Delly and Nasvar).
- **SNP calling**: only runs for samples with coverage of at least 10x.

---

## Reports and published outputs

The native report remains available. The optional review report annotates exact small alleles with VEP 115, ClinVar, gnomAD and COSMIC, prioritises blood/lymphoid evidence and retains caller-native filters/support. Structural consensus requires compatible oriented junctions; ambiguous matches remain separate. Classification, Pharmacogenomics, QC, Provenance and References tabs integrate the new outputs. PharmCAT/NASVAR summaries preserve their separate sources and label incomplete or ambiguous results.

Use `--report_review --review_references /path/to/review.references.json` to enable review outside `clinical`. The clinical profile enables it by default using `assets/CHLA_CPM_hg38.review.json`; use `--report_review false` to disable it. Review requires hg38/GRCh38 and VEP 115. See [reference preparation and report interpretation](docs/review-report.md) and [pharmacogenomics](docs/pharmacogenomics.md).

### Sample-first layout and migration

`--outdir` is the common results root. Results publish directly to `<outdir>/<sample>/`, where `<sample>` is the samplesheet sample ID; there is no run subdirectory inside a sample. Caller and time-window suffixes remain in filenames, and review bundles use `result/review/<analysis-id>/` to keep each analysis together. Shared analysis outputs, including prepared references and pre-demultiplexing artifacts, publish under `<outdir>/_runs/<run_id>/`.

Every launch requires `--run_id` and a resolved `--pipeline_metadata_dir`. Outside `clinical`, set the metadata root explicitly or export `ONCOSEQ_PIPELINE_METADATA_DIR`. The metadata root is an independent local directory or S3 URI, not derived from `--outdir`. It contains:

| Path beneath `<pipeline_metadata_dir>/<run_id>/` | Contents                                                                                      |
| ------------------------------------------------ | --------------------------------------------------------------------------------------------- |
| `pipeline_info/`                                 | Execution trace, timeline, report, DAG, parameters, software versions and execution metadata. |
| `inputs/<execution>/samplesheet.csv`             | Archive of the submitted samplesheet.                                                         |
| `qc/<execution>/`                                | Aggregate `run_summary.tsv` and `run_preprocessing.tsv`.                                      |

Execution suffixes preserve provenance across resumed launches. Sample `metadata/publication_<execution>.json` files point to the run archive and record the selected classifier. Keep metadata storage private: submitted samplesheets and parameter archives can contain clinical identifiers or sensitive configuration.

Update downstream consumers to use the sample directory. For local review import, pass `<outdir>/<sample>/` to `review_report.py import --results` and `render --results-root`; retain `result/`, `snv/` and the review bundle together for relative download links. Historical outputs are not moved. Repeated runs for the same sample share filenames and retain the existing overwrite/resume behaviour; use a different `--outdir` to preserve separate result sets. Work storage and metadata remain run-specific. See [output layout and migration](docs/output-layout.md) for details.

### Published sample outputs

Sample paths are relative to `<outdir>/<sample>/` and appear only when the corresponding analysis runs. Run summaries use the separate metadata paths above:

| Path                                                | Contents                                                                                                                                                |
| --------------------------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `result/<sample>.html`                              | Native report, including extended QC and selected blood/legacy classification.                                                                          |
| `result/<sample>.review.html`                       | Portable offline molecular review.                                                                                                                      |
| `result/review/<analysis-id>/`                      | Review evidence exports and manifest.                                                                                                                   |
| `methylation/tumor_classifiers/`                    | Native blood Classy JSON, plots, score tables and model metadata.                                                                                       |
| `methylation/classy_legacy/`                        | Retained legacy Classy results.                                                                                                                         |
| `snv/<sample>.small_variants.filtered_union.vcf.gz` | Indexed union for VarSeq: exact targets, existing 1% population eligibility, and PASS with DP ≥10 in at least one caller; per-caller evidence retained. |
| `snv/pharmcat/`                                     | Native PharmCAT report outputs.                                                                                                                         |
| `qc/`                                               | `metrics.json` and tabular read, coverage, target, methylation, classifier-CpG, adequacy and preprocessing summaries.                                   |
| `methylation/<sample>.genomewide.cpg.bedmethyl.gz`  | Full-BAM, combined-strand CpG pileup with separate 5mC/5hmC calls, when methylation QC succeeds.                                                        |
| `sv/`                                               | Structural-variant outputs.                                                                                                                             |
| `cnv/<tool>/`                                       | Copy-number outputs by tool.                                                                                                                            |
| `reads/`, `program_outputs/<tool>/`                 | Optional FASTQ and remaining sample tool outputs.                                                                                                       |
| `bam/`                                              | Aligned BAMs and indexes.                                                                                                                               |
| `bam/unaligned/<sample>.unaligned.bam`              | Consolidated all-read uBAM produced by basecalling when publication is enabled.                                                                         |

The [filtered small-variant union](docs/review-report.md#filtered-small-variant-union-for-varseq) is produced with review reporting. It includes qualifying ClairS-TO, DeepSomatic and Clair3 alleles before gene/consequence/report-table selection, with `CALLERS`, `PASS_CALLERS` and `ELIGIBLE_CALLERS` fields and separate native evidence. Population filtering retains the existing unknown-frequency and explicit whitelist-rescue handling; exact regions come from the review reference manifest. Its `.tbi` index and `.json` audit accompany the VCF.

Coverage breadth is reported at 1x, 5x, 10x, 20x, 30x, 50x, 100x, 150x and 200x. The independent modkit pileup defaults to `--high-depth --max-depth 60000`, limiting accumulated observations at each combined CpG; the cap and selection policy are recorded in QC provenance. The genome-wide bedMethyl contains observed CpGs; unobserved reference CpGs contribute to aggregate denominators rather than synthetic output rows. Disabled or unavailable methylation produces no bedMethyl file. The extra BAM scans and pileup add compute and I/O cost; [QC definitions](docs/extended-qc.md) explain scope and missingness.

Shard BAMs, diagnostic intermediates and FASTQ are not published by default. `--publish_fastq` and `--publish_intermediate_bams` opt into additional outputs; `--publish_ubam false` suppresses the final basecalling uBAM. Work storage still contains task inputs/intermediates for resume and needs its own retention policy. Existing variant, copy-number and phasing outputs remain available.

## Usage

Display parameter help with `nextflow run . --help`, or include all parameter
groups with `nextflow run . --help_full`. Add `--show_hidden` to include hidden
parameters. Help does not require analysis inputs or access to reference files.

First, prepare a samplesheet with your input data that looks as follows:

| sample           | input           | purity           | filter           | tumor_type                                                                                                                                       |
| ---------------- | --------------- | ---------------- | ---------------- | ------------------------------------------------------------------------------------------------------------------------------------------------ |
| SYNTHETIC_SAMPLE | /path/to/input/ | _`--cfdna` only_ | _`--cfdna` only_ | Tumor type category (`blood`, `brain`, `solid`, or `other`). Selects legacy classifier results when `--classy_blood false`. Defaults to `other`. |

Most input can be provided as command line parameters if they are common, but they can also be provided in the samplesheet if they differ between samples:

**Samplesheet column descriptions:**

| Column         | Required | Type      | CLI parameter    | Description                                                                                                               |
| -------------- | -------- | --------- | ---------------- | ------------------------------------------------------------------------------------------------------------------------- |
| `sample`       | ✅       | `string`  |                  | Sample identifier                                                                                                         |
| `project`      |          | `string`  |                  | Project ID for multiplexed samples                                                                                        |
| `input`        | ✅       | `path`    |                  | Path to POD5, FASTQ, tagged unaligned BAM (`--input_ubam`) or coordinate-sorted aligned BAM (`--skip_mapping`).           |
| `kit`          |          | `string`  |                  | Barcoding kit for demultiplexing (e.g. `SQK-NBD114-24`). Required alongside `project` and `barcode` when using `--demux`. |
| `barcode`      |          | `string`  |                  | Barcode ID for demultiplexing (e.g. `barcode01`). Required alongside `project` and `kit` when using `--demux`.            |
| `bed`          |          | `path`    | `--bed`          | BED file for adaptive sampling regions. Samplesheet takes priority over `--bed`.                                          |
| `padding`      |          | `integer` | `--padding`      | Padding around BED regions (bp). Samplesheet takes priority over `--padding`.                                             |
| `low_fidelity` |          | `path`    | `--low_fidelity` | Text file listing low-fidelity genes to exclude from coverage. Samplesheet takes priority over `--low_fidelity`.          |
| `purity`       |          | `float`   |                  | Tumor purity estimate (0–1) for cf-DNA analysis. Required when using `--cfdna`.                                           |
| `filter`       |          | `string`  |                  | Whether to filter reads longer than `--max_length` for cf-DNA (`yes`/`no`).                                               |

Use `--skip_basecalling` for FASTQ, `--input_ubam` for tagged unaligned BAM, or `--skip_mapping` for coordinate-sorted aligned BAM, as described in the input-selection table above.

To analyse an available sequencing snapshot in realtime mode, use `--realtime HOURS` with an integer duration. CNV and structural analysis run at each duration, subject to reference/tool support. Small-variant calling starts at 6 hours. Classification runs when suitable methylation tags and a supported reference are available; it is not restricted to the first six hours. Phasing is disabled in realtime mode. For retrospective snapshots, use `--time_series` instead.

> [!WARNING]
> Please provide pipeline parameters via the CLI or Nextflow `-params-file` option (see [documentation](https://nf-co.re/docs/running/run-pipelines)). Custom config files including those provided by the `-c` Nextflow option can be used to provide any configuration _**except for parameters**_; see [docs](https://nf-co.re/docs/running/configuration/configuration-options).

---

## Pipeline Parameters

### General Parameters

| Parameter                 | Required | Type      | Default                             | Description                                                                                                                                                                                                                                                                                                                              |
| ------------------------- | -------- | --------- | ----------------------------------- | ---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `--input`                 | ✅       | `path`    |                                     | Path to input samplesheet.                                                                                                                                                                                                                                                                                                               |
| `--pipeline_metadata_dir` | ✅       | `path`    |                                     | Independent S3 URI or local metadata root; run_id is appended. Supplied by clinical or ONCOSEQ_PIPELINE_METADATA_DIR, otherwise set explicitly.                                                                                                                                                                                          |
| `--run_id`                | ✅       | `string`  |                                     | Required run identifier for work storage, shared analysis outputs and the independent metadata root; sample result paths do not include it.                                                                                                                                                                                              |
| `--outdir`                | ✅       | `path`    |                                     | Common results root; sample outputs publish directly beneath `<outdir>/<sample>/`. The clinical profile supplies the CHLA_CPM S3 default.                                                                                                                                                                                                |
| `--genome`                |          | `string`  | `hg38`                              | Reference genome ID (`hg38`/`GRCh38`, `hg19`/`GRCh37`, `hs1`/`CHM13`/`t2t`).                                                                                                                                                                                                                                                             |
| `--ref_cache`             |          | `path`    |                                     | Path to a reference FASTA file or directory. Accepts `.fa`, `.fasta`, `.fa.gz`, `.fasta.gz`. If no `.fai` index is found, it will be generated automatically. If no FASTA is found for the resolved genome, it will be downloaded from UCSC FTP. A matching VEP cache in its `vep/` or `vep_cache/` subdirectory is used when available. |
| `--vep_cache`             |          | `path`    |                                     | Optional parameter to specify path to vep cache, required if not detected in `--ref_cache`, otherwise the cache for the selected VEP version and reference assembly is downloaded automatically on the Nextflow launch host, which must have internet access.                                                                            |
| `--basecall_model`        | ✅       | `string`  |                                     | Dorado basecalling model (e.g. `sup`, `hac`, `fast`). Supports version pinning with `@v`.                                                                                                                                                                                                                                                |
| `--m_bases`               |          | `string`  |                                     | Basecalling modification model (e.g. `5mCG_5hmCG`, `5mC`). **Required to enable tumor classification when basecalling inside workflow.**                                                                                                                                                                                                 |
| `--skip_basecalling`      |          | `boolean` | `false`                             | Skip basecalling; input is FASTQ files.                                                                                                                                                                                                                                                                                                  |
| `--skip_mapping`          |          | `boolean` | `false`                             | Skip basecalling and mapping; input is genome aligned BAM files.                                                                                                                                                                                                                                                                         |
| `--demux`                 |          | `boolean` | `false`                             | Enable demultiplexing (requires `kit`, `barcode` and `project` column in samplesheet).                                                                                                                                                                                                                                                   |
| `--bed`                   | ✅\*     | `path`    | v2.0.1-pre-merge-panel-20kb-pad.bed | panel file used for adaptive sampling in BED format with coordinates matching the selected or provided reference genome, including any flanking/padding (provided through `--padding` option). Default is BED file with 657 regions of interest, including regions for known germline and somatic variants in cancer.                    |

---

### Pipeline Modes

| Parameter    | Required | Type      | Default | Description                       |
| ------------ | -------- | --------- | ------- | --------------------------------- |
| `--cfdna`    |          | `boolean` | `false` | cf-DNA sequencing mode.           |
| `--realtime` |          | `integer` |         | Real-time mode duration in hours. |

---

### Adaptive Sampling Parameters

| Parameter        | Required | Type      | Default                       | Description                                                               |
| ---------------- | -------- | --------- | ----------------------------- | ------------------------------------------------------------------------- |
| `--padding`      |          | `integer` | `20000`                       | Padding (bp) around target regions used for adaptive sampling sequencing. |
| `--low_fidelity` |          | `path`    | assets/panel_low_fidelity.txt | Text file listing low-fidelity genes to exclude from coverage.            |

---

### Basecalling and Mapping Options

| Parameter         | Required | Type      | Default | Description                                                                 |
| ----------------- | -------- | --------- | ------- | --------------------------------------------------------------------------- |
| `--device`        |          | `string`  |         | GPU device(s) for Dorado (e.g. `cuda:0,1`). Auto-detected if not specified. |
| `--batch`         |          | `string`  |         | Batch size for basecalling. Auto-tuned if not specified.                    |
| `--mapping_small` |          | `boolean` | `true`  | Use reduced resources for mapping (recommended for adaptive/cfDNA).         |

---

### Variant Calling Options

| Parameter           | Required | Type      | Default                        | Description                                                                                                                                                                                                                          |
| ------------------- | -------- | --------- | ------------------------------ | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------ |
| `--clairsto_model`  |          | `string`  | `ont_r10_dorado_sup_5khz_ssrs` | ClairS-TO model for somatic SNV/indel calling.                                                                                                                                                                                       |
| `--qdnaseq_binsize` |          | `integer` | `500`                          | Bin size (kb) for QDNAseq CNV calling.                                                                                                                                                                                               |
| `--delly_bin_size`  |          | `integer` | `50000`                        | Bin size (bp) for Delly CNV calling.                                                                                                                                                                                                 |
| `--sv_targets`      |          | `path`    | assets/sv-list.csv             | CSV file for additional SV visualization of regions often involved in intragenic deletions: columns `GENE`, `pos` (Figeno output).                                                                                                   |
| `--fusion_targets`  |          | `path`    | assets/fusion-list.txt         | Text file containing fusion partners to call with stellerator (gene symbols). First column is the first partner, second column is the second partner. Default is a list of known fusions involved in solid and hematological tumors. |
| `--sv_exclude`      |          | `path`    | assets/sv_exclude.txt          | Text file listing genes to exclude from SV analysis. The default includes structural variants that come up for the majority of samples and are not clinically known to be relevant.                                                  |
| `--snp_exclude`     |          | `path`    | assets/snp_exclude.txt         | Text file listing genes to exclude from SNP analysis. The default includes variants that are not clinically relevant.                                                                                                                |
| `--pharmcat_genes`  |          | `path`    | unset                          | Text file listing genes to include in Pharmcat analysis. Optional gene restriction; no gene list is supplied by default. The bundled `assets/pharmcat_genes.txt` is available for explicit selection.                                |

---

### VEP Annotation Options

| Parameter                | Required | Type      | Default                                                                                                                                                     | Description                                                          |
| ------------------------ | -------- | --------- | ----------------------------------------------------------------------------------------------------------------------------------------------------------- | -------------------------------------------------------------------- |
| `--vep_version`          |          | `integer` | `115`                                                                                                                                                       | Ensembl VEP version matching your cache.                             |
| `--filtervep_expression` |          | `string`  | ((IMPACT != LOW and IMPACT != MODIFIER) or CLIN_SIG matches pathogenic) and (gnomADe_AF <= 0.01 or not gnomADe_AF) and not CLIN_SIG matches benign and MANE | FilterVEP expression for SNV filtering (impacts, frequencies, etc.). |

---

### cf-DNA Mode Parameters

| Parameter                  | Required | Type      | Default                 | Description                                                                           |
| -------------------------- | -------- | --------- | ----------------------- | ------------------------------------------------------------------------------------- |
| `--max_length`             |          | `integer` | `700`                   | Maximum read length (bp) for cf-DNA filtering (removes longer reads).                 |
| `--ichor_bin_size`         |          | `integer` | `500000`                | Bin size (bp) for IchorCNA CNV calling.                                               |
| `--min_mapq_ichor`         |          | `integer` | `20`                    | Minimum MAPQ threshold for IchorCNA.                                                  |
| `--chr_wig`                |          | `string`  | chr1,chr2,...,chrX,chrY | Comma-separated chromosome list used by `readCounter` to build the IchorCNA wig file. |
| `--custom_ploidy`          |          | `string`  | `c(2,3)`                | Candidate tumour ploidy values passed to IchorCNA (R vector syntax).                  |
| `--custom_maxCN`           |          | `integer` | `5`                     | Maximum copy number for IchorCNA to consider.                                         |
| `--genome_style`           |          | `string`  | `UCSC`                  | Chromosome naming style IchorCNA uses internally (`UCSC` or `Ensembl`).               |
| `--estimate_sc_prevalence` |          | `boolean` | `false`                 | Estimate subclonal prevalence within IchorCNA (slower when enabled).                  |

---

### Time Series Analysis Parameters

| Parameter        | Required | Type      | Default                   | Description                                                                    |
| ---------------- | -------- | --------- | ------------------------- | ------------------------------------------------------------------------------ |
| `--time_series`  |          | `boolean` | `false`                   | Enable time series analysis _only for adaptive mode_ (downsamples via Ontime). |
| `--time_points`  |          | `string`  | `1,3,6,12,18,24,48,60,72` | Comma-separated downsampling timepoints (hours).                               |
| `--include_full` |          | `boolean` | `true`                    | Include full-depth analysis alongside downsampled timepoints.                  |

---

### Resource Parameters

| Parameter      | Required | Type      | Default                       | Description                                                       |
| -------------- | -------- | --------- | ----------------------------- | ----------------------------------------------------------------- |
| `--ubam`       |          | `path`    | `NOFILE`                      | Path to incomplete uBAM for basecalling resume.                   |
| `--max_memory` |          | `string`  | `400 GB`; `224 GB` with `aws` | Maximum memory any single process can consume.                    |
| `--max_cpus`   |          | `integer` | `100`; `32` with `aws`        | Maximum CPU cores any single process can use.                     |
| `--max_time`   |          | `string`  | `24h`                         | Maximum execution time for any single process.                    |
| `--huge`       |          | `boolean` | `false`                       | Scale resource allocations for very large datasets.               |
| `--wgs`        |          | `boolean` | `false`                       | Scale basecalling resources when running on a non-adaptive lrWGS. |

---

## Reproducibility and validation status

The `clinical` profile requires Nextflow 26.04.6, pre-staged reference/model caches and Linux amd64 container pins from `images.lock.json`. AWS execution pins `nf-amazon@3.9.2`; the pipeline pins `nf-schema@2.7.2`. Clinical basecalling requires full versioned model names. The CHLA_CPM preset selects SUP v5.2.0 and VEP 115; the Dorado image is pinned to 2.2.0. Reference presence/version checks and the development review mapping do not establish complete reference content identity.

Synthetic regression checks and runtime startup checks pass, but full biological concordance, production modified-BAM classification, GPU/model compatibility and deployed Batch execution remain acceptance work. The containerised review acceptance has an unresolved output-generation gap; local review tests pass. ALMA3.1 numerical parity is unestablished. See the [validation boundary](docs/upstream-differences.md#validation-boundary) and [Dorado/model compatibility](docs/dorado-sup520.md).

The release tree retains runtime code/assets, deployment support, operator guides, provenance, licences and inherited agent/Claude specifications. Repository-owned tests, fixtures, `test*` profiles and generated previews are excluded; development assets remain recoverable from commit `903c34c`. `python3 scripts/check_release.py` checks container assignments and submodule revisions. Keep clinical inputs, outputs and credentials in private runtime storage.

## Credits

nf-core/oncoseq was originally written by CHUSJ-MPGI. This fork adds the CHLA_CPM execution, QC and reporting adaptations described above. Selected review and infrastructure components derive from FrankONTstein, with source revisions and licences retained.

## Contributions and Support

If you would like to contribute to this pipeline, please see the [contributing guidelines](.github/CONTRIBUTING.md).

For further information or help, don't hesitate to get in touch on the [Slack `#oncoseq` channel](https://nfcore.slack.com/channels/oncoseq) (you can join with [this invite](https://nf-co.re/join/slack)).

## Citations

An extensive list of references for the tools used by the pipeline can be found in the [`CITATIONS.md`](CITATIONS.md) file.
If you use this pipeline for your analysis, please cite our paper: https://link.springer.com/article/10.1186/s13073-026-01815-7, as well as the nf-core paper.

You can cite the `nf-core` publication as follows:

> **The nf-core framework for community-curated bioinformatics pipelines.**
>
> Philip Ewels, Alexander Peltzer, Sven Fillinger, Harshil Patel, Johannes Alneberg, Andreas Wilm, Maxime Ulysse Garcia, Paolo Di Tommaso & Sven Nahnsen.
>
> _Nat Biotechnol._ 2020 Feb 13. doi: [10.1038/s41587-020-0439-x](https://dx.doi.org/10.1038/s41587-020-0439-x).
