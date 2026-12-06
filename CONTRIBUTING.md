# Contributing to ResistAI

Thank you for your interest in contributing to **ResistAI**!

## Development Setup

1. Clone the repository and activate the `analysis` Conda environment:
   ```bash
   conda activate analysis
   ```
2. Run the full test suite before making changes:
   ```bash
   python -m pytest -q
   ```

## Guidelines

* **Clean-Room Implementation**: Do not copy restricted source code or databases (such as CARD/RGI databases or non-permissive scripts) into ResistAI.
* **Provenance Discipline**: Every dataset loader or parser must attach one of the canonical provenance labels (`Published Reference`, `User Uploaded`, `Synthetic Demonstration`).
* **Scientific Honesty**: Do not fabricate biological findings, epidemiological prevalence from single-fixture data, or clinical susceptibility conclusions.
* **Testing**: Add or update `pytest` unit tests under `tests/` for all new parsers, analytics, or export functions.
