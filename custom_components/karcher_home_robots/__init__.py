# SPDX-License-Identifier: MIT
"""Kärcher Home Robots integration entry point."""

from __future__ import annotations

import contextlib
import logging
import re
from pathlib import Path
from typing import TYPE_CHECKING

import probatio
from homeassistant.components.http import StaticPathConfig
from homeassistant.components.lovelace.const import LOVELACE_DATA
from homeassistant.components.lovelace.resources import ResourceStorageCollection
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    CONF_EMAIL,
    CONF_ID,
    CONF_PASSWORD,
    CONF_URL,
    EVENT_HOMEASSISTANT_STARTED,
    Platform,
)
from homeassistant.core import Event, HomeAssistant, ServiceCall
from homeassistant.exceptions import (
    ConfigEntryAuthFailed,
    ConfigEntryError,
    ConfigEntryNotReady,
    ServiceValidationError,
)
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers import device_registry as dr
from homeassistant.helpers import issue_registry as ir

from ._account_registry import get_or_create_adapter, release_adapter
from .config_flow import CONF_DEVICE_ID, CONF_REGION
from .const import DOMAIN
from .coordinator import KarcherCoordinator
from .exceptions import AuthError, PermanentError, TransientError

if TYPE_CHECKING:
    # Annotation only — the HA layer reaches the adapter through the registry and
    # the coordinator, never by importing it at runtime (ARCHITECTURE.md).
    from .adapter import KarcherAdapter

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLATFORMS: list[Platform] = [
    Platform.VACUUM,
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SWITCH,
    Platform.IMAGE,
]

_STATIC_PATH = "/karcher_home_robots/static"
_WWW_DIR = Path(__file__).parent / "www"
_CARD_FILE = _WWW_DIR / "card" / "constants.js"
_CARD_VERSION_RE = re.compile(r'const VERSION = "([^"]+)"')

# Config-entry schema versions. Current must match KarcherConfigFlow.VERSION.
_ENTRY_VERSION_CURRENT = 3
_ENTRY_VERSION_V2 = 2


_SERVICE_SET_ROOM_PREFERENCE = "set_room_preference"
_SERVICE_SET_ROOM_SELECTION = "set_room_selection"
_SERVICE_REFRESH_PREFERENCES = "refresh_preferences"

_SET_ROOM_PREFERENCE_SCHEMA = probatio.Schema(
    {
        probatio.Required("room_order"): probatio.All(cv.ensure_list, [probatio.Coerce(int)]),
        probatio.Optional("device_id"): cv.string,
    }
)

_SET_ROOM_SELECTION_SCHEMA = probatio.Schema(
    {
        probatio.Required("room_ids"): probatio.All(cv.ensure_list, [probatio.Coerce(int)]),
        probatio.Optional("device_id"): cv.string,
    }
)

_REFRESH_PREFERENCES_SCHEMA = probatio.Schema(
    {
        probatio.Optional("device_id"): cv.string,
    }
)


def _coordinator_for_call(
    hass: HomeAssistant, call: ServiceCall, room_ids: set[int]
) -> KarcherCoordinator:
    """Resolve the target coordinator for a service call.

    With device_id (HA device-registry id): that device's coordinator, always.
    Without: fall back to room-set matching, which is only unambiguous for a
    single robot — multiple matches raise so two robots with overlapping room
    IDs can never silently misroute a command.
    """
    loaded: list[tuple[ConfigEntry, KarcherCoordinator]] = []
    for entry in hass.config_entries.async_entries(DOMAIN):
        coordinator: KarcherCoordinator | None = getattr(entry, "runtime_data", None)
        if coordinator is not None:
            loaded.append((entry, coordinator))
    if not loaded:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="no_robot_loaded",
        )

    device_id: str | None = call.data.get("device_id")
    if device_id is not None:
        device = dr.async_get(hass).async_get(device_id)
        if device is None:
            raise ServiceValidationError(
                translation_domain=DOMAIN,
                translation_key="unknown_device",
                translation_placeholders={"device_id": device_id},
            )
        for entry, coordinator in loaded:
            if device.config_entry_id == entry.entry_id:
                return coordinator
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="device_not_loaded",
            translation_placeholders={"device_id": device_id},
        )

    matching = [
        coordinator
        for _, coordinator in loaded
        if not room_ids or room_ids.issubset({r.room_id for r in coordinator.rooms})
    ]
    if len(matching) == 1:
        return matching[0]
    if not matching:
        raise ServiceValidationError(
            translation_domain=DOMAIN,
            translation_key="no_robot_for_rooms",
        )
    raise ServiceValidationError(
        translation_domain=DOMAIN,
        translation_key="multiple_robots_for_rooms",
    )


