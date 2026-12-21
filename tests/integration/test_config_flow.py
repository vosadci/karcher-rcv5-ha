# SPDX-License-Identifier: MIT
"""Integration tests for the config flow."""

from __future__ import annotations

from typing import Any
from unittest.mock import patch

from custom_components.karcher_home_robots._account_registry import get_shared_adapter
from custom_components.karcher_home_robots.adapter import Device
from custom_components.karcher_home_robots.config_flow import (
    CONF_DEVICE_ID,
    CONF_EMAIL,
    CONF_PASSWORD,
    CONF_REGION,
    _fetch_devices_isolated,
    _try_authenticate,
)
from custom_components.karcher_home_robots.const import DOMAIN
from custom_components.karcher_home_robots.exceptions import (
    AuthError,
    ClientError,
    MalformedDeviceError,
)
from homeassistant.config_entries import SOURCE_RECONFIGURE
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant.common import MockConfigEntry
from tests.conftest import PROPS_IDLE, TEST_DEVICE, FakeAdapter, patch_adapter

_DEVICE_A = Device(
    device_id="dev-a",
    sn="SN-A",
    product_id="1540149850806333440",
    nickname="Robot A",
    mac="AA:BB:CC:DD:EE:FF",
    product_mode_code="CRL350",
)
_DEVICE_B = Device(
    device_id="dev-b",
    sn="SN-B",
    product_id="1540149850806333440",
    nickname="Robot B",
    mac="AA:BB:CC:DD:EE:F0",
    product_mode_code="CRL350",
)


def _patch_try_authenticate(
    error_key: str | None = None,
    devices: list[Device] | None = None,
) -> Any:
    """Patch _try_authenticate to return canned (error_key, devices)."""
    result_devices = devices if devices is not None else [TEST_DEVICE]
    return patch(
        "custom_components.karcher_home_robots.config_flow._try_authenticate",
        return_value=(error_key, [] if error_key else result_devices),
    )


def _patch_validate_credentials(error_key: str | None = None) -> Any:
    """Patch _validate_credentials to return a canned error key (or None)."""
    return patch(
        "custom_components.karcher_home_robots.config_flow._validate_credentials",
        return_value=error_key,
    )


# ---------------------------------------------------------------------------
# Happy paths
# ---------------------------------------------------------------------------


async def test_flow_single_device_completes(hass: HomeAssistant) -> None:
    """One-device account: region → credentials → entry created (no device step)."""
    fake = FakeAdapter(props=PROPS_IDLE)
    with _patch_try_authenticate(devices=[TEST_DEVICE]), patch_adapter(fake):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "user"

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_REGION: "eu"}
        )
        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "credentials"

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_EMAIL: "test@example.com", CONF_PASSWORD: "secret"},
        )
        await hass.async_block_till_done()

    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_REGION] == "eu"
    assert result["data"][CONF_EMAIL] == "test@example.com"
    assert result["data"][CONF_DEVICE_ID] == TEST_DEVICE.device_id


async def test_flow_multi_device_shows_picker(hass: HomeAssistant) -> None:
    """Two-device account shows device picker step then creates entry on selection."""
    fake = FakeAdapter(props=PROPS_IDLE, devices=[_DEVICE_A])
    with _patch_try_authenticate(devices=[_DEVICE_A, _DEVICE_B]), patch_adapter(fake):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_REGION: "us"}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_EMAIL: "user@example.com", CONF_PASSWORD: "pass"},
        )
        assert result["type"] == FlowResultType.FORM
        assert result["step_id"] == "device"

        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_DEVICE_ID: _DEVICE_B.device_id}
        )
        await hass.async_block_till_done()

    assert result["type"] == FlowResultType.CREATE_ENTRY
    assert result["data"][CONF_DEVICE_ID] == _DEVICE_B.device_id


async def test_flow_deduplicates_unique_id(hass: HomeAssistant) -> None:
    """Second flow for the same device_id is aborted."""
    existing = MockConfigEntry(
        domain=DOMAIN,
        unique_id=TEST_DEVICE.device_id,
        data={},
        version=3,
    )
    existing.add_to_hass(hass)

    fake = FakeAdapter()
    with _patch_try_authenticate(devices=[TEST_DEVICE]), patch_adapter(fake):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_REGION: "eu"}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_EMAIL: "test@example.com", CONF_PASSWORD: "secret"},
        )

    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "already_configured"


