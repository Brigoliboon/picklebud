# Changelog

Notable changes to PickleBud, newest first. No release has been tagged yet.

## Unreleased

### Requirements (2026-11-30)
- Added FR-25 to FR-27 and C-9: flagged timeframes tied to the existing yellow/red timeline markers, review-only classical-OpenCV preprocessing/enhancement and zoom, and two cameras with a switchable active source.
- Clarified that a normal run only flags events; zoom and enhancement are triggered explicitly by the referee, never automatically.

### Models (2026-11-30)
- Added version selection for the ONNX models via `PICKLEBUD_COURT_MODEL` and `PICKLEBUD_BALL_MODEL`, with the previous files kept as defaults.
- Added `server/assets/model/MANIFEST.md` and `docs/MODELS.md` describing the released exports, hashes and how to add a new version.

### Repo (2026-11-30)
- Consolidated the two former sub-repos into one git repo at the monorepo root. Nested `.git` directories and their remotes are gone; no remote is configured yet.
- Added a root `.gitignore`. The local sample videos stay on disk for tests but are no longer tracked.

### Docs (2026-11-30)
- Rebuilt the root docs after the SignalScape template: `README.md`, `REQUIREMENTS.md`, `IMPLEMENTATION.md`, `CHANGELOG.md` and `AGENTS.md`.
- Added `docs/DESIGN.md`, `docs/LOCAL_DEV.md`, `docs/API_GUIDE.md` and `docs/USER_GUIDE.md`; retired the two stale checklists and the outdated detection-overlay fallback doc.
- Assigned stable IDs to requirements and checkpoints, and marked built, partial and planned work against the code.

### Sidecar (`server/`)
- REST control API for source connect/disconnect, camera and sample discovery, court detection and confirmation, phase reporting and recalibration.
- WebSocket raw preview, realtime-paced and available before calibration.
- Gated analyzed frame stream: JSON header plus annotated JPEG, with court and ball detections, bounce and exit events, and an end-of-file message.
- ONNX court-corner and ball detectors, corner ordering, trajectory tracking with occlusion coasting, boundary proximity and exit detection.
- 37 pytest tests covering tracking, court detection, the API and the frame protocol.

### App (`application/pickleball/`)
- Single desktop screen with source selection, sidecar status, live preview, court calibration overlay with draggable corners, analyzed feed viewport and bounce/exit timeline.
- Sidecar subprocess lifecycle management, typed REST client and header-plus-JPEG WebSocket client.
- Unit and widget tests; one live integration test requires a running sidecar.

### Known limitations
- No homography or real-world court coordinates; boundary distance is in pixels.
- No frame ring buffer, on-demand bounce review or zoomed crop.
- No scoring, bookmarks that open a review screen, Firestore persistence or match history.
- No packaged single-installer build; the sidecar is expected to run from a local `.venv`.
- The Flutter integration test and the app's sample chips use paths from an older folder name.
