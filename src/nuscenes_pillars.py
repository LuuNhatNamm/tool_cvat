"""CPU inference for the original OpenMMLab nuScenes SECFPN checkpoint."""

import hashlib
import math
from pathlib import Path
from time import perf_counter

import cv2
import numpy as np
import torch
from torch import nn


WEIGHTS = Path(__file__).resolve().parents[1] / "models/pointpillars-nuscenes/pointpillars-f19d00a3.pth"
CLASSES = ("Car", "Truck", "Trailer", "Bus", "Construction_vehicle", "Two_wheels",
           "Two_wheels", "Pedestrian", None, "Barrier")
RANGES = {"Pedestrian": 40, "Two_wheels": 40, "Barrier": 30}
# Original v0.17 anchor sizes (local x, local y, height), followed by bottom z.
ANCHORS = (
    (1.95017717, 4.60718145, 1.72270761, -1.80032795),
    (2.4560939, 6.73778078, 2.73004906, -1.74440365),
    (2.87427237, 12.01320693, 3.81509561, -1.68526504),
    (.60058911, 1.68452161, 1.27192197, -1.67339111),
    (.66344886, .7256437, 1.75748069, -1.61785072),
    (.39694519, .40359262, 1.06232151, -1.80984986),
    (2.49008838, .48578221, .98297065, -1.763965),
)


class VFE(nn.Module):
    def __init__(self, inputs):
        super().__init__()
        self.linear = nn.Linear(inputs, 64, bias=False)
        self.norm = nn.BatchNorm1d(64, eps=.001)

    def forward(self, values):
        return self.norm(self.linear(values).transpose(1, 2)).relu().transpose(1, 2)


def conv_layer(inputs, outputs, stride=1):
    return [nn.Conv2d(inputs, outputs, 3, stride, 1, bias=False),
            nn.BatchNorm2d(outputs, eps=.001), nn.ReLU(inplace=True)]


class NuScenesPillars(nn.Module):
    def __init__(self):
        super().__init__()
        self.pts_voxel_encoder = nn.Module()
        self.pts_voxel_encoder.vfe_layers = nn.ModuleList((VFE(10), VFE(128)))
        self.pts_backbone = nn.Module()
        self.pts_backbone.blocks = nn.ModuleList()
        self.pts_neck = nn.Module()
        self.pts_neck.deblocks = nn.ModuleList()
        for inputs, outputs, layers, up in ((64, 64, 3, 1), (64, 128, 5, 2), (128, 256, 5, 4)):
            block = conv_layer(inputs, outputs, stride=2)
            for _ in range(layers):
                block.extend(conv_layer(outputs, outputs))
            self.pts_backbone.blocks.append(nn.Sequential(*block))
            self.pts_neck.deblocks.append(nn.Sequential(
                nn.ConvTranspose2d(outputs, 128, up, up, bias=False),
                nn.BatchNorm2d(128, eps=.001), nn.ReLU(inplace=True)))
        self.pts_bbox_head = nn.Module()
        count = len(ANCHORS) * 2
        for key, channels in (("conv_cls", 10), ("conv_reg", 9), ("conv_dir_cls", 2)):
            setattr(self.pts_bbox_head, key, nn.Conv2d(384, count * channels, 1))

    def forward(self, pillars, x, y, counts):
        canvas = pillars.new_zeros((1, 64, 400, 400))
        encoder = self.pts_voxel_encoder.vfe_layers
        for start in range(0, len(x), 1024):
            batch = slice(start, start + 1024)
            raw = pillars[batch]
            coords = raw[..., :3]
            sizes = counts[batch]
            center = torch.stack((x[batch] * .25 - 49.875, y[batch] * .25 - 49.875,
                                  torch.full_like(x[batch], -1)), dim=1)
            decorated = torch.cat((raw, coords - coords.sum(1, keepdim=True) / sizes[:, None, None],
                                   coords - center[:, None, :]), dim=2)
            decorated *= (torch.arange(64)[None, :] < sizes[:, None])[:, :, None]
            values = encoder[0](decorated)
            values = torch.cat((values, values.amax(dim=1, keepdim=True).expand_as(values)), dim=-1)
            canvas[0, :, y[batch], x[batch]] = encoder[1](values).amax(dim=1).T
        features = []
        for block, up in zip(self.pts_backbone.blocks, self.pts_neck.deblocks):
            canvas = block(canvas)
            features.append(up(canvas))
        combined = torch.cat(features, 1)
        head = self.pts_bbox_head
        return tuple(layer(combined)[0].permute(1, 2, 0)
                     for layer in (head.conv_cls, head.conv_reg, head.conv_dir_cls))


