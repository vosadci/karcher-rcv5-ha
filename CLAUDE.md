# CLAUDE.md

@AGENTS.md

`karcher_home_robots` — HA custom integration for Kärcher robot vacuums. Every model the
cloud returns gets the full entity set; the RCV 5 is the maintainer-verified reference the
protocol was reverse-engineered from. Support tiers live in `_model_profile.py`.

Read `ARCHITECTURE.md` before touching code. `doc/PROTOCOL.md` is authoritative on the wire format.

## HA patterns — standard vs. intentionally custom

The integration follows standard HA patterns everywhere they apply:
- `StateVacuumEntity` with `VacuumActivity` enum (not deprecated state strings)
- Battery: separate `SensorEntity` with `SensorDeviceClass.BATTERY` (not vacuum attribute)
- Charging: `BinarySensorEntity` with `BinarySensorDeviceClass.BATTERY_CHARGING`
- Consumables, area, time: `SensorEntityDescription`-based with standard device classes and units
- Config flow: standard `FlowResultType`, reauth support

**Custom patterns that must stay custom — do not "fix" these toward standard:**

| Pattern | Why custom is required |
|---|---|
| `disabled_options` attribute on `KarcherCleaningModeSelect` | `SelectEntity` has no per-option disable in HA; card reads this to grey out options |
| `_attr_options` stays static (all 3 modes always present) | HAMH snapshots `SupportedModes` once at startup; shrinking `options` dynamically would permanently hide modes in Apple Home after a restart with mop absent |
| `VacuumEntityFeature.STATE` in `_attr_supported_features` | Required for HAMH multi-room batching; `StateVacuumEntity` does not auto-set it; removing it (commit f4044cd) broke Apple Home multi-room selection |
| `app_segment_clean` via `async_send_command` | Roborock-compatible interface expected by HAMH Matter bridge for room-level commands; no standard vacuum platform command exists |
| `room_map` / `map_image_size` / `map_legend` in `extra_state_attributes` | Custom data for the Lovelace card canvas overlay and dynamic legend; no HA standard for room cell maps or per-map symbol summaries |

## Hard constraints

- **`adapter.py` is the only importer of `karcher`.** No other module touches the library. Enforced by `tests/tools/check_imports.py`.
- **Private-API access to `karcher-home` only inside `adapter.py`.** Each call site carries `# private-api: <reason>`. The allowlist is in `check_imports.py`; `ARCHITECTURE.md` documents it.
- **No `tls_insecure_set(True)` in our code.** The pinned `karcher-home` does call it for MQTT (`karcher/mqtt.py`) — disclosed in the README, not silently inherited. REST is fingerprint-pinned inside the library; a rotation raises `aiohttp.ServerFingerprintMismatch`, which currently escapes `adapter.py`'s mapping unmapped. Surfacing that as a `repair` is intent, not yet built — `doc/LIBRARY.md` trigger 1.
- **Blocking library I/O through the executor only inside `adapter.py`.** Everything above is async end-to-end. Exception: pure CPU-bound map work (`map_render` helpers) runs in the executor from `image.py` and `coordinator._refresh_map`.
- **paho-mqtt callbacks re-enter the loop only via `loop.call_soon_threadsafe`.** The adapter owns this bridge; no other layer knows paho exists.
- **No `homeassistant.*` imports in `adapter.py` at runtime.** `TYPE_CHECKING` annotations only.
- **No credential, token, SN, or MQTT payload above DEBUG log level.**
- **No `quality_scale` beyond what's implemented.** Current value is in `manifest.json`.

## Development commands

```bash
make install      # pip install -e .[test,dev]
make test         # pytest tests/ -v
make test-cov     # pytest with coverage
make lint         # ruff check + ruff format --check  ⚠ broken — use direct invocation below
make type         # mypy --strict custom_components/karcher_home_robots  ⚠ broken — use direct invocation below
make import-graph # check_imports.py — boundary enforcement
make check        # lint + type + test-cov + coverage-gate + import-graph
make precommit    # run all pre-commit hooks
```

