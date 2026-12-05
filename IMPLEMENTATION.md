# PickleBud: Implementation Checkpoints

Tracks build progress. `REQUIREMENTS.md` is the source of truth for the IDs (FR-x, C-x, NFR-x); `docs/DESIGN.md` explains the implementation. Legend: `[x]` done · `[~]` partial · `[ ]` pending. A module is complete only when lint passes, its tests pass, and it matches the requirements. Never proceed with failing tests.

**Repo layout (monorepo)**
- `server/`: Python FastAPI sidecar, ONNX models, tests.
- `application/pickleball/`: Flutter desktop client, tests.
- `docs/`: design and user-facing guides.

**Status (2026-11-30):** the sidecar and the single-screen client are in place at the 2026-10-02 snapshot: 37 backend tests pass and `flutter analyze` is clean. One Flutter integration test is environment-dependent (it needs a running sidecar and still points at an old sample path). Court calibration, preview, the gated analyzed feed and the marker timeline are done. Homography, frame buffering, review timeframes, human-triggered zoom/enhancement, a second camera, on-demand bounce review, scoring, Firestore and packaging are not started.

---

## M0: Sidecar foundation
- [x] `server/main.py` FastAPI app with CORS, localhost bind at `127.0.0.1:8790` (FR-1, C-2, C-3)
- [x] `GET /health` returns `{"status": "ok"}` (FR-1)
- [x] `requirements.txt`: numpy, onnxruntime, opencv-python, fastapi, uvicorn (C-4)
- [x] `launch_sidecar.sh` detached launch and health poll
- [x] Active-capture singleton and 5-second WebSocket send timeout (NFR-2)
- [ ] Explicit state-machine class for IDLE / SETUP / LIVE_TRACKING / DISPUTE_REVIEW / MATCH_COMPLETE (FR-22)
- [ ] **Testcase:** `server/tests/test_foundation.py` (not created; `/health` is covered indirectly by the existing API tests)

## M1: Court detection and calibration
- [x] `YoloDetector` ONNX inference with letterbox, NMS and pixel rescaling (`detector.py`) (FR-6)
- [x] `AnalysisEngine.detect_court()` caches corners without auto-confirming (`analysis.py`) (FR-6)
- [x] `POST /setup/detect-court`, `GET /setup/snapshot`, `GET /setup/court` (FR-6)
- [x] Corner ordering 1=TR, 2=TL, 3=BR, 4=BL (FR-7)
- [x] `POST /setup/confirm-court` validates four in-bounds points and gates the analyzed stream (FR-7)
- [x] `POST /match/recalibrate` keeps the source and clears confirmation (FR-9)
- [ ] Homography to real-world court dimensions and `homography_ready` (FR-10)
- [x] **Testcase:** `server/tests/test_court_detector.py` (detect/propose without confirm, snapshot bytes, validation, full connect→detect→confirm→stream, corner untangling, recalibrate gate)

## M2: Live preview and analyzed streaming
- [x] `WS /live/preview` with realtime pacing and no inference (FR-11, NFR-1, NFR-5)
- [x] `WS /live/frames` gated on calibration, inference in a worker thread (FR-12, NFR-2)
- [x] JSON header + annotated JPEG framing, `end` and `error` messages (FR-13)
- [x] Server-side annotation: court lines/corners, ball boxes, bounce ring (FR-13)
- [x] Four ONNX assets present; `court_detection-v1.onnx` and `ball_tracker-v2.onnx` loaded (C-4)
- [ ] Frame sampling decision for retained full-resolution frames (NFR-6)
- [x] Model versions are selectable by `PICKLEBUD_COURT_MODEL` / `PICKLEBUD_BALL_MODEL`; released files inventoried in `server/assets/model/MANIFEST.md` (NFR-9)
- [x] ONNX session selects a GPU execution provider when available and falls back to CPU (`detector.py`) (NFR-10)
- [x] **Testcase:** `server/tests/test_live_frames.py` (model load, detection shapes, protocol fields and JPEG magic, source validation, `_to_dict` shape, env version override and bad-name rejection)
- [x] **Testcase:** `server/tests/test_detector_providers.py` (CPU-only selection, GPU preferred when available, GPU session-create failure falls back to CPU)

