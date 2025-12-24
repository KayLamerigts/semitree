# Kaytree

Automatically build a complete ancestral family tree where every fact (birth, marriage, death - with date and place) is grounded in a source.

Uses the openarchieven.nl API to iteratively gather and verify information. The tree is built from a reference person and expanded by discovering and verifying ancestors through historical records.

# Development

- Python 3.11+, uses `uv` (run `uv sync`)
- `make test` runs pytest
- Ruff for linting/formatting (line-length 120, double quotes)
- Tests colocated as `*_test.py` next to source files
