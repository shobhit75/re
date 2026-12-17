# InsureCore — Gradio demo

InsureCore is a small Gradio demonstration of insurance quote rating, underwriting referrals, claim eligibility and payable-amount calculations, pro-rata policy endorsements, workflow transitions, and versioned product rules.

The application source and tests live in [`resposi-gradio/`](resposi-gradio/). It uses synthetic examples only; it is not an insurance administration system and must not be used to make real coverage or claims decisions or to process sensitive personal data.

## Run locally

```bash
python -m pip install -r requirements.txt
python app.py
```

The root `app.py` adds `resposi-gradio/` to Python's import path and binds Gradio to `0.0.0.0:$PORT` (default `10000`) for Render. The root `requirements.txt` points to the app's pinned Gradio dependency.

## Tests

```bash
python -m pip install -r resposi-gradio/requirements-dev.txt
python -m pytest -q resposi-gradio/tests
```

## Render deployment

The existing Render service is connected to this repository's `main` branch and currently starts with `python app.py`. The service's configured build command contains a filename typo: `pip install -r requirements.txttxt`. The root `requirements.txttxt` file is a compatibility shim that delegates to `requirements.txt`, so the current command can complete without changing the service settings. Once the Render build command is corrected to `pip install -r requirements.txt`, the shim can be deleted.

`.python-version` pins the native Python runtime to 3.12, matching the Python target declared by the original app. No database or persistent storage is required by this Gradio demo.