Single test: `python -m pytest tests/unit/test_state_derivation.py::test_idle -v`

`asyncio_mode = auto` in `pyproject.toml` (`[tool.pytest.ini_options]`) — no `@pytest.mark.asyncio` needed.

`mypy --strict` is a blocking CI gate.

### Frontend (Lovelace card)

The card (`custom_components/karcher_home_robots/www/karcher-vacuum-card.js`) has its
OWN toolchain — npm + vitest + eslint, separate from the Python venv above. Both are
CI gates (`ci.yml` `frontend` job). No build step: the card is served raw; vendored
Lit (`custom_components/karcher_home_robots/www/lit-core.js`).

**Always bump `VERSION` on ANY change under `www/`** (`www/card/constants.js`). The card
resource is registered versionless behind an HA service-worker cache, so an unbumped card
gets served stale; the console `VERSION` banner is the definitive "is my code live?"
check. A shell test pins the string (`tests/frontend/karcher-vacuum-card-shell.test.js`,
"renders the debug footer") — update it in the same change.

```bash
make front-install   # npm ci  (once)
make front           # npm run check  → eslint + vitest  (mirrors CI)
npm run check        # same, without make
npm test             # vitest run only
npm run lint         # eslint only
npm run test:watch   # vitest watch mode
```

`make front` is intentionally NOT part of `make check` (backend-only work needs no
node). Single test: `npx vitest run tests/frontend/karcher-button-row.test.js`.
Tests run under `happy-dom` (the card imports Lit, which touches `document` at load);
this covers DOM/text but NOT canvas paint, layout, or the `adoptStyles`/relative-import
failure classes — those stay in-HA-verified.

## Refactoring a state cluster out of the coordinator

`coordinator.py` holds clusters of interacting mutable state whose invariants live only in
prose comments (path projection, outage tracking). Extracting one into an owned object —
as `_room_names.py` did — needs a behavioural safety net built *first*. The coordinator's
state-machine tests were white-box (asserting `coord._some_field`), so they pinned the
structure rather than the behaviour and could not guard the extraction they were meant to.

Order that works:

1. Enumerate the scenarios the current tests pin.
2. Rewrite them to assert through the public surface (issue registry, entity state,
   coordinator `data`) — never a private field.
3. Confirm green against **unmodified** code.
4. Confirm they **fail** against deliberate mutants, one per rule. A suite that passes both
   ways is not a safety net.
5. Only then extract, and re-run.

This applies to state-cluster extraction, not to ordinary changes.

**Vacuous tests are the specific hazard.** Python lets a test assign any attribute, so
`coord._known_room_names = {...}` followed by `assert coord._known_room_names == {...}`
keeps passing after the real field moves into a helper — it now sets and reads a stray
attribute, testing nothing. Any test that both arms and asserts the same private name is
suspect. Step 4 catches these; `pytest` alone never will.

## Repository layout

```
custom_components/karcher_home_robots/   — integration package
  adapter.py         — only importer of karcher
  _account_registry.py — shared adapter per cloud account (refcounted)
  coordinator.py     — state ownership, push/poll reconciliation
  state.py           — VacuumState + derive_vacuum_state (pure)
  entity.py          — shared base
  vacuum.py, sensor.py, binary_sensor.py, select.py, config_flow.py
  button.py, number.py, switch.py — consumable resets, per-room order/custom
  exceptions.py      — ClientError hierarchy
  _types.py          — integration-owned DTOs
  const.py           — HA-facing constants only
  diagnostics.py     — redacted diagnostics dump (Phase 4)
  image.py           — KarcherMapImage entity (ImageEntity), live floor plan PNG
  map_data.py        — DTOs: MapSnapshot, MapGrid, Pose, RoomInfo, RoomChain
  map_parser.py      — pure parser: Map.data protobuf dict → MapSnapshot
  map_render.py      — numpy + Pillow renderer + derive_map_state; pure, runs in executor
  www/                — Lovelace card (karcher-vacuum-card.js), vendored Lit, served
                         raw as a static path; own npm/vitest/eslint toolchain

tests/
  tools/check_imports.py   — import-boundary enforcement (keep this)
  tools/coverage_gate.py   — phase-graduated coverage gate (keep this)
  unit/, contract/, integration/, hardware/, fixtures/

doc/               — protocol reverse-engineering reference
ARCHITECTURE.md    — module map, layer rules, error taxonomy, workarounds
CHANGELOG.md       — version history (shown in HACS)
```

