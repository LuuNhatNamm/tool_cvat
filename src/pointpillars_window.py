"""PointPillars preview dialog for the CVAT Job Runner."""
from pathlib import Path
from queue import Empty, Queue
import os
import subprocess
import sys
from threading import Thread
import tkinter as tk
from tkinter import filedialog, ttk


class PointPillarsWindow(tk.Toplevel):
    def __init__(self, parent):
        super().__init__(parent)
        self.title("PointPillars · Xem cuboid 3D")
        self.resizable(True, False)
        self.results = Queue()
        self.running = False
        self.report = None
        self.protocol("WM_DELETE_WINDOW", self.close)
        body = ttk.Frame(self, padding=16)
        body.pack(fill="both", expand=True)
        body.columnconfigure(1, weight=1)
        self.source = tk.StringVar(value="KITTI 000134")
        self.path = tk.StringVar()
        self.axes = tk.StringVar(value="KITTI (x tiến, y trái)")
        self.scale = tk.StringVar(value="1")
        self.score = tk.StringVar(value="0.50")
        ttk.Label(body, text="PointPillars KITTI · Car, Cyclist, Pedestrian",
                  font=("Segoe UI", 12, "bold")).grid(row=0, columnspan=3, sticky="w")
        ttk.Label(body, text="Xem thử dữ liệu local hoặc hai frame mẫu. Bài nộp Day 13 yêu cầu tự vẽ cuboid.",
                  wraplength=540).grid(row=1, columnspan=3, sticky="w", pady=(2, 10))
        ttk.Label(body, text="Frame").grid(row=2, column=0, sticky="w")
        source = ttk.Combobox(body, state="readonly", textvariable=self.source,
                              values=("KITTI 000134", "KITTI 000002", "File .bin riêng"))
        source.grid(row=2, column=1, columnspan=2, sticky="ew", pady=4)
        source.bind("<<ComboboxSelected>>", lambda _: self.refresh())
        self.path_box = ttk.Entry(body, textvariable=self.path, width=42)
        self.path_box.grid(row=3, column=1, sticky="ew")
        self.browse = ttk.Button(body, text="Chọn .bin…", command=self.select_file)
        self.browse.grid(row=3, column=2, padx=(6, 0))
        ttk.Label(body, text="Hệ tọa độ file").grid(row=4, column=0, sticky="w", padx=(0, 12))
        self.axes_box = ttk.Combobox(body, textvariable=self.axes, values=(
            "KITTI (x tiến, y trái)", "VF (x trái, y sau)"), state="readonly")
        self.axes_box.grid(row=4, column=1, columnspan=2, sticky="ew", pady=4)
        ttk.Label(body, text="Chia intensity cho").grid(row=5, column=0, sticky="w")
        self.scale_box = ttk.Entry(body, textvariable=self.scale, width=8)
        self.scale_box.grid(row=5, column=1, sticky="w")
        ttk.Label(body, text="1 nếu 0–1, 255 nếu 0–255").grid(row=5, column=1, columnspan=2, padx=(65, 0), sticky="w")
        ttk.Label(body, text="Ngưỡng score").grid(row=6, column=0, sticky="w")
        ttk.Entry(body, textvariable=self.score, width=8).grid(row=6, column=1, sticky="w", pady=4)
        self.status = tk.StringVar(value="KITTI mẫu có ảnh camera. File .bin riêng hiển thị góc nhìn từ trên.")
        ttk.Label(body, textvariable=self.status, wraplength=540).grid(row=7, columnspan=3, sticky="w", pady=8)
        self.run_button = ttk.Button(body, text="Chạy PointPillars", command=self.start)
        self.run_button.grid(row=8, column=0, sticky="w")
        self.open_button = ttk.Button(body, text="Mở kết quả", command=self.open_report, state="disabled")
        self.open_button.grid(row=8, column=1, sticky="w", padx=8)
        self.refresh()

    def refresh(self):
        custom = self.source.get() == "File .bin riêng"
        for widget in (self.browse, self.path_box, self.scale_box):
            widget.configure(state="normal" if custom else "disabled")
        self.axes_box.configure(state="readonly" if custom else "disabled")

    def select_file(self):
        name = filedialog.askopenfilename(parent=self, filetypes=[("LiDAR float32 XYZI", "*.bin")])
        if name:
            self.path.set(name)

    def start(self):
        if self.running:
            return
        args = [sys.executable, str(Path(__file__).with_name("pointpillars_preview.py")), "--score", self.score.get()]
        if self.source.get() == "File .bin riêng":
            if not Path(self.path.get()).is_file():
                self.status.set("Chọn một file .bin trước khi chạy.")
                return
            args += ["--cloud", self.path.get(), "--axes", "vf" if self.axes.get().startswith("VF") else "kitti",
                     "--intensity-scale", self.scale.get()]
        else:
            args += ["--sample", self.source.get().split()[-1]]
        self.run_button.configure(state="disabled")
        self.open_button.configure(state="disabled")
        self.status.set("Đang chạy model trên CPU…")
        self.running = True
        Thread(target=self.worker, args=(args,), daemon=True).start()
        self.after(100, self.poll)

    def worker(self, args):
        try:
            completed = subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                                       errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"},
                                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
            self.results.put((completed.returncode, (completed.stdout if completed.returncode == 0
                                                     else completed.stderr).strip()))
        except OSError as exc:
            self.results.put((1, str(exc)))

    def poll(self):
        try:
            code, message = self.results.get_nowait()
        except Empty:
            self.after(100, self.poll)
            return
        self.running = False
        self.run_button.configure(state="normal")
        if code or not message or not Path(message).is_file():
            self.status.set(message[-500:] or "Không tạo được bản xem trước.")
            return
        self.report = Path(message)
        self.open_button.configure(state="normal")
        self.status.set(f"Đã tạo {self.report}")
        self.open_report()

    def open_report(self):
        if self.report:
            try:
                os.startfile(self.report)
            except OSError:
                self.status.set(f"Mở file bằng trình duyệt: {self.report}")

    def close(self):
        if self.running:
            self.status.set("Đang xử lý frame. Cửa sổ sẽ có kết quả sau khi chạy xong.")
        else:
            self.destroy()
