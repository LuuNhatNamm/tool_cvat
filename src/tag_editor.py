"""Per-frame tag editor and final read-only review for the Job Runner."""

import tkinter as tk
from tkinter import ttk

from PIL import ImageTk


class TagEditor:
    def __init__(self, parent, batch, on_save):
        self.batch = batch
        self.on_save = on_save
        self.values = batch.initial_values()
        self.frames = list(batch.frames)
        self.fields = sorted(batch.fields.items(), key=lambda pair: pair[1].name)
        self.window = tk.Toplevel(parent)
        self.window.title(f"Gán tag ảnh · Job {batch.destination['job']}")
        self.window.transient(parent)
        self.window.protocol("WM_DELETE_WINDOW", self.close)
        self.window.grab_set()
        self.busy = False
        self.body = ttk.Frame(self.window, padding=12)
        self.body.pack(fill="both", expand=True)
        self.message = tk.StringVar(self.window)
        self.buttons = ttk.Frame(self.window, padding=(12, 0, 12, 12))
        self.buttons.pack(side="bottom", fill="x")
        ttk.Label(self.window, textvariable=self.message, wraplength=640, padding=(12, 4)).pack(fill="x")
        self.index = 0
        self.edit()

    def clear(self):
        for container in (self.body, self.buttons):
            for widget in container.winfo_children():
                widget.destroy()

    def edit(self):
        self.clear()
        self.message.set("Chọn giá trị theo ảnh. Với ảnh Day 11, camera và source được gợi ý theo tên file. "
                         "Ô trống được bỏ qua khi lưu.")
        names = [f"Frame {frame} · {self.batch.frames[frame]['name']}" for frame in self.frames]
        self.picker = ttk.Combobox(self.body, values=names, state="readonly", width=70)
        self.picker.pack(fill="x")
        self.picker.current(self.index)
        self.picker.bind("<<ComboboxSelected>>", lambda _: self.show(self.picker.current()))
        self.picture = ttk.Label(self.body, anchor="center")
        self.picture.pack(pady=5)
        if len(self.fields) > 5:
            canvas = tk.Canvas(self.body, height=140, highlightthickness=0)
            scroll = ttk.Scrollbar(self.body, command=canvas.yview)
            scroll.pack(side="right", fill="y")
            canvas.configure(yscrollcommand=scroll.set)
            canvas.pack(fill="x", expand=True)
            form = ttk.Frame(canvas)
            item = canvas.create_window(0, 0, window=form, anchor="nw")
            canvas.bind("<Configure>", lambda e: canvas.itemconfigure(item, width=e.width))
            form.bind("<Configure>", lambda _: canvas.configure(scrollregion=canvas.bbox("all")))
        else:
            form = ttk.Frame(self.body)
            form.pack(fill="x")
        form.columnconfigure(1, weight=1)
        self.inputs = {}
        for row, (label_id, field) in enumerate(self.fields):
            ttk.Label(form, text=field.name).grid(row=row, column=0, sticky="w", padx=4)
            box = ttk.Combobox(form, values=("", *field.choices), state="readonly")
            box.grid(row=row, column=1, sticky="ew", pady=1)
            box.bind("<<ComboboxSelected>>", lambda _, key=label_id, widget=box:
                     self.values.update({(self.frames[self.index], key): widget.get()}))
            self.inputs[label_id] = box
        self.prev = ttk.Button(self.buttons, text="Ảnh trước", command=lambda: self.show(self.index - 1))
        self.prev.pack(side="left")
        self.next = ttk.Button(self.buttons, text="Ảnh sau", command=lambda: self.show(self.index + 1))
        self.next.pack(side="left", padx=6)
        ttk.Button(self.buttons, text="Xem trước tag", command=self.preview).pack(side="right")
        self.show(self.index)

    def show(self, index):
        self.index = index
        frame = self.frames[index]
        self.picker.current(index)
        self.photo = ImageTk.PhotoImage(self.batch.images[frame], master=self.window)
        self.picture.configure(image=self.photo)
        self.prev.configure(state="normal" if index else "disabled")
        self.next.configure(state="normal" if index + 1 < len(self.frames) else "disabled")
        for label_id, box in self.inputs.items():
            box.set(self.values[frame, label_id])

    def preview(self):
        self.reviewed = self.batch.changes(self.values)
        self.clear()
        table = ttk.Treeview(self.body, columns=("frame", "tag", "old", "new"), show="headings", height=14)
        for column, heading, width in (("frame", "Ảnh", 240), ("tag", "Tag", 105),
                                       ("old", "Hiện tại", 130), ("new", "Sẽ lưu", 130)):
            table.heading(column, text=heading)
            table.column(column, width=width)
        scroll = ttk.Scrollbar(self.body, command=table.yview)
        table.configure(yscrollcommand=scroll.set)
        table.pack(side="left", expand=True, fill="both")
        scroll.pack(side="right", fill="y")
        for (frame, label_id), value in sorted(self.reviewed.items()):
            field = self.batch.fields[label_id]
            old = self.batch.originals.get((frame, label_id))
            table.insert("", "end", values=(self.batch.frames[frame]["name"], field.name,
                                            field.value(old) if old else "Chưa gán", value))
        missing = sum(not (value or key in self.batch.originals) for key, value in self.values.items())
        self.message.set(f"{len(self.reviewed)} tag thay đổi · {missing} ô chưa gán trong nhóm ảnh.")
        self.back = ttk.Button(self.buttons, text="Quay lại chỉnh", command=self.edit)
        self.back.pack(side="left")
        self.submit = ttk.Button(self.buttons, text="Lưu tag lên CVAT", command=self.save,
                                 state="normal" if self.reviewed else "disabled")
        self.submit.pack(side="right")

    def save(self):
        self.busy = True
        self.back.configure(state="disabled")
        self.submit.configure(state="disabled")
        self.message.set("Đang lưu và kiểm tra lại tag trên CVAT…")
        self.on_save(self.batch, self.reviewed.copy())

    def failed(self, message):
        self.busy = False
        self.message.set(message)
        self.back.configure(state="normal")
        self.submit.configure(state="normal")

    def close(self):
        if not self.busy:
            self.window.destroy()
