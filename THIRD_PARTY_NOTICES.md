# Third-Party Notices, Provenance, and Scientific Citations

ResistAI is an independent computational biology application for exploring precomputed antimicrobial resistance (AMR) outputs. ResistAI's original Python code is licensed under the MIT License ([LICENSE](LICENSE)); upstream tools, databases, and statistical methods retain their own licenses and citations below.

---

## 1. Upstream AMR Tools & Datasets

### NCBI AMRFinderPlus (`ncbi/amr`)
* **Repository**: https://github.com/ncbi/amr (inspected v4.2.7)
* **License / Status**: **Public Domain Notice** (U.S. Government Work).
* **Bundled Reference Samples (`data/published/`)**: `amrfinder_test_dna.tsv`, `amrfinder_test_both.tsv`, `amrfinder_test_prot.tsv`, `amrfinder_test_disrupt.tsv`, `amrfinder_test_dna_mut_all.tsv` (tagged `Published Reference`).
* **Citations**:
  * Feldgarden M, Brover V, Haft DH, et al. Validating the AMRFinder tool and resistance gene database by using antimicrobial resistance genotype-phenotype correlations in a collection of isolates. *Antimicrob Agents Chemother*. 2019;63(11):e00483-19. PMID: 31427293.
  * Feldgarden M, Brover V, Gonzalez-Escalona N, et al. AMRFinderPlus and the Reference Gene Catalog facilitate examination of the genomic links among antimicrobial resistance, stress response, and virulence. *Sci Rep*. 2021;11(1):12728. doi: `10.1038/s41598-021-91456-0`. PMID: 34135355.

### CARD & Resistance Gene Identifier (`arpcard/rgi`)
* **Repository**: https://github.com/arpcard/rgi | **Website**: https://card.mcmaster.ca/
* **License / Terms of Use**: Copyright © McMaster University. Free reproduction is limited to personal and public non-commercial, research, or academic use by individuals at academic institutions only, unmodified ("as is"), with attribution. Commercial or non-academic use requires written permission (`milodsk@mcmaster.ca`).
* **Boundary**: ResistAI implements original clean-room parsers (`src/parsers/rgi_parser.py`) for user-supplied RGI outputs and does **not** copy or redistribute RGI code or CARD databases.
* **Citations**:
  * Alcock BP, Huynh W, Chalil R, et al. CARD 2023: expanded curation, support for machine learning, and resistome prediction at the Comprehensive Antibiotic Resistance Database. *Nucleic Acids Res*. 2023;51(D1):D690–D699. doi: `10.1093/nar/gkac920`. PMID: 36263822.
  * Wlodarski MA, Lau TTY, Alcock BP, et al. CARD k-mers: Unmasking the pathogen hosts and genomic contexts of antimicrobial resistance genes in metagenomic sequences. *bioRxiv*. 2025. doi: `10.1101/2025.09.15.676352`.

### Synthetic Demonstration Cohort (`data/demo/synthetic_amr_cohort.csv`)
* **Provenance**: `Synthetic Demonstration` (`seed=42`, software testing/demo only; not biological evidence).

---

## 2. Statistical & Visualization Libraries / Methods

* **Jaccard Similarity**: Jaccard P (1912). The distribution of the flora in the alpine zone. *New Phytologist*, 11(2):37–50. doi: `10.1111/j.1469-8137.1912.tb05611.x`.
* **Phi Correlation ($\phi$)**: Yule GU (1912). On the methods of measuring association between two attributes. *J R Stat Soc*, 75(6):579–652.
* **Fisher's Exact Test**: Fisher RA (1922). On the interpretation of $\chi^2$ from contingency tables, and the calculation of P. *J R Stat Soc*, 85(1):87–94.
* **Benjamini–Hochberg FDR**: Benjamini Y, Hochberg Y (1995). Controlling the false discovery rate: a practical and powerful approach to multiple testing. *J R Stat Soc B*, 57(1):289–300.
* **NetworkX**: Hagberg AA, Schult DA, Swart PJ (2008). Exploring network structure, dynamics, and function using NetworkX. *Proceedings of the 7th Python in Science Conference (SciPy)*, pp. 11–15.
* **Plotly**: Plotly Technologies Inc. Collaborative data science. https://plotly.com/python/ (MIT License).
* **Matplotlib / OpenPyXL / Pandas / NumPy / SciPy / Streamlit / Biopython**: Open-source scientific Python ecosystem libraries used under their respective permissive licenses.
