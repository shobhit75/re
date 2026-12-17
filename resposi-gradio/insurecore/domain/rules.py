"""Versioned product rules.

A published version is never edited. To change pricing or eligibility, add a new
version with a later ``effective_from``. Policies store the version they were
priced with, so old policies and claims are always evaluated reproducibly.
"""

from dataclasses import dataclass
from datetime import date
from decimal import Decimal as D

from .errors import DomainError


@dataclass(frozen=True)
class ProductRules:
    product: str
    name: str
    version: str
    effective_from: date
    base_rate: D  # annual premium as a fraction of sum insured
    min_premium: D
    min_sum_insured: D
    max_sum_insured: D
    min_age: int
    max_age: int
    deductibles: dict[D, D]  # deductible amount -> premium multiplier
    perils: tuple[str, ...]
    exclusions: tuple[str, ...]
    waiting_period_days: int
    referral_prior_claims: int  # this many prior claims: underwriter must decide
    decline_prior_claims: int  # this many prior claims: declined
    referral_sum_insured: D  # above this: underwriter must decide
    tax_rate: D = D("0.18")


_COMMON_EXCLUSIONS = ("war", "intentional_damage", "wear_and_tear")

RULES: tuple[ProductRules, ...] = (
    ProductRules(
        product="MOTOR", name="Motor Comprehensive", version="MOTOR-2025.1",
        effective_from=date(2025, 1, 1), base_rate=D("0.0300"), min_premium=D("2500"),
        min_sum_insured=D("50000"), max_sum_insured=D("5000000"), min_age=18, max_age=75,
        deductibles={D("1000"): D("1.00"), D("5000"): D("0.92"), D("15000"): D("0.83")},
        perils=("collision", "theft", "fire", "flood"),
        exclusions=_COMMON_EXCLUSIONS + ("drunk_driving", "racing", "unlicensed_driver"),
        waiting_period_days=0, referral_prior_claims=2, decline_prior_claims=5,
        referral_sum_insured=D("2500000"),
    ),
    ProductRules(
        product="HOME", name="Home Protect", version="HOME-2025.1",
        effective_from=date(2025, 1, 1), base_rate=D("0.0015"), min_premium=D("1500"),
        min_sum_insured=D("500000"), max_sum_insured=D("50000000"), min_age=18, max_age=90,
        deductibles={D("2000"): D("1.00"), D("10000"): D("0.90"), D("25000"): D("0.80")},
        perils=("fire", "flood", "burglary", "earthquake"),
        exclusions=_COMMON_EXCLUSIONS + ("unoccupied_over_60_days",),
        waiting_period_days=15, referral_prior_claims=2, decline_prior_claims=4,
        referral_sum_insured=D("20000000"),
    ),
    ProductRules(
        product="TRAVEL", name="Travel Secure", version="TRAVEL-2025.1",
        effective_from=date(2025, 1, 1), base_rate=D("0.0040"), min_premium=D("500"),
        min_sum_insured=D("50000"), max_sum_insured=D("10000000"), min_age=1, max_age=80,
        deductibles={D("0"): D("1.00"), D("2500"): D("0.90")},
        perils=("trip_cancellation", "baggage_loss", "flight_delay"),
        exclusions=_COMMON_EXCLUSIONS + ("adventure_sports",),
        waiting_period_days=0, referral_prior_claims=3, decline_prior_claims=6,
        referral_sum_insured=D("5000000"),
    ),
)


def rules_for(product: str, on: date) -> ProductRules:
    """Latest rule version in force on a date."""
    matches = [r for r in RULES if r.product == product and r.effective_from <= on]
    if not matches:
        raise DomainError(f"No rules for product {product!r} on {on}", "unknown_product")
    return max(matches, key=lambda r: r.effective_from)


def rules_by_version(version: str) -> ProductRules:
    for rules in RULES:
        if rules.version == version:
            return rules
    raise DomainError(f"Unknown rule version {version!r}", "unknown_rule_version")
