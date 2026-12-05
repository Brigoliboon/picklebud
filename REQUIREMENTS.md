# PickleBud: Requirements

Desktop referee-assist application for pickleball. This file is the source of truth for **what** to build. `IMPLEMENTATION.md` tracks the order and progress; `docs/DESIGN.md` explains how it is built; `MODELS.md` covers training, preprocessing and accuracy goals for the two ONNX models.

Status markers: **(built)** is present in the code at the repo snapshot of 2026-10-02; **(partial)** has code but a gap; **(planned)** is a requirement with no code yet.

## 1. Overview

PickleBud helps a human referee review close calls in a pickleball match. A Flutter desktop app selects a video source and drives a local Python sidecar. The sidecar decodes frames, detects the court corners, detects and tracks the ball, annotates each frame, and streams a live feed back to the app. It marks moments where the ball bounces near a boundary or leaves the court. The referee can later jump to a bookmarked moment and look at a zoomed frame before making a ruling.

**The AI never adjudicates.** Its role is evidence retrieval and presentation only. UI copy and documentation must not imply an automated in/out decision.

## 2. Problem

Close line calls in pickleball are settled by memory and argument. A video replay helps, but scrubbing a long recording to find the one relevant frame is slow, and a plain zoom does not show where the ball was relative to the line.

## 3. Goal

Give a referee a desktop tool that calibrates a court once, streams annotated live play with boundary-event bookmarks, and can present the exact bounce frame for a human ruling.

## 4. Objectives

1. Keep analysis local: one Flutter desktop client plus one localhost-only Python sidecar, with no cloud dependency for detection or tracking.
2. Let the referee choose a camera, a local video file, or a network (RTSP/HTTP) camera as the source.
3. Calibrate court corners from a single frame, with manual drag-adjustment before confirming.
4. Stream annotated frames and raw detections to the client, and build a timeline of bounce and exit events.
5. Replay a bookmarked moment with a zoomed crop and a court-line overlay, leaving the ruling to the referee.
6. Persist matches, bookmarks, points and rulings, and show match history.
7. Keep the sidecar and app testable with automated tests that run locally.

## 5. Scope

**In scope (current slice)**
- FastAPI sidecar bound to `127.0.0.1`, REST for control and WebSocket for frame streaming.
- Local video files, camera indices, and RTSP/HTTP URLs as sidecar sources (file and camera are wired in the app; RTSP is accepted by the API).
- ONNX inference through ONNX Runtime, using a GPU execution provider when one is available and falling back to CPU otherwise; OpenCV for decode, drawing and geometry.
- Court-corner detection, corner ordering, manual adjustment and confirmation.
- Ball detection, trajectory gating/coasting/smoothing, single-shot bounce-near-boundary and exit-boundary events.
- Server-side JPEG annotation plus a JSON header containing detections and events.
- Raw (unannotated, uncalibrated) live preview so a camera can be aimed before setup.
- Desktop Flutter client with a source panel, preview/analysis viewport, calibration overlay and event timeline.

**Out of scope (not built; tracked as planned requirements)**
- Automated in/out rulings or any score suggestion by the AI. In a normal run the system only flags events; zoom and image enhancement are review-only actions triggered explicitly by the referee.
- Homography to real-world court dimensions and court-line overlay on a zoomed crop.
- Frame ring buffer with retention/eviction and on-demand bounce re-analysis.
- A review window around a flagged timeframe, with classical OpenCV preprocessing/enhancement and a zoomed crop (FR-25, FR-26).
- A second camera with a switchable active source (FR-27).
- Scoring, bookmarks that open a review screen, match persistence and history.
- Firebase Auth / Firestore integration and cloud storage of video or frames.
- Packaging the sidecar into a single installable desktop application.
- Mobile and web clients. The `android/`, `ios/` and `web/` folders are Flutter templates only.

## 6. Functional requirements

