include { REVIEW_REPORT } from '../../../../subworkflows/local/report/review'

workflow CHECK_REVIEW {

    main:
    def root = file(params.review_fixture_root)
    def inputs = new groovy.json.JsonSlurperClassic().parseText(file("${root}/inputs.json").text)
    if (params.review_pgx) {
        inputs += [[kind: 'pgx:phenotypes', path: 'pharmcat.synthetic.phenotype.json'],
                    [kind: 'pgx:matcher', path: 'pharmcat.synthetic.match.json'],
                    [kind: 'pgx:report', path: 'SYNTHETIC_snp_vep_pharmcat.pharmcat.report.html']]
    }
    ch_inputs = channel.of(inputs)
        .flatMap { entries -> entries.collect { entry ->
            def selected = params.review_empty && entry.kind.startsWith('small:') ? entry.kind.split(':')[1] + '.empty.vcf.gz' :
                params.review_blood && entry.kind == 'classification' ? 'classy_blood.synthetic.json' : entry.path
            tuple('SYNTHETIC', entry.kind, file("${root}/${selected}"))
        } }
        .mix(channel.of(tuple('SYNTHETIC', 'sample', [])))
    // Version topics close after rendering; the attachment must not emit one.
    ch_versions = channel.topic('versions')
        .map { process, tool, version -> "${process}:\n  ${tool}: ${version}\n" }
        .toList().map { it + ['SYNTHETIC_TOOL:\n  synthetic: 1.20\n'] }
    REVIEW_REPORT(
        ch_inputs,
        channel.of(tuple([id: 'SYNTHETIC'], file("${root}/sample.bam"), file("${root}/sample.bam.bai"))),
        channel.value(tuple([id: 'reference'], file("${root}/genome.fa"))),
        channel.value(file("${root}/cache")),
        channel.value([workflow: [pipeline: 'SYNTHETIC_WORKFLOW'], parameters: [basecall_model: 'dna_synthetic@v1'],
            software_version_texts: []]),
        ch_versions,
    )

    emit:
    html = REVIEW_REPORT.out.html
    data = REVIEW_REPORT.out.data
}

workflow {
    CHECK_REVIEW()
}
