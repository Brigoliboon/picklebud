#!/usr/bin/env python3
"""Generate PickleBud architecture and data-flow diagrams.

Style matches the SignalScape diagrams: the `diagrams` package, Graphviz,
DejaVu Sans, product icons, and the same colours and typography.

Requires the `diagrams` package and a Graphviz `dot` binary on PATH.
Outputs PNG and SVG files next to this script (or under --out).
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ICONS = ROOT / "icons"

# Prefer a repo-local Graphviz prefix if present, otherwise whatever
# `dot` is already on PATH.
local_gv = ROOT / ".gv" / "bin"
if local_gv.is_dir():
    os.environ["PATH"] = str(local_gv) + os.pathsep + os.environ.get("PATH", "")

from diagrams import Cluster, Diagram, Edge
from diagrams.custom import Custom
from diagrams.onprem.client import Client
from diagrams.programming.framework import FastAPI, Flutter
from diagrams.programming.language import Python


class Logo(Custom):
    """Custom icon node with dark labels (upstream Custom uses white text)."""

    fontcolor = "#1a1a1a"


GRAPH_ATTR = {
    "fontsize": "24",
    "fontname": "DejaVu Sans",
    "fontcolor": "#1a1a1a",
    "bgcolor": "white",
    "pad": "0.7",
    "nodesep": "0.7",
    "ranksep": "1.0",
    "dpi": "160",
    "compound": "true",
    "newrank": "true",
}
NODE_ATTR = {
    "fontsize": "13",
    "fontname": "DejaVu Sans",
    "fontcolor": "#1a1a1a",
    "labelloc": "b",
}
EDGE_ATTR = {
    "fontsize": "12",
    "fontname": "DejaVu Sans",
    "fontcolor": "#1f2937",
    "color": "#4a5568",
    "penwidth": "1.6",
}


def cluster_attr(bg: str, dashed: bool = False) -> dict:
    style = "dashed,rounded" if dashed else "rounded"
    return {
        "bgcolor": bg,
        "pencolor": "#6b7280",
        "penwidth": "1.6",
        "fontsize": "16",
        "fontname": "DejaVu Sans Bold",
        "fontcolor": "#1f2937",
        "style": style,
        "margin": "22",
        "labeljust": "l",
    }


def edge(label: str = "", **kwargs) -> Edge:
    attrs = {}
    if label:
        attrs["label"] = " " + label + " "
    attrs.update(kwargs)
    return Edge(**attrs)


def xedge(label: str, **kwargs) -> Edge:
    """Same-rank edge label. Graphviz drops `label` on rank=same edges."""
    attrs = {"xlabel": " " + label + " "}
    attrs.update(kwargs)
    return Edge(**attrs)


def icon(name: str) -> str:
    path = ICONS / name
    if not path.is_file():
        raise FileNotFoundError(f"Missing icon: {path}")
    return str(path)


def diagram_kwargs(filename: str, direction: str = "LR", out_dir: Path | None = None) -> dict:
    dest = (out_dir or ROOT) / filename
    return dict(
        filename=str(dest),
        direction=direction,
        curvestyle="curved",
        outformat=["png", "svg"],
        show=False,
        graph_attr=GRAPH_ATTR,
        node_attr=NODE_ATTR,
        edge_attr=EDGE_ATTR,
    )


OUT_DIR: Path = ROOT


def draw_system_architecture() -> None:
    attrs = dict(diagram_kwargs("picklebud_system_architecture", "LR", OUT_DIR))
    attrs["graph_attr"] = {
        **GRAPH_ATTR,
        "ranksep": "0.7",
        "nodesep": "0.45",
    }
    with Diagram(
        "PickleBud system architecture",
        **attrs,
    ):
        with Cluster("Cameras", graph_attr=cluster_attr("#FFF8E1")):
            front = Logo("Front camera\nprimary", icon("camera.png"))
            back = Logo("Back camera\ncovers the front\nblind spot", icon("camera.png"))
            front >> edge(style="invis") >> back

        with Cluster(
            "Python sidecar  ·  FastAPI  ·  127.0.0.1:8790",
            graph_attr=cluster_attr("#E3F2FD"),
        ):
            with Cluster(
                "Planned (M9)  ·  reader threads  (NFR-11)",
                graph_attr=cluster_attr("#FFF3E0", dashed=True),
            ):
                rfront = Python("Front reader thread\nkeeps the latest frame")
                rback = Python("Back reader thread\nkeeps the latest frame")
                rfront >> edge(style="invis") >> rback

            opencv = Logo(
                "OpenCV\ndecode, draw,\ngeometry",
                icon("opencv.png"),
            )

            with Cluster("ONNX Runtime  (NFR-10)", graph_attr=cluster_attr("#E8F5E9")):
                court = Logo("court_detection-v1.onnx", icon("onnxruntime.png"))
                ball = Logo("ball_tracker-v2.onnx", icon("onnxruntime.png"))
                ort = Logo("ONNX Runtime", icon("onnxruntime.png"))
                gpu = Logo("CUDA GPU\ndefault provider", icon("nvidia.png"))
                cpu_node = Logo("CPU fallback", icon("cpu.png"))
                # One left-to-right row: models, runtime, providers.
                court >> edge(style="invis") >> ball
                ball >> edge(style="invis") >> ort
                ort >> edge(style="invis") >> gpu
                gpu >> edge(style="invis") >> cpu_node
                court >> xedge("court") >> ort
                ball >> xedge("ball") >> ort
                ort >> xedge("GPU when available") >> gpu
                ort >> xedge("else") >> cpu_node

            with Cluster(
                "Planned (M9)  ·  analysis and merge",
                graph_attr=cluster_attr("#FFF3E0", dashed=True),
            ):
                both = Python("Analyze both\nGPU default\nbatch of 2")
                switch = Python("Auto-switch\nCPU or config\nfront primary")
                merge = Python("Event merge\nkeep higher-\nconfidence")
                both >> edge(style="invis") >> switch
                switch >> xedge("camera_id events") >> merge

            api = FastAPI("FastAPI\nserver/main.py\nREST + WebSocket")

            # Spine keeps the sidecar as a single left-to-right pipeline.
            rback >> edge(style="invis") >> opencv
            opencv >> edge(style="invis") >> court
            cpu_node >> edge(style="invis") >> both
            merge >> edge(style="invis") >> api

            rfront >> xedge("frames") >> opencv
            rback >> xedge("frames") >> opencv
            opencv >> edge("letterbox / NMS") >> ort
            gpu >> edge("analyze both") >> both
            cpu_node >> edge("auto-switch") >> switch
            merge >> edge("events") >> api

        with Cluster(
            "Desktop  ·  Flutter app",
            graph_attr=cluster_attr("#F3E5F5"),
        ):
            desktop = Client("Linux / Windows /\nmacOS desktop")
            app = Flutter("Flutter desktop\napplication/pickleball")
            timeline = Flutter("Timeline\nbounce / exit\nmarkers + camera_id")
            review = Flutter("Review\nzoomed crop\n(planned)")
            desktop >> edge(style="invis") >> app
            app >> edge(style="invis") >> timeline
            timeline >> edge(style="invis") >> review
            desktop >> edge("runs") >> app
            app >> edge("flags") >> timeline
            app >> edge("on request") >> review

        front >> edge("USB / RTSP / file") >> rfront
        back >> edge("USB / RTSP / file") >> rback
        # Pin the Flutter cluster to the right of FastAPI, same rank.
        api >> edge(style="invis") >> app
        # One bidirectional edge avoids a layout cycle that pushed the
        # Flutter cluster under the sidecar.
        api >> edge(
            "HTTP + WebSocket\n127.0.0.1:8790\n"
            "/video/connect, /setup, /health\n"
            "/live/preview, /live/frames",
            dir="both",
        ) >> app


def draw_data_flow() -> None:
    attrs = dict(diagram_kwargs("picklebud_data_flow", "TB", OUT_DIR))
    attrs["graph_attr"] = {
        **GRAPH_ATTR,
        "ranksep": "0.75",
        "nodesep": "1.0",
    }

    def row_attr(bg: str, dashed: bool = False) -> dict:
        a = cluster_attr(bg, dashed=dashed)
        a["rank"] = "same"
        return a

    with Diagram(
        "PickleBud data flow  ·  cameras to timeline",
        **attrs,
    ):
        with Cluster("1  Capture", graph_attr=row_attr("#FFF8E1")):
            front = Logo("1. Front camera\nprimary", icon("camera.png"))
            back = Logo("1. Back camera\nblind-spot cover", icon("camera.png"))
            front >> edge(style="invis") >> back

        with Cluster(
            "2  Planned (M9)  ·  reader threads  (NFR-11)",
            graph_attr=row_attr("#FFF3E0", dashed=True),
        ):
            rfront = Python("2. Front reader thread\ncv2 reads off the event loop")
            rback = Python("2. Back reader thread\ncv2 reads off the event loop")
            rfront >> xedge("both always reading") >> rback

        with Cluster("3  Latest frame", graph_attr=row_attr("#E3F2FD")):
            latest = Logo(
                "3. Latest frame\nkept per camera",
                icon("opencv.png"),
            )

        with Cluster(
            "4  Inference  ·  ONNX Runtime  (NFR-10)",
            graph_attr=row_attr("#E8F5E9"),
        ):
            court = Logo(
                "4a  Court model\ncourt_detection-v1.onnx",
                icon("onnxruntime.png"),
            )
            ball = Logo(
                "4b  Ball model\nball_tracker-v2.onnx",
                icon("onnxruntime.png"),
            )
            ort = Logo("ONNX Runtime", icon("onnxruntime.png"))
            gpu = Logo(
                "Analyze both on GPU\nbatch of 2 (default)",
                icon("nvidia.png"),
            )
            cpu_node = Logo(
                "Auto-switch on CPU\nor by config",
                icon("cpu.png"),
            )
            # Pin a single left-to-right row: models, runtime, then providers.
            court >> edge(style="invis") >> ball
            ball >> edge(style="invis") >> ort
            ort >> edge(style="invis") >> gpu
            gpu >> edge(style="invis") >> cpu_node
            court >> xedge("court") >> ort
            ball >> xedge("ball") >> ort
            ort >> xedge("GPU default") >> gpu
            ort >> xedge("CPU fallback") >> cpu_node

        with Cluster("5  Tracking", graph_attr=row_attr("#E3F2FD")):
            tracker = Python(
                "5. BallTracker per camera\ngating, coasting, smoothing"
            )

        with Cluster(
            "6–7  Planned (M9)  ·  events and merge",
            graph_attr=row_attr("#FFF3E0", dashed=True),
        ):
            events = Python(
                "6. Bounce / exit events\ntagged with camera_id"
            )
            merge = Python(
                "7. Event merge\nkeep the higher-\nconfidence detection"
            )
            events >> xedge("dedupe") >> merge

        with Cluster(
            "8  Flutter desktop app",
            graph_attr=row_attr("#F3E5F5"),
        ):
            app = Flutter("8. Flutter app\nJSON header + annotated JPEG")
            timeline = Flutter("Timeline\nbounce / exit markers")
            review = Flutter("Review\nzoomed crop (planned)")
            app >> xedge("flags") >> timeline
            timeline >> xedge("on request") >> review

        front >> edge("frames") >> rfront
        back >> edge("frames") >> rback
        rfront >> edge("latest") >> latest
        rback >> edge("latest") >> latest
        latest >> edge("letterbox / NMS") >> court
        latest >> edge("letterbox / NMS") >> ball
        # Drop to the next stage from the runtime, so later rows stay centred.
        ort >> edge("detections") >> tracker
        tracker >> edge("trajectory") >> events
        merge >> edge(
            "WebSocket  /live/frames\n127.0.0.1:8790"
        ) >> app



def finalize_svgs(out_dir: Path) -> None:
    """Rewrite Graphviz icon hrefs to relative paths under icons/."""
    import shutil

    res = None
    for cand in (
        ROOT / ".venv/lib/python3.13/site-packages/resources",
        Path(os.environ.get("VIRTUAL_ENV", "")) / "lib/python3.13/site-packages/resources",
    ):
        if cand.is_dir():
            res = cand
            break
    vendored = {}
    if res:
        mapping = {
            res / "onprem/client/client.png": "client.png",
            res / "programming/framework/fastapi.png": "fastapi.png",
            res / "programming/framework/flutter.png": "flutter.png",
            res / "programming/language/python.png": "python.png",
        }
        for src, name in mapping.items():
            if src.is_file():
                dest = ICONS / name
                if not dest.is_file():
                    shutil.copy2(src, dest)
                vendored[str(src)] = "icons/" + name

    for stem in ("picklebud_system_architecture", "picklebud_data_flow"):
        path = out_dir / f"{stem}.svg"
        text = path.read_text()
        text = text.replace(str(ICONS) + "/", "icons/")
        for src, rel in vendored.items():
            text = text.replace(src, rel)
        path.write_text(text)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--out",
        type=Path,
        default=ROOT,
        help="Directory for PNG and SVG output (default: script directory)",
    )
    args = parser.parse_args()

    global OUT_DIR
    OUT_DIR = args.out
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    missing = [
        name
        for name in ("camera.png", "opencv.png", "onnxruntime.png", "nvidia.png", "cpu.png")
        if not (ICONS / name).is_file()
    ]
    if missing:
        print("Missing icons:", ", ".join(missing), file=sys.stderr)
        return 1

    draw_system_architecture()
    draw_data_flow()
    finalize_svgs(OUT_DIR)

    for stem in ("picklebud_system_architecture", "picklebud_data_flow"):
        for ext in (".png", ".svg"):
            path = OUT_DIR / f"{stem}{ext}"
            size = path.stat().st_size if path.is_file() else 0
            print(f"wrote {path} ({size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