def _register_services(hass: HomeAssistant) -> None:
    """Register integration-level services once, from async_setup."""

    async def handle_set_room_preference(call: ServiceCall) -> None:
        room_order: list[int] = call.data["room_order"]
        coordinator = _coordinator_for_call(hass, call, set(room_order))
        await coordinator.async_set_room_order(room_order)
        _LOGGER.debug("set_room_preference: sent order %s", room_order)

    async def handle_set_room_selection(call: ServiceCall) -> None:
        room_ids: list[int] = call.data["room_ids"]
        coordinator = _coordinator_for_call(hass, call, set(room_ids))
        coordinator.set_selected_room_ids(set(room_ids))
        _LOGGER.debug("set_room_selection: %s", sorted(set(room_ids)))

    async def handle_refresh_preferences(call: ServiceCall) -> None:
        coordinator = _coordinator_for_call(hass, call, set())
        await coordinator.async_refresh_preferences()
        _LOGGER.debug("refresh_preferences: forced preference refetch")

    hass.services.async_register(
        DOMAIN,
        _SERVICE_SET_ROOM_PREFERENCE,
        handle_set_room_preference,
        schema=_SET_ROOM_PREFERENCE_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        _SERVICE_SET_ROOM_SELECTION,
        handle_set_room_selection,
        schema=_SET_ROOM_SELECTION_SCHEMA,
    )
    hass.services.async_register(
        DOMAIN,
        _SERVICE_REFRESH_PREFERENCES,
        handle_refresh_preferences,
        schema=_REFRESH_PREFERENCES_SCHEMA,
    )


def _read_card_version() -> str:
    """Read the card's VERSION constant so the resource URL can carry it as a cache-buster."""
    text = _CARD_FILE.read_text(encoding="utf-8")
    match = _CARD_VERSION_RE.search(text)
    if match is None:
        raise ValueError(f"{_CARD_FILE}: VERSION constant not found")
    return match.group(1)


async def _register_lovelace_resource(hass: HomeAssistant) -> None:
    lovelace_data = hass.data.get(LOVELACE_DATA)
    if lovelace_data is None:
        return
    resource_col = lovelace_data.resources
    if not isinstance(resource_col, ResourceStorageCollection):
        return  # user has resource_mode: yaml — skip silently

    version = await hass.async_add_executor_job(_read_card_version)
    url = f"{_STATIC_PATH}/karcher-vacuum-card.js?v={version}"

    ours = [
        item
        for item in resource_col.async_items()
        if item.get(CONF_URL, "").startswith(f"{_STATIC_PATH}/karcher-vacuum-card.js")
    ]
    if not ours:
        await resource_col.async_create_item({"res_type": "module", CONF_URL: url})
        _LOGGER.debug("Registered Lovelace resource: %s", url)
        return

    keep, *duplicates = ours
    if keep.get(CONF_URL) != url:
        # A versionless-URL trap: without ?v=, the browser/service worker
        # keeps serving a stale card after every deploy. Updating the
        # existing item on version mismatch turns each release into an
        # automatic cache bust instead of a manual hard-reload ritual.
        await resource_col.async_update_item(keep[CONF_ID], {CONF_URL: url})
        _LOGGER.debug("Updated Lovelace resource to: %s", url)
    # Only the first entry used to be kept current, so a second one (left by an
    # earlier install, or added by hand) stayed pinned to an old ?v= forever and
    # the browser could load that stale card instead. One entry is all we own.
    for item in duplicates:
        await resource_col.async_delete_item(item[CONF_ID])
        _LOGGER.debug("Removed duplicate Lovelace resource: %s", item.get(CONF_URL))


def _delete_orphan_repairs(hass: HomeAssistant, removed_entry_id: str | None = None) -> None:
    """Delete our repair issues whose config entry no longer exists.

    Every issue id ends in `_<entry_id>` (KarcherCoordinator._repair_issue_id).
    """
    live = {
        e.entry_id
        for e in hass.config_entries.async_entries(DOMAIN)
        if e.entry_id != removed_entry_id
    }
    registry = ir.async_get(hass)
    for domain, issue_id in list(registry.issues):
        if domain == DOMAIN and issue_id.rpartition("_")[2] not in live:
            ir.async_delete_issue(hass, DOMAIN, issue_id)


