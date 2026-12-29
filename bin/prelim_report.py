#!/usr/bin/env python3
"""Render compact preliminary results using the full Oncoseq review presentation."""
import argparse
import base64
import csv
import gzip
import json
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent / 'review'))


def publish_evidence(manifest, outdir):
    inventory, seen = [], set()
    for item in manifest['evidence']:
        kind, source = item['kind'], Path(item['path'])
        if kind.startswith('classification:'):
            category = 'methylation'
            allowed = source.suffix.lower() in ('.json', '.svg', '.png', '.pdf', '.tsv')
        elif kind == 'nasvar':
            category = 'program_outputs/nasvar'
            allowed = source.name.endswith('.result.json')
        elif kind.startswith('sv:'):
            category = 'sv'
            allowed = source.name.endswith(('.vcf.gz', '.vcf', '.tbi', '.csi'))
        elif kind.startswith('qc:'):
            category = 'qc'
            allowed = source.suffix.lower() in ('.txt', '.tsv', '.json', '.csv')
        else:
            raise ValueError('Unexpected preliminary evidence kind')
        if not allowed or not source.is_file():
            raise ValueError('Unexpected preliminary evidence file')
        destination = outdir / category / kind.replace(':', '_') / source.name
        relative = destination.relative_to(outdir).as_posix()
        if relative in seen:
            raise ValueError('Duplicate preliminary evidence destination')
        seen.add(relative)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        inventory.append({'kind': kind, 'path': relative, 'bytes': destination.stat().st_size})
    return inventory


def structural_results(manifest, gff, fai, known_fusions, work):
    from adapters import nasvar_events
    from annotate_structural_variants import annotate
    from breakpoint_annotation import gene_index
    from report_prioritization import fusion_pairs
    from structural_consensus import consolidate
    native = next((json.loads(Path(item['path']).read_text()) for item in manifest['evidence']
                   if item['kind'] == 'nasvar'), {})
    vcfs = [item for item in manifest['evidence'] if item['kind'] in ('sv:sniffles', 'sv:severus', 'sv:stellerator')]
    if vcfs and not all((gff, fai, known_fusions)):
        raise ValueError('Preliminary fusion review requires GFF, FAI and curated fusion pairs')
    rows, statuses = [], {}
    if vcfs:
        gene_path = work / 'genes.sqlite'
        with sqlite3.connect(gene_path) as database:
            audit = gene_index(gff, fai, database)
        for item in vcfs:
            caller = item['kind'].split(':')[1]
            folder = work / caller
            annotate(manifest['sample'], caller, item['path'], gff, fai, folder, (gene_path, audit))
            for path in folder.glob('*.evidence.tsv.gz'):
                with gzip.open(path, 'rt') as handle:
                    rows.extend(json.loads(row['event_json']) for row in csv.DictReader(handle, delimiter='\t'))
            statuses[{'sniffles': 'Sniffles2', 'severus': 'Severus', 'stellerator': 'Stellerator'}[caller]] = 'completed'
        rows.extend(nasvar_events(native, manifest['sample'], (gene_path, audit)))
    else:
        rows.extend(nasvar_events(native, manifest['sample']))
    return consolidate(rows, fusion_pairs(known_fusions) if known_fusions else set(), 100), statuses, native


