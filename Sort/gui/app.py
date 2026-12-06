"""
app.py — Modern, animated GUI for BusLine Sort and Pointer Mechanics Visualizer.

Features:
  - Accurate recursive Bubble Sort & Lomuto Quick Sort across ALL 4 BusLine modes
    (Name, Distance, Duration, Frequency), verified against the C library
  - Smooth 60FPS curved card-swap animation (pre-swap → post-swap without snap-back)
  - Custom Canvas-drawn RoundedButton and Mode Selector Pills (crisp dark theme
    on macOS Aqua, Windows, and Linux — zero white-on-white native button issues)
  - Highlighted active-attribute stat pills on every BusLine card & memory strip
  - Contiguous Physical RAM Memory Strip with pointer arrows & range brackets
  - Step-by-step playback with Play/Pause, Speed control, and keyboard shortcuts
"""

import tkinter as tk
from tkinter import ttk, messagebox
import tkinter.font as tkfont
import random
import math
import sys
import os

# Allow running from Sort/gui/ directory directly
_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

from stepper import BusLineData, Step, bubble_sort_steps, quick_sort_steps
import c_bridge

# ---------------------------------------------------------------------------
# Modern Dark Slate Palette & Semantic Accents
# ---------------------------------------------------------------------------
BG_DARK        = "#0b0f19"   # Deep midnight slate background
SURFACE        = "#131926"   # Primary panel & card surface
SURFACE_ALT    = "#171f30"   # Subtle elevated container
SURFACE_LIGHT  = "#1e293b"   # Interactive surface / button fill
SURFACE_HOVER  = "#293548"   # Hover state
BORDER_COLOR   = "#27324a"   # Subtle crisp card borders
BORDER_ACTIVE  = "#3e4f73"   # Elevated borders

TEXT_PRIMARY   = "#f1f5f9"   # High-contrast crisp white-slate
TEXT_MUTED     = "#94a3b8"   # Secondary slate
TEXT_DIM       = "#64748b"   # Tertiary / hex addresses

ACCENT_BLUE    = "#38bdf8"   # Cyan / Distance / i pointer
ACCENT_PURPLE  = "#a855f7"   # Violet / Duration / j pointer
ACCENT_GREEN   = "#10b981"   # Emerald / Sorted / start pointer
ACCENT_PINK    = "#f472b6"   # Rose-pink / Name / end pointer
ACCENT_ORANGE  = "#f59e0b"   # Amber / Frequency / pivot
ACCENT_RED     = "#f43f5e"   # Crimson / Swap highlight
ACCENT_INDIGO  = "#6366f1"   # Primary CTA indigo
ACCENT_INDIGO_HOVER = "#818cf8"
ACCENT_INDIGO_PRESS = "#4f46e5"

MODE_META = {
    "name":      {"label": "Name",      "short": "Aa Name",     "color": ACCENT_PINK,   "bg": "#2b1629"},
    "distance":  {"label": "Distance",  "short": "↔ Distance",  "color": ACCENT_BLUE,   "bg": "#10283c"},
    "duration":  {"label": "Duration",  "short": "⏱ Duration",  "color": ACCENT_PURPLE, "bg": "#24163b"},
    "frequency": {"label": "Frequency", "short": "⚡ Frequency", "color": ACCENT_ORANGE, "bg": "#2d2010"},
}

POINTER_COLORS = {
    "start":  ACCENT_GREEN,
    "end":    ACCENT_PINK,
    "i":      ACCENT_BLUE,
    "j":      ACCENT_PURPLE,
    "j (i)":  ACCENT_PURPLE,
    "j+1":    "#c084fc",
    "left":   ACCENT_PURPLE,
    "right":  "#c084fc",
    "pivot":  ACCENT_ORANGE,
}

# Typography presets (macOS/cross-platform friendly)
FONT_FAMILY = "Helvetica Neue" if sys.platform == "darwin" else "Segoe UI"
FONT_MONO   = "Menlo" if sys.platform == "darwin" else "Consolas"


# ---------------------------------------------------------------------------
# Drawing Helper: True Geometric Rounded Rectangle
# ---------------------------------------------------------------------------
def rounded_rect_points(x1, y1, x2, y2, r=12):
    """Generate polygon points for a geometrically accurate rounded rectangle."""
    w = max(0.0, x2 - x1)
    h = max(0.0, y2 - y1)
    r = max(0.0, min(float(r), w / 2.0, h / 2.0))
    if r < 1.0:
        return [x1, y1, x2, y1, x2, y2, x1, y2]

    pts = []
    steps = 6
    corners = [
        (x2 - r, y1 + r, -math.pi / 2, 0.0),          # top-right
        (x2 - r, y2 - r, 0.0, math.pi / 2),           # bottom-right
        (x1 + r, y2 - r, math.pi / 2, math.pi),       # bottom-left
        (x1 + r, y1 + r, math.pi, 3 * math.pi / 2),   # top-left
    ]
    for cx, cy, a_start, a_end in corners:
        for k in range(steps + 1):
            ang = a_start + (a_end - a_start) * (k / steps)
            pts.append(cx + r * math.cos(ang))
            pts.append(cy + r * math.sin(ang))
    return pts


def draw_rounded_rect(canvas, x1, y1, x2, y2, r=14, **kwargs):
    """Draw a crisp rounded rectangle on a Tkinter canvas."""
    pts = rounded_rect_points(x1, y1, x2, y2, r)
    return canvas.create_polygon(pts, smooth=False, **kwargs)


