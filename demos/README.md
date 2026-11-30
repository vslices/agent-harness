# Visual demo

The existing composition E2E captures four real Avalonia/Skia frames from the actual window, using the real runtime and scripted in-memory loopback inference. No model weights, GPU or remote desktop required. Frames are generated in artifacts/visual-demo and uploaded as the agent-harness-visual-demo CI artifact. These are screenshots, not an interactive remote session.

Run scripts/Prepare.ps1 -ForE2E then uv run --no-project --python 3.12 python tests/run_composition_e2e.py on Windows. No production UI changes. Existing E2E assertions remain intact.
