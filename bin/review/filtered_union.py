#!/usr/bin/env python3
"""Export an annotated exact-target union with separate native caller evidence."""
import argparse
from bisect import bisect_left
from collections import Counter
import hashlib
import json
import math
from pathlib import Path
import re
import sqlite3
from urllib.parse import quote

import pysam


CALLERS = {'clairsto': 'CS', 'deepsomatic': 'DS', 'clair3': 'C3'}


def encoded(value):
    return quote(json.dumps(value, separators=(',', ':'), allow_nan=False), safe='')


def scalar(value):
    if isinstance(value, tuple):
        value = value[0] if len(value) == 1 else None
    return value if isinstance(value, (int, float)) and math.isfinite(value) else None


def metrics(record, sample):
    values = record.samples[sample]
    gt = values.get('GT')
    genotype = ('|' if values.phased else '/').join('.' if x is None else str(x) for x in gt) if gt else None
    ad = values.get('AD')
    return dict(GT=genotype, DP=scalar(values.get('DP')), AD=ad if ad and len(ad) == 2 else None,
                AF=scalar(values.get('AF', values.get('VAF'))), GQ=scalar(values.get('GQ')), QUAL=scalar(record.qual))


def target_intervals(path, lengths):
    regions = {}
    with open(path) as stream:
        for line in stream:
            if not line.strip() or line.startswith(('#', 'track', 'browser')):
                continue
            fields = line.split()
            chrom, start, end = fields[0], int(fields[1]), int(fields[2])
            if chrom not in lengths or not 0 <= start < end <= lengths[chrom]:
                raise ValueError('Invalid exact-target interval')
            regions.setdefault(chrom, []).append((start, end))
    if not regions:
        raise ValueError('Exact-target BED is empty')
    result = {}
    for chrom, intervals in regions.items():
        merged = []
        for start, end in sorted(intervals):
            if merged and start <= merged[-1][1]:
                merged[-1] = (merged[-1][0], max(end, merged[-1][1]))
            else:
                merged.append((start, end))
        result[chrom] = ([end for _, end in merged], merged)
    return result


