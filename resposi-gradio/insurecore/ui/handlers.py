"""Form handlers for the Gradio demo.

They take the raw values a form produces (text and numbers), call the domain layer and
return display-ready results. There is no Gradio import here, so they are unit-testable.
Money is parsed through ``str`` so a float never reaches the domain layer.
"""

from datetime import date
from decimal import Decimal, InvalidOperation

from ..domain import rating, workflow
from ..domain.errors import Conflict, DomainError
from ..domain.money import money
from ..domain.rules import RULES, ProductRules, rules_for

PRODUCTS = tuple(dict.fromkeys(r.product for r in RULES))
STATES = tuple(workflow.TRANSITIONS)

DECISION_TEXT = {
    rating.ELIGIBLE: "Eligible: this risk can be offered",
    rating.REFER: "Referred: an underwriter must decide",
    rating.DECLINE: "Declined",
}


# --- parsing and formatting ------------------------------------------------------------

def parse_date(text: str | None, label: str, *, optional: bool = False) -> date | None:
    text = (text or "").strip()
    if not text:
        if optional:
            return None
        raise DomainError(f"{label} is required")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise DomainError(f"{label} must be a date written like 2026-01-31") from None


def to_money(value: float | int | str | None, label: str) -> Decimal:
    if value is None or str(value).strip() == "":
        raise DomainError(f"{label} is required")
    try:
        return money(Decimal(str(value).replace(",", "").strip()))
    except InvalidOperation:
        raise DomainError(f"{label} must be a number") from None


def fmt(value: Decimal) -> str:
    return f"{value:,.2f}"


def _label(code: str) -> str:
    return code.replace("_", " ")


# --- choices shown in the forms --------------------------------------------------------

def latest_rules(product: str) -> ProductRules:
    return max((r for r in RULES if r.product == product), key=lambda r: r.effective_from)


def product_choices() -> list[tuple[str, str]]:
    return [(latest_rules(p).name, p) for p in PRODUCTS]


def deductible_choices(product: str) -> list[str]:
    return [str(d) for d in sorted(latest_rules(product).deductibles)]


def peril_choices(product: str) -> list[tuple[str, str]]:
    return [(_label(p), p) for p in latest_rules(product).perils]


def exclusion_choices(product: str) -> list[tuple[str, str]]:
    return [(_label(e), e) for e in latest_rules(product).exclusions]


# --- quote -----------------------------------------------------------------------------

def quote_view(
    product: str,
    sum_insured: float | str | None,
    deductible: str | float | None,
    date_of_birth: str,
    start_date: str,
    prior_claims: float | None,
) -> tuple[str, list[list[str]]]:
    start = parse_date(start_date, "Start date")
    born = parse_date(date_of_birth, "Date of birth")
    rules = rules_for(product, start)
    result = rating.quote(
        rules,
        sum_insured=to_money(sum_insured, "Sum insured"),
        deductible=to_money(deductible, "Deductible"),
        date_of_birth=born,
        start_date=start,
        prior_claims=int(prior_claims or 0),
    )
    summary = f"### {DECISION_TEXT[result.decision]}\n**{rules.name}**, rules {result.rule_version}"
    if result.reasons:
        summary += "\n\n" + "\n".join(f"- {reason}" for reason in result.reasons)
    rows = [
        ["Premium", fmt(result.premium)],
        [f"Tax ({rules.tax_rate:.0%})", fmt(result.tax)],
        ["Total", fmt(result.total)],
    ]
    return summary, rows


# --- claim assessment ------------------------------------------------------------------

def claim_view(
    product: str,
    policy_start: str,
    policy_end: str,
    cover_inception: str,
    cancelled_from: str | None,
    incident_date: str,
    reported_date: str,
    peril: str,
    circumstances: list[str] | None,
    claimed: float | str | None,
    sum_insured: float | str | None,
    deductible: str | float | None,
    already_approved: float | str | None,
) -> str:
    start = parse_date(policy_start, "Policy start")
    rules = rules_for(product, start)
    result = rating.assess_claim(
        rules,
        policy_start=start,
        policy_end=parse_date(policy_end, "Policy end"),
        cover_inception=parse_date(cover_inception, "Cover inception"),
        cancelled_from=parse_date(cancelled_from, "Cancelled from", optional=True),
        incident_date=parse_date(incident_date, "Incident date"),
        reported_date=parse_date(reported_date, "Reported date"),
        peril=peril,
        circumstances=set(circumstances or ()),
        claimed=to_money(claimed, "Claimed amount"),
        sum_insured=to_money(sum_insured, "Sum insured"),
        deductible=to_money(deductible, "Deductible"),
        already_approved=to_money(already_approved or 0, "Already approved"),
    )
    if result.eligible:
        head = f"### Payable: {fmt(result.payable)}"
    else:
        head = "### Not payable"
    text = f"{head}\nRules {result.rule_version}"
    if result.reasons:
        text += "\n\n" + "\n".join(f"- {reason}" for reason in result.reasons)
    return text


# --- mid-term endorsement --------------------------------------------------------------

def endorsement_view(
    old_total: float | str | None,
    new_total: float | str | None,
    effective: str,
    start: str,
    end: str,
) -> str:
    amount = rating.pro_rata_adjustment(
        to_money(old_total, "Old annual total"),
        to_money(new_total, "New annual total"),
        effective=parse_date(effective, "Effective date"),
        start=parse_date(start, "Term start"),
        end=parse_date(end, "Term end"),
    )
    if amount > 0:
        return f"### Additional charge: {fmt(amount)}"
    if amount < 0:
        return f"### Refund: {fmt(-amount)}"
    return "### No change in premium"


# --- claim workflow --------------------------------------------------------------------

def transitions_table() -> list[list[str]]:
    return [
        [state, ", ".join(sorted(targets)) or "none (final state)"]
        for state, targets in workflow.TRANSITIONS.items()
    ]


def check_move(current: str, target: str) -> str:
    try:
        workflow.ensure_transition(current, target)
    except Conflict as exc:
        return f"**Rejected.** {exc.message}."
    return f"**Allowed.** A claim in {current} can move to {target}."


# --- rule catalogue --------------------------------------------------------------------

RULES_HEADERS = [
    "Product", "Version", "Effective from", "Base rate", "Min premium", "Sum insured",
    "Ages", "Deductibles", "Perils", "Exclusions", "Waiting days", "Refer at prior claims",
    "Decline at prior claims", "Refer above sum insured", "Tax",
]


def rules_table() -> list[list[str]]:
    return [
        [
            r.name, r.version, r.effective_from.isoformat(), f"{r.base_rate:.2%}",
            f"{r.min_premium:,.0f}", f"{r.min_sum_insured:,.0f} to {r.max_sum_insured:,.0f}",
            f"{r.min_age} to {r.max_age}",
            ", ".join(f"{d:,.0f} (x{m})" for d, m in sorted(r.deductibles.items())),
            ", ".join(_label(p) for p in r.perils),
            ", ".join(_label(e) for e in r.exclusions),
            str(r.waiting_period_days), str(r.referral_prior_claims),
            str(r.decline_prior_claims), f"{r.referral_sum_insured:,.0f}", f"{r.tax_rate:.0%}",
        ]
        for r in RULES
    ]