### 6.1 Sidecar and video sources
- FR-1 **(built)**: The sidecar exposes a localhost-only REST API and WebSocket routes on port 8790, with `GET /health` returning `{"status": "ok"}`.
- FR-2 **(built)**: `POST /video/connect` accepts `camera` (integer index), `file` (local path) and `rtsp` (`rtsp://`, `http://` or `https://` URL); it returns the connected source's width, height, fps and frame count. The app currently exposes camera and file selection only.
- FR-3 **(built)**: `GET /video/sources` lists available camera indices and `GET /video/samples` lists local sample videos. The app falls back to camera indices 0–8 when the backend returns none.
- FR-4 **(built)**: `POST /video/disconnect` releases the source; `GET /video/status` reports the connection and dimensions. Connecting a new source resets confirmation and the ball track.
- FR-5 **(built)**: The app launches the sidecar as a subprocess, polls `/health` every 3 seconds and shuts it down on exit. There is no restart policy for an unexpected exit yet.

### 6.2 Court setup
- FR-6 **(built)**: `POST /setup/detect-court` detects court corners from the current frame and returns the raw detections plus ordered points. `GET /setup/snapshot` returns the current frame as JPEG; `GET /setup/court` reports detection and calibration state.
- FR-7 **(built)**: Corners are numbered 1=top-right, 2=top-left, 3=bottom-right, 4=bottom-left. `POST /setup/confirm-court` accepts exactly four in-bounds points and stores them; the analyzed stream is gated until confirmation succeeds.
- FR-8 **(built)**: The app shows the snapshot in a draggable four-handle overlay, allows adjustment, and confirms the corners. Fewer than four detected corners opens a "Court not fully visible" dialog instead of inventing corner positions.
- FR-9 **(built)**: `POST /match/recalibrate` clears confirmation and returns the sidecar to SETUP without disconnecting the source or clearing match state in the app.
- FR-10 **(planned)**: Compute a homography from the confirmed corners to real-world court dimensions (20 ft × 44 ft) and expose a `homography_ready` field. No homography is computed today; boundary checks use pixel space.

### 6.3 Live analysis and events
- FR-11 **(built)**: `WS /live/preview?fps=N` streams raw JPEG frames with no inference, paced to the source fps so playback stays at normal speed. It works before calibration.
- FR-12 **(built)**: `WS /live/frames?fps=N` requires a calibrated court, runs ball detection off the event loop, and streams a JSON text header followed by a binary annotated JPEG per frame. It sends an `end` message at end of file.
- FR-13 **(built)**: The header contains `type`, `frame_index`, `timestamp`, `width`, `height`, `detections`, `events`, `bounce` and `exit`. Detection boxes are in image pixel space with `label`, `class_id`, `confidence`, `box`, `center` and `is_court`.
- FR-14 **(built)**: Ball tracking gates candidates by jump distance and confidence, coasts over short occlusions and smooths the trajectory. A bounce fires once when a downward maximum is followed by a confirmed upward move with enough prominence, plus a cooldown. A boundary gate keeps only bounces near the court edge; both just-in and just-out bounces are reported.
- FR-15 **(built)**: An exit event fires once when an established inside run crosses outside the court polygon, subject to a cooldown. The header events are `ball_bounce_near_boundary`, `ball_exit_boundary` or `none`.
- FR-16 **(built)**: The app decodes the newest frame, draws it in the viewport, and appends bounce and exit markers to a bounded timeline (500 markers) with counts and a legend.
- FR-17 **(planned)**: A separate `WS /live/events` route for phase and event messages.

