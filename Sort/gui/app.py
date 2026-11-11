"""
app.py — Modern, animated GUI for BusLine Sort and Pointer Mechanics Visualizer.
Features:
  - Smooth 60FPS card-swap animation (curved path easing)
  - Dedicated Contiguous Physical Memory Strip with pointer arrows at the bottom
  - Rounded cards with large modern typography and colored stat pills
  - Step-by-step playback with Play/Pause, Speed control, and full manual navigation
  - 100% self-contained using Python's standard tkinter (no external pip dependencies needed)
"""

import tkinter as tk
from tkinter import ttk, messagebox
import random
import math
import sys
import os

# Allow running from Sort/gui/ directory directly
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from stepper import BusLineData, bubble_sort_steps, quick_sort_steps
import c_bridge

# ---------------------------------------------------------------------------
# Modern Sleek Palette (Dark Slate & Neon Accents)
# ---------------------------------------------------------------------------
BG_DARK        = "#0f111a"   # Deep slate background
SURFACE        = "#181a27"   # Panel & card surface
SURFACE_LIGHT  = "#23263a"   # Card hover / elevated surface
BORDER_COLOR   = "#2f334d"   # Subtle card borders
BORDER_ACTIVE  = "#4c527a"   # Active borders

TEXT_PRIMARY   = "#f8fafc"   # High-contrast white
TEXT_MUTED     = "#94a3b8"   # Secondary slate
TEXT_DIM       = "#64748b"   # Tertiary / addresses

ACCENT_BLUE    = "#38bdf8"   # Cyan / i pointer
ACCENT_PURPLE  = "#a855f7"   # Purple / j pointer
ACCENT_GREEN   = "#10b981"   # Emerald / start & match
ACCENT_PINK    = "#ec4899"   # Pink / end pointer
ACCENT_ORANGE  = "#f59e0b"   # Amber / pivot
ACCENT_RED     = "#f43f5e"   # Rose / swap highlight
ACCENT_INDIGO  = "#6366f1"   # Primary brand / Run button

POINTER_COLORS = {
    "start":       ACCENT_GREEN,
    "end":         ACCENT_PINK,
    "i":           ACCENT_BLUE,
    "j":           ACCENT_PURPLE,
    "j (i)":       ACCENT_PURPLE,
    "j+1":         "#c084fc",
    "left":        ACCENT_PURPLE,
    "right":       "#c084fc",
    "pivot":       ACCENT_ORANGE,
}

# Typography presets (macOS friendly)
FONT_FAMILY = "Helvetica Neue"
FONT_MONO   = "Menlo"

# ---------------------------------------------------------------------------
# Drawing Helper: Anti-aliased Smooth Rounded Rectangle
# ---------------------------------------------------------------------------
def draw_rounded_rect(canvas, x1, y1, x2, y2, r=16, **kwargs):
    """Draw a smooth rounded rectangle on a Tkinter canvas using a polygon arc."""
    points = [
        x1 + r, y1,
        x2 - r, y1,
        x2,     y1,
        x2,     y1 + r,
        x2,     y2 - r,
        x2,     y2,
        x2 - r, y2,
        x1 + r, y2,
        x1,     y2,
        x1,     y2 - r,
        x1,     y1 + r,
        x1,     y1,
    ]
    return canvas.create_polygon(points, smooth=True, **kwargs)


