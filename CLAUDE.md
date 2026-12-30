# CLAUDE.md

Interview-prep wiki for Quant Researcher and Quant Developer roles. See README.md for layout.

## Commands
- Python: `uv sync`, `uv run pytest`, `uv run ruff check .`
- C++: `make -C code/cpp test`, `make -C code/cpp sanitize` (C++20, clang++, header-only code in `code/cpp`, one test executable per `code/cpp/test_*.cpp`); each `examples/<name>/cpp` has the same Makefile targets
- Code examples: `uv run python tools/check_code_blocks.py [path-filter]` runs every Python and C++ block in the
  notes and compares with the ```text output block after it. Run it after editing any example; outputs on the page
  must come from a real run.
- Links: `uv run python tools/check_links.py` (every relative link and #anchor must resolve; run after any rename or heading change)

## Conventions
- Notes are flat: `notes/<group>/<page>.md` (groups: 1-math, 2-markets,
  3-prediction-markets, 4-programming, 5-low-latency, 6-ml-ai, 7-interview). No topic subfolders.
  Deeper pages share the topic prefix (`rates.md`, `rates-sabr.md`). Figures go in `notes/<group>/img/`, figure and check code in `notes/<group>/scripts/`.
- The main README is the only index. Add every new page there; there are no group READMEs.
- Each page: H1 title, `[Back to the index](../../README.md#<group-anchor>)`, short intro, numbered
  sections, interview questions, glossary.
- One home per idea. If a topic is covered in depth on one page, other pages give a one-line summary
  and a link, never a second copy (tables, code or explanations).
- Each problem: statement, solution, key insight, common follow-ups.
- Reusable tested code lives in `code/python/quantprep` (tests in `code/python/tests`) or `code/cpp`.
  Complete worked-example systems (the matching engine) live in `examples/<name>/{cpp,python}`, one
  folder per example, listed in `examples/README.md`; pages show their code as `excerpt from` blocks
  that the code check matches word for word against the files.
  Every implementation gets a test that checks a known identity or closed form (e.g. put-call parity,
  MC vs analytic price), not just "runs without error". List new modules in `code/README.md`.
- When helping practice: give hints before full solutions unless asked; for brainteasers, ask for
  the user's answer first.
- Prefer numpy-vectorised Python; seed RNGs (`np.random.default_rng(seed)`) in tests.
