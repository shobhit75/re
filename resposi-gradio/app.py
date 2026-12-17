"""Entry point for Hugging Face Spaces (Gradio SDK). Run locally with: python app.py"""

from insurecore.ui.gradio_app import build_demo

demo = build_demo()

if __name__ == "__main__":
    demo.launch()