## M3: Ball tracking and boundary events
- [x] `BallTracker` gating, occlusion coasting and smoothing (FR-14)
- [x] Single-shot bounce-near-boundary event with prominence and cooldown guards (FR-14)
- [x] `bounce_near_boundary()` pixel polygon gate, inside and outside (FR-14)
- [x] Single-shot exit-boundary event with inside-run and cooldown guards (FR-15)
- [x] Events surfaced in the header as `ball_bounce_near_boundary`, `ball_exit_boundary` or `none` (FR-15)
- [ ] Separate `WS /live/events` route (FR-17)
- [ ] Transform ball positions through homography to court-relative coordinates (FR-10)
- [x] **Testcase:** `server/tests/test_ball_tracker.py` (fall-then-rise, flat and rising trajectories, jitter, occlusion, cooldown, boundary gate, exit cases)

## M4: Frame ring buffer
- [ ] Time-indexed full-resolution frames in a per-match directory (NFR-6)
- [ ] Configurable retention window and bounded disk usage
- [ ] "Keep for review" flag and eviction on point completion
- [ ] Frame retrieval by the flagged timeframe around a timeline marker's timestamp (FR-25)
- [ ] Tag retained frames with `camera_id` (FR-27)
- [ ] **Testcase:** `server/tests/test_frame_ring_buffer.py` (not created)

## M5: On-demand bounce detection
- [ ] Re-analyse frames around a bookmarked timestamp
- [ ] Identify the precise bounce frame and ball position from vertical trajectory
- [ ] `POST /review/analyze-bounce` with `bookmark_timestamp` and `window_seconds` (FR-18, FR-20)
- [ ] Multi-bounce and window-edge handling
- [ ] **Testcase:** `server/tests/test_bounce_detector.py` (not created)

## M6: Zoom and crop for review
- [ ] Crop full-resolution frame around the bounce point (FR-19)
- [ ] Court boundary overlay on the crop via homography (FR-10, FR-19)
- [ ] Serve the cropped image locally; `in_bounds_estimate` stays null (FR-20)
- [ ] Still frame in v1; optional short clip later (FR-21)
- [ ] Zoom and enhancement run only when the referee explicitly opens a review; normal play only flags (FR-25, C-8)
- [ ] Classical OpenCV preprocessing/enhancement, original beside enhanced and labelled (FR-26, NFR-7)
- [ ] **Testcase:** `server/tests/test_crop_review.py` (not created)

## M7: Integration and API hardening
- [~] Existing REST and WS contracts implemented and covered by API tests (C-5)
- [ ] Full happy-path contract test: connect → detect → confirm → stream → review
- [ ] Error-path tests: bad source, uncalibrated session, unknown bookmark
- [ ] Handoff test for graceful subprocess launch and teardown
- [ ] **Testcase:** `server/tests/test_api_contracts.py` (not created)

## M8: Packaging and hardening
- [ ] PyInstaller or Nuitka bundle for the sidecar
- Provider selection is implemented in M2 (NFR-10); remaining M8 work is packaging and performance tests
- [ ] Storage eviction test over a long mock match
- [ ] Performance test of analysis frame rate on target hardware
- [ ] **Testcase:** `server/tests/test_packaging_hardening.py` (not created)

