"""Local PointPillars preview for KITTI-style XYZI scans. No CVAT connection."""
import argparse
from collections import Counter
from datetime import datetime
import hashlib
import html
import math
from pathlib import Path
import sys
from time import perf_counter
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "models" / "pointpillars-kitti"
SAMPLES = {"000134": "val", "000002": "test"}
CLASSES = ("Pedestrian", "Cyclist", "Car")
COLORS = ((48, 167, 255), (192, 88, 236), (106, 222, 60))  # BGR
RADIUS = 50
EDGES = [(0, 1), (1, 2), (2, 3), (3, 0), (4, 5), (5, 6), (6, 7), (7, 4),
         (0, 4), (1, 5), (2, 6), (3, 7)]


def read_points(path, axes, intensity_scale):
    import numpy as np
    size = path.stat().st_size
    if not size or size % 16:
        raise ValueError("File .bin cần chứa các bộ 4 số float32 (x, y, z, intensity).")
    points = np.fromfile(path, dtype="<f4").reshape(-1, 4)
    if not np.isfinite(points).all():
        raise ValueError("File có giá trị NaN hoặc vô cực.")
    if axes == "vf":
        points[:, :2] = np.column_stack((-points[:, 1], points[:, 0]))
    points[:, 3] /= intensity_scale
    return points


def corners(box):
    import numpy as np
    x, y, z, width, length, height, rotation = box
    heading = -rotation - math.pi / 2  # KITTI rotation_y to heading around LiDAR +Z
    direction = np.array([math.cos(heading), math.sin(heading)]) * length / 2
    side = np.array([-math.sin(heading), math.cos(heading)]) * width / 2
    base = np.array([np.array([x, y]) + a * direction + b * side
                     for a, b in [(1, 1), (1, -1), (-1, -1), (-1, 1)]])
    return np.vstack([np.column_stack((base, np.full(4, level))) for level in (z, z + height)])


def camera_matrix(path):
    import numpy as np
    rows = {}
    for line in path.read_text().splitlines():
        key, _, values = line.partition(":")
        if key in ("P2", "R0_rect", "Tr_velo_to_cam"):
            rows[key] = np.array(values.split(), dtype=float)
    rect = np.eye(4)
    rect[:3, :3] = rows["R0_rect"].reshape(3, 3)
    velo = np.eye(4)
    velo[:3] = rows["Tr_velo_to_cam"].reshape(3, 4)
    return rows["P2"].reshape(3, 4) @ rect @ velo


def draw_camera(image, matrix, vertices, color, label):
    import cv2
    import numpy as np
    projected = np.column_stack((vertices, np.ones(8))) @ matrix.T
    visible = []
    for i, j in EDGES:
        a, b = projected[[i, j]].copy()
        if max(a[2], b[2]) <= .1:
            continue
        if min(a[2], b[2]) < .1:
            cut = a + (.1 - a[2]) / (b[2] - a[2]) * (b - a)
            if a[2] < .1:
                a = cut
            else:
                b = cut
        ends = [tuple(np.rint(p[:2] / p[2]).astype(int)) for p in (a, b)]
        ok, start, end = cv2.clipLine((0, 0, image.shape[1], image.shape[0]), *ends)
        if ok:
            cv2.line(image, start, end, color, 2, cv2.LINE_AA)
            visible.extend((start, end))
    if visible:
        x, y = min(visible, key=lambda pt: pt[1])
        cv2.putText(image, label, (x, max(y - 3, 15)), cv2.FONT_HERSHEY_SIMPLEX, .52,
                    color, 2, cv2.LINE_AA)


def top_pixels(xy, origin=635, scale=12):
    import numpy as np
    return np.rint(np.column_stack((500 - xy[:, 1] * scale, origin - xy[:, 0] * scale))).astype("int32")


