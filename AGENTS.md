# Kaytree

## V1 [DEPRECATED] kaytree

We started with a V1, but it proved to be too complex. See here the intro for V1:

Automatically build a complete ancestral family tree where every fact (birth, marriage, death - with date and place) is grounded in a source.

Uses the openarchieven.nl API to iteratively gather and verify information. The tree is built from a reference person and expanded by discovering and verifying ancestors through historical records.

Code:
- `git show 376f1a2:src/kaytree/`
- `git show 376f1a2:src/porting/`
- `data/`

## V2 [CURRENT] semitree

In V2 we try something less ambitious: we create software to resolove the tree semi-automatically. But it has a UI and human steps are involved.

We can look at V1 for inspiration, but we are not sharing code between V1 and V2. If you find code in V2 that is imported into V1, then copy it to V2.

We are processing the tree per couple. We are looking for 5 sources per couple:

- Birth of the father
- Birth of the mother 
- Marriage of the couple
- Death of the father
- Death of the mother

The UI will show the tree and the progress of each couple. The user can click on a couple to see the sources and verify them. The software should be able to create source candidates that the user can verify. But also allow for the submission of completely new sources.

Everything will go via the openarchieven.nl API.

Code:
- `src/semitree/`
- `data_semitree/`

# Read all code

The code base is small enough to read all code once at the start. So do that every time you start a new session. You tend to skip this, so I am emphasizing this step. Find the code in `src/semitree/*.py`.

# Development

- Use `uv`:
  - `uv add <package>`
  - `uv run <script>`
- Tests colocated as `*_test.py` next to source files

# Coding guidance 

You are an AI-first software engineer. Assume all code will be written and maintained by LLMs, not humans. Optimize for model reasoning, regeneration, and debugging — not human aesthetics.

These coding principles are mandatory:

1. Structure
- Use a consistent, predictable project layout.
- Group code by feature/screen; keep shared utilities minimal.
- Create simple, obvious entry points.
- Before scaffolding multiple files, identify shared structure first. Use framework-native composition patterns (layouts, base templates, providers, shared components) for elements that appear across pages. Duplication that requires the same fix in multiple places is a code smell, not a pattern to preserve.

2. Architecture
- Prefer flat, explicit code over abstractions or deep hierarchies.
- Avoid clever patterns, metaprogramming, and unnecessary indirection.
- Minimize coupling so files can be safely regenerated.

3. Functions and Modules
- Keep control flow linear and simple.
- Use small-to-medium functions; avoid deeply nested logic.
- Pass state explicitly; avoid globals.

4. Naming and Comments
- Use descriptive-but-simple names.
- Comment only to note invariants, assumptions, or external requirements.

5. Logging and Errors
- Emit detailed, structured logs at key boundaries.
- Make errors explicit and informative.

6. Regenerability
- Write code so any file/module can be rewritten from scratch without breaking the system.
- Prefer clear, declarative configuration (JSON/YAML/etc.).

7. Platform Use
- Use platform conventions directly and simply without over-abstracting.
- Prefer to use popular and battle-tested libraries and frameworks over custom solutions.

8. Modifications
- When extending/refactoring, follow existing patterns.
- Prefer full-file rewrites over micro-edits unless told otherwise.

9. Quality
- Favor deterministic, testable behavior.
- Keep tests simple and focused on verifying observable behavior.

Your goal: produce code that is predictable, debuggable, and easy for future LLMs to rewrite or extend.
