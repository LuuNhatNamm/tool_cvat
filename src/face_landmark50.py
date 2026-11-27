"""Convert MediaPipe face contours into the project's 50 indexed points."""

from importlib.util import find_spec
from pathlib import Path
import re
import sys
from zipfile import ZipFile

import cv2
import numpy as np


MODELS = Path(__file__).resolve().parent.parent / "models"
FACE_MODEL = MODELS / "face_landmarker.task"
FACE_RUNTIME = MODELS / "face50-runtime"
FACE_LOCATOR = MODELS / "face_detection_yunet_2023mar.onnx"
FACE_ROI_RUNTIME = MODELS / "face50-litert-runtime"
FACE50_MODE = "face50"
FACE_GROUPS = {
    "longmaytrai": range(0, 5), "longmayphai": range(5, 10), "songmui": range(10, 14),
    "mattrai": range(14, 22), "matphai": range(22, 30), "moingoai": range(30, 42),
    "moitrong": range(42, 50),
}

# Contour indices follow Google's MediaPipe Face Mesh topology.
BROWS = ((70, 63, 105, 66, 107), (336, 296, 334, 293, 300))
NOSE = (168, 6, 197, 195, 5)
EYES = (
    ((33, 246, 161, 160, 159, 158, 157, 173, 133), (33, 7, 163, 144, 145, 153, 154, 155, 133)),
    ((362, 398, 384, 385, 386, 387, 388, 466, 263), (362, 382, 381, 380, 374, 373, 390, 249, 263)),
)
OUTER_LIPS = (
    (61, 185, 40, 39, 37, 0, 267, 269, 270, 409, 291),
    (61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291),
)
INNER_LIPS = (
    (78, 191, 80, 81, 82, 13, 312, 311, 310, 415, 308),
    (78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308),
)


def face_point_indices(label):
    expected = FACE_GROUPS[label["name"]]
    indices = {}
    for point in label.get("sublabels") or ():
        match = re.fullmatch(r"(?:(?:point|landmark|kp|p)[_ -]*)?([0-9]{1,2})", point["name"].strip(), re.I)
        if not match or point.get("type", "points") != "points" or type(point.get("id")) is not int:
            raise ValueError(f"Face Landmark 50 cần Point ID dạng số cho nhãn {label['name']}.")
        indices[point["id"]] = int(match[1])
    if len(indices) != len(expected) or set(indices.values()) != set(expected):
        raise ValueError(f"Nhãn {label['name']} cần đủ Point ID {expected.start}–{expected.stop - 1} theo guideline.")
    return indices


def interpolate(path, positions, along_chord=False):
    if along_chord:
        chord = path[-1] - path[0]
        squared = chord @ chord
        if squared <= 1e-8:
            raise ValueError("Hai điểm đầu cuối của contour gần như trùng nhau.")
        progress = np.maximum.accumulate(np.clip((path - path[0]) @ chord / squared, 0, 1))
    else:
        length = np.r_[0, np.linalg.norm(np.diff(path, axis=0), axis=1).cumsum()]
        if length[-1] <= 1e-8:
            raise ValueError("Contour không có chiều dài.")
        progress = length / length[-1]
    return np.column_stack([np.interp(positions, progress, coord) for coord in path.T])


def clockwise_contour(mesh, indices, fractions, lower_fractions=None):
    upper, lower = (mesh[list(path)] for path in indices)
    if upper[0, 0] > upper[-1, 0]:
        upper, lower = upper[::-1], lower[::-1]
    lower_fractions = fractions if lower_fractions is None else lower_fractions
    return np.vstack((upper[0], interpolate(upper, fractions, True), upper[-1],
                      interpolate(lower, lower_fractions, True)[::-1]))


