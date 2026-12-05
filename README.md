# PickleBud

A desktop referee-assist app for pickleball: calibrate a court once, watch an annotated live feed with boundary-event bookmarks, and review the exact bounce frame before making a ruling.

The AI's role is strictly **evidence retrieval and presentation**, not adjudication. PickleBud never calls a shot in or out; the referee does.

## Features

- Camera, local video file, or RTSP/HTTP URL as the video source (camera and file wired in the app; RTSP accepted by the sidecar API)
- Raw live preview for aiming the camera before calibration
- Court-corner detection from a single frame, with four draggable corner handles and manual confirmation
- ONNX ball detection and trajectory tracking with short-occlusion coasting
- Single-shot bounce-near-boundary and exit-boundary events
- Server-side annotated JPEG stream plus a JSON header of raw detections for the client
- Bounce and exit marker timeline in the app, with counts and legend
- Localhost-only sidecar launched and shut down by the desktop app

A normal run only **flags** near-boundary moments as yellow bounce and red exit markers on a time-scaled timeline; it never zooms, enhances or rules automatically. Zooming is a separate, human-triggered review action.

Not built yet: review timeframes around markers, on-demand preprocessing/enhancement and zoomed crop, two cameras (analyze both on GPU, auto-switch on CPU), homography to court dimensions, the frame ring buffer, on-demand bounce re-analysis, scoring, Firestore persistence and match history, and single-installer packaging. See `REQUIREMENTS.md` for the full list and `IMPLEMENTATION.md` for progress.

## Stack

| Part | Tech |
|---|---|
| Desktop app | Flutter 3.41.6 / Dart 3.11.4 (`http`, `web_socket_channel`, `file_selector`) |
| Sidecar | Python 3.12, FastAPI, Uvicorn, OpenCV, ONNX Runtime, NumPy |
| Models | ONNX (`court_detection-v1.onnx`, `ball_tracker-v2.onnx`) on GPU when available, otherwise CPU |
| Transport | REST over HTTP and annotated frames over WebSocket, both on `127.0.0.1:8790` |
| Tests | `pytest` for the sidecar; `flutter analyze` and `flutter test` for the app |

## Architecture

How the pieces connect, and how a camera frame becomes a bounce or exit flag on the timeline. The same images are in the docs linked under each preview.

**System architecture** — the Flutter desktop app, the local FastAPI sidecar, OpenCV, ONNX Runtime (CUDA GPU or CPU), and the front and back cameras.

![PickleBud system architecture: cameras, sidecar and Flutter desktop app](docs/images/architecture/picklebud_system_architecture.png)

More: [Design](docs/DESIGN.md#architecture-overview) ([SVG](docs/images/architecture/picklebud_system_architecture.svg))

**Data flow** — from camera frames, through per-camera reader threads and court plus ball inference, to merged events on the app timeline.

![PickleBud data flow from cameras to the timeline](docs/images/architecture/picklebud_data_flow.png)

More: [Design, two-camera design](docs/DESIGN.md#7-planned-review-and-dual-camera-design) ([SVG](docs/images/architecture/picklebud_data_flow.svg))

The Flutter app owns source selection and display. The Python sidecar owns decoding, inference, annotation and event detection. The app tells the sidecar what to open over REST; the sidecar pushes a JSON header and an annotated JPEG for every frame over WebSocket. Both run locally, and no data leaves the machine. Dashed clusters in the diagrams are planned (M9); solid clusters are already built.

## Repo layout

```
picklebud/
├── server/                    # Python sidecar, models, tests, sample videos
│   ├── main.py                # REST + WebSocket routes
│   ├── analysis.py            # AnalysisEngine: corners, annotation, events
│   ├── ball_tracker.py        # trajectory, bounce and exit logic
│   ├── detector.py            # YOLOv8-style ONNX detector
│   ├── assets/model/          # ONNX model files
│   └── tests/                 # pytest suite and POC helpers
├── application/pickleball/    # Flutter desktop client
│   ├── lib/                   # app shell, core clients, setup UI, feed page
│   └── test/                  # unit, widget and live integration tests
├── docs/                      # design, local setup, API, user guides and model versioning
├── MODELS.md                  # training, preprocessing and accuracy goals
├── REQUIREMENTS.md            # what to build (FR / C / NFR ids)
├── IMPLEMENTATION.md          # build order, checkpoints and progress log
├── CHANGELOG.md               # notable changes
├── AGENTS.md                  # workflow rules
└── README.md
```

## Getting started

### Prerequisites
- Python 3.12+ and a virtual environment
- Flutter 3.41.6 (Dart 3.11.4) with a desktop target enabled
- A camera, a local video file, or a reachable RTSP/HTTP camera

### Sidecar
```bash
cd server
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -m uvicorn main:app --host 127.0.0.1 --port 8790
```
For a detached local run, `./launch_sidecar.sh` starts the same command and polls `/health`. API docs for the running service are at `http://127.0.0.1:8790/docs`.

### Desktop app
```bash
cd application/pickleball
flutter pub get
flutter run -d windows      # or linux / macos
```
The app starts the sidecar itself if a `.venv` exists next to `server/main.py`. Use the source panel to connect a camera or pick a video file, then follow **1 · Detect Court** and **2 · Confirm Court & Start Stream**. See the [user guide](docs/USER_GUIDE.md).

### Tests
```bash
cd server && .venv/bin/python -m pytest -q      # 37 tests
cd application/pickleball && flutter analyze && flutter test
```
The Flutter integration test needs a running sidecar and currently uses a sample path from an older folder name; see [local development](docs/LOCAL_DEV.md).

## Documentation

| Doc | What it covers |
|---|---|
| [DESIGN.md](docs/DESIGN.md) | Architecture, sidecar and client modules, REST and WebSocket contracts, decisions |
| [LOCAL_DEV.md](docs/LOCAL_DEV.md) | Set up the sidecar and app, run the tests, known environment issues |
| [API_GUIDE.md](docs/API_GUIDE.md) | `curl` examples for every REST route and the frame-stream protocol |
| [USER_GUIDE.md](docs/USER_GUIDE.md) | Referee guide to sources, calibration, preview, live feed and timeline |
| [docs/MODELS.md](docs/MODELS.md) | ONNX model versions, how to switch them, and how to add a new export |
| [MODELS.md](MODELS.md) | Training, preprocessing, augmentation and accuracy goals for both models |
| [REQUIREMENTS.md](REQUIREMENTS.md) | Requirements, scope, privacy and open questions |
| [IMPLEMENTATION.md](IMPLEMENTATION.md) | Checkpoints and progress |
| [CHANGELOG.md](CHANGELOG.md) | Notable changes |

## Contributing

Read `AGENTS.md` first. Work through `IMPLEMENTATION.md` in order, use one branch per checkpoint, add tests with every change, and tick the checkbox only when lint and tests pass. No release has been tagged yet.

## Privacy

The current build keeps video and frames on the local machine, uses no accounts or cloud storage, and exposes the sidecar only on localhost. See `REQUIREMENTS.md` section 9 before adding persistence.

## Author

devxploit (Brigoliboon).
