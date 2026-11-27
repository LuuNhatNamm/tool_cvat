"""Read binary or ASCII CVAT point clouds for PointPillars."""

import io

import numpy as np


def read_cloud(raw, axes, intensity_scale):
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
    size = header.get("SIZE", [])
    types_in_header = header.get("TYPE", [])
    count = list(map(int, header.get("COUNT", ["1"] * len(names))))
    if len(names) > 32 or len(count) != len(names) or any(c != 1 for c in count):
        raise ValueError("Các trường PCD phải là số đơn.")
    types = {"F": "f", "U": "u", "I": "i"}
    if (len(names) != len(size) or len(names) != len(types_in_header)
            or any(t not in types or s not in {"1", "2", "4", "8"} for t, s in zip(types_in_header, size))):
        raise ValueError("Header PCD thiếu kích thước hoặc kiểu của trường.")
    dtype = np.dtype([(n, "<" + types[t] + s) for n, t, s in zip(names, types_in_header, size)])
    n = int(header.get("POINTS", ["0"])[0])
    if not 0 < n <= 500000:
        raise ValueError("Frame phải chứa từ 1 đến 500.000 điểm.")
    if header["DATA"] == ["binary"]:
        data = np.frombuffer(stream.getbuffer()[stream.tell():], dtype=dtype)
    elif header["DATA"] == ["ascii"]:
        data = np.atleast_1d(np.loadtxt(stream, dtype=dtype))
    else:
        raise ValueError("Hỗ trợ PCD binary và ascii.")
    if len(data) != n:
        raise ValueError("Số điểm PCD không khớp dữ liệu.")
    note = ""
    if "intensity" in names:
        intensity = data["intensity"] / intensity_scale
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
        intensity = np.zeros(n, dtype=np.float32)
        note = "PCD chỉ có XYZ. Model dùng intensity bằng 0, cần rà kỹ các cuboid."
    p = np.column_stack((data["x"], data["y"], data["z"], intensity)).astype(np.float32)
    p = p[np.isfinite(p).all(axis=1)]
    if not len(p):
        raise ValueError("PCD không có điểm hữu hạn.")
    if axes == "vf":
        p[:, :2] = np.column_stack((-p[:, 1], p[:, 0]))
    elif axes == "nuscenes":
        p[:, :2] = np.column_stack((p[:, 1], -p[:, 0]))
    return p, note