async def async_setup(hass: HomeAssistant, config: dict[str, object]) -> bool:
    _delete_orphan_repairs(hass)
    _register_services(hass)

    async def _on_started(_event: Event) -> None:
        await _register_lovelace_resource(hass)

    if hass.is_running:
        await _register_lovelace_resource(hass)
    else:
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, _on_started)
    return True


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate a config entry created by an older version of this integration.

    v2 → v3: drop the redundant sn / product_id / nickname keys — they are
    re-derived from the cloud device list at every setup. v1 never shipped in
    a public release; v1 entries fail migration and must be re-added.
    """
    if entry.version > _ENTRY_VERSION_CURRENT:
        # Downgrade from a future version — refuse to guess.
        return False
    if entry.version == _ENTRY_VERSION_CURRENT:
        return True
    if entry.version == _ENTRY_VERSION_V2:
        new_data = {
            k: v for k, v in entry.data.items() if k not in ("sn", "product_id", "nickname")
        }
        hass.config_entries.async_update_entry(entry, data=new_data, version=_ENTRY_VERSION_CURRENT)
        _LOGGER.info("Migrated config entry %s from v2 to v3", entry.entry_id)
        return True
    _LOGGER.error(
        "Cannot migrate config entry %s from version %s; remove and re-add the integration",
        entry.entry_id,
        entry.version,
    )
    return False


async def _build_coordinator(
    hass: HomeAssistant,
    entry: ConfigEntry,
    adapter: KarcherAdapter,
    device_id: str,
) -> KarcherCoordinator:
    """Resolve the device and bring its coordinator up, mapping errors to HA's taxonomy.

    Everything here runs with the shared adapter's refcount already held; the caller
    owns releasing it, so this raises and never releases.
    """
    try:
        snapshot = adapter.get_endpoint_snapshot()
        devices = await adapter.get_devices()
    except AuthError as exc:
        raise ConfigEntryAuthFailed(
            translation_domain=DOMAIN,
            translation_key="auth_failed",
            translation_placeholders={"error": str(exc)},
        ) from exc
    except PermanentError as exc:
        raise ConfigEntryError(
            translation_domain=DOMAIN,
            translation_key="cloud_error",
            translation_placeholders={"error": str(exc)},
        ) from exc
    except TransientError as exc:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="setup_unreachable",
            translation_placeholders={"error": str(exc)},
        ) from exc

    # Persist endpoint snapshot so HA restart can reconnect without re-running region-discovery.
    if snapshot != entry.data.get("region_endpoint_snapshot"):
        hass.config_entries.async_update_entry(
            entry, data={**entry.data, "region_endpoint_snapshot": snapshot}
        )

    device = next((d for d in devices if d.device_id == device_id), None)
    if device is None:
        raise ConfigEntryError(
            translation_domain=DOMAIN,
            translation_key="device_not_on_account",
            translation_placeholders={"device_id": device_id},
        )

    coordinator = KarcherCoordinator(hass, adapter, device, config_entry=entry)
    try:
        await coordinator.async_setup()
    except Exception:
        # Tear the half-built coordinator down before handing the failure up, or the
        # MQTT subscription it registered outlives it. Best-effort: cleanup must not
        # mask the original error.
        with contextlib.suppress(Exception):
            await coordinator.async_shutdown()
        raise
    return coordinator


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    integration_data = hass.data.setdefault(DOMAIN, {})
    if not integration_data.get("static_registered") and hass.http is not None:
        await hass.http.async_register_static_paths(
            [StaticPathConfig(_STATIC_PATH, str(_WWW_DIR), cache_headers=False)]
        )
        integration_data["static_registered"] = True

    region = entry.data[CONF_REGION]
    email = entry.data[CONF_EMAIL]
    password = entry.data[CONF_PASSWORD]
    device_id = entry.data[CONF_DEVICE_ID]

    stored_snapshot = entry.data.get("region_endpoint_snapshot")
    try:
        adapter = await get_or_create_adapter(
            hass, email, password, region, endpoint_snapshot=stored_snapshot
        )
    except AuthError as exc:
        raise ConfigEntryAuthFailed(
            translation_domain=DOMAIN,
            translation_key="auth_failed",
            translation_placeholders={"error": str(exc)},
        ) from exc
    except PermanentError as exc:
        raise ConfigEntryError(
            translation_domain=DOMAIN,
            translation_key="cloud_error",
            translation_placeholders={"error": str(exc)},
        ) from exc
    except TransientError as exc:
        raise ConfigEntryNotReady(
            translation_domain=DOMAIN,
            translation_key="setup_unreachable",
            translation_placeholders={"error": str(exc)},
        ) from exc

    # One release path for the refcount get_or_create_adapter just took. Every
    # failure past this point must give it back — including exceptions outside the
    # ClientError taxonomy (get_endpoint_snapshot's RuntimeError when setup never
    # ran, a rejected entry update). A leaked refcount leaves the shared adapter and
    # its MQTT session alive with nothing owning it, and because a
    # ConfigEntryNotReady is retried, each retry would take another.
    try:
        coordinator = await _build_coordinator(hass, entry, adapter, device_id)
    except Exception:
        await release_adapter(hass, email)
        raise
    # Reconfigure saves a new email before the reload, so unload must release by
    # the email this setup took the adapter under, not by entry.data.
    coordinator.account_email = email
    entry.runtime_data = coordinator

    # HA skips async_unload_entry for an entry whose setup raised, so a platform that
    # fails to import (e.g. a core symbol moved) would leak the coordinator's MQTT
    # subscription and the adapter refcount unless we unwind here.
    try:
        await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    except Exception:
        with contextlib.suppress(Exception):
            await coordinator.async_shutdown()
        await release_adapter(hass, email)
        raise
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        coordinator: KarcherCoordinator = entry.runtime_data
        await coordinator.async_shutdown()
        await release_adapter(hass, coordinator.account_email)
    return unloaded


async def async_remove_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    _delete_orphan_repairs(hass, entry.entry_id)