## Collaboration rules

- **Never commit or push without explicit permission.** Wait for an explicit instruction each time.
- **Never commit to `main`. All work happens on a branch.** Before any commit, check the current branch (`git branch --show-current`); if it is `main`, create/switch to a branch first — even mid-task, since the working branch can change between turns.
- After any change to the integration package, remind the user to deploy to their HA instance (`scp` + restart) if that's how they iterate. Do not `scp` or restart automatically.
- After significant protocol discoveries, update `doc/PROTOCOL.md` with exact commands, topics, payloads, and capture date.

## Writing CHANGELOG.md entries

`CHANGELOG.md` renders in HACS — it is **user-facing, not a commit log**. Keep it terse.

- One line per change, describing the user-visible effect (`Added` / `Changed` / `Fixed` / …).
  Exactly one block per group under `[Unreleased]` — append to the existing group, never add a
  second `### Added`.
- **Omit internal-only work**: pure refactors, test/CI-only changes, doc-only edits, per-version
  card `VERSION` bumps, and library/mechanism plumbing already implied by a user-visible feature.
  Git history and `doc/` hold that detail.
- Fold related changes into one line (e.g. all per-room preference entities → a single entry).
- No engineering narration (byte ranges, protocol internals, reverse-engineering findings).
- Leave the closed `Phase N` sections alone — historical record.

## Secrets and sensitive paths — never commit

| Item | Location |
|---|---|
| MQTT test certs | `~/src/karcher-research/private/certs/` (location of the old `../karcher-mqtt-certs/` unconfirmed) |
| Kärcher APKs | `~/src/karcher-research/apps/` |
| Firmware images (~105 MB `.img`) | `~/src/karcher-research/firmware/<model>/<version>/` — outside the repo. `*.img` is also gitignored, guarding against a copy landing in the working tree |
| jadx / blutter output | `~/src/karcher-research/derived/apps/` |
| Robot dumps, captures, security notes | `~/src/karcher-research/{dumps,evidence,private}/` |
| Research passwords | Not committed anywhere, including `doc/` — redacted from all findings |

Pre-commit secret scan blocks the research passwords. The 3iRobotix CA cert and `iot_dev.p12` were extracted from the APK during the investigation and are not committed anywhere — `karcher-home` does not ship them either (the installed package contains no non-`.py` files). Extraction procedure: `doc/INVESTIGATION.md`.

## Agents

None — specialist review is handled by `/review` (a skill, not an agent).

## Skills

| Skill | Invocation | Purpose |
|---|---|---|
| `/review`      | Manual | Change review (diff-scoped): layering, HA patterns, security posture |
| `/deep-review` | Manual | Whole-tree adversarial production-readiness pass: reliability, state invariants, test quality, drift guards |
| `/docs-check`  | Manual | Documentation freshness and consistency check |

## Agent skills

Configuration for Matt Pocock's engineering skills. See `docs/agents/`.

### Issue tracker

Issues and specs live as markdown files under `.scratch/<feature>/` in this repo. See `docs/agents/issue-tracker.md`.

### Triage labels

The five canonical triage roles, each label string equal to its name. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: one root `GLOSSARY.md`; architectural decisions live in `ARCHITECTURE.md` (the retired `docs/adr/` tree is not recreated). See `docs/agents/domain.md`.
