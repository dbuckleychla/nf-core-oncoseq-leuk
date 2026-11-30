# Pharmacogenomics report

The optional review report has a Pharmacogenomics tab summarizing existing PharmCAT and NASVAR outputs. The native analysis steps are unchanged; additional output channels carry their results to the report adapter.

The primary PharmCAT table highlights TPMT, NUDT15, DPYD and UGT1A1. Other genes are available in an expandable, searchable table. Each row preserves native phenotype labels, compatible diplotype candidates, candidate counts and the number of listed defining-position entries with genotype calls. Long candidate lists show six entries and the full candidate count; the original report retains complete details.

Missing or uninterpretable results are labeled **“No PharmCAT finding reported; assessment incomplete.”** This is a statement about the available output, not a tested negative. Missing genotype records are not imputed as reference. Multiple compatible diplotypes are distinguished from multiple possible phenotypes. The completeness counts are genotype-input evidence, not BAM depth or unique genomic-base coverage.

NASVAR's TPMT and NUDT15 genotype results appear in a separate table with native mutations, allele fractions, amino-acid changes and mean gene/locus depth. No pharmacogenetic phenotype is inferred from NASVAR, and its genotypes do not replace PharmCAT's missing calls. A gene-average depth does not establish that all defining positions were genotyped.

Native PharmCAT warnings, allele/phenotype definition releases and NASVAR's version are available in an expandable provenance section. A link opens the existing standalone PharmCAT prescribing report under `variants/pharmcat/`; the relative link requires retaining the run directory layout. The full report is not embedded because large ambiguous candidate sets can make it tens of megabytes.

Pipeline report generation receives the existing native phenotype JSON, matcher JSON and report HTML. These inputs remain in private review work storage; this addition does not publish parser intermediates or change native PharmCAT publication. Local rerendering can read the same artifacts directly from a completed results directory. If a source is absent, the tab explicitly reports unavailable/incomplete output and still displays the other source when present.

Synthetic regression tests cover missing data, phenotype/genotype ambiguity, large candidate sets, sample identity and preservation of NASVAR evidence. A local Nextflow report test exercises artifact transport into final HTML. Clinical demos remain in private runtime storage and are never repository fixtures.
