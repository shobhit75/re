"""Render entry point for the InsureCore Gradio demo."""

import os
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent / "resposi-gradio"
sys.path.insert(0, str(PROJECT_DIR))

from insurecore.ui.gradio_app import build_demo  # noqa: E402


demo = build_demo()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "10000"))
    demo.launch(server_name="0.0.0.0", server_port=port, share=False)