# ---------------------------------------------------------------------------
# Error paths
# ---------------------------------------------------------------------------


async def test_flow_invalid_auth_shows_error(hass: HomeAssistant) -> None:
    """Auth failure shows invalid_auth on the credentials form."""
    with _patch_try_authenticate(error_key="invalid_auth"):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_REGION: "eu"}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_EMAIL: "bad@example.com", CONF_PASSWORD: "wrong"},
        )

    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "credentials"
    assert result["errors"]["base"] == "invalid_auth"

    result = await _recover_user_flow(hass, result)
    assert result["type"] == FlowResultType.CREATE_ENTRY


async def test_flow_cannot_connect_shows_error(hass: HomeAssistant) -> None:
    """Network failure shows cannot_connect on the credentials form."""
    with _patch_try_authenticate(error_key="cannot_connect"):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_REGION: "eu"}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_EMAIL: "test@example.com", CONF_PASSWORD: "pass"},
        )

    assert result["type"] == FlowResultType.FORM
    assert result["errors"]["base"] == "cannot_connect"

    result = await _recover_user_flow(hass, result)
    assert result["type"] == FlowResultType.CREATE_ENTRY


async def test_flow_no_devices_shows_error(hass: HomeAssistant) -> None:
    """Empty device list shows no_devices on the credentials form."""
    with patch(
        "custom_components.karcher_home_robots.config_flow._try_authenticate",
        return_value=(None, []),
    ):
        result = await hass.config_entries.flow.async_init(DOMAIN, context={"source": "user"})
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_REGION: "eu"}
        )
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_EMAIL: "test@example.com", CONF_PASSWORD: "pass"},
        )

    assert result["type"] == FlowResultType.FORM
    assert result["errors"]["base"] == "no_devices"

    result = await _recover_user_flow(hass, result)
    assert result["type"] == FlowResultType.CREATE_ENTRY


# ---------------------------------------------------------------------------
# _try_authenticate unit paths (called directly to cover exception branches)
# ---------------------------------------------------------------------------


async def test_try_authenticate_auth_error(hass: HomeAssistant) -> None:
    """AuthError maps to invalid_auth."""
    adapter_mock = _FakeFlowAdapter(authenticate_raises=AuthError("bad"))
    with patch(
        "custom_components.karcher_home_robots.config_flow.KarcherAdapter",
        side_effect=lambda *a, **kw: adapter_mock,
    ):
        key, devices = await _try_authenticate(hass, "eu", "u@e.com", "pw")

    assert key == "invalid_auth"
    assert devices == []
    assert adapter_mock.closed


async def test_try_authenticate_client_error(hass: HomeAssistant) -> None:
    """ClientError maps to cannot_connect."""
    adapter_mock = _FakeFlowAdapter(authenticate_raises=ClientError("net"))
    with patch(
        "custom_components.karcher_home_robots.config_flow.KarcherAdapter",
        side_effect=lambda *a, **kw: adapter_mock,
    ):
        key, _devices = await _try_authenticate(hass, "eu", "u@e.com", "pw")

    assert key == "cannot_connect"
    assert adapter_mock.closed


async def test_try_authenticate_unexpected_error(hass: HomeAssistant) -> None:
    """An unexpected exception maps to unknown."""
    adapter_mock = _FakeFlowAdapter(authenticate_raises=RuntimeError("boom"))
    with patch(
        "custom_components.karcher_home_robots.config_flow.KarcherAdapter",
        side_effect=lambda *a, **kw: adapter_mock,
    ):
        key, _devices = await _try_authenticate(hass, "eu", "u@e.com", "pw")

    assert key == "unknown"
    assert adapter_mock.closed


async def test_try_authenticate_success(hass: HomeAssistant) -> None:
    """Successful auth returns (None, devices)."""
    adapter_mock = _FakeFlowAdapter(devices=[TEST_DEVICE])
    with patch(
        "custom_components.karcher_home_robots.config_flow.KarcherAdapter",
        side_effect=lambda *a, **kw: adapter_mock,
    ):
        key, devices = await _try_authenticate(hass, "eu", "u@e.com", "pw")

    assert key is None
    assert devices == [TEST_DEVICE]
    assert adapter_mock.closed


# ---------------------------------------------------------------------------
# Reauth flow
# ---------------------------------------------------------------------------