### 6.4 Dispute review
- FR-18 **(planned)**: On demand, re-analyse a window of frames around a bookmarked timestamp and identify the precise bounce frame and ball position.
- FR-19 **(planned)**: Crop a region around the bounce point from a full-resolution stored frame, overlay the court boundary via homography, and show it to the referee.
- FR-20 **(planned)**: `POST /review/analyze-bounce` with `bookmark_timestamp` and `window_seconds`, returning `bounce_timestamp`, `ball_position` and a locally served `cropped_frame_url`. Any `in_bounds_estimate` must stay null or be omitted: the ruling belongs to the referee.
- FR-21 **(planned)**: A still frame in v1; a short surrounding clip is an optional later addition.
- FR-25 **(planned)**: Every near-boundary flag appears on the app timeline as a yellow bounce or red exit marker at its timestamp (the timeline behaviour in FR-16 is already built). Opening a review uses a **timeframe** around that marker — a window of frames and seconds before and after the flag. Normal play never zooms or enhances, only flags.
- FR-26 **(planned)**: On an explicit referee request for a zoomed review, fetch full-resolution frames from the flagged window, apply classical OpenCV preprocessing and enhancement (denoise, local contrast, sharpen, upscale, optional undistort), crop around the ball and overlay the court boundary. Show the original beside the enhanced view and label which is enhanced. No ML super-resolution or new model dependency. The enhancement is a viewing aid, never evidence of an automated ruling.

### 6.5 Match lifecycle and persistence
- FR-22 **(partial)**: The sidecar derives `IDLE`, `SETUP` and `LIVE_TRACKING` from the active source and confirmation state, exposed by `GET /match/phase`. The app derives its own phase locally. `DISPUTE_REVIEW` and `MATCH_COMPLETE` are not implemented.
- FR-23 **(planned)**: Firestore storage for `matches/{matchId}` with teams, format, date, status and current score; `bookmarks` with timestamp, type, reviewed, referee ruling and reviewed time; and `points` with winner, score after, and related bookmark.
- FR-24 **(planned)**: Scoreboard, bookmark tap to open review, match completion, and a Firestore-backed match history list and detail view.

### 6.6 Multiple cameras
- FR-27 **(planned)**: Support two cameras with a **switchable active source**. The sidecar manages both captures, analyzes one at a time, and tags every frame, event and timeline marker with a `camera_id`. The app offers a camera selector so the referee can switch which camera is being analyzed. Simultaneous dual-stream analysis and stereo triangulation are out of scope for this slice.

## 7. Technical requirements

| # | Requirement | How PickleBud meets it |
|---|---|---|
| C-1 | Separate client app plus own local service | Flutter client in `application/pickleball/`, Python sidecar in `server/`; no direct database access from the client |
| C-2 | REST control plane and WebSocket data plane | FastAPI in one process; REST endpoints under `/`, streams under `/live/` |
| C-3 | Local-only service | Uvicorn binds `127.0.0.1:8790`; no external exposure |
| C-4 | Model serving through the API | ONNX Runtime inference lives in the sidecar; the client never loads a model |
| C-5 | Documented API and WS contract | `docs/API_GUIDE.md` and `docs/DESIGN.md`; OpenAPI is available from the running FastAPI app |
| C-6 | Desktop targets | `windows/`, `macos/` and `linux/` platform folders exist; app is written as a desktop layout |
| C-7 | Automated tests | `pytest` for the sidecar, `flutter analyze` and `flutter test` for the client |
| C-8 | No automated adjudication | Events are bookmarks; every ruling is entered by the referee; zoom and enhancement run only on explicit request |
| C-9 | Two cameras | Switchable active source with `camera_id` on frames and events (FR-27); one camera analyzed at a time |

## 8. Screens and UI surfaces

There is one screen today: `VideoFeedPage`, set as `MaterialApp.home`.

1. Video feed page — source panel, status badges, viewport, timeline and status bar (built).
2. Court calibration mode — snapshot with four draggable corner handles, swapped into the viewport (built).
3. Incomplete-court dialog — offered when fewer than four corners are detected (built).
4. Dispute review screen with original and enhanced zoomed crop, boundary overlay and ruling entry (planned, FR-18 to FR-20, FR-26).
5. Camera selector for the active camera (planned, FR-27).
6. Match history list and detail (planned, FR-24).

