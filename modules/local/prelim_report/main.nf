def prelimReportQuote(value) {
    "'" + value.toString().replace("'", "'\\''") + "'"
}

process PRELIM_REPORT {
    tag "$meta.id"
    label 'process_low'
    container 'community.wave.seqera.io/library/oncoseq_review_1_0_0@sha256:b143e350e1dae33ad26758fc6f9ccf2392cb8b49881de73960f42525602d5eb5'

    input:
    tuple val(meta), val(kinds), path(evidence, stageAs: 'evidence??/*')
    val(provenance)
    val(versions)
    path(template)
    path(gff)
    tuple val(ref_meta), path(fai)
    path(known_fusions)

    output:
    tuple val(meta), path('preliminary'), emit: bundle

    script:
    def files = evidence instanceof Collection ? evidence.toList() : [evidence]
    def manifest = groovy.json.JsonOutput.toJson([sample: meta.sample_id,
        provenance: provenance.findAll { key, _value -> key != 'sample_inputs' } +
            [input_locations: provenance.sample_inputs?.get(meta.sample_id) ?: []], versions: versions,
        evidence: kinds.withIndex().collect { kind, i -> [kind: kind, path: files[i].toString()] }])
    def encoded = manifest.bytes.encodeBase64().toString()
    """
    prelim_report.py --manifest-base64 '${encoded}' --outdir preliminary \
        --template ${prelimReportQuote(template)} --gff ${prelimReportQuote(gff)} --fai ${prelimReportQuote(fai)} --known-fusions ${prelimReportQuote(known_fusions)}
    """

    stub:
    """
    mkdir -p preliminary/result
    echo PRELIMINARY > preliminary/result/synthetic.prelim.html
    """
}
