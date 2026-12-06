"""Unit tests for canonical schema normalization and provenance validation."""

import unittest

import pandas as pd

from src.schema import (
    CANONICAL_COLUMNS,
    ParserError,
    Provenance,
    coerce_provenance,
    normalize_dataframe,
)


class TestSchemaNormalization(unittest.TestCase):
    """Tests for src.schema."""

    def test_coerce_provenance_accepts_enum_and_strings(self) -> None:
        self.assertEqual(coerce_provenance(Provenance.PUBLISHED), Provenance.PUBLISHED)
        self.assertEqual(coerce_provenance("User Uploaded"), Provenance.UPLOADED)
        self.assertEqual(coerce_provenance("SYNTHETIC"), Provenance.SYNTHETIC)

    def test_coerce_provenance_rejects_invalid(self) -> None:
        with self.assertRaises(ParserError):
            coerce_provenance("Unknown Source")

    def test_normalize_dataframe_fills_missing_and_preserves_provenance(self) -> None:
        raw = pd.DataFrame(
            [
                {
                    "gene_symbol": "blaTEM-1",
                    "drug_class": "BETA-LACTAM",
                    "start": "101",
                    "stop": "NA",
                    "identity_pct": "99.5",
                    "coverage_pct": "invalid",
                }
            ]
        )
        norm = normalize_dataframe(
            raw,
            source_tool="TestTool",
            source_file="/tmp/example_isolate.tsv",
            provenance=Provenance.SYNTHETIC,
        )

        self.assertEqual(tuple(norm.columns), CANONICAL_COLUMNS)
        self.assertEqual(len(norm), 1)
        self.assertEqual(norm.loc[0, "sample_id"], "example_isolate")
        self.assertEqual(norm.loc[0, "source_file"], "example_isolate.tsv")
        self.assertEqual(norm.loc[0, "data_source_type"], "Synthetic Demonstration")
        self.assertEqual(norm.loc[0, "start"], 101)
        self.assertTrue(pd.isna(norm.loc[0, "stop"]))
        self.assertAlmostEqual(float(norm.loc[0, "identity_pct"]), 99.5)
        self.assertTrue(pd.isna(norm.loc[0, "coverage_pct"]))


if __name__ == "__main__":
    unittest.main()