No named routes or `Navigator.push` calls exist; the planned screens will need navigation added.

## 9. Data privacy

- The current build stores no personal data in the cloud. Video files and sample clips stay on the local disk; the sidecar binds only to localhost.
- Frames sent over WebSocket stay on the local machine; the client keeps the latest decoded frame in memory only.
- No analytics, accounts, telemetry or third-party backend is configured. There are no Firebase dependencies or configuration files in the app.
- A second camera would keep both camera feeds local too; switching the active camera must not upload or share footage from either one.
- If FR-23 to FR-24 are built, match and ruling data becomes persisted: collect only teams, scores, timestamps and rulings, keep video and frames on local disk, and document retention and deletion before enabling sync.
- Sample videos tracked in the repo are test fixtures, not user footage.

## 10. Build and test

- Sidecar: Python 3.12+, `pip install -r server/requirements.txt`, then `.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8790`, or `server/launch_sidecar.sh` for a detached local run.
- App: Flutter 3.41.6 / Dart 3.11.4, `flutter pub get`, `flutter run -d <desktop-device>`.
- Tests: `cd server && .venv/bin/python -m pytest -q` (37 tests at the last run) and `cd application/pickleball && flutter analyze && flutter test`.
- `test/frame_stream_integration_test.dart` needs a running sidecar and currently hardcodes a sample path from an older folder name; see `docs/LOCAL_DEV.md`.
- No CI pipeline is configured.

## 11. Non-functional requirements

- NFR-1: Live preview is paced to the source fps; analysis consumes as fast as the available hardware allows (GPU when selected, otherwise CPU) and keeps truthful timestamps.
- NFR-2: WebSocket sends time out after 5 seconds, stale streams exit on reconnect, and inference runs off the event loop so a slow client cannot wedge the server.
- NFR-3: The app keeps only the newest decoded frame and bounds the marker log at 500 entries.
- NFR-4: The sidecar listens on localhost only.
- NFR-5: Stream fps is configurable by query parameter and clamped (preview up to 60, analysis up to 30).
- NFR-6 (planned): Local frame retention must be bounded so a long match or tournament day cannot fill the disk.
- NFR-7 (planned): Enhancement uses classical OpenCV operations only, adds no model dependency, and is invoked only from an explicit zoomed review request.
- NFR-8 (planned): With two cameras, only the active one is analyzed at a time so compute cost stays close to the single-camera case.
- NFR-9: Released ONNX models are explicitly versioned and selectable by environment variable; the file inventory, hashes and defaults are recorded in the model manifest.
- NFR-10: The sidecar uses a GPU ONNX execution provider when one is available on the machine, and falls back to CPU otherwise.
- NFR-11 **(planned)**: Model quality is judged on a held-out real-footage test set that is never used in training: at least 10 clips from different courts, lighting, camera angles and times of day, a few hundred labelled frames, and about 50 bounces with the owner's replay in/out call. Training gates, as project rules of thumb rather than an official standard, are court validation mAP50 of 0.90 or higher, and ball validation mAP50 of 0.70 to 0.80 or higher, with recall prioritised. Details are in `MODELS.md`.
- NFR-12 **(planned)**: On that held-out set, all four court corners are found in at least 98% of frames, each within about 10 px at 1080p (`MODELS.md`).
- NFR-13 **(planned)**: On frames where the ball is actually visible, recall is at least 90% and precision is at least 90%. Tracking covers short gaps of a few frames (`MODELS.md`).
- NFR-14 **(planned)**: At least 95% of held-out bounce calls agree with the owner's replay judgment. Calls within about 5 cm of a line are flagged "close" rather than stated with certainty. The 5 cm band needs the planned homography (FR-10). This is an evaluation target only; the product still does not make an automated ruling (`MODELS.md`, C-8).
- NFR-15 **(planned)**: Inference stays smooth in real time on GPU, and remains usable on the CPU fallback (`MODELS.md`, NFR-10).

