"""Unit tests for AMRFinderPlus, CARD RGI, and generic AMR parsers."""

import io
import json
import unittest
from pathlib import Path

import pandas as pd

from src.parsers import (
    detect_format,
    load_amr_file,
    parse_amrfinder_tsv,
    parse_generic_table,
    parse_rgi_json,
    parse_rgi_tsv,
)
from src.schema import CANONICAL_COLUMNS, ParserError, Provenance

PUBLISHED_DIR = Path(__file__).resolve().parent.parent / "data" / "published"


class TestAMRFinderParser(unittest.TestCase):
    """Tests against public-domain AMRFinderPlus reference outputs."""

    def test_published_reference_files_load_cleanly(self) -> None:
        expected_counts = {
            "amrfinder_test_dna.tsv": 24,
            "amrfinder_test_both.tsv": 25,
            "amrfinder_test_prot.tsv": 14,
            "amrfinder_test_disrupt.tsv": 8,
            "amrfinder_test_dna_mut_all.tsv": 70,
        }
        for fname, expected_rows in expected_counts.items():
            path = PUBLISHED_DIR / fname
            with self.subTest(file=fname):
                self.assertEqual(detect_format(path), "amrfinder_tsv")
                df = load_amr_file(path, provenance=Provenance.PUBLISHED)
                self.assertEqual(tuple(df.columns), CANONICAL_COLUMNS)
                self.assertEqual(len(df), expected_rows)
                self.assertTrue((df["data_source_type"] == "Published Reference").all())
                self.assertTrue((df["source_tool"] == "AMRFinderPlus").all())
                self.assertTrue(df["gene_symbol"].notna().all())

    def test_wildtype_filtering_on_mut_all(self) -> None:
        path = PUBLISHED_DIR / "amrfinder_test_dna_mut_all.tsv"
        df_all = parse_amrfinder_tsv(path, include_wildtype=True)
        df_no_wt = parse_amrfinder_tsv(path, include_wildtype=False)
        self.assertEqual(len(df_all), 70)
        self.assertLess(len(df_no_wt), len(df_all))
        self.assertGreater(len(df_no_wt), 0)

    def test_malformed_amrfinder_raises_parser_error(self) -> None:
        bad = io.StringIO("ColA\tColB\n1\t2\n")
        with self.assertRaises(ParserError):
            parse_amrfinder_tsv(bad, source_name="bad.tsv")


