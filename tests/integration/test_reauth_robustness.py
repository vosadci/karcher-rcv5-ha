# SPDX-License-Identifier: MIT
"""Reauth robustness tests."""

from __future__ import annotations

import asyncio
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from custom_components.karcher_home_robots.adapter import AdapterConfig, KarcherAdapter
from custom_components.karcher_home_robots.coordinator import KarcherCoordinator
from custom_components.karcher_home_robots.exceptions import (
    AuthError,
    InvalidCredentials,
    NetworkError,
    TokenRejected,
    TransientError,
    ValidationError,
)
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed, UpdateFailedUnreachable
from karcher.exception import KarcherHomeException, KarcherHomeInvalidAuth
from tests.conftest import PROPS_IDLE, TEST_DEVICE


@pytest.fixture
def fake_hass_for_adapter() -> MagicMock:
    hass = MagicMock()

    async def async_add_executor_job(func: Any, *args: Any) -> Any:
        return func(*args)

    hass.async_add_executor_job = async_add_executor_job
    return hass


async def _make_adapter(fake_hass: MagicMock) -> KarcherAdapter:
    fake_client = MagicMock()
    fake_client._base_url = "https://eu.example.com"
    fake_client._mqtt_url = None
    fake_client.login = AsyncMock()
    adapter = KarcherAdapter(fake_hass, AdapterConfig(), lambda: fake_client)
    await adapter.async_setup()
    adapter._email = "user@example.com"
    adapter._password = "secret"  # noqa: S105
    return adapter


# ---------------------------------------------------------------------------
# silent_reauth: happy path
# ---------------------------------------------------------------------------


async def test_silent_reauth_succeeds_on_first_attempt(
    fake_hass_for_adapter: MagicMock,
) -> None:
    """silent_reauth calls _login and resets the counter on success."""
    adapter = await _make_adapter(fake_hass_for_adapter)
    adapter._client.login = AsyncMock()  # type: ignore[union-attr]

    with patch("asyncio.sleep", new_callable=AsyncMock):
        await adapter.silent_reauth()

    assert adapter._reauth_attempts == 0  # reset after success


async def test_concurrent_silent_reauth_logs_in_once(
    fake_hass_for_adapter: MagicMock,
) -> None:
    """Two concurrent silent_reauth calls produce exactly one login.

    Concurrency audit note: silent_reauth has TWO distinct _last_reauth_ts
    dedup checkpoints (adapter.py), and both are covered, by two different
    tests:
      1. Pre-sleep, on lock entry (_reserve_reauth_attempt) — an already-fresh
         token short-circuits before any backoff is even computed. Covered by
         test_silent_reauth_skips_login_when_token_already_refreshed below,
         which pre-sets _last_reauth_ts into the future so this checkpoint's
         early-return branch fires on the very first lock acquisition.
      2. Post-sleep (_perform_reauth_login) — THIS test. asyncio.sleep is left
         real (only the backoff *durations* are patched to 0.01s, not the
         sleep call itself, unlike other tests in this file), so both gathered
         callers actually race: neither's pre-sleep checkpoint can fire yet
         (nothing has completed login when both enter the lock the first
         time), so both proceed to sleep concurrently. Whichever wakes first
         completes the real login and sets _last_reauth_ts; the second caller
         wakes into _perform_reauth_login's checkpoint and returns early
         there — the specific branch this test exists to force.
    Both checkpoints also show 100% branch coverage in adapter.py independent
    of this docstring's claim (coverage_gate.py phase-6 gate). No further
    change needed here — do not duplicate this coverage.
    """
    adapter = await _make_adapter(fake_hass_for_adapter)
    login_mock = AsyncMock()
    adapter._client.login = login_mock  # type: ignore[union-attr]

    with patch(
        "custom_components.karcher_home_robots.adapter._SILENT_REAUTH_BACKOFF",
        (0.01, 0.01, 0.01),
    ):
        await asyncio.gather(adapter.silent_reauth(), adapter.silent_reauth())

    assert login_mock.await_count == 1


# ---------------------------------------------------------------------------
# silent_reauth: limit enforcement (FR-A-8a)
# ---------------------------------------------------------------------------


