"""Use the calibrated native detector pack in the Job Runner's preview/save flow."""
import hashlib
import json
from pathlib import Path

PACK = Path(__file__).resolve().parents[2] / "runs" / "day11-road" / "pack.json"
REFERENCES = {"Guideline_Day11_CVAT_Job_Runner.md", "guideline_road_v1.0.md"}
CHECKS = {
    "B02":"Rà đèn ở hai mép ảnh, mặt đèn và màu thực sự đang sáng.",
    "B06":"Tách phần xe mình và đảo phân cách. Chỉ gán lane nếu có vạch dọc phân làn.",
    "B08":"Kiểm tra biên thân xe và phân biệt vạch sang đường với lane.",
    "B09":"Kiểm tra đèn/biển nhỏ ở rìa. Biển quảng cáo cửa hàng không phải traffic_sign.",
    "B11":"Kiểm tra vạch dọc thực sự. Vạch ô đỗ và vùng gạch chéo không phải lane.",
}

def load_pack():
    return json.loads(PACK.read_text(encoding="utf8")) if PACK.is_file() else {}

def match(pack, name, data):
    record = pack.get(Path(name).name)
    if record and record["sha256"] == hashlib.sha256(data).hexdigest():
        return record["items"]
    return None

def proposals(frames, images, labels, output, emit):
    pack = load_pack()
    originals, items, shapes = {}, [], []
    for frame, name, mime, data in images:
        predictions = match(pack, name, data)
        if predictions is None:
            raise ValueError(f"Không khớp ảnh gốc trong bộ Road Day 11: {name}")
        info = frames[frame]
        originals[frame] = data, mime
        slot = Path(name).name[:3]
        reason = CHECKS.get(slot,"Rà hình, thuộc tính, đoạn bị che và các đối tượng bị bỏ sót trên ảnh gốc.")
        items.append(dict(frame=frame,name=name,width=info["width"],height=info["height"],
                          issues=[dict(location=slot,reason=reason)]))
        for obj in predictions:
            label = labels.get(obj["label"])
            if not label or obj["type"] == "tag":
                continue
            specs = {a["name"]:a for a in label["attributes"]}
            attrs = []
            for a in obj["attributes"]:
                spec = specs[a["name"]]
                if spec["input_type"] == "select" and a["value"] not in spec["values"]:
                    raise ValueError(f"Giá trị không khớp cấu hình CVAT: {a}")
                attrs.append(dict(spec_id=spec["id"],value=a["value"]))
            shapes.append(dict(frame=frame,label_id=label["id"],type=obj["type"],points=obj["points"],
                               source="auto",occluded=obj.get("occluded", False),outside=False,rotation=0,z_order=0,attributes=attrs))
        emit("step",None)
    output.mkdir(parents=True,exist_ok=True)
    (output/"review.json").write_text(json.dumps({"frames":items,"shapes":shapes},ensure_ascii=False),encoding="utf8")
    return items, originals, shapes

def pending(proposed, existing):
    # A user's edited object can have moved. Leave that frame/label untouched.
    occupied={(s["frame"],s["label_id"]) for s in existing["shapes"]}
    return [s for s in proposed if (s["frame"],s["label_id"]) not in occupied]
