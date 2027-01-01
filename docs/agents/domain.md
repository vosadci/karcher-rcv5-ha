# Domain Docs

How the engineering skills should consume this repo's domain documentation when exploring the codebase.

This repo is **single-context** and keeps its architectural decisions in one place: **`ARCHITECTURE.md`** at the root. It deliberately **retired its `docs/adr/` apparatus** — the earlier `spec/` and `adr/` sets were consolidated into `ARCHITECTURE.md`, which is now the source of truth (see `doc/README.md`). Do **not** recreate a `docs/adr/` tree, and do not add ADR files; record a new architectural decision by editing `ARCHITECTURE.md`.

## Before exploring, read these

- **`GLOSSARY.md`** at the repo root: the domain vocabulary.
- **`ARCHITECTURE.md`** at the repo root: the layer rules, error taxonomy, module responsibilities, and the recorded architectural decisions (the decision home — read the sections touching the area you're about to work in).
- **`CLAUDE.md`** at the repo root: the hard constraints and the "standard vs. intentionally custom HA patterns" table — decisions with their rationale that a change must not "fix" away.
- **`doc/`** (indexed in `doc/README.md`): protocol and investigation detail. `doc/PROTOCOL.md` is authoritative on the wire format.

If a file doesn't exist, **proceed silently**. Don't flag its absence or suggest creating it upfront. `/domain-modeling` (reached via `/grill-with-docs` and `/improve-codebase-architecture`) resolves terms into `GLOSSARY.md` lazily, and records architectural decisions into `ARCHITECTURE.md` — never into a new `docs/adr/` file.

## Use the glossary's vocabulary

When your output names a domain concept (in an issue title, a refactor proposal, a hypothesis, a test name), use the term as defined in `GLOSSARY.md`. Don't drift to synonyms the glossary explicitly avoids.

Wire-protocol field names and Home Assistant API identifiers keep their own spelling — a glossary `_Avoid_` entry governs prose, not code (see `GLOSSARY.md`'s intro).

If the concept you need isn't in the glossary yet, that's a signal: either you're inventing language the project doesn't use (reconsider) or there's a real gap (note it for `/domain-modeling`).

## Flag decision conflicts

If your output contradicts a decision recorded in `ARCHITECTURE.md` (or the custom-pattern table in `CLAUDE.md`), surface it explicitly rather than silently overriding:

> _Contradicts the adapter-boundary rule in ARCHITECTURE.md ("Hard rules"), but worth reopening because…_
