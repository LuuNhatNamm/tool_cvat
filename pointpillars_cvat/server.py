"""PointPillars CPU inference. Input is the current local user's PCD frame."""
import base64
import io
import json
import math
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import cv2
import numpy as np
import torch

sys.path.insert(0, "/opt/pointpillars/model")
from pointpillars import PointPillars

LIMIT = 16 * 1024 * 1024
LABELS = ("Pedestrian", "Cyclist", "Car")
lock = threading.Lock()
torch.set_num_threads(3)
model = PointPillars().eval()
model.load_state_dict(torch.load("model/epoch_160.pth", map_location="cpu", weights_only=True))


def read_cloud(raw, axes):
    stream = io.BytesIO(raw)
    header = {}
    while stream.tell() < 8192:
        line = stream.readline(1024).decode("ascii").strip().split()
        if not line:
            if stream.tell() == len(raw):
                break
            continue
        header[line[0].upper()] = line[1:]
        if line[0].upper() == "DATA":
            break
    names = header.get("FIELDS", [])
    if not {"x", "y", "z"}.issubset(names) or "DATA" not in header:
        raise ValueError("Cần frame point cloud PCD có trường x, y, z.")
    size = header["SIZE"]
    count = list(map(int, header.get("COUNT", ["1"] * len(names))))
    if len(names) > 32 or any(c != 1 for c in count):
        raise ValueError("Các trường PCD phải là số đơn.")
    types = {"F": "f", "U": "u", "I": "i"}
    if len(names) != len(size) or len(names) != len(header["TYPE"]):
        raise ValueError("Header PCD thiếu kích thước hoặc kiểu của trường.")
    dtype = np.dtype([(n, "<" + types[t] + s) for n, t, s in zip(names, header["TYPE"], size)])
    n = int(header["POINTS"][0])
    if not 0 < n <= 500000:
        raise ValueError("Frame phải chứa từ 1 đến 500.000 điểm.")
    if header["DATA"] == ["binary"]:
        data = np.frombuffer(stream.read(), dtype=dtype)
    elif header["DATA"] == ["ascii"]:
        data = np.atleast_1d(np.loadtxt(stream, dtype=dtype))
    else:
        raise ValueError("Hỗ trợ PCD binary và ascii.")
    if len(data) != n:
        raise ValueError("Số điểm PCD không khớp dữ liệu.")
    note = ""
    if "intensity" in names:
        intensity = data["intensity"] / (255.0 if axes == "vf" else 1.0)
    elif "rgb" in names or "rgba" in names:
        rgb = data["rgb" if "rgb" in names else "rgba"]
        packed = rgb.view("<u4") if rgb.dtype.kind == "f" and rgb.itemsize == 4 else rgb.astype("uint32")
        gray = (packed >> 8) & 255
        if axes == "vf":
            intensity = np.expm1(np.clip((gray.astype(float) - 40) / 215, 0, 1) * np.log(51)) / 255
        else:
            intensity = gray / 255
        note = "PCD chỉ có màu. Model dùng cường độ ước lượng từ kênh màu."
    else:
        raise ValueError("PCD cần có intensity hoặc màu rgb.")
    p = np.column_stack((data["x"], data["y"], data["z"], intensity)).astype(np.float32)
    p = p[np.isfinite(p).all(axis=1)]
    if axes == "vf":
        p[:, :2] = np.column_stack((-p[:, 1], p[:, 0]))
    return p, note


def infer(raw, axes, threshold, range_m=50, scope=True):
    pts, note = read_cloud(raw, axes)
    canvas = np.full((360, 520), 30, np.uint8)
    near = pts[(pts[:, 0] >= 0) & (pts[:, 0] <= 51) & (abs(pts[:, 1]) <= 39)]
    u = np.rint(260 - near[:, 1] * 6.5).astype(int)
    v = np.rint(345 - near[:, 0] * 6.5).astype(int)
    canvas[v, u] = 155
    ok, preview = cv2.imencode(".png", canvas)
    if not ok:
        raise ValueError("Không thể tạo ảnh từ trên xuống.")
    inside = ((pts[:, :3] >= [0, -39.68, -3]) & (pts[:, :3] < [69.12, 39.68, 1])).all(axis=1)
    boxes = []
    if inside.any():
        with torch.inference_mode():
            model.score_thr = threshold
            result = model([torch.from_numpy(pts[inside])])[0]
        if isinstance(result, dict):
            for box, cls, score in zip(result["lidar_bboxes"], result["labels"], result["scores"]):
                x, y, z, w, length, h, rotation = map(float, box)
                if scope and math.hypot(x, y) > range_m:
                    continue
                yaw = -rotation - math.pi / 2
                bev = [x, y, length, w, yaw]
                if axes == "vf":
                    x, y, yaw = y, -x, yaw - math.pi / 2
                boxes.append(dict(label=LABELS[cls], score=float(score), bev=bev,
                                  points=[x, y, z + h/2, 0, 0, yaw % (2*math.pi), length, w, h] + [0]*7))
    return {"boxes": sorted(boxes, key=lambda b: -b["score"]), "note": note,
            "range_m": range_m, "top": base64.b64encode(preview).decode("ascii")}


class Handler(BaseHTTPRequestHandler):
    def reply(self, status, obj):
        payload = json.dumps(obj, ensure_ascii=False, allow_nan=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(payload)))
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if self.path == "/pointpillars-local/health":
            self.reply(200, {"model": "PointPillars KITTI 3-class", "device": "cpu"})
        else:
            self.reply(404, {})

    def do_POST(self):
        route = urlsplit(self.path)
        if route.path != "/pointpillars-local/infer":
            return self.reply(404, {})
        if self.headers.get("Origin") != "http://localhost:8080" or self.headers.get("Content-Type") != "application/octet-stream":
            return self.reply(403, {"error": "Mở model từ CVAT local."})
        if not lock.acquire(blocking=False):
            return self.reply(429, {"error": "PointPillars đang xử lý một frame khác."})
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n <= LIMIT:
                return self.reply(413, {"error": "Kích thước frame phải nằm trong giới hạn 16 MiB."})
            self.connection.settimeout(30)
            raw = self.rfile.read(n)
            q = parse_qs(route.query)
            axes = q.get("axes", ["kitti"])[0]
            score = float(q.get("score", [".5"])[0])
            if axes not in ("vf", "kitti") or not .1 <= score <= 1:
                raise ValueError("Kiểm tra hệ trục và ngưỡng 0,10–1,00.")
            range_m = float(q.get("range_m", ["50"])[0])
            if not math.isfinite(range_m) or not 1 <= range_m <= 80:
                raise ValueError("Phạm vi phải từ 1 đến 80 mét.")
            self.connection.settimeout(30)
            scope = q.get("scope", ["1"])[0]
            if scope not in ("0", "1"):
                raise ValueError("scope must be 0 or 1.")
            self.reply(200, infer(raw, axes, score, range_m, scope == "1"))
        except (ValueError, KeyError, TypeError, IndexError, OSError) as exc:
            self.reply(400, {"error": str(exc)})
        except RuntimeError as exc:
            print(f"Inference failed: {exc}", file=sys.stderr)
            self.reply(500, {"error": "Model chưa xử lý được frame này."})
        finally:
            lock.release()


ThreadingHTTPServer(("0.0.0.0", 8194), Handler).serve_forever()