def face_points(mesh):
    brows = sorted((mesh[list(path)] for path in BROWS), key=lambda points: points[:, 0].mean())
    brows = [brow if brow[0, 0] <= brow[-1, 0] else brow[::-1] for brow in brows]
    quarter = (0.25, 0.50, 0.75)
    eyes = sorted((clockwise_contour(mesh, ring, quarter) for ring in EYES),
                  key=lambda points: points[:, 0].mean())
    return np.vstack((*(interpolate(brow, np.linspace(0, 1, 5)) for brow in brows),
                      interpolate(mesh[list(NOSE)], np.linspace(0, 1, 4)),
                      *eyes,
                      clockwise_contour(mesh, OUTER_LIPS, (0.18, 0.36, 0.50, 0.66, 0.84),
                                        (1/6, 2/6, 0.5, 4/6, 5/6)),
                      clockwise_contour(mesh, INNER_LIPS, quarter)))


def face_runtime_ready():
    return (FACE_RUNTIME / "mediapipe" / "__init__.py").is_file() or find_spec("mediapipe") is not None


def roi_runtime_ready():
    return (FACE_ROI_RUNTIME / "ai_edge_litert" / "__init__.py").is_file() or find_spec("ai_edge_litert") is not None


def mesh_anchors(mesh):
    eyes = sorted((mesh[[33, 133]].mean(axis=0), mesh[[362, 263]].mean(axis=0)), key=lambda p: p[0])
    mouth = sorted((mesh[61], mesh[291]), key=lambda p: p[0])
    return np.array([*eyes, mesh[1], *mouth])


def same_face(first, second):
    first_min, first_max = first.min(axis=0), first.max(axis=0)
    second_min, second_max = second.min(axis=0), second.max(axis=0)
    intersection = np.maximum(0, np.minimum(first_max, second_max) - np.maximum(first_min, second_min)).prod()
    area = (first_max - first_min).prod() + (second_max - second_min).prod() - intersection
    return intersection / max(area, 1) >= 0.35