async def test_reauth_flow_updates_password(hass: HomeAssistant) -> None:
    """Reauth flow updates only the password and reloads the entry."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_REGION: "eu",
            CONF_EMAIL: "test@example.com",
            CONF_PASSWORD: "old-password",
            CONF_DEVICE_ID: TEST_DEVICE.device_id,
        },
        unique_id=TEST_DEVICE.device_id,
        version=3,
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": "reauth", "entry_id": entry.entry_id},
        data=entry.data,
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"

    fake = FakeAdapter(props=PROPS_IDLE)
    with (
        _patch_validate_credentials(),
        patch_adapter(fake),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_PASSWORD: "new-password"}
        )
        await hass.async_block_till_done()

    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "reauth_successful"
    assert entry.data[CONF_PASSWORD] == "new-password"


async def test_reauth_flow_bad_password_shows_error(hass: HomeAssistant) -> None:
    """Wrong password during reauth shows invalid_auth."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_REGION: "eu",
            CONF_EMAIL: "test@example.com",
            CONF_PASSWORD: "old-password",
            CONF_DEVICE_ID: TEST_DEVICE.device_id,
        },
        unique_id=TEST_DEVICE.device_id,
        version=3,
    )
    entry.add_to_hass(hass)

    result = await hass.config_entries.flow.async_init(
        DOMAIN,
        context={"source": "reauth", "entry_id": entry.entry_id},
        data=entry.data,
    )

    with _patch_validate_credentials(error_key="invalid_auth"):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_PASSWORD: "wrong"}
        )

    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "reauth_confirm"
    assert result["errors"]["base"] == "invalid_auth"

    with _patch_validate_credentials(), patch_adapter(FakeAdapter(props=PROPS_IDLE)):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_PASSWORD: "right"}
        )
        await hass.async_block_till_done()
    assert result["reason"] == "reauth_successful"


# ---------------------------------------------------------------------------
# async_step_device — device_not_found branch (line 102)
# ---------------------------------------------------------------------------


async def test_flow_device_step_unknown_id_aborts(hass: HomeAssistant) -> None:
    """_create_entry is never reached when device_id is not in _devices.

    The SelectSelector rejects unknown values at the schema level, so the
    device_not_found branch (line 102) can only be reached by calling
    async_step_device directly with a spoofed payload.
    """
    from custom_components.karcher_home_robots.config_flow import KarcherConfigFlow

    flow = KarcherConfigFlow()
    flow.hass = hass
    flow._devices = [_DEVICE_A]

    result = await flow.async_step_device({CONF_DEVICE_ID: "nonexistent-id"})
    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "device_not_found"


# ---------------------------------------------------------------------------
# _try_authenticate — shared-adapter path (lines 181, 191-200)
# ---------------------------------------------------------------------------


async def test_try_authenticate_uses_shared_adapter_when_present(hass: HomeAssistant) -> None:
    """_try_authenticate reuses the shared adapter and returns its device list."""
    from custom_components.karcher_home_robots._account_registry import (
        get_or_create_adapter,
        release_adapter,
    )

    adapter_mock = _FakeFlowAdapter(devices=[TEST_DEVICE])
    with patch(
        "custom_components.karcher_home_robots._account_registry.KarcherAdapter",
        side_effect=lambda *a, **kw: adapter_mock,
    ):
        await get_or_create_adapter(hass, "u@e.com", "pw", "eu")

    try:
        key, devices = await _try_authenticate(hass, "eu", "u@e.com", "pw")
        assert key is None
        assert devices == [TEST_DEVICE]
        # Shared adapter must not have been closed.
        assert not adapter_mock.closed
    finally:
        await release_adapter(hass, "u@e.com")


async def test_try_authenticate_shared_adapter_validates_typed_password(
    hass: HomeAssistant,
) -> None:
    """The typed password is validated via ensure_credentials before reuse.

    Without this, a typo'd password on a second robot for the same account is
    persisted unchecked and only surfaces later as a reauth loop.
    """
    from unittest.mock import AsyncMock

    from custom_components.karcher_home_robots._account_registry import (
        get_or_create_adapter,
        release_adapter,
    )

    adapter_mock = _FakeFlowAdapter(devices=[TEST_DEVICE])
    with patch(
        "custom_components.karcher_home_robots._account_registry.KarcherAdapter",
        side_effect=lambda *a, **kw: adapter_mock,
    ):
        await get_or_create_adapter(hass, "u@e.com", "pw", "eu")

    ensure = AsyncMock()
    adapter_mock.ensure_credentials = ensure  # type: ignore[method-assign]
    try:
        key, devices = await _try_authenticate(hass, "eu", "u@e.com", "typed-pw")
        assert key is None
        assert devices == [TEST_DEVICE]
        ensure.assert_awaited_once_with("u@e.com", "typed-pw")
    finally:
        await release_adapter(hass, "u@e.com")


