# API quick start

The sidecar listens on `http://127.0.0.1:8790` only. REST controls the source and calibration; WebSocket carries frames. Interactive docs for the REST routes are at `http://127.0.0.1:8790/docs`. For what each route means, see `docs/DESIGN.md`.

## Basics

```bash
curl -s http://127.0.0.1:8790/health
# {"status":"ok"}
```

All request bodies are JSON. Errors return a JSON body with a `detail` string and a 4xx status.

## 1. Video sources

List cameras and local sample videos:

```bash
curl -s http://127.0.0.1:8790/video/sources
# {"cameras":[0]}

curl -s http://127.0.0.1:8790/video/samples
# {"samples":["/home/.../server/sample.mp4"]}
```

`/video/sources` probes camera indices 0–9 in a worker thread, so it does not block `/health` or the streams. The camera that is currently connected is reported as available without being reopened, and the probe result is cached for 10 seconds (connecting or disconnecting clears it). The app calls it once when the sidecar becomes reachable and when you switch to the camera source, not on every health check.

Connect a camera (integer index), a local file, or a network camera:

```bash
curl -s -X POST http://127.0.0.1:8790/video/connect \
  -H 'Content-Type: application/json' \
  -d '{"kind":"camera","source":"0"}'

curl -s -X POST http://127.0.0.1:8790/video/connect \
  -H 'Content-Type: application/json' \
  -d '{"kind":"file","source":"/absolute/path/to/clip.mp4"}'

curl -s -X POST http://127.0.0.1:8790/video/connect \
  -H 'Content-Type: application/json' \
  -d '{"kind":"rtsp","source":"rtsp://camera.local/stream"}'
```

Success returns `connected`, `kind`, `source`, `width`, `height`, and `fps` / `frame_count` (null when the source does not report them). A bad camera index, an unknown `kind`, a missing file or a URL without an `rtsp://`, `http://` or `https://` prefix returns 400 (missing file returns 404).

Check and release the source:

```bash
curl -s http://127.0.0.1:8790/video/status
# {"connected":true,"width":1280,"height":720}

curl -s -X POST http://127.0.0.1:8790/video/disconnect
# {"disconnected":true}
```

Connecting or disconnecting resets the ball track and clears court confirmation.

### Two cameras (planned)

Front and back cameras (FR-27 to FR-32) are not built yet. The planned contract:

- `POST /video/connect` accepts a `camera_id` (for example `front` or `back`) so both captures can stay open. Connecting one camera must not drop the other.
- `/video/status`, `/live/preview` and `/live/frames` headers, and every event, include `camera_id`.
- All `cv2` reads run in a per-camera reader thread off the event loop, including `/live/preview` and `/live/frames`.
- Analysis mode is chosen from the active ONNX provider: **analyze both** on GPU (both frames go through the models every tick, batched as 2 where possible) and **auto-switch** on CPU or when set by config (front is primary; inference switches after consecutive misses, with a short replay buffer).
- Events seen by both cameras are merged; the higher-confidence detection is kept.

## 2. Raw preview

`WS /live/preview?fps=N` works as soon as a source is connected; no calibration needed and no inference is run. The default `fps` is 10, capped at 60 and paced to the source fps.

Each frame arrives as two WebSocket messages in order:

1. Text message: `{"type":"preview","frame_index":0,"timestamp":1.23,"width":1280,"height":720,"detections":[],"events":[]}`
2. Binary message: JPEG bytes.

End of file: `{"type":"end","frame_index":999}` with no binary message. With no source: `{"type":"error","detail":"no video source connected"}` and the socket closes.

## 3. Court setup

Capture the current frame as a JPEG (a source must be connected):

```bash
curl -s http://127.0.0.1:8790/setup/snapshot -o snapshot.jpg
```

Ask the sidecar to propose corners:

```bash
curl -s -X POST http://127.0.0.1:8790/setup/detect-court
```

The response has `court_ready`, `corners` (raw detector dicts), `points` (four ordered `[x, y]` pairs) and the source `width` / `height`. Detection does **not** confirm the court.

```bash
curl -s http://127.0.0.1:8790/setup/court
# {"court_ready":true,"calibrated":false,"corners":[[...],...],"width":1280,"height":720}
```

Confirm four possibly referee-adjusted points. They must be exactly four two-number points within the frame bounds:

```bash
curl -s -X POST http://127.0.0.1:8790/setup/confirm-court \
  -H 'Content-Type: application/json' \
  -d '{"corners":[[1200,80],[80,80],[1200,650],[80,650]]}'
# {"status":"calibrated"}
```

Corner order is 1=top-right, 2=top-left, 3=bottom-right, 4=bottom-left; the server reorders crossed input. Only after confirmation will `/live/frames` stream.

Recalibrate without dropping the source:

```bash
curl -s -X POST http://127.0.0.1:8790/match/recalibrate
# {"phase":"SETUP"}
```

The current phase can be read from `GET /match/phase`; it is one of `IDLE`, `SETUP` or `LIVE_TRACKING`, derived from the source and confirmation state.

## 4. Analyzed frame stream

`WS /live/frames?fps=N` requires a confirmed court. The default `fps` is 15, clamped to 1–30. Inference runs in a worker thread; each frame is sent as a JSON text header followed by a quality-80 JPEG.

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

- `events` is `ball_bounce_near_boundary`, `ball_exit_boundary` or `none`.
- `bounce` and `exit` carry the frame position and timestamp; either may be null.
- Confirmed corners are also returned as detections labelled `C1`–`C4` with `is_court: true`.
- `boundary_distance_px` is a pixel distance, signed positive inside the court polygon.
- End of file: `{"type":"end","frame_index":999}`. Without calibration: `{"type":"error","detail":"court not calibrated — confirm court corners first"}` and the socket closes.

The Dart client that parses this framing is `application/pickleball/lib/core/frame_stream_client.dart`.

## Not implemented

- `POST /review/analyze-bounce` does not exist; dispute review is a planned requirement (FR-18 to FR-20).
- `WS /live/events` does not exist; events are carried in the `/live/frames` header.
- No authentication, pagination, filtering or sorting: this is a localhost-only control API.
