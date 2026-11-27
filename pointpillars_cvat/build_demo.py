from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED
import numpy as np

root = Path(__file__).resolve().parent
samples = root.parent / "models" / "pointpillars-kitti" / "samples"
with ZipFile(root / "pointpillars-demo.zip", "w", ZIP_DEFLATED) as archive:
    for stem in ("val/000134", "test/000002"):
        p = samples / (stem + ".bin")
        data = np.fromfile(p, "<f4").reshape(-1, 4)
        # Binary PCD preserves the original reflectance and supplies a visible grayscale colour.
        table = np.zeros(len(data), dtype=[(k,"<f4") for k in ("x","y","z","intensity")] + [("rgb","<u4")])
        for c, k in enumerate(("x","y","z","intensity")):
            table[k] = data[:,c]
        gray = np.clip(55 + data[:,3] * 200, 0, 255).astype("<u4")
        table["rgb"] = gray * 0x010101
        header = (f"VERSION 0.7\nFIELDS x y z intensity rgb\nSIZE 4 4 4 4 4\nTYPE F F F F U\n"
                  f"COUNT 1 1 1 1 1\nWIDTH {len(data)}\nHEIGHT 1\nVIEWPOINT 0 0 0 1 0 0 0\n"
                  f"POINTS {len(data)}\nDATA binary\n").encode("ascii")
        archive.writestr(f"pointcloud/{p.stem}.pcd", header + table.tobytes())
        archive.write(p.with_suffix(".png"), f"related_images/{p.stem}_pcd/front.png")
