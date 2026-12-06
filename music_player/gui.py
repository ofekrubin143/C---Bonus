"""
gui.py
-------
Spotify-inspired desktop interface for the Music Manager, built with
CustomTkinter.

Layout (left to right):
    1. Sidebar         - app logo, the list of playlists, create/delete playlist.
    2. Library         - every song as a sortable list with a checkbox per row,
                         a search box, "Scan folder", and an action bar to
                         edit / delete / add the CHECKED songs to a playlist.
    3. Playlist panel  - the songs of the selected playlist (in export order),
                         total duration, per-song remove button, export button.
    A thin status bar at the bottom shows short feedback messages instead of
    interrupting the user with pop-up windows.

Key design decisions:
    - The song lists are NOT ttk.Treeview any more. Treeview ignores
      CustomTkinter's theme (which caused the invisible song titles) and
      resets its selection whenever it is rebuilt (which caused the playlist
      to be deselected after adding songs). Instead every row is a small
      frame of lightweight tk.Label widgets with explicitly chosen colors, and
      ALL selection state lives in plain Python variables that this class
      controls (selected_playlist_id, checked_song_ids).
    - Plain tk.Label/tk.Frame are used for the rows (instead of CTkLabel) on
      purpose: CustomTkinter widgets are drawn on canvases and become slow
      when hundreds of them are created at once.
    - Icons are Unicode symbols (no image files needed, works on macOS and
      Windows).
    - All paths coming from other modules are pathlib.Path objects; the GUI
      never builds paths from strings.
"""

import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog
from typing import Optional

import customtkinter as ctk

import audio_processor
import db_manager
import exporter
import metadata_parser


# ---------------------------------------------------------------------------
# Look & feel constants (Spotify-like dark palette)
# ---------------------------------------------------------------------------
COLOR_BG = "#121212"             # window background
COLOR_SIDEBAR = "#000000"        # left sidebar
COLOR_PANEL = "#181818"          # library / playlist panels
COLOR_ROW_HOVER = "#2A2A2A"      # row under the mouse
COLOR_ROW_SELECTED = "#333333"   # checked / selected row
COLOR_ACCENT = "#1DB954"         # Spotify green
COLOR_ACCENT_HOVER = "#1ED760"
COLOR_TEXT = "#FFFFFF"
COLOR_SUBTLE = "#B3B3B3"         # secondary text
COLOR_DANGER = "#E22134"
COLOR_LINE = "#2A2A2A"           # thin separators

# Native-looking UI font per platform (Tk falls back gracefully if missing).
FONT_FAMILY = "Segoe UI" if sys.platform.startswith("win") else "Helvetica Neue"

# All text sizes in one place - raise / lower these to resize the whole app's text.
FONT_BODY = 15      # song titles, playlist names, hints
FONT_SMALL = 13     # artist, genre, time, secondary text
FONT_HEADER = 12    # column headers and small caption labels
FONT_BUTTON = 14    # button labels
FONT_TITLE = 26     # big panel titles
FONT_LOGO = 22      # app name in the sidebar
FONT_ICON = 18      # checkbox glyphs

BUTTON_HEIGHT = 38  # height of pill buttons and text fields
ROW_PADDING_PX = 7  # vertical padding inside a library row (bigger = taller rows)
COLOR_DANGER_HOVER = "#FF4B5C"   # hover color of red (destructive) buttons
COLOR_CURSOR = "#727272"         # outline of the keyboard-cursor row in the library

SIDEBAR_WIDTH = 260
PLAYLIST_PANEL_WIDTH = 360

# Library columns: (song dict key, header text, width in pixels or None = flexible).
# Pixel widths are set through grid column "minsize", which guarantees that the
# header row and every song row line up exactly.
LIBRARY_COLUMNS = [
    ("title", "Title", None),
    ("artist", "Artist", 165),
    ("genre", "Genre", 110),
    ("duration_seconds", "Time", 75),
]
CHECK_COLUMN_PX = 46      # width of the checkbox column
SCROLLBAR_SPACER_PX = 20  # the header has no scrollbar, so it gets an equal empty column


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def format_duration(seconds) -> str:
    """Formats seconds as M:SS (e.g. 214 -> '3:34'), or H:MM:SS for an hour or more."""
    hours, remainder = divmod(int(seconds), 3600)
    minutes, secs = divmod(remainder, 60)
    if hours:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes}:{secs:02d}"


def shorten(text: str, max_chars: int) -> str:
    """Cuts long text and adds an ellipsis, for places with a fixed width (e.g. the sidebar)."""
    return text if len(text) <= max_chars else text[: max_chars - 1] + "\u2026"


