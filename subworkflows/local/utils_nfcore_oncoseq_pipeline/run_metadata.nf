// Keep execution provenance independent of sample result storage.
def metadataRoot() {
    return "${params.pipeline_metadata_dir.toString().replaceAll('/+$', '')}/${params.run_id}"
}

def writeRunJson(String name, Map data) {
    def target = file("${metadataRoot()}/pipeline_info/${name}_${params.trace_report_suffix}.json")
    target.parent.mkdirs()
    target.text = groovy.json.JsonOutput.prettyPrint(groovy.json.JsonOutput.toJson(data)) + '\n'
    if (name == 'execution_metadata') {
        data.samples.each { sample ->
            def pointer = file("${params.outdir}/${sample}/${params.run_id}/metadata/publication_${params.trace_report_suffix}.json")
            pointer.parent.mkdirs()
            pointer.text = groovy.json.JsonOutput.toJson([sample: sample, run_id: params.run_id,
                execution: params.trace_report_suffix, run_metadata: target.toUriString(),
                classy_blood: params.classy_blood]) + '\n'
        }
    }
}

def archiveRunInputs() {
    def target = file("${metadataRoot()}/inputs/${params.trace_report_suffix}/samplesheet.csv")
    target.parent.mkdirs()
    file(params.input).copyTo(target)
    def generator = new groovy.json.JsonGenerator.Options()
        .excludeNulls()
        .addConverter(Path) { Path value -> value.toUriString() }
        .addConverter(nextflow.util.Duration) { value -> value.toMillis() }
        .addConverter(nextflow.util.MemoryUnit) { value -> value.toBytes() }
        .addConverter(nextflow.script.types.VersionNumber) { value -> value.toString() }
        .build()
    def parameterFile = file("${metadataRoot()}/pipeline_info/params_${params.trace_report_suffix}.json")
    parameterFile.parent.mkdirs()
    parameterFile.text = groovy.json.JsonOutput.prettyPrint(generator.toJson(params)) + '\n'
}

def executionMetadata(samples, boolean complete = false) {
    return [run_id: params.run_id, execution: params.trace_report_suffix,
        nextflow_run_name: workflow.runName, session_id: workflow.sessionId.toString(),
        started: workflow.start.toString(), completed: complete ? workflow.complete?.toString() : null,
        success: complete ? workflow.success : null, exit_status: complete ? workflow.exitStatus : null,
        workflow_version: workflow.manifest.version, commit_id: workflow.commitId,
        nextflow_version: workflow.nextflow.version.toString(), profile: workflow.profile,
        results_root: params.outdir.toString(), metadata_root: metadataRoot(),
        samples: samples.sort().unique()]
}
