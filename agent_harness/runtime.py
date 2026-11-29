"""Run-scoped, provider-independent authorization and delegation control plane."""

from __future__ import annotations

import asyncio
import math
import time
from collections.abc import Awaitable, Callable, Iterable
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any, Never, Protocol
from uuid import uuid4

Object = dict[str, Any]


class Contract(Protocol):
    """An authoritative object contract; validate raises ValueError on mismatch."""

    @property
    def schema(self) -> Object: ...

    def validate(self, value: object) -> Object: ...


class DelegationRejected(Exception):
    """A stable failure code, safe to return to the principal without raw payloads."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


@dataclass(frozen=True)
class Scope:
    """Runtime-issued execution identity; never accepted as model tool input."""

    execution_id: str
    capability_id: str
    model_id: str
    parent_id: str | None
    depth: int
    allowed: frozenset[str]


Worker = Callable[[Scope, Object], Awaitable[object]]


@dataclass(frozen=True)
class Capability:
    id: str
    description: str
    model_id: str
    request: Contract
    response: Contract
    worker: Worker
    allowed_delegates: frozenset[str] = field(default_factory=frozenset)


@dataclass(frozen=True)
class Policy:
    allowed: frozenset[str]
    max_attempts: int = 4
    max_depth: int = 1
    max_concurrency: int = 1
    wall_seconds: float = 60.0

    def __post_init__(self) -> None:
        for name in ('max_attempts', 'max_depth', 'max_concurrency'):
            value = getattr(self, name)
            if type(value) is not int or value < (1 if name == 'max_concurrency' else 0):
                raise ValueError(f'Invalid {name}')
        if not math.isfinite(self.wall_seconds) or self.wall_seconds <= 0:
            raise ValueError('wall_seconds must be finite and positive')


@dataclass(frozen=True)
class Event:
    sequence: int
    elapsed_seconds: float
    execution_id: str
    parent_id: str | None
    capability_id: str
    model_id: str | None
    depth: int
    outcome: str
    reason: str | None = None


@dataclass
class _Active:
    scope: Scope
    task: asyncio.Task[object]
    cancel_signal: asyncio.Future[None]
    cancelled: bool = False


class Runtime:
    """One principal run. The principal chooses; the runtime checks and executes.

    No engine/weights lifecycle operations. A concurrency slot remains occupied
    until the worker actually stops, including after a cancellation request.
    Use one asyncio event loop; Python application code is trusted, model input is not.
    """

    def __init__(self, capabilities: Iterable[Capability], policy: Policy) -> None:
        items = list(capabilities)
        self._capabilities = {c.id: c for c in items}
        if len(items) != len(self._capabilities) or any(not c.id or not c.model_id for c in items):
            raise ValueError('Capability IDs must be unique and model IDs nonempty')
        known = self._capabilities.keys()
        if not policy.allowed <= known or any(not c.allowed_delegates <= known for c in items):
            raise ValueError('Policy references unknown capabilities')
        self.policy = policy
        self._start = time.monotonic()
        self._deadline = self._start + policy.wall_seconds
        self._active: dict[str, _Active] = {}
        self._events: list[Event] = []
        self._attempts = 0
        self._closed = False

    @property
    def events(self) -> tuple[Event, ...]:
        return tuple(self._events)

    @property
    def active_ids(self) -> tuple[str, ...]:
        return tuple(self._active)

    @property
    def has_running_workers(self) -> bool:
        return any(not active.task.done() for active in self._active.values())

    @property
    def attempts(self) -> int:
        return self._attempts

    def _authority(self, parent: Scope | None) -> frozenset[str]:
        if parent is None:
            return self.policy.allowed
        active = self._active.get(parent.execution_id)
        if active is None or active.scope is not parent or active.cancelled or active.task.done():
            raise DelegationRejected('invalid_parent')
        return parent.allowed

    def list_capabilities(self, parent: Scope | None = None) -> list[Object]:
        allowed = self._authority(parent)
        if self._closed or time.monotonic() >= self._deadline:
            return []
        return [
            {'id': c.id, 'description': c.description, 'request_schema': deepcopy(c.request.schema),
             'response_schema': deepcopy(c.response.schema)}
            for c in self._capabilities.values() if c.id in allowed
        ]

    def _event(self, scope: Scope, outcome: str, reason: str | None = None) -> None:
        self._events.append(Event(
            len(self._events) + 1, time.monotonic() - self._start, scope.execution_id,
            scope.parent_id, scope.capability_id, scope.model_id or None, scope.depth, outcome, reason,
        ))

    def _reject(self, scope: Scope, code: str) -> Never:
        self._event(scope, 'rejected', code)
        raise DelegationRejected(code)

    def _cancel(self, active: _Active) -> None:
        if active.cancelled:
            return
        active.cancelled = True
        active.cancel_signal.set_result(None)
        active.task.cancel()
        self._cancel_children(active.scope.execution_id)

    def _cancel_children(self, execution_id: str) -> None:
        for child in tuple(self._active.values()):
            if child.scope.parent_id == execution_id:
                self._cancel(child)

    def cancel(self, execution_id: str) -> bool:
        """Host-only cancellation. No late result becomes a successful contribution."""
        active = self._active.get(execution_id)
        if active is None:
            return False
        self._cancel(active)
        return True

    def close(self) -> None:
        """Prevent further delegation and request cancellation of active workers."""
        self._closed = True
        for active in tuple(self._active.values()):
            self._cancel(active)

    async def shutdown(self, grace_seconds: float = 1.0) -> bool:
        """Close and wait briefly; False means the host must not start another run."""
        if not math.isfinite(grace_seconds) or grace_seconds < 0:
            raise ValueError('Invalid shutdown grace')
        self.close()
        tasks = tuple(a.task for a in self._active.values())
        if not tasks:
            return True
        _, pending = await asyncio.wait(tasks, timeout=grace_seconds)
        return not pending

    def _forget(self, execution_id: str, task: asyncio.Task[object]) -> None:
        self._active.pop(execution_id, None)
        self._cancel_children(execution_id)
        if not task.cancelled():
            task.exception()  # also observe exceptions from timed-out/cancelled callers

    async def delegate(self, capability_id: str, payload: object, *, parent: Scope | None = None) -> Object:
        cap = self._capabilities.get(capability_id)
        scope = Scope(uuid4().hex, cap.id if cap else '<unknown>', cap.model_id if cap else '',
                      parent.execution_id if parent else None, parent.depth + 1 if parent else 1, frozenset())
        if self._closed:
            self._reject(scope, 'closed')
        if self._attempts >= self.policy.max_attempts:
            self._reject(scope, 'attempt_budget')
        # Denials and invalid requests consume the attempt budget as well.
        self._attempts += 1
        try:
            allowed = self._authority(parent)
        except DelegationRejected as exc:
            self._reject(scope, exc.code)
        if cap is None or capability_id not in allowed:
            self._reject(scope, 'not_authorized')
        if scope.depth > self.policy.max_depth:
            self._reject(scope, 'depth_budget')
        if time.monotonic() >= self._deadline:
            self._reject(scope, 'deadline')
        if len(self._active) >= self.policy.max_concurrency:
            self._reject(scope, 'concurrency_budget')
        try:
            request = cap.request.validate(payload)
        except ValueError as exc:
            self._event(scope, 'rejected', 'invalid_request')
            raise DelegationRejected('invalid_request') from exc

        if time.monotonic() >= self._deadline:
            self._reject(scope, 'deadline')
        scope = Scope(scope.execution_id, scope.capability_id, scope.model_id, scope.parent_id,
                      scope.depth, allowed & cap.allowed_delegates)
        registered = asyncio.Event()

        async def execute() -> object:
            await registered.wait()
            return await cap.worker(scope, request)

        task = asyncio.create_task(execute())
        active = _Active(scope, task, asyncio.get_running_loop().create_future())
        self._active[scope.execution_id] = active
        task.add_done_callback(lambda done: self._forget(scope.execution_id, done))
        self._event(scope, 'started')
        registered.set()
        try:
            async with asyncio.timeout(max(0.0, self._deadline - time.monotonic())):
                # wait does not cancel the worker when the caller is cancelled.
                await asyncio.wait((task, active.cancel_signal), return_when=asyncio.FIRST_COMPLETED)
        except TimeoutError as exc:
            self._cancel(active)
            self._event(scope, 'failed', 'deadline')
            raise DelegationRejected('deadline') from exc
        except asyncio.CancelledError:
            self._cancel(active)
            self._event(scope, 'cancelled', 'cancelled')
            raise

        if active.cancelled or self._closed or task.cancelled():
            self._event(scope, 'cancelled', 'cancelled')
            raise DelegationRejected('cancelled')
        try:
            raw = task.result()
        except Exception as exc:
            self._event(scope, 'failed', 'worker_failed')
            raise DelegationRejected('worker_failed') from exc
        if time.monotonic() >= self._deadline:
            self._event(scope, 'failed', 'deadline')
            raise DelegationRejected('deadline')
        try:
            result = cap.response.validate(raw)
        except ValueError as exc:
            self._event(scope, 'failed', 'invalid_response')
            raise DelegationRejected('invalid_response') from exc
        if time.monotonic() >= self._deadline:
            self._event(scope, 'failed', 'deadline')
            raise DelegationRejected('deadline')
        self._event(scope, 'succeeded')
        return result
