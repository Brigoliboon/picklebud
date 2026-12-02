# PickleBud architecture diagrams

System architecture and camera-to-timeline data-flow diagrams, in the same
style as the SignalScape diagrams: the Python `diagrams` library, Graphviz,
DejaVu Sans, and product icons.

In the PickleBud repo these files live at `docs/images/architecture/`.

## Generator

```bash
# Graphviz `dot` must be on PATH. A local prefix at `.gv/bin` next to this
# script, if present, is prepended automatically.

python3 -m venv .venv
.venv/bin/pip install diagrams pillow
.venv/bin/python generate_diagrams.py
# or: .venv/bin/python generate_diagrams.py --out docs/images/architecture
```

Needs Python 3, Graphviz, and the DejaVu Sans font. Custom logos in `icons/`
are already prepared as 512×512 PNGs; the generator does not re-download them.

Dashed clusters are planned work (M9 / FR-27 to FR-32, NFR-11). Solid
clusters are already built.

## Icons

**From the diagrams library** (also vendored into `icons/` so the SVGs use relative paths): Flutter, FastAPI, Python, Client (laptop).

**Custom logos in `icons/`:**

| File | Source |
| --- | --- |
| `opencv.png` | Official OpenCV logo from the [OpenCV](https://github.com/opencv/opencv) repository (`doc/opencv-logo.png`). |
| `onnxruntime.png` | Official ONNX Runtime pinwheel, cropped from the wordmark SVG on [onnxruntime.ai](https://www.onnxruntime.ai/images/svg/ONNX-Runtime-logo.svg). |
| `nvidia.png` | Official NVIDIA eye mark, used for the CUDA GPU provider node. |
| `camera.png` | Font Awesome solid camera icon (no product logo; used for the front and back cameras). |
| `cpu.png` | Material Design chip icon (no product logo; used for the CPU fallback node). |