def _quicksort(items: list, key) -> list:
    """
    Recursive Quicksort implementation.

    Pivot strategy: median-of-three (first, middle, last element) — avoids
    the O(n²) worst case that a fixed first/last pivot causes on already-sorted
    input, which is a common real-world pattern here (the library is often
    almost sorted already).

    Returns a NEW list; the original is not modified.
    """
    if len(items) <= 1:
        return list(items)

    # --- pivot: median of three ---
    first, mid, last = items[0], items[len(items) // 2], items[-1]
    pivot_key = sorted([key(first), key(mid), key(last)])[1]

    less    = [x for x in items if key(x) <  pivot_key]
    equal   = [x for x in items if key(x) == pivot_key]
    greater = [x for x in items if key(x) >  pivot_key]

    return _quicksort(less, key) + equal + _quicksort(greater, key)


def sort_songs(songs: list[dict], column: str, ascending: bool) -> list[dict]:
    """
    Returns a new list of songs sorted by 'column' (title / artist / genre /
    duration_seconds) using Quicksort (median-of-three pivot).

    Rules:
        - Text is compared case-insensitively (casefold).
        - Songs with an EMPTY value in that column always go to the end, in
          both directions (many files have no artist yet, and they should not
          clutter the top of the list).
        - Songs with an equal primary value are ordered by title A->Z, so e.g.
          sorting by artist shows each artist's songs alphabetically.
    """
    # Step 1: secondary order by title (applied first so it acts as a stable
    # tie-breaker after the primary sort — Quicksort is not stable, so we
    # encode the tie-breaker into the key instead of relying on input order).
    by_title = _quicksort(songs, key=lambda s: str(s.get("title") or "").casefold())

    # Step 2: numeric column.
    if column == "duration_seconds":
        sign = 1 if ascending else -1
        return _quicksort(by_title, key=lambda s: sign * int(s.get("duration_seconds") or 0))

    # Step 3: text column - sort non-empty values, then append the empty ones.
    filled = [s for s in by_title if str(s.get(column) or "").strip()]
    empty  = [s for s in by_title if not str(s.get(column) or "").strip()]

    # Quicksort does not natively support reverse; negate string comparison
    # by wrapping the key in a class that flips the comparison operators.
    class _Reversed:
        __slots__ = ("v",)
        def __init__(self, v): self.v = v
        def __lt__(self, other): return self.v > other.v
        def __gt__(self, other): return self.v < other.v
        def __eq__(self, other): return self.v == other.v
        def __le__(self, other): return self.v >= other.v
        def __ge__(self, other): return self.v <= other.v

    if ascending:
        key_fn = lambda s: str(s.get(column) or "").casefold()
    else:
        key_fn = lambda s: _Reversed(str(s.get(column) or "").casefold())

    return _quicksort(filled, key=key_fn) + empty


def range_selection(base: set[int], visible_ids: list[int], anchor_id: int, target_id: int) -> set[int]:
    """
    File-manager style range selection (Shift+click, Shift+Up/Down): returns the
    ticked set made of 'base' (whatever was ticked when the range started) plus
    every visible row between the anchor row and the target row, inclusive.
    Because the result is always computed from 'base', moving the target back
    towards the anchor shrinks the range again - exactly like in a file manager.
    """
    first, last = sorted((visible_ids.index(anchor_id), visible_ids.index(target_id)))
    return set(base) | set(visible_ids[first:last + 1])


def ctk_font(size: int, bold: bool = False) -> ctk.CTkFont:
    """Creates a CTkFont in the app's font family (must be called after the window exists)."""
    return ctk.CTkFont(family=FONT_FAMILY, size=size, weight="bold" if bold else "normal")


def make_button(parent, text: str, command, kind: str = "secondary", **kwargs) -> ctk.CTkButton:
    """
    Creates a pill-shaped button in one of the app's styles, so all buttons look
    consistent:
        primary   - solid green (main action)
        danger    - solid red (destructive action, e.g. in the delete confirmation)
        secondary - outlined
        ghost     - text only
    """
    styles = {
        "primary": dict(fg_color=COLOR_ACCENT, hover_color=COLOR_ACCENT_HOVER, text_color="#000000"),
        "danger": dict(fg_color=COLOR_DANGER, hover_color=COLOR_DANGER_HOVER, text_color=COLOR_TEXT),
        "secondary": dict(fg_color="transparent", hover_color=COLOR_ROW_HOVER, text_color=COLOR_TEXT,
                          border_width=1, border_color="#727272"),
        "ghost": dict(fg_color="transparent", hover_color=COLOR_ROW_HOVER, text_color=COLOR_SUBTLE),
    }
    button = ctk.CTkButton(
        parent, text=text, command=command, corner_radius=BUTTON_HEIGHT // 2, height=BUTTON_HEIGHT,
        font=ctk_font(FONT_BUTTON, bold=True), **styles[kind], **kwargs
    )
    # CustomTkinter turns the mouse pointer into a "hand" over its buttons. The app
    # keeps the normal arrow everywhere, so it is set explicitly on the button and
    # on the parts it is built from.
    for widget in [button, *button.winfo_children()]:
        try:
            widget.configure(cursor="arrow")
        except (tk.TclError, ValueError, AttributeError):
            pass  # a part without a cursor option - nothing to do
    return button


def configure_library_columns(frame: tk.Frame) -> None:
    """
    Applies the shared column layout to a frame (the header row or one song
    row): column 0 = checkbox, then the flexible title column, then the fixed
    pixel-width columns. Using one function for both guarantees alignment.
    """
    frame.grid_columnconfigure(0, minsize=CHECK_COLUMN_PX)
    for index, (_key, _label, width_px) in enumerate(LIBRARY_COLUMNS, start=1):
        if width_px is None:
            frame.grid_columnconfigure(index, weight=1, minsize=80)  # takes all spare space
        else:
            frame.grid_columnconfigure(index, minsize=width_px)


# ---------------------------------------------------------------------------
# Main window
# ---------------------------------------------------------------------------

class MusicManagerApp(ctk.CTk):
    """
    Main application window. Owns all GUI state and wires user actions to the
    backend modules (db_manager / audio_processor / metadata_parser / exporter).
    """

    def __init__(self):
        # The theme must be chosen BEFORE any widget is created.
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("green")
        super().__init__()

        self.title("Music Manager")
        # Size the window relative to the screen (real pixels, so it always fits,
        # whatever the display scaling is) and center it.
        screen_w, screen_h = self.winfo_screenwidth(), self.winfo_screenheight()
        width, height = min(1600, int(screen_w * 0.95)), min(950, int(screen_h * 0.90))
        self.wm_geometry(f"{width}x{height}+{(screen_w - width) // 2}+{max((screen_h - height) // 2 - 20, 0)}")
        self.minsize(min(900, screen_w - 40), min(560, screen_h - 80))
        self.configure(fg_color=COLOR_BG)

        # Make sure the SQLite schema exists before any panel queries it.
        db_manager.init_db()

        # ----- GUI state (plain Python variables - the single source of truth) -----
        # Playlist currently selected in the sidebar (None = nothing selected).
        # It is only changed by _select_playlist(), deleting a playlist, or when
        # the playlist disappears - never as a side effect of redrawing a list.
        self.selected_playlist_id: Optional[int] = None
        # Ids of the songs whose checkbox is ticked in the library. They stay
        # ticked after "Add", so the same songs can go to another playlist.
        self.checked_song_ids: set[int] = set()
        self.sort_column = "title"
        self.sort_ascending = True

        self._all_songs: list[dict] = []        # whole library, already sorted
        self._visible_song_ids: list[int] = []  # ids shown after the search filter, in order
        self._library_rows: dict[int, dict] = {}   # song id -> its row widgets
        self._playlist_rows: dict[int, dict] = {}  # playlist id -> its sidebar row widgets
        self._playlist_names: dict[int, str] = {}  # playlist id -> name (cache for labels)
        self._header_labels: dict[str, tk.Label] = {}  # column key -> header label (sort arrows)

        # Selection helpers for file-manager style ticking:
        self._anchor_id: Optional[int] = None   # row where a Shift-range starts
        self._cursor_id: Optional[int] = None   # row the keyboard cursor is on (outlined)
        self._range_base: set[int] = set()      # what was ticked when the current range started
        self._hover_song_id: Optional[int] = None  # library row under the mouse
        self._status_job = None  # id of the pending "clear status text" timer

        # Window grid: sidebar | library (stretches) | playlist panel, status bar below.
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_columnconfigure(2, weight=0)
        self.grid_rowconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=0)

        self._build_sidebar()
        self._build_library_panel()
        self._build_playlist_panel()
        self._build_status_bar()

        # Keyboard: arrows move the cursor, Shift+arrows extend the ticked range,
        # Space ticks the cursor row. (Ignored while typing in the search box.)
        self.bind("<Up>", lambda _e: self._on_arrow_key(-1))
        self.bind("<Down>", lambda _e: self._on_arrow_key(1))
        self.bind("<Shift-Up>", lambda _e: self._on_shift_arrow_key(-1))
        self.bind("<Shift-Down>", lambda _e: self._on_shift_arrow_key(1))
        self.bind("<space>", self._on_space_key)

        # Fill everything from the database.
        self.refresh_playlists()
        self._reload_library()
        self.refresh_current_playlist()
        self._update_action_bar()

    # ==================================================================== #
    # STATUS BAR
    # ==================================================================== #

    def _build_status_bar(self):
        """Builds the thin feedback line at the bottom of the window."""
        self.status_label = ctk.CTkLabel(self, text="", anchor="w", height=30,
                                         font=ctk_font(FONT_SMALL), text_color=COLOR_SUBTLE)
        self.status_label.grid(row=1, column=0, columnspan=3, sticky="ew", padx=18, pady=(0, 6))

    def _set_status(self, text: str, error: bool = False):
        """
        Shows a message in the status bar (green = success, red = problem) and
        clears it after 6 seconds. A previous pending timer is cancelled first,
        so an old timer can never erase a newer message.
        """
        if self._status_job is not None:
            self.after_cancel(self._status_job)
        self.status_label.configure(text=text, text_color=COLOR_DANGER if error else COLOR_ACCENT)
        self._status_job = self.after(6000, lambda: self.status_label.configure(text=""))

    # ==================================================================== #
    # SIDEBAR - playlists
    # ==================================================================== #

    def _build_sidebar(self):
        """Builds the left sidebar: logo, playlist list, create/delete buttons."""
        sidebar = ctk.CTkFrame(self, fg_color=COLOR_SIDEBAR, corner_radius=12, width=SIDEBAR_WIDTH)
        sidebar.grid(row=0, column=0, sticky="nsew", padx=(8, 4), pady=(8, 4))
        sidebar.grid_propagate(False)  # keep the fixed width, whatever the playlist names are
        sidebar.grid_columnconfigure(0, weight=1)
        sidebar.grid_rowconfigure(2, weight=1)

        ctk.CTkLabel(sidebar, text="\u266b  Music Manager", font=ctk_font(FONT_LOGO, True),
                     text_color=COLOR_ACCENT, anchor="w").grid(
            row=0, column=0, sticky="ew", padx=18, pady=(20, 14))
        ctk.CTkLabel(sidebar, text="YOUR PLAYLISTS", font=ctk_font(FONT_HEADER, True),
                     text_color=COLOR_SUBTLE, anchor="w").grid(
            row=1, column=0, sticky="ew", padx=18, pady=(0, 6))

        # Scrollable container that holds one row per playlist.
        self.playlists_frame = ctk.CTkScrollableFrame(sidebar, fg_color="transparent")
        self.playlists_frame.grid(row=2, column=0, sticky="nsew", padx=6)
        # Inner frame that owns only our content; we destroy/recreate it instead of
        # touching CTkScrollableFrame's internal widgets directly (which would corrupt the frame).
        self._playlists_inner = tk.Frame(self.playlists_frame, bg=COLOR_SIDEBAR)
        self._playlists_inner.pack(fill="both", expand=True)

        make_button(sidebar, "+  New playlist", self._create_playlist, "primary").grid(
            row=3, column=0, sticky="ew", padx=16, pady=(10, 6))
        make_button(sidebar, "\u2715  Delete playlist", self._delete_playlist, "ghost").grid(
            row=4, column=0, sticky="ew", padx=16, pady=(0, 16))

    def refresh_playlists(self):
        """
        Rebuilds the sidebar rows from the database.

        IMPORTANT: this keeps self.selected_playlist_id untouched (it only
        resets it if that playlist no longer exists) and re-highlights the
        selected row. Rebuilding the list therefore never "forgets" which
        playlist the user is working with.

        We destroy and recreate _playlists_inner (a plain tk.Frame inside the
        CTkScrollableFrame) rather than iterating winfo_children() on the
        scrollable frame itself, because CTkScrollableFrame's internal canvas
        and scrollbar widgets would be included and destroying them corrupts
        the widget, causing the "can't create new playlist after deleting all"
        bug on Windows.
        """
        self._playlists_inner.destroy()
        self._playlists_inner = tk.Frame(self.playlists_frame, bg=COLOR_SIDEBAR)
        self._playlists_inner.pack(fill="both", expand=True)

        self._playlist_rows.clear()
        self._playlist_names.clear()

        playlists = db_manager.get_all_playlists()
        for playlist in playlists:
            self._playlist_names[playlist["id"]] = playlist["name"]
            self._build_playlist_row(playlist)

        if not playlists:
            tk.Label(self._playlists_inner, text="No playlists yet.\nPress \"New playlist\".",
                     bg=COLOR_SIDEBAR, fg=COLOR_SUBTLE, font=(FONT_FAMILY, FONT_BODY),
                     justify="left").pack(anchor="w", padx=12, pady=12)

        # If the selected playlist was deleted, drop the selection.
        if self.selected_playlist_id not in self._playlist_names:
            self.selected_playlist_id = None

        for playlist_id in self._playlist_rows:
            self._paint_playlist_row(playlist_id)

    def _build_playlist_row(self, playlist: dict):
        """Creates one clickable sidebar row: '♫ name' on the left, duration on the right."""
        playlist_id = playlist["id"]
        row = tk.Frame(self._playlists_inner, bg=COLOR_SIDEBAR)
        row.pack(fill="x", pady=1)

        # Pack order matters: the duration is packed first (right side) so it
        # always stays visible, and the name gets whatever space is left.
        duration = tk.Label(row, text=format_duration(db_manager.get_playlist_duration(playlist_id)),
                            bg=COLOR_SIDEBAR, fg=COLOR_SUBTLE, font=(FONT_FAMILY, FONT_SMALL))
        duration.pack(side="right", padx=(0, 10))
        name = tk.Label(row, text=f"\u266b  {shorten(playlist['name'], 16)}", anchor="w",
                        bg=COLOR_SIDEBAR, fg=COLOR_TEXT, font=(FONT_FAMILY, FONT_BODY))
        name.pack(side="left", fill="x", expand=True, padx=(10, 4), pady=11)

        self._playlist_rows[playlist_id] = {"row": row, "name": name, "duration": duration}

        # Click / hover on any part of the row behaves the same.
        for widget in (row, name, duration):
            widget.bind("<Button-1>", lambda _e, pid=playlist_id: self._select_playlist(pid))
            widget.bind("<Enter>", lambda _e, pid=playlist_id: self._paint_playlist_row(pid, hover=True))
            widget.bind("<Leave>", lambda _e, pid=playlist_id: self._paint_playlist_row(pid, hover=False))

    def _paint_playlist_row(self, playlist_id: int, hover: bool = False):
        """Colors a sidebar row: selected = grey background + green name, hover = lighter grey."""
        parts = self._playlist_rows.get(playlist_id)
        if parts is None:
            return  # row was destroyed meanwhile
        is_selected = playlist_id == self.selected_playlist_id
        if is_selected:
            background = COLOR_ROW_SELECTED
        elif hover:
            background = COLOR_ROW_HOVER
        else:
            background = COLOR_SIDEBAR
        for key in ("row", "name", "duration"):
            parts[key].configure(bg=background)
        parts["name"].configure(fg=COLOR_ACCENT if is_selected else COLOR_TEXT)

    def _update_playlist_duration(self, playlist_id: int):
        """Updates ONLY the duration text of one sidebar row (no rebuild, so selection is untouched)."""
        parts = self._playlist_rows.get(playlist_id)
        if parts is not None:
            parts["duration"].configure(
                text=format_duration(db_manager.get_playlist_duration(playlist_id)))

    def _select_playlist(self, playlist_id: int):
        """Makes a playlist the active one and refreshes the panels that depend on it."""
        self.selected_playlist_id = playlist_id
        for other_id in self._playlist_rows:
            self._paint_playlist_row(other_id)
        self.refresh_current_playlist()
        self._update_action_bar()

    def _create_playlist(self):
        """Asks for a name, creates the playlist and selects it right away."""
        name = ask_text(self, "New playlist", "Give your playlist a name:", confirm_text="Create")
        if name is None or not name.strip():
            return  # cancelled or empty
        name = name.strip()
        playlist_id = db_manager.create_playlist(name)
        if playlist_id is None:
            show_message(self, "Name already used", f'A playlist named "{name}" already exists.')
            return
        self.refresh_playlists()
        self._select_playlist(playlist_id)  # the new playlist is ready for adding songs
        self._set_status(f'Created playlist "{name}"')

    def _delete_playlist(self):
        """Deletes the selected playlist (its songs stay in the library), after confirmation."""
        if self.selected_playlist_id is None:
            self._set_status("Select a playlist to delete first.", error=True)
            return
        name = self._playlist_names.get(self.selected_playlist_id, "this playlist")
        if not ask_confirm(self, "Delete playlist",
                           f'Delete "{name}"?\nIts songs stay in your library.'):
            return
        db_manager.delete_playlist(self.selected_playlist_id)
        self.selected_playlist_id = None
        self.refresh_playlists()
        self.refresh_current_playlist()
        self._update_action_bar()
        self._set_status(f'Deleted playlist "{name}"')

    # ==================================================================== #
    # LIBRARY - all songs
    # ==================================================================== #

    def _build_library_panel(self):
        """Builds the center panel: title bar + search, column header, song list, action bar."""
        panel = ctk.CTkFrame(self, fg_color=COLOR_PANEL, corner_radius=12)
        panel.grid(row=0, column=1, sticky="nsew", padx=4, pady=(8, 4))
        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(3, weight=1)  # the song list takes the free height

        # ---- Row 0: title, song count, search box, scan button ----
        top = ctk.CTkFrame(panel, fg_color="transparent")
        top.grid(row=0, column=0, sticky="ew", padx=16, pady=(16, 8))
        top.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(top, text="Your Library", font=ctk_font(FONT_TITLE, True)).grid(row=0, column=0, sticky="w")
        self.library_count_label = ctk.CTkLabel(top, text="", font=ctk_font(FONT_SMALL), text_color=COLOR_SUBTLE)
        self.library_count_label.grid(row=0, column=1, sticky="w", padx=12)

        # The search entry deliberately has no textvariable (CTkEntry hides its
        # placeholder text when one is used); we listen to key releases instead.
        self.search_entry = ctk.CTkEntry(top, placeholder_text="Search title, artist, genre",
                                         width=260, height=BUTTON_HEIGHT, corner_radius=BUTTON_HEIGHT // 2, font=ctk_font(FONT_BODY),
                                         fg_color=COLOR_ROW_HOVER, border_width=0)
        self.search_entry.grid(row=0, column=2, padx=8)
        self.search_entry.bind("<KeyRelease>", lambda _e: self._render_library())
        make_button(top, "\u21bb  Scan folder", self._scan_folder, "secondary").grid(row=0, column=3)
        # Icon-only button: \u21ba re-parses all song titles from filenames
        make_button(top, "\u21ba", self._reparse_all_metadata, "ghost",
                    width=BUTTON_HEIGHT).grid(row=0, column=4, padx=(4, 0))

        # ---- Row 1: column header (click a title to sort) ----
        header = tk.Frame(panel, bg=COLOR_PANEL)
        header.grid(row=1, column=0, sticky="ew", padx=(12, 8))
        configure_library_columns(header)
        header.grid_columnconfigure(len(LIBRARY_COLUMNS) + 1, minsize=SCROLLBAR_SPACER_PX)

        # "Select all" checkbox in the header.
        self.select_all_label = tk.Label(header, text="\u2610", bg=COLOR_PANEL, fg=COLOR_SUBTLE,
                                         font=(FONT_FAMILY, FONT_ICON))
        self.select_all_label.grid(row=0, column=0, pady=6)
        self.select_all_label.bind("<Button-1>", lambda _e: self._toggle_select_all())

        for index, (key, label, _width_px) in enumerate(LIBRARY_COLUMNS, start=1):
            header_label = tk.Label(header, text=label, width=1, bg=COLOR_PANEL, fg=COLOR_SUBTLE,
                                    anchor="e" if key == "duration_seconds" else "w",
                                    font=(FONT_FAMILY, FONT_HEADER, "bold"))
            header_label.grid(row=0, column=index, sticky="ew", padx=(0, 8), pady=6)
            header_label.bind("<Button-1>", lambda _e, k=key: self._sort_by(k))
            self._header_labels[key] = header_label

        # ---- Row 2: thin separator line ----
        tk.Frame(panel, bg=COLOR_LINE, height=1).grid(row=2, column=0, sticky="ew", padx=16)

        # ---- Row 3: the scrollable song list ----
        self.library_list = ctk.CTkScrollableFrame(panel, fg_color="transparent")
        self.library_list.grid(row=3, column=0, sticky="nsew", padx=(8, 8), pady=(2, 0))
        self._library_inner = tk.Frame(self.library_list, bg=COLOR_PANEL)
        self._library_inner.pack(fill="both", expand=True)

        # ---- Row 4: action bar (selection info + buttons, two rows so nothing is hidden) ----
        bar = ctk.CTkFrame(panel, fg_color="transparent")
        bar.grid(row=4, column=0, sticky="ew", padx=16, pady=(4, 10))

        # Top sub-row: selection counter + Clear
        top_bar = ctk.CTkFrame(bar, fg_color="transparent")
        top_bar.pack(fill="x")
        self.selection_label = ctk.CTkLabel(top_bar, text="0 selected", font=ctk_font(FONT_BODY),
                                            text_color=COLOR_SUBTLE)
        self.selection_label.pack(side="left", padx=(0, 8))
        make_button(top_bar, "Clear", self._clear_selection, "ghost", width=80).pack(side="left")

        # Bottom sub-row: Edit | Delete | Add to playlist
        bot_bar = ctk.CTkFrame(bar, fg_color="transparent")
        bot_bar.pack(fill="x", pady=(4, 0))
        make_button(bot_bar, "\u270e  Edit", self._edit_checked_song, "secondary", width=110).pack(
            side="left", padx=(0, 6))
        make_button(bot_bar, "\u2715  Delete", self._delete_checked_songs, "secondary", width=120).pack(
            side="left", padx=(0, 6))
        self.add_button = make_button(bot_bar, "+  Add to playlist",
                                      self._add_checked_to_playlist, "primary")
        self.add_button.pack(side="left", fill="x", expand=True)

    def _reload_library(self):
        """Reads all songs from the database, sorts them, drops stale checks and redraws the list."""
        self._all_songs = sort_songs(db_manager.get_all_songs(), self.sort_column, self.sort_ascending)
        # Forget checked ids of songs that no longer exist (e.g. just deleted).
        self.checked_song_ids &= {song["id"] for song in self._all_songs}
        self._render_library()

    def _render_library(self):
        """
        Redraws the library rows from self._all_songs, applying the search
        filter. Ticked songs keep their check mark because the check state
        lives in self.checked_song_ids, not in the widgets.
        """
        self._library_inner.destroy()
        self._library_inner = tk.Frame(self.library_list, bg=COLOR_PANEL)
        self._library_inner.pack(fill="both", expand=True)
        self._library_rows.clear()
        self._hover_song_id = None  # the row under the mouse (if any) was just destroyed

        # Search: the text must appear in the title / artist / genre / filename.
        query = self.search_entry.get().strip().casefold()
        visible = []
        for song in self._all_songs:
            haystack = " ".join([song["title"] or "", song["artist"] or "",
                                 song["genre"] or "", song["filename"]]).casefold()
            if not query or query in haystack:
                visible.append(song)
        self._visible_song_ids = [song["id"] for song in visible]

        # The keyboard cursor and the range anchor must point at a row that still exists.
        if self._cursor_id not in self._visible_song_ids:
            self._cursor_id = None
        if self._anchor_id not in self._visible_song_ids:
            self._anchor_id = None

        for song in visible:
            self._build_song_row(song)

        if not visible:
            hint = "No songs yet. Press \"Scan folder\" to import your music." if not self._all_songs \
                else "No songs match your search."
            tk.Label(self._library_inner, text=hint, bg=COLOR_PANEL, fg=COLOR_SUBTLE,
                     font=(FONT_FAMILY, FONT_BODY)).pack(pady=40)

        total = len(self._all_songs)
        self.library_count_label.configure(
            text=f"{total} songs" if not query else f"{len(visible)} of {total} songs")
        self._update_sort_arrows()
        self._update_action_bar()

    def _build_song_row(self, song: dict):
        """Creates one library row: [checkbox] title | artist | genre | time."""
        song_id = song["id"]
        # highlightthickness draws the thin outline that marks the keyboard-cursor row.
        row = tk.Frame(self._library_inner, bg=COLOR_PANEL, highlightthickness=2,
                       highlightbackground=COLOR_PANEL)
        row.pack(fill="x")
        configure_library_columns(row)

        check = tk.Label(row, text="\u2610", bg=COLOR_PANEL, fg=COLOR_SUBTLE, font=(FONT_FAMILY, FONT_ICON))
        check.grid(row=0, column=0, pady=ROW_PADDING_PX)
        cells = [check]

        # Text for each column. Fall back to the filename if the title is empty.
        values = {
            "title": song["title"] or song["filename"],
            "artist": song["artist"] or "",
            "genre": song["genre"] or "",
            "duration_seconds": format_duration(song["duration_seconds"]),
        }
        for index, (key, _label, _width_px) in enumerate(LIBRARY_COLUMNS, start=1):
            cell = tk.Label(row, text=values[key], width=1, bg=COLOR_PANEL,
                            fg=COLOR_TEXT if key == "title" else COLOR_SUBTLE,
                            anchor="e" if key == "duration_seconds" else "w",
                            font=(FONT_FAMILY, FONT_BODY if key == "title" else FONT_SMALL))
            # width=1 + sticky="ew": the label only asks for 1 character and is
            # stretched to its column, so long names are clipped, never overflow.
            cell.grid(row=0, column=index, sticky="ew", padx=(0, 8), pady=ROW_PADDING_PX)
            cells.append(cell)

        self._library_rows[song_id] = {"row": row, "cells": cells, "check": check}

        for widget in [row, *cells]:
            widget.bind("<Button-1>", lambda event, sid=song_id: self._on_song_click(event, sid))
            widget.bind("<Double-Button-1>", lambda _e, sid=song_id: self._on_song_double_click(sid))
            widget.bind("<Enter>", lambda _e, sid=song_id: self._on_song_hover(sid, True))
            widget.bind("<Leave>", lambda _e, sid=song_id: self._on_song_hover(sid, False))

        self._paint_song_row(song_id)  # applies the "ticked" look if it was ticked before

    def _paint_song_row(self, song_id: int):
        """
        Colors one row from its current state: ticked (grey + green tick), hovered
        (lighter grey) or normal. The keyboard-cursor row also gets a thin outline.
        """
        parts = self._library_rows.get(song_id)
        if parts is None:
            return  # the row is not on screen (filtered out or destroyed)
        ticked = song_id in self.checked_song_ids
        if ticked:
            background = COLOR_ROW_SELECTED
        elif song_id == self._hover_song_id:
            background = COLOR_ROW_HOVER
        else:
            background = COLOR_PANEL
        outline = COLOR_CURSOR if song_id == self._cursor_id else background
        parts["row"].configure(bg=background, highlightbackground=outline)
        for cell in parts["cells"]:
            cell.configure(bg=background)
        parts["check"].configure(text="\u2611" if ticked else "\u2610",
                                 fg=COLOR_ACCENT if ticked else COLOR_SUBTLE)

    def _repaint_all_song_rows(self):
        """Repaints every visible row (used after clear / select all)."""
        for song_id in self._library_rows:
            self._paint_song_row(song_id)

    def _toggle_song(self, song_id: int):
        """Ticks / unticks one song."""
        if song_id in self.checked_song_ids:
            self.checked_song_ids.discard(song_id)
        else:
            self.checked_song_ids.add(song_id)
        self._paint_song_row(song_id)
        self._update_action_bar()

    def _on_song_hover(self, song_id: int, entering: bool):
        """Mouse enters / leaves a row: remember which row is hovered and repaint it."""
        if entering:
            self._hover_song_id = song_id
        elif self._hover_song_id == song_id:
            self._hover_song_id = None
        self._paint_song_row(song_id)

    def _on_song_click(self, event, song_id: int):
        """
        Click on a row. Plain click ticks / unticks it and makes it the anchor of
        a new range; Shift+click ticks everything between the anchor and this row.
        """
        self.focus_set()  # take the keyboard focus away from the search box so the arrow keys work
        shift_held = bool(event.state & 0x0001)
        if shift_held and self._anchor_id is not None:
            self._extend_selection_to(song_id)
        else:
            self._toggle_song(song_id)
            self._set_anchor(song_id)

    def _set_anchor(self, song_id: int):
        """Starts a new range at this row: remembers what is ticked now and moves the cursor here."""
        self._anchor_id = song_id
        self._range_base = set(self.checked_song_ids)
        self._move_cursor_to(song_id)

    def _move_cursor_to(self, song_id: int):
        """Moves the outlined keyboard-cursor row and scrolls it into view."""
        previous = self._cursor_id
        self._cursor_id = song_id
        if previous is not None and previous != song_id:
            self._paint_song_row(previous)
        self._paint_song_row(song_id)
        self._scroll_row_into_view(song_id)

    def _extend_selection_to(self, target_id: int):
        """
        Ticks the range between the anchor and 'target_id' (on top of whatever was
        ticked before the range started) and moves the cursor to the target.
        Only rows whose state actually changed are repainted, so holding the
        arrow key stays smooth even in a big library.
        """
        ids = self._visible_song_ids
        if target_id not in ids:
            return
        if self._anchor_id not in ids:  # no range started yet: it starts at the target
            self._anchor_id = target_id
            self._range_base = set(self.checked_song_ids)
        new_selection = range_selection(self._range_base, ids, self._anchor_id, target_id)
        changed = self.checked_song_ids ^ new_selection  # rows that flipped state
        self.checked_song_ids = new_selection
        for song_id in changed:
            self._paint_song_row(song_id)
        self._move_cursor_to(target_id)
        self._update_action_bar()

    def _step_from_cursor(self, delta: int) -> int:
        """Returns the id of the visible row 'delta' rows below (+) / above (-) the cursor (clamped)."""
        ids = self._visible_song_ids
        if self._cursor_id in ids:
            index = ids.index(self._cursor_id) + delta
        else:
            index = 0 if delta > 0 else len(ids) - 1  # no cursor yet: start at an end of the list
        return ids[max(0, min(len(ids) - 1, index))]

    def _typing_in_entry(self) -> bool:
        """True while a text box has the keyboard focus (then the arrow/space keys belong to it)."""
        try:
            return isinstance(self.focus_get(), tk.Entry)
        except KeyError:  # Tk can report a focus widget that CustomTkinter does not know
            return False

    def _on_arrow_key(self, delta: int):
        """Up / Down: moves the keyboard cursor one row without changing what is ticked."""
        if self._typing_in_entry() or not self._visible_song_ids:
            return None
        self._set_anchor(self._step_from_cursor(delta))
        return "break"

    def _on_shift_arrow_key(self, delta: int):
        """Shift+Up / Shift+Down: extends the ticked range by one row, like in a file manager."""
        if self._typing_in_entry() or not self._visible_song_ids:
            return None
        self._extend_selection_to(self._step_from_cursor(delta))
        return "break"

    def _on_space_key(self, _event=None):
        """Space: ticks / unticks the row the keyboard cursor is on."""
        if self._typing_in_entry() or self._cursor_id is None:
            return None
        self._toggle_song(self._cursor_id)
        self._set_anchor(self._cursor_id)
        return "break"

    def _scroll_row_into_view(self, song_id: int):
        """Scrolls the library list just enough to make one row fully visible."""
        parts = self._library_rows.get(song_id)
        canvas = getattr(self.library_list, "_parent_canvas", None)  # CustomTkinter's inner canvas
        if parts is None or canvas is None:
            return
        try:
            self.update_idletasks()  # make sure row positions are up to date
            content_height = self._library_inner.winfo_height()
            view_height = canvas.winfo_height()
            if content_height <= view_height:
                return  # everything fits - nothing to scroll
            row = parts["row"]
            top, bottom = row.winfo_y(), row.winfo_y() + row.winfo_height()
            first, last = canvas.yview()  # visible part as fractions of the content
            if top < first * content_height:
                canvas.yview_moveto(top / content_height)
            elif bottom > last * content_height:
                canvas.yview_moveto((bottom - view_height) / content_height)
        except tk.TclError:
            pass  # scrolling is cosmetic

    def _on_song_double_click(self, song_id: int):
        """
        Double-click opens the edit dialog. The first click of a double-click
        already ticked the row, so it is toggled back to leave the selection
        exactly as it was before the double-click.
        """
        self._toggle_song(song_id)
        self._set_anchor(song_id)
        self._edit_song(song_id)

    def _toggle_select_all(self):
        """Ticks every visible song, or unticks them all if they were all ticked already."""
        visible = self._visible_song_ids
        if not visible:
            return
        if all(song_id in self.checked_song_ids for song_id in visible):
            self.checked_song_ids.difference_update(visible)
        else:
            self.checked_song_ids.update(visible)
        self._range_base = set(self.checked_song_ids)
        self._repaint_all_song_rows()
        self._update_action_bar()

    def _clear_selection(self):
        """Unticks all songs."""
        self.checked_song_ids.clear()
        self._range_base = set()
        self._repaint_all_song_rows()
        self._update_action_bar()

    def _sort_by(self, column: str):
        """Header click: sort by that column; clicking the same column again reverses the order."""
        if column == self.sort_column:
            self.sort_ascending = not self.sort_ascending
        else:
            self.sort_column = column
            self.sort_ascending = True
        self._all_songs = sort_songs(self._all_songs, self.sort_column, self.sort_ascending)
        self._render_library()

    def _update_sort_arrows(self):
        """Shows an arrow (up = A-Z / small-first, down = reverse) next to the active sort column."""
        arrow = " \u25b2" if self.sort_ascending else " \u25bc"
        for key, label, _width_px in LIBRARY_COLUMNS:
            is_active = key == self.sort_column
            self._header_labels[key].configure(
                text=label + (arrow if is_active else ""),
                fg=COLOR_ACCENT if is_active else COLOR_SUBTLE)

    def _update_action_bar(self):
        """
        Refreshes the texts that depend on the selection: the "N selected"
        counter, the "select all" tick, and the green button, which names the
        target playlist (e.g. 'Add 3 to "Workout"').
        """
        count = len(self.checked_song_ids)
        self.selection_label.configure(text=f"{count} selected")

        visible = self._visible_song_ids
        all_ticked = bool(visible) and all(song_id in self.checked_song_ids for song_id in visible)
        self.select_all_label.configure(text="\u2611" if all_ticked else "\u2610",
                                        fg=COLOR_ACCENT if all_ticked else COLOR_SUBTLE)

        playlist_name = self._playlist_names.get(self.selected_playlist_id)
        if playlist_name is None:
            text = "+  Add to playlist"
        elif count:
            text = f'+  Add {count} to "{shorten(playlist_name, 12)}"'
        else:
            text = f'+  Add to "{shorten(playlist_name, 12)}"'
        self.add_button.configure(text=text)

    def _scan_folder(self):
        """
        Lets the user pick a folder, scans it for audio files (audio_processor),
        guesses title/artist from each filename (metadata_parser) and stores
        the songs (db_manager). Songs already in the database keep their
        existing, possibly hand-edited, metadata.
        """
        folder = filedialog.askdirectory(title="Select your music folder")
        if not folder:
            return
        folder_path = Path(folder)

        songs = audio_processor.process_folder(folder_path)
        for song in songs:
            parsed = metadata_parser.parse_filename(song["filename"])
            db_manager.add_song(
                file_path=song["file_path"],
                filename=song["filename"],
                title=parsed["title"],
                artist=parsed["artist"],
                genre=parsed["genre"],
                duration_seconds=song["duration_seconds"],
            )

        self._reload_library()
        self._set_status(f"Scanned {len(songs)} audio file(s) in {folder_path.name}")

    def _reparse_all_metadata(self):
        """
        Re-runs the filename parser on every song in the library and overwrites
        its title / artist / genre.  Use this after importing songs under the
        old "Artist - Title" convention so they are corrected to "Title - Artist"
        without needing to delete and re-scan the whole library.
        Songs you have edited manually will also be overwritten, so a
        confirmation dialog warns the user first.
        """
        total = len(self._all_songs)
        if total == 0:
            self._set_status("No songs in the library to re-parse.", error=True)
            return
        if not ask_confirm(
            self,
            "Re-parse all titles",
            f"This will re-read the title and artist for all {total} songs "
            f"from their filenames using the \"Title – Artist\" format.\n\n"
            f"Any titles or artists you have edited manually will be overwritten.\n"
            f"Are you sure?",
            confirm_text="Re-parse",
            danger=False,
        ):
            return
        updated = db_manager.reparse_all_metadata(metadata_parser.parse_filename)
        self._reload_library()
        self.refresh_current_playlist()
        self._set_status(f"Re-parsed {updated} songs from their filenames")

    def _edit_checked_song(self):
        """'Edit' button: works when exactly one song is ticked."""
        if len(self.checked_song_ids) != 1:
            self._set_status("Tick exactly one song to edit it (or double-click a song).", error=True)
            return
        self._edit_song(next(iter(self.checked_song_ids)))

    def _edit_song(self, song_id: int):
        """Opens the edit dialog for one song."""
        song = db_manager.get_song_by_id(song_id)
        if song is not None:
            EditMetadataDialog(self, song, on_save=self._on_metadata_saved)

    def _on_metadata_saved(self, song_id: int, title: str, artist: str, genre: str):
        """Called by the edit dialog: saves the new metadata and refreshes everything that shows it."""
        db_manager.update_song_metadata(song_id, title, artist, genre)
        self._reload_library()
        self.refresh_current_playlist()  # the playlist panel shows titles/artists too
        self._set_status("Song details saved")

    def _delete_checked_songs(self):
        """Deletes all ticked songs from the library (and from every playlist), after confirmation."""
        if not self.checked_song_ids:
            self._set_status("Tick one or more songs to delete first.", error=True)
            return
        count = len(self.checked_song_ids)
        result = ask_confirm(self, "Delete songs",
                           f"Remove {count} song(s) from the library?\n"
                           "The audio files on your computer are not deleted.",
                           confirm_text="Remove")
        if not result:
            return
        for song_id in list(self.checked_song_ids):
            db_manager.delete_song(song_id)
        self.checked_song_ids.clear()
        self._reload_library()
        self.refresh_playlists()          # playlist durations changed (selection is preserved)
        self.refresh_current_playlist()
        self._set_status(f"Removed {count} song(s) from the library")

    def _add_checked_to_playlist(self):
        """
        Adds ALL ticked songs to the selected playlist in one go, then unticks them.

        Only the parts that actually changed are refreshed: the playlist panel and
        ONE duration label in the sidebar. The selected playlist stays selected, so
        the user can immediately tick more songs without choosing it again.
        """
        if self.selected_playlist_id is None:
            self._set_status("Select a playlist on the left first.", error=True)
            return
        if not self.checked_song_ids:
            self._set_status("Tick one or more songs in the library first.", error=True)
            return

        # Keep the on-screen order: the playlist will follow the current sort.
        ordered_ids = [song["id"] for song in self._all_songs if song["id"] in self.checked_song_ids]
        added, skipped = db_manager.add_songs_to_playlist(self.selected_playlist_id, ordered_ids)

        self.refresh_current_playlist()
        self._update_playlist_duration(self.selected_playlist_id)
        self._clear_selection()  # the songs are in the playlist now - untick them

        name = self._playlist_names.get(self.selected_playlist_id, "playlist")
        message = f'Added {added} song(s) to "{name}"'
        if skipped:
            message += f" ({skipped} already there)"
        self._set_status(message)

    # ==================================================================== #
    # PLAYLIST PANEL (right)
    # ==================================================================== #

    def _build_playlist_panel(self):
        """Builds the right panel: playlist name, stats, song list and the export button."""
        panel = ctk.CTkFrame(self, fg_color=COLOR_PANEL, corner_radius=12, width=PLAYLIST_PANEL_WIDTH)
        panel.grid(row=0, column=2, sticky="nsew", padx=(4, 8), pady=(8, 4))
        panel.grid_propagate(False)
        panel.grid_columnconfigure(0, weight=1)
        panel.grid_rowconfigure(2, weight=1)

        self.playlist_title_label = ctk.CTkLabel(panel, text="No playlist selected", anchor="w",
                                                 font=ctk_font(FONT_TITLE, True), wraplength=PLAYLIST_PANEL_WIDTH - 40)
        self.playlist_title_label.grid(row=0, column=0, sticky="ew", padx=18, pady=(18, 0))
        self.playlist_meta_label = ctk.CTkLabel(panel, text="", anchor="w", font=ctk_font(FONT_SMALL),
                                                text_color=COLOR_SUBTLE)
        self.playlist_meta_label.grid(row=1, column=0, sticky="ew", padx=18, pady=(2, 10))

        self.playlist_list = ctk.CTkScrollableFrame(panel, fg_color="transparent")
        self.playlist_list.grid(row=2, column=0, sticky="nsew", padx=(8, 8))
        self._playlist_songs_inner = tk.Frame(self.playlist_list, bg=COLOR_PANEL)
        self._playlist_songs_inner.pack(fill="both", expand=True)

        make_button(panel, "\u21e9  Export to USB", self._export_playlist, "primary").grid(
            row=3, column=0, sticky="ew", padx=18, pady=(10, 16))

    def refresh_current_playlist(self):
        """Redraws the right panel for the selected playlist (songs shown in export order)."""
        self._playlist_songs_inner.destroy()
        self._playlist_songs_inner = tk.Frame(self.playlist_list, bg=COLOR_PANEL)
        self._playlist_songs_inner.pack(fill="both", expand=True)

        if self.selected_playlist_id is None:
            self.playlist_title_label.configure(text="No playlist selected")
            self.playlist_meta_label.configure(text="Pick or create a playlist on the left.")
            return

        songs = db_manager.get_playlist_songs(self.selected_playlist_id)
        total = db_manager.get_playlist_duration(self.selected_playlist_id)
        self.playlist_title_label.configure(
            text=self._playlist_names.get(self.selected_playlist_id, "Playlist"))
        self.playlist_meta_label.configure(text=f"{len(songs)} songs  \u2022  {format_duration(total)}")

        if not songs:
            tk.Label(self._playlist_songs_inner, text="This playlist is empty.\nTick songs in the library\n"
                                              "and press the green button.",
                     bg=COLOR_PANEL, fg=COLOR_SUBTLE, font=(FONT_FAMILY, FONT_BODY),
                     justify="left").pack(anchor="w", padx=10, pady=20)
            return

        for index, song in enumerate(songs, start=1):
            self._build_playlist_song_row(index, song)

    def _build_playlist_song_row(self, index: int, song: dict):
        """Creates one row of the right panel: number, title + artist, time and a remove (x) button."""
        row = tk.Frame(self._playlist_songs_inner, bg=COLOR_PANEL)
        row.pack(fill="x", pady=1)

        # Pack order: right-hand widgets first so they never get pushed out by long titles.
        remove = tk.Label(row, text="\u2715", bg=COLOR_PANEL, fg=COLOR_SUBTLE,
                          font=(FONT_FAMILY, FONT_BODY))
        remove.pack(side="right", padx=(4, 10))
        remove.bind("<Enter>", lambda _e, w=remove: w.configure(fg=COLOR_DANGER))
        remove.bind("<Leave>", lambda _e, w=remove: w.configure(fg=COLOR_SUBTLE))
        remove.bind("<Button-1>", lambda _e, sid=song["id"]: self._remove_from_playlist(sid))

        tk.Label(row, text=format_duration(song["duration_seconds"]), bg=COLOR_PANEL,
                 fg=COLOR_SUBTLE, font=(FONT_FAMILY, FONT_SMALL)).pack(side="right")
        tk.Label(row, text=str(index), width=3, bg=COLOR_PANEL, fg=COLOR_SUBTLE,
                 font=(FONT_FAMILY, FONT_BODY)).pack(side="left", padx=(4, 0))

        text_block = tk.Frame(row, bg=COLOR_PANEL)
        text_block.pack(side="left", fill="x", expand=True, padx=6, pady=8)
        tk.Label(text_block, text=song["title"] or song["filename"], anchor="w", bg=COLOR_PANEL,
                 fg=COLOR_TEXT, font=(FONT_FAMILY, FONT_BODY)).pack(fill="x")
        tk.Label(text_block, text=song["artist"] or "Unknown artist", anchor="w", bg=COLOR_PANEL,
                 fg=COLOR_SUBTLE, font=(FONT_FAMILY, FONT_SMALL)).pack(fill="x")

    def _remove_from_playlist(self, song_id: int):
        """Removes one song from the selected playlist (it stays in the library)."""
        if self.selected_playlist_id is None:
            return
        db_manager.remove_song_from_playlist(self.selected_playlist_id, song_id)
        self._update_playlist_duration(self.selected_playlist_id)
        # The clicked "x" belongs to a row that is about to be destroyed, so the
        # redraw is scheduled for when the click handling has finished.
        self.after_idle(self.refresh_current_playlist)
        self._set_status("Removed from playlist")

    def _export_playlist(self):
        """Copies the selected playlist's songs straight into a folder the user picks (e.g. the USB drive)."""
        if self.selected_playlist_id is None:
            self._set_status("Select a playlist to export first.", error=True)
            return

        destination = filedialog.askdirectory(title="Select destination (e.g. your USB drive)")
        if not destination:
            return

        try:
            summary = exporter.export_playlist(
                self.selected_playlist_id, Path(destination),
                progress_callback=self._on_export_progress)
        except Exception as error:
            show_message(self, "Export failed", str(error))
            return

        self._set_status(f"Copied {summary['copied_count']} song(s) to {summary['destination_folder']}")
        if summary["failed"]:
            shown = summary["failed"][:8]  # keep the dialog a sensible size
            lines = "\n".join(f"\u2022 {item['filename']}: {item['error']}" for item in shown)
            if len(summary["failed"]) > len(shown):
                lines += f"\n\u2026 and {len(summary['failed']) - len(shown)} more"
            show_message(self, "Some songs were not copied",
                         f"{len(summary['failed'])} file(s) failed:\n\n{lines}", error=False)

    def _on_export_progress(self, current: int, total: int, filename: str):
        """Progress callback from exporter.py: shows 'Copying 3/12 ...' and lets the window repaint."""
        self._set_status(f"Copying {current}/{total}: {filename}")
        self.update_idletasks()


