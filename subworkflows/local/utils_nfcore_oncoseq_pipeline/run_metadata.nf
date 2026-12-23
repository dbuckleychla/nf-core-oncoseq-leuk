// Keep execution provenance independent of sample result storage.
def metadataRoot(options) {
    return "${options.pipeline_metadata_dir.toString().replaceAll('/+$', '')}/${options.run_id}"
}

def writeRunJson(String name, Map data, options) {
    def target = file("${metadataRoot(options)}/pipeline_info/${name}_${options.trace_report_suffix}.json")
    target.parent.mkdirs()
    target.text = groovy.json.JsonOutput.prettyPrint(groovy.json.JsonOutput.toJson(data)) + '\n'
    if (name == 'execution_metadata') {
        data.samples.each { sample ->
            def pointer = file("${options.outdir}/${sample}${options.prelim ? '_PRELIM' : ''}/metadata/publication_${options.trace_report_suffix}.json")
            pointer.parent.mkdirs()
            pointer.text = groovy.json.JsonOutput.toJson([sample: sample, run_id: options.run_id,
                execution: options.trace_report_suffix, run_metadata: target.toUriString(),
                classy_blood: options.classy_blood, prelim: options.prelim, basecall_model: options.basecall_model]) + '\n'
        }
    }
}

def archiveRunInputs(options) {
    def target = file("${metadataRoot(options)}/inputs/${options.trace_report_suffix}/samplesheet.csv")
    target.parent.mkdirs()
    file(options.input).copyTo(target)
    def generator = new groovy.json.JsonGenerator.Options()
        .excludeNulls()
        .addConverter(Path) { Path value -> value.toUriString() }
        .addConverter(nextflow.util.Duration) { value -> value.toMillis() }
        .addConverter(nextflow.util.MemoryUnit) { value -> value.toBytes() }
        .addConverter(nextflow.script.types.VersionNumber) { value -> value.toString() }
        .build()
    def parameterFile = file("${metadataRoot(options)}/pipeline_info/params_${options.trace_report_suffix}.json")
    parameterFile.parent.mkdirs()
    parameterFile.text = groovy.json.JsonOutput.prettyPrint(generator.toJson(options)) + '\n'
}

def executionMetadata(samples, boolean complete, options) {
    return [prelim: options.prelim, basecall_model: options.basecall_model, m_bases: options.m_bases, run_id: options.run_id, execution: options.trace_report_suffix,
        nextflow_run_name: workflow.runName, session_id: workflow.sessionId.toString(),
        started: workflow.start.toString(), completed: complete ? workflow.complete?.toString() : null,
        success: complete ? workflow.success : null, exit_status: complete ? workflow.exitStatus : null,
        workflow_version: workflow.manifest.version, commit_id: workflow.commitId,
        nextflow_version: workflow.nextflow.version.toString(), profile: workflow.profile,
        results_root: options.outdir.toString(), metadata_root: metadataRoot(options),
        samples: samples.sort().unique()]
}
