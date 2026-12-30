# SPDX-License-Identifier: MIT
"""Product-ID → model profile table, and the support tier each model carries.

Adding a robot model is a one-row edit to `PROFILES` below, plus a
`CHANGELOG.md` line. The README table is generated from this file — run
`python tests/tools/check_docs.py --fix-model-table` and commit the result.
See `CONTRIBUTING.md` for the tier adjudication rule.

**Every model gets the full entity set.** A tier is a statement about how much
evidence we have, not a capability gate: it drives the device-registry name, a
diagnostics field, one setup log line, and a repair prompt — nothing else. Do
not add a `supported_platforms` column, however natural it looks beside
`evidence`; withholding entities from unverified models is a design this
project tried and rejected, because it would have withheld from the RVM 4
exactly the entities that turned out to work.

**Tiers are authored here, never derived at runtime.** Someone will propose
reading `productThingModelTemplateId` from the cloud and adjudicating the tier
from it — that is how the EXPECTED rows below were decided, after all. Don't:
the catalog our shipped `projectType` can see returns only four records, so the
data isn't there at runtime, and getting it would mean asserting another app's
identity to the vendor's backend from shipped code (`doc/PROTOCOL.md` §16.5).
Adjudication is a human reading evidence once, into a row.

**Lookup is by product ID, never by enum member name.** The cloud's product ID
is the stable identity; enum member names are the pinned library's, and it
mislabels one (`RCF5` for the ID Kärcher itself calls RCF3 — `doc/PROTOCOL.md`
§16.7). Keying on the ID means a patched fork that renames a member changes
nothing here.

Deliberately dependency-free: stdlib only, no `homeassistant`, no `karcher`,
and **no relative imports**. `tests/tools/check_docs.py` loads this file by
path with no venv and no package import, so any import of a sibling module
would drag in `__init__.py` and, with it, Home Assistant.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class SupportTier(StrEnum):
    """How much evidence we have that a model works. Not a capability gate."""

    MAINTAINER_VERIFIED = "maintainer_verified"
    COMMUNITY_VERIFIED = "community_verified"
    EXPECTED = "expected"
    UNCERTAIN = "uncertain"


@dataclass(frozen=True, slots=True)
class ModelProfile:
    """One robot model, keyed by the cloud's product ID."""

    product_id: str
    """Decimal string, exactly as the cloud reports it. The stable identity."""

    member_name: str
    """Enum member name used when the pinned library does not know this ID.

    Its own field rather than a mangling of `display_name`, because enum member
    names must be valid identifiers and "RVM 4 Comfort" is not. Deriving one by
    stripping spaces produces collisions no reviewer can see, and the failure
    mode is an ImportError inside a user's Home Assistant that ruff cannot catch.
    """

    display_name: str
    """Kärcher's own spelling, for the Home Assistant device registry."""

    tier: SupportTier

    evidence: str
    """One line, rendered into the README table. Say what backs the tier."""

    wind_levels: tuple[int, ...] | None = None
    """Wire value of silent, standard, medium, turbo, in that order, when it is
    not the RCV 5's 0-3. None means the RCV 5's numbering. See `_levels.py`."""

    water_levels: tuple[int, ...] | None = None
    """Wire value of low, medium, high, in that order. None means 0-2."""

    forces_map_upload: bool = False
    """Ask the robot for a fresh map upload on every refresh during a clean.

    The vendor's Indoor Robots app forces an upload every 5 s (`upload_by_maptype`,
    force 1), and the RVM 4 lets its cloud map go tens of seconds to minutes stale
    without it. True only where that request has run on hardware: the RVM 4 Comfort
    (issue #209). A wrong upload request cancelled every RVM 4 clean, so the other
    Indoor Robots models (RVC 3, RVF 7) wait for a report from an owner. Home Robots
    app models upload every ~10 s on their own and are never asked (doc/PROTOCOL.md
    §13.1)."""

    merges_history_by_pose_id: bool = False
    """Fill cur_path's gaps from the map's history_pose, matched by pose ID.

    True only where a capture shows pushes and history share one pose numbering:
    the RVM 4 Comfort (issue #209, test 5 — the exact ID matches within 0.014 m,
    its neighbours are 0.06 m or more away). Its firmware drops every mopping pose
    from cur_path, so the history is the only source of those points
    (doc/PROTOCOL.md §13.1)."""

    polls_wash_station: bool = False
    """Poll station_act and work_time along with the station fields, and the two
    tank states in a request of their own.

    All are pushed only on change, so without a poll a restart mid-drying leaves
    the station phase unknown for hours. True only where the wash station has
    reported them: the RVM 4 Comfort (issue #217); our tank request is not yet
    confirmed answered. Other models get them from pushes alone, so a robot that
    ignores the request costs no poll time."""


