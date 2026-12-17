---
title: InsureCore
emoji: 🛡️
colorFrom: blue
colorTo: indigo
sdk: gradio
sdk_version: 6.33.1
python_version: "3.12"
app_file: app.py
pinned: false
---

# InsureCore (Reflex edition)

Digital insurance policy, underwriting and claims platform. **Synthetic data only.**
Work in progress; see commit history.

## Gradio demo (Hugging Face Spaces)

`app.py` is a Gradio front end over the real rules in `insurecore/domain`: quotes and
underwriting decisions, claim eligibility and payable amount, pro-rata policy changes,
the claim state machine and the product rule catalogue. It needs no database and stores
nothing, so it runs on a free Space.

Run it locally:

```bash
pip install -r requirements.txt
python app.py
```

Deploy: create a Space with the **Gradio** SDK and push this repository to it. The YAML
block at the top of this file is the Space configuration.

## Full stack

`requirements-full.txt` holds the dependencies of the full platform (PostgreSQL schema,
migrations, API). Tests and tooling: `pip install -r requirements-dev.txt && pytest`.
