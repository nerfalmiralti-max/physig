"""Local blind observer. No detector, model preview or scientific output is opened."""
import csv
import json
import math
from pathlib import Path
import re

import cv2
import numpy as np

from physiq.io import artifact_stage, write_csv
from physiq.reporting import digest

FIELDS = ("annotator", "video_sha256", "frame_index", "time_s", "time_source",
          "visibility", "x_px", "y_px", "pivot_x_px", "pivot_y_px")


def identifier(name):
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z][a-zA-Z0-9_-]{0,39}", name):
        raise ValueError("Use short pseudonyms beginning with a letter and containing only letters, digits, - or _.")
    if name.upper() in {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(10)), *(f"LPT{i}" for i in range(10))}:
        raise ValueError("Reserved file name.")
    return name


def packet_info(folder):
    info = json.loads((folder / "packet.json").read_text(encoding="utf8"))
    frames = info["frames"]
    if (not frames or frames != sorted(set(frames)) or min(frames) < 0
            or max(frames) >= info["decoded_frame_count"] or not all(
                len(info[key]) == len(frames) for key in ("times_s", "time_sources", "png_sha256"))):
        raise ValueError("Invalid frame schedule.")
    for i, sha in zip(frames, info["png_sha256"], strict=True):
        image = folder / f"{i:04}.png"
        if image.is_symlink() or digest(image) != sha:
            raise ValueError(f"Blind frame {i} changed.")
    return info


def check(info, marks, partial=False):
    if not set(marks) <= set(info["frames"]) or not partial and set(marks) != set(info["frames"]):
        raise ValueError("Complete all assigned frames before exporting.")
    for i, (status, center, pivot) in marks.items():
        if status == "visible":
            if not center or not pivot or center == pivot:
                raise ValueError(f"Frame {i} needs independent center and pivot.")
            for x, y in (center, pivot):
                if not (0 <= x < info["width"] and 0 <= y < info["height"]):
                    raise ValueError(f"Coordinates outside frame {i}.")
        elif status not in ("occluded", "ambiguous") or center or pivot:
            raise ValueError("Occluded and ambiguous observations require blank coordinates.")


def save_labels(path, info, who, marks):
    identifier(who)
    check(info, marks)
    rows = []
    for k, i in enumerate(info["frames"]):
        state, center, pivot = marks[i]
        values = (who, info["sha256"], i, info["times_s"][k], info["time_sources"][k],
                  state, *(center or ("", "")), *(pivot or ("", "")))
        rows.append(dict(zip(FIELDS, values, strict=True)))
    with artifact_stage(path, directory=False) as stage:
        write_csv(stage, rows)


def read_labels(path, info, who):
    if path.stat().st_size > 8 * 1024**2 or path.is_symlink():
        raise ValueError("Use a bounded local annotation CSV.")
    marks = {}
    with path.open(encoding="utf-8-sig", newline="") as stream:
        labels = csv.DictReader(stream)
        if tuple(labels.fieldnames or ()) != FIELDS:
            raise ValueError("Unrecognized observer CSV.")
        for k, row in enumerate(labels):
            i = int(row["frame_index"])
            if (None in row or None in row.values() or k >= len(info["frames"]) or info["frames"][k] != i
                    or info["sha256"] != row["video_sha256"] or row["annotator"] != who
                    or info["time_sources"][k] != row["time_source"]
                    or float(row["time_s"]) != info["times_s"][k]):
                raise ValueError("Observer, video, time or frame assignment changed.")

            def point(prefix):
                x, y = row[prefix+"x_px"], row[prefix+"y_px"]
                return (float(x), float(y)) if x or y else None

            marks[i] = row["visibility"], point(""), point("pivot_")
    check(info, marks)
    return marks


