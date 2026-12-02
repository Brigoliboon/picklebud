"""Provider selection for ONNX Runtime (NFR-10).

Mocks onnxruntime so these tests do not need a GPU or a real model file.
"""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import detector


class _FakeInput:
    name = "images"


class _FakeOutput:
    shape = [1, 5, 10]


class _FakeMeta:
    custom_metadata_map: dict = {}


class _FakeSession:
    def __init__(self, path, providers):
        self.path = path
        self._providers = list(providers)

    def get_providers(self):
        return list(self._providers)

    def get_inputs(self):
        return [_FakeInput()]

    def get_outputs(self):
        return [_FakeOutput()]

    def get_modelmeta(self):
        return _FakeMeta()


def test_select_uses_cpu_when_only_cpu_is_available():
    assert detector.select_execution_providers(["CPUExecutionProvider"]) == [
        "CPUExecutionProvider"
    ]


def test_select_ignores_unlisted_providers_like_azure():
    assert detector.select_execution_providers(
        ["AzureExecutionProvider", "CPUExecutionProvider"]
    ) == ["CPUExecutionProvider"]


def test_select_prefers_cuda_and_keeps_cpu_as_fallback():
    assert detector.select_execution_providers(
        ["CPUExecutionProvider", "CUDAExecutionProvider"]
    ) == ["CUDAExecutionProvider", "CPUExecutionProvider"]


def test_select_uses_preference_order_when_several_gpus_are_present():
    assert detector.select_execution_providers(
        [
            "CoreMLExecutionProvider",
            "CUDAExecutionProvider",
            "DmlExecutionProvider",
            "CPUExecutionProvider",
        ]
    ) == [
        "CUDAExecutionProvider",
        "DmlExecutionProvider",
        "CoreMLExecutionProvider",
        "CPUExecutionProvider",
    ]


def test_session_uses_cpu_when_only_cpu_is_available(monkeypatch):
    created = []

    def factory(path, providers):
        created.append(list(providers))
        return _FakeSession(path, providers)

    monkeypatch.setattr(detector.ort, "InferenceSession", factory)
    monkeypatch.setattr(
        detector.ort,
        "get_available_providers",
        lambda: ["AzureExecutionProvider", "CPUExecutionProvider"],
    )
    session, used, active = detector.create_inference_session("dummy.onnx")
    assert created == [["CPUExecutionProvider"]]
    assert used == ["CPUExecutionProvider"]
    assert active == "CPUExecutionProvider"
    assert session.get_providers() == ["CPUExecutionProvider"]


def test_session_prefers_gpu_and_keeps_cpu_in_the_list(monkeypatch):
    created = []

    def factory(path, providers):
        created.append(list(providers))
        return _FakeSession(path, providers)

    monkeypatch.setattr(detector.ort, "InferenceSession", factory)
    monkeypatch.setattr(
        detector.ort,
        "get_available_providers",
        lambda: ["CUDAExecutionProvider", "CPUExecutionProvider"],
    )
    session, used, active = detector.create_inference_session("dummy.onnx")
    assert created == [["CUDAExecutionProvider", "CPUExecutionProvider"]]
    assert used[0] == "CUDAExecutionProvider"
    assert "CPUExecutionProvider" in used
    assert active == "CUDAExecutionProvider"
    assert session.get_providers()[0] == "CUDAExecutionProvider"


def test_session_falls_back_to_cpu_when_gpu_create_fails(monkeypatch):
    created = []

    def factory(path, providers):
        created.append(list(providers))
        if "CUDAExecutionProvider" in providers:
            raise RuntimeError("CUDA provider failed to load")
        return _FakeSession(path, providers)

    monkeypatch.setattr(detector.ort, "InferenceSession", factory)
    monkeypatch.setattr(
        detector.ort,
        "get_available_providers",
        lambda: ["CUDAExecutionProvider", "CPUExecutionProvider"],
    )
    session, used, active = detector.create_inference_session("dummy.onnx")
    assert created[0] == ["CUDAExecutionProvider", "CPUExecutionProvider"]
    assert created[1] == ["CPUExecutionProvider"]
    assert used == ["CPUExecutionProvider"]
    assert active == "CPUExecutionProvider"
    assert session.get_providers() == ["CPUExecutionProvider"]


def test_detector_records_the_active_provider(monkeypatch):
    monkeypatch.setattr(detector.ort, "InferenceSession", _FakeSession)
    monkeypatch.setattr(
        detector.ort,
        "get_available_providers",
        lambda: ["DmlExecutionProvider", "CPUExecutionProvider"],
    )
    det = detector.YoloDetector(Path("dummy.onnx"))
    assert det.providers[0] == "DmlExecutionProvider"
    assert "CPUExecutionProvider" in det.providers
    assert det.active_provider == "DmlExecutionProvider"
