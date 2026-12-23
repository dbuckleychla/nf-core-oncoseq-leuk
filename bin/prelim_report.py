#!/usr/bin/env python3
"""Publish an explicit, compact preliminary evidence bundle."""
import argparse
import base64
import gzip
import html
import json
from pathlib import Path
import shutil


def render(manifest, outdir):
    sample = manifest['sample']
    if not sample or Path(sample).name != sample or sample in ('.', '..'):
        raise ValueError('Unsafe sample ID')
    outdir = Path(outdir)
    sections = []
    inventory = []
    seen = set()
    for item in manifest['evidence']:
        kind = item['kind']
        source = Path(item['path'])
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
        # Namespaced directories preserve callers and classifier sources.
        destination = outdir / category / kind.replace(':', '_') / source.name
        relative = destination.relative_to(outdir).as_posix()
        if relative in seen:
            raise ValueError('Duplicate preliminary evidence destination')
        seen.add(relative)
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        inventory.append({'kind': kind, 'path': relative, 'bytes': destination.stat().st_size})
        summary = ''
        if source.suffix == '.json':
            summary = '<pre>' + html.escape(json.dumps(json.loads(source.read_text()), indent=2)) + '</pre>'
        elif kind.startswith('qc:'):
            summary = '<pre>' + html.escape(source.read_text()) + '</pre>'
        elif source.name.endswith(('.vcf', '.vcf.gz')):
            opener = gzip.open if source.name.endswith('.gz') else open
            with opener(source, 'rt') as handle:
                count = sum(1 for line in handle if line.strip() and not line.startswith('#'))
            summary = '<p>VCF records: ' + str(count) + '</p>'
        if source.suffix.lower() in ('.svg', '.png'):
            summary += '<p><img style="max-width:100%" src="../' + html.escape(relative, quote=True) + '" alt="Classification plot"></p>'
        sections.append('<section><h2>' + html.escape(kind) + '</h2><a href="../' +
                        html.escape(relative, quote=True) + '">Download evidence</a>' + summary + '</section>')
    absent = []
    kinds = {item['kind'] for item in inventory}
    for label, prefix in [('Methylation classification', 'classification:'), ('NASVAR', 'nasvar'),
                          ('Sniffles2', 'sv:sniffles'), ('Severus', 'sv:severus'), ('Stellerator', 'sv:stellerator')]:
        if not any(kind.startswith(prefix) for kind in kinds):
            absent.append(label + ' unavailable')
    provenance = dict(manifest['provenance'], sample=sample, preliminary=True,
                      omitted_analyses=['small variants', 'phasing', 'PharmCAT', 'QDNAseq', 'Delly CNV', 'extended QC'],
                      files=inventory, software_versions=manifest['versions'])
    (outdir / 'metadata').mkdir(parents=True, exist_ok=True)
    (outdir / 'metadata' / 'preliminary.json').write_text(json.dumps(provenance, indent=2) + '\n')
    report = outdir / 'result' / (sample + '.prelim.html')
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text('<!doctype html><html lang="en"><meta charset="utf-8"><title>Preliminary Oncoseq</title>'
                      '<style>body{font:16px system-ui;max-width:1000px;margin:2rem auto}pre{white-space:pre-wrap;overflow-wrap:anywhere}'
                      'section{border-top:1px solid #ccc;padding:1rem 0}</style><h1>PRELIMINARY — sequencing incomplete</h1>'
                      '<h2>' + html.escape(sample) + '</h2><p>The completed full analysis supersedes these findings. '
                      'Omitted analyses have not been assessed.</p><p>' + html.escape('; '.join(absent)) + '</p>'
                      '<h2>Snapshot and provenance</h2><pre>' + html.escape(json.dumps(provenance, indent=2)) + '</pre>' +
                      ''.join(sections) + '</html>')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest-base64', required=True)
    parser.add_argument('--outdir', type=Path, required=True)
    args = parser.parse_args()
    render(json.loads(base64.b64decode(args.manifest_base64)), args.outdir)


if __name__ == '__main__':
    main()
