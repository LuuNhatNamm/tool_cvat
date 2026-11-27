"""Preview and publish PointPillars cuboids on a CVAT 3D job."""

from collections import defaultdict
from dataclasses import dataclass
from html import escape
import math
from pathlib import Path

import cv2

from cvat_bbox_agent import AgentError, check_assignee
from job_workflow import annotations_endpoint, destination, selected_frames
from pointcloud_pcd import read_cloud
from pointpillars_preview import CLASSES, create_report, detect, load_model, output_pose
from publish_cvat_review import publish, shape_key


MODE = "PointPillars 3D (CVAT)"
AXES = {"Chọn hệ trục…": None, "KITTI · x tiến, y trái": "kitti", "VF · x trái, y sau": "vf",
        "nuScenes · x phải, y tiến": "nuscenes"}
NUSCENES_NAMES = {"Car", "Truck", "Trailer", "Bus", "Construction_vehicle", "Two_wheels", "Pedestrian", "Barrier"}


def uses_nuscenes(labels, axes=None):
    return axes == "nuscenes" or any(label["name"] in NUSCENES_NAMES - set(CLASSES) for label in labels)


@dataclass
class CuboidReview:
    output: Path
    destination: dict
    frames: dict
    labels: dict
    shapes: list


def cuboid_labels(cvat, names):
    labels = {}
    for label in cvat.list("/api/labels", job_id=cvat.job_id):
        name = label["name"]
        if name in names and label["type"] in {"cuboid", "any"} and not (label.get("parent") or label.get("parent_id")):
            if name in labels:
                raise AgentError(f"Job có nhiều nhãn {name}.")
            labels[name] = label
    if labels.keys() != set(names):
        raise AgentError("Kiểm tra nhãn cuboid trên CVAT: " + ", ".join(sorted(set(names) - labels.keys())))
    return labels


def coordinates(box, axes):
    x, y, bottom, width, length, height, rotation = map(float, box)
    x, y, yaw = output_pose(x, y, -rotation - math.pi / 2, axes)
    return [x, y, bottom + height / 2, 0, 0, yaw, length, width, height] + [0] * 7


def overlaps(a, b):
    if len(b) < 9 or min(*a[6:9], *b[6:9]) <= 0:
        return False
    if any(abs(angle) > .05 for angle in b[3:5]):
        return False
    height = min(a[2] + a[8] / 2, b[2] + b[8] / 2) - max(a[2] - a[8] / 2, b[2] - b[8] / 2)
    if height <= .5 * min(a[8], b[8]):
        return False
    rects = [((p[0], p[1]), (p[6], p[7]), math.degrees(p[5])) for p in (a, b)]
    _, polygon = cv2.rotatedRectangleIntersection(*rects)
    if polygon is None:
        return False
    shared = cv2.contourArea(polygon) * height
    return shared / (math.prod(a[6:9]) + math.prod(b[6:9]) - shared) >= .5


def pending(shapes, existing):
    occupied = defaultdict(list)
    for shape in existing["shapes"]:
        if shape["type"] == "cuboid" and not shape.get("outside"):
            occupied[shape["frame"]].append(shape["points"])
    result = []
    for shape in shapes:
        frame, points = shape["frame"], shape["points"]
        if not any(overlaps(points, other) for other in occupied[frame]):
            result.append(shape)
            occupied[frame].append(points)
    return result


