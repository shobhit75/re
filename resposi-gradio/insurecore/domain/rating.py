"""Premium, eligibility and claim calculations. Pure functions, no I/O."""

from dataclasses import dataclass
from datetime import date, timedelta
from decimal import Decimal

from .errors import DomainError
from .money import ZERO, money
from .rules import ProductRules

ELIGIBLE, REFER, DECLINE = "ELIGIBLE", "REFER", "DECLINE"


@dataclass(frozen=True)
class Quote:
    decision: str
    reasons: tuple[str, ...]
    premium: Decimal
    tax: Decimal
    total: Decimal
    rule_version: str


@dataclass(frozen=True)
class ClaimResult:
    eligible: bool
    reasons: tuple[str, ...]
    payable: Decimal
    rule_version: str


def age_on(born: date, on: date) -> int:
    return on.year - born.year - ((on.month, on.day) < (born.month, born.day))


def _age_factor(rules: ProductRules, age: int) -> Decimal:
    if rules.product == "MOTOR" and age < 25:
        return Decimal("1.35")
    if age >= 65:
        return Decimal("1.20")
    return Decimal("1.00")


def quote(
    rules: ProductRules,
    *,
    sum_insured: Decimal,
    deductible: Decimal,
    date_of_birth: date,
    start_date: date,
    prior_claims: int = 0,
) -> Quote:
    sum_insured, deductible = money(sum_insured), money(deductible)
    if prior_claims < 0:
        raise DomainError("prior_claims cannot be negative")
    if deductible not in rules.deductibles:
        allowed = ", ".join(str(d) for d in sorted(rules.deductibles))
        raise DomainError(f"Deductible must be one of: {allowed}", "invalid_deductible")

    declines: list[str] = []
    referrals: list[str] = []
    age = age_on(date_of_birth, start_date)
    if not rules.min_age <= age <= rules.max_age:
        declines.append(f"Age {age} is outside {rules.min_age}-{rules.max_age}")
    if not rules.min_sum_insured <= sum_insured <= rules.max_sum_insured:
        declines.append(
            f"Sum insured must be between {rules.min_sum_insured} and {rules.max_sum_insured}"
        )
    if prior_claims >= rules.decline_prior_claims:
        declines.append(f"{prior_claims} prior claims exceeds the underwriting limit")
    elif prior_claims >= rules.referral_prior_claims:
        referrals.append(f"{prior_claims} prior claims needs underwriter review")
    if sum_insured > rules.referral_sum_insured:
        referrals.append("High sum insured needs underwriter review")

    loading = Decimal("1") + Decimal("0.10") * min(prior_claims, 5)
    raw = sum_insured * rules.base_rate * _age_factor(rules, age) * loading
    premium = max(money(raw * rules.deductibles[deductible]), money(rules.min_premium))
    tax = money(premium * rules.tax_rate)
    decision = DECLINE if declines else REFER if referrals else ELIGIBLE
    return Quote(
        decision, tuple(declines + referrals), premium, tax, money(premium + tax), rules.version
    )


def pro_rata_adjustment(
    old_total: Decimal, new_total: Decimal, *, effective: date, start: date, end: date
) -> Decimal:
    """Extra charge (positive) or refund (negative) for a mid-term endorsement."""
    if not start <= effective <= end:
        raise DomainError("Endorsement date must fall inside the policy term")
    remaining = (end - effective).days + 1
    term = (end - start).days + 1
    return money((money(new_total) - money(old_total)) * remaining / term)


def assess_claim(
    rules: ProductRules,
    *,
    policy_start: date,
    policy_end: date,
    cover_inception: date,
    cancelled_from: date | None,
    incident_date: date,
    reported_date: date,
    peril: str,
    circumstances: set[str],
    claimed: Decimal,
    sum_insured: Decimal,
    deductible: Decimal,
    already_approved: Decimal = ZERO,
) -> ClaimResult:
    """Check eligibility and compute the maximum payable amount.

    ``cover_inception`` is the start of the first term in an unbroken renewal chain,
    so the waiting period is not applied again on renewal.
    """
    claimed = money(claimed)
    if claimed <= ZERO:
        raise DomainError("Claimed amount must be positive")

    reasons: list[str] = []
    if incident_date > reported_date:
        reasons.append("Incident date is in the future")
    if not policy_start <= incident_date <= policy_end:
        reasons.append("Incident is outside the policy period")
    if cancelled_from and incident_date >= cancelled_from:
        reasons.append("Policy was cancelled before the incident")
    if peril not in rules.perils:
        reasons.append(f"Peril '{peril}' is not covered")
    for item in sorted(circumstances & set(rules.exclusions)):
        reasons.append(f"Excluded: {item.replace('_', ' ')}")
    waiting_ends = cover_inception + timedelta(days=rules.waiting_period_days)
    if cover_inception <= incident_date < waiting_ends:
        reasons.append(f"Within the {rules.waiting_period_days}-day waiting period")

    remaining = max(money(sum_insured) - money(already_approved), ZERO)
    if remaining == ZERO:
        reasons.append("Sum insured is exhausted")
    payable = max(min(claimed - money(deductible), remaining), ZERO)
    if not reasons and payable == ZERO:
        reasons.append("Claimed amount does not exceed the deductible")
    return ClaimResult(
        not reasons, tuple(reasons), payable if not reasons else ZERO, rules.version
    )
