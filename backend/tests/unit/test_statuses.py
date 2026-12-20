import pytest

from smartlogistics.domain.statuses import (
    ALLOWED_TRANSITIONS,
    MANUAL_TRANSITIONS,
    STATUS_LABELS,
    FailureReason,
    ParcelStatus as S,
    ReturnReason,
    TransitionError,
    allowed_manual_targets,
    check_transition,
    outcome_of,
    return_reason_after_failure,
)


def _code(current: S, target: S, **kwargs: object) -> str:
    with pytest.raises(TransitionError) as err:
        check_transition(current, target, **kwargs)  # type: ignore[arg-type]
    return err.value.code


def test_every_status_has_a_label_and_rules() -> None:
    assert set(STATUS_LABELS) == set(S)
    assert set(ALLOWED_TRANSITIONS) == set(S)
    for current, target in MANUAL_TRANSITIONS:
        assert target in ALLOWED_TRANSITIONS[current]


def test_manual_reception_is_allowed() -> None:
    check_transition(S.CREATED, S.RECEIVED, attempts=0, manual=True)


def test_run_steps_cannot_be_triggered_manually() -> None:
    assert _code(S.RECEIVED, S.ASSIGNED, attempts=0, manual=True) == "WORKFLOW_ONLY"
    assert _code(S.OUT_FOR_DELIVERY, S.DELIVERED, attempts=1, manual=True) == "WORKFLOW_ONLY"
    check_transition(S.RECEIVED, S.ASSIGNED, attempts=0)  # allowed through a run


def test_impossible_and_terminal_transitions() -> None:
    assert _code(S.CREATED, S.DELIVERED, attempts=0) == "INVALID_TRANSITION"
    assert _code(S.DELIVERED, S.RETURNING, attempts=1, return_reason=ReturnReason.OTHER) == "TERMINAL_STATUS"
    assert _code(S.CANCELLED, S.RECEIVED, attempts=0) == "TERMINAL_STATUS"


def test_third_failure_forbids_a_new_assignment() -> None:
    check_transition(S.FAILED_ATTEMPT, S.ASSIGNED, attempts=2)
    assert _code(S.FAILED_ATTEMPT, S.ASSIGNED, attempts=3) == "MAX_ATTEMPTS_REACHED"


def test_return_needs_a_reason_that_matches_the_attempts() -> None:
    assert _code(S.RECEIVED, S.RETURNING, attempts=0, manual=True) == "RETURN_REASON_REQUIRED"
    assert (
        _code(S.RECEIVED, S.RETURNING, attempts=0, manual=True, return_reason=ReturnReason.REFUSED)
        == "REASON_NOT_APPLICABLE"
    )
    check_transition(S.RECEIVED, S.RETURNING, attempts=0, manual=True, return_reason=ReturnReason.SELLER_CANCELLED)
    check_transition(S.FAILED_ATTEMPT, S.RETURNING, attempts=1, manual=True, return_reason=ReturnReason.REFUSED)


def test_allowed_manual_targets() -> None:
    assert allowed_manual_targets(S.CREATED, 0) == [S.RECEIVED, S.CANCELLED]
    assert allowed_manual_targets(S.FAILED_ATTEMPT, 1) == [S.RETURNING]
    assert allowed_manual_targets(S.OUT_FOR_DELIVERY, 1) == []
    assert allowed_manual_targets(S.DELIVERED, 1) == []


@pytest.mark.parametrize(
    ("status", "outcome"),
    [
        (S.DELIVERED, "DELIVERED"),
        (S.RETURNING, "RETURN"),
        (S.RETURNED, "RETURN"),
        (S.FAILED_ATTEMPT, "OPEN"),
        (S.CREATED, "EXCLUDED"),
        (S.CANCELLED, "EXCLUDED"),
    ],
)
def test_outcome_of(status: S, outcome: str) -> None:
    assert outcome_of(status) == outcome


def test_return_reason_after_third_failure() -> None:
    assert return_reason_after_failure(FailureReason.WRONG_ADDRESS) is ReturnReason.WRONG_ADDRESS
    assert return_reason_after_failure(FailureReason.ABSENT) is ReturnReason.UNREACHABLE