# ---------------------------------------------------------------------------
# Pop-up windows - all built on ThemedDialog, so they look like one family
# ---------------------------------------------------------------------------

class ThemedDialog(tk.Toplevel):
    """
    Base class of every pop-up window in the app (confirmations, messages, text
    input, song editing).

    Uses plain tk.Toplevel (NOT ctk.CTkToplevel) on purpose: CTkToplevel runs
    its own internal after() calls that re-show a withdrawn window, which makes
    it impossible to reliably call grab_set() before the user can click — the
    grab arrives too late on Windows and every dialog silently returns None.
    tk.Toplevel has no such internal timer, so we can withdraw(), build, then
    deiconify()+grab_set() in one synchronous sequence inside _finish().
    The widgets inside (labels, frames) are plain tk widgets with explicit
    colors; the interactive ones (buttons, entries) are still CTk so they
    keep the pill style.
    """

    def __init__(self, parent, title: str, width: int, heading_color: str = COLOR_TEXT):
        super().__init__(parent)
        self.withdraw()            # hide until _finish() shows it
        self.title(title)
        self.configure(bg=COLOR_PANEL)
        self.resizable(False, False)
        self.transient(parent)
        self.result = None
        self.initial_focus = None

        # invisible spacer that forces the window to be at least `width` px wide
        tk.Frame(self, width=width, height=1, bg=COLOR_PANEL).pack()
        tk.Label(self, text=title, bg=COLOR_PANEL, fg=heading_color,
                 font=(FONT_FAMILY, FONT_TITLE - 4, "bold"),
                 anchor="w", justify="left").pack(fill="x", padx=28, pady=(24, 10))
        self.body = tk.Frame(self, bg=COLOR_PANEL)
        self.body.pack(fill="both", expand=True, padx=28)
        self.button_row = tk.Frame(self, bg=COLOR_PANEL)
        self.button_row.pack(fill="x", padx=28, pady=(14, 24))

        self.protocol("WM_DELETE_WINDOW", self._cancel)
        self.bind("<Escape>", lambda _e: self._cancel())

    def _finish(self):
        """
        Sizes + centers the window, makes it visible, then sets the grab.
        We call update() (not just update_idletasks()) so Windows has time to
        actually map the window before grab_set() is called — otherwise the
        grab silently fails and the dialog closes immediately on any click.

        Manual centering is used instead of tk::PlaceWindow because
        tk.Toplevel in Python 3.13 does not expose .eval(), causing an
        AttributeError that Tkinter's callback handler swallows silently —
        making dialogs appear to do nothing.
        """
        self.update_idletasks()
        # Size the window to its requested dimensions.
        w = self.winfo_reqwidth()
        h = self.winfo_reqheight()
        # Center over the parent window.
        px = self.master.winfo_x() + (self.master.winfo_width() - w) // 2
        py = self.master.winfo_y() + (self.master.winfo_height() - h) // 2
        self.wm_geometry(f"{w}x{h}+{max(0, px)}+{max(0, py)}")
        self.deiconify()
        self.update()          # let Windows fully map the window before grab
        try:
            self.grab_set()
        except tk.TclError:
            pass
        self.focus_force()
        if self.initial_focus is not None:
            self.initial_focus.focus_set()

    def _cancel(self):
        """Closes the dialog without a result (Esc, the window's close button, Cancel)."""
        self.result = None
        self.destroy()