async def test_silent_reauth_raises_after_max_attempts(
    fake_hass_for_adapter: MagicMock,
) -> None:
    """After 3 attempts in a 5-min window, silent_reauth raises AuthError."""
    adapter = await _make_adapter(fake_hass_for_adapter)
    # Simulate 3 previous attempts in the current window.
    adapter._reauth_attempts = 3
    adapter._reauth_window_start = asyncio.get_event_loop().time()

    with pytest.raises(AuthError, match="limit reached"):
        await adapter.silent_reauth()


async def test_silent_reauth_window_resets_after_expiry(
    fake_hass_for_adapter: MagicMock,
) -> None:
    """Attempt counter resets after the 5-minute window expires."""
    adapter = await _make_adapter(fake_hass_for_adapter)
    adapter._client.login = AsyncMock()  # type: ignore[union-attr]
    # Simulate a window that started 400 s ago (expired).
    adapter._reauth_attempts = 3
    adapter._reauth_window_start = asyncio.get_event_loop().time() - 400.0

    with patch("asyncio.sleep", new_callable=AsyncMock):
        # Should not raise — old window is discarded.
        await adapter.silent_reauth()

    assert adapter._reauth_attempts == 0


# ---------------------------------------------------------------------------
# silent_reauth: wrong credentials → immediate AuthError (FR-A-8b)
# ---------------------------------------------------------------------------


async def test_silent_reauth_invalid_credentials_raises_immediately(
    fake_hass_for_adapter: MagicMock,
) -> None:
    """InvalidCredentials from _login propagates as AuthError without further retries."""
    adapter = await _make_adapter(fake_hass_for_adapter)
    # KarcherHomeInvalidAuth() takes no arguments.
    adapter._client.login = AsyncMock(side_effect=KarcherHomeInvalidAuth())  # type: ignore[union-attr]

    with patch("asyncio.sleep", new_callable=AsyncMock), pytest.raises(InvalidCredentials):
        await adapter.silent_reauth()


# ---------------------------------------------------------------------------
# silent_reauth: transient login failure → TransientError (FR-A-8b)
# ---------------------------------------------------------------------------


async def test_silent_reauth_transient_login_raises_transient(
    fake_hass_for_adapter: MagicMock,
) -> None:
    """A non-auth ClientError from _login is re-raised as TransientError."""
    adapter = await _make_adapter(fake_hass_for_adapter)
    # KarcherHomeException(code, message)
    adapter._client.login = AsyncMock(side_effect=KarcherHomeException(500, "network glitch"))  # type: ignore[union-attr]

    with patch("asyncio.sleep", new_callable=AsyncMock), pytest.raises(TransientError):
        await adapter.silent_reauth()


# ---------------------------------------------------------------------------
# Coordinator wires silent reauth on TokenRejected (FR-A-8)
# ---------------------------------------------------------------------------


async def test_coordinator_retries_after_token_rejected(hass: Any) -> None:
    """When fetch_properties raises TokenRejected, coordinator calls silent_reauth then retries."""
    adapter = MagicMock()
    # First call raises TokenRejected; second (after reauth) succeeds.
    adapter.fetch_properties = AsyncMock(side_effect=[TokenRejected("expired"), PROPS_IDLE])
    adapter.silent_reauth = AsyncMock(return_value=None)

    coord = KarcherCoordinator(hass, adapter, TEST_DEVICE)
    result = await coord._async_update_data()

    assert result == PROPS_IDLE
    adapter.silent_reauth.assert_awaited_once()


async def test_coordinator_raises_config_entry_auth_failed_after_reauth_limit(
    hass: Any,
) -> None:
    """ConfigEntryAuthFailed is raised if silent_reauth hits the attempt limit."""
    adapter = MagicMock()
    adapter.fetch_properties = AsyncMock(side_effect=TokenRejected("expired"))
    adapter.silent_reauth = AsyncMock(side_effect=AuthError("limit reached"))

    coord = KarcherCoordinator(hass, adapter, TEST_DEVICE)
    with pytest.raises(ConfigEntryAuthFailed):
        await coord._async_update_data()


