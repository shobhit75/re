from decimal import Decimal as D

import pytest

from insurecore.domain.errors import DomainError
from insurecore.domain.rules import RULES
from insurecore.ui import handlers as h


def quote(**over):
    args = dict(product="MOTOR", sum_insured=500000, deductible="1000",
                date_of_birth="1990-05-01", start_date="2026-01-01", prior_claims=0)
    return h.quote_view(**(args | over))


def test_quote_matches_domain_numbers():
    summary, rows = quote()
    assert "Eligible" in summary and "MOTOR-2025.1" in summary
    assert rows == [["Premium", "15,000.00"], ["Tax (18%)", "2,700.00"], ["Total", "17,700.00"]]


def test_quote_lists_referral_reasons():
    summary, _ = quote(prior_claims=2)
    assert "Referred" in summary and "underwriter" in summary


@pytest.mark.parametrize("over,fragment", [
    ({"start_date": "01/01/2026"}, "date"),
    ({"date_of_birth": ""}, "required"),
    ({"sum_insured": "lots"}, "number"),
    ({"deductible": "123"}, "Deductible must be one of"),
    ({"prior_claims": -1}, "negative"),
    ({"start_date": "2024-01-01"}, "No rules"),
])
def test_quote_input_errors_are_domain_errors(over, fragment):
    with pytest.raises(DomainError, match=fragment):
        quote(**over)


def claim(**over):
    args = dict(product="MOTOR", policy_start="2026-01-01", policy_end="2026-12-31",
                cover_inception="2026-01-01", cancelled_from="", incident_date="2026-06-01",
                reported_date="2026-06-02", peril="collision", circumstances=[],
                claimed=40000, sum_insured=500000, deductible="1000", already_approved=0)
    return h.claim_view(**(args | over))


def test_claim_payable_is_claim_less_deductible():
    assert "Payable: 39,000.00" in claim()


def test_claim_exclusion_blocks_payment():
    text = claim(circumstances=["drunk_driving"])
    assert "Not payable" in text and "Excluded: drunk driving" in text


def test_claim_blank_cancellation_means_not_cancelled():
    assert "Payable" in claim(cancelled_from=None)
    assert "cancelled" in claim(cancelled_from="2026-05-01")


def test_endorsement_charge_and_refund():
    term = dict(effective="2026-07-02", start="2026-01-01", end="2026-12-31")
    assert "Additional charge: 501.37" in h.endorsement_view(1000, 2000, **term)
    assert "Refund: 501.37" in h.endorsement_view(2000, 1000, **term)
    assert "No change" in h.endorsement_view(1000, 1000, **term)


def test_endorsement_outside_term_is_rejected():
    with pytest.raises(DomainError, match="inside the policy term"):
        h.endorsement_view(1000, 2000, "2027-02-01", "2026-01-01", "2026-12-31")


def test_workflow_moves():
    assert h.check_move("IN_REVIEW", "APPROVED").startswith("**Allowed.**")
    assert h.check_move("APPROVED", "APPROVED").startswith("**Rejected.**")
    assert len(h.transitions_table()) == len(h.STATES)


def test_form_choices_follow_product_rules():
    assert h.deductible_choices("TRAVEL") == ["0", "2500"]
    assert ("collision", "collision") in h.peril_choices("MOTOR")
    assert ("drunk driving", "drunk_driving") in h.exclusion_choices("MOTOR")
    assert [p for _, p in h.product_choices()] == ["MOTOR", "HOME", "TRAVEL"]


def test_rules_table_has_a_row_per_rule_version():
    rows = h.rules_table()
    assert len(rows) == len(RULES)
    assert all(len(row) == len(h.RULES_HEADERS) for row in rows)


def test_money_never_goes_through_float():
    assert h.to_money(0.1, "x") == D("0.10")
    assert h.to_money("1,234.5", "x") == D("1234.50")