class ConfirmDialog(ThemedDialog):
    """Yes / no question. result is True only when the confirm button was pressed."""

    def __init__(self, parent, title: str, message: str, confirm_text: str, danger: bool):
        super().__init__(parent, title, width=520)
        tk.Label(self.body, text=message, bg=COLOR_PANEL, fg=COLOR_SUBTLE,
                 font=(FONT_FAMILY, FONT_BODY), wraplength=460,
                 justify="left", anchor="w").pack(fill="x", pady=(0, 8))
        make_button(self.button_row, confirm_text, self._confirm,
                    "danger" if danger else "primary", width=140).pack(side="right")
        make_button(self.button_row, "Cancel", self._cancel, "ghost", width=110).pack(
            side="right", padx=(0, 10))
        self.bind("<Return>", lambda _e: self._confirm())
        self._finish()

    def _confirm(self):
        """Confirm button / Enter: reports 'yes' and closes."""
        self.result = True
        self.destroy()


class MessageDialog(ThemedDialog):
    """Information / error text with a single OK button (red heading for errors)."""

    def __init__(self, parent, title: str, message: str, error: bool):
        super().__init__(parent, title, width=560, heading_color=COLOR_DANGER if error else COLOR_TEXT)
        tk.Label(self.body, text=message, bg=COLOR_PANEL, fg=COLOR_SUBTLE,
                 font=(FONT_FAMILY, FONT_BODY), wraplength=500,
                 justify="left", anchor="w").pack(fill="x", pady=(0, 8))
        make_button(self.button_row, "OK", self.destroy, "primary", width=120).pack(side="right")
        self.bind("<Return>", lambda _e: self.destroy())
        self._finish()


