# PickleBud sidecar

Local FastAPI service for video decoding, ONNX inference and frame streaming. It is started by the desktop app on `127.0.0.1:8790`; run it yourself only for development.

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8790
```

Tests: `.venv/bin/python -m pytest -q`.

See the monorepo root for [README.md](../README.md), [REQUIREMENTS.md](../REQUIREMENTS.md), [IMPLEMENTATION.md](../IMPLEMENTATION.md) and [docs/DESIGN.md](../docs/DESIGN.md). API examples are in [docs/API_GUIDE.md](../docs/API_GUIDE.md).
