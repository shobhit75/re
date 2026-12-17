# InsureCore on Render

The existing Render web service is connected to this repository at the repository root.
The application source currently lives in `resposi-gradio/`, so the root `app.py` adds
that directory to Python's import path and exposes the Gradio app on `0.0.0.0:$PORT`.

The root `requirements.txt` forwards to the app's pinned Gradio dependency.
`requirements.txttxt` is a temporary compatibility file for the currently configured
Render build command (`pip install -r requirements.txttxt`). Once the Render build
command is corrected to `pip install -r requirements.txt`, this shim can be removed.

This is a demo with synthetic inputs only. It has no database, does not persist visitor
entries, and must not be used for real insurance decisions or sensitive personal data.