async def test_try_authenticate_shared_adapter_wrong_password(hass: HomeAssistant) -> None:
    """A wrong typed password on the shared path maps to invalid_auth."""
    from unittest.mock import AsyncMock

    from custom_components.karcher_home_robots._account_registry import (
        get_or_create_adapter,
        release_adapter,
    )

    adapter_mock = _FakeFlowAdapter(devices=[TEST_DEVICE])
    with patch(
        "custom_components.karcher_home_robots._account_registry.KarcherAdapter",
        side_effect=lambda *a, **kw: adapter_mock,
    ):
        await get_or_create_adapter(hass, "u@e.com", "pw", "eu")

    adapter_mock.ensure_credentials = AsyncMock(side_effect=AuthError("bad password"))  # type: ignore[method-assign]
    try:
        key, devices = await _try_authenticate(hass, "eu", "u@e.com", "wrong")
        assert key == "invalid_auth"
        assert devices == []
        assert not adapter_mock.closed
    finally:
        await release_adapter(hass, "u@e.com")


async def test_try_authenticate_shared_adapter_auth_error(hass: HomeAssistant) -> None:
    """AuthError from shared adapter maps to invalid_auth."""
    from unittest.mock import AsyncMock

    from custom_components.karcher_home_robots._account_registry import (
        get_or_create_adapter,
        release_adapter,
    )

    adapter_mock = _FakeFlowAdapter(devices=[TEST_DEVICE])
    with patch(
        "custom_components.karcher_home_robots._account_registry.KarcherAdapter",
        side_effect=lambda *a, **kw: adapter_mock,
    ):
        await get_or_create_adapter(hass, "u@e.com", "pw", "eu")

    adapter_mock.get_devices = AsyncMock(side_effect=AuthError("bad token"))  # type: ignore[method-assign]
    try:
        key, devices = await _try_authenticate(hass, "eu", "u@e.com", "pw")
        assert key == "invalid_auth"
        assert devices == []
        assert not adapter_mock.closed
    finally:
        await release_adapter(hass, "u@e.com")


async def test_try_authenticate_shared_adapter_client_error(hass: HomeAssistant) -> None:
    """ClientError from shared adapter maps to cannot_connect."""
    from unittest.mock import AsyncMock

    from custom_components.karcher_home_robots._account_registry import (
        get_or_create_adapter,
        release_adapter,
    )

    adapter_mock = _FakeFlowAdapter(devices=[TEST_DEVICE])
    with patch(
        "custom_components.karcher_home_robots._account_registry.KarcherAdapter",
        side_effect=lambda *a, **kw: adapter_mock,
    ):
        await get_or_create_adapter(hass, "u@e.com", "pw", "eu")

    adapter_mock.get_devices = AsyncMock(side_effect=ClientError("net"))  # type: ignore[method-assign]
    try:
        key, devices = await _try_authenticate(hass, "eu", "u@e.com", "pw")
        assert key == "cannot_connect"
        assert devices == []
    finally:
        await release_adapter(hass, "u@e.com")


async def test_try_authenticate_shared_adapter_unexpected_error(hass: HomeAssistant) -> None:
    """Unexpected exception from shared adapter maps to unknown."""
    from unittest.mock import AsyncMock

    from custom_components.karcher_home_robots._account_registry import (
        get_or_create_adapter,
        release_adapter,
    )

    adapter_mock = _FakeFlowAdapter(devices=[TEST_DEVICE])
    with patch(
        "custom_components.karcher_home_robots._account_registry.KarcherAdapter",
        side_effect=lambda *a, **kw: adapter_mock,
    ):
        await get_or_create_adapter(hass, "u@e.com", "pw", "eu")

    adapter_mock.get_devices = AsyncMock(side_effect=RuntimeError("boom"))  # type: ignore[method-assign]
    try:
        key, devices = await _try_authenticate(hass, "eu", "u@e.com", "pw")
        assert key == "unknown"
        assert devices == []
    finally:
        await release_adapter(hass, "u@e.com")


