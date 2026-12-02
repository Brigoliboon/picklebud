# ONNX model manifest

Canonical inventory of the model files in this folder. See [docs/MODELS.md](../../../docs/MODELS.md) for how versions are selected and how to add a new one.

All four models are YOLOv8-style ONNX exports. Input: `images`, float32 `['batch', 3, 'height', 'width']`, letterboxed to 640 × 640 by `server/detector.py`. Execution provider: GPU when available (CUDA, DirectML, CoreML or ROCm), otherwise CPU.

| File | Role | Classes | Output shape | SHA-256 | Default |
|---|---|---|---|---|---|
| `court_detection-v1.onnx` | Court corners | `C1`, `C2`, `C3`, `C4` | `['batch', 8, 'anchors']` | `d6fc6a4db6e5b5c147f503aaac860d204143949681ecb0c9215bbb22bf106645` | Yes (`PICKLEBUD_COURT_MODEL`) |
| `court_detection-v2.onnx` | Court corners | `C1`, `C2`, `C3`, `C4` | `['batch', 8, 'anchors']` | `41b3a414b188adf60334a2e3469170920abc1594eff06b0bce455102dfee1cdf` | No |
| `ball_tracker-v1.onnx` | Ball detection | `pickleball` | `['batch', 5, 'anchors']` | `06548d04fce43b84885649a56d5373c9e765255890b2f71af8609d170de19416` | No |
| `ball_tracker-v2.onnx` | Ball detection | `pickleball` | `['batch', 5, 'anchors']` | `09dc8832cafa8ef806d1feff8f7314830196dd412416d9ad45a82eef3ca93ddd` | Yes (`PICKLEBUD_BALL_MODEL`) |

Training data, training dates and benchmark metrics are maintained by the model owner and are not yet recorded here. The accuracy of the active ball model is under investigation in issue #1; no formal benchmark has been committed.

Keep one row per released version. Do not commit experimental checkpoints.
