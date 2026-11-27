"""Convert detected regions and human keypoints to CVAT geometry."""

import re
from xml.etree import ElementTree

import cv2
import numpy as np


def encode_mask(region, left, top):
    flat = region.astype(bool, copy=False).ravel()
    ends = np.r_[0, np.flatnonzero(flat[1:] != flat[:-1]) + 1, flat.size]
    runs = np.diff(ends).tolist()
    if flat[0]:
        runs.insert(0, 0)
    height, width = region.shape
    return runs + [left, top, left + width - 1, top + height - 1]


def decode_mask(points, width, height):
    if len(points) < 5 or any(type(v) not in (int, float) or not 0 <= v <= width * height or int(v) != v for v in points):
        raise ValueError("Mask CVAT có tọa độ hoặc RLE không hợp lệ.")
    *runs, left, top, right, bottom = map(int, points)
    if (not (0 <= left <= right < width and 0 <= top <= bottom < height)
            or sum(runs) != (right - left + 1) * (bottom - top + 1) or not any(runs[1::2])):
        raise ValueError("Mask CVAT không khớp khung pixel.")
    return np.repeat(np.arange(len(runs)) % 2, runs).reshape(bottom - top + 1, right - left + 1), left, top


def thin(region):
    image = np.pad(region.astype(bool), 1)
    center = image[1:-1, 1:-1]
    neighbors = (image[:-2, 1:-1], image[:-2, 2:], image[1:-1, 2:], image[2:, 2:],
                 image[2:, 1:-1], image[2:, :-2], image[1:-1, :-2], image[:-2, :-2])
    while True:
        changed = False
        for first in (True, False):
            count = sum(neighbors, start=np.zeros(center.shape, dtype=np.uint8))
            transitions = sum((~a & b for a, b in zip(neighbors, (*neighbors[1:], neighbors[0]))),
                              start=np.zeros(center.shape, dtype=np.uint8))
            n, _, e, _, s, _, w, _ = neighbors
            blocked = (n & e & s) | (e & s & w) if first else (n & e & w) | (n & s & w)
            remove = center & (count >= 2) & (count <= 6) & (transitions == 1) & ~blocked
            if remove.any():
                center[remove] = False
                changed = True
        if not changed:
            return center


def centerlines(region, left, top):
    region = region.astype(bool, copy=False)
    ys, xs = np.nonzero(thin(region))
    pixels = set(zip(xs.tolist(), ys.tolist()))
    graph = {}
    for x, y in sorted(pixels):
        graph[x, y] = [(x + dx, y + dy) for dx, dy in ((-1, 0), (0, -1), (0, 1), (1, 0),
                       (-1, -1), (-1, 1), (1, -1), (1, 1))
                       if (x + dx, y + dy) in pixels and (not dx or not dy or
                          ((x + dx, y) not in pixels and (x, y + dy) not in pixels))]
    visited = set()
    for start in sorted(graph, key=lambda pixel: len(graph[pixel]) == 2):
        for end in graph[start]:
            if (start, end) in visited:
                continue
            path = [start]
            prev = start
            while (prev, end) not in visited:
                visited.update(((prev, end), (end, prev)))
                if end == start:
                    break
                path.append(end)
                if len(graph[end]) != 2:
                    break
                nxt = next(p for p in graph[end] if p != prev)
                prev, end = end, nxt
            if len(path) < 4:
                continue
            raw = np.asarray(path, dtype=np.int32)
            simpler = cv2.approxPolyDP(raw, 1.5, False).reshape(-1, 2)
            x, y, width, height = cv2.boundingRect(raw)
            raster = np.zeros((height, width), dtype=np.uint8)
            cv2.polylines(raster, [simpler - (x, y)], False, 1)
            points = raw if np.any(raster & ~region[y:y+height, x:x+width]) else simpler
            yield (points + (left, top)).ravel().tolist()


COCO_JOINTS = ("nose", "left_eye", "right_eye", "left_ear", "right_ear", "left_shoulder", "right_shoulder",
               "left_elbow", "right_elbow", "left_wrist", "right_wrist", "left_hip", "right_hip",
               "left_knee", "right_knee", "left_ankle", "right_ankle")
HUMANPOSE17 = "humanpose17"


def numbered_pose(label):
    children = label.get("sublabels") or []
    numbers = [re.fullmatch(r"(?:(?:point|kp|keypoint|landmark)[_ -]?)?(\d{1,2})",
                            child["name"].strip().lower()) for child in children]
    if not any(numbers):
        return False
    if not all(numbers) or {int(match[1]) for match in numbers} != set(range(1, 18)) or len(children) != 17:
        raise ValueError(f"Skeleton {label['name']} cần đủ điểm HumanPose 1–17, mỗi số xuất hiện một lần.")
    return True


