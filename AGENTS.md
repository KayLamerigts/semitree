# Kaytree

Automatically build a complete ancestral family tree where every fact (birth, marriage, death - with date and place) is grounded in a source.

Uses the openarchieven.nl API to iteratively gather and verify information. The tree is built from a reference person and expanded by discovering and verifying ancestors through historical records.

# Read all code

The code base is small enough to read all code once at the start. So do that every time you start a new session. You tend to skip this, so I am emphasizing this step. Find the code in `src/**/*.py`.

# Development`y

- Use `uv`:
  - `uv add <package>`
  - `uv run <script>`
- Tests colocated as `*_test.py` next to source files

# Test

Have debug trace on for test runs. First read all code.

- Small: `uv run python -m kaytree.cli data/init_converted "init:FF" --max-couples 1`
- Medium: `uv run python -m kaytree.cli data/init_converted "init:FF,init:MM,init:FM,init:MF" --max-couples 8`

## Timeouts

It is better to not set a timeout for test runs.