def preview(cvat, output, emit, first, last, names, axes, threshold, *, nuscenes=False):
    if axes not in {"kitti", "vf", "nuscenes"} or not .1 <= threshold <= 1:
        raise ValueError("Chọn hệ tọa độ và nhập ngưỡng score từ 0,10 đến 1,00.")
    nuscenes = nuscenes or axes == "nuscenes" or bool(set(names) - set(CLASSES))
    if not names or not set(names) <= (NUSCENES_NAMES | {"Cyclist"} if nuscenes else set(CLASSES)):
        raise ValueError("Chọn ít nhất một nhãn Cuboid được checkpoint hỗ trợ.")
    job = cvat.job(dimension="3d")
    frames = selected_frames(cvat, first, last, job=job)
    labels = cuboid_labels(cvat, names)
    endpoint = annotations_endpoint(cvat)
    existing = cvat.api(endpoint)
    if nuscenes:
        from nuscenes_pillars import CLASSES as model_classes, detect as detect_nuscenes, load_model as load_nuscenes
        selected = NUSCENES_NAMES.intersection(names)
        cyclist = "Cyclist" in names
        if cyclist:
            model_classes += ("Cyclist",)
        def infer(points):
            boxes, elapsed = detect_nuscenes(model, points, threshold, selected)
            if cyclist:
                extra, duration = detect(cyclist_model, points, threshold)
                boxes.extend((box, len(model_classes) - 1, score)
                             for box, cls, score in extra if CLASSES[cls] == "Cyclist")
                elapsed += duration
            return sorted(boxes, key=lambda item: item[2], reverse=True), elapsed
    else:
        model_classes = CLASSES
        def infer(points):
            return detect(model, points, threshold)
    model_name = "nuScenes" if nuscenes else "KITTI"
    emit("log", f"Đang nạp PointPillars {model_name} trên CPU…")
    if nuscenes:
        model = load_nuscenes() if selected else None
        cyclist_model = load_model() if cyclist else None
    else:
        model = load_model()
    output.mkdir(parents=True)
    links, shapes = [], []
    for frame, info in frames.items():
        emit("log", f"Đang tải và chạy point cloud frame {frame}…")
        raw, _ = cvat.api(f"/api/jobs/{cvat.job_id}/data", image=True, byte_limit=32 * 1024 * 1024,
                          params={"type": "frame", "number": frame, "quality": "original"})
        points, note = read_cloud(raw, axes, 255 if axes == "vf" else 1)
        detections, elapsed = infer(points)
        proposed = {}
        for box, cls, score in detections:
            name = model_classes[cls]
            if name not in labels:
                continue
            coords = coordinates(box, axes)
            if not all(map(math.isfinite, coords)) or min(coords[6:9]) <= 0:
                continue
            label = labels[name]
            attrs = [{"spec_id": a["id"], "value": a["default_value"]} for a in label.get("attributes", [])]
            shape = dict(type="cuboid", label_id=label["id"], frame=frame, points=coords, attributes=attrs,
                         source="auto", occluded=False, outside=False)
            proposed.setdefault(shape_key(shape), (shape, (box, cls, score)))
        fresh = pending((shape for shape, _ in proposed.values()), existing)
        frame_dir = output / f"frame-{frame}"
        frame_dir.mkdir()
        name = f"Frame {frame} · {info['name']}"
        create_report(frame_dir, name, points, [proposed[shape_key(s)][1] for s in fresh],
                      None, None, threshold, elapsed, axes=axes, classes=model_classes, surround=nuscenes)
        links.append(f'<li><a href="frame-{frame}/index.html">{escape(name)}</a> '
                     f'· {len(fresh)} cuboid mới. {escape(note)}</li>')
        shapes.extend(fresh)
    (output / "index.html").write_text(
        '<!doctype html><html lang="vi"><meta charset="utf-8"><title>Review cuboid 3D</title>'
        '<style>body{max-width:850px;margin:32px auto;padding:0 20px;font:17px/1.65 system-ui;color:#173532}'
        'a{color:#146446}li{padding:5px 0}</style>'
        f'<h1>PointPillars {model_name} · Job {cvat.job_id}</h1><p>{len(shapes)} cuboid mới · hệ trục {axes.upper()} · '
        f'ngưỡng {threshold:.2f}</p><p>Mở từng frame để kiểm tra lớp, vị trí, kích thước và hướng. '
        'Nút Lưu lên CVAT gửi cả nhóm cuboid trong bản review.</p><ul>' + "".join(links) + '</ul>',
        encoding="utf-8")
    return CuboidReview(output, destination(cvat), frames, labels, shapes)


def save(cvat, review, emit):
    if destination(cvat) != review.destination:
        raise AgentError("Bản review thuộc job khác.")
    job = cvat.job(dimension="3d")
    check_assignee(cvat, job)
    frames = cvat.frames(job)
    if any(frames.get(n) != info for n, info in review.frames.items()) or cuboid_labels(cvat, review.labels) != review.labels:
        raise AgentError("Frame hoặc nhãn CVAT đã thay đổi. Chạy xem trước lại.")
    endpoint = annotations_endpoint(cvat)
    existing = cvat.api(endpoint)
    if any(any(shape["type"] == "cuboid" for shape in track["shapes"]) for track in existing["tracks"]):
        raise AgentError("Job có cuboid dạng Track. Kiểm tra hộp nội suy trong CVAT trước khi thêm Shape.")
    fresh = pending(review.shapes, existing)
    publish(cvat, endpoint, existing, fresh, [], progress=lambda message: emit("log", message))
    return len(fresh)