# ---------------------------------------------------------------------------
# Add / Edit Bus Line Dialog
# ---------------------------------------------------------------------------
class AddDialog(tk.Toplevel):
    def __init__(self, parent, existing=None):
        super().__init__(parent)
        self.title("Add Bus Line" if existing is None else "Edit Bus Line")
        self.configure(bg=BG_DARK)
        self.resizable(False, False)
        self.result = None

        fields = [
            ("Line Name (e.g. 'Line480')", "name", "str"),
            ("Distance (km)",              "distance", "int"),
            ("Duration (minutes)",         "duration", "int"),
            ("Frequency (per hour)",       "frequency", "int"),
        ]
        self._entries = {}

        header = tk.Label(self, text="Bus Line Details", bg=BG_DARK, fg=TEXT_PRIMARY,
                          font=(FONT_FAMILY, 15, "bold"))
        header.grid(row=0, column=0, columnspan=2, padx=20, pady=(16, 12), sticky="w")

        for row_idx, (label, key, _) in enumerate(fields, start=1):
            lbl = tk.Label(self, text=label, bg=BG_DARK, fg=TEXT_MUTED,
                           font=(FONT_FAMILY, 12))
            lbl.grid(row=row_idx, column=0, padx=20, pady=6, sticky="w")

            ent = tk.Entry(self, bg=SURFACE_LIGHT, fg=TEXT_PRIMARY,
                           insertbackground=TEXT_PRIMARY, relief="flat",
                           highlightthickness=1, highlightbackground=BORDER_COLOR,
                           highlightcolor=ACCENT_INDIGO, font=(FONT_FAMILY, 12), width=22)
            if existing is not None:
                ent.insert(0, str(getattr(existing, key)))
            ent.grid(row=row_idx, column=1, padx=20, pady=6)
            self._entries[key] = ent

        btn_box = tk.Frame(self, bg=BG_DARK)
        btn_box.grid(row=len(fields) + 1, column=0, columnspan=2, pady=(16, 16))

        ok_btn = tk.Button(btn_box, text="Save Line", bg=ACCENT_INDIGO, fg=TEXT_PRIMARY,
                           activebackground="#4f46e5", activeforeground=TEXT_PRIMARY,
                           relief="flat", padx=20, pady=6, font=(FONT_FAMILY, 12, "bold"),
                           cursor="hand2", command=self._on_ok)
        ok_btn.pack(side="left", padx=8)

        cancel_btn = tk.Button(btn_box, text="Cancel", bg=SURFACE_LIGHT, fg=TEXT_MUTED,
                               activebackground=BORDER_ACTIVE, activeforeground=TEXT_PRIMARY,
                               relief="flat", padx=16, pady=6, font=(FONT_FAMILY, 12),
                               cursor="hand2", command=self.destroy)
        cancel_btn.pack(side="left", padx=8)

        self.grab_set()
        self._entries["name"].focus_set()
        self.transient(parent)

    def _on_ok(self):
        name = self._entries["name"].get().strip()[:20]
        if not name:
            messagebox.showwarning("Input Error", "Line name cannot be empty.", parent=self)
            return
        try:
            dist = int(self._entries["distance"].get())
            dur  = int(self._entries["duration"].get())
            freq = int(self._entries["frequency"].get())
        except ValueError:
            messagebox.showwarning("Input Error", "Distance, Duration, and Frequency must be valid integers.", parent=self)
            return

        self.result = BusLineData(name=name, distance=dist, duration=dur, frequency=freq)
        self.destroy()


