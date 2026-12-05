# Models: training and accuracy

PickleBud uses two YOLOv8-style ONNX models in the sidecar: a court-corner detector and a ball detector. Released files, hashes and how to switch versions are in [docs/MODELS.md](docs/MODELS.md) and [server/assets/model/MANIFEST.md](server/assets/model/MANIFEST.md). This document covers how the models are trained and how we judge them on real play.

The models only supply evidence. Flags are for the referee; the app never calls a shot in or out (C-8).

## The two models

- **Court corners.** Detects the four court corners. The exported classes are `C1`–`C4`. Those labels do not themselves guarantee a geometric order; `AnalysisEngine.order_corners()` then numbers the points 1=TR, 2=TL, 3=BR, 4=BL.
- **Ball.** Detects the pickleball (`pickleball`). Tracking, short-occlusion coasting and bounce/exit logic live in `ball_tracker.py`, not in the detector.

## Dataset

Both datasets are annotated by the project owner in Roboflow.

The first training data came from YouTube pickleball footage, mostly 16:9. That aspect ratio is fine: Roboflow and `detector.py` both letterbox frames to 640×640 with padding, so nothing is stretched. What matters more is how the owner's camera looks compared with those clips — height, angle, lens, motion blur and lighting. Add a few hundred labelled frames from that camera to the training set, and keep some of those clips out of training for the held-out test described below.

## Training pipeline

Preprocessing is done once in Roboflow, as a single dataset version. Augmentation is done in Colab through Ultralytics training arguments. Do not enable the same transforms in both places, or they stack.

Training-only augmentation is never copied into the sidecar. Preprocessing must match `server/detector.py` exactly. Train both models with `imgsz=640` so the size matches the Roboflow resize and the detector.

### What the sidecar does at inference

`YoloDetector` letterboxes every frame to `MODEL_IMGSZ` (640): it scales uniformly with `min(640 / h, 640 / w)`, resizes with bilinear interpolation, pastes the result at the top-left of a 640×640 canvas, and pads the bottom and right with gray value 114. It then converts BGR to RGB, transposes to NCHW, and divides by 255. It does not stretch, grayscale, auto-contrast, or invert colours.

Roboflow preprocessing should match that letterbox (fit with padding, not stretch). Auto-orient is applied in Roboflow so upright frames reach training and the detector.

### Ball model

- **Preprocessing:** auto-orient, then resize to 640 with letterbox padding, as above. No grayscale or negative colours: colour helps separate the ball from the court.
- **Augmentation (Colab / Ultralytics):** keep the defaults, which already include colour shifts, flips, scale and mosaic. Optionally raise `hsv_v` a little for lighting changes. Light blur and motion blur help, because a moving ball looks blurry; light noise and a slight scale or crop are fine. Horizontal flip is allowed. Avoid heavy rotation and vertical flip.
- **Data:** include frames where the ball is blurry, partly hidden, near a line, or in different lighting, plus some frames with no ball, labelled empty.

### Court model

- **Preprocessing:** the same auto-orient and 640 letterbox. Grayscale or auto-contrast was optional and is **not** applied in `detector.py`. If either is ever added in Roboflow, `detector.py` must apply the same step for the court model only, or inference will not match training.
- **Augmentation (Colab / Ultralytics):** set `fliplr=0.0`. A horizontal flip would swap left and right corner classes (TR with TL, BR with BL), even when the exported names are `C1`–`C4`. Use a little `perspective` or shear for different camera angles, plus brightness and contrast changes and a little blur.

## Inference cutoffs

`YoloDetector` defaults, and `AnalysisEngine` today, use `conf_threshold=0.25` and `nms_threshold=0.45` for both models. That 0.25 is the Ultralytics default, not a trained accuracy score.

If the ball model flags many things that are not balls, raise its cutoff to around 0.35 or 0.4. A per-model cutoff would be a small change in `detector.py` or `analysis.py`; it is not implemented yet.

Inference uses a GPU ONNX execution provider when one is available, and falls back to CPU otherwise (NFR-10).

## Accuracy goals

There is no official standard confidence number to hit. Colab validation scores (mAP50, precision, recall) are the training gate. Trust on real play comes only from a held-out test on footage the model never saw.

### Training gates

These are project rules of thumb, not an official standard:

- **Court:** validation mAP50 of 0.90 or higher. A court is large and still, so a good model should find the corners almost every time.
- **Ball:** validation mAP50 of 0.70 to 0.80 or higher. A small, fast, blurry ball is harder, so even a good ball model scores lower. Prioritise recall: a missed ball is worse than an extra box that tracking can filter out.

### Real-task goals

Our own targets, measured on the held-out set (NFR-11 to NFR-15):

- **Court:** all four corners found in at least 98% of frames, each within about 10 px at 1080p. That keeps line positions accurate to a few centimetres.
- **Ball:** found in at least 90% of the frames where it is actually visible (recall), and at least 90% of detected balls are real (precision). Tracking should cover short gaps of a few frames.
- **Line calls:** at least 95% of bounces agree with the owner's replay in/out judgment. Calls within about 5 cm of a line are flagged "close" rather than stated with certainty. A 5 cm check needs the planned court homography (FR-10); today boundary distance is a pixel distance, not a physical one. This metric is only for evaluation. The product still does not make an automated ruling.
- **Speed:** smooth real-time on GPU, and still usable on the CPU fallback.

### How to test

Keep at least 10 clips out of training entirely. Use different courts, lighting, camera angles and times of day, including footage from the owner's camera. Label a few hundred frames, and note about 50 bounces with the correct in or out call, judged by the owner on replay.

If the model misses the targets on clips it has never seen, the usual fix is more training frames from the conditions where it failed, then a retrain. Do not tune against the held-out set until it stops being a fair test.

## Results

Fill these in from Colab validation and the held-out evaluation. Do not invent numbers.

| Check | Target | Result |
|---|---|---|
| Court validation mAP50 | ≥ 0.90 | TBD |
| Ball validation mAP50 | 0.70–0.80 or higher | TBD |
| Court: all four corners found | ≥ 98% of frames | TBD |
| Court: corner error at 1080p | within ~10 px | TBD |
| Ball recall (visible frames) | ≥ 90% | TBD |
| Ball precision | ≥ 90% | TBD |
| Line-call agreement with replay | ≥ 95% of ~50 calls | TBD |
| Speed | smooth real-time on GPU; usable on CPU | TBD |
