"""Gradio front end for InsureCore, suitable for Hugging Face Spaces.

It runs the real pricing, eligibility and claim-workflow rules from ``insurecore.domain``.
Nothing is stored: there is no database, no login and no uploaded data, and every figure
on screen is computed from what the visitor types in. Synthetic data only.
"""

import functools

import gradio as gr

from ..domain.errors import DomainError
from . import handlers as h

INTRO = """# InsureCore
Try the underwriting, claims and policy-change rules of a digital insurance platform.
**Demo with synthetic data only. Nothing you enter is stored, and nothing here is
real insurance advice.**"""

DEFAULT_PRODUCT = "MOTOR"


def _guarded(fn):
    """Show domain errors (written for end users) as a normal Gradio error toast."""

    @functools.wraps(fn)
    def wrapper(*args):
        try:
            return fn(*args)
        except DomainError as exc:
            raise gr.Error(exc.message) from exc

    return wrapper


def _deductible_update(product: str):
    choices = h.deductible_choices(product)
    return gr.Dropdown(choices=choices, value=choices[0])


def _claim_choices_update(product: str):
    perils = h.peril_choices(product)
    return (
        _deductible_update(product),
        gr.Dropdown(choices=perils, value=perils[0][1]),
        gr.CheckboxGroup(choices=h.exclusion_choices(product), value=[]),
    )


def _quote_tab() -> None:
    gr.Markdown("Price a policy and see the underwriting decision.")
    with gr.Row():
        with gr.Column():
            product = gr.Dropdown(h.product_choices(), value=DEFAULT_PRODUCT, label="Product")
            sum_insured = gr.Number(500000, label="Sum insured", precision=2)
            deductible = gr.Dropdown(
                h.deductible_choices(DEFAULT_PRODUCT), value="1000", label="Deductible"
            )
            born = gr.Textbox("1990-05-01", label="Date of birth (YYYY-MM-DD)")
            start = gr.Textbox("2026-01-01", label="Cover start date (YYYY-MM-DD)")
            prior = gr.Number(0, label="Prior claims", precision=0, minimum=0)
            go = gr.Button("Get quote", variant="primary")
        with gr.Column():
            summary = gr.Markdown()
            table = gr.Dataframe(headers=["Item", "Amount"], interactive=False)
    product.change(_deductible_update, product, deductible)
    go.click(
        _guarded(h.quote_view),
        [product, sum_insured, deductible, born, start, prior],
        [summary, table],
    )


def _claim_tab() -> None:
    gr.Markdown("Check whether a claim is payable under the policy's product rules.")
    perils = h.peril_choices(DEFAULT_PRODUCT)
    with gr.Row():
        with gr.Column():
            product = gr.Dropdown(h.product_choices(), value=DEFAULT_PRODUCT, label="Product")
            policy_start = gr.Textbox("2026-01-01", label="Policy start (YYYY-MM-DD)")
            policy_end = gr.Textbox("2026-12-31", label="Policy end (YYYY-MM-DD)")
            inception = gr.Textbox(
                "2026-01-01",
                label="Cover inception (YYYY-MM-DD)",
                info="Start of the first term in an unbroken renewal chain.",
            )
            cancelled = gr.Textbox(
                "", label="Cancelled from (YYYY-MM-DD, leave empty if not cancelled)"
            )
            sum_insured = gr.Number(500000, label="Sum insured", precision=2)
            deductible = gr.Dropdown(
                h.deductible_choices(DEFAULT_PRODUCT), value="1000", label="Deductible"
            )
            approved = gr.Number(0, label="Already approved on this policy", precision=2)
        with gr.Column():
            incident = gr.Textbox("2026-06-01", label="Incident date (YYYY-MM-DD)")
            reported = gr.Textbox("2026-06-02", label="Reported date (YYYY-MM-DD)")
            peril = gr.Dropdown(perils, value=perils[0][1], label="Peril")
            circumstances = gr.CheckboxGroup(
                h.exclusion_choices(DEFAULT_PRODUCT),
                label="Circumstances that apply",
            )
            claimed = gr.Number(40000, label="Claimed amount", precision=2)
            go = gr.Button("Assess claim", variant="primary")
            result = gr.Markdown()
    product.change(_claim_choices_update, product, [deductible, peril, circumstances])
    go.click(
        _guarded(h.claim_view),
        [product, policy_start, policy_end, inception, cancelled, incident, reported,
         peril, circumstances, claimed, sum_insured, deductible, approved],
        result,
    )


def _endorsement_tab() -> None:
    gr.Markdown(
        "A mid-term change is charged or refunded pro rata for the days left in the term."
    )
    with gr.Row():
        with gr.Column():
            old = gr.Number(1000, label="Old annual total", precision=2)
            new = gr.Number(2000, label="New annual total", precision=2)
            effective = gr.Textbox("2026-07-02", label="Change effective (YYYY-MM-DD)")
            start = gr.Textbox("2026-01-01", label="Term start (YYYY-MM-DD)")
            end = gr.Textbox("2026-12-31", label="Term end (YYYY-MM-DD)")
            go = gr.Button("Calculate", variant="primary")
        with gr.Column():
            result = gr.Markdown()
    go.click(_guarded(h.endorsement_view), [old, new, effective, start, end], result)


def _workflow_tab() -> None:
    gr.Markdown(
        "A claim can only follow the moves below. Anything else is rejected, "
        "for example approving a claim twice."
    )
    gr.Dataframe(
        h.transitions_table(), headers=["From", "Can move to"], interactive=False
    )
    with gr.Row():
        current = gr.Dropdown(h.STATES, value="IN_REVIEW", label="Current state")
        target = gr.Dropdown(h.STATES, value="APPROVED", label="Move to")
    check = gr.Button("Check move", variant="primary")
    result = gr.Markdown()
    check.click(h.check_move, [current, target], result)


def _rules_tab() -> None:
    gr.Markdown(
        "Published rule versions are never edited. A policy keeps the version it was "
        "priced with, so old quotes and claims can always be reproduced."
    )
    gr.Dataframe(h.rules_table(), headers=h.RULES_HEADERS, interactive=False)


def build_demo() -> gr.Blocks:
    with gr.Blocks(title="InsureCore") as demo:
        gr.Markdown(INTRO)
        with gr.Tab("Quote"):
            _quote_tab()
        with gr.Tab("Claim check"):
            _claim_tab()
        with gr.Tab("Policy change"):
            _endorsement_tab()
        with gr.Tab("Claim workflow"):
            _workflow_tab()
        with gr.Tab("Product rules"):
            _rules_tab()
    return demo