# ---------------------------------------------------------------------------
# _validate_credentials (lines 236-239)
# ---------------------------------------------------------------------------


async def test_validate_credentials_success(hass: HomeAssistant) -> None:
    """_validate_credentials returns None on successful authentication."""
    from custom_components.karcher_home_robots.config_flow import _validate_credentials

    adapter_mock = _FakeFlowAdapter(devices=[TEST_DEVICE])
    with patch(
        "custom_components.karcher_home_robots.config_flow.KarcherAdapter",
        side_effect=lambda *a, **kw: adapter_mock,
    ):
        error_key = await _validate_credentials(hass, "eu", "u@e.com", "pw")

    assert error_key is None
    assert adapter_mock.closed


async def test_validate_credentials_auth_error(hass: HomeAssistant) -> None:
    """_validate_credentials returns invalid_auth on AuthError."""
    from custom_components.karcher_home_robots.config_flow import _validate_credentials

    adapter_mock = _FakeFlowAdapter(authenticate_raises=AuthError("bad"))
    with patch(
        "custom_components.karcher_home_robots.config_flow.KarcherAdapter",
        side_effect=lambda *a, **kw: adapter_mock,
    ):
        error_key = await _validate_credentials(hass, "eu", "u@e.com", "wrong")

    assert error_key == "invalid_auth"
    assert adapter_mock.closed


# ---------------------------------------------------------------------------
# Helper: fake adapter for _try_authenticate tests
# ---------------------------------------------------------------------------


class _FakeFlowAdapter:
    def __init__(
        self,
        *,
        authenticate_raises: Exception | None = None,
        devices: list[Device] | None = None,
    ) -> None:
        self._authenticate_raises = authenticate_raises
        self._devices = devices or []
        self.closed = False

    async def async_setup(self, endpoint_snapshot: dict[str, str | None] | None = None) -> None:
        pass

    async def authenticate(self, email: str, password: str) -> None:
        if self._authenticate_raises:
            raise self._authenticate_raises

    async def ensure_credentials(self, email: str, password: str) -> None:
        if self._authenticate_raises:
            raise self._authenticate_raises

    async def get_devices(self) -> list[Device]:
        return self._devices

    async def close(self) -> None:
        self.closed = True


async def test_try_authenticate_malformed_device_beats_client_error(
    hass: HomeAssistant,
) -> None:
    """A device payload the library can't parse gets its own error key.

    MalformedDeviceError is a ClientError, so this also pins handler ordering:
    reorder the two `except` clauses in `_login_and_get_devices` and the user
    sees the generic "could not connect" instead of the message that tells them
    to report the payload.
    """
    from unittest.mock import AsyncMock

    adapter_mock = _FakeFlowAdapter()
    adapter_mock.get_devices = AsyncMock(  # type: ignore[method-assign]
        side_effect=MalformedDeviceError("unreadable payload")
    )
    with patch(
        "custom_components.karcher_home_robots.config_flow.KarcherAdapter",
        side_effect=lambda *a, **kw: adapter_mock,
    ):
        key, devices = await _try_authenticate(hass, "eu", "u@e.com", "pw")

    assert key == "malformed_device"
    assert devices == []
    assert adapter_mock.closed


async def test_try_authenticate_shared_adapter_malformed_device(hass: HomeAssistant) -> None:
    """The shared-adapter path has its own copy of the except ladder, so it needs
    its own cover — the two drifted apart once already."""
    from unittest.mock import AsyncMock

    from custom_components.karcher_home_robots._account_registry import (
        get_or_create_adapter,
        release_adapter,
    )

    adapter_mock = _FakeFlowAdapter(devices=[TEST_DEVICE])
    with patch(
        "custom_components.karcher_home_robots._account_registry.KarcherAdapter",
        side_effect=lambda *a, **kw: adapter_mock,
    ):
        await get_or_create_adapter(hass, "u@e.com", "pw", "eu")

    adapter_mock.get_devices = AsyncMock(  # type: ignore[method-assign]
        side_effect=MalformedDeviceError("unreadable payload")
    )
    try:
        key, devices = await _try_authenticate(hass, "eu", "u@e.com", "pw")
        assert key == "malformed_device"
        assert devices == []
        assert not adapter_mock.closed
    finally:
        await release_adapter(hass, "u@e.com")


