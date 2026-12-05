# AGENTS.md: PickleBud

Rules for any coding agent (or person) working in this repo. Read this, `REQUIREMENTS.md`, `IMPLEMENTATION.md` and `docs/DESIGN.md` before changing anything.

## Project in one line

A Flutter desktop app plus a localhost-only Python FastAPI sidecar that helps a pickleball referee review close calls: calibration, annotated live video and bounce/exit bookmarks. The AI presents evidence; it never adjudicates.

## Source of truth

- `REQUIREMENTS.md`: what to build. Every item has an id (FR-x, C-x, NFR-x).
- `IMPLEMENTATION.md`: the order to build it in, as M0–M9 (sidecar) and F0–F10 (app) checkboxes, plus the progress log.
- `docs/DESIGN.md`: how the pieces are implemented and the exact API and WebSocket contracts.
- If a task is not in those files, stop and ask before building it. Do not add scope.

## Repo layout (monorepo)

- `server/`: FastAPI sidecar, ONNX assets, pytest suite and sample videos.
- `application/pickleball/`: Flutter desktop client and its tests.
- `docs/`: design, local setup, API and user guides.
- Do not create new top-level folders without asking.

## Stack (fixed; do not swap without approval)

- **App:** Flutter 3.41.6 / Dart 3.11.4 with `http`, `web_socket_channel` and `file_selector`; dark Material 3 desktop layout. No Firebase dependency today.
- **Sidecar:** Python 3.12, FastAPI, Uvicorn, OpenCV, ONNX Runtime (GPU provider when available, CPU fallback), NumPy, bound to `127.0.0.1:8790`.
- **Tests:** `pytest` for the sidecar; `flutter analyze` and `flutter test` for the app.
- **Out of scope until approved:** cloud storage, mobile/web clients, automated line calls.

## Sequential workflow

1. Pick the first unchecked checkpoint in the current milestone of `IMPLEMENTATION.md`.
2. Confirm which requirement ids it covers. If unclear, ask before coding.
3. Build the smallest change that completes it, with a dedicated testcase file for the module.
4. Run lint and the relevant tests before continuing.
5. Tick the checkbox only when lint passes, tests pass and behaviour matches the requirement; add a dated line to the progress log.
6. Update `REQUIREMENTS.md` only if a requirement changed and the owner approved it.
7. Do not commit unless explicitly asked.

Commit messages, if commits are requested: conventional prefixes (`feat:`, `fix:`, `test:`, `docs:`, `ci:`, `chore:`, `refactor:`), short and present tense.

## API rules

- The sidecar binds to localhost only. REST controls the source and calibration; WebSocket carries frames.
- Frames are sent as a JSON text header followed by a binary JPEG. Header fields are `type`, `frame_index`, `timestamp`, `width`, `height`, `detections`, `events`, `bounce` and `exit`.
- Event strings are `ball_bounce_near_boundary`, `ball_exit_boundary` and `none`. Do not rename them without updating the client, `docs/DESIGN.md` and the tests.
- `/live/frames` stays gated on confirmed court corners; `/live/preview` stays raw and ungated.
- Sends keep the 5-second timeout and inference stays off the event loop.
- Never add an automated in/out result to an API response or UI. `in_bounds_estimate` stays null or omitted.
- When FR-25 to FR-32 are built, flags carry a review timeframe and `camera_id`. Two-camera analysis uses both cameras on GPU (the default) and auto-switch on CPU. The zoom and enhancement path is invoked only from an explicit review request.

## App rules

- The app starts and stops the sidecar itself, polls `/health`, and displays only what the sidecar streams. It does not decode video or load a model.
- Keep source selection and calibration in the existing single screen until F7/F8 introduce navigation.
- Keep the marker log bounded and the viewport on the newest decoded frame.
- Copy must describe bookmarks and evidence, not automated rulings.
- Never zoom or enhance a frame during a normal run: zoom is a human-triggered review action using classical OpenCV only.

## Testing

- Sidecar: `cd server && .venv/bin/python -m pytest -q` (37 tests at the last run).
- App: `cd application/pickleball && flutter analyze && flutter test`.
- `test/frame_stream_integration_test.dart` needs a running sidecar and still uses an old sample path; fix the path before relying on it in the monorepo.
- Never lower a test threshold, skip a failing test, or mark a checkpoint complete on red tests.

## Don'ts

- Don't add features, libraries or services outside the stack without approval.
- Don't work ahead of the current checkpoint or rewrite requirements without approval.
- Don't replace a doc without folding its still-valid content into the root docs; keep the docs in sync.
- Don't commit secrets, generated files, personal footage or the local sample videos under `server/`.
- Don't turn boundary bookmarks into automated line calls.
- Don't add ML super-resolution or simultaneous dual-stream analysis without approval.
- Don't hardcode model filenames outside `analysis.py`; use the version env vars and keep the manifest in sync.
