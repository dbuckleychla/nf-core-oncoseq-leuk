# Output layout

`--outdir` is the common results root. Sample outputs publish beneath
`<outdir>/<sample>/`. Task ID suffixes, including caller names and time
windows, remain in filenames; the samplesheet sample ID determines the directory.

Use `bam/` for aligned BAMs and indexes, `bam/unaligned/` for optional unaligned
BAMs, `snv/` for small variants and PharmCAT, `sv/` for structural variants,
`cnv/<tool>/` for copy-number outputs, and `methylation/` for CpG pileups and
classifier subdirectories. Sample metrics use `qc/`, HTML reports use `result/`,
and review evidence and figures use `result/review/<analysis-id>/`. The analysis ID retains time-window suffixes so fixed bundle filenames cannot collide. Optional FASTQ files use
`reads/`; remaining tool outputs use `program_outputs/<tool>/`.

## Independent run metadata

`--run_id` is required. `--pipeline_metadata_dir` must resolve to a configured root; the CHLA_CPM `clinical` profile supplies its default. The metadata root is
an independent local directory or S3 URI; it is not derived from `--outdir`.
For example, `/home/user/oncoseq_metadata` or `s3://YOUR_PRIVATE_BUCKET/oncoseq_metadata`
produces `<pipeline_metadata_dir>/<run_id>/` containing:

- `pipeline_info/`: execution trace, timeline, report, DAG, parameter archive,
  software versions, execution metadata, and completion reports when email is enabled.
- `inputs/<execution>/samplesheet.csv`: an exact archive of the submitted samplesheet.
- `qc/<execution>/`: aggregate `run_summary.tsv` and `run_preprocessing.tsv`.

Execution suffixes combine launch time and a random identifier, preserving
provenance across resumed launches. Execution metadata records sample membership,
workflow version/commit, profile, Nextflow session, result root, timestamps, and
completion status. Work storage remains run-specific. Shared analysis outputs,
such as pre-demultiplexing artifacts and prepared references, stay under
`<outdir>/_runs/<run_id>/`; they are not execution metadata.

Metadata storage must be private: samplesheets and parameter archives can contain
clinical identifiers or sensitive configuration. Never commit runtime archives.

Sample `metadata/publication_<execution>.json` records point to the separate run
metadata archive and record the active classifier selection for local review import.
Trace, timeline, samplesheets and full parameter archives remain at the independent root.

## Migration

Sample results publish directly beneath `<outdir>/<sample>/`, without a run
subdirectory. Work and independent metadata remain run-specific.

Runs for the same sample share output filenames and retain the existing publication
overwrite/resume behavior. Use a different `--outdir` to preserve separate result sets.

This layout replaces the former run-first layout. Historical results are not moved. Update downstream paths before adopting it. The AWS profile uses
`ONCOSEQ_RESULTS_PREFIX` directly as the common results root and still appends
`run_id` to the work prefix. Outside `clinical`, configure the metadata root explicitly or export `ONCOSEQ_PIPELINE_METADATA_DIR`.

For local review import and re-rendering, pass the sample directory to
`review_report.py import --results` and `render --results-root`, for example
`/data/results/SYNTHETIC_SAMPLE`. Keep `result/`, `snv/`, and the
review bundle together so relative download links resolve.

## CHLA_CPM clinical storage defaults

The `clinical` profile supplies the common results root
`s3://plm-cpm-sandbox-research-usw2/OncoseqLeuk/results/pipeline_output`, the work
root `s3://plm-cpm-sandbox-research-usw2/nxf-work/`, and the independent metadata
root `s3://plm-cpm-sandbox-research-usw2/pipeline_metadata/LLR`.
Work and metadata append `run_id`. Explicit `--outdir`, `-work-dir` and
`--pipeline_metadata_dir` override these defaults. AWS results/work environment
prefixes also take precedence when configured. Both `aws,clinical` and
`clinical,aws` resolve the same site storage defaults.

For an older deployed stack, `aws_batch_env.py --queues-only` avoids importing
legacy storage prefixes. Clear stale storage exports before relying on clinical
defaults. The coordinator and task policies must include the new work and metadata
prefixes; see [AWS storage migration](aws.md#existing-stacks-and-storage-migration).
