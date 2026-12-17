from datetime import date
from decimal import Decimal as D

import pytest

from insurecore.domain import rating, workflow
from insurecore.domain.errors import Conflict, DomainError
from insurecore.domain.money import money
from insurecore.domain.rules import rules_for

MOTOR = rules_for("MOTOR", date(2026, 1, 1))
HOME = rules_for("HOME", date(2026, 1, 1))


def make_quote(**over):
    args = dict(sum_insured=D("500000"), deductible=D("1000"),
                date_of_birth=date(1990, 5, 1), start_date=date(2026, 1, 1))
    return rating.quote(MOTOR, **(args | over))


def test_premium_is_exact_decimal():
    q = make_quote()
    assert (q.premium, q.tax, q.total) == (D("15000.00"), D("2700.00"), D("17700.00"))
    assert q.decision == rating.ELIGIBLE and q.rule_version == "MOTOR-2025.1"


def test_young_driver_loading_and_deductible_discount():
    assert make_quote(date_of_birth=date(2004, 1, 1)).premium == D("20250.00")
    assert make_quote(deductible=D("5000")).premium == D("13800.00")


@pytest.mark.parametrize("over,decision", [
    ({"prior_claims": 2}, rating.REFER),
    ({"prior_claims": 5}, rating.DECLINE),
    ({"sum_insured": D("3000000")}, rating.REFER),
    ({"sum_insured": D("10")}, rating.DECLINE),
    ({"date_of_birth": date(2012, 1, 1)}, rating.DECLINE),
])
def test_underwriting_decisions(over, decision):
    assert make_quote(**over).decision == decision


def test_invalid_inputs():
    with pytest.raises(DomainError):
        make_quote(deductible=D("123"))
    with pytest.raises(DomainError):
        make_quote(prior_claims=-1)
    with pytest.raises(TypeError):
        money(1.5)


def assess(rules=MOTOR, **over):
    args = dict(policy_start=date(2026, 1, 1), policy_end=date(2026, 12, 31),
                cover_inception=date(2026, 1, 1), cancelled_from=None,
                incident_date=date(2026, 6, 1), reported_date=date(2026, 6, 2),
                peril="collision", circumstances=set(), claimed=D("40000"),
                sum_insured=D("500000"), deductible=D("1000"))
    return rating.assess_claim(rules, **(args | over))


def test_payable_is_claim_less_deductible():
    assert assess().payable == D("39000.00")


@pytest.mark.parametrize("day,ok", [
    (date(2025, 12, 31), False), (date(2026, 1, 1), True),
    (date(2026, 12, 31), True), (date(2027, 1, 1), False),
])
def test_policy_period_boundaries(day, ok):
    assert assess(incident_date=day, reported_date=date(2027, 2, 1)).eligible is ok


@pytest.mark.parametrize("over,fragment", [
    ({"peril": "earthquake"}, "not covered"),
    ({"circumstances": {"drunk_driving"}}, "Excluded"),
    ({"cancelled_from": date(2026, 6, 1)}, "cancelled"),
    ({"already_approved": D("500000")}, "exhausted"),
    ({"claimed": D("1000")}, "deductible"),
    ({"reported_date": date(2026, 5, 1)}, "future"),
])
def test_ineligible_claims_pay_nothing(over, fragment):
    result = assess(**over)
    assert not result.eligible and result.payable == D("0")
    assert any(fragment in r for r in result.reasons)


def test_coverage_limit_caps_payout():
    assert assess(claimed=D("900000"), already_approved=D("100000")).payable == D("400000.00")


def test_waiting_period_boundary():
    base = dict(rules=HOME, peril="fire", sum_insured=D("1000000"), deductible=D("2000"))
    assert not assess(**base, incident_date=date(2026, 1, 15)).eligible
    assert assess(**base, incident_date=date(2026, 1, 16)).eligible


def test_pro_rata_adjustment_charge_and_refund():
    term = dict(effective=date(2026, 7, 2), start=date(2026, 1, 1), end=date(2026, 12, 31))
    assert rating.pro_rata_adjustment(D("1000"), D("2000"), **term) == D("501.37")
    assert rating.pro_rata_adjustment(D("2000"), D("1000"), **term) == D("-501.37")


def test_state_machine_rejects_double_approval():
    workflow.ensure_transition(workflow.IN_REVIEW, workflow.APPROVED)
    with pytest.raises(Conflict):
        workflow.ensure_transition(workflow.APPROVED, workflow.APPROVED)