def voxelize(points):
    # Canonical x-forward/y-left to nuScenes x-right/y-forward. Single sweep has time lag zero.
    cloud = np.column_stack((-points[:, 1], points[:, 0], points[:, 2], np.zeros(len(points), np.float32)))
    xyz = cloud[:, :3]
    cloud = cloud[((xyz >= [-50, -50, -5]) & (xyz < [50, 50, 3])).all(axis=1)]
    cells = np.floor((cloud[:, :2] + 50) * 4).astype(np.int32)
    ids = cells[:, 1] * 400 + cells[:, 0]
    order = np.argsort(ids, kind="stable")
    unique, start, counts = np.unique(ids[order], return_index=True, return_counts=True)
    ranks = np.arange(len(order)) - np.repeat(start, counts)
    group = np.repeat(np.arange(len(unique)), counts)
    chosen = np.argsort(order[start], kind="stable")[:40000]
    remap = np.full(len(unique), -1, dtype=np.int32)
    remap[chosen] = np.arange(len(chosen))
    group = remap[group]
    keep = (ranks < 64) & (group >= 0)
    pillars = np.zeros((len(chosen), 64, 4), np.float32)
    pillars[group[keep], ranks[keep]] = cloud[order[keep]]
    cell_ids = unique[chosen]
    return tuple(torch.from_numpy(array) for array in
                 (pillars, cell_ids % 400, cell_ids // 400, counts[chosen].clip(max=64)))


def decode(indices, regression, directions, grid_width):
    slot = indices % 14
    cell = indices // 14
    centers = (np.column_stack((cell % grid_width, cell // grid_width)) + .5) * (99.2 / grid_width) - 49.6
    anchor = np.asarray(ANCHORS)[slot // 2]
    width, length, height, bottom = anchor.T
    w, l, h = np.exp(regression[:, 3:6]).T * (width, length, height)
    raw_x, raw_y = (centers + regression[:, :2] * np.hypot(width, length)[:, None]).T
    z = bottom + height / 2 + regression[:, 2] * height - h / 2
    raw_rotation = (regression[:, 6] + (slot % 2) * 1.57 - .7854) % math.pi + .7854 + math.pi * directions
    # Convert into the KITTI-style box representation consumed by the existing review and CVAT adapter.
    return np.column_stack((raw_y, -raw_x, z, w, l, h, raw_rotation + math.pi / 2))


def load_model():
    if not WEIGHTS.is_file():
        raise ValueError("Thiếu checkpoint PointPillars nuScenes. Xem README để cài model.")
    with WEIGHTS.open("rb") as stream:
        checksum = hashlib.file_digest(stream, "sha256").hexdigest()
        if checksum != "f19d00a38e6b775f38a45a9a3ca3ecaec20a5585a3caf44622423e2d5f75d5d0":
            raise ValueError("Checkpoint nuScenes chưa tải đủ hoặc không khớp SHA-256.")
    torch.set_num_threads(min(4, torch.get_num_threads()))
    model = NuScenesPillars()
    checkpoint = torch.load(WEIGHTS, map_location="cpu", weights_only=True)
    model.load_state_dict(checkpoint["state_dict"], strict=True)
    return model.eval()


def detect(model, points, threshold, names):
    start = perf_counter()
    if not names:
        return [], 0.0
    with torch.inference_mode():
        pillars = voxelize(points)
        if not len(pillars[0]):
            return [], perf_counter() - start
        logits, offsets, directions = model(*pillars)
        scores = logits.reshape(-1, 10).sigmoid().numpy()
        offsets = offsets.reshape(-1, 9).numpy()
        directions = directions.reshape(-1, 2).argmax(-1).numpy()
    best = scores.max(axis=1)
    indices = np.flatnonzero(best >= threshold)
    indices = indices[np.argsort(-best[indices], kind="stable")[:1000]]
    boxes = decode(indices, offsets[indices], directions[indices], logits.shape[1])
    valid = np.isfinite(boxes).all(axis=1) & (boxes[:, 3:6] > 0).all(axis=1)
    distance = np.hypot(boxes[:, 0], boxes[:, 1])
    result = []
    for label in sorted(set(names)):
        class_ids = [i for i, name in enumerate(CLASSES) if name == label]
        values = scores[indices][:, class_ids]
        strengths = values.max(axis=1)
        selected = np.flatnonzero(valid & (strengths >= threshold) & (distance <= RANGES.get(label, 50)))
        if not selected.size:
            continue
        rects = [((float(x), float(y)), (float(length), float(width)), math.degrees(-rot - math.pi / 2))
                 for x, y, _, width, length, _, rot in boxes[selected]]
        kept = cv2.dnn.NMSBoxesRotated(rects, strengths[selected].tolist(), 0., .2)
        result.extend((boxes[i], class_ids[int(values[i].argmax())], float(strengths[i]))
                      for i in selected[np.asarray(kept, dtype=int).ravel()])
    return sorted(result, key=lambda item: item[2], reverse=True)[:500], perf_counter() - start