# ---------------------------------------------------------------------------
# Reconfigure
# ---------------------------------------------------------------------------


async def _recover_user_flow(hass: HomeAssistant, result: Any) -> Any:
    """Fix the cause of a credentials error and finish the flow."""
    with _patch_try_authenticate(), patch_adapter(FakeAdapter(props=PROPS_IDLE)):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {CONF_EMAIL: "test@example.com", CONF_PASSWORD: "secret"}
        )
        await hass.async_block_till_done()
    return result


async def _recover_reconfigure(
    hass: HomeAssistant,
    result: Any,
    user_input: dict[str, str] | None = None,
    devices: list[Device] | None = None,
) -> Any:
    """Submit valid input after a reconfigure error and finish the flow."""
    with (
        _patch_fetch_devices(devices=devices),
        _patch_try_authenticate(devices=devices),
        patch_adapter(FakeAdapter(props=PROPS_IDLE)),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], user_input or _NEW
        )
        await hass.async_block_till_done()
    return result


def _patch_fetch_devices(error_key: str | None = None, devices: list[Device] | None = None) -> Any:
    """Patch the region-change path (a separate login)."""
    return patch(
        "custom_components.karcher_home_robots.config_flow._fetch_devices_isolated",
        return_value=(error_key, [] if error_key else (devices or [TEST_DEVICE])),
    )


def _entry(
    hass: HomeAssistant, device: Device = TEST_DEVICE, email: str = "test@example.com"
) -> MockConfigEntry:
    entry = MockConfigEntry(
        domain=DOMAIN,
        data={
            CONF_REGION: "eu",
            CONF_EMAIL: email,
            CONF_PASSWORD: "old-password",
            CONF_DEVICE_ID: device.device_id,
        },
        unique_id=device.device_id,
        version=3,
    )
    entry.add_to_hass(hass)
    return entry


async def _start_reconfigure(hass: HomeAssistant, entry: MockConfigEntry) -> Any:
    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": SOURCE_RECONFIGURE, "entry_id": entry.entry_id}
    )
    assert result["type"] == FlowResultType.FORM
    assert result["step_id"] == "reconfigure"
    return result


_NEW = {CONF_REGION: "us", CONF_EMAIL: "new@example.com", CONF_PASSWORD: "new-password"}


async def test_reconfigure_updates_region_and_credentials(hass: HomeAssistant) -> None:
    """New region and credentials are saved; the old region's endpoints are not reused."""
    entry = _entry(hass)
    stale = {"rest_base_url": "https://eu.old.example.com", "mqtt_url": None}
    hass.config_entries.async_update_entry(
        entry, data={**entry.data, "region_endpoint_snapshot": stale}
    )
    result = await _start_reconfigure(hass, entry)
    fake = FakeAdapter(props=PROPS_IDLE)

    with _patch_fetch_devices(), patch_adapter(fake):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], _NEW)
        await hass.async_block_till_done()

    assert result["type"] == FlowResultType.ABORT
    assert result["reason"] == "reconfigure_successful"
    assert {k: entry.data[k] for k in (*_NEW, CONF_DEVICE_ID)} == {
        **_NEW,
        CONF_DEVICE_ID: TEST_DEVICE.device_id,
    }
    assert fake.setup_snapshots == [None]


async def test_reconfigure_bad_password_shows_error(hass: HomeAssistant) -> None:
    entry = _entry(hass)
    result = await _start_reconfigure(hass, entry)

    with _patch_fetch_devices("invalid_auth"):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], _NEW)

    assert result["type"] == FlowResultType.FORM
    assert result["errors"] == {"base": "invalid_auth"}
    assert entry.data[CONF_PASSWORD] == "old-password"

    result = await _recover_reconfigure(hass, result)
    assert result["reason"] == "reconfigure_successful"


async def test_reconfigure_refuses_account_without_this_robot(hass: HomeAssistant) -> None:
    entry = _entry(hass)
    result = await _start_reconfigure(hass, entry)

    with _patch_fetch_devices(devices=[_DEVICE_A]):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], _NEW)

    assert result["errors"] == {"base": "robot_not_on_account"}
    assert entry.data[CONF_EMAIL] == "test@example.com"

    result = await _recover_reconfigure(hass, result)
    assert result["reason"] == "reconfigure_successful"