## 12. Known constraints and risks

- ONNX Runtime in `detector.py` prefers a GPU execution provider when one is available (CUDA, DirectML, CoreML or ROCm) and falls back to CPU otherwise. The default install is still the CPU wheel; a GPU package must be installed separately (see `docs/LOCAL_DEV.md`).
- The production model files are `court_detection-v1.onnx` and `ball_tracker-v2.onnx`; the other two versioned files are unused assets.
- Court geometry is handled in pixels. Without a homography, boundary distance is a pixel distance scaled by the top/bottom edge length, not a physical measurement.
- A bounce is inferred from a vertical velocity flip. It can be missed when the ball is occluded longer than the coasting window, or when motion is mostly horizontal.
- The two sample videos (`server/sample.mp4`, `server/sample2.mp4`) are local fixtures ignored by git; the tests need `sample.mp4` on disk.
- The sidecar holds one active capture at a time; connecting a new source releases the previous one.
- The app's sample-chip file paths and the integration test path were written for an older directory name and need updating after the monorepo move.
- Two cameras share the same inference resources. Switching the active source resets tracking for that camera; both feeds stay local.

## 13. Open questions

- Exact court reference units for the homography (FR-10).
- Which frame-sampling rate to use for retained full-resolution frames (NFR-6).
- Ring buffer window and eviction trigger: time-based or per-rally.
- Whether dispute review shows one still frame or a short clip in v1.
- Minimum target hardware. A GPU is optional: the sidecar uses one when a compatible execution provider is installed, and falls back to CPU otherwise (NFR-10).
- Which desktop OS to package first (FR-9 packaging item).
- Exact review window length around a flagged timeframe (FR-25) and which enhancement settings to expose (FR-26).
- How the second camera is mounted and whether its frames share the same corner calibration (FR-27).

## 14. Change log

Newest first.

### 2026-12-06
- Owner set training and real-task accuracy goals for both models. Added NFR-11 to NFR-15 and `MODELS.md` for dataset, Roboflow preprocessing, Colab augmentation, inference cutoffs and the held-out test. Results cells in `MODELS.md` are left TBD until measured.

### 2026-12-02
- Owner approved GPU inference: added NFR-10. The sidecar uses a GPU ONNX execution provider when one is available and falls back to CPU otherwise.

### 2026-11-30
- Owner confirmed they train and improve both models. Added NFR-9: versioned, selectable model files with a manifest; only released exports are committed.
- Owner clarified the review flow: normal play only flags events; the flag is shown as a yellow bounce or red exit marker on the app timeline with a review timeframe. Preprocessing, image enhancement and zoom happen only when the referee explicitly asks for a zoomed review (FR-25, FR-26).
- Owner approved a switchable active camera for the two-camera requirement: both captures are managed by the sidecar but one is analyzed at a time, with `camera_id` on frames and events (FR-27). Enhancement is classical OpenCV only; no super-resolution model (NFR-7).
- Documentation rebuilt from the SignalScape root-doc template: this file, `IMPLEMENTATION.md`, `README.md`, `CHANGELOG.md`, `AGENTS.md` and the `docs/` guides.
- Requirements assigned IDs (FR-1 to FR-24, C-1 to C-8, NFR-1 to NFR-6) and marked built, partial or planned against the code present in the two former sub-repos, now one monorepo.
- Superseded checklists and the stale overlay-fallback document replaced by `IMPLEMENTATION.md` checkpoints and `docs/DESIGN.md`.

### 2026-10-02
- Sidecar snapshot committed as `136b870` in the former `picklebud-server` repo.
- Flutter client snapshot committed as `40f5508` in the former `picklebud` repo.
- Earlier design notes lived in `IMPLEMENTATION.md` and `docs/implementation-checklist*.md`.
