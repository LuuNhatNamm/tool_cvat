from copy import deepcopy
from io import BytesIO
from pathlib import Path
import sys
import unittest

from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from cvat_bbox_agent import AgentError
from frame_tags import PRESENT, load_tag_batch, save_tags


class MemoryJob:
    server, organization, task_id, job_id = "http://localhost", "", 11, 19

    def __init__(self):
        self.labels = [
            {"id": 3, "type": "tag", "name": "camera", "attributes": [
                {"id": 90, "input_type": "select", "values": ["front", "fisheye_left"]}]},
            {"id": 6, "type": "tag", "name": "weather", "attributes": [
                {"id": 26, "input_type": "select", "values": ["clear", "rain", "fog"]}]},
            {"id": 8, "type": "tag", "name": "source", "attributes": [
                {"id": 25, "input_type": "radio", "values": ["real", "simulated"]}]},
            {"id": 9, "type": "tag", "name": "checked", "attributes": []},
            {"id": 12, "type": "rectangle", "name": "car"},
        ]
        self.images = {1: {"name": "other.jpg"}, 4: {"name": "B06_04068_MVL.png"}}
        self.data = {"version": 2, "shapes": [{"id": 13}], "tracks": [{"id": 24}], "tags": [
            {"id": 51, "frame": 4, "label_id": 6, "group": 2, "attributes": [{"spec_id": 26, "value": "rain"}]}]}
        self.writes = []
        self.disconnect = False

    def list(self, path, job_id):
        return deepcopy(self.labels)

    def job(self):
        return {"state": "in progress"}

    def frames(self, job):
        return deepcopy(self.images)

    def api(self, path, *, method="GET", params=None, payload=None, image=False):
        if image:
            buf = BytesIO()
            Image.new("RGB", (20, 15)).save(buf, format="PNG")
            return buf.getvalue(), "image/png"
        if path == "/api/users/self":
            return {"id": 1}
        assert path == f"/api/jobs/{self.job_id}/annotations/"
        if method == "PATCH":
            assert payload["shapes"] == payload["tracks"] == []
            assert payload["version"] == self.data["version"]
            self.writes.append(params["action"])
            for tag in deepcopy(payload["tags"]):
                if params["action"] == "update":
                    current = next(item for item in self.data["tags"] if item["id"] == tag["id"])
                    current.update(tag)
                else:
                    tag["id"] = max(item["id"] for item in self.data["tags"]) + 1
                    self.data["tags"].append(tag)
            self.data["version"] += 1
            if self.disconnect:
                self.disconnect = False
                raise ConnectionError("connection lost after write")
        return deepcopy(self.data)


class FrameTagsTest(unittest.TestCase):
    def setUp(self):
        self.job = MemoryJob()
        self.batch = load_tag_batch(self.job, 1, 2)

    def test_read_only_preview_uses_job_schema_and_preserves_existing(self):
        values = self.batch.initial_values()
        self.assertEqual(values[4, 3], "fisheye_left")
        self.assertEqual(values[4, 8], "real")
        self.assertEqual(values[4, 6], "rain")
        self.assertEqual(values[1, 8], "")
        self.assertNotIn(12, self.batch.fields)
        self.assertEqual(self.job.writes, [])

    def test_partial_save_retry_with_existing_and_presence_only_tags(self):
        edits = self.batch.changes({**self.batch.initial_values(), (4, 6): "clear", (1, 9): PRESENT})
        self.job.disconnect = True
        with self.assertRaises(ConnectionError):
            save_tags(self.job, self.batch, edits)
        self.assertEqual(save_tags(self.job, self.batch, edits), 4)
        save_tags(self.job, self.batch, edits)
        self.assertEqual(self.job.writes, ["create", "update"])
        tags = self.job.data["tags"]
        self.assertEqual(len(tags), 4)
        self.assertEqual(tags[0]["attributes"], [{"spec_id": 26, "value": "clear"}])
        self.assertEqual(tags[0]["group"], 2)
        self.assertEqual(self.job.data["shapes"], [{"id": 13}])
        self.assertEqual(self.job.data["tracks"], [{"id": 24}])

    def test_conflict_aborts_before_any_write(self):
        self.job.data["tags"][0]["attributes"][0]["value"] = "fog"
        with self.assertRaises(AgentError):
            save_tags(self.job, self.batch, {(4, 6): "clear", (4, 3): "fisheye_left"})
        self.assertEqual(self.job.writes, [])

    def test_blank_skip_and_unrecognized_input(self):
        self.assertEqual(save_tags(self.job, self.batch, {(4, 6): ""}), 0)
        for values in ({(4, 6): "typhoon"}, {(7, 6): "clear"}, {(4, 12): "clear"}):
            with self.assertRaises(AgentError):
                save_tags(self.job, self.batch, values)
        self.assertEqual(self.job.writes, [])

    def test_changed_schema_or_frame_blocks_write(self):
        self.job.labels[0]["attributes"][0]["id"] += 1
        with self.assertRaises(AgentError):
            save_tags(self.job, self.batch, {(4, 3): "fisheye_left"})
        self.job.labels[0]["attributes"][0]["id"] -= 1
        self.job.images.pop(4)
        with self.assertRaises(AgentError):
            save_tags(self.job, self.batch, {(4, 3): "fisheye_left"})
        self.assertEqual(self.job.writes, [])

    def test_range_and_duplicate_tag_checks(self):
        for bounds in ((0, 1), (1, 11), (2, 1), (1, 3)):
            with self.assertRaises((ValueError, AgentError)):
                load_tag_batch(self.job, *bounds)
        self.job.data["tags"].append(deepcopy(self.job.data["tags"][0]))
        with self.assertRaises(AgentError):
            load_tag_batch(self.job, 2, 2)
