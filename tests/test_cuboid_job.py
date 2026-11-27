from copy import deepcopy
import math
from pathlib import Path
import struct
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import cuboid_job
from cvat_bbox_agent import AgentError


PCD = (b"FIELDS x y z intensity\nSIZE 4 4 4 4\nTYPE F F F F\nPOINTS 1\nDATA binary\n"
       + struct.pack("<ffff", 3, -12, -1.7, 127.5))


class Job:
    server, organization, task_id, job_id = "http://localhost", "", 20, 21

    def __init__(self):
        self.writes = 0
        self.framespec = {7: {"name": "scan.pcd", "width": 0, "height": 0}}
        self.annotations = {"version": 3, "shapes": [], "tags": [{"id": 22}], "tracks": []}

    def job(self, *, dimension):
        assert dimension == "3d"
        return {"state": "in progress", "dimension": "3d"}

    def frames(self, job):
        return deepcopy(self.framespec)

    def list(self, path, **filters):
        assert path == "/api/labels" and filters == {"job_id": 21}
        return [{"id": i + 5, "type": "cuboid", "name": name, "attributes": []}
                for i, name in enumerate(cuboid_job.CLASSES)]

    def api(self, path, **kwargs):
        if path == "/api/users/self":
            return {"id": 1}
        if path == "/api/jobs/21/data":
            assert kwargs["params"] == {"type": "frame", "number": 7, "quality": "original"}
            return PCD, "application/octet-stream"
        assert path == "/api/jobs/21/annotations/"
        if kwargs.get("method") == "PATCH":
            assert kwargs["params"] == {"action": "create"}
            payload = kwargs["payload"]
            assert payload["tags"] == payload["tracks"] == []
            assert payload["version"] == self.annotations["version"]
            shapes = [{**shape, "id": i + 100} for i, shape in enumerate(payload["shapes"])]
            self.annotations["shapes"].extend(shapes)
            self.annotations["version"] += 1
            self.writes += 1
            return {"version": self.annotations["version"], "shapes": deepcopy(shapes)}
        return deepcopy(self.annotations)


def fake_detect(model, points, threshold):
    np.testing.assert_allclose(points, [[12, 3, -1.7, .5]])
    return [([12, 3, -1.7, 1.8, 4.5, 1.6, -math.pi / 2], 2, .9)], 0


class CuboidJobTest(unittest.TestCase):
    def test_preview_save_and_retry(self):
        fixture = Job()
        emit = lambda *_: None
        with TemporaryDirectory() as tmp, patch.object(cuboid_job, "load_model"), patch.object(cuboid_job, "detect", fake_detect):
            review = cuboid_job.preview(fixture, Path(tmp) / "review", emit, 1, 1, ("Car",), "vf", .5)
            self.assertEqual(fixture.writes, 0)
            self.assertTrue((review.output / "frame-7" / "top.png").exists())
            shape, = review.shapes
            self.assertEqual((shape["type"], shape["frame"], shape["label_id"]), ("cuboid", 7, 7))
            np.testing.assert_allclose(shape["points"], [3, -12, -.9, 0, 0, 1.5 * math.pi, 4.5, 1.8, 1.6] + [0] * 7)
            self.assertEqual(cuboid_job.save(fixture, review, emit), 1)
            self.assertEqual(cuboid_job.save(fixture, review, emit), 0)
            self.assertEqual(fixture.writes, 1)
            self.assertEqual(fixture.annotations["tags"], [{"id": 22}])
            fixture.framespec[7]["name"] = "different.pcd"
            with self.assertRaises(AgentError):
                cuboid_job.save(fixture, review, emit)
