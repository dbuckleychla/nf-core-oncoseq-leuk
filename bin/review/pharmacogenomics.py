"""Presentation of native PGx evidence; no genotype imputation or dosing calls."""
import json
from pathlib import Path
from urllib.parse import quote

PRIORITY = ('TPMT', 'NUDT15', 'DPYD', 'UGT1A1')
CONTEXT = {'TPMT': 'Thiopurines', 'NUDT15': 'Thiopurines', 'DPYD': 'Fluoropyrimidines',
           'UGT1A1': 'Irinotecan / belinostat'}


def summarize(phenotypes, nasvar, matcher=None):
    rows = []
    for gene, report in (phenotypes or {}).get('geneReports', {}).items():
        candidates = report.get('sourceDiplotypes', [])
        labels = sorted({d['label'] for d in candidates if d.get('label')})
        native_phenotypes = sorted({p for d in candidates for p in d.get('phenotypes', [])})
        meaningful = [p for p in native_phenotypes if p.lower() not in ('no result', 'n/a', 'indeterminate')]
        variants = report.get('variants', [])
        observed = sum(v.get('call') not in (None, '', '.', './.', '.|.') for v in variants)
        missing = len(variants) - observed
        unavailable = not meaningful or all('unknown' in label.lower() for label in labels)
        if unavailable:
            interpretation = 'No PharmCAT finding reported; assessment incomplete'
        elif len(native_phenotypes) > 1:
            interpretation = 'Ambiguous phenotype'
        elif len(labels) > 1:
            interpretation = 'Phenotype-consistent; genotype ambiguous'
        else:
            interpretation = 'Single native candidate'
        rows.append(dict(gene=gene, context=CONTEXT.get(gene), candidates=labels[:6], candidate_count=len(labels),
                         phenotypes=native_phenotypes, observed_positions=observed,
                         expected_positions=len(variants), missing_positions=missing,
                         completeness='Incomplete defining positions' if missing else 'All listed positions called' if variants else 'No defining-position evidence',
                         interpretation=interpretation, source=report.get('callSource'),
                         phased=report.get('phased'), effectively_phased=report.get('effectivelyPhased'),
                         messages=[m.get('message', '') for m in report.get('messages', [])],
                         allele_definition_version=report.get('alleleDefinitionVersion'),
                         phenotype_version=report.get('phenotypeVersion')))
    rows.sort(key=lambda r: (PRIORITY.index(r['gene']) if r['gene'] in PRIORITY else len(PRIORITY), r['gene']))
    loci = []
    genes = (nasvar or {}).get('snv', {}).get('genes', {})
    for gene in ('TPMT', 'NUDT15'):
        if gene not in genes:
            continue
        report = genes[gene]
        loci.append(dict(gene=gene, genotype=report.get('genotype'), mean_depth=report.get('coverage'),
                         mutations=[dict(change=k, native_fraction=v) for k, v in (report.get('mutations') or {}).items()],
                         amino_acid_changes=report.get('aa_changes') or [], phase=report.get('phase') or {},
                         context=CONTEXT[gene]))
    return dict(pharmcat=rows, nasvar=loci, nasvar_version=(nasvar or {}).get('version'),
                matcher_warnings=(matcher or {}).get('vcfWarnings', {}),
                observed_positions=sum(r['observed_positions'] for r in rows),
                expected_positions=sum(r['expected_positions'] for r in rows),
                allele_definition_versions=sorted({r['allele_definition_version'] for r in rows if r['allele_definition_version']}))


def enrich(data, root, results_root=None):
    root = Path(root)
    phenotype = root / 'pharmcat.phenotype.json'
    matcher = root / 'pharmcat.match.json'
    native = data.get('nasvar', {})
    report_name = root / 'pharmcat.report-name.txt'
    name = report_name.read_text().strip() if report_name.is_file() else None
    if results_root:
        published = Path(results_root) / 'program_outputs/pharmcat'
        phenotype = published / (data['sample'] + '.pharmcat.phenotype.json')
        matcher = published / (data['sample'] + '.pharmcat.match.json')
        source = Path(results_root) / 'program_outputs/nasvar' / (data['sample'] + '.result.json')
        if source.is_file():
            native = json.loads(source.read_text())
        reports = sorted((Path(results_root) / 'snv/pharmcat').glob(data['sample'] + '_*.pharmcat.report.html'))
        name = reports[0].name if reports else None
    raw = json.loads(phenotype.read_text()) if phenotype.is_file() else None
    match = json.loads(matcher.read_text()) if matcher.is_file() else None
    for payload in (raw, match):
        metadata = (payload or {}).get('matcherMetadata', (payload or {}).get('metadata', {}))
        if metadata.get('sampleId') and metadata['sampleId'] != data['sample']:
            raise ValueError('PharmCAT sample mismatch')
    result = summarize(raw, native, match)
    result['pharmcat_available'] = raw is not None
    result['report_href'] = '../snv/pharmcat/' + quote(Path(name).name) if name else None
    data['pharmacogenomics'] = result