# The property-schema template every EXPECTED row below inherits from. RVM 4
# sits on it and is community-verified, which is the whole basis for expecting
# its co-tenants to work (doc/PROTOCOL.md §16.5).
COMMON_TEMPLATE = "1483728197182287872"

# RCV 5's own template. Worth naming explicitly because it is a SINGLETON:
# Kärcher's backend groups the RCV 5 with nothing, not even the RCV 3. So no
# model inherits EXPECTED from the maintainer-verified row — the EXPECTED rows
# below all inherit from the RVM 4 instead. This is the evidence that overturned
# an earlier design in which unverified models were shipped without entities.
RCV5_TEMPLATE = "1534049550200303616"

# RVF 7's template. Camera and voice over Agora; least likely to transfer.
RVF7_TEMPLATE = "1688471264069652480"

# RVF 7 suction is numbered 1-4, not the RCV 5's 0-3. Two independent sources: an
# RVF 7 Comfort reported "wind": 4 (GitHub issue #180), a level 0-3 cannot hold,
# and the vendor's Indoor Robots app lists silent..turbo as 1..4 for this model.
RVF7_WIND_LEVELS = (1, 2, 3, 4)

# RVF 7 water is numbered 1-3, not the RCV 5's 0-2. An owner set the highest water level
# in the vendor app and the robot reported water=3 (GitHub issue #264), which the 0-2 scale
# cannot hold; the vendor's Indoor Robots app also lists low..high as 1..3 for this model.
RVF7_WATER_LEVELS = (1, 2, 3)


PROFILES: tuple[ModelProfile, ...] = (
    ModelProfile(
        product_id="1540149850806333440",
        member_name="RCV5",
        display_name="RCV 5",
        tier=SupportTier.MAINTAINER_VERIFIED,
        evidence="Maintainer's own hardware; the HIL suite runs against it.",
    ),
    ModelProfile(
        product_id="1946123509838999552",
        member_name="RVM4",
        forces_map_upload=True,
        merges_history_by_pose_id=True,
        polls_wash_station=True,
        display_name="RVM 4 Comfort",
        tier=SupportTier.COMMUNITY_VERIFIED,
        evidence=(
            "Community report of working control on this exact product ID. "
            "Pairs through the Kärcher Indoor Robots app, same cloud endpoint."
        ),
    ),
    ModelProfile(
        product_id="1528986273083777024",
        member_name="RCV3",
        display_name="RCV 3",
        tier=SupportTier.COMMUNITY_VERIFIED,
        evidence=(
            "Community report of working control on this exact product ID (GitHub issue #217)."
        ),
    ),
    ModelProfile(
        product_id="1599715149861306368",
        member_name="RCF3",
        display_name="RCF 3",
        tier=SupportTier.COMMUNITY_VERIFIED,
        evidence=(
            "Community report of working control on this exact product ID (GitHub issue #124)."
        ),
    ),
    ModelProfile(
        product_id="1703609713493610496",
        member_name="RCV2",
        display_name="RCV 2",
        tier=SupportTier.EXPECTED,
        evidence=f"Shares property-schema template {COMMON_TEMPLATE} with the RVM 4.",
    ),
    ModelProfile(
        product_id="1946027907671224320",
        member_name="RVC3",
        display_name="RVC 3",
        tier=SupportTier.EXPECTED,
        evidence=f"Shares property-schema template {COMMON_TEMPLATE} with the RVM 4.",
    ),
    ModelProfile(
        product_id="1946028477060575232",
        member_name="RVC3_COMFORT",
        display_name="RVC 3 Comfort",
        tier=SupportTier.EXPECTED,
        evidence=f"Shares property-schema template {COMMON_TEMPLATE} with the RVM 4.",
    ),
    ModelProfile(
        product_id="1950097634462887936",
        member_name="RVF7",
        display_name="RVF 7",
        tier=SupportTier.UNCERTAIN,
        evidence=(
            f"Own property-schema template {RVF7_TEMPLATE}; adds camera and voice over Agora."
        ),
        wind_levels=RVF7_WIND_LEVELS,
        water_levels=RVF7_WATER_LEVELS,
    ),
    ModelProfile(
        product_id="1950097614355394560",
        member_name="RVF7_COMFORT",
        display_name="RVF 7 Comfort",
        tier=SupportTier.COMMUNITY_VERIFIED,
        evidence=(
            "Community report of working start/stop/dock control on this exact "
            "product ID (GitHub issue #180)."
        ),
        wind_levels=RVF7_WIND_LEVELS,
        water_levels=RVF7_WATER_LEVELS,
    ),
    ModelProfile(
        product_id="1670775876502392832",
        member_name="RCV3_JA",
        display_name="RCV 3 (JP)",
        tier=SupportTier.UNCERTAIN,
        evidence="Known from the vendor app only; absent from the live catalog, so no template.",
    ),
    ModelProfile(
        product_id="1670774796888543232",
        member_name="RCV5_JA",
        display_name="RCV 5 (JP)",
        tier=SupportTier.UNCERTAIN,
        evidence="Known from the vendor app only; absent from the live catalog, so no template.",
    ),
)

