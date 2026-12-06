"""Parsers for AMR detection outputs and tabular datasets."""

from src.parsers.amrfinder_parser import parse_amrfinder_tsv
from src.parsers.detector import detect_format, load_amr_file
from src.parsers.generic_parser import parse_generic_table
from src.parsers.rgi_parser import parse_rgi_json, parse_rgi_tsv

__all__ = [
    "detect_format",
    "load_amr_file",
    "parse_amrfinder_tsv",
    "parse_rgi_tsv",
    "parse_rgi_json",
    "parse_generic_table",
]
