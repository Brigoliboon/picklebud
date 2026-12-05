# Referee guide: reviewing a court call with PickleBud

PickleBud presents evidence; it does not make line calls. You connect a camera or recording, calibrate the court corners, watch the annotated feed, and use the timeline of bounce and exit bookmarks to find what you need. Every ruling is yours.

## What you need

- The desktop app and its sidecar running on the same machine. The app starts the sidecar itself when it finds the Python virtual environment next to `server/main.py`.
- A camera, a local video file, or a network camera URL. Camera and file sources are available in the app; network URLs can be connected through the sidecar API.

## The steps at a glance

1. Connect a source — raw preview starts immediately.
2. Detect the court corners on the snapshot.
3. Drag the four handles to line them up, then confirm.
4. The annotated feed and the event timeline start.
5. Use the timeline bookmarks while reviewing. Recalibrate at any time.

## 1. Start the app and check the sidecar

The status badge in the app bar polls the sidecar's `/health` every three seconds. It shows whether the sidecar is connected and does not wait on camera detection. If it stays disconnected, start the sidecar manually as described in `docs/LOCAL_DEV.md`.

## 2. Choose a video source

The left panel has two source modes:

- **Camera** — pick a camera from the dropdown. The list is loaded when the sidecar first connects and each time you switch to Camera; plug a camera in, then switch to Video File and back to refresh it. When the sidecar reports no cameras, the app offers indices 0–8 as a fallback.
- **Video File** — type an absolute path or use **Browse** to pick a file (`mp4`, `mov`, `avi`, `mkv`, `webm`, `m4v`). Buttons for local sample videos may also be shown.

Press **Connect**. The sidecar opens the source and a raw preview begins. This preview has no inference and works before calibration, so you can aim the camera or check that a file plays.

Press **Disconnect** to release the source. Connecting a different source also releases the previous one and resets any calibration.

## 3. Detect the court

Press **1 · Detect Court**. The app grabs the current frame and asks the sidecar to propose four corners. The snapshot opens in a calibration viewport with four numbered handles:

- 1 = top-right
- 2 = top-left
- 3 = bottom-right
- 4 = bottom-left

Drag any handle to line the polygon up with the court. The handles are clamped to the image bounds; the view scales to fit without cropping. **Resume preview** returns to the raw feed without saving anything.

If the detector cannot find all four corners, the app shows **Court not fully visible** with **Back to preview** (restarts the raw preview) and **Retry detect** instead of guessing positions. Retry after improving the camera angle or lighting.

## 4. Confirm and start the analyzed feed

Press **2 · Confirm Court & Start Stream** once all four handles are placed. The sidecar stores the points and the analyzed stream begins: frames are annotated server-side with court lines, corner markers, ball boxes and a ring on a detected bounce. The sidecar refuses to start this stream before confirmation.

**Recalibrate Court** clears the confirmation and returns to the raw preview while keeping the source connected. **Resume preview** does the same from the calibration viewport.

## 5. Read the live feed and timeline

The viewport shows the newest decoded frame. Badges show the current phase (`IDLE`, `SETUP` or `LIVE_TRACKING`) and court status; the status bar repeats the phase and court state.

Below the viewport, the timeline shows two kinds of bookmark:

- **Yellow** — `ball_bounce_near_boundary`: the ball bounced close to the court boundary.
- **Red** — `ball_exit_boundary`: the ball crossed out of the court polygon.

The counts beside the legend are totals for the current session. The log keeps at most 500 markers, dropping the oldest, and the time scale compacts continuously so the newest marker stays visible. There is no scrub bar: this is a live timeline, not a replay control.

A bounce bookmark means "look here". A bounce just inside or just outside the line is reported the same way. The app does not label anything in or out.

## 6. Limitations to be aware of

- The sidecar holds one source at a time and starts analysis from the frame available when you confirm; it does not rewind a recording.
- Boundary distance is measured in image pixels, not physical units; there is no homography yet.
- A bounce is inferred from a vertical direction change. Fast horizontal shots or long occlusions can be missed.
- There is no scoring, bookmark-to-review screen, zoomed crop, match history or saved rulings yet. Those are listed as planned in `REQUIREMENTS.md`.
- When zoomed review is built, it will only open on an explicit request from you. A normal run only leaves the yellow/red flag on the timeline; no frame is automatically enhanced or enlarged.
- Two-camera support is planned: front and back cameras cover each other's blind spots. On a GPU both are analyzed at once; on CPU the sidecar auto-switches inference, with the front camera as primary. Each flag will record which camera raised it.