# ---------------------------------------------------------------------------
# Custom Cross-Platform Rounded Button (immune to macOS Aqua white-button bug)
# ---------------------------------------------------------------------------
class RoundedButton(tk.Canvas):
    def __init__(
        self,
        parent,
        text="",
        command=None,
        bg_color=SURFACE_LIGHT,
        hover_color=SURFACE_HOVER,
        active_color=BORDER_ACTIVE,
        fg_color=TEXT_PRIMARY,
        border_color=BORDER_COLOR,
        disabled_bg="#141925",
        disabled_fg="#475569",
        height=34,
        width=None,
        radius=9,
        font=(FONT_FAMILY, 11, "bold"),
        padx=14,
        parent_bg=SURFACE,
    ):
        self._text = text
        self._command = command
        self._bg_color = bg_color
        self._hover_color = hover_color
        self._active_color = active_color
        self._fg_color = fg_color
        self._border_color = border_color
        self._disabled_bg = disabled_bg
        self._disabled_fg = disabled_fg
        self._radius = radius
        self._font = font
        self._padx = padx
        self._state = "normal"
        self._hovered = False
        self._pressed = False
        self._fixed_width = width

        calc_w = width if width is not None else self._measure_width(text, font, padx)
        super().__init__(
            parent,
            width=calc_w,
            height=height,
            bg=parent_bg,
            bd=0,
            highlightthickness=0,
            cursor="hand2",
        )

        self.bind("<Configure>", lambda _e: self._redraw())
        self.bind("<Enter>", self._on_enter)
        self.bind("<Leave>", self._on_leave)
        self.bind("<ButtonPress-1>", self._on_press)
        self.bind("<ButtonRelease-1>", self._on_release)
        self._redraw()

    @staticmethod
    def _measure_width(text, font, padx):
        try:
            f = tkfont.Font(font=font)
            return max(44, f.measure(text) + 2 * padx)
        except Exception:
            return max(64, len(text) * 8 + 2 * padx)

    def configure(self, **kwargs):
        if "text" in kwargs:
            self._text = kwargs.pop("text")
            if self._fixed_width is None:
                super().configure(width=self._measure_width(self._text, self._font, self._padx))
        if "command" in kwargs:
            self._command = kwargs.pop("command")
        if "bg" in kwargs:
            self._bg_color = kwargs.pop("bg")
        if "bg_color" in kwargs:
            self._bg_color = kwargs.pop("bg_color")
        if "hover_color" in kwargs:
            self._hover_color = kwargs.pop("hover_color")
        if "active_color" in kwargs:
            self._active_color = kwargs.pop("active_color")
        if "fg" in kwargs:
            self._fg_color = kwargs.pop("fg")
        if "fg_color" in kwargs:
            self._fg_color = kwargs.pop("fg_color")
        if "border_color" in kwargs:
            self._border_color = kwargs.pop("border_color")
        if "state" in kwargs:
            self._state = kwargs.pop("state")
            if self._state == "disabled":
                self._hovered = False
                self._pressed = False
                super().configure(cursor="arrow")
            else:
                super().configure(cursor="hand2")
        if kwargs:
            super().configure(**kwargs)
        self._redraw()

    config = configure

    def _on_enter(self, _e):
        if self._state == "normal":
            self._hovered = True
            self._redraw()

    def _on_leave(self, _e):
        self._hovered = False
        self._pressed = False
        self._redraw()

    def _on_press(self, _e):
        if self._state == "normal":
            self._pressed = True
            self._redraw()

    def _on_release(self, event):
        if self._state != "normal":
            return
        was_pressed = self._pressed
        self._pressed = False
        self._redraw()
        w = self.winfo_width()
        h = self.winfo_height()
        if was_pressed and 0 <= event.x <= w and 0 <= event.y <= h and self._command:
            self._command()

    def _redraw(self):
        self.delete("all")
        w = self.winfo_width()
        h = self.winfo_height()
        if w <= 2:
            w = int(self.cget("width"))
        if h <= 2:
            h = int(self.cget("height"))

        if self._state == "disabled":
            fill = self._disabled_bg
            fg = self._disabled_fg
            border = BORDER_COLOR
        elif self._pressed:
            fill = self._active_color
            fg = self._fg_color
            border = self._border_color
        elif self._hovered:
            fill = self._hover_color
            fg = self._fg_color
            border = BORDER_ACTIVE if self._border_color == BORDER_COLOR else self._border_color
        else:
            fill = self._bg_color
            fg = self._fg_color
            border = self._border_color

        draw_rounded_rect(
            self,
            1.5,
            1.5,
            w - 1.5,
            h - 1.5,
            r=self._radius,
            fill=fill,
            outline=border,
            width=1.2,
        )
        self.create_text(
            w / 2.0,
            h / 2.0,
            text=self._text,
            fill=fg,
            font=self._font,
            anchor="center",
        )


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

        container = tk.Frame(
            self, bg=SURFACE, highlightthickness=1, highlightbackground=BORDER_COLOR
        )
        container.pack(fill="both", expand=True, padx=16, pady=16)

        fields = [
            ("Line Name (max 20 chars)", "name", "Line42"),
            ("Distance (km)", "distance", "25"),
            ("Duration (minutes)", "duration", "40"),
            ("Frequency (per hour)", "frequency", "6"),
        ]
        self._entries = {}

        title_text = "Add New Bus Line" if existing is None else f"Edit {existing.name}"
        tk.Label(
            container, text=title_text, bg=SURFACE, fg=TEXT_PRIMARY,
            font=(FONT_FAMILY, 15, "bold")
        ).grid(row=0, column=0, columnspan=2, padx=20, pady=(16, 12), sticky="w")

        for row_idx, (label, key, placeholder) in enumerate(fields, start=1):
            tk.Label(
                container, text=label, bg=SURFACE, fg=TEXT_MUTED,
                font=(FONT_FAMILY, 11)
            ).grid(row=row_idx, column=0, padx=(20, 12), pady=7, sticky="w")

            ent = tk.Entry(
                container,
                bg=SURFACE_LIGHT,
                fg=TEXT_PRIMARY,
                insertbackground=TEXT_PRIMARY,
                relief="flat",
                highlightthickness=1,
                highlightbackground=BORDER_COLOR,
                highlightcolor=ACCENT_INDIGO,
                font=(FONT_FAMILY, 12),
                width=22,
            )
            if existing is not None:
                ent.insert(0, str(getattr(existing, key)))
            elif key != "name":
                ent.insert(0, placeholder)
            ent.grid(row=row_idx, column=1, padx=(0, 20), pady=7, ipady=4)
            self._entries[key] = ent

        btn_box = tk.Frame(container, bg=SURFACE)
        btn_box.grid(row=len(fields) + 1, column=0, columnspan=2, pady=(16, 18))

        ok_btn = RoundedButton(
            btn_box,
            text="✓  Save Line",
            command=self._on_ok,
            bg_color=ACCENT_INDIGO,
            hover_color=ACCENT_INDIGO_HOVER,
            active_color=ACCENT_INDIGO_PRESS,
            border_color=ACCENT_INDIGO,
            fg_color=TEXT_PRIMARY,
            height=36,
            width=128,
            font=(FONT_FAMILY, 12, "bold"),
            parent_bg=SURFACE,
        )
        ok_btn.pack(side="left", padx=6)

        cancel_btn = RoundedButton(
            btn_box,
            text="Cancel",
            command=self.destroy,
            bg_color=SURFACE_LIGHT,
            hover_color=SURFACE_HOVER,
            active_color=BORDER_ACTIVE,
            border_color=BORDER_COLOR,
            fg_color=TEXT_MUTED,
            height=36,
            width=96,
            font=(FONT_FAMILY, 12),
            parent_bg=SURFACE,
        )
        cancel_btn.pack(side="left", padx=6)

        self.bind("<Return>", lambda _e: self._on_ok())
        self.bind("<Escape>", lambda _e: self.destroy())

        self.transient(parent)
        self.update_idletasks()
        px = parent.winfo_rootx() + max(0, (parent.winfo_width() - self.winfo_width()) // 2)
        py = parent.winfo_rooty() + max(0, (parent.winfo_height() - self.winfo_height()) // 2)
        self.geometry(f"+{px}+{py}")
        self.grab_set()
        self._entries["name"].focus_set()

    def _on_ok(self):
        name = self._entries["name"].get().strip()[:20]
        if not name:
            messagebox.showwarning("Input Error", "Line name cannot be empty.", parent=self)
            return
        try:
            dist = int(self._entries["distance"].get())
            dur = int(self._entries["duration"].get())
            freq = int(self._entries["frequency"].get())
        except ValueError:
            messagebox.showwarning(
                "Input Error",
                "Distance, Duration, and Frequency must be valid integers.",
                parent=self,
            )
            return

        if dist < 0 or dur < 0 or freq < 0:
            messagebox.showwarning(
                "Input Error",
                "Distance, Duration, and Frequency must be non-negative integers.",
                parent=self,
            )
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
        self.root.geometry("1280x860")
        self.root.minsize(1120, 760)

        self._steps = []
        self._current_step = 0
        self._playing = False
        self._after_id = None
        self._anim_after_id = None
        self._animating = False

        self._algo = tk.StringVar(value="bubble")
        self._sort_field = tk.StringVar(value="name")
        self._algo_cards = {}
        self._field_pills = {}

        # Card geometry inside Visual Canvas
        self.CARD_W = 452
        self.CARD_H = 80
        self.CARD_GAP = 12
        self.CARD_X = 135

        self._setup_styles()
        self._build_ui()
        self._bind_shortcuts()

        # Populate initial data & prepare visualization immediately
        self._on_random()

    # ------------------------------------------------------------------
    # UI Styling
    # ------------------------------------------------------------------
    def _setup_styles(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")

        style.configure("Dark.TFrame", background=BG_DARK)
        style.configure("Panel.TFrame", background=SURFACE)

        style.configure(
            "Dark.Treeview",
            background=SURFACE_ALT,
            foreground=TEXT_PRIMARY,
            fieldbackground=SURFACE_ALT,
            borderwidth=0,
            relief="flat",
            rowheight=27,
            font=(FONT_FAMILY, 11),
        )
        style.configure(
            "Dark.Treeview.Heading",
            background=SURFACE_LIGHT,
            foreground=TEXT_MUTED,
            borderwidth=0,
            relief="flat",
            font=(FONT_FAMILY, 10, "bold"),
        )
        style.map(
            "Dark.Treeview",
            background=[("selected", "#312e81")],
            foreground=[("selected", TEXT_PRIMARY)],
        )
        style.map(
            "Dark.Treeview.Heading",
            background=[("active", SURFACE_HOVER)],
            foreground=[("active", TEXT_PRIMARY)],
        )

        style.configure(
            "Dark.Vertical.TScrollbar",
            background=BORDER_COLOR,
            troughcolor=SURFACE,
            bordercolor=SURFACE,
            arrowcolor=TEXT_MUTED,
            relief="flat",
        )
        style.configure(
            "Dark.Horizontal.TScale",
            background=SURFACE,
            troughcolor=SURFACE_LIGHT,
            sliderthickness=16,
            borderwidth=0,
        )

    def _bind_shortcuts(self):
        def _is_entry_focused():
            w = self.root.focus_get()
            return isinstance(w, tk.Entry)

        self.root.bind("<space>", lambda _e: None if _is_entry_focused() else self._on_play_pause())
        self.root.bind("<Right>", lambda _e: None if _is_entry_focused() else self._on_step_fwd())
        self.root.bind("<Left>", lambda _e: None if _is_entry_focused() else self._on_step_back())
        self.root.bind("<Home>", lambda _e: None if _is_entry_focused() else self._on_reset())
        self.root.bind("<End>", lambda _e: None if _is_entry_focused() else self._on_end())

    # ------------------------------------------------------------------
    # Layout Builder
    # ------------------------------------------------------------------
    def _build_ui(self):
        self._build_header()

        body = tk.Frame(self.root, bg=BG_DARK)
        body.pack(fill="both", expand=True, padx=16, pady=(0, 10))

        # Left Panel (Fixed Width: 344px)
        self._left = tk.Frame(
            body,
            bg=SURFACE,
            highlightthickness=1,
            highlightbackground=BORDER_COLOR,
            width=344,
        )
        self._left.pack(side="left", fill="y", padx=(0, 12))
        self._left.pack_propagate(False)
        self._build_input_panel()

        # Right Area (Step Banner + Card Canvas + Memory Strip)
        self._right = tk.Frame(body, bg=BG_DARK)
        self._right.pack(side="left", fill="both", expand=True)
        self._build_visual_area()

        # Bottom Playback Bar
        self._build_controls()

    # ------------------------------------------------------------------
    # Header Bar
    # ------------------------------------------------------------------
    def _build_header(self):
        header = tk.Frame(self.root, bg=BG_DARK, height=56)
        header.pack(fill="x", padx=18, pady=(10, 8))

        left_h = tk.Frame(header, bg=BG_DARK)
        left_h.pack(side="left", fill="y")

        tk.Label(
            left_h,
            text="🚌  BusLine Memory & Pointer Visualizer",
            bg=BG_DARK,
            fg=TEXT_PRIMARY,
            font=(FONT_FAMILY, 18, "bold"),
        ).pack(side="left", pady=2)

        tk.Label(
            left_h,
            text="Contiguous C Structs & Sorting Mechanics",
            bg=BG_DARK,
            fg=TEXT_DIM,
            font=(FONT_FAMILY, 11),
        ).pack(side="left", padx=(12, 0), pady=(5, 0))

        # Legend & Active Mode pill on the right
        right_h = tk.Frame(header, bg=BG_DARK)
        right_h.pack(side="right", pady=4)

        legend_items = [
            ("Comparing", ACCENT_INDIGO),
            ("Swap", ACCENT_RED),
            ("Pivot", ACCENT_ORANGE),
            ("Sorted", ACCENT_GREEN),
        ]
        for lbl_txt, col in legend_items:
            pill = tk.Frame(right_h, bg=SURFACE, highlightthickness=1, highlightbackground=BORDER_COLOR)
            pill.pack(side="left", padx=4)
            tk.Label(pill, text="●", bg=SURFACE, fg=col, font=(FONT_FAMILY, 10)).pack(side="left", padx=(7, 3), pady=3)
            tk.Label(pill, text=lbl_txt, bg=SURFACE, fg=TEXT_MUTED, font=(FONT_FAMILY, 10)).pack(side="left", padx=(0, 8), pady=3)

    # ------------------------------------------------------------------
    # Left Input Panel
    # ------------------------------------------------------------------
    def _build_input_panel(self):
        p = self._left

        # Section header + line count
        hdr_row = tk.Frame(p, bg=SURFACE)
        hdr_row.pack(fill="x", padx=16, pady=(12, 4))
        tk.Label(
            hdr_row, text="Bus Lines", bg=SURFACE, fg=TEXT_PRIMARY,
            font=(FONT_FAMILY, 14, "bold")
        ).pack(side="left")
        self._count_badge = tk.Label(
            hdr_row, text="0 items", bg=SURFACE_LIGHT, fg=TEXT_MUTED,
            font=(FONT_MONO, 9, "bold"), padx=8, pady=2
        )
        self._count_badge.pack(side="right")

        # Treeview list with all 4 columns (Line, Dist, Dur, Freq)
        tv_frame = tk.Frame(
            p, bg=SURFACE_ALT, highlightthickness=1, highlightbackground=BORDER_COLOR
        )
        tv_frame.pack(fill="x", padx=14, pady=2)

        vsb = ttk.Scrollbar(tv_frame, orient="vertical", style="Dark.Vertical.TScrollbar")
        vsb.pack(side="right", fill="y")

        self._tv = ttk.Treeview(
            tv_frame,
            columns=("name", "dist", "dur", "freq"),
            show="headings",
            style="Dark.Treeview",
            yscrollcommand=vsb.set,
            height=5,
        )
        vsb.configure(command=self._tv.yview)

        for col, hdr, w in [
            ("name", "Line", 104),
            ("dist", "Dist", 64),
            ("dur",  "Dur",  64),
            ("freq", "Freq", 62),
        ]:
            self._tv.heading(col, text=hdr)
            self._tv.column(col, width=w, minwidth=48, anchor="center")
        self._tv.pack(fill="x", expand=True)
        self._tv.bind("<Double-1>", lambda _e: self._on_edit())

        # Action Buttons (Custom RoundedButton — readable on macOS Aqua!)
        btn_box1 = tk.Frame(p, bg=SURFACE)
        btn_box1.pack(fill="x", padx=14, pady=(10, 4))
        RoundedButton(
            btn_box1, text="＋ Add", command=self._on_add,
            bg_color=SURFACE_LIGHT, hover_color=SURFACE_HOVER,
            fg_color=TEXT_PRIMARY, height=32, padx=10, parent_bg=SURFACE,
        ).pack(side="left", expand=True, fill="x", padx=(0, 3))
        RoundedButton(
            btn_box1, text="✎ Edit", command=self._on_edit,
            bg_color=SURFACE_LIGHT, hover_color=SURFACE_HOVER,
            fg_color=TEXT_PRIMARY, height=32, padx=10, parent_bg=SURFACE,
        ).pack(side="left", expand=True, fill="x", padx=3)
        RoundedButton(
            btn_box1, text="✕ Del", command=self._on_remove,
            bg_color="#2a1520", hover_color="#411b2b", active_color="#5c2138",
            border_color="#5b2239", fg_color="#fda4af", height=32, padx=10, parent_bg=SURFACE,
        ).pack(side="left", expand=True, fill="x", padx=(3, 0))

        btn_box2 = tk.Frame(p, bg=SURFACE)
        btn_box2.pack(fill="x", padx=14, pady=(2, 2))
        RoundedButton(
            btn_box2, text="🎲 Random Sample", command=self._on_random,
            bg_color=SURFACE_LIGHT, hover_color=SURFACE_HOVER,
            fg_color=TEXT_PRIMARY, height=32, padx=10, parent_bg=SURFACE,
        ).pack(side="left", expand=True, fill="x", padx=(0, 3))
        RoundedButton(
            btn_box2, text="🗑 Clear", command=self._on_clear,
            bg_color=SURFACE_LIGHT, hover_color=SURFACE_HOVER,
            fg_color=TEXT_MUTED, height=32, width=88, padx=10, parent_bg=SURFACE,
        ).pack(side="left", padx=(3, 0))

        # Divider
        tk.Frame(p, bg=BORDER_COLOR, height=1).pack(fill="x", padx=14, pady=9)

        # Algorithm Selector (Sleek Clickable Cards)
        tk.Label(
            p, text="SORTING ALGORITHM", bg=SURFACE, fg=TEXT_MUTED,
            font=(FONT_FAMILY, 10, "bold")
        ).pack(anchor="w", padx=16, pady=(0, 5))

        algo_grid = tk.Frame(p, bg=SURFACE)
        algo_grid.pack(fill="x", padx=14)
        algo_grid.columnconfigure(0, weight=1)
        algo_grid.columnconfigure(1, weight=1)

        for col_idx, (val, title_txt, sub_txt) in enumerate([
            ("bubble", "Bubble Sort", "Recursive · O(n²)"),
            ("quick",  "Quick Sort",  "Partition · O(n log n)"),
        ]):
            card = self._make_selector_card(
                algo_grid,
                title=title_txt,
                subtitle=sub_txt,
                on_click=lambda v=val: self._select_algo(v),
            )
            pad = (0, 4) if col_idx == 0 else (4, 0)
            card["frame"].grid(row=0, column=col_idx, sticky="nsew", padx=pad)
            self._algo_cards[val] = card

        # Divider
        tk.Frame(p, bg=BORDER_COLOR, height=1).pack(fill="x", padx=14, pady=9)

        # Sort Mode / Attribute Selector (2x2 Pill Grid)
        tk.Label(
            p, text="SORT MODE (ATTRIBUTE)", bg=SURFACE, fg=TEXT_MUTED,
            font=(FONT_FAMILY, 10, "bold")
        ).pack(anchor="w", padx=16, pady=(0, 5))

        crit_grid = tk.Frame(p, bg=SURFACE)
        crit_grid.pack(fill="x", padx=14)
        crit_grid.columnconfigure(0, weight=1)
        crit_grid.columnconfigure(1, weight=1)

        for idx, field_key in enumerate(["name", "distance", "duration", "frequency"]):
            meta = MODE_META[field_key]
            r, c = divmod(idx, 2)
            pill = self._make_mode_pill(
                crit_grid,
                text=meta["short"],
                accent=meta["color"],
                on_click=lambda k=field_key: self._select_field(k),
            )
            px = (0, 4) if c == 0 else (4, 0)
            py = (0, 5) if r == 0 else (0, 0)
            pill["frame"].grid(row=r, column=c, sticky="nsew", padx=px, pady=py)
            self._field_pills[field_key] = pill

        # Divider
        tk.Frame(p, bg=BORDER_COLOR, height=1).pack(fill="x", padx=14, pady=9)

        # Primary CTA Button
        self._run_btn = RoundedButton(
            p,
            text="▶  START SORTING",
            command=self._on_run_sort,
            bg_color=ACCENT_INDIGO,
            hover_color=ACCENT_INDIGO_HOVER,
            active_color=ACCENT_INDIGO_PRESS,
            border_color=ACCENT_INDIGO_HOVER,
            fg_color=TEXT_PRIMARY,
            height=40,
            radius=10,
            font=(FONT_FAMILY, 13, "bold"),
            parent_bg=SURFACE,
        )
        self._run_btn.pack(fill="x", padx=14, pady=(0, 8))

        # Verification Status Card
        status_box = tk.Frame(
            p, bg=SURFACE_ALT, highlightthickness=1, highlightbackground=BORDER_COLOR
        )
        status_box.pack(fill="x", padx=14, pady=(0, 10))
        self._c_status = tk.Label(
            status_box,
            text="Ready to sort",
            bg=SURFACE_ALT,
            fg=TEXT_MUTED,
            font=(FONT_FAMILY, 10),
            wraplength=296,
            justify="left",
            padx=10,
            pady=6,
        )
        self._c_status.pack(fill="x")

        self._refresh_selector_visuals()

    def _make_selector_card(self, parent, title, subtitle, on_click):
        frame = tk.Frame(
            parent,
            bg=SURFACE_ALT,
            highlightthickness=1,
            highlightbackground=BORDER_COLOR,
            cursor="hand2",
        )
        top = tk.Frame(frame, bg=SURFACE_ALT, cursor="hand2")
        top.pack(fill="x", padx=9, pady=(7, 1))
        dot = tk.Label(top, text="○", bg=SURFACE_ALT, fg=TEXT_DIM, font=(FONT_FAMILY, 10), cursor="hand2")
        dot.pack(side="left", padx=(0, 5))
        t_lbl = tk.Label(top, text=title, bg=SURFACE_ALT, fg=TEXT_PRIMARY, font=(FONT_FAMILY, 11, "bold"), cursor="hand2")
        t_lbl.pack(side="left")
        s_lbl = tk.Label(frame, text=subtitle, bg=SURFACE_ALT, fg=TEXT_DIM, font=(FONT_FAMILY, 9), cursor="hand2")
        s_lbl.pack(anchor="w", padx=23, pady=(0, 7))

        for w in (frame, top, dot, t_lbl, s_lbl):
            w.bind("<Button-1>", lambda _e: on_click())

        return {"frame": frame, "top": top, "dot": dot, "title": t_lbl, "sub": s_lbl}

    def _make_mode_pill(self, parent, text, accent, on_click):
        frame = tk.Frame(
            parent,
            bg=SURFACE_ALT,
            highlightthickness=1,
            highlightbackground=BORDER_COLOR,
            cursor="hand2",
        )
        dot = tk.Label(frame, text="●", bg=SURFACE_ALT, fg=accent, font=(FONT_FAMILY, 9), cursor="hand2")
        dot.pack(side="left", padx=(10, 5), pady=7)
        lbl = tk.Label(frame, text=text, bg=SURFACE_ALT, fg=TEXT_PRIMARY, font=(FONT_FAMILY, 11, "bold"), cursor="hand2")
        lbl.pack(side="left", padx=(0, 8), pady=7)

        for w in (frame, dot, lbl):
            w.bind("<Button-1>", lambda _e: on_click())

        return {"frame": frame, "dot": dot, "label": lbl, "accent": accent}

    def _refresh_selector_visuals(self):
        cur_algo = self._algo.get()
        for val, card in self._algo_cards.items():
            selected = (val == cur_algo)
            bg = "#1e2246" if selected else SURFACE_ALT
            border = ACCENT_INDIGO if selected else BORDER_COLOR
            dot_txt = "●" if selected else "○"
            dot_col = ACCENT_INDIGO_HOVER if selected else TEXT_DIM
            title_col = TEXT_PRIMARY if selected else TEXT_MUTED
            sub_col = TEXT_MUTED if selected else TEXT_DIM

            card["frame"].configure(bg=bg, highlightbackground=border, highlightthickness=2 if selected else 1)
            card["top"].configure(bg=bg)
            card["dot"].configure(bg=bg, text=dot_txt, fg=dot_col)
            card["title"].configure(bg=bg, fg=title_col)
            card["sub"].configure(bg=bg, fg=sub_col)

        cur_field = self._sort_field.get()
        for key, pill in self._field_pills.items():
            selected = (key == cur_field)
            meta = MODE_META[key]
            bg = meta["bg"] if selected else SURFACE_ALT
            border = meta["color"] if selected else BORDER_COLOR
            txt_col = TEXT_PRIMARY if selected else TEXT_MUTED

            pill["frame"].configure(bg=bg, highlightbackground=border, highlightthickness=2 if selected else 1)
            pill["dot"].configure(bg=bg, fg=meta["color"])
            pill["label"].configure(bg=bg, fg=txt_col)

    def _select_algo(self, algo_val):
        if self._algo.get() == algo_val:
            return
        self._algo.set(algo_val)
        self._refresh_selector_visuals()
        self._prepare_steps(auto_play=False)

    def _select_field(self, field_val):
        if self._sort_field.get() == field_val:
            return
        self._sort_field.set(field_val)
        self._refresh_selector_visuals()
        self._prepare_steps(auto_play=False)

    # ------------------------------------------------------------------
    # Right Visual Area (Step Banner + Card Canvas + Memory Bar)
    # ------------------------------------------------------------------
    def _build_visual_area(self):
        r = self._right

        # 1. Step Banner
        self._desc_banner = tk.Frame(
            r, bg=SURFACE, highlightthickness=1, highlightbackground=BORDER_COLOR
        )
        self._desc_banner.pack(fill="x", pady=(0, 10))

        self._step_badge = tk.Label(
            self._desc_banner,
            text="READY",
            bg=ACCENT_INDIGO,
            fg=TEXT_PRIMARY,
            font=(FONT_FAMILY, 10, "bold"),
            padx=10,
            pady=4,
        )
        self._step_badge.pack(side="left", padx=(12, 10), pady=10)

        self._desc_text = tk.Label(
            self._desc_banner,
            text="Press 'START SORTING' to begin the step-by-step memory simulation.",
            bg=SURFACE,
            fg=TEXT_PRIMARY,
            font=(FONT_FAMILY, 12),
            anchor="w",
            justify="left",
        )
        self._desc_text.pack(side="left", fill="x", expand=True, padx=4, pady=10)

        self._mode_badge = tk.Label(
            self._desc_banner,
            text="Bubble Sort · Name",
            bg=SURFACE_LIGHT,
            fg=ACCENT_PINK,
            font=(FONT_FAMILY, 10, "bold"),
            padx=10,
            pady=4,
        )
        self._mode_badge.pack(side="right", padx=12, pady=10)

        # 2. Main Visual Canvas (Contiguous Struct Cards)
        canvas_box = tk.Frame(
            r, bg=BG_DARK, highlightthickness=1, highlightbackground=BORDER_COLOR
        )
        canvas_box.pack(fill="both", expand=True)

        self._card_vsb = ttk.Scrollbar(
            canvas_box, orient="vertical", style="Dark.Vertical.TScrollbar"
        )
        self._card_vsb.pack(side="right", fill="y")

        self._canvas = tk.Canvas(
            canvas_box,
            bg=BG_DARK,
            bd=0,
            highlightthickness=0,
            yscrollcommand=self._card_vsb.set,
        )
        self._canvas.pack(fill="both", expand=True)
        self._card_vsb.configure(command=self._canvas.yview)
        self._canvas.bind("<Configure>", self._on_canvas_resize)
        self._canvas.bind("<MouseWheel>", self._on_mousewheel)

        # 3. Dedicated Physical Memory Strip
        mem_container = tk.Frame(
            r, bg=SURFACE, highlightthickness=1, highlightbackground=BORDER_COLOR
        )
        mem_container.pack(fill="x", pady=(10, 0))

        mem_header = tk.Frame(mem_container, bg=SURFACE)
        mem_header.pack(fill="x", padx=14, pady=(8, 2))

        tk.Label(
            mem_header,
            text="🧠  Physical RAM Layout (Contiguous Array)",
            bg=SURFACE,
            fg=TEXT_PRIMARY,
            font=(FONT_FAMILY, 12, "bold"),
        ).pack(side="left")
        tk.Label(
            mem_header,
            text="Step = +sizeof(BusLine) (0x40 simulated stride)",
            bg=SURFACE,
            fg=TEXT_DIM,
            font=(FONT_MONO, 10),
        ).pack(side="right")

        self._mem_canvas = tk.Canvas(
            mem_container, bg=SURFACE, height=96, bd=0, highlightthickness=0
        )
        self._mem_canvas.pack(fill="x", padx=12, pady=(2, 8))
        self._mem_canvas.bind("<Configure>", self._on_mem_resize)

    def _on_canvas_resize(self, _event):
        if self._steps and not self._animating:
            self._draw_cards(self._steps[self._current_step])

    def _on_mem_resize(self, _event):
        if self._steps:
            self._draw_memory_strip(self._steps[self._current_step])

    def _on_mousewheel(self, event):
        if sys.platform == "darwin":
            delta = -int(event.delta)
        else:
            delta = -int(event.delta / 120)
        if delta:
            self._canvas.yview_scroll(delta, "units")

    # ------------------------------------------------------------------
    # Bottom Controls Bar
    # ------------------------------------------------------------------
    def _build_controls(self):
        ctrl = tk.Frame(
            self.root, bg=SURFACE, highlightthickness=1, highlightbackground=BORDER_COLOR
        )
        ctrl.pack(fill="x", padx=16, pady=(0, 14))

        nav_box = tk.Frame(ctrl, bg=SURFACE)
        nav_box.pack(side="left", padx=14, pady=10)

        self._btn_reset = RoundedButton(
            nav_box, text="◀◀ Reset", command=self._on_reset,
            height=34, padx=12, parent_bg=SURFACE,
        )
        self._btn_reset.pack(side="left", padx=3)

        self._btn_back = RoundedButton(
            nav_box, text="◀ Prev", command=self._on_step_back,
            height=34, padx=12, parent_bg=SURFACE,
        )
        self._btn_back.pack(side="left", padx=3)

        self._btn_play = RoundedButton(
            nav_box, text="▶ Play", command=self._on_play_pause,
            bg_color=ACCENT_INDIGO, hover_color=ACCENT_INDIGO_HOVER,
            active_color=ACCENT_INDIGO_PRESS, border_color=ACCENT_INDIGO_HOVER,
            fg_color=TEXT_PRIMARY, height=34, width=108,
            font=(FONT_FAMILY, 12, "bold"), parent_bg=SURFACE,
        )
        self._btn_play.pack(side="left", padx=6)

        self._btn_next = RoundedButton(
            nav_box, text="Next ▶", command=self._on_step_fwd,
            height=34, padx=12, parent_bg=SURFACE,
        )
        self._btn_next.pack(side="left", padx=3)

        self._btn_end = RoundedButton(
            nav_box, text="Finish ▶▶|", command=self._on_end,
            height=34, padx=12, parent_bg=SURFACE,
        )
        self._btn_end.pack(side="left", padx=3)

        # Speed Slider
        spd_box = tk.Frame(ctrl, bg=SURFACE)
        spd_box.pack(side="left", padx=22)

        tk.Label(
            spd_box, text="Delay:", bg=SURFACE, fg=TEXT_MUTED,
            font=(FONT_FAMILY, 11)
        ).pack(side="left", padx=(0, 6))

        self._speed_var = tk.IntVar(value=520)
        self._speed_slider = ttk.Scale(
            spd_box,
            from_=120,
            to=1400,
            orient="horizontal",
            variable=self._speed_var,
            length=150,
            style="Dark.Horizontal.TScale",
        )
        self._speed_slider.pack(side="left", padx=4)

        self._speed_lbl = tk.Label(
            spd_box, text="520 ms", bg=SURFACE_ALT, fg=TEXT_PRIMARY,
            font=(FONT_MONO, 10), padx=8, pady=3
        )
        self._speed_lbl.pack(side="left", padx=(6, 0))
        self._speed_slider.configure(
            command=lambda _: self._speed_lbl.configure(text=f"{int(self._speed_var.get())} ms")
        )

        # Step Counter Badge
        self._counter_lbl = tk.Label(
            ctrl,
            text="Step 0 / 0",
            bg=SURFACE_ALT,
            fg=ACCENT_BLUE,
            font=(FONT_MONO, 11, "bold"),
            padx=12,
            pady=5,
        )
        self._counter_lbl.pack(side="right", padx=16)

        self._set_controls_state("disabled")

    def _set_controls_state(self, state):
        for btn in (
            self._btn_reset,
            self._btn_back,
            self._btn_play,
            self._btn_next,
            self._btn_end,
        ):
            btn.configure(state=state)

    # ------------------------------------------------------------------
    # Timer & Playback State Hygiene
    # ------------------------------------------------------------------
    def _cancel_autoplay(self):
        if self._after_id is not None:
            try:
                self.root.after_cancel(self._after_id)
            except Exception:
                pass
            self._after_id = None

    def _cancel_anim(self):
        if self._anim_after_id is not None:
            try:
                self.root.after_cancel(self._anim_after_id)
            except Exception:
                pass
            self._anim_after_id = None
        self._animating = False

    def _stop_playback(self):
        self._cancel_autoplay()
        self._cancel_anim()
        self._playing = False
        self._btn_play.configure(
            text="▶ Play",
            bg_color=ACCENT_INDIGO,
            hover_color=ACCENT_INDIGO_HOVER,
            active_color=ACCENT_INDIGO_PRESS,
            border_color=ACCENT_INDIGO_HOVER,
        )

    # ------------------------------------------------------------------
    # Left Panel Event Handlers
    # ------------------------------------------------------------------
    def _update_count_badge(self):
        n = len(self._tv.get_children())
        self._count_badge.configure(text=f"{n} {'line' if n == 1 else 'lines'}")

    def _on_add(self):
        dlg = AddDialog(self.root)
        self.root.wait_window(dlg)
        if dlg.result:
            ln = dlg.result
            self._tv.insert("", "end", values=(ln.name, ln.distance, ln.duration, ln.frequency))
            self._update_count_badge()
            self._prepare_steps(auto_play=False)

    def _on_edit(self):
        sel = self._tv.selection()
        if not sel:
            messagebox.showinfo("Select a Line", "Select a bus line in the list to edit.", parent=self.root)
            return
        iid = sel[0]
        vals = self._tv.item(iid, "values")
        freq_val = int(vals[3]) if len(vals) > 3 else 1
        existing = BusLineData(str(vals[0]), int(vals[1]), int(vals[2]), freq_val)
        dlg = AddDialog(self.root, existing=existing)
        self.root.wait_window(dlg)
        if dlg.result:
            ln = dlg.result
            self._tv.item(iid, values=(ln.name, ln.distance, ln.duration, ln.frequency))
            self._prepare_steps(auto_play=False)

    def _on_remove(self):
        sel = self._tv.selection()
        if not sel:
            return
        for iid in sel:
            self._tv.delete(iid)
        self._update_count_badge()
        self._prepare_steps(auto_play=False)

    def _on_random(self):
        self._tv.delete(*self._tv.get_children())
        sample_names = ["Line480", "Line100", "Line25", "Line68", "Line19", "Line7", "Line305"]
        random.shuffle(sample_names)
        count = random.randint(5, 6)
        for name in sample_names[:count]:
            self._tv.insert(
                "",
                "end",
                values=(
                    name,
                    random.randint(5, 95),
                    random.randint(12, 95),
                    random.randint(1, 20),
                ),
            )
        self._update_count_badge()
        self._prepare_steps(auto_play=False)

    def _on_clear(self):
        self._stop_playback()
        self._tv.delete(*self._tv.get_children())
        self._update_count_badge()
        self._steps = []
        self._current_step = 0
        self._canvas.delete("all")
        self._mem_canvas.delete("all")
        self._desc_text.configure(text="Add bus lines or click 'Random Sample' to begin.")
        self._step_badge.configure(text="EMPTY", bg=TEXT_DIM)
        self._counter_lbl.configure(text="Step 0 / 0")
        self._c_status.configure(text="No bus lines loaded.", fg=TEXT_MUTED)
        self._set_controls_state("disabled")

    def _get_input_lines(self):
        lines = []
        for iid in self._tv.get_children():
            v = self._tv.item(iid, "values")
            lines.append(
                BusLineData(
                    name=str(v[0]),
                    distance=int(v[1]),
                    duration=int(v[2]),
                    frequency=int(v[3]) if len(v) > 3 else 1,
                )
            )
        return lines

    # ------------------------------------------------------------------
    # Sorting Step Generation & Verification
    # ------------------------------------------------------------------
    @staticmethod
    def _sort_key_fn(field: str):
        if field == "name":
            return lambda ln: ln.name
        if field == "distance":
            return lambda ln: ln.distance
        if field == "duration":
            return lambda ln: ln.duration
        if field == "frequency":
            return lambda ln: ln.frequency
        raise ValueError(f"Unknown sort field: {field!r}")

    def _verify_steps_and_c(self, lines, algo, field, steps):
        """Verify final step is strictly sorted by `field` and cross-check C library."""
        final_arr = steps[-1].array
        key_fn = self._sort_key_fn(field)
        keys = [key_fn(ln) for ln in final_arr]
        is_sorted = (keys == sorted(keys))

        orig_multiset = sorted((ln.name, ln.distance, ln.duration, ln.frequency) for ln in lines)
        final_multiset = sorted((ln.name, ln.distance, ln.duration, ln.frequency) for ln in final_arr)
        same_items = (orig_multiset == final_multiset)

        if not (is_sorted and same_items):
            self._c_status.configure(
                text=f"✗ Sorting check failed for {algo} ({field})",
                fg=ACCENT_RED,
            )
            return

        if c_bridge.lib is None:
            self._c_status.configure(
                text=f"✓ Sorted by {MODE_META[field]['label']} ({len(steps)} steps · Python)",
                fg=ACCENT_GREEN,
            )
            return

        if algo == "bubble" and field == "name":
            c_sorted = c_bridge.run_bubble_sort(lines)
            c_match = [ln.name for ln in c_sorted] == [ln.name for ln in final_arr]
            self._c_status.configure(
                text=(
                    f"✓ C libsort.so verified (Bubble · Name)\n"
                    f"   {len(steps)} steps · exact match with C"
                    if c_match
                    else "✗ C verification mismatch"
                ),
                fg=ACCENT_GREEN if c_match else ACCENT_RED,
            )
        elif algo == "quick" and field in ("distance", "duration", "frequency"):
            c_sorted = c_bridge.run_quick_sort(lines, field)
            c_match = [key_fn(ln) for ln in c_sorted] == keys
            self._c_status.configure(
                text=(
                    f"✓ C libsort.so verified (Quick · {MODE_META[field]['label']})\n"
                    f"   {len(steps)} steps · exact match with C"
                    if c_match
                    else "✗ C verification mismatch"
                ),
                fg=ACCENT_GREEN if c_match else ACCENT_RED,
            )
        else:
            # Cross-check target sorted order against C's sorter for this attribute
            if field == "name":
                c_ref = c_bridge.run_bubble_sort(lines)
            else:
                c_ref = c_bridge.run_quick_sort(lines, field)
            c_match = [key_fn(ln) for ln in c_ref] == keys
            algo_name = "Bubble Sort" if algo == "bubble" else "Quick Sort"
            self._c_status.configure(
                text=(
                    f"✓ Sorted by {MODE_META[field]['label']} ({algo_name})\n"
                    f"   {len(steps)} steps · order matches C target"
                    if c_match
                    else "✗ Target order mismatch"
                ),
                fg=ACCENT_GREEN if c_match else ACCENT_RED,
            )

    def _prepare_steps(self, auto_play=False):
        self._stop_playback()
        lines = self._get_input_lines()
        algo = self._algo.get()
        field = self._sort_field.get()

        algo_label = "Bubble Sort" if algo == "bubble" else "Quick Sort"
        mode_meta = MODE_META[field]
        self._mode_badge.configure(
            text=f"{algo_label} · {mode_meta['label']}",
            fg=mode_meta["color"],
        )

        if not lines:
            self._steps = []
            self._current_step = 0
            self._canvas.delete("all")
            self._mem_canvas.delete("all")
            self._desc_text.configure(text="Add bus lines to visualize sorting.")
            self._step_badge.configure(text="EMPTY", bg=TEXT_DIM)
            self._counter_lbl.configure(text="Step 0 / 0")
            self._c_status.configure(text="No bus lines loaded.", fg=TEXT_MUTED)
            self._set_controls_state("disabled")
            return False

        if algo == "bubble":
            self._steps = bubble_sort_steps(lines, field)
        else:
            self._steps = quick_sort_steps(lines, field)

        self._verify_steps_and_c(lines, algo, field, self._steps)
        self._current_step = 0
        self._set_controls_state("normal")
        self._render_current_step()

        if auto_play and len(self._steps) > 1:
            self._playing = True
            self._btn_play.configure(
                text="⏸ Pause",
                bg_color=ACCENT_ORANGE,
                hover_color="#fbbf24",
                active_color="#d97706",
                border_color=ACCENT_ORANGE,
            )
            self._after_id = self.root.after(220, self._run_auto_play)

        return True

    def _on_run_sort(self):
        lines = self._get_input_lines()
        if len(lines) < 2:
            if not lines:
                messagebox.showwarning("No Data", "Please add at least 2 bus lines first.", parent=self.root)
                return
        self._prepare_steps(auto_play=True)

    # ------------------------------------------------------------------
    # Step Playback Engine
    # ------------------------------------------------------------------
    def _on_play_pause(self):
        if not self._steps or len(self._steps) <= 1:
            return
        if self._playing:
            self._stop_playback()
            if self._steps:
                self._render_current_step()
            return

        # If already at the final step, restart from step 0 before playing
        if self._current_step >= len(self._steps) - 1:
            self._current_step = 0
            self._render_current_step()

        self._playing = True
        self._btn_play.configure(
            text="⏸ Pause",
            bg_color=ACCENT_ORANGE,
            hover_color="#fbbf24",
            active_color="#d97706",
            border_color=ACCENT_ORANGE,
        )
        self._run_auto_play()

    def _run_auto_play(self):
        self._after_id = None
        if not self._playing or not self._steps:
            return

        if self._current_step >= len(self._steps) - 1:
            self._stop_playback()
            return

        def _schedule_next():
            if self._playing and self._current_step < len(self._steps) - 1:
                delay = max(80, int(self._speed_var.get()))
                self._after_id = self.root.after(delay, self._run_auto_play)
            else:
                self._stop_playback()

        self._step_to(self._current_step + 1, animate=True, on_done=_schedule_next)

    def _on_step_fwd(self):
        if not self._steps or self._current_step >= len(self._steps) - 1:
            return
        self._stop_playback()
        self._step_to(self._current_step + 1, animate=True)

    def _on_step_back(self):
        if not self._steps or self._current_step <= 0:
            return
        self._stop_playback()
        self._step_to(self._current_step - 1, animate=False)

    def _on_reset(self):
        if not self._steps:
            return
        self._stop_playback()
        self._step_to(0, animate=False)

    def _on_end(self):
        if not self._steps:
            return
        self._stop_playback()
        self._step_to(len(self._steps) - 1, animate=False)

    def _step_to(self, target_idx, animate=True, on_done=None):
        self._cancel_anim()
        prev_idx = self._current_step
        prev_step = self._steps[prev_idx]
        self._current_step = target_idx
        next_step = self._steps[target_idx]

        # Animate smooth curved swap when moving forward 1 step onto a 2-card swap
        if (
            animate
            and target_idx == prev_idx + 1
            and next_step.highlight
            and len(next_step.highlight) == 2
        ):
            idx1, idx2 = sorted(list(next_step.highlight))
            self._animate_swap(prev_step, next_step, idx1, idx2, on_done=on_done)
        else:
            self._render_current_step()
            if on_done:
                on_done()

    # ------------------------------------------------------------------
    # Smooth 60FPS Swap Animation (Pre-swap cards move into Post-swap slots)
    # ------------------------------------------------------------------
    def _animate_swap(self, prev_step, next_step, idx1, idx2, on_done=None):
        self._animating = True
        total_frames = 12
        speed_ms = int(self._speed_var.get()) if hasattr(self, "_speed_var") else 520
        frame_interval = max(10, min(20, speed_ms // 26))

        y1_orig = self.CARD_GAP + idx1 * (self.CARD_H + self.CARD_GAP)
        y2_orig = self.CARD_GAP + idx2 * (self.CARD_H + self.CARD_GAP)
        base_x = self._compute_card_x()

        # Draw prev_step's pre-swap array so idx1 visually glides to idx2 and idx2 glides to idx1
        anim_step = Step(
            array=prev_step.array,
            pointers=next_step.pointers,
            highlight={idx1, idx2},
            active_range=next_step.active_range,
            description=next_step.description,
            pivot_idx=prev_step.pivot_idx,
            settled=prev_step.settled,
        )

        # Update banner immediately for snappy feedback
        self._update_step_banner(next_step)

        def _step_frame(frame):
            if not self._animating:
                return
            if frame > total_frames:
                self._animating = False
                self._anim_after_id = None
                self._render_current_step()
                if on_done:
                    on_done()
                return

            t = frame / total_frames
            ease = 3 * (t ** 2) - 2 * (t ** 3)
            bulge = math.sin(t * math.pi) * 38

            y1 = y1_orig + (y2_orig - y1_orig) * ease
            x1 = base_x + bulge

            y2 = y2_orig + (y1_orig - y2_orig) * ease
            x2 = base_x - bulge

            self._draw_interpolated_cards(anim_step, {idx1: (x1, y1), idx2: (x2, y2)})
            self._anim_after_id = self.root.after(frame_interval, lambda: _step_frame(frame + 1))

        _step_frame(0)

    # ------------------------------------------------------------------
    # Renderers
    # ------------------------------------------------------------------
    def _update_step_banner(self, step):
        total = len(self._steps)
        self._counter_lbl.configure(text=f"Step {self._current_step + 1} / {total}")
        self._desc_text.configure(text=step.description)

        if self._current_step == 0 and total > 1:
            self._step_badge.configure(text="READY", bg=ACCENT_INDIGO)
        elif self._current_step == total - 1:
            self._step_badge.configure(text="SORTED ✓", bg=ACCENT_GREEN)
        elif step.highlight:
            self._step_badge.configure(text="SWAP", bg=ACCENT_RED)
        elif step.pivot_idx != -1:
            self._step_badge.configure(text="PARTITION", bg=ACCENT_ORANGE)
        else:
            self._step_badge.configure(text="COMPARE", bg=ACCENT_INDIGO)

    def _render_current_step(self):
        if not self._steps:
            return
        step = self._steps[self._current_step]
        self._update_step_banner(step)
        self._draw_cards(step)
        self._draw_memory_strip(step)

    def _compute_card_dims(self):
        cw = self._canvas.winfo_width()
        if cw <= 20:
            cw = 780
        card_w = min(460, max(408, cw - 265))
        base_x = max(124, (cw - card_w) // 2)
        return base_x, card_w

    def _compute_card_x(self):
        return self._compute_card_dims()[0]

    # ------------------------------------------------------------------
    # Render BusLine Cards
    # ------------------------------------------------------------------
    def _draw_cards(self, step):
        self._draw_interpolated_cards(step, {})

    def _draw_interpolated_cards(self, step, positions):
        canvas = self._canvas
        canvas.delete("all")

        n = len(step.array)
        if n == 0:
            return

        cw = canvas.winfo_width()
        if cw <= 20:
            cw = 780

        base_x, card_w = self._compute_card_dims()
        total_h = n * (self.CARD_H + self.CARD_GAP) + self.CARD_GAP + 18
        total_w = max(cw, base_x + card_w + 135)
        canvas.configure(scrollregion=(0, 0, total_w, total_h))

        active_field = self._sort_field.get()
        is_final_sorted = (self._current_step == len(self._steps) - 1 and len(step.settled) == n)
        rng_start, rng_end = step.active_range

        # Pointer lookup: index -> list of (pointer_name, color)
        ptr_map = {}
        for pname, pidx in step.pointers.items():
            col = POINTER_COLORS.get(pname, ACCENT_BLUE)
            ptr_map.setdefault(pidx, []).append((pname, col))

        # Memory spine line connecting all contiguous array slots
        if n > 1:
            first_y = self.CARD_GAP + self.CARD_H / 2
            last_y = self.CARD_GAP + (n - 1) * (self.CARD_H + self.CARD_GAP) + self.CARD_H / 2
            canvas.create_line(
                base_x - 20, first_y, base_x - 20, last_y,
                fill=BORDER_COLOR, width=2
            )

        # Active recursion sub-array range bracket on the far left
        if 0 <= rng_start <= rng_end < n and not is_final_sorted:
            ry1 = self.CARD_GAP + rng_start * (self.CARD_H + self.CARD_GAP) + 4
            ry2 = self.CARD_GAP + rng_end * (self.CARD_H + self.CARD_GAP) + self.CARD_H - 4
            bx = base_x - 102
            canvas.create_line(bx + 8, ry1, bx, ry1, bx, ry2, bx + 8, ry2, fill=ACCENT_INDIGO, width=2)

        for idx, line in enumerate(step.array):
            if idx in positions:
                cx, cy = positions[idx]
            else:
                cx = base_x
                cy = self.CARD_GAP + idx * (self.CARD_H + self.CARD_GAP)

            is_swap = (idx in step.highlight)
            is_pivot = (idx == step.pivot_idx)
            is_settled = (idx in step.settled)
            in_range = (rng_start <= idx <= rng_end)

            if is_swap:
                card_bg = "#2a1220"
                border_c = ACCENT_RED
                border_w = 2.5
                stripe_c = ACCENT_RED
            elif is_pivot:
                card_bg = "#271d0f"
                border_c = ACCENT_ORANGE
                border_w = 2.5
                stripe_c = ACCENT_ORANGE
            elif is_settled or is_final_sorted:
                card_bg = "#0f241f" if is_final_sorted else "#122121"
                border_c = ACCENT_GREEN
                border_w = 2.0
                stripe_c = ACCENT_GREEN
            elif in_range:
                card_bg = SURFACE
                border_c = BORDER_ACTIVE
                border_w = 1.4
                stripe_c = ACCENT_INDIGO
            else:
                card_bg = "#101520"
                border_c = BORDER_COLOR
                border_w = 1.0
                stripe_c = None

            # Simulated Memory Address + connector dot
            sim_addr = f"0x{0x1000 + idx * 0x40:04X}"
            mid_y = cy + self.CARD_H / 2
            canvas.create_text(
                base_x - 32, mid_y,
                text=sim_addr,
                fill=TEXT_MUTED if in_range or is_settled else TEXT_DIM,
                font=(FONT_MONO, 10, "bold"),
                anchor="e",
            )
            dot_fill = stripe_c if stripe_c else BORDER_COLOR
            canvas.create_oval(
                base_x - 24, mid_y - 4, base_x - 16, mid_y + 4,
                fill=dot_fill, outline=BG_DARK, width=1.5
            )
            canvas.create_line(
                base_x - 16, mid_y, cx, mid_y,
                fill=BORDER_COLOR, width=1.5
            )

            # Card Shadow + Main Rounded Card
            draw_rounded_rect(
                canvas, cx + 2, cy + 3, cx + card_w + 2, cy + self.CARD_H + 3,
                r=14, fill="#070a12", outline=""
            )
            draw_rounded_rect(
                canvas, cx, cy, cx + card_w, cy + self.CARD_H,
                r=14, fill=card_bg, outline=border_c, width=border_w
            )

            # Left Semantic Accent Stripe
            if stripe_c:
                draw_rounded_rect(
                    canvas, cx + 5, cy + 10, cx + 10, cy + self.CARD_H - 10,
                    r=3, fill=stripe_c, outline=""
                )

            # Header Row: BusLine Name + State Tag + Index Badge
            name_x = cx + 20
            name_y = cy + 24

            if active_field == "name":
                name_meta = MODE_META["name"]
                draw_rounded_rect(
                    canvas, name_x - 6, cy + 10, name_x + 148, cy + 38,
                    r=8, fill=name_meta["bg"], outline=name_meta["color"], width=1.2
                )
                canvas.create_text(
                    name_x + 4, name_y,
                    text=line.name,
                    fill=TEXT_PRIMARY,
                    font=(FONT_FAMILY, 14, "bold"),
                    anchor="w",
                )
            else:
                canvas.create_text(
                    name_x, name_y,
                    text=line.name,
                    fill=TEXT_PRIMARY,
                    font=(FONT_FAMILY, 15, "bold"),
                    anchor="w",
                )

            # Right-side status tag inside card (SWAP / PIVOT / LOCKED) + [idx]
            badge_right = cx + card_w - 14
            canvas.create_text(
                badge_right, cy + 20,
                text=f"[{idx}]",
                fill=TEXT_DIM,
                font=(FONT_MONO, 10, "bold"),
                anchor="e",
            )
            if is_swap:
                self._draw_mini_tag(canvas, badge_right - 34, cy + 20, "SWAP", ACCENT_RED, "#3b1121")
            elif is_pivot:
                self._draw_mini_tag(canvas, badge_right - 34, cy + 20, "PIVOT", ACCENT_ORANGE, "#3b280e")
            elif is_settled or is_final_sorted:
                self._draw_mini_tag(canvas, badge_right - 34, cy + 20, "SORTED ✓", ACCENT_GREEN, "#0f3329")

            # Stat Pills Row (Distance, Duration, Frequency) — Active mode pill glows!
            pills = [
                ("distance",  f"Dist: {line.distance} km", ACCENT_BLUE),
                ("duration",  f"Dur: {line.duration} m",   ACCENT_PURPLE),
                ("frequency", f"Freq: {line.frequency}/h", ACCENT_ORANGE),
            ]
            px = cx + 18
            py = cy + 56
            pill_w = (card_w - 36 - 20) // 3
            for fkey, p_text, p_col in pills:
                is_active_mode = (active_field == fkey)
                p_bg = MODE_META[fkey]["bg"] if is_active_mode else SURFACE_ALT
                p_outline = p_col if is_active_mode else BORDER_COLOR
                p_lw = 1.4 if is_active_mode else 1.0
                txt_col = TEXT_PRIMARY if is_active_mode else p_col

                draw_rounded_rect(
                    canvas, px, py - 13, px + pill_w, py + 13,
                    r=8, fill=p_bg, outline=p_outline, width=p_lw
                )
                canvas.create_text(
                    px + pill_w / 2, py,
                    text=p_text,
                    fill=txt_col,
                    font=(FONT_FAMILY, 10, "bold" if is_active_mode else "normal"),
                    anchor="center",
                )
                px += pill_w + 10

            # Active Pointer Pills on the right of the card
            if idx in ptr_map:
                ptr_y = cy + self.CARD_H / 2
                ptr_x = cx + card_w + 12
                pointers = ptr_map[idx]
                offset_y = -(len(pointers) - 1) * 12
                for pname, pcol in pointers:
                    tag_w = max(56, len(pname) * 8 + 26)
                    draw_rounded_rect(
                        canvas, ptr_x, ptr_y + offset_y - 10, ptr_x + tag_w, ptr_y + offset_y + 10,
                        r=7, fill=SURFACE, outline=pcol, width=1.2
                    )
                    canvas.create_text(
                        ptr_x + 8, ptr_y + offset_y,
                        text=f"← {pname}",
                        fill=pcol,
                        font=(FONT_MONO, 9, "bold"),
                        anchor="w",
                    )
                    offset_y += 24

    @staticmethod
    def _draw_mini_tag(canvas, right_x, center_y, text, fg_col, bg_col):
        w = len(text) * 7 + 14
        draw_rounded_rect(
            canvas, right_x - w, center_y - 9, right_x, center_y + 9,
            r=6, fill=bg_col, outline=fg_col, width=1.0
        )
        canvas.create_text(
            right_x - w / 2, center_y,
            text=text,
            fill=fg_col,
            font=(FONT_MONO, 8, "bold"),
            anchor="center",
        )

    # ------------------------------------------------------------------
    # Dedicated Contiguous Physical RAM Memory Strip
    # ------------------------------------------------------------------
    def _draw_memory_strip(self, step):
        mc = self._mem_canvas
        mc.delete("all")

        n = len(step.array)
        if n == 0:
            return

        canvas_w = mc.winfo_width()
        if canvas_w <= 20:
            canvas_w = 820

        block_w = max(72, min(126, (canvas_w - 36) // n))
        gap = 4
        total_w = n * block_w + (n - 1) * gap
        start_x = max(12, (canvas_w - total_w) // 2)

        active_field = self._sort_field.get()
        is_final_sorted = (self._current_step == len(self._steps) - 1 and len(step.settled) == n)

        ptr_map = {}
        for pname, pidx in step.pointers.items():
            col = POINTER_COLORS.get(pname, ACCENT_BLUE)
            ptr_map.setdefault(pidx, []).append((pname, col))

        cell_y = 38
        cell_h = 46

        for i in range(n):
            bx = start_x + i * (block_w + gap)
            is_swap = (i in step.highlight)
            is_pivot = (i == step.pivot_idx)
            is_settled = (i in step.settled)

            if is_swap:
                fill_c = "#3b1121"
                outline_c = ACCENT_RED
                lw = 2.0
            elif is_pivot:
                fill_c = "#3b280e"
                outline_c = ACCENT_ORANGE
                lw = 2.0
            elif is_settled or is_final_sorted:
                fill_c = "#0f2e25"
                outline_c = ACCENT_GREEN
                lw = 1.6
            else:
                fill_c = SURFACE_LIGHT
                outline_c = BORDER_ACTIVE
                lw = 1.0

            draw_rounded_rect(
                mc, bx, cell_y, bx + block_w, cell_y + cell_h,
                r=8, fill=fill_c, outline=outline_c, width=lw
            )

            ln = step.array[i]
            if active_field == "name":
                top_val = ln.name[:10]
            elif active_field == "distance":
                top_val = f"{ln.name[:6]} · {ln.distance}km"
            elif active_field == "duration":
                top_val = f"{ln.name[:6]} · {ln.duration}m"
            else:
                top_val = f"{ln.name[:6]} · {ln.frequency}/h"

            mc.create_text(
                bx + block_w / 2, cell_y + 15,
                text=top_val,
                fill=TEXT_PRIMARY,
                font=(FONT_FAMILY, 9, "bold"),
            )
            mc.create_text(
                bx + block_w / 2, cell_y + 33,
                text=f"0x{0x1000 + i * 0x40:04X}",
                fill=TEXT_DIM,
                font=(FONT_MONO, 8),
            )

            # Pointer Arrows above Memory Block
            if i in ptr_map:
                p_names = [p[0] for p in ptr_map[i]]
                p_col = ptr_map[i][0][1]
                ptr_label = " ".join(p_names)
                if len(ptr_label) > 13:
                    ptr_label = ",".join(p_names)
                mc.create_text(
                    bx + block_w / 2, cell_y - 22,
                    text=ptr_label,
                    fill=p_col,
                    font=(FONT_MONO, 9, "bold"),
                )
                mc.create_line(
                    bx + block_w / 2, cell_y - 13,
                    bx + block_w / 2, cell_y - 2,
                    arrow="last", fill=p_col, width=2,
                )


# ---------------------------------------------------------------------------
# Entry Point
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    root = tk.Tk()
    app = App(root)
    root.mainloop()
