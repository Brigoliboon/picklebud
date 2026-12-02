# Models and versioning

PickleBud loads two ONNX models in the sidecar: one for court corners and one for the ball. Both are trained and improved by the project owner; this repository stores released exports only, not training code or experimental checkpoints.

The inventory of files, classes, output shapes and hashes is in [server/assets/model/MANIFEST.md](../server/assets/model/MANIFEST.md).

## Active versions

| Role | Default file | Override |
|---|---|---|
| Court corners | `court_detection-v1.onnx` | `PICKLEBUD_COURT_MODEL` |
| Ball | `ball_tracker-v2.onnx` | `PICKLEBUD_BALL_MODEL` |

The defaults are defined in `server/analysis.py` and resolved through `resolve_model_path()`. Only plain `.onnx` filenames inside `server/assets/model/` are accepted; a bad name or missing file raises a clear `ValueError` when the engine is constructed.

## Switching versions

Set the variable before starting the sidecar; no code edit or API change is needed:

```bash
cd server
PICKLEBUD_BALL_MODEL=ball_tracker-v1.onnx .venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8790
```

With `launch_sidecar.sh`, export the variable first:

```bash
export PICKLEBUD_COURT_MODEL=court_detection-v2.onnx
./launch_sidecar.sh
```

Leaving a variable unset uses the default above. The client does not know or care which version is active.

## Adding a new version

1. Export the trained model to ONNX with the same contract as the existing files: input `images`, float32 `['batch', 3, 'height', 'width']`, and the same class order (`C1`–`C4` for court, `pickleball` for ball). `YoloDetector` reads class names from the model's `names` metadata.
2. Give the file a versioned name, e.g. `ball_tracker-v3.onnx`, and put it in `server/assets/model/`.
3. Compute its SHA-256 and add a row to `MANIFEST.md` with training data, date and benchmark metrics if known. Mark it non-default until validated.
4. Test it by setting the override environment variable and running `.venv/bin/python -m pytest -q`. Compare flags against labelled clips; the current ball-tracking accuracy concern is tracked in issue #1.
5. To make it the default, change `DEFAULT_COURT_MODEL` or `DEFAULT_BALL_MODEL` in `server/analysis.py` in the same commit that updates this doc and the manifest.

## Constraints

- Inference in `server/detector.py` uses a GPU ONNX execution provider when one is available, and falls back to CPU otherwise. The app never loads a model.
- Model files are about 12 MB each. Commit only released versions; if versions accumulate, discuss Git LFS before adding more.
- No ML super-resolution or enhancement model is part of this stack. Image enhancement during review is classical OpenCV only (FR-26).
- Model accuracy does not change the product rule: flags are evidence for the referee, not automated in/out calls.
