// Resolve mode policy without relying on mutable module parameter snapshots.
def resolveAnalysisOptions(options) {
    def resolved = options.collectEntries { key, value -> [(key): value] }
    if (resolved.prelim) {
        resolved += [basecall_model: 'dna_r10.4.1_e8.2_400bps_hac@v5.2.0',
            m_bases: '5mCG_5hmCG@v2', qc_extended: false, report_review: false,
            publish_ubam: false, publish_fastq: false, publish_intermediate_bams: false]
    }
    return resolved
}

def validateExecutionOptions(options, profiles, workDirectory) {
    if (options.prelim) {
        if (options.cfdna || options.realtime || options.time_series || options.input_ubam || options.skip_mapping || options.skip_basecalling) {
            throw new IllegalArgumentException('--prelim requires a POD5 snapshot and cannot be combined with cfDNA, realtime, time_series or pre-basecalled input options')
        }
        if (!(options.genome in ['hg38', 'GRCh38'])) {
            throw new IllegalArgumentException('--prelim currently requires hg38/GRCh38')
        }
    }

    if (!(options.run_id ==~ /[A-Za-z0-9][A-Za-z0-9._-]*/)) {
        throw new IllegalArgumentException('--run_id is required and must be a single safe path component')
    }
    if (!options.pipeline_metadata_dir || (options.pipeline_metadata_dir.toString().contains('://') && !options.pipeline_metadata_dir.toString().startsWith('s3://'))) {
        throw new IllegalArgumentException('--pipeline_metadata_dir requires a local directory or S3 URI')
    }
    if (options.input_ubam) {
        if (options.skip_mapping || options.demux) {
            throw new IllegalArgumentException('--input_ubam currently requires sample-separated inputs and cannot be combined with --skip_mapping or --demux')
        }
        if (options.ubam_min_qscore == null || options.ubam_min_qscore < 0) {
            throw new IllegalArgumentException('--ubam_min_qscore must be non-negative')
        }
    }
    if (profiles.tokenize(',').contains('aws')) {
        ['aws_region', 'aws_queue', 'aws_job_role'].each { name ->
            if (!options[name]) {
                throw new IllegalArgumentException("AWS execution requires --${name} from the Terraform outputs")
            }
        }
        def outputDirectory = options.outdir instanceof Path ? options.outdir.toUriString() : options.outdir?.toString()
        if (!(workDirectory ==~ /s3:\/\/[^\/]+\/.+/) || !(outputDirectory ==~ /s3:\/\/[^\/]+\/.+/)) {
            throw new IllegalArgumentException('AWS execution requires S3 work and output prefixes. Load the Terraform environment and set --run_id, or supply -work-dir and --outdir')
        }
        if (!options.input_ubam && !options.skip_basecalling && !options.skip_mapping && !options.aws_basecall_queue) {
            throw new IllegalArgumentException('Dorado basecalling requires --aws_basecall_queue')
        }
        if (options.aws_bam_low_queue && !options.aws_bam_high_queue) {
            throw new IllegalArgumentException('The BAM low queue requires --aws_bam_high_queue for larger tasks')
        }
        if (options.clinical) {
            if (!options.aws_bam_high_queue) {
                throw new IllegalArgumentException('Clinical AWS execution requires --aws_bam_high_queue for isolated BAM staging')
            }
            if ((options.max_cpus ?: 0) < 32 || options.aws_bam_high_vcpus != 32 || (options.aws_bam_low_queue && options.aws_bam_low_vcpus != 8)) {
                throw new IllegalArgumentException('Clinical AWS execution requires max_cpus >= 32 and full BAM reservations of 32 high / 8 low vCPUs')
            }
            if (options.max_memory && options.max_memory > 224.GB) {
                throw new IllegalArgumentException('Clinical AWS execution requires max_memory <= 224 GB to leave host headroom on the BAM high workers')
            }
        }
    }

    if (options.clinical) {
        if (!options.ref_cache || !options.vep_cache) {
            throw new IllegalArgumentException('Clinical execution requires explicit --ref_cache and --vep_cache release assets')
        }
        if (!options.input_ubam && !options.skip_basecalling && !options.skip_mapping) {
            if (!(options.basecall_model ==~ /dna_.+@v[0-9]+(\.[0-9]+)*/)) {
                throw new IllegalArgumentException('Clinical basecalling requires a complete versioned --basecall_model name')
            }
            if (options.m_bases && !(options.m_bases ==~ /.+@v[0-9]+(\.[0-9]+)*/)) {
                throw new IllegalArgumentException('Clinical basecalling requires a versioned --m_bases model')
            }
        }
    }
    return true
}