def joint_indices(label):
    children = label.get("sublabels") or []
    numeric = numbered_pose(label)
    indices = {}
    for child in children:
        name = re.sub(r"[\s-]+", "_", child["name"].strip().lower())
        if child.get("type", "points") != "points":
            raise ValueError(f"Điểm {child['name']} của Skeleton {label['name']} cần kiểu points.")
        if type(child.get("id")) is not int or child["id"] in indices:
            raise ValueError(f"Skeleton {label['name']} có ID điểm thiếu hoặc trùng.")
        if numeric:
            number = int(re.search(r"\d+$", name)[0])
            # Numeric HumanPose uses image-right for even IDs and image-left for odd IDs.
            index = 0 if number == 1 else number if number % 2 == 0 else number - 2
        elif name in COCO_JOINTS:
            index = COCO_JOINTS.index(name)
        else:
            raise ValueError(f"Skeleton {label['name']} có điểm {child['name']} ngoài bộ COCO Pose.")
        indices[child["id"]] = index
    if not indices or len(set(indices.values())) != len(children):
        raise ValueError(f"Skeleton {label['name']} cần các điểm COCO Pose có tên riêng trên CVAT.")
    return indices


def humanpose17_indices(label):
    indices = joint_indices(label)
    if set(indices.values()) != set(range(17)):
        raise ValueError(f"Skeleton {label['name']} cần đủ 17 điểm HumanPose.")
    return indices


def image_side_keypoints(keypoints):
    """Put image-left joints in left COCO slots for the cabin guideline."""
    points = np.asarray(keypoints, dtype=float).copy()
    if points.shape != (17, 3) or not np.isfinite(points).all():
        raise ValueError("YOLO Pose cần trả đúng 17 điểm hữu hạn với độ tin cậy.")
    pairs = ((5, 6), (11, 12), (1, 2), (3, 4), (7, 8), (9, 10), (13, 14), (15, 16))
    reliable = [(left, right) for left, right in pairs if min(points[[left, right], 2]) >= 0.5]
    if reliable and points[reliable[0][0], 0] > points[reliable[0][1], 0]:
        for left, right in pairs:
            points[[left, right]] = points[[right, left]]
    for left, right in reliable:
        if points[left, 0] > points[right, 0]:
            points[[left, right]] = points[[right, left]]
    return points.tolist()


def skeleton_edges(label):
    try:
        root = ElementTree.fromstring(f"<root>{label.get('svg') or ''}</root>")
    except ElementTree.ParseError:
        return []
    nodes = {node.get("data-node-id"): node.get("data-label-id") for node in root.iter()
             if node.get("data-node-id") and node.get("data-label-id")}
    edges = []
    for node in root.iter():
        start = nodes.get(node.get("data-node-from"), "")
        end = nodes.get(node.get("data-node-to"), "")
        if start.isdecimal() and end.isdecimal():
            edges.append((int(start), int(end)))
    return edges


class HumanPose:
    def __init__(self, weights):
        if not weights.is_file():
            raise ValueError(f"Thiếu model pose tại {weights}.")
        from ultralytics import YOLO
        self.model = YOLO(str(weights), task="pose")
        self.fallback_weights = weights.with_name("yolo11n-pose.pt") if weights.name != "yolo11n-pose.pt" else None
        self.fallback = None

    def predict(self, image):
        result = self.model.predict(image, imgsz=960, conf=0.35, device="cpu", verbose=False)[0]
        if result.keypoints is None:
            return
        points = result.keypoints.data.cpu().numpy().copy()
        if not len(points) and self.fallback_weights and self.fallback_weights.is_file():
            if self.fallback is None:
                self.fallback = HumanPose(self.fallback_weights)
            yield from self.fallback.predict(image)
            return
        rgb = np.asarray(image.convert("RGB"))
        lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
        if not len(points) or np.median(lab[:, :, 0]) >= 80:
            yield from points.tolist()
            return
        # Compare the same dark frame under mild local contrast enhancement.
        lab[:, :, 0] = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8, 8)).apply(lab[:, :, 0])
        enhanced = cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)
        comparison = self.model.predict(enhanced, imgsz=960, conf=0.35, device="cpu", verbose=False)[0]
        if comparison.keypoints is None or not len(comparison.keypoints.data):
            yield from points.tolist()
            return
        boxes = comparison.boxes.xyxy.cpu().numpy()
        alternatives = comparison.keypoints.data.cpu().numpy()
        used = set()
        for index, box in enumerate(result.boxes.xyxy.cpu().numpy()):
            overlap = np.maximum(0, np.minimum(box[2:], boxes[:, 2:]) - np.maximum(box[:2], boxes[:, :2]))
            intersection = overlap.prod(axis=1)
            area = np.maximum(0, box[2:] - box[:2]).prod()
            other_area = np.maximum(0, boxes[:, 2:] - boxes[:, :2]).prod(axis=1)
            iou = intersection / np.maximum(area + other_area - intersection, 1)
            for taken in used:
                iou[taken] = 0
            match = int(iou.argmax())
            if iou[match] < 0.5:
                continue
            used.add(match)
            tolerance = max(12, 0.04 * np.linalg.norm(box[2:] - box[:2]))
            for joint, alternate in zip(points[index], alternatives[match]):
                if min(joint[2], alternate[2]) < 0.3:
                    continue
                if np.linalg.norm(joint[:2] - alternate[:2]) > tolerance:
                    joint[2] = min(joint[2], alternate[2]) * 0.45
                    continue
                weights = np.square([joint[2], alternate[2]])
                joint[:2] = np.average([joint[:2], alternate[:2]], axis=0, weights=weights)
                joint[2] = min(joint[2], alternate[2])
        yield from points.tolist()
