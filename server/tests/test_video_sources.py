"""GET /video/sources: active camera is never reopened, probing is off the
event loop, and results are cached. cv2.VideoCapture is mocked, so no real
camera is opened."""

import importlib
import sys
import threading
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

SERVER_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVER_DIR))
main = importlib.import_module("main")


class FakeCapture:
    opened: list = []          # every index that was opened
    available = {0, 1}         # indices that report isOpened()
    gate = None                # optional (started_event, release_event)

    def __init__(self, index, *args):
        self.index = index
        FakeCapture.opened.append(index)
        if FakeCapture.gate is not None:
            started, release = FakeCapture.gate
            started.set()
            release.wait(timeout=5)

    def isOpened(self):
        return self.index in FakeCapture.available

    def release(self):
        pass

    def get(self, prop):
        return 0

    def read(self):
        return False, None


@pytest.fixture(autouse=True)
def fake_cv2(monkeypatch):
    FakeCapture.opened = []
    FakeCapture.available = {0, 1}
    FakeCapture.gate = None
    monkeypatch.setattr(main.cv2, "VideoCapture", FakeCapture)
    monkeypatch.setattr(main, "_active_capture", None)
    monkeypatch.setattr(main, "_active_camera_index", None)
    monkeypatch.setattr(main, "_sources_cache", None)
    yield


def test_sources_response_shape_and_range():
    with TestClient(main.app) as client:
        body = client.get("/video/sources").json()
    assert body == {"cameras": [0, 1]}
    assert sorted(set(FakeCapture.opened)) == list(range(main.MAX_CAMERA_INDEX + 1))


def test_active_camera_is_not_reopened_but_still_listed(monkeypatch):
    monkeypatch.setattr(main, "_active_capture", FakeCapture(0))
    monkeypatch.setattr(main, "_active_camera_index", 0)
    FakeCapture.opened = []
    with TestClient(main.app) as client:
        body = client.get("/video/sources").json()
    assert 0 not in FakeCapture.opened
    assert body == {"cameras": [0, 1]}


def test_active_camera_is_listed_even_if_probe_would_fail(monkeypatch):
    FakeCapture.available = {1}
    monkeypatch.setattr(main, "_active_capture", FakeCapture(0))
    monkeypatch.setattr(main, "_active_camera_index", 0)
    with TestClient(main.app) as client:
        body = client.get("/video/sources").json()
    assert body == {"cameras": [0, 1]}


def test_connect_camera_then_sources_skips_that_index(monkeypatch):
    with TestClient(main.app) as client:
        resp = client.post("/video/connect", json={"kind": "camera", "source": "1"})
        assert resp.status_code == 200
        FakeCapture.opened = []
        body = client.get("/video/sources").json()
        assert 1 not in FakeCapture.opened
        assert 1 in body["cameras"]
        # After disconnect the cache is dropped and index 1 is probed again.
        client.post("/video/disconnect")
        FakeCapture.opened = []
        client.get("/video/sources")
        assert 1 in FakeCapture.opened


def test_results_are_cached_between_calls():
    with TestClient(main.app) as client:
        client.get("/video/sources")
        FakeCapture.opened = []
        body = client.get("/video/sources").json()
    assert FakeCapture.opened == []
    assert body == {"cameras": [0, 1]}


def test_cache_expires(monkeypatch):
    with TestClient(main.app) as client:
        client.get("/video/sources")
        monkeypatch.setattr(main, "_SOURCES_CACHE_TTL", 0.0)
        FakeCapture.opened = []
        client.get("/video/sources")
    assert FakeCapture.opened  # probed again


def test_slow_probe_does_not_block_health():
    started, release = threading.Event(), threading.Event()
    FakeCapture.gate = (started, release)
    result = {}

    with TestClient(main.app) as client:
        def probe():
            result["sources"] = client.get("/video/sources").json()

        worker = threading.Thread(target=probe, daemon=True)
        worker.start()
        assert started.wait(timeout=5), "probe never started"
        # The probe is now stuck inside cv2.VideoCapture. /health must still answer.
        health_done = threading.Event()

        def health():
            result["health"] = client.get("/health").json()
            health_done.set()

        h = threading.Thread(target=health, daemon=True)
        h.start()
        answered = health_done.wait(timeout=3)
        release.set()
        worker.join(timeout=10)
        h.join(timeout=5)

    assert answered, "/health blocked while /video/sources was probing"
    assert result["health"] == {"status": "ok"}
    assert result["sources"] == {"cameras": [0, 1]}
