# Coding standards

Read during **review**, not implementation. The `/code-review` Standards axis
loads this file; its job is the judgement calls a linter cannot make. Mechanical
rules belong in the checks listed below, not here — if a rule can be a check,
make it one (that is what `/retro` decides).

This file does not restate the architecture. The layer rules and hard
constraints live in [ARCHITECTURE.md](ARCHITECTURE.md) and [CLAUDE.md](CLAUDE.md);
contributor workflow lives in [CONTRIBUTING.md](CONTRIBUTING.md). Read those too —
they are part of the standard.

## Already enforced by checks — do not re-flag

A reviewer spends no effort on these. A deterministic guardrail owns each one,
and a finding here is noise:

- **Lint and format** — `ruff check` + `ruff format` (includes bare-`except`, E722).
- **Types** — `mypy --strict` (blocking CI gate).
- **Layering** — `tests/tools/check_imports.py` (`karcher` imported only in
  `adapter.py`; private-API allowlist; no `homeassistant.*` in `adapter.py`).
- **Secrets** — detect-secrets + the forbidden-strings hook (no credentials,
  tokens, or known passwords anywhere in the tree).
- **Debug leftovers** — the no-debug-warnings hook (arrow-marker log strings).
- **Docs integrity** — `tests/tools/check_docs.py --strict` (broken links, stale
  generated model table, unindexed `doc/` file, minimum-HA-version drift).
- **Coverage** — `tests/tools/coverage_gate.py`.

## Judgement calls to enforce

These need a human (or a review agent) because no check can hold them.

### Do not "fix" the intentionally-custom HA patterns toward standard

`CLAUDE.md` lists patterns that *look* non-standard and must stay that way —
`disabled_options` on the cleaning-mode select, the static `_attr_options`,
`VacuumEntityFeature.STATE`, `app_segment_clean` via `async_send_command`, and
the custom map keys in `extra_state_attributes`. Each is load-bearing for
HA-Matter-Hub / Apple Home, and each has a "why" in that table. A change that
"standardises" one of them is a **defect**, not a cleanup. Flag the change, not
the pattern.

### The card `VERSION` bump is on the reviewer, not a check

Any change under `www/` must bump `VERSION` in `www/card/constants.js` (CLAUDE.md
says why — the card is served behind an HA cache). No deterministic gate enforces
this: the shell test only pins the `VERSION` string it expects in the rendered
footer, so an edit that forgets to bump passes green. When a diff touches `www/`,
check that `VERSION` moved and that the shell test's pinned string moved with it.

### Test quality over coverage

Coverage passing is not the bar. Two repo-specific failure modes, both from
`CONTRIBUTING.md`:

- **Independent oracle.** A test that compares a result to the same data that
  produced it (iterating `PROFILES` and asserting against `PROFILES`) proves
  nothing. Valid oracles: the merged `Product` enum, the full adapter path, the
  README on disk, Python's own rules, or a deliberately-duplicated literal.
- **Assert through the public surface.** A test that both sets and reads the
  same private attribute keeps passing after the field moves — it silently tests
  a stray name. Go through coordinator `data`, entity state, or the issue
  registry. (See CLAUDE.md, "Refactoring a state cluster," for why.)

The test for both: break the code on purpose and confirm the test fails. One
that passes either way protects nothing.

### Claim the weakest support tier the evidence supports

A new `_model_profile.py` row states a tier (`CONTRIBUTING.md`, "Support tiers").
`EXPECTED` is a claim about Kärcher's schema; `COMMUNITY_VERIFIED` is a claim the
robot was used. Prefer the weaker, truer one. The `evidence` line is read by a
stranger deciding whether to trust the entry — it must say what actually backs
the tier.

### Separate verified fact from inference

This repo's protocol work lives or dies on this (it is also the maintainer's
standing preference). In `doc/PROTOCOL.md` and in code comments that justify a
workaround, a claim must carry how it is known — device-verified with a capture
date, APK-verified with the file, or explicitly **inferred** / not-yet-confirmed.
A confident assertion with no such basis is a finding. Do not let a plausible
guess read as a confirmed fact.

### No sensitive data above DEBUG

Credentials, tokens, serial numbers, and MQTT payloads never appear in a log at
INFO or above. The no-debug-warnings hook catches arrow markers, not log levels,
so this one is on the reviewer: check the level on any log line that touches
those values.

### Match the surrounding style

Small, focused functions; early returns over nested conditionals; real error
handling, never a silent swallow; no comment or docstring that only restates the
code. When in doubt, match the file you are editing rather than introduce a new
shape.