def create_report(folder, name, points, detections, camera, matrix, threshold, elapsed, *, axes="vf",
                  classes=CLASSES, surround=False):
    import cv2
    import numpy as np
    board = np.full((660, 1000, 3), (35, 30, 24), dtype=np.uint8)
    origin, scale = (330, 6) if surround else (635, 12)
    for d in range(-50 if surround else 10, 51, 10):
        y = origin - scale * d
        cv2.line(board, (10, y), (990, y), (68, 64, 58), 1)
        cv2.putText(board, f"{d} m", (12, y - 4), cv2.FONT_HERSHEY_SIMPLEX, .48, (185, 180, 173), 1)
    pixels = top_pixels(points[:, :2], origin, scale)
    valid = ((pixels[:, 0] >= 0) & (pixels[:, 0] < 1000) &
             (pixels[:, 1] >= 0) & (pixels[:, 1] < 660))
    board[pixels[valid, 1], pixels[valid, 0]] = (156, 148, 137)
    cv2.circle(board, (500, origin), 5, (255, 255, 255), -1)
    rows = []
    for number, (box, cls, score) in enumerate(detections, 1):
        verts = corners(box)
        xy = top_pixels(verts[:4, :2], origin, scale)
        color = COLORS[cls % len(COLORS)]
        cv2.polylines(board, [xy], True, color, 2, cv2.LINE_AA)
        center = tuple(np.mean(xy, axis=0).astype(int))
        head = tuple(np.mean(xy[:2], axis=0).astype(int))
        cv2.arrowedLine(board, center, head, color, 2, tipLength=.36)
        cv2.putText(board, str(number), tuple(xy[0]), cv2.FONT_HERSHEY_SIMPLEX, .52, color, 1, cv2.LINE_AA)
        if camera is not None:
            draw_camera(camera, matrix, verts, color, str(number))
        x, y, z, w, length, h, rotation = box
        # VF left/back/up; local +X points towards the object's nose.
        x, y, yaw = output_pose(x, y, -rotation - math.pi / 2, axes)
        cells = [str(number), classes[cls], f"{score:.3f}"] + [
            f"{v:.2f}" for v in (x, y, z + h/2, length, w, h, math.degrees(yaw), z, math.hypot(x, y))]
        rows.append("<tr>" + "".join(f"<td>{v}</td>" for v in cells) + "</tr>")
    images = []
    for file, picture, caption in [("camera.jpg", camera, "Camera trước · số trên hộp khớp bảng bên dưới"),
                                   ("top.png", board, "Nhìn từ trên · phía trước ở trên, bên trái xe ở bên trái hình")]:
        if picture is not None:
            ok, data = cv2.imencode(Path(file).suffix, picture)
            if not ok:
                raise OSError("Không tạo được ảnh xem trước.")
            (folder / file).write_bytes(data.tobytes())
            images.append(f'<figure><figcaption>{caption}</figcaption><img src="{file}" alt="{caption}"></figure>')
    counts = Counter(classes[cls] for _, cls, _ in detections)
    summary = " · ".join(f"{k} {count}" for k, count in counts.items())
    x_name, y_name = {"vf": ("x trái (m)", "y sau (m)"), "kitti": ("x tiến (m)", "y trái (m)"),
                      "nuscenes": ("x phải (m)", "y tiến (m)")}[axes]
    headers = ["#", "Nhãn", "Score", x_name, y_name, "z tâm (m)", "Dài (m)",
               "Rộng (m)", "Cao (m)", f"Yaw {axes.upper()} (°)", "z đáy (m)", "Khoảng cách ngang (m)"]
    if not rows:
        rows.append('<tr><td colspan="12">Không có hộp đạt ngưỡng trong vùng 50 m.</td></tr>')
    page = f"""<!doctype html><html lang="vi"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>PointPillars · {html.escape(name)}</title><style>
body{{background:#f4f6f6;color:#182b33;font:16px/1.5 'Segoe UI',sans-serif;max-width:1100px;margin:auto;padding:22px}}
h1{{font-size:26px}}figure{{margin:16px 0}}img{{display:block;width:100%;height:auto}}
table{{border-collapse:collapse;background:white;width:100%;font-variant-numeric:tabular-nums}}
th,td{{padding:8px;text-align:right;border-bottom:1px solid #ccd7da}}figcaption{{margin-bottom:5px}}section{{overflow:auto}}
</style><h1>PointPillars · {html.escape(name)}</h1>
<p><b>{len(detections)} hộp dự đoán</b> · {summary} · Ngưỡng {threshold:.2f} · CPU {elapsed:.2f} s/frame</p>
<p>{'Vùng quét quanh cảm biến của checkpoint nuScenes' if surround else 'Vùng quét phía trước của checkpoint KITTI'}, tâm trong 50 m. Tọa độ trong bảng dùng hệ {axes.upper()}.</p>
{''.join(images)}<section><table><thead><tr>{''.join(f'<th>{v}</th>' for v in headers)}</tr></thead>
<tbody>{''.join(rows)}</tbody></table></section></html>"""
    (folder / "index.html").write_text(page, encoding="utf-8")
    return counts