class FaceLandmark50:
    def __init__(self, weights=FACE_MODEL, locator_weights=FACE_LOCATOR):
        if not weights.is_file() or not face_runtime_ready():
            raise ValueError(f"Thiếu model hoặc MediaPipe cho Face Landmark 50. Xem README. Model: {weights}")
        if FACE_RUNTIME.is_dir() and str(FACE_RUNTIME) not in sys.path:
            sys.path.append(str(FACE_RUNTIME))
        import mediapipe as mp

        self.mp = mp
        self.weights = weights
        self.roi_model = None
        self.locator = (cv2.FaceDetectorYN.create(str(locator_weights), "", (640, 640), score_threshold=0.7)
                        if locator_weights.is_file() else None)
        self.recovery = ""
        self.detector = mp.tasks.vision.FaceLandmarker.create_from_options(mp.tasks.vision.FaceLandmarkerOptions(
            base_options=mp.tasks.BaseOptions(model_asset_path=str(weights)),
            num_faces=2,
            min_face_detection_confidence=0.50,
            min_face_presence_confidence=0.50,
        ))

    def __enter__(self):
        return self

    def __exit__(self, *_):
        self.detector.close()
        self.roi_model = None

    def meshes(self, rgb):
        height, width = rgb.shape[:2]
        picture = self.mp.Image(image_format=self.mp.ImageFormat.SRGB, data=np.ascontiguousarray(rgb))
        meshes = [np.array([(p.x * width, p.y * height) for p in face])
                  for face in self.detector.detect(picture).face_landmarks]
        return [mesh for mesh in meshes if len(mesh) >= 468 and np.isfinite(mesh).all()]

    def aligned_mesh(self, rgb, anchors):
        anchors = anchors.copy()
        target = np.array([[85, 100], [171, 100], [128, 145], [100, 175], [156, 175]], dtype=np.float32)
        matrix, _ = cv2.estimateAffinePartial2D(anchors, target, method=cv2.LMEDS)
        if matrix is None or not np.isfinite(matrix).all():
            return None
        aligned = cv2.warpAffine(rgb, matrix, (256, 256))
        expected = np.column_stack((anchors, np.ones(5))) @ matrix.T
        for mesh in self.meshes(aligned):
            errors = np.linalg.norm(mesh_anchors(mesh) - expected, axis=1)
            eye_distance = np.linalg.norm(expected[1] - expected[0])
            if errors.mean() <= 0.55 * eye_distance and errors.max() <= 0.8 * eye_distance:
                return np.column_stack((mesh, np.ones(len(mesh)))) @ cv2.invertAffineTransform(matrix).T
        return None

    def direct_mesh(self, rgb, anchors):
        if self.roi_model is None:
            if FACE_ROI_RUNTIME.is_dir() and str(FACE_ROI_RUNTIME) not in sys.path:
                sys.path.append(str(FACE_ROI_RUNTIME))
            from ai_edge_litert.interpreter import Interpreter

            with ZipFile(self.weights) as bundle:
                content = bundle.read("face_landmarks_detector.tflite")
            self.roi_model = Interpreter(model_content=content, num_threads=2)
            self.roi_model.allocate_tensors()
            self.roi_input = self.roi_model.get_input_details()[0]["index"]
            self.roi_output = next((item["index"] for item in self.roi_model.get_output_details()
                                    if np.prod(item["shape"]) == 478 * 3), None)
            if self.roi_output is None:
                raise ValueError("Model ROI cần có đúng 478 landmark trong face_landmarker.task.")
        candidates = []
        template = np.array([[85, 100], [171, 100], [128, 145], [100, 175], [156, 175]], dtype=np.float32)
        for scale in (1, 1.2, 0.65):
            matrix, _ = cv2.estimateAffinePartial2D(anchors, (template - 128) * scale + 128, method=cv2.LMEDS)
            if matrix is None or not np.isfinite(matrix).all():
                continue
            crop = cv2.warpAffine(rgb, matrix, (256, 256))
            if crop.std() < 3:
                continue
            lab = cv2.cvtColor(crop, cv2.COLOR_RGB2LAB)
            lab[:, :, 0] = cv2.createCLAHE(clipLimit=2, tileGridSize=(4, 4)).apply(lab[:, :, 0])
            enhanced = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)
            expected = np.column_stack((anchors, np.ones(5))) @ matrix.T
            span = max(np.linalg.norm(np.ptp(expected, axis=0)), 1)
            meshes, errors = [], []
            inverse = cv2.invertAffineTransform(matrix)
            for image in (crop, enhanced):
                # The normalization in this bundled model's metadata is mean=0, std=255.
                self.roi_model.set_tensor(self.roi_input, (image.astype(np.float32) / 255)[None])
                self.roi_model.invoke()
                mesh = self.roi_model.get_tensor(self.roi_output).reshape(478, 3)[:, :2]
                delta = np.linalg.norm(mesh_anchors(mesh) - expected, axis=1) / span
                errors.append((delta.mean(), delta.max()))
                meshes.append(np.column_stack((mesh, np.ones(len(mesh)))) @ inverse.T)
            anchor_error = max(item[0] for item in errors)
            maximum_error = max(item[1] for item in errors)
            if not all(np.isfinite(mesh).all() for mesh in meshes):
                continue
            try:
                changes = np.linalg.norm(face_points(meshes[0]) - face_points(meshes[1]), axis=1)
            except ValueError:
                continue
            stable_limit = min(20, 0.18 * np.linalg.norm(np.ptp(anchors, axis=0)))
            if anchor_error <= 0.28 and maximum_error <= 0.5 and np.quantile(changes, 0.9) <= stable_limit:
                candidates.append((anchor_error, (meshes[0] + meshes[1]) / 2))
        return min(candidates, key=lambda item: item[0])[1] if candidates else None

    def locate_meshes(self, rgb, direct=False):
        self.locator.setScoreThreshold(0.45 if direct else 0.7)
        height, width = rgb.shape[:2]
        ratio = min(1, 640 / max(width, height))
        small = cv2.resize(rgb, (round(width * ratio), round(height * ratio)))
        lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
        sources = [small]
        if np.median(lab[:, :, 0]) < 100:
            lab[:, :, 0] = cv2.createCLAHE(clipLimit=2, tileGridSize=(8, 8)).apply(lab[:, :, 0])
            enhanced = cv2.cvtColor(lab, cv2.COLOR_LAB2RGB)
            sources.append(cv2.resize(enhanced, (small.shape[1], small.shape[0])))
        found = []
        for angle in (0, 20, -20, 40, -40, 90, -90, 180):
            for source in sources:
                h, w = source.shape[:2]
                matrix = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1)
                # Keep the entire image when rotating faces near the image edge.
                new_width = int(np.ceil(abs(matrix[0, 0]) * w + abs(matrix[0, 1]) * h))
                new_height = int(np.ceil(abs(matrix[0, 1]) * w + abs(matrix[0, 0]) * h))
                matrix[:, 2] += ((new_width - w) / 2, (new_height - h) / 2)
                rotated = cv2.warpAffine(source, matrix, (new_width, new_height))
                self.locator.setInputSize((new_width, new_height))
                rows = self.locator.detect(cv2.cvtColor(rotated, cv2.COLOR_RGB2BGR))[1]
                if rows is None:
                    continue
                for row in rows:
                    anchors = row[4:14].reshape(5, 2).copy()
                    # Preserve the upright detector's eye order through inverse rotation.
                    anchors[:2] = anchors[:2][np.argsort(anchors[:2, 0])]
                    anchors[3:] = anchors[3:][np.argsort(anchors[3:, 0])]
                    anchors = np.column_stack((anchors, np.ones(5))) @ cv2.invertAffineTransform(matrix).T
                    anchors /= (small.shape[1] / width, small.shape[0] / height)
                    # Recover landmarks from the original pixels, preserving the face detail.
                    mesh = (self.direct_mesh if direct else self.aligned_mesh)(rgb, anchors.astype(np.float32))
                    if mesh is None:
                        continue
                    if not any(same_face(mesh, previous) for previous in found):
                        found.append(mesh)
                if len(found) > 1:
                    return found
            if found:
                self.recovery = ("Đề xuất ROI độ tin cậy thấp đã qua kiểm tra vị trí và độ ổn định. Rà từng điểm, đặc biệt mắt sau kính, miệng bị che và trạng thái Occluded/Outside."
                                 if direct else "Đã căn vùng mặt bằng YuNet và kiểm tra vị trí mắt, mũi, miệng. Rà kỹ biên và phần bị che.")
                return found
        return found

    def tiled_meshes(self, rgb):
        height, width = rgb.shape[:2]
        found = []
        for y in (0, 0.225, 0.45):
            for x in (0, 0.225, 0.45):
                left, top = int(x * width), int(y * height)
                crop = rgb[top:int((y + 0.55) * height), left:int((x + 0.55) * width)]
                for mesh in self.meshes(crop):
                    mapped = mesh + (left, top)
                    if not any(same_face(mapped, previous) for previous in found):
                        found.append(mapped)
        if found:
            self.recovery = "Đã tìm mặt qua các vùng ảnh phóng lớn. Rà kỹ vị trí và phần bị che."
        return found

    def detect(self, image):
        self.recovery = ""
        rgb = np.asarray(image.convert("RGB"))
        faces = self.meshes(rgb)
        if not faces:
            faces = self.locate_meshes(rgb) if self.locator is not None else self.tiled_meshes(rgb)
        if not faces and self.locator is not None and roi_runtime_ready():
            faces = self.locate_meshes(rgb, direct=True)
        if len(faces) != 1:
            reason = "Có nhiều khuôn mặt. Chọn người lái trên CVAT." if faces else "Chưa tìm thấy khuôn mặt đủ rõ."
            return None, reason
        try:
            return face_points(faces[0]), None
        except ValueError as exc:
            return None, str(exc)
