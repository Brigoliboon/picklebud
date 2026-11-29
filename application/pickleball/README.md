# PickleBud desktop app

Flutter desktop client for source selection, court calibration, annotated live video and the bounce/exit bookmark timeline.

```bash
flutter pub get
flutter run -d windows      # or linux / macos
flutter analyze && flutter test
```

The app launches the sidecar in `../../server` when a `.venv` Python executable is available; see [docs/LOCAL_DEV.md](../../docs/LOCAL_DEV.md) for setup and the integration-test caveat.

See the monorepo root for [README.md](../../README.md), [REQUIREMENTS.md](../../REQUIREMENTS.md), [IMPLEMENTATION.md](../../IMPLEMENTATION.md) and [docs/USER_GUIDE.md](../../docs/USER_GUIDE.md).
