"""Synthetic PGx interpretation and source-separation regressions."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'bin/review'))
from pharmacogenomics import enrich, summarize


def fixture():
    return dict(matcherMetadata=dict(sampleId='SYNTHETIC'), geneReports={
        'TPMT': dict(sourceDiplotypes=[dict(label='Synthetic A/B', phenotypes=['Intermediate Metabolizer']),
                                      dict(label='Synthetic A/C', phenotypes=['Intermediate Metabolizer'])],
                     variants=[dict(call='A/G'), dict(call=None)], callSource='MATCHER',
                     messages=[dict(message='Synthetic missing-position warning')],
                     alleleDefinitionVersion='synthetic-v1'),
        'NUDT15': dict(sourceDiplotypes=[dict(label='Unknown/Unknown', phenotypes=['No Result'])], variants=[dict(call=None)]),
        'CYP2C19': dict(sourceDiplotypes=[dict(label='Synthetic A/A', phenotypes=['Normal Metabolizer']),
                                         dict(label='Synthetic A/B', phenotypes=['Intermediate Metabolizer'])], variants=[dict(call='A/G')]),
    })


class PharmacogenomicsTests(unittest.TestCase):
    def test_missing_calls_ambiguity_and_nasvar_remain_distinct(self):
        native = dict(version='synthetic-v1', snv=dict(genes={
            'NUDT15': dict(genotype='Synthetic A/A', coverage=40, mutations={}),
            'TPMT': dict(genotype='Synthetic A/C', coverage=30, mutations={'Synthetic change': '0.45'}, aa_changes=['Synthetic protein change'])}))
        result = summarize(fixture(), native)
        rows = {r['gene']: r for r in result['pharmcat']}
        self.assertEqual(rows['TPMT']['candidate_count'], 2)
        self.assertEqual(rows['TPMT']['interpretation'], 'Phenotype-consistent; genotype ambiguous')
        self.assertEqual(rows['TPMT']['missing_positions'], 1)
        self.assertEqual(rows['NUDT15']['interpretation'], 'No PharmCAT finding reported; assessment incomplete')
        self.assertEqual(rows['CYP2C19']['interpretation'], 'Ambiguous phenotype')
        self.assertEqual(result['observed_positions'], 2)
        self.assertEqual(result['expected_positions'], 4)
        self.assertEqual(result['nasvar'][1]['genotype'], 'Synthetic A/A')
        self.assertEqual(result['nasvar'][0]['mutations'][0]['native_fraction'], '0.45')
        self.assertNotIn('phenotypes', result['nasvar'][1])

    def test_optional_sources_and_sample_validation(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            data = dict(sample='SYNTHETIC', nasvar={})
            enrich(data, root)
            self.assertFalse(data['pharmacogenomics']['pharmcat_available'])
            self.assertEqual(data['pharmacogenomics']['nasvar'], [])
            (root / 'pharmcat.phenotype.json').write_text(json.dumps(fixture()))
            (root / 'pharmcat.report-name.txt').write_text('SYNTHETIC_snp_vep_pharmcat.pharmcat.report.html')
            enrich(data, root)
            self.assertTrue(data['pharmacogenomics']['pharmcat_available'])
            self.assertEqual(data['pharmacogenomics']['report_href'], '../variants/pharmcat/SYNTHETIC_snp_vep_pharmcat.pharmcat.report.html')
            raw = fixture();raw['matcherMetadata']['sampleId'] = 'SYNTHETIC_OTHER'
            (root / 'pharmcat.phenotype.json').write_text(json.dumps(raw))
            with self.assertRaisesRegex(ValueError, 'sample mismatch'):
                enrich(data, root)

    def test_large_candidate_lists_are_explicitly_truncated(self):
        raw = fixture()
        raw['geneReports']['TPMT']['sourceDiplotypes'] = [dict(label=f'Synthetic {i}', phenotypes=['Intermediate Metabolizer']) for i in range(100)]
        row = summarize(raw, {})['pharmcat'][0]
        self.assertEqual(row['candidate_count'], 100)
        self.assertEqual(len(row['candidates']), 6)
