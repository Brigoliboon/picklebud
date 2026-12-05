# PickleBud: Design

How the client and sidecar fit together, what each module does, and the exact REST and WebSocket contracts. Read `REQUIREMENTS.md` for the IDs; this file explains the implementation behind them.

## Architecture overview

How the Flutter desktop app, the local FastAPI sidecar, the two cameras and the ONNX models fit together. A walk-through of the same path, from camera frames to the timeline, is under [Planned review and dual-camera design](#7-planned-review-and-dual-camera-design).

![PickleBud system architecture: front and back cameras, per-camera reader threads, OpenCV, ONNX Runtime with CUDA or CPU, analyze-both or auto-switch, event merge, and the Flutter desktop app](images/architecture/picklebud_system_architecture.png)

[SVG](images/architecture/picklebud_system_architecture.svg)

Dashed clusters are planned (M9 / FR-27 to FR-32, NFR-11). Solid clusters are already built.

The app owns source selection and tells the sidecar what to open via `POST /video/connect`. The sidecar owns the decode loop (`cv2.VideoCapture`), inference and JPEG annotation. The app never decodes frames itself: it displays the JPEG bytes from the WebSocket and uses the JSON header for the timeline. The sidecar is launched by `SidecarManager` on app start and listens only on `127.0.0.1:8790`.

Firestore, authentication, match history and dispute review in the earlier plan are **not implemented**; there is no Firebase dependency or configuration in the app.

## 1. Conventions

- Root of the monorepo: `picklebud/`. Sidecar code: `server/`. Client code: `application/pickleball/`.
- Port `8790`, host `127.0.0.1`, module `main:app`. Hardcoded in `server/launch_sidecar.sh` and `lib/core/sidecar_manager.dart`.
- REST base URL in the client: `http://127.0.0.1:8790`. WebSocket URLs: `ws://127.0.0.1:8790/live/frames?fps=15` and `.../live/preview?fps=15`.
- HTTP errors carry a JSON `detail` string; the client maps non-2xx responses to `RestException`.
- Corner numbering: 1=top-right, 2=top-left, 3=bottom-right, 4=bottom-left. The server orders detected corners and the app draws the numbered handles the same way.

## 2. Sidecar modules (`server/`)

| File | Role |
|---|---|
| `main.py` (475 lines) | FastAPI app, CORS, module state (active capture, analysis engine), REST routes, both WebSocket loops and send helper. |
| `analysis.py` (199 lines) | `AnalysisEngine`: loads models, detects/orders corners, confirms calibration, runs per-frame analysis and annotation. |
| `detector.py` (116 lines) | `Detection` dataclass and `YoloDetector`: generic YOLOv8-style ONNX detector with letterbox, NMS and coordinate rescaling. |
| `ball_tracker.py` (210 lines) | `BallTracker` trajectory state machine, `bounce_near_boundary()` polygon gate and exit detection. |
| `assets/model/*.onnx` | Four released model files; active versions are selected by `PICKLEBUD_COURT_MODEL` / `PICKLEBUD_BALL_MODEL`, defaulting to `court_detection-v1.onnx` and `ball_tracker-v2.onnx`. See [MODELS.md](MODELS.md). |
| `launch_sidecar.sh` | Kills any previous uvicorn, starts the sidecar detached on 8790, logs to `/tmp/uvicorn.log`, polls `/health`. |
| `tests/` | Pytest modules plus POC helpers (`kalman_filter.py`, `yolo_detector.py`, two viewers and a CLI). |

### `detector.py`
`YoloDetector(model_path, conf=0.25, nms=0.45)` creates an `InferenceSession`, preferring a GPU execution provider when one is available and falling back to CPU. Class names come from the model's Ultralytics `names` metadata, with numeric fallbacks. `detect()` letterboxes the frame to 640×640 with gray padding (114), converts BGR→RGB, transposes to NCHW, normalizes by 255, decodes center-x/center-y/w/h and per-class scores, applies `cv2.dnn.NMSBoxes`, then rescales boxes to original pixels.

### `analysis.py`
`AnalysisEngine` builds two detectors: court (`court_detection-v1.onnx`, conf 0.25) and ball (`ball_tracker-v2.onnx`, conf 0.25). State: cached court detections, `court_ready`, `_confirmed_corners`, a `BallTracker` and the last bounce.

- `calibrated` is true only when `_confirmed_corners` is set.
- `order_corners()` normalizes any four points to 1=TR, 2=TL, 3=BR, 4=BL by sorting on y and ordering each pair right-to-left.
- `detect_court()` caches detections but never confirms them.
- `set_confirmed_corners()` stores the referee-adjusted points; `clear_confirmation()` drops them; `reset_ball_track()` clears tracking state.
- `analyze()` runs ball detection every frame, updates the tracker, gates bounce candidates by boundary proximity, annotates the frame (green court lines and C1–C4 markers, red ball boxes, yellow bounce ring for five frames), and returns `(annotated_frame, detections, bounce_info, exit_info)`.
- `_to_dict()` builds the detection entries used in the WebSocket header.

### `ball_tracker.py`
`bounce_near_boundary(point, corners, margin_ratio=0.06)` builds the polygon in TR→TL→BL→BR order, uses `cv2.pointPolygonTest` for a signed distance, and accepts bounces whose absolute distance is within `0.06 × max(top_width, bottom_width, 1)` pixels. Inside and outside both count.

`BallTracker.update()` picks the highest-confidence center, gates candidates within `max_jump_px=200`, counts missed frames (reset after `max_missed=5`), and adds accepted samples to a 120-frame history. A bounce fires when smoothed y has a downward maximum with at least `min_prominence_px=6`, then `confirm_up=2` upward samples and `min_down=2` downward samples, respecting a 30-frame cooldown. Exit fires once when an inside run of at least 3 frames crosses outside, with a 30-frame cooldown.

`tests/kalman_filter.py` contains a constant-velocity Kalman filter used in the POC viewers. It is not wired into production tracking.

## 3. Client modules (`application/pickleball/lib/`)

| File | Role |
|---|---|
| `main.dart` | `PickleballApp`; `MaterialApp` with dark theme and `VideoFeedPage` as home. Test injection for REST client and sidecar manager. |
| `theme/app_theme.dart` | Dark-only Material 3 theme and colour constants (court green, surface, accent, warn, danger). |
| `core/sidecar.dart` | Conditional export: real manager on desktop, no-op stub on web. |
| `core/sidecar_manager.dart` | Finds `.venv/bin/python` or `.venv/Scripts/python.exe`, launches uvicorn with `Process.start`, pipes logs, kills on shutdown. |
| `core/sidecar_stub.dart` | Web no-op (`isRunning` false, empty launch/shutdown). |
| `core/rest_client.dart` | Typed models and calls for every implemented REST endpoint; 5 s default timeout and `RestException` mapping. |
| `core/frame_stream_client.dart` | `FrameHeader`, `FrameDetection`, `AnalyzedFrame` and the WebSocket client for JSON-header-then-JPEG framing. |
| `core/timeline_markers.dart` | `MarkerType` (bounce/exit), `TimelineMarker` and a `TimelineMarkerLog` capped at 500. |
| `features/setup/court_calibration.dart` | `CourtCalibrationOverlay`: contain-fit snapshot, four draggable handles keyed `court-handle-0..3`, polygon painter. |
| `features/video_feed/video_feed_page.dart` | The single screen: source panel, preview/analysis viewport, calibration mode, timeline and status bar. |

`RestClient.fetchCourt()`, `fetchPhase()` and `videoStatus()` exist but are not called by the UI; the page derives its own phase from local state.

## 4. REST API

All routes are served by `main.py` on `127.0.0.1:8790`.

| Method | Path | Request | Response / notes |
|---|---|---|---|
| GET | `/health` | — | `{"status": "ok"}` |
| GET | `/video/samples` | — | `{"samples": [absolute paths]}` from `server/` and `server/assets` |
| GET | `/video/sources` | — | `{"cameras": [0, 1, ...]}` after probing indices 0–9. Runs in a worker thread, never reopens the active camera (it is listed as available), and caches the probe for 10 s; connect and disconnect clear the cache |
| POST | `/video/connect` | `{"kind": "camera"\|"file"\|"rtsp", "source": "..."}` | `{"connected": true, "kind", "source", "width", "height", "fps", "frame_count"}`; 400/404 on bad input, resets calibration and ball track |
| POST | `/video/disconnect` | — | `{"disconnected": true}` |
| GET | `/video/status` | — | `{"connected": false}` or `{"connected": true, "width", "height"}` |
| POST | `/setup/detect-court` | — | `{"court_ready", "corners": [detection dicts], "points": [[x,y]×4], "width", "height"}`; requires a source |
| GET | `/setup/snapshot` | — | JPEG bytes (`image/jpeg`, quality 90) of the current frame |
| GET | `/setup/court` | — | `{"court_ready", "calibrated", "corners", "width", "height"}` |
| POST | `/setup/confirm-court` | `{"corners": [[x,y]×4]}` | `{"status": "calibrated"}`; validates four numeric in-bounds points, gates `/live/frames` |
| GET | `/match/phase` | — | `{"phase": "IDLE"\|"SETUP"\|"LIVE_TRACKING"}` |
| POST | `/match/recalibrate` | — | `{"phase": "SETUP"}`; keeps the source, clears confirmation |

There is no `/review/analyze-bounce` route; dispute review is planned (FR-18 to FR-20).

## 5. WebSocket protocol

Both routes send **two WebSocket messages per frame**: a JSON text header from `send_text`, then the JPEG bytes from `send_bytes`. Each send is wrapped in a 5-second `asyncio.wait_for`; a timeout, disconnect or closed socket ends the loop.

### `WS /live/preview?fps=N`

- Starts without a source check beyond "is something connected"; no inference, no calibration needed.
- Paced to the source fps, capped by the requested fps and 60: frames are sent as fast as `min(source_fps, requested_fps, 60)` allows, with backlog dropped if the loop falls behind.
- Header: `{"type": "preview", "frame_index", "timestamp", "width", "height", "detections": [], "events": []}` followed by a quality-80 JPEG.
- End of file: `{"type": "end", "frame_index": n}` with no bytes.
- No source: `{"type": "error", "detail": "no video source connected"}` then close.

### `WS /live/frames?fps=N`

- Gated on calibration: without it, `{"type": "error", "detail": "court not calibrated — confirm court corners first"}` then close.
- Sampling interval is `1 / clamp(fps, 1, 30)`; frames arriving during the interval are discarded. `engine.analyze()` runs in `asyncio.to_thread`.
- Header example (actual shape from `main.py`):

```json
{
  "type": "frame",
  "frame_index": 12,
  "timestamp": 1.42,
  "width": 1280,
  "height": 720,
  "detections": [
    {
      "label": "pickleball",
      "class_id": 0,
      "confidence": 0.91,
      "box": [318.5, 402.1, 336.2, 421.8],
      "center": [327.3, 411.9],
      "is_court": false
    }
  ],
  "events": ["ball_bounce_near_boundary"],
  "bounce": {
    "position": [327.3, 411.9],
    "frame_index": 12,
    "timestamp": 1.42,
    "boundary_distance_px": -3.2
  },
  "exit": null
}
```

- `events` is `["ball_bounce_near_boundary"]`, `["ball_exit_boundary"]` or `["none"]`.
- The confirmed corners also appear as detections labelled `C1`–`C4` with `is_court: true` and confidence 1.0.
- The client maps the two event strings to bounce and exit markers; all others (including `none`) are ignored.

## 6. State and data

Phase is derived, not stored: `IDLE` when no capture, `LIVE_TRACKING` when calibrated, otherwise `SETUP`. Connecting a source clears confirmation; confirming corners sets it; recalibrating or disconnecting clears it.

The app holds the latest `AnalyzedFrame`, its decoded `ui.Image` and the `TimelineMarkerLog` in memory. No database is used. The earlier Firestore schema (matches, bookmarks, points, rulings) remains a planned design in the original implementation plan and is not wired to any code.

## 7. Planned review and dual-camera design

These are requirements FR-25 to FR-32 and checkpoints M4–M9 / F7–F10; none of this is built yet.

![PickleBud data flow: camera frames through reader threads, court and ball inference, tracking, event merge, and the Flutter timeline](images/architecture/picklebud_data_flow.png)

[SVG](images/architecture/picklebud_data_flow.svg)

**Flagged timeframe.** Normal play only emits the existing bounce or exit event with a timestamp and frame index. The app already places those as yellow and red markers on its time-scaled timeline (`TimelineMarkerLog`); that marker is the flag. Opening a review uses a window around the selected marker's timestamp (candidate: ±1–2 s, configurable) to decide which locally stored frames to read. This adds no inference to the live loop. The frame buffer that can serve those frames is M4 in `IMPLEMENTATION.md`.

**Human-triggered zoom.** Only when the referee explicitly opens a zoomed review: read full-resolution frames from the flagged window, optionally undistort, denoise, apply CLAHE local contrast, sharpen and upscale, crop around the ball position, and draw the court boundary once homography exists. Present the original beside the enhanced view and label the enhancement. No ML super-resolution and no automated in/out result.

**Two cameras.** Front and back cameras cover each other's blind spots (FR-27 to FR-32, C-9, NFR-8, NFR-11). This is not built yet.

Foundation: the sidecar keeps two captures open, each with a `camera_id` (for example `front` and `back`). `POST /video/connect` takes a `camera_id` so connecting one camera does not drop the other. Each camera has its own four-corner calibration, its own ball tracker, and its own reader thread that keeps the latest frame. All `cv2` reads, including those for `/live/preview` and `/live/frames`, run off the asyncio event loop (this is also the rest of GitHub issue #4). Every frame header, stream socket, event and timeline marker carries `camera_id`.

Two analysis modes, chosen from the active ONNX provider (FR-32), with a config override:

- **Analyze both** (default when the provider is a GPU: CUDA, DirectML, CoreML or ROCm, per NFR-10). Both cameras' frames go through the ball and court models every tick, batched as 2 where possible.
- **Auto-switch** (fallback when on CPU, or when set by config). The front camera is primary. Inference switches to the back camera after N consecutive ball misses on the active camera (default about 3–5, configurable). While on the secondary, the sidecar checks the primary every ~5th frame and switches back when it sees the ball. Only inference is switched; both cameras keep being read. On a switch, a replay buffer of the last 0.5–1 s of the new camera's frames is run through the model to fill the gap. Optional court-zone handover can use each camera's calibration to switch before the ball enters the active camera's blind spot.

Events seen by both cameras are merged: a bounce or exit flagged twice is kept once, using the higher-confidence detection. Expected cost is about 1.2× for auto-switch, about 2× for analyze-both on CPU, and roughly 1.3× for analyze-both on GPU; these figures are estimates only (NFR-8). Stereo triangulation remains out of scope.

## 8. Decisions and open items

- **Server-side annotation is the primary render path.** The frontend overlay painter was removed because it duplicated the OpenCV drawing and caused green/red flicker. The header still carries raw detections, so a client-side overlay can be reintroduced later as a fallback using `header.width`/`header.height` scaling. This is why the app does not paint boxes itself.
- **Calibration gate.** `/live/frames` refuses to start before four corners are confirmed; `/live/preview` exists so a camera can be aimed first.
- **No rewinding.** Snapshot and analysis start from the source's current position; the earlier "replay from the bookmark" flow is not built.
- **Zoom and enhancement are review-only.** A normal run only flags events; nothing zooms, enhances or rules automatically. Enhancement is classical OpenCV only.
- **Two cameras cover each other's blind spots.** Analyze both is the default on GPU; auto-switch is the CPU or config fallback. Every event is tagged with a camera id, and duplicates across cameras are merged.
- Open: homography units, frame retention and eviction, still frame vs. clip for review, review window length, enhancement settings, minimum hardware, and first packaging target. These are tracked in `REQUIREMENTS.md` section 13. Second-camera mounting (front and back) and per-camera corner calibration are decided under FR-27.