def export(sample, review_dir, fai, targets, output, expected_callers=None):
    """Keep existing population-eligible alleles with any PASS caller at DP >=10."""
    if not re.fullmatch(r'[A-Za-z0-9_.-]+', sample):
        raise ValueError('Sample must be a safe identifier')
    inputs = []
    for caller in CALLERS:
        files = sorted((Path(review_dir) / caller).glob(sample + '.' + caller + '.*.targets.annotated.vcf.gz'))
        if len(files) > 1:
            raise ValueError('Multiple annotated VCFs for caller: ' + caller)
        if files:
            inputs.append((caller, files[0]))
    if expected_callers is not None and set(expected_callers) != {caller for caller, _ in inputs}:
        raise ValueError('Annotated caller VCF inventory is incomplete')
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    counts = Counter()
    header = pysam.VariantHeader()
    order, lengths = {}, {}
    with open(fai) as stream:
        for i, line in enumerate(stream):
            fields = line.split('\t')
            name, length = fields[0], int(fields[1])
            order[name] = i
            lengths[name] = length
            header.contigs.add(name, length=length)
    regions = target_intervals(targets, lengths)
    header.add_meta('source', value='Oncoseq exact normalized filtered union')
    header.add_meta('oncoseq_union_primary_order', value=','.join(CALLERS))
    header.add_meta('oncoseq_union_policy', value='Exact-target overlap; existing 1% population policy; at least one native PASS with DP >=10')
    for name, number, kind, description in [
        ('CALLERS', '.', 'String', 'Native callers detecting this allele, including failed records'),
        ('PASS_CALLERS', '.', 'String', 'Native callers with at least one exact PASS record'),
        ('ELIGIBLE_CALLERS', '.', 'String', 'Native callers with at least one exact PASS record at DP >=10'),
        ('PRIMARY_CALLER', 1, 'String', 'Eligible caller supplying standard FORMAT and QUAL; preference CS then DS then C3'),
        ('POP_AF', 1, 'Float', 'Combined gnomAD exome/genome AC/AN from the review annotation'),
        ('POP_STATUS', 1, 'String', 'Existing review population eligibility, including explicit whitelist rescue and unknown frequency'),
        ('GT_DISCORDANT', 0, 'Flag', 'Nonmissing unphased genotypes disagree among PASS caller records'),
    ]:
        header.info.add(name, number, kind, description)
    for name, number, kind, description in [
        ('GT', 1, 'String', 'Native primary-caller genotype; not a consensus genotype'),
        ('DP', 1, 'Integer', 'Native primary-caller depth'),
        ('AD', 'R', 'Integer', 'Native primary-caller allele depths after multiallelic splitting'),
        ('AF', 'A', 'Float', 'Native primary-caller AF or VAF; never pooled or inferred'),
        ('GQ', 1, 'Integer', 'Native primary-caller genotype quality when integral'),
    ]:
        header.formats.add(name, number, kind, description)
    for caller, tag in CALLERS.items():
        header.info.add(tag + '_FILTER', '.', 'String', f'Native {caller} FILTER values across exact matching records; dot means unassessed')
        header.info.add(tag + '_RECORDS', 1, 'String', f'Percent-encoded JSON of all {caller} normalized VCF records, preserving INFO and FORMAT')
        for field, number, kind in [('GT', 1, 'String'), ('DP', 1, 'Integer'), ('AD', 'R', 'Integer'),
                                    ('AF', 'A', 'Float'), ('GQ', 1, 'Float'), ('QUAL', 1, 'Float')]:
            header.formats.add(tag + '_' + field, number, kind, f'Native {caller} {field}; PASS record preferred, then highest within-caller QUAL')
    header.add_sample(sample)
    # Disk-backed storage keeps full germline unions bounded in memory.
    database = target.with_name(target.name + '.sqlite')
    if database.exists():
        raise ValueError('Union scratch database already exists')
    db = sqlite3.connect(database)
    try:
        db.execute('CREATE TABLE records (chrom_order INTEGER, chrom TEXT, pos INTEGER, ref TEXT, alt TEXT, caller TEXT, passing INTEGER, eligible INTEGER, record TEXT, metrics TEXT)')
        for caller, source in sorted(inputs):
            with pysam.VariantFile(source) as vcf:
                if list(vcf.header.samples) != [sample]:
                    raise ValueError('Caller sample mismatch: ' + caller)
                if 'ONCOSEQ_REVIEW_POP_STATUS' not in vcf.header.info:
                    raise ValueError('Population annotation is required: ' + caller)
                for name in ('CSQ', 'ONCOSEQ_REVIEW_CLINVAR', 'ONCOSEQ_REVIEW_COSMIC', 'ONCOSEQ_REVIEW_COSMIC_BLOOD'):
                    if name in vcf.header.info and name not in header.info:
                        header.add_record(vcf.header.info[name].record)
                for record in vcf:
                    counts[caller + '_input_records'] += 1
                    if len(record.alts or ()) != 1 or not all(re.fullmatch('[ACGT]+', x) for x in (record.ref, record.alts[0])) or record.ref == record.alts[0]:
                        counts[caller + '_unsupported_alleles'] += 1
                        continue
                    if record.contig not in order:
                        raise ValueError('Caller contig absent from FASTA index')
                    ends, intervals = regions.get(record.contig, ([], []))
                    index = bisect_left(ends, record.start + 1)
                    if index == len(intervals) or intervals[index][0] >= record.start + len(record.ref):
                        counts[caller + '_outside_targets'] += 1
                        continue
                    population = record.info.get('ONCOSEQ_REVIEW_POP_STATUS')
                    if population == 'excluded_common':
                        counts[caller + '_excluded_common'] += 1
                        continue
                    if population not in ('retained_rare', 'retained_frequency_unknown', 'retained_whitelist_rescue'):
                        raise ValueError('Unknown population eligibility status')
                    passing = list(record.filter) == ['PASS']
                    value = metrics(record, sample)
                    eligible = passing and value['DP'] is not None and value['DP'] >= 10
                    value.update(POP_AF=scalar(record.info.get('ONCOSEQ_REVIEW_POP_AF')), POP_STATUS=population,
                                 annotation={name: record.info[name] for name in ('CSQ', 'ONCOSEQ_REVIEW_CLINVAR', 'ONCOSEQ_REVIEW_COSMIC', 'ONCOSEQ_REVIEW_COSMIC_BLOOD') if name in record.info})
                    counts[caller + '_pass_records'] += int(passing)
                    counts[caller + '_eligible_records'] += int(eligible)
                    db.execute('INSERT INTO records VALUES (?,?,?,?,?,?,?,?,?,?)',
                               (order[record.contig], record.contig, record.pos, record.ref, record.alts[0], caller,
                                passing, eligible, str(record).strip(), json.dumps(value, allow_nan=False)))
            db.commit()
        db.execute('CREATE INDEX allele_key ON records(chrom,pos,ref,alt)')
        query = 'SELECT chrom,pos,ref,alt FROM records GROUP BY chrom_order,chrom,pos,ref,alt HAVING MAX(eligible)=1 ORDER BY chrom_order,pos,ref,alt'
        with pysam.VariantFile(target, 'wz', header=header) as writer:
            for chrom, pos, ref, alt in db.execute(query):
                rows = list(db.execute('SELECT caller,passing,eligible,record,metrics FROM records WHERE chrom=? AND pos=? AND ref=? AND alt=?', (chrom, pos, ref, alt)))
                evidence = {caller: [(passing, eligible, text, json.loads(value)) for c, passing, eligible, text, value in rows if c == caller]
                            for caller in CALLERS if any(row[0] == caller for row in rows)}
                passing_callers = [c for c in evidence if any(p for p, _, _, _ in evidence[c])]
                eligible_callers = [c for c in evidence if any(e for _, e, _, _ in evidence[c])]
                primary = eligible_callers[0]
                chosen = {c: sorted(values, key=lambda v: (v[1], v[0], v[3]['QUAL'] if v[3]['QUAL'] is not None else -math.inf, v[2]), reverse=True)[0][3]
                          for c, values in evidence.items()}
                allele_id = hashlib.sha256(json.dumps([chrom, pos, ref, alt], separators=(',', ':')).encode()).hexdigest()[:24]
                record = writer.new_record(contig=chrom, start=pos - 1, alleles=(ref, alt), id=allele_id, qual=chosen[primary]['QUAL'])
                record.filter.add('PASS')
                record.info['CALLERS'] = tuple(evidence)
                record.info['PASS_CALLERS'] = tuple(passing_callers)
                record.info['ELIGIBLE_CALLERS'] = tuple(eligible_callers)
                record.info['PRIMARY_CALLER'] = primary
                record.info['POP_STATUS'] = chosen[primary]['POP_STATUS']
                if chosen[primary]['POP_AF'] is not None:
                    record.info['POP_AF'] = chosen[primary]['POP_AF']
                for name, value in chosen[primary]['annotation'].items():
                    record.info[name] = value
                genotypes = set()
                for _, passing, _, _, value in rows:
                    genotype = json.loads(value)['GT']
                    if passing and genotype:
                        alleles = genotype.replace('|', '/').split('/')
                        if '.' not in alleles:
                            genotypes.add(tuple(sorted(alleles)))
                if len(genotypes) > 1:
                    record.info['GT_DISCORDANT'] = True
                dest = record.samples[sample]
                for field in ('GT', 'DP', 'AD', 'AF', 'GQ'):
                    value = chosen[primary][field]
                    if value is None:
                        continue
                    if field == 'GT':
                        dest['GT'] = tuple(None if x == '.' else int(x) for x in value.replace('|', '/').split('/'))
                        dest.phased = '|' in value
                    elif field == 'GQ':
                        if value == int(value):
                            dest[field] = int(value)
                    else:
                        dest[field] = value
                for caller, values in evidence.items():
                    tag = CALLERS[caller]
                    record.info[tag + '_FILTER'] = tuple(sorted({f for _, _, text, _ in values for f in text.split('\t')[6].split(';')}))
                    record.info[tag + '_RECORDS'] = encoded(sorted({text for _, _, text, _ in values}))
                    for field in ('GT', 'DP', 'AD', 'AF', 'GQ', 'QUAL'):
                        value = chosen[caller][field]
                        if value is not None:
                            dest[tag + '_' + field] = value
                writer.write(record)
                counts['union_alleles'] += 1
        pysam.tabix_index(str(target), preset='vcf', force=True)
    finally:
        db.close()
        database.unlink(missing_ok=True)
    audit = dict(schema_version=1, sample=sample, callers=sorted(c for c, _ in inputs),
                 selection='Exact-target overlap; existing population eligibility; at least one native PASS with DP >=10',
                 targets_sha256=hashlib.sha256(Path(targets).read_bytes()).hexdigest(), minimum_depth=10, population_cutoff=0.01,
                 primary_caller_order=list(CALLERS), standard_fields='Copied from PRIMARY_CALLER; never pooled',
                 counts=dict(counts, union_alleles=counts['union_alleles']))
    target.with_name(target.name.removesuffix('.vcf.gz') + '.json').write_text(json.dumps(audit, indent=2) + '\n')
    return audit


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sample', required=True)
    parser.add_argument('--review-dir', required=True)
    parser.add_argument('--fai', required=True)
    parser.add_argument('--targets', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    review = Path(args.review_dir) / 'review.json'
    data = json.loads(review.read_text()) if review.exists() else None
    expected = [name.split(':')[1] for name, status in data.get('statuses', {}).items()
                if name.startswith('small:') and status == 'completed'] if data and 'statuses' in data else None
    if data and data.get('sample') != args.sample:
        raise ValueError('Review sample mismatch')
    audit = export(args.sample, args.review_dir, args.fai, args.targets, args.output, expected)
    if review.exists():
        data['small_variant_union'] = audit
        review.write_text(json.dumps(data, indent=2, allow_nan=False) + '\n')