class Observer:
    def __init__(self, root, folder: Path, who: str, out: Path):
        import tkinter as tk
        from tkinter import ttk
        self.root, self.folder, self.who, self.out = root, folder, identifier(who), out
        self.info = packet_info(folder)
        self.index = 0
        self.marks = {}
        self.pivot = None
        self.zoom = False
        if out.exists():
            raise ValueError("Choose a fresh output path for each observer.")
        self.draft = out.with_suffix(".draft.json")
        if self.draft.exists():
            draft = json.loads(self.draft.read_text(encoding="utf8"))
            if draft["observer"] != who or draft["packet"] != digest(folder / "packet.json"):
                raise ValueError("Draft corresponds to a different frame packet.")
            self.marks = {int(i): mark for i, mark in draft["marks"].items()}
            check(self.info, self.marks, partial=True)
        root.title(f"PHYSIQ  |  Blind annotation  ·  {who}")
        self.progress = tk.StringVar()
        ttk.Label(root, textvariable=self.progress, padding=8).pack()
        self.canvas = tk.Canvas(root, bg="#141624", highlightthickness=0)
        self.canvas.pack()
        ttk.Label(root, text="Right-click pivot, left-click center. Pivot stays fixed until replaced. "
                             "Use O or A if a center cannot be marked.", padding=6).pack()
        buttons = ttk.Frame(root)
        buttons.pack(pady=5)
        for label, key, action in (
            ("← Previous", "Left", lambda: self.move(-1)),
            ("Next →", "Right", lambda: self.move(1)),
            ("Occluded", "o", lambda: self.mark("occluded")),
            ("Ambiguous", "a", lambda: self.mark("ambiguous")),
            ("Clear mark", "Delete", self.clear),
            ("Zoom", "z", self.toggle_zoom),
            ("Export CSV", "Return", self.export),
        ):
            ttk.Button(buttons, text=label, command=action).pack(side="left", padx=3)
            root.bind("<"+key+">", lambda _, act=action: act())
        self.canvas.bind("<Button-1>", lambda e: self.click(e, False))
        self.canvas.bind("<Button-3>", lambda e: self.click(e, True))
        self.canvas.bind("<Motion>", self.motion)
        self.offset = (0, 0)
        self.move(0)

    def move(self, delta):
        self.index = max(0, min(self.index+delta, len(self.info["frames"])-1))
        i = self.info["frames"][self.index]
        self.frame = cv2.imdecode(np.frombuffer((self.folder/f"{i:04}.png").read_bytes(), np.uint8),
                                  cv2.IMREAD_COLOR)
        if self.frame is None or self.frame.shape[:2] != (self.info["height"], self.info["width"]):
            raise ValueError("Unusable blind frame.")
        self.zoom = False
        self.offset = (0, 0)
        self.draw()

    def motion(self, event):
        self.cursor = event.x, event.y

    def toggle_zoom(self):
        self.zoom = not self.zoom
        if self.zoom:
            x, y = getattr(self, "cursor", (self.w//2, self.h//2))
            self.offset = (min(self.w*3, max(0, 4*x-self.w//2)), min(self.h*3, max(0, 4*y-self.h//2)))
        else:
            self.offset = (0, 0)
        self.draw()

    def draw(self):
        import tkinter as tk
        h, w = self.frame.shape[:2]
        scale = min(2, (self.root.winfo_screenwidth()-120)/w, (self.root.winfo_screenheight()-240)/h)
        self.w, self.h = max(1, round(w*scale)), max(1, round(h*scale))
        z = 4 if self.zoom else 1
        self.sx, self.sy = self.w*z/w, self.h*z/h
        ox, oy = self.offset
        transform = np.array([[self.sx, 0, (self.sx-1)/2-ox], [0, self.sy, (self.sy-1)/2-oy]])
        image = cv2.warpAffine(self.frame, transform, (self.w, self.h))
        self.photo = tk.PhotoImage(data=cv2.imencode(".png", image)[1].tobytes(), master=self.root)
        c = self.canvas
        c.configure(width=self.w, height=self.h)
        c.delete("all")
        c.create_image(0, 0, anchor="nw", image=self.photo)
        i = self.info["frames"][self.index]
        status, center, pivot = self.marks.get(i, ("unmarked", None, None))
        for point, color in ((pivot or self.pivot, "#68f5c2"), (center, "#ffbb51")):
            if point:
                x, y = (point[0]+.5)*self.sx-ox, (point[1]+.5)*self.sy-oy
                c.create_line(x-9, y, x+9, y, fill=color)
                c.create_line(x, y-9, x, y+9, fill=color)
        self.progress.set(f"Frame {i}    {self.info['times_s'][self.index]:.4f} s    {status}    "
                          f"{len(self.marks)} / {len(self.info['frames'])} labeled    {z}×")

    def click(self, event, pivot):
        x = min(self.info["width"]-1, max(0, (event.x+self.offset[0]+.5)/self.sx-.5))
        y = min(self.info["height"]-1, max(0, (event.y+self.offset[1]+.5)/self.sy-.5))
        i = self.info["frames"][self.index]
        if pivot:
            self.pivot = (x, y)
            if self.marks.get(i, [None])[0] == "visible":
                self.mark("visible", self.marks[i][1])
            else:
                self.draw()
        elif self.pivot is not None:
            self.mark("visible", (x, y))
        else:
            self.progress.set("Right-click the pivot before marking a visible center.")

    def clear(self):
        self.marks.pop(self.info["frames"][self.index], None)
        self.checkpoint()

    def mark(self, status, center=None):
        i = self.info["frames"][self.index]
        if center and math.dist(self.pivot, center) == 0:
            self.progress.set("Center and pivot must differ.")
            return
        self.marks[i] = status, center, self.pivot if center else None
        self.checkpoint()

    def checkpoint(self):
        self.out.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.draft.with_suffix(".tmp")
        with tmp.open("x", encoding="utf8") as stream:
            json.dump(dict(packet=digest(self.folder / "packet.json"), observer=self.who,
                           marks=self.marks), stream, allow_nan=False)
        tmp.replace(self.draft)
        self.draw()

    def export(self):
        try:
            save_labels(self.out, self.info, self.who, self.marks)
        except (OSError, ValueError) as exc:
            self.progress.set(str(exc))
        else:
            self.root.destroy()