## M9: Two-camera support (planned)
- [ ] One capture and reader thread per camera that keeps the latest frame; all `cv2` reads off the asyncio event loop, including `/live/preview` and `/live/frames` (NFR-11, rest of GitHub issue #4)
- [ ] Sidecar manages two captures (front and back) with a `camera_id` on `/video/connect`, stream sockets/frames and events; per-camera calibration and ball tracker (FR-27, C-9)
- [ ] Analyze-both mode: when the active ONNX provider is a GPU, both cameras' frames go through the ball and court models every tick, batched as 2 where possible (FR-28, FR-32, NFR-10)
- [ ] Auto-switch mode (CPU or config): front is primary; switch after N consecutive misses; check the primary every ~5th frame while on the secondary; optional court-zone handover (FR-29, FR-32)
- [ ] Replay buffer: on a switch, run the last 0.5–1 s of the new camera's frames through the model (FR-30)
- [ ] Merge events across cameras: dedupe a bounce or exit seen by both, keeping the higher-confidence one (FR-31)
- [ ] **Testcase:** `server/tests/test_two_cameras.py` (not created)

---

## F0: Client foundation
- [x] Flutter desktop project with `windows/`, `macos/` and `linux/` folders (C-6)
- [x] Dark Material 3 theme and colour constants (`theme/app_theme.dart`)
- [x] `PickleballApp` shell with `VideoFeedPage` as home (no routes yet)
- [x] Dependencies: `http`, `web_socket_channel`, `file_selector`, `cupertino_icons`
- [x] 3-second health poll and sidecar status badge (FR-5)
- [ ] **Testcase:** `test/widget_test.dart` (shell, badge transitions, source switching, sample chips)

## F1: Sidecar lifecycle
- [x] `SidecarManager.launch()` resolves `.venv` Python and starts uvicorn (FR-5)
- [x] `shutdown()` terminates and falls back to `sigkill` after 3 seconds (FR-5)
- [x] Web no-op stub via conditional export (`sidecar.dart`)
- [ ] Detect unexpected exit and restart with backoff (FR-5)
- [ ] **Testcase:** `test/sidecar_manager_test.dart` (not created; manager is exercised through the app widget tests)

## F2: REST client
- [x] Typed models and calls for all implemented endpoints (`core/rest_client.dart`)
- [x] Timeouts, `RestException` mapping and JSON `detail` extraction (C-5)
- [ ] `analyzeBounce()` client call (FR-20)
- [~] **Testcase:** `test/rest_client_test.dart` (health, cameras, connect, file connect, errors, disconnect, status)

## F3: WebSocket client
- [x] `FrameHeader`, `FrameDetection`, `AnalyzedFrame` parse `snake_case` keys (`core/frame_stream_client.dart`)
- [x] JSON-header-then-JPEG framing, `end` handling, cancel/disconnect (FR-13)
- [x] Preview factory pointing at `/live/preview?fps=15` (FR-11)
- [ ] `/live/events` client and reconnect backoff (FR-17)
- [ ] **Testcase:** `test/frame_stream_integration_test.dart` (needs a live sidecar; sample path is stale)

## F4: Match state service
- [ ] Service mirroring the full state machine and initializing from `GET /match/phase` (FR-22)
- [ ] Phase routing that preserves score across recalibration
- [ ] Current behaviour: phase string derived locally in `video_feed_page.dart`
- [ ] **Testcase:** `test/match_state_service_test.dart` (not created)

## F5: Court setup UI
- [x] Connect camera or file, then start raw preview (FR-2, FR-11)
- [x] Snapshot and detect court; render four draggable corner handles (FR-7, FR-8)
- [x] Confirm corners and start the analyzed feed (FR-7, FR-12)
- [x] Fewer than four corners opens the reposition dialog instead of guessing (FR-8)
- [x] Recalibrate and resume-preview actions (FR-9)
- [x] **Testcase:** `test/setup_test.dart` (confirm body, four handles, drag maths, incomplete-court dialog)

## F6: Live match and timeline
- [x] Bounce and exit markers with counts and legend (`core/timeline_markers.dart`) (FR-16)
- [x] Marker history capped at 500, compacting scale, no scrub bar (NFR-3)
- [x] Viewport renders latest decoded JPEG with status badges (FR-13)
- [ ] Scoreboard, bookmark tap → dispute review, recalibration preserving score (FR-24)
- [x] **Testcase:** `test/timeline_markers_test.dart` (event mapping, ignored events, bounded history)

## F7: Dispute review UI
- [ ] Bookmark selection and bounce analysis flow (FR-18, FR-20)
- [ ] Zoomed crop with boundary overlay (FR-19)
- [ ] Referee ruling entry with evidence-only copy (FR-20, C-8)
- [ ] Return to live tracking after ruling
- [ ] Review only on explicit request: no automatic zoom or enhancement during a run (FR-25, FR-26)
- [ ] Show original and enhanced views side by side with enhancement labelled (FR-26)
- [ ] Show which camera raised each flag (FR-27)
- [ ] **Testcase:** `test/dispute_review_test.dart` (not created)

## F8: Match persistence and history
- [ ] Firebase Core initialization and Auth (FR-23)
- [ ] Firestore matches, bookmarks and points schema (FR-23)
- [ ] Match completion and history list/detail (FR-24)
- [ ] **Testcase:** `test/firebase_service_test.dart` (not created)

## F9: Packaging and hardening
- [ ] Bundle the sidecar with the Flutter desktop build
- [ ] Crash recovery and clean shutdown in the packaged app
- [ ] Desktop build and smoke test on the first target OS
- [ ] **Testcase:** `test/packaging_hardening_test.dart` (not created)

## F10: Two-camera UI (planned)
- [ ] UI to connect and identify front and back cameras, and to show which analysis mode is active (FR-27, FR-32, C-9)
- [ ] Timeline and review show which camera raised each flag (FR-27, FR-31)
- [ ] **Testcase:** `test/two_cameras_ui_test.dart` (not created)

---

## Progress log

- 2026-12-06: Documented training, preprocessing, augmentation and accuracy goals for both ONNX models in `MODELS.md`. Added planned NFR-11 to NFR-15 in `REQUIREMENTS.md` (held-out test, training gates, court and ball real-task targets, line-call agreement, and inference speed). Linked the new doc from the README. No model or detector code was changed, and no accuracy result was filled in.
- 2026-12-02: Added system-architecture and camera-to-timeline data-flow diagrams in the same style as SignalScape (Python `diagrams` library, Graphviz, product icons). PNG and SVG are under `docs/images/architecture/`, embedded in `docs/DESIGN.md` and `README.md`. Dashed clusters mark planned M9 work. Docs only.
- 2026-12-02: Owner replaced the Nov 30 manual one-at-a-time two-camera plan. Front and back cameras cover each other's blind spots. Default is analyze both when the ONNX provider is a GPU; auto-switch (front primary, miss-based handover with a replay buffer, optional court-zone hint) is the CPU or config fallback. Both cameras are always read in their own threads. Requirements FR-27, C-9 and NFR-8 were updated; FR-28 to FR-32 and NFR-11 were added. M9 and F10 checkpoints rewritten; nothing ticked. Docs only.
- 2026-12-02: Camera probe and stream fixes for GitHub issues #3, #4 and #5. The app's 3-second health tick now calls only `/health` and updates the badge right away; cameras and samples are listed when the sidecar first becomes reachable, on switching to Camera, and after a reconnect. `/video/sources` never reopens the active camera, caches results for 10 seconds, and shares a lock with `/video/connect`. Starting a stream closes the previous client, and Back to preview restarts the preview. Added `server/tests/test_video_sources.py` and Flutter widget tests; 54 sidecar and 25 Flutter tests pass. Not yet verified with a real camera.
- 2026-12-02: Added GPU inference with CPU fallback (NFR-10). `server/detector.py` now selects available ONNX execution providers in the order CUDA, DirectML, CoreML, ROCm, then CPU, falls back to a CPU-only session if a GPU provider fails to load, and records the active provider. `requirements.txt` keeps the CPU wheel; `docs/LOCAL_DEV.md` explains how to swap in a GPU package. Added `server/tests/test_detector_providers.py`; 47 sidecar tests pass. Not yet verified on real GPU hardware.
- 2026-12-02: Fixed court corner handles stopping mid-drag (GitHub issue #2, FR-8). `_CalibrationViewport` gave `CourtCalibrationOverlay` a key built from the corner positions, so each drag update rebuilt the overlay and ended the gesture. It now uses a stable `court-calibration-overlay` key. Added a widget test that connects, detects four corners, and drags a handle continuously through the video feed page.
- 2026-11-30: Added model versioning (NFR-9). `server/analysis.py` resolves the active court and ball models from `PICKLEBUD_COURT_MODEL` / `PICKLEBUD_BALL_MODEL` with the previous filenames as defaults, rejects bad names and missing files, and `YoloDetector` records its loaded path. Added `server/assets/model/MANIFEST.md`, `docs/MODELS.md` and tests for the override; docs and the docs table were updated. No change to the default models or the WebSocket protocol.
- 2026-11-30: Owner added three requirements: flagged timeframes on the existing yellow/red timeline, review-only preprocessing/enhancement and zoom, and two cameras. Decisions recorded in `REQUIREMENTS.md` and `docs/DESIGN.md`: normal play only flags; zoom is human-triggered; enhancement is classical OpenCV only; cameras are switchable with one analyzed at a time and `camera_id` on events. New pending checkpoints M4/M6/M9 and F7/F10. Nothing ticked.
- 2026-11-30: The two former sub-repos were consolidated into one git repo at the root; nested `.git` directories and remotes were removed, a root `.gitignore` was added, and the sample videos are now local-only fixtures. Documentation rebuilt in the SignalScape root-doc template: `REQUIREMENTS.md`, this file, `README.md`, `CHANGELOG.md` and `AGENTS.md`; new `docs/DESIGN.md`, `docs/LOCAL_DEV.md`, `docs/API_GUIDE.md` and `docs/USER_GUIDE.md`. The three older checklist/fallback docs were retired after their content was corrected and folded into these files. Baselines verified locally: 37 backend tests pass, `flutter analyze` reports no issues, and the Flutter suite passes except for the live integration test, which needs a running sidecar and a current sample path.
- 2026-10-02: Sidecar snapshot (`136b870`) and Flutter client snapshot (`40f5508`) committed in the two former sub-repos. Court detection/calibration, preview/analyzed streams, bounce and exit events, the calibration overlay and the marker timeline were already present; the backend and frontend checklists recorded M1/F5 done and M2/F6 in progress.