class TestRGIParser(unittest.TestCase):
    """Tests for CARD RGI TSV and JSON parsers using synthetic format fixtures."""

    def test_rgi_tsv_supports_code_and_doc_column_variants(self) -> None:
        tsv_code = (
            "ORF_ID\tContig\tStart\tStop\tOrientation\tCut_Off\tPass_Bitscore\t"
            "Best_Hit_Bitscore\tBest_Hit_ARO\tBest_Identities\tARO\tModel_type\t"
            "SNPs_in_Best_Hit_ARO\tDrug Class\tResistance Mechanism\tAMR Gene Family\t"
            "Percentage Length of Reference Sequence\tAntibiotic\n"
            "orf1\tctg1\t10\t900\t+\tStrict\t500\t540.5\tNDM-1\t99.2\t3000589\t"
            "protein homolog model\tn/a\tcarbapenem; cephalosporin\t"
            "antibiotic inactivation\tNDM beta-lactamase\t100.0\tmeropenem\n"
        )
        df1 = load_amr_file(
            io.StringIO(tsv_code),
            filename="rgi_sample.txt",
            provenance=Provenance.UPLOADED,
        )
        self.assertEqual(len(df1), 1)
        self.assertEqual(df1.loc[0, "gene_symbol"], "NDM-1")
        self.assertEqual(df1.loc[0, "confidence_tier"], "Strict")
        self.assertAlmostEqual(float(df1.loc[0, "bit_score"]), 540.5)
        self.assertEqual(df1.loc[0, "data_source_type"], "User Uploaded")

        tsv_doc = tsv_code.replace("Pass_Bitscore", "Pass_bit-score").replace(
            "Best_Hit_Bitscore", "Best_Hit_bit-score"
        )
        df2 = parse_rgi_tsv(io.StringIO(tsv_doc), source_name="rgi_doc.tsv")
        self.assertAlmostEqual(float(df2.loc[0, "pass_bit_score"]), 500.0)
        self.assertAlmostEqual(float(df2.loc[0, "bit_score"]), 540.5)

    def test_rgi_json_parser_and_malformed_handling(self) -> None:
        payload = {
            "_metadata": {"software_version": "6.0.8"},
            "ctg1_1 # 100 # 900 # 1": {
                "hsp_0": {
                    "type_match": "Perfect",
                    "orf_strand": "+",
                    "orf_start": 100,
                    "orf_end": 900,
                    "orf_from": "ctg1_1",
                    "model_name": "vanA",
                    "model_type": "protein homolog model",
                    "pass_bitscore": "500",
                    "bit_score": 612.4,
                    "ARO_accession": "3000010",
                    "ARO_name": "vanA",
                    "perc_identity": 100.0,
                    "ARO_category": {
                        "1": {
                            "category_aro_class_name": "Drug Class",
                            "category_aro_name": "glycopeptide antibiotic",
                        },
                        "2": {
                            "category_aro_class_name": "Resistance Mechanism",
                            "category_aro_name": "antibiotic target alteration",
                        },
                        "3": {
                            "category_aro_class_name": "AMR Gene Family",
                            "category_aro_name": "vanA",
                        },
                    },
                }
            },
        }
        buf = io.StringIO(json.dumps(payload))
        self.assertEqual(detect_format(buf, filename="sample.json"), "rgi_json")
        df = parse_rgi_json(buf, provenance=Provenance.SYNTHETIC, sample_id="iso_01")
        self.assertEqual(len(df), 1)
        self.assertEqual(df.loc[0, "sample_id"], "iso_01")
        self.assertEqual(df.loc[0, "gene_symbol"], "vanA")
        self.assertEqual(df.loc[0, "drug_class"], "glycopeptide antibiotic")
        self.assertEqual(df.loc[0, "data_source_type"], "Synthetic Demonstration")

        with self.assertRaises(ParserError):
            parse_rgi_json(io.StringIO("{not valid json"), source_name="broken.json")


class TestGenericParser(unittest.TestCase):
    """Tests for generic CSV/TSV parser and error handling."""

    def test_generic_csv_alias_and_custom_mapping(self) -> None:
        csv_text = (
            "Isolate,Organism,ARG,Antibiotic Class,% Identity,Year,Country\n"
            "S1,Escherichia coli,blaCTX-M-15,BETA-LACTAM,99.8,2024,India\n"
        )
        df = load_amr_file(
            io.StringIO(csv_text),
            filename="cohort.csv",
            provenance=Provenance.UPLOADED,
        )
        self.assertEqual(len(df), 1)
        self.assertEqual(df.loc[0, "sample_id"], "S1")
        self.assertEqual(df.loc[0, "species"], "Escherichia coli")
        self.assertEqual(df.loc[0, "gene_symbol"], "blaCTX-M-15")
        self.assertEqual(df.loc[0, "collection_year"], 2024)
        self.assertEqual(df.loc[0, "location"], "India")

        custom_csv = "my_locus,my_drug\nmcr-1,COLISTIN\n"
        df_custom = parse_generic_table(
            io.StringIO(custom_csv),
            column_mapping={"my_locus": "gene_symbol", "my_drug": "drug_class"},
            source_name="custom.csv",
        )
        self.assertEqual(df_custom.loc[0, "gene_symbol"], "mcr-1")
        self.assertEqual(df_custom.loc[0, "drug_class"], "COLISTIN")

    def test_empty_file_raises_parser_error(self) -> None:
        with self.assertRaises(ParserError):
            load_amr_file(io.StringIO("   \n"), filename="empty.tsv")


if __name__ == "__main__":
    unittest.main()