_BY_PRODUCT_ID: dict[str, ModelProfile] = {p.product_id: p for p in PROFILES}


def profile_for(product_id: str) -> ModelProfile | None:
    """The profile for a product ID, or None if the table does not list it."""
    return _BY_PRODUCT_ID.get(product_id)


def display_name(product_id: str) -> str:
    """Human-readable model for the device registry.

    Falls back to the raw product ID so an unlisted robot still registers
    honestly, rather than under some other model's name.
    """
    profile = _BY_PRODUCT_ID.get(product_id)
    return profile.display_name if profile else product_id


def tier_for(product_id: str) -> SupportTier | None:
    """Support tier, or None when the table does not list this product ID.

    Unlisted is a fifth state, deliberately not a fifth enum member: the ask is
    different. An UNCERTAIN model needs someone to say whether it works; an
    unlisted one needs its ID reported so it can be added at all.
    """
    profile = _BY_PRODUCT_ID.get(product_id)
    return profile.tier if profile else None


def repair_key_for_tier(tier: SupportTier | None) -> str | None:
    """Repair issue to raise for a tier, or None to stay silent.

    Both keys raise a WARNING, because Home Assistant has nothing gentler —
    `IssueSeverity` is CRITICAL/ERROR/WARNING only. The two prompts carry their
    "nothing is broken, we would just like to hear from you" tone in the
    description text instead, which is why they stay separate keys: an unlisted
    model needs its product ID reported so it can be added at all, an UNCERTAIN
    one needs someone to say whether it works.

    Silence on EXPECTED and both verified tiers is the load-bearing half.
    Firing on EXPECTED would prompt most new users and train them to dismiss
    repairs; firing on a verified tier is noise when a peer already confirmed
    the model works.

    Exhaustive over SupportTier on purpose, and there is deliberately no
    `case _`: adding a tier without deciding its repair behaviour then leaves an
    implicit fall-through, which `mypy --strict` (a blocking CI gate) reports as
    "Missing return statement" on this function. A catch-all would silence that
    and let the new tier default to silence unnoticed.
    """
    match tier:
        case None:
            return "model_support_unlisted"
        case SupportTier.UNCERTAIN:
            return "model_support_uncertain"
        case (
            SupportTier.MAINTAINER_VERIFIED | SupportTier.COMMUNITY_VERIFIED | SupportTier.EXPECTED
        ):
            return None


_TIER_LABELS: dict[SupportTier, str] = {
    SupportTier.MAINTAINER_VERIFIED: "✅ Maintainer-verified",
    SupportTier.COMMUNITY_VERIFIED: "✅ Community-verified",
    SupportTier.EXPECTED: "🟡 Expected to work",
    SupportTier.UNCERTAIN: "⚠️ Uncertain",
}

README_BEGIN = "<!-- BEGIN GENERATED: supported-models -->"
README_END = "<!-- END GENERATED: supported-models -->"


def render_readme_block() -> str:
    """The README's supported-models region, generated from PROFILES.

    Lives here rather than in the docs checker so the renderer ships with the
    table it renders; `tests/tools/check_docs.py` imports it by path.
    """
    lines = [
        README_BEGIN,
        "",
        "| Model | Product ID | Support | Why |",
        "|---|---|---|---|",
    ]
    lines += [
        f"| **{p.display_name}** | `{p.product_id}` | {_TIER_LABELS[p.tier]} | {p.evidence} |"
        for p in PROFILES
    ]
    lines += [
        "",
        "**Every model above gets the full entity set.** The support level says how much "
        "evidence we have that it works — it does not withhold features.",
        "",
        f"- {_TIER_LABELS[SupportTier.MAINTAINER_VERIFIED]} — the maintainer owns this robot "
        "and the hardware test suite runs against it.",
        f"- {_TIER_LABELS[SupportTier.COMMUNITY_VERIFIED]} — a user reported working control "
        "on this exact product ID.",
        f"- {_TIER_LABELS[SupportTier.EXPECTED]} — Kärcher's backend puts this model on the "
        "same property schema as a verified one, so its properties should behave the same. "
        "Untested.",
        f"- {_TIER_LABELS[SupportTier.UNCERTAIN]} — no shared-schema evidence either way. "
        "Setup works and every entity appears; individual values may be wrong.",
        "",
        "**A robot that is not listed at all still sets up** and gets the full entity set — "
        "it registers under its raw product ID. Home Assistant will show a notice under "
        "**Settings → System → Repairs** with that ID; please open an issue quoting it so "
        "the model can be added. Models marked uncertain above get a similar notice asking "
        "whether they work. Nothing is withheld either way, and both notices disappear once "
        "the model is settled.",
        "",
        README_END,
    ]
    return "\n".join(lines)