async def test_coordinator_raises_update_failed_when_reauth_transient(hass: Any) -> None:
    """A transient reauth failure is reported as unreachable, like a failed fetch."""
    adapter = MagicMock()
    adapter.fetch_properties = AsyncMock(side_effect=TokenRejected("expired"))
    adapter.silent_reauth = AsyncMock(side_effect=TransientError("network blip"))

    coord = KarcherCoordinator(hass, adapter, TEST_DEVICE)
    with pytest.raises(UpdateFailedUnreachable):
        await coord._async_update_data()


async def test_coordinator_raises_auth_failed_when_retry_fetch_rejects_auth(
    hass: Any,
) -> None:
    """ConfigEntryAuthFailed is raised if the post-reauth retry fetch returns AuthError."""
    adapter = MagicMock()
    adapter.fetch_properties = AsyncMock(
        side_effect=[TokenRejected("expired"), AuthError("still rejected")]
    )
    adapter.silent_reauth = AsyncMock(return_value=None)

    coord = KarcherCoordinator(hass, adapter, TEST_DEVICE)
    with pytest.raises(ConfigEntryAuthFailed):
        await coord._async_update_data()


async def test_coordinator_raises_update_failed_when_retry_fetch_transient(
    hass: Any,
) -> None:
    """A transient retry fetch is reported as unreachable, like a failed fetch."""
    adapter = MagicMock()
    adapter.fetch_properties = AsyncMock(
        side_effect=[TokenRejected("expired"), TransientError("still down")]
    )
    adapter.silent_reauth = AsyncMock(return_value=None)

    coord = KarcherCoordinator(hass, adapter, TEST_DEVICE)
    with pytest.raises(UpdateFailedUnreachable):
        await coord._async_update_data()


async def test_silent_reauth_skips_login_when_token_already_refreshed(
    fake_hass_for_adapter: MagicMock,
) -> None:
    """Second concurrent caller returns early without calling login again.

    This is the PRE-sleep dedup checkpoint (_reserve_reauth_attempt, on lock
    entry). See test_concurrent_silent_reauth_logs_in_once above for the
    sibling POST-sleep checkpoint (_perform_reauth_login) — [Concurrency]
    audit note: both are covered, do not duplicate.
    """
    adapter = await _make_adapter(fake_hass_for_adapter)
    login_mock = AsyncMock()
    adapter._client.login = login_mock  # type: ignore[union-attr]

    # Simulate a token refresh that happened after the second caller sampled entry_ts.
    # Set _last_reauth_ts to "now + 1" so it looks like another caller already refreshed.
    adapter._last_reauth_ts = asyncio.get_event_loop().time() + 1000.0

    with patch("asyncio.sleep", new_callable=AsyncMock):
        await adapter.silent_reauth()

    login_mock.assert_not_awaited()


# ---------------------------------------------------------------------------
# subscribe: raw socket failures from the MQTT connect
# ---------------------------------------------------------------------------


async def test_subscribe_dns_failure_raises_network_error(
    fake_hass_for_adapter: MagicMock,
) -> None:
    """A DNS failure inside the MQTT connect maps to a retryable NetworkError."""
    import socket

    adapter = await _make_adapter(fake_hass_for_adapter)
    adapter._client.subscribe_device = MagicMock(  # type: ignore[union-attr]
        side_effect=socket.gaierror(-3, "Temporary failure in name resolution")
    )

    with pytest.raises(NetworkError):
        await adapter.subscribe(TEST_DEVICE, lambda _props: None)


async def test_coordinator_raises_update_failed_when_retry_fetch_invalid(hass: Any) -> None:
    """A malformed retry fetch is a failed update, not an unreachable cloud."""
    adapter = MagicMock()
    adapter.fetch_properties = AsyncMock(
        side_effect=[TokenRejected("expired"), ValidationError("garbled")]
    )
    adapter.silent_reauth = AsyncMock(return_value=None)

    coord = KarcherCoordinator(hass, adapter, TEST_DEVICE)
    with pytest.raises(UpdateFailed) as raised:
        await coord._async_update_data()

    assert not isinstance(raised.value, UpdateFailedUnreachable)