def output_pose(x, y, yaw, axes):
    if axes == "vf":
        x, y, yaw = y, -x, yaw - math.pi / 2
    elif axes == "nuscenes":
        x, y, yaw = -y, x, yaw + math.pi / 2
    return x, y, yaw % math.tau


def load_model():
    import torch

    sys.path.insert(0, str(MODEL_DIR))
    try:
        from pointpillars import PointPillars
    finally:
        sys.path.remove(str(MODEL_DIR))
    weights = MODEL_DIR / "epoch_160.pth"
    with weights.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != "482dfcf63b932cc5ccf012b4bbdad52aa51aa33becf87d0a39d61c39b377b5b1":
        raise ValueError("Checkpoint PointPillars không khớp SHA-256 của bản đã cài.")
    torch.set_num_threads(min(torch.get_num_threads(), 4))
    model = PointPillars().eval()
    model.load_state_dict(torch.load(weights, map_location="cpu", weights_only=True))
    return model


def detect(model, points, threshold):
    import torch

    model.score_thr = threshold
    t0 = perf_counter()
    in_range = ((points[:, :3] >= [0, -39.68, -3]) & (points[:, :3] < [69.12, 39.68, 1])).all(axis=1)
    result = {}
    if in_range.any():
        with torch.inference_mode():
            result = model([torch.from_numpy(points[in_range])])[0]
    elapsed = perf_counter() - t0
    detections = []
    if isinstance(result, dict) and result:
        detections = [(box, int(cls), float(score)) for box, cls, score in zip(
            result["lidar_bboxes"], result["labels"], result["scores"])
            if math.hypot(*box[:2]) <= RADIUS]
        detections.sort(key=lambda item: item[2], reverse=True)
    return detections, elapsed


def run(args):
    import cv2
    import numpy as np

    if not 0.1 <= args.score <= 1 or not math.isfinite(args.intensity_scale) or args.intensity_scale <= 0:
        raise ValueError("Ngưỡng cần nằm trong 0.10–1.00 và hệ số intensity phải dương.")
    camera = matrix = None
    if args.cloud:
        path = Path(args.cloud)
        points = read_points(path, args.axes, args.intensity_scale)
    else:
        path = MODEL_DIR / "samples" / SAMPLES[args.sample] / (args.sample + ".bin")
        points = read_points(path, "kitti", 1)
        camera = cv2.imdecode(np.fromfile(path.with_suffix(".png"), dtype=np.uint8), cv2.IMREAD_COLOR)
        if camera is None:
            raise ValueError("Ảnh KITTI mẫu không đọc được.")
        matrix = camera_matrix(path.with_suffix(".txt"))
    detections, elapsed = detect(load_model(), points, args.score)
    folder = ROOT / "runs" / "pointpillars" / (datetime.now().strftime("%Y%m%d-%H%M%S") + "-" + uuid4().hex[:8])
    folder.mkdir(parents=True)
    create_report(folder, path.name, points, detections, camera, matrix, args.score, elapsed)
    print(folder / "index.html")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument("--sample", choices=SAMPLES, default="000134")
    source.add_argument("--cloud", help="Local float32 XYZI .bin to preview")
    parser.add_argument("--axes", choices=["kitti", "vf"], default="kitti")
    parser.add_argument("--intensity-scale", type=float, default=1, help="Divide raw intensity by this value")
    parser.add_argument("--score", type=float, default=.50)
    try:
        run(parser.parse_args())
    except (OSError, ValueError, RuntimeError, ImportError) as exc:
        sys.exit(str(exc))