async def test_reconfigure_refuses_region_change_for_shared_account(hass: HomeAssistant) -> None:
    """Region is per account; one robot alone cannot move it while a sibling stays."""
    entry = _entry(hass, _DEVICE_A)
    _entry(hass, _DEVICE_B, email="TEST@example.com")
    result = await _start_reconfigure(hass, entry)

    with _patch_fetch_devices(devices=[_DEVICE_A, _DEVICE_B]):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"], {**_NEW, CONF_EMAIL: "test@example.com"}
        )

    assert result["errors"] == {"base": "region_shared_account"}
    assert entry.data[CONF_REGION] == "eu"

    # Keeping the account's region resolves it.
    result = await _recover_reconfigure(
        hass, result, {**_NEW, CONF_REGION: "eu", CONF_EMAIL: "test@example.com"}, [_DEVICE_A]
    )
    assert result["reason"] == "reconfigure_successful"


async def test_reconfigure_password_only_for_shared_account(hass: HomeAssistant) -> None:
    entry = _entry(hass, _DEVICE_A)
    _entry(hass, _DEVICE_B)
    result = await _start_reconfigure(hass, entry)

    with (
        _patch_try_authenticate(devices=[_DEVICE_A, _DEVICE_B]) as shared_path,
        _patch_fetch_devices() as separate_login,
        patch_adapter(FakeAdapter()),
    ):
        result = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {CONF_REGION: "eu", CONF_EMAIL: "test@example.com", CONF_PASSWORD: "new-password"},
        )
        await hass.async_block_till_done()

    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_PASSWORD] == "new-password"
    # Same region: validated through the shared session, never a second login.
    assert shared_path.call_count == 1
    assert separate_login.call_count == 0


async def test_fetch_devices_isolated_closes_temporary_adapter(hass: HomeAssistant) -> None:
    fake = FakeAdapter(devices=[_DEVICE_A])
    with patch(
        "custom_components.karcher_home_robots.config_flow.KarcherAdapter", return_value=fake
    ):
        error, devices = await _fetch_devices_isolated(hass, "eu", "a@b.c", "pw")

    assert (error, devices) == (None, [_DEVICE_A])
    assert fake.closed is True


async def test_reconfigure_new_email_releases_the_old_account(hass: HomeAssistant) -> None:
    """The reload must give back the adapter taken under the email setup used."""
    entry = _entry(hass)
    with patch_adapter(FakeAdapter(props=PROPS_IDLE)):
        await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()
        assert get_shared_adapter(hass, "test@example.com") is not None
        result = await _start_reconfigure(hass, entry)

        with _patch_try_authenticate():
            result = await hass.config_entries.flow.async_configure(
                result["flow_id"],
                {CONF_REGION: "eu", CONF_EMAIL: "new@example.com", CONF_PASSWORD: "pw"},
            )
            await hass.async_block_till_done()

    assert result["reason"] == "reconfigure_successful"
    assert get_shared_adapter(hass, "test@example.com") is None
    assert get_shared_adapter(hass, "new@example.com") is not None


async def test_reconfigure_moves_robot_to_another_account_in_another_region(
    hass: HomeAssistant,
) -> None:
    """Leaving a shared account does not change that account's region."""
    entry = _entry(hass, _DEVICE_A)
    _entry(hass, _DEVICE_B)
    result = await _start_reconfigure(hass, entry)

    with _patch_fetch_devices(devices=[_DEVICE_A]), patch_adapter(FakeAdapter()):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], _NEW)
        await hass.async_block_till_done()

    assert result["reason"] == "reconfigure_successful"
    assert entry.data[CONF_REGION] == "us"


async def test_reconfigure_refuses_joining_an_account_in_another_region(
    hass: HomeAssistant,
) -> None:
    """The target account already runs in eu; this robot can't join it as us."""
    entry = _entry(hass, _DEVICE_A, email="alone@example.com")
    _entry(hass, _DEVICE_B, email="new@example.com")
    result = await _start_reconfigure(hass, entry)

    with _patch_fetch_devices(devices=[_DEVICE_A, _DEVICE_B]):
        result = await hass.config_entries.flow.async_configure(result["flow_id"], _NEW)

    assert result["errors"] == {"base": "region_shared_account"}
