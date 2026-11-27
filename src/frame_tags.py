"""Review and save image-level CVAT tags independently of shape inference."""

from collections import defaultdict
from road_day11 import runner as road_day11
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
import re

from PIL import Image

from cvat_bbox_agent import AgentError, check_assignee
from job_workflow import annotations_endpoint, destination, job_images, selected_frames


PRESENT = "Có tag"


@dataclass(frozen=True)
class TagField:
    name: str
    spec_id: int | None
    choices: tuple
    default: str

    def value(self, tag):
        if tag is None:
            return ""
        if self.spec_id is None:
            return PRESENT
        return next((a["value"] for a in tag["attributes"] if a["spec_id"] == self.spec_id), self.default)


def tag_fields(labels):
    fields = {}
    for label in labels:
        if label.get("type") != "tag" or label.get("parent") or label.get("parent_id"):
            continue
        attrs = label.get("attributes", [])
        if not attrs:
            fields[label["id"]] = TagField(label["name"], None, (PRESENT,), "")
        elif len(attrs) == 1 and attrs[0]["input_type"] in ("select", "radio") and attrs[0]["values"]:
            attr = attrs[0]
            fields[label["id"]] = TagField(label["name"], attr["id"], tuple(attr["values"]),
                                           attr.get("default_value", ""))
    return fields


def day11_camera(filename):
    name = Path(filename).name
    if re.fullmatch(r"A(?:0[1-9]|1[0-6])_[0-9a-f]{8}-[0-9a-f]{8}\.jpg", name, re.I):
        return "front"
    match = re.fullmatch(r"B(?:0[1-9]|1[0-2])_\d+_(FV|RV|MVL|MVR)\.png", name, re.I)
    if match:
        return {"FV": "fisheye_front", "RV": "fisheye_rear", "MVL": "fisheye_left",
                "MVR": "fisheye_right"}[match[1].upper()]
    return None


def indexed_tags(tags, frames, fields):
    indexed = defaultdict(list)
    for tag in tags:
        if tag["frame"] in frames and tag["label_id"] in fields:
            indexed[tag["frame"], tag["label_id"]].append(tag)
    return indexed


@dataclass
class TagBatch:
    destination: dict
    frames: dict
    fields: dict
    originals: dict
    images: dict
    road_hints: dict | None = None

    def initial_values(self):
        values = {}
        for frame, info in self.frames.items():
            camera = day11_camera(info["name"])
            hints = {"camera": camera, "source": "real"} if camera else {}
            hints.update((self.road_hints or {}).get(frame, {}))
            for label_id, field in self.fields.items():
                key = frame, label_id
                previous = self.originals.get(key)
                hint = hints.get(field.name)
                values[key] = field.value(previous)
                if previous is None and hint in field.choices:
                    values[key] = hint
        return values

    def changes(self, values):
        edits = {}
        for (frame, label_id), value in values.items():
            field = self.fields.get(label_id)
            if frame not in self.frames or field is None:
                raise AgentError("Tag nằm ngoài nhóm ảnh đã xem.")
            if not value or value == field.value(self.originals.get((frame, label_id))):
                continue
            if value not in field.choices:
                raise AgentError(f"Giá trị tag {field.name} không hợp lệ.")
            edits[frame, label_id] = value
        return edits


def load_tag_batch(cvat, first, last):
    frames = selected_frames(cvat, first, last)
    fields = tag_fields(cvat.list("/api/labels", job_id=cvat.job_id))
    if not fields:
        raise AgentError("Job cần nhãn Tag không thuộc tính hoặc có một thuộc tính select/radio.")
    existing = indexed_tags(cvat.api(annotations_endpoint(cvat))["tags"], frames, fields)
    originals = {}
    for (frame, label_id), items in existing.items():
        if len(items) != 1:
            raise AgentError(f"Frame {frame} có nhiều tag {fields[label_id].name}. Kiểm tra trên CVAT.")
        originals[frame, label_id] = items[0]
    images = {}
    pack = road_day11.load_pack()
    hints = {}
    for frame, name, _, data in job_images(cvat, frames):
        records = road_day11.match(pack, name, data) or []
        hints[frame] = {obj["label"]:obj["attributes"][0]["value"] for obj in records if obj["type"] == "tag"}
        with Image.open(BytesIO(data)) as image:
            image.thumbnail((600, 325), Image.Resampling.LANCZOS)
            images[frame] = image.convert("RGB")
    return TagBatch(destination(cvat), frames, fields, originals, images, hints)


def save_tags(cvat, batch, reviewed):
    if destination(cvat) != batch.destination:
        raise AgentError("Bản tag thuộc job khác.")
    job = cvat.job()
    check_assignee(cvat, job)
    frames = cvat.frames(job)
    fields = tag_fields(cvat.list("/api/labels", job_id=cvat.job_id))
    if fields != batch.fields or any(frames.get(n) != info for n, info in batch.frames.items()):
        raise AgentError("Ảnh hoặc cấu hình tag đã đổi. Mở lại Gán tag ảnh.")
    edits = batch.changes(reviewed)
    endpoint = annotations_endpoint(cvat)

    def pending(current):
        tags = indexed_tags(current["tags"], batch.frames, fields)
        actions = {"create": [], "update": []}
        for (frame, label_id), value in edits.items():
            field = fields[label_id]
            matches = tags.get((frame, label_id), [])
            old = batch.originals.get((frame, label_id))
            if len(matches) == 1 and field.value(matches[0]) == value:
                continue
            if matches != ([old] if old else []):
                raise AgentError(f"Tag {field.name} ở frame {frame} đã đổi. Mở lại Gán tag ảnh.")
            attrs = [{"spec_id": field.spec_id, "value": value}] if field.spec_id is not None else []
            tag = dict(frame=frame, label_id=label_id, attributes=attrs, source="manual")
            if old:
                tag.update(id=old["id"], group=old.get("group", 0))
            actions["update" if old else "create"].append(tag)
        return actions

    current = cvat.api(endpoint)
    for action in ("create", "update"):
        items = pending(current)[action]
        if items:
            cvat.api(endpoint, method="PATCH", params={"action": action},
                     payload={"version": current["version"], "tags": items, "shapes": [], "tracks": []})
            current = cvat.api(endpoint)
    if any(pending(current).values()):
        raise AgentError("CVAT chưa xác nhận đủ tag đã xem. Kiểm tra lại trước khi thử lại.")
    return len(edits)