# ---------------------------------------------------------------------------
# Main Application
# ---------------------------------------------------------------------------
class App:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("BusLine Sort & Pointer Mechanics Visualizer")
        self.root.configure(bg=BG_DARK)
        self.root.geometry("1240x840")
        self.root.minsize(1050, 720)

        self._steps = []
        self._current_step = 0
        self._playing = False
        self._after_id = None
        self._animating = False

        # Card geometry inside Visual Canvas
        self.CARD_W = 440
        self.CARD_H = 74
        self.CARD_GAP = 14
        self.CARD_X = 140

        self._setup_styles()
        self._build_ui()

    # ------------------------------------------------------------------
    # UI Styling
    # ------------------------------------------------------------------
    def _setup_styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")

        style.configure("Dark.TFrame", background=BG_DARK)
        style.configure("Panel.TFrame", background=SURFACE)

        style.configure("Dark.Treeview",
                        background=SURFACE, foreground=TEXT_PRIMARY,
                        fieldbackground=SURFACE,
                        rowheight=28, font=(FONT_FAMILY, 11))
        style.configure("Dark.Treeview.Heading",
                        background=SURFACE_LIGHT, foreground=TEXT_MUTED,
                        font=(FONT_FAMILY, 11, "bold"))
        style.map("Dark.Treeview",
                  background=[("selected", ACCENT_INDIGO)],
                  foreground=[("selected", TEXT_PRIMARY)])

        style.configure("Vertical.TScrollbar",
                        background=BORDER_COLOR, troughcolor=SURFACE,
                        arrowcolor=TEXT_MUTED)
        style.configure("Horizontal.TScale",
                        background=SURFACE, troughcolor=BORDER_COLOR,
                        sliderthickness=16)

    # ------------------------------------------------------------------
    # Layout Builder
    # ------------------------------------------------------------------
    def _build_ui(self):
        # Top Header Bar
        self._build_header()

        # Body Container (Left Input + Right Visualizer)
        body = tk.Frame(self.root, bg=BG_DARK)
        body.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        # Left Panel (Fixed Width: 320px)
        self._left = tk.Frame(body, bg=SURFACE, highlightthickness=1,
                              highlightbackground=BORDER_COLOR, width=320)
        self._left.pack(side="left", fill="y", padx=(0, 12))
        self._left.pack_propagate(False)
        self._build_input_panel()

        # Right Area (Visualizer + Memory Bar)
        self._right = tk.Frame(body, bg=BG_DARK)
        self._right.pack(side="left", fill="both", expand=True)
        self._build_visual_area()

        # Bottom Floating Playback Controller
        self._build_controls()

    # ------------------------------------------------------------------
    # Header Bar
    # ------------------------------------------------------------------
    def _build_header(self):
        header = tk.Frame(self.root, bg=BG_DARK, height=54)
        header.pack(fill="x", padx=20, pady=(10, 8))

        title_lbl = tk.Label(header, text="🚌 BusLine Memory & Pointer Visualizer",
                             bg=BG_DARK, fg=TEXT_PRIMARY, font=(FONT_FAMILY, 18, "bold"))
        title_lbl.pack(side="left", pady=4)

        sub_lbl = tk.Label(header, text="Simulating Contiguous C Structs & Pointer Arithmetic",
                           bg=BG_DARK, fg=TEXT_DIM, font=(FONT_FAMILY, 12))
        sub_lbl.pack(side="left", padx=14, pady=(6, 0))

    # ------------------------------------------------------------------
    # Left Input Panel
    # ------------------------------------------------------------------
    def _build_input_panel(self):
        p = self._left

        title = tk.Label(p, text="Bus Lines", bg=SURFACE, fg=TEXT_PRIMARY,
                         font=(FONT_FAMILY, 14, "bold"))
        title.pack(anchor="w", padx=16, pady=(16, 6))

        # Treeview list
        tv_frame = tk.Frame(p, bg=SURFACE)
        tv_frame.pack(fill="x", padx=12, pady=4)

        vsb = ttk.Scrollbar(tv_frame, orient="vertical")
        vsb.pack(side="right", fill="y")

        self._tv = ttk.Treeview(tv_frame, columns=("name", "dist", "dur"),
                                show="headings", style="Dark.Treeview",
                                yscrollcommand=vsb.set, height=6)
        vsb.configure(command=self._tv.yview)

        for col, hdr, w in [("name", "Line", 110), ("dist", "Dist", 65), ("dur", "Dur", 65)]:
            self._tv.heading(col, text=hdr)
            self._tv.column(col, width=w, anchor="center")
        self._tv.pack(fill="x")

        # Action Buttons
        btn_box1 = tk.Frame(p, bg=SURFACE)
        btn_box1.pack(fill="x", padx=12, pady=(8, 4))
        self._mk_button(btn_box1, "＋ Add", self._on_add, bg=SURFACE_LIGHT).pack(side="left", expand=True, fill="x", padx=2)
        self._mk_button(btn_box1, "✎ Edit", self._on_edit, bg=SURFACE_LIGHT).pack(side="left", expand=True, fill="x", padx=2)
        self._mk_button(btn_box1, "✕ Del", self._on_remove, bg=SURFACE_LIGHT).pack(side="left", expand=True, fill="x", padx=2)

        btn_box2 = tk.Frame(p, bg=SURFACE)
        btn_box2.pack(fill="x", padx=12, pady=2)
        self._mk_button(btn_box2, "🎲 Random Sample", self._on_random, bg=SURFACE_LIGHT).pack(side="left", expand=True, fill="x", padx=2)
        self._mk_button(btn_box2, "🗑 Clear", self._on_clear, bg=SURFACE_LIGHT).pack(side="left", padx=2)

        # Separator
        tk.Frame(p, bg=BORDER_COLOR, height=1).pack(fill="x", padx=12, pady=12)

        # Algorithm Choice
        tk.Label(p, text="Algorithm:", bg=SURFACE, fg=TEXT_MUTED,
                 font=(FONT_FAMILY, 12, "bold")).pack(anchor="w", padx=16)
        self._algo = tk.StringVar(value="bubble")

        algo_frame = tk.Frame(p, bg=SURFACE)
        algo_frame.pack(fill="x", padx=16, pady=4)

        for val, lbl in [("bubble", "Bubble Sort (Recursion)"), ("quick", "Quick Sort (Partition)")]:
            rb = tk.Radiobutton(algo_frame, text=lbl, variable=self._algo, value=val,
                                bg=SURFACE, fg=TEXT_PRIMARY, selectcolor=SURFACE_LIGHT,
                                activebackground=SURFACE, activeforeground=TEXT_PRIMARY,
                                font=(FONT_FAMILY, 11), command=self._on_algo_changed)
            rb.pack(anchor="w", pady=2)

        # Separator
        tk.Frame(p, bg=BORDER_COLOR, height=1).pack(fill="x", padx=12, pady=10)

        # Sort Criteria Choice
        tk.Label(p, text="Sort Attribute:", bg=SURFACE, fg=TEXT_MUTED,
                 font=(FONT_FAMILY, 12, "bold")).pack(anchor="w", padx=16)
        self._sort_field = tk.StringVar(value="name")
        self._field_radios = {}

        crit_frame = tk.Frame(p, bg=SURFACE)
        crit_frame.pack(fill="x", padx=16, pady=4)

        for val, lbl in [("name", "Name (Alphabetical)"),
                         ("distance", "Distance"),
                         ("duration", "Duration"),
                         ("frequency", "Frequency")]:
            rb = tk.Radiobutton(crit_frame, text=lbl, variable=self._sort_field, value=val,
                                bg=SURFACE, fg=TEXT_PRIMARY, selectcolor=SURFACE_LIGHT,
                                activebackground=SURFACE, activeforeground=TEXT_PRIMARY,
                                font=(FONT_FAMILY, 11))
            rb.pack(anchor="w", pady=2)
            self._field_radios[val] = rb

        # Run Action Button
        tk.Frame(p, bg=BORDER_COLOR, height=1).pack(fill="x", padx=12, pady=12)

        self._run_btn = tk.Button(p, text="▶  START SORTING", bg=ACCENT_INDIGO, fg=TEXT_PRIMARY,
                                  activebackground="#4f46e5", activeforeground=TEXT_PRIMARY,
                                  relief="flat", font=(FONT_FAMILY, 13, "bold"),
                                  cursor="hand2", padx=12, pady=10, command=self._on_run_sort)
        self._run_btn.pack(fill="x", padx=16, pady=4)

        # C Validation Status
        self._c_status = tk.Label(p, text="", bg=SURFACE, fg=TEXT_DIM,
                                  font=(FONT_FAMILY, 10), wraplength=280, justify="left")
        self._c_status.pack(fill="x", padx=16, pady=(4, 12))

        # Seed with initial default data
        self._on_random()
        self._on_algo_changed()

    def _mk_button(self, parent, text, cmd, bg=SURFACE_LIGHT, fg=TEXT_PRIMARY):
        return tk.Button(parent, text=text, command=cmd, bg=bg, fg=fg,
                         activebackground=BORDER_ACTIVE, activeforeground=TEXT_PRIMARY,
                         relief="flat", padx=10, pady=4, font=(FONT_FAMILY, 11),
                         cursor="hand2")

    # ------------------------------------------------------------------
    # Right Visual Area (Step Banner + Card Canvas + Memory Bar)
    # ------------------------------------------------------------------
    def _build_visual_area(self):
        r = self._right

        # 1. Step Banner
        self._desc_banner = tk.Frame(r, bg=SURFACE, highlightthickness=1,
                                     highlightbackground=BORDER_COLOR)
        self._desc_banner.pack(fill="x", pady=(0, 10))

        self._step_badge = tk.Label(self._desc_banner, text="READY", bg=ACCENT_INDIGO,
                                    fg=TEXT_PRIMARY, font=(FONT_FAMILY, 10, "bold"),
                                    padx=8, pady=3)
        self._step_badge.pack(side="left", padx=12, pady=10)

        self._desc_text = tk.Label(self._desc_banner,
                                   text="Press 'START SORTING' to begin the step-by-step memory simulation.",
                                   bg=SURFACE, fg=TEXT_PRIMARY, font=(FONT_FAMILY, 13),
                                   anchor="w", justify="left")
        self._desc_text.pack(side="left", fill="x", expand=True, padx=8, pady=10)

        # 2. Main Visual Canvas (Contiguous Struct Cards)
        canvas_box = tk.Frame(r, bg=BG_DARK)
        canvas_box.pack(fill="both", expand=True)

        self._card_vsb = ttk.Scrollbar(canvas_box, orient="vertical")
        self._card_vsb.pack(side="right", fill="y")

        self._canvas = tk.Canvas(canvas_box, bg=BG_DARK, bd=0, highlightthickness=0,
                                 yscrollcommand=self._card_vsb.set)
        self._canvas.pack(fill="both", expand=True)
        self._card_vsb.configure(command=self._canvas.yview)

        # 3. Dedicated Physical Memory Strip (סרגל זיכרון)
        mem_container = tk.Frame(r, bg=SURFACE, highlightthickness=1,
                                 highlightbackground=BORDER_COLOR)
        mem_container.pack(fill="x", pady=(10, 0))

        mem_header = tk.Frame(mem_container, bg=SURFACE)
        mem_header.pack(fill="x", padx=14, pady=(8, 2))

        tk.Label(mem_header, text="🧠 Physical RAM Simulation (Contiguous Memory Layout)",
                 bg=SURFACE, fg=TEXT_PRIMARY, font=(FONT_FAMILY, 12, "bold")).pack(side="left")
        tk.Label(mem_header, text="Each BusLine = 64 Bytes (0x40)  |  Pointer +1 advances by sizeof(BusLine)",
                 bg=SURFACE, fg=TEXT_MUTED, font=(FONT_MONO, 10)).pack(side="right")

        self._mem_canvas = tk.Canvas(mem_container, bg=SURFACE, height=88,
                                     bd=0, highlightthickness=0)
        self._mem_canvas.pack(fill="x", padx=12, pady=(4, 10))

    # ------------------------------------------------------------------
    # Bottom Controls Bar
    # ------------------------------------------------------------------
    def _build_controls(self):
        ctrl = tk.Frame(self.root, bg=SURFACE, highlightthickness=1,
                        highlightbackground=BORDER_COLOR)
        ctrl.pack(fill="x", padx=16, pady=(0, 14))

        # Navigation buttons
        nav_box = tk.Frame(ctrl, bg=SURFACE)
        nav_box.pack(side="left", padx=14, pady=10)

        self._btn_reset = self._mk_button(nav_box, "◀◀ Reset", self._on_reset)
        self._btn_reset.pack(side="left", padx=3)

        self._btn_back  = self._mk_button(nav_box, "◀ Prev", self._on_step_back)
        self._btn_back.pack(side="left", padx=3)

        self._btn_play  = tk.Button(nav_box, text="▶ Play", bg=ACCENT_INDIGO, fg=TEXT_PRIMARY,
                                    activebackground="#4f46e5", activeforeground=TEXT_PRIMARY,
                                    relief="flat", font=(FONT_FAMILY, 12, "bold"),
                                    padx=18, pady=4, cursor="hand2", command=self._on_play_pause)
        self._btn_play.pack(side="left", padx=6)

        self._btn_next  = self._mk_button(nav_box, "Next ▶", self._on_step_fwd)
        self._btn_next.pack(side="left", padx=3)

        self._btn_end   = self._mk_button(nav_box, "Finish ▶▶|", self._on_end)
        self._btn_end.pack(side="left", padx=3)

        # Speed Slider
        spd_box = tk.Frame(ctrl, bg=SURFACE)
        spd_box.pack(side="left", padx=24)

        tk.Label(spd_box, text="Speed:", bg=SURFACE, fg=TEXT_MUTED,
                 font=(FONT_FAMILY, 11)).pack(side="left", padx=4)

        self._speed_var = tk.IntVar(value=600)
        self._speed_slider = ttk.Scale(spd_box, from_=100, to=1500, orient="horizontal",
                                       variable=self._speed_var, length=150)
        self._speed_slider.pack(side="left", padx=6)

        self._speed_lbl = tk.Label(spd_box, text="600 ms", bg=SURFACE, fg=TEXT_DIM,
                                   font=(FONT_MONO, 10))
        self._speed_lbl.pack(side="left", padx=4)
        self._speed_slider.configure(command=lambda _: self._speed_lbl.configure(text=f"{self._speed_var.get()} ms"))

        # Step Counter
        self._counter_lbl = tk.Label(ctrl, text="Step 0 / 0", bg=SURFACE, fg=ACCENT_BLUE,
                                     font=(FONT_FAMILY, 13, "bold"))
        self._counter_lbl.pack(side="right", padx=20)

        self._set_controls_state("disabled")

    def _set_controls_state(self, state):
        for btn in [self._btn_reset, self._btn_back, self._btn_play,
                    self._btn_next, self._btn_end]:
            btn.configure(state=state)

    # ------------------------------------------------------------------
    # Left Panel Event Handlers
    # ------------------------------------------------------------------
    def _on_add(self):
        dlg = AddDialog(self.root)
        self.root.wait_window(dlg)
        if dlg.result:
            ln = dlg.result
            self._tv.insert("", "end", values=(ln.name, ln.distance, ln.duration, ln.frequency))

    def _on_edit(self):
        sel = self._tv.selection()
        if not sel:
            return
        iid = sel[0]
        vals = self._tv.item(iid, "values")
        existing = BusLineData(str(vals[0]), int(vals[1]), int(vals[2]), 0)
        dlg = AddDialog(self.root, existing=existing)
        self.root.wait_window(dlg)
        if dlg.result:
            ln = dlg.result
            self._tv.item(iid, values=(ln.name, ln.distance, ln.duration, ln.frequency))

    def _on_remove(self):
        for iid in self._tv.selection():
            self._tv.delete(iid)

    def _on_random(self):
        self._tv.delete(*self._tv.get_children())
        sample_names = ["Line480", "Line100", "Line25", "Line68", "Line19", "Line7"]
        random.shuffle(sample_names)
        count = random.randint(4, 6)
        for name in sample_names[:count]:
            self._tv.insert("", "end", values=(
                name,
                random.randint(5, 50),
                random.randint(15, 90),
                random.randint(1, 15)
            ))

    def _on_clear(self):
        self._tv.delete(*self._tv.get_children())
        self._steps = []
        self._canvas.delete("all")
        self._mem_canvas.delete("all")
        self._desc_text.configure(text="Add bus lines and click 'START SORTING'.")
        self._step_badge.configure(text="CLEARED", bg=TEXT_DIM)
        self._set_controls_state("disabled")

    def _on_algo_changed(self):
        algo = self._algo.get()
        name_rb = self._field_radios.get("name")
        if name_rb:
            if algo == "quick":
                name_rb.configure(state="disabled")
                if self._sort_field.get() == "name":
                    self._sort_field.set("distance")
            else:
                name_rb.configure(state="normal")

    def _get_input_lines(self):
        lines = []
        for iid in self._tv.get_children():
            v = self._tv.item(iid, "values")
            lines.append(BusLineData(
                name=str(v[0]),
                distance=int(v[1]),
                duration=int(v[2]),
                frequency=int(v[3]) if len(v) > 3 else 1
            ))
        return lines

    # ------------------------------------------------------------------
    # Run Sorting Action
    # ------------------------------------------------------------------
    def _on_run_sort(self):
        lines = self._get_input_lines()
        if not lines:
            messagebox.showwarning("No Data", "Please add at least 2 bus lines first.")
            return

        algo = self._algo.get()
        field = self._sort_field.get()

        if algo == "bubble":
            self._steps = bubble_sort_steps(lines)
            # Run C library for validation
            c_sorted = c_bridge.run_bubble_sort(lines)
            py_sorted = self._steps[-1].array
            match = [l.name for l in c_sorted] == [l.name for l in py_sorted]
            self._c_status.configure(
                text=f"C ctypes verification: {'✓ MATCHES' if match else '✗ MISMATCH'}",
                fg=ACCENT_GREEN if match else ACCENT_RED
            )
        else:
            self._steps = quick_sort_steps(lines, field)
            c_sorted = c_bridge.run_quick_sort(lines, field)
            py_sorted = self._steps[-1].array
            match = [getattr(l, field) for l in c_sorted] == [getattr(l, field) for l in py_sorted]
            self._c_status.configure(
                text=f"C ctypes verification: {'✓ MATCHES' if match else '✗ MISMATCH'}",
                fg=ACCENT_GREEN if match else ACCENT_RED
            )

        self._current_step = 0
        self._set_controls_state("normal")
        self._render_current_step()

    # ------------------------------------------------------------------
    # Step Playback Engine
    # ------------------------------------------------------------------
    def _on_play_pause(self):
        if not self._steps:
            return
        self._playing = not self._playing
        if self._playing:
            self._btn_play.configure(text="⏸ Pause", bg=ACCENT_ORANGE)
            self._run_auto_play()
        else:
            self._btn_play.configure(text="▶ Play", bg=ACCENT_INDIGO)
            if self._after_id:
                self.root.after_cancel(self._after_id)
                self._after_id = None

    def _run_auto_play(self):
        if not self._playing:
            return
        if self._current_step < len(self._steps) - 1:
            self._step_to(self._current_step + 1, animate=True)
            delay = self._speed_var.get()
            self._after_id = self.root.after(delay, self._run_auto_play)
        else:
            self._playing = False
            self._btn_play.configure(text="▶ Play", bg=ACCENT_INDIGO)

    def _on_step_fwd(self):
        if self._steps and self._current_step < len(self._steps) - 1:
            self._step_to(self._current_step + 1, animate=True)

    def _on_step_back(self):
        if self._steps and self._current_step > 0:
            self._step_to(self._current_step - 1, animate=False)

    def _on_reset(self):
        if self._steps:
            self._step_to(0, animate=False)

    def _on_end(self):
        if self._steps:
            self._step_to(len(self._steps) - 1, animate=False)

    def _step_to(self, target_idx, animate=True):
        if self._animating:
            return
        prev_step = self._steps[self._current_step]
        self._current_step = target_idx
        next_step = self._steps[target_idx]

        # Trigger smooth card swap animation if this step is a swap
        if animate and next_step.highlight and len(next_step.highlight) == 2:
            idx1, idx2 = sorted(list(next_step.highlight))
            self._animate_swap(prev_step, next_step, idx1, idx2)
        else:
            self._render_current_step()

    # ------------------------------------------------------------------
    # Smooth 60FPS Swap Animation (Curved Ease-in-out)
    # ------------------------------------------------------------------
    def _animate_swap(self, prev_step, next_step, idx1, idx2):
        self._animating = True
        total_frames = 14
        frame_interval = 16  # ~60 fps

        y1_orig = self.CARD_GAP + idx1 * (self.CARD_H + self.CARD_GAP)
        y2_orig = self.CARD_GAP + idx2 * (self.CARD_H + self.CARD_GAP)

        def _step_frame(frame):
            if frame > total_frames:
                self._animating = False
                self._render_current_step()
                return

            t = frame / total_frames
            # Ease in-out formula: 3t^2 - 2t^3
            ease = 3 * (t ** 2) - 2 * (t ** 3)
            # Lateral bulge for smooth bypass curve
            bulge = math.sin(t * math.pi) * 36

            y1 = y1_orig + (y2_orig - y1_orig) * ease
            x1 = self.CARD_X + bulge

            y2 = y2_orig + (y1_orig - y2_orig) * ease
            x2 = self.CARD_X - bulge

            self._draw_interpolated_cards(next_step, {idx1: (x1, y1), idx2: (x2, y2)})
            self.root.after(frame_interval, lambda: _step_frame(frame + 1))

        _step_frame(0)

    # ------------------------------------------------------------------
    # Renderers
    # ------------------------------------------------------------------
    def _render_current_step(self):
        if not self._steps:
            return
        step = self._steps[self._current_step]
        total = len(self._steps)

        # Update counter & text
        self._counter_lbl.configure(text=f"Step {self._current_step + 1} / {total}")
        self._desc_text.configure(text=step.description)

        # Update status badge
        if step.highlight:
            self._step_badge.configure(text="SWAP", bg=ACCENT_RED)
        elif step.pivot_idx != -1:
            self._step_badge.configure(text="PARTITION", bg=ACCENT_ORANGE)
        elif self._current_step == total - 1:
            self._step_badge.configure(text="SORTED", bg=ACCENT_GREEN)
        else:
            self._step_badge.configure(text="COMPARING", bg=ACCENT_INDIGO)

        # Render Canvas Elements
        self._draw_cards(step)
        self._draw_memory_strip(step)

    # ------------------------------------------------------------------
    # Render Cards
    # ------------------------------------------------------------------
    def _draw_cards(self, step):
        self._draw_interpolated_cards(step, {})

    def _draw_interpolated_cards(self, step, positions):
        canvas = self._canvas
        canvas.delete("all")

        n = len(step.array)
        total_h = n * (self.CARD_H + self.CARD_GAP) + self.CARD_GAP + 20
        canvas.configure(scrollregion=(0, 0, 700, total_h))

        # Pointer lookup: index -> list of (pointer_name, color)
        ptr_map = {}
        for pname, pidx in step.pointers.items():
            col = POINTER_COLORS.get(pname, ACCENT_BLUE)
            ptr_map.setdefault(pidx, []).append((pname, col))

        for idx, line in enumerate(step.array):
            if idx in positions:
                cx, cy = positions[idx]
            else:
                cx = self.CARD_X
                cy = self.CARD_GAP + idx * (self.CARD_H + self.CARD_GAP)

            is_swap  = (idx in step.highlight)
            is_pivot = (idx == step.pivot_idx)

            # Border coloring
            if is_swap:
                card_bg = "#2a1520"
                border_c = ACCENT_RED
                border_w = 3
            elif is_pivot:
                card_bg = "#2a2215"
                border_c = ACCENT_ORANGE
                border_w = 3
            else:
                card_bg = SURFACE
                border_c = BORDER_COLOR
                border_w = 1

            # Simulated Memory Address on the left
            sim_addr = f"0x{0x1000 + idx * 0x40:04X}"
            canvas.create_text(self.CARD_X - 44, cy + self.CARD_H / 2,
                               text=sim_addr, fill=TEXT_DIM,
                               font=(FONT_MONO, 11, "bold"), anchor="e")

            # Link connector dot
            canvas.create_oval(self.CARD_X - 16, cy + self.CARD_H / 2 - 3,
                               self.CARD_X - 10, cy + self.CARD_H / 2 + 3,
                               fill=BORDER_ACTIVE, outline="")

            # Smooth Rounded Card Body
            draw_rounded_rect(canvas, cx, cy, cx + self.CARD_W, cy + self.CARD_H,
                              r=14, fill=card_bg, outline=border_c, width=border_w)

            # Card Header: Bus Line Name
            canvas.create_text(cx + 18, cy + 24, text=line.name, fill=TEXT_PRIMARY,
                               font=(FONT_FAMILY, 15, "bold"), anchor="w")

            # Index Badge in top-right
            canvas.create_text(cx + self.CARD_W - 16, cy + 20, text=f"[{idx}]",
                               fill=TEXT_DIM, font=(FONT_MONO, 10), anchor="e")

            # Stat Badges (Pills)
            pills = [
                (f"Dist: {line.distance} km", ACCENT_BLUE),
                (f"Dur: {line.duration} m",   ACCENT_PURPLE),
                (f"Freq: {line.frequency}/h", TEXT_MUTED),
            ]
            px = cx + 18
            py = cy + 50
            for p_text, p_col in pills:
                canvas.create_text(px, py, text=p_text, fill=p_col,
                                   font=(FONT_FAMILY, 11), anchor="w")
                px += 105

            # Active Pointer Labels with arrows on the right
            if idx in ptr_map:
                ptr_y = cy + self.CARD_H / 2
                ptr_x = cx + self.CARD_W + 16
                pointers = ptr_map[idx]
                offset_y = -(len(pointers) - 1) * 11
                for pname, pcol in pointers:
                    canvas.create_text(ptr_x, ptr_y + offset_y,
                                       text=f"← {pname}", fill=pcol,
                                       font=(FONT_FAMILY, 12, "bold"), anchor="w")
                    offset_y += 22

    # ------------------------------------------------------------------
    # Dedicated Contiguous Physical RAM Memory Strip
    # ------------------------------------------------------------------
    def _draw_memory_strip(self, step):
        mc = self._mem_canvas
        mc.delete("all")

        n = len(step.array)
        if n == 0:
            return

        canvas_w = mc.winfo_width() or 800
        block_w = min(110, (canvas_w - 40) // n)
        start_x = (canvas_w - (n * block_w)) // 2

        # Pointers mapped to indices
        ptr_map = {}
        for pname, pidx in step.pointers.items():
            col = POINTER_COLORS.get(pname, ACCENT_BLUE)
            ptr_map.setdefault(pidx, []).append((pname, col))

        cell_y = 42
        cell_h = 32

        for i in range(n):
            bx = start_x + i * block_w
            is_swap  = (i in step.highlight)
            is_pivot = (i == step.pivot_idx)

            if is_swap:
                fill_c = "#4c0519"
                outline_c = ACCENT_RED
            elif is_pivot:
                fill_c = "#451a03"
                outline_c = ACCENT_ORANGE
            else:
                fill_c = SURFACE_LIGHT
                outline_c = BORDER_ACTIVE

            # Memory Block
            mc.create_rectangle(bx, cell_y, bx + block_w, cell_y + cell_h,
                                fill=fill_c, outline=outline_c, width=1)

            # Struct Name / Index
            mc.create_text(bx + block_w / 2, cell_y + 11,
                           text=step.array[i].name[:8], fill=TEXT_PRIMARY,
                           font=(FONT_FAMILY, 9, "bold"))

            # Hex Offset
            mc.create_text(bx + block_w / 2, cell_y + 23,
                           text=f"0x{0x1000 + i * 0x40:04X}", fill=TEXT_DIM,
                           font=(FONT_MONO, 8))

            # Pointer Arrows Pointing Down into Memory Block
            if i in ptr_map:
                p_names = [p[0] for p in ptr_map[i]]
                p_col   = ptr_map[i][0][1]
                ptr_label = " ".join(p_names)
                mc.create_text(bx + block_w / 2, cell_y - 18,
                               text=ptr_label, fill=p_col,
                               font=(FONT_FAMILY, 10, "bold"))
                mc.create_line(bx + block_w / 2, cell_y - 10,
                               bx + block_w / 2, cell_y - 2,
                               arrow="last", fill=p_col, width=2)


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    root.mainloop()
