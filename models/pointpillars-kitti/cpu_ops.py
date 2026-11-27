"""CPU inference operators for ZhuLifa's KITTI PointPillars checkpoint."""
import math

import cv2
import numpy as np
import torch
from torch import nn


def limit_period(values, offset, period):
    return values - torch.floor(values / period + offset) * period


class Voxelization(nn.Module):
    def __init__(self, voxel_size, point_cloud_range, max_num_points, max_voxels):
        super().__init__()
        self.step = np.asarray(voxel_size, dtype=np.float32)
        self.bounds = np.asarray(point_cloud_range, dtype=np.float32)
        self.capacity = max_num_points
        self.max_voxels = max_voxels[-1]

    def forward(self, tensor):
        points = tensor.numpy()
        in_range = ((points[:, :3] >= self.bounds[:3]) &
                    (points[:, :3] < self.bounds[3:])).all(axis=1)
        points = points[in_range]
        coords = np.floor((points[:, :3] - self.bounds[:3]) / self.step).astype(np.int32)
        grid = np.rint((self.bounds[3:] - self.bounds[:3]) / self.step).astype(int)
        valid = (coords < grid).all(axis=1)
        coords, points = coords[valid], points[valid]
        if not len(points):
            raise ValueError("Không có điểm trong vùng nhìn phía trước của model KITTI.")
        unique, first, group = np.unique(coords, axis=0, return_index=True, return_inverse=True)
        order = np.argsort(first)
        rank = np.empty(len(order), dtype=int)
        rank[order] = np.arange(len(order))
        ids = rank[group.ravel()]
        order = order[:self.max_voxels]
        grouped = np.argsort(ids, kind="stable")
        grouped = grouped[ids[grouped] < len(order)]
        counts = np.bincount(ids[grouped], minlength=len(order))
        starts = np.cumsum(counts) - counts
        slots = np.arange(len(grouped)) - starts[ids[grouped]]
        keep = slots < self.capacity
        kept = grouped[keep]
        pillars = np.zeros((len(order), self.capacity, 4), dtype=np.float32)
        pillars[ids[kept], slots[keep]] = points[kept]
        return (torch.from_numpy(pillars), torch.from_numpy(unique[order]),
                torch.from_numpy(np.minimum(counts, self.capacity)))


def rotated_nms(boxes, scores, thresh, pre_maxsize=None, post_max_size=None):
    order = scores.argsort(descending=True)[:pre_maxsize].tolist()
    rectangles = []
    for x1, y1, x2, y2, angle in boxes.tolist():
        rectangles.append((((x1 + x2) / 2, (y1 + y2) / 2),
                           (x2 - x1, y2 - y1), -math.degrees(angle)))
    keep = []
    for i in order:
        center, size, angle = rectangles[i]
        area = size[0] * size[1]
        for j in keep:
            other = rectangles[j]
            _, polygon = cv2.rotatedRectangleIntersection((center, size, angle), other)
            if polygon is None:
                continue
            intersection = min(abs(cv2.contourArea(polygon)), area, math.prod(other[1]))
            if intersection > thresh * (area + math.prod(other[1]) - intersection):
                break
        else:
            keep.append(i)
    return torch.tensor(keep[:post_max_size], dtype=torch.long)