def render(manifest, outdir, template=None, gff=None, fai=None, known_fusions=None):
    from adapters import classifiers
    from render import render as render_review
    sample = manifest['sample']
    if not sample or Path(sample).name != sample or sample in ('.', '..'):
        raise ValueError('Unsafe sample ID')
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    inventory = publish_evidence(manifest, outdir)
    metadata = outdir / 'metadata'
    metadata.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='prelim-annotation-', dir=outdir.parent) as folder:
        events, statuses, native = structural_results(manifest, gff, fai, known_fusions, Path(folder))
    figures, classification, classifier_provenance = [], [], {}
    for item in inventory:
        source = outdir / item['path']
        kind = item['kind']
        if kind == 'classification:blood':
            raw = json.loads(source.read_text())
            if raw.get('sample_label', raw.get('sample_id', sample)) != sample:
                raise ValueError('Classifier sample mismatch')
            classification = classifiers(raw)
            classifier_provenance = raw.get('oncoseq_classifier', {})
            statuses['Blood classification'] = 'completed'
        elif kind.startswith('classification:') and source.suffix.lower() in ('.svg', '.png'):
            task_plot = 'task_pies' in source.name
            figures.append(dict(category='classification', path='../' + item['path'], name=source.name,
                                classy_summary=True, classy_plot='tasks' if task_plot else 'blood'))
        elif kind == 'qc:alignment':
            shutil.copyfile(source, metadata / 'qc.cramino.tsv')
            statuses['Alignment QC'] = 'completed'
        elif kind == 'qc:mapping':
            shutil.copyfile(source, metadata / 'qc.alignment.json')
            statuses['Mapping QC'] = 'completed'
    if any(item['kind'] == 'nasvar' for item in inventory):
        statuses['NASVAR'] = 'completed'
    if any(item['kind'] == 'sv:filtered' for item in inventory):
        statuses['VEP SV annotation'] = 'completed'
    provenance = dict(manifest['provenance'], sample=sample, preliminary=True,
                      omitted_analyses=['small variants', 'phasing', 'PharmCAT', 'QDNAseq', 'Delly CNV', 'legacy Classy', 'extended QC'],
                      files=inventory, software_versions=manifest['versions'])
    (metadata / 'preliminary.json').write_text(json.dumps(provenance, indent=2) + '\n')
    sections = ['overview', 'fusions', 'sv', 'nasvar', 'qc', 'provenance', 'references']
    if classification or figures:
        sections.insert(1, 'classification')
    parameters = dict(provenance, genome='hg38')
    workflow = {key: provenance.get(key) for key in ('pipeline_version', 'nextflow_version', 'commit_id')}
    data = dict(schema_version=1, sample=sample, assembly='GRCh38', mode='preliminary',
                runtime_version='1.0.0', statuses=statuses, report_sections=sections,
                small_variants={'status': 'not_run', 'records': []}, structural_events=events,
                classification=classification, classifier_workflow='classy_blood',
                classifier_provenance=classifier_provenance, nasvar=native, coverage=[], cnv=[], figures=figures,
                runtime_provenance={'workflow': workflow, 'parameters': parameters,
                                    'input_locations': provenance.get('input_locations', []),
                                    'software_version_texts': manifest['versions']},
                preliminary=provenance, references={'assembly': 'GRCh38', 'resources': {}},
                warnings=['PRELIMINARY — sequencing incomplete. The completed full analysis supersedes these findings.'],
                download_files=[{'name': item['kind'] + ' — ' + Path(item['path']).name,
                                 'href': '../' + item['path']} for item in inventory])
    if not any(item['kind'] in ('sv:sniffles', 'sv:severus', 'sv:stellerator') for item in inventory):
        data['warnings'].append('Native SV evidence is unavailable in this report. Fusion review is incomplete.')
    with gzip.open(metadata / 'structural_events.tsv.gz', 'wt') as handle:
        writer = csv.writer(handle, delimiter='\t')
        writer.writerow(['event_id', 'selected', 'consensus', 'event_json'])
        for event in events:
            writer.writerow([event['id'], event['selected'], event['consensus'], json.dumps(event)])
    data['download_files'] += [{'name': 'Structural event evidence', 'href': '../metadata/structural_events.tsv.gz'},
                              {'name': 'Preliminary provenance', 'href': '../metadata/preliminary.json'}]
    review_data = metadata / 'review.json'
    review_data.write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')
    target = outdir / 'result' / (sample + '.prelim.html')
    template = template or Path(__file__).resolve().parents[1] / 'assets/review/report.html'
    return render_review(review_data, target, template)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest-base64', required=True)
    parser.add_argument('--outdir', type=Path, required=True)
    for name in ('template', 'gff', 'fai', 'known-fusions'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = vars(parser.parse_args())
    manifest = json.loads(base64.b64decode(args.pop('manifest_base64')))
    render(manifest, **args)


if __name__ == '__main__':
    main()
