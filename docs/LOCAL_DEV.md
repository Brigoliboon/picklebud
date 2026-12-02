# Local development setup

How to run the PickleBud sidecar and desktop app on your machine, and how to run their tests.

## What you need

- Python 3.12 or newer with `venv`
- Flutter 3.41.6 / Dart 3.11.4 with at least one desktop target enabled
- A camera, a local video file (`mp4`, `mov`, `avi`, `mkv`, `webm`, `m4v`), or a reachable RTSP/HTTP camera
- The ONNX model files in `server/assets/model/`

## Sidecar

```bash
cd server
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8790
```

Interactive API docs are served by the running sidecar at `http://127.0.0.1:8790/docs`; the health check is `http://127.0.0.1:8790/health`.

For a detached local run:

```bash
cd server
./launch_sidecar.sh
tail -f /tmp/uvicorn.log
```

The script kills any previous `uvicorn main:app`, starts a new one on `127.0.0.1:8790`, and polls `/health`. Stop it with `pkill -f "uvicorn main:app"`.

`requirements.txt` uses minimum versions: `numpy>=2.0`, `onnxruntime>=1.28`, `opencv-python>=4.10`, `fastapi>=0.110`, `uvicorn[standard]>=0.29`, `pydantic>=2.0`, `pytest>=9.0`, `httpx>=0.28`. The last two are needed by the pytest suite through `fastapi.testclient`.

The default `onnxruntime` package is the CPU wheel. That package and the GPU packages cannot be installed in the same virtualenv. To use a GPU, replace the CPU wheel after `pip install -r requirements.txt`:

- NVIDIA (Linux or Windows): uninstall `onnxruntime` and install `onnxruntime-gpu`. This needs a CUDA and cuDNN install that matches the ONNX Runtime build; see the [CUDA execution provider docs](https://onnxruntime.ai/docs/execution-providers/CUDA-ExecutionProvider.html).
- Windows (AMD, Intel or NVIDIA): uninstall `onnxruntime` and install `onnxruntime-directml`.
- macOS: keep the default `onnxruntime` package. Official macOS wheels include `CoreMLExecutionProvider`; confirm with `python -c "import onnxruntime as ort; print(ort.get_available_providers())"`.
- AMD ROCm on Linux: use an ONNX Runtime ROCm build if you have one; it is not the default package.

The sidecar picks a GPU provider when one is listed by `get_available_providers()`, and falls back to CPU otherwise. No code change is needed when switching packages.

To test another model export, set `PICKLEBUD_COURT_MODEL` or `PICKLEBUD_BALL_MODEL` before starting the sidecar. Defaults and the file inventory are in [MODELS.md](MODELS.md).

## Flutter app

```bash
cd application/pickleball
flutter pub get
flutter run -d windows      # or linux / macos
```

The app calls `SidecarManager.launch()` on startup. That manager looks for a Python executable at `server/.venv/bin/python` (or `.venv/Scripts/python.exe` on Windows) next to the built app or two directories above the working directory. If it cannot find one, launch is a silent no-op: start the sidecar yourself and the app will still connect through the health poll.

The app and sidecar use hardcoded local addresses: REST `http://127.0.0.1:8790`, WebSocket `ws://127.0.0.1:8790/live/frames?fps=15` and `.../live/preview?fps=15`.

## Tests

```bash
cd server
.venv/bin/python -m pytest -q        # 37 passed at the last run

cd application/pickleball
flutter analyze                      # no issues at the last run
flutter test
```

The backend tests instantiate the real FastAPI app with `TestClient` and run real ONNX inference; they need `sample.mp4` and the model files in `server/`. Test modules live in `server/tests/`: `test_ball_tracker.py`, `test_court_detector.py`, `test_live_frames.py` and `test_kalman_filter.py`. The remaining files in that folder are POC viewers and helpers, not pytest modules.

### The live integration test

`application/pickleball/test/frame_stream_integration_test.dart` connects to a **running** sidecar. With no sidecar up it fails with `RestException: connection failed: Connection refused`; that is an environment failure, not a unit-test failure. It also hardcodes an old sample path:

```
/home/devxploit/Projects/client/desktop/pickleball/server/sample.mp4
```

After the monorepo move the file lives at `server/sample.mp4`. Update the path in that test before relying on it, then start the sidecar and run `flutter test` again. To run only the unit and widget tests while the sidecar is down:

```bash
flutter test test/rest_client_test.dart test/setup_test.dart \
  test/timeline_markers_test.dart test/widget_test.dart
```

## Useful checks before you push

```bash
# sidecar
cd server && .venv/bin/python -m pytest -q

# app
cd application/pickleball && flutter analyze && flutter test
```

## Not verified

- No CI pipeline is configured; all checks above are local.
- The packaged single-installer flow (F9) is not built.
- `flutter test` on macOS/Linux desktop targets has not been recorded; the last run used the default Flutter test environment.