class TextInputDialog(ThemedDialog):
    """Asks for one line of text. result is the typed text, or None if cancelled."""

    def __init__(self, parent, title: str, prompt: str, confirm_text: str):
        super().__init__(parent, title, width=520)
        tk.Label(self.body, text=prompt, bg=COLOR_PANEL, fg=COLOR_SUBTLE,
                 font=(FONT_FAMILY, FONT_BODY), anchor="w").pack(fill="x", pady=(0, 8))
        self.entry = ctk.CTkEntry(self.body, height=BUTTON_HEIGHT, corner_radius=10,
                                  fg_color=COLOR_ROW_HOVER, border_width=0, font=ctk_font(FONT_BODY))
        self.entry.pack(fill="x", pady=(0, 8))
        self.initial_focus = self.entry
        make_button(self.button_row, confirm_text, self._confirm, "primary", width=140).pack(side="right")
        make_button(self.button_row, "Cancel", self._cancel, "ghost", width=110).pack(
            side="right", padx=(0, 10))
        self.bind("<Return>", lambda _e: self._confirm())
        self._finish()

    def _confirm(self):
        """OK button / Enter: stores the typed text and closes."""
        self.result = self.entry.get()
        self.destroy()


class EditMetadataDialog(ThemedDialog):
    """Popup for manually editing one song's title, artist and genre."""

    def __init__(self, parent: MusicManagerApp, song: dict, on_save):
        super().__init__(parent, "Edit song", width=580)
        self.song_id = song["id"]
        self.on_save = on_save  # callback signature: on_save(song_id, title, artist, genre)

        tk.Label(self.body, text=song["filename"], bg=COLOR_PANEL, fg=COLOR_SUBTLE,
                 font=(FONT_FAMILY, FONT_SMALL), wraplength=520,
                 justify="left", anchor="w").pack(fill="x", pady=(0, 12))
        self.title_entry = self._add_field("Title", song["title"])
        self.artist_entry = self._add_field("Artist", song["artist"])
        self.genre_entry = self._add_field("Genre", song["genre"])
        self.initial_focus = self.title_entry

        make_button(self.button_row, "Save", self._save, "primary", width=130).pack(side="right")
        make_button(self.button_row, "Cancel", self._cancel, "ghost", width=110).pack(
            side="right", padx=(0, 10))
        self.bind("<Return>", lambda _e: self._save())
        self._finish()

    def _add_field(self, label_text: str, initial_value: str) -> ctk.CTkEntry:
        """Adds a label + entry pair for one metadata field, pre-filled with its current value."""
        tk.Label(self.body, text=label_text, bg=COLOR_PANEL, fg=COLOR_SUBTLE,
                 font=(FONT_FAMILY, FONT_SMALL, "bold"), anchor="w").pack(fill="x")
        entry = ctk.CTkEntry(self.body, height=BUTTON_HEIGHT, corner_radius=10,
                             fg_color=COLOR_ROW_HOVER, border_width=0, font=ctk_font(FONT_BODY))
        entry.insert(0, initial_value or "")
        entry.pack(fill="x", pady=(2, 12))
        return entry

    def _save(self):
        """Reads the three fields, reports them through the callback and closes the dialog."""
        self.on_save(
            self.song_id,
            self.title_entry.get().strip(),
            self.artist_entry.get().strip(),
            self.genre_entry.get().strip(),
        )
        self.destroy()


def ask_confirm(parent, title: str, message: str, confirm_text: str = "Delete", danger: bool = True) -> bool:
    """Shows a themed yes/no dialog, waits for the answer and returns True if the user confirmed."""
    dialog = ConfirmDialog(parent, title, message, confirm_text, danger)
    parent.wait_window(dialog)
    return dialog.result is True


def show_message(parent, title: str, message: str, error: bool = True) -> None:
    """Shows a themed message (red heading when error=True) and waits until it is closed."""
    dialog = MessageDialog(parent, title, message, error)
    parent.wait_window(dialog)


def ask_text(parent, title: str, prompt: str, confirm_text: str = "OK") -> Optional[str]:
    """Shows a themed one-line input dialog and returns the typed text (None if cancelled)."""
    dialog = TextInputDialog(parent, title, prompt, confirm_text)
    parent.wait_window(dialog)
    return dialog.result
