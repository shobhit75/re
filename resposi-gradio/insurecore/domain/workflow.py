"""Claim state machine. Any transition not listed here is rejected."""

from .errors import Conflict

INCOMPLETE = "INCOMPLETE"
SUBMITTED = "SUBMITTED"
IN_REVIEW = "IN_REVIEW"
APPROVED = "APPROVED"
REJECTED = "REJECTED"
APPEALED = "APPEALED"
SETTLEMENT_PENDING = "SETTLEMENT_PENDING"
SETTLED = "SETTLED"
WITHDRAWN = "WITHDRAWN"

TRANSITIONS: dict[str, frozenset[str]] = {
    INCOMPLETE: frozenset({SUBMITTED, WITHDRAWN}),
    SUBMITTED: frozenset({IN_REVIEW, WITHDRAWN}),
    IN_REVIEW: frozenset({APPROVED, REJECTED, INCOMPLETE}),
    APPROVED: frozenset({SETTLEMENT_PENDING}),
    REJECTED: frozenset({APPEALED}),
    APPEALED: frozenset({IN_REVIEW}),
    SETTLEMENT_PENDING: frozenset({SETTLED}),
    SETTLED: frozenset(),
    WITHDRAWN: frozenset(),
}


def ensure_transition(current: str, target: str) -> None:
    if target not in TRANSITIONS.get(current, frozenset()):
        raise Conflict(f"A claim in {current} cannot move to {target}", "invalid_transition")
