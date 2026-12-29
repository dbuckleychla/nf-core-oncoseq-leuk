include { BASECALL_SIMPLEX } from '../subworkflows/local/basecalling/basecall_simplex'
include { BASECALL_MULTIPLEX } from '../subworkflows/local/basecalling/basecall_multiplex'
include { MAPPING } from '../subworkflows/local/mapping/mapping'
include { CLASSY_BLOOD_WORKFLOW } from '../subworkflows/local/methylation_analysis/classy_blood.nf'
include { NASVAR } from '../subworkflows/local/variant_calling/nasvar_pipeline.nf'
include { SV_CALLING } from '../subworkflows/local/variant_calling/sv_calling.nf'
include { VCF_ANNOTATION } from '../subworkflows/local/variant_calling/annotation.nf'
include { PRELIM_REPORT } from '../modules/local/prelim_report/main'
include { resolveAnalysisOptions } from '../subworkflows/local/utils_nfcore_oncoseq_pipeline/validation'
include { softwareVersionsToYAML } from '../subworkflows/nf-core/utils_nfcore_pipeline'

// Preliminary fusion review uses the same GFF breakpoint annotation as full review.
def prelimGeneReference(source) {
    def manifest_file = file(source ?: "${projectDir}/assets/CHLA_CPM_hg38.review.json", checkIfExists: true)
    def manifest = new groovy.json.JsonSlurperClassic().parseText(manifest_file.text)
    if (manifest.assembly != 'GRCh38' || !manifest.resources?.gff?.uri) {
        throw new IllegalArgumentException('Preliminary fusion review requires a GRCh38 GFF in review_references')
    }
    def uri = manifest.resources.gff.uri.toString()
    return file(uri.contains('://') || uri.startsWith('/') ? uri : manifest_file.parent.resolve(uri), checkIfExists: true)
}

workflow ONCOSEQ_PRELIM {
    take:
    samplesheet // channel: samplesheet read in from --input
    demux_samplesheet // channel: demux samplesheet read in from --demux_samplesheet
    tumor_type // channel: tumor type read in from samplesheet
    cfdna_samplesheet // channel: cfDNA samplesheet (cfDNA mode only)
    ref // channel: reference fasta
    ref_fai // channel : reference fasta file index
    genome // variable: standardized genome ID
    ichor_bin // cfDNA mode only
    mapq_wig // cfDNA mode only
    basecall_model // channel: model for basecalling
    bed // channel: bed file used for adaptive sampling regions
    bed_nopad // channel: bed file without padding
    targets // channel: list of genes with their position to represent in Figeno
    vep_cache
    initial_versions
    source_inputs // channel: original input locations keyed by sample

    main:
    def analysis_options = resolveAnalysisOptions(params)
    ch_versions = initial_versions
    ch_ref = ref.first()
    ch_ref_fai = ref_fai.first()

    if (analysis_options.demux) {
        BASECALL_MULTIPLEX(samplesheet, demux_samplesheet)
        ch_reads = BASECALL_MULTIPLEX.out.fastq
        ch_versions = ch_versions.mix(BASECALL_MULTIPLEX.out.versions)
    }
    else {
        BASECALL_SIMPLEX(samplesheet)
        ch_reads = BASECALL_SIMPLEX.out.fastq
        ch_versions = ch_versions.mix(BASECALL_SIMPLEX.out.versions)
    }
    MAPPING(ch_reads, ch_ref, ch_ref_fai)
    ch_versions = ch_versions.mix(MAPPING.out.versions)
    ch_evidence = MAPPING.out.bam.map { meta, _bam, _bai -> tuple(meta, 'sample', []) }
        .mix(MAPPING.out.coverage.map { meta, path -> tuple(meta, 'qc:alignment', path) })
        .mix(MAPPING.out.alignment_qc.map { meta, path -> tuple(meta, 'qc:mapping', path) })
    if (analysis_options.classy_blood) {
        CLASSY_BLOOD_WORKFLOW(MAPPING.out.bam, ch_ref)
        ch_versions = ch_versions.mix(CLASSY_BLOOD_WORKFLOW.out.versions)
        ch_evidence = ch_evidence
            .mix(CLASSY_BLOOD_WORKFLOW.out.json.map { meta, path -> tuple(meta, 'classification:blood', path) })
            .mix(CLASSY_BLOOD_WORKFLOW.out.plots.map { meta, paths -> tuple(meta, 'classification:blood_plot', paths) })
    }
    NASVAR(MAPPING.out.bam, bed, bed_nopad, ch_ref, ch_ref_fai)
    ch_versions = ch_versions.mix(NASVAR.out.versions)
    ch_evidence = ch_evidence.mix(NASVAR.out.json.map { meta, path -> tuple(meta, 'nasvar', path) })

    SV_CALLING(MAPPING.out.bam, ch_ref, genome, channel.empty())
    VCF_ANNOTATION(SV_CALLING.out.vcf_to_annotate.filter { meta, _vcf, _tbi -> !meta.id.contains('stellerator') }, ch_ref, vep_cache, genome)
    ch_evidence = ch_evidence.mix(SV_CALLING.out.vcf_to_annotate.flatMap { meta, vcf, index ->
        def sample_meta = [id: meta.sample_id, sample_id: meta.sample_id]
        def caller = meta.id.tokenize('_').last()
        [tuple(sample_meta, 'sv:' + caller, vcf), tuple(sample_meta, 'sv:' + caller + ':index', index)]
    }).mix(VCF_ANNOTATION.out.vcf_filt.flatMap { meta, vcf, index ->
        def sample_meta = [id: meta.sample_id, sample_id: meta.sample_id]
        [tuple(sample_meta, 'sv:filtered', vcf), tuple(sample_meta, 'sv:filtered:index', index)]
    })
    ch_versions = ch_versions.mix(SV_CALLING.out.versions).mix(VCF_ANNOTATION.out.versions)
    ch_version_text = ch_versions.map { value -> value instanceof Path ? value.text : value.toString() }.toList()
    ch_provenance = source_inputs.map { sources ->
        [run_id: analysis_options.run_id, execution: analysis_options.trace_report_suffix,
            snapshot_launched: workflow.start.toString(), basecall_model: analysis_options.basecall_model,
            m_bases: analysis_options.m_bases, nextflow_version: workflow.nextflow.version.toString(),
            pipeline_version: workflow.manifest.version, commit_id: workflow.commitId,
            metadata_root: "${analysis_options.pipeline_metadata_dir}/${analysis_options.run_id}",
            sample_inputs: sources]
    }
    ch_report = ch_evidence.map { meta, kind, paths -> tuple(meta.sample_id, kind, paths) }
        .groupTuple()
        .map { sample, kinds, paths ->
            def entries = kinds.withIndex().collectMany { kind, i ->
                def files = paths[i] instanceof Collection ? paths[i] : [paths[i]]
                files.findAll { it }.collect { path -> [kind, path] }
            }
            tuple([id: sample, sample_id: sample], entries.collect { it[0] }, entries.collect { it[1] })
        }
    PRELIM_REPORT(ch_report, ch_provenance, ch_version_text,
        channel.value(file("${projectDir}/assets/review/report.html", checkIfExists: true)),
        channel.value(prelimGeneReference(analysis_options.review_references)), ch_ref_fai,
        channel.value(file(analysis_options.fusion_targets, checkIfExists: true)))
    softwareVersionsToYAML(ch_versions).collectFile(name: "software_versions_${analysis_options.trace_report_suffix}.yml",
        storeDir: "${analysis_options.pipeline_metadata_dir}/${analysis_options.run_id}/pipeline_info", newLine: true, sort: true)
}
