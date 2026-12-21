# SPDX-License-Identifier: MIT
"""Cloud-outage tracking: when a prolonged outage becomes a repair.

Pure state machine — no HA, no I/O. `observe_failure()` and `observe_success()` fold
poll/push outcomes into the outage state and return the `RepairAction` the caller
should apply, so the repair-issue I/O stays with the coordinator. The caller supplies
the clock, which keeps this module testable without patching time.

Logging the outage is not done here: the coordinator raises UpdateFailedUnreachable,
and DataUpdateCoordinator logs the loss and the recovery once each at INFO.
"""

from __future__ import annotations

from ._repairs import RepairAction


class OutageTracker:
    """Tracks whether the cloud is reachable.

    The persistent repair issue is debounced against a continuous outage: it is
    raised only once the outage passes `repair_threshold`.
    """

    def __init__(self, repair_threshold: float) -> None:
        self._repair_threshold = repair_threshold
        # Clock reading when the current outage began; None means healthy.
        self._start: float | None = None
        self._repair_created = False
        self._repair_reconciled = False

    @property
    def is_healthy(self) -> bool:
        """True when no outage is in progress."""
        return self._start is None

    def observe_failure(self, now: float) -> RepairAction:
        """Record an unreachable cloud; CREATE once the outage is prolonged."""
        if self._start is None:
            self._start = now
            return RepairAction.NONE

        if not self._repair_created and now - self._start >= self._repair_threshold:
            self._repair_created = True
            return RepairAction.CREATE
        return RepairAction.NONE

    def observe_success(self, now: float) -> RepairAction:
        """Record a reachable cloud; CLEAR when a repair should be dismissed."""
        if self._start is None:
            return self._reconcile_stale_repair()

        self._start = None
        self._repair_reconciled = True

        if self._repair_created:
            self._repair_created = False
            return RepairAction.CLEAR
        return RepairAction.NONE

    def _reconcile_stale_repair(self) -> RepairAction:
        """Clear a repair a previous session left behind, once.

        The repair is persistent so it outlives a restart, but `_repair_created`
        does not — without this, a stale issue would linger forever whenever the
        cloud recovered before this process ever saw an outage. One-shot: after it,
        any issue present was raised by this session and is tracked properly.
        """
        if self._repair_reconciled:
            return RepairAction.NONE
        self._repair_reconciled = True
        return RepairAction.CLEAR
