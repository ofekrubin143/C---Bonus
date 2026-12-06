================================================================================
                        C-Python Bridge & Music Manager
                                C Bonus Project
================================================================================

A multi-part project combining C algorithms exposed to Python via `ctypes`,
interactive memory/pointer sorting visualizers, and a full-featured desktop
Music Manager built with Python, CustomTkinter, and SQLite.


--------------------------------------------------------------------------------
1. Exercise Implementation
--------------------------------------------------------------------------------

Both core parts of the C-to-Python exercise were implemented, along with tests
and visualizers:

  [Part A] Fibonacci C-Python Bridge (`FIB/`)
  -------------------------------------------
  * Implemented recursive `CFib(int n)` in C (`fib.c` / `fib.h`) and compiled
    it into a shared library (`fib.dll`).
  * Built a Python `ctypes` wrapper (`fib_module.py`) exposing `fib(n: int)`
    with explicit `argtypes` and `restype` (`c_int`) declarations.
  * Added `main.py` for quick execution and `test_edge_cases.py` to examine
    base cases (`0`, `1`, `2`, `10`), the 32-bit signed integer overflow boundary
    (`fib(46)` vs. `fib(47)`), invalid Python types (`float`, `str`, `None`),
    `c_int` truncation (`2**31`), and stack-overflow safety considerations.

  [Part B] Bus Line Sorting C-Python Bridge & Visualizers (`Sort/`)
  -----------------------------------------------------------------
  * C Core (`sort_bus_lines.c`, `sort_bus_lines.h`, `main.c`):
      - `bus_bubble_sort`: recursive Bubble Sort by `name` (lexicographical).
      - `bus_quick_sort` & `partition`: recursive QuickSort supporting three
        `SortType` criteria (`DISTANCE`, `DURATION`, `FREQUENCY`).
      - Full CLI program with input validation and an 8-check `test` suite.
  * Python `ctypes` Binding (`sort_bus_lines_binding.py`):
      - Mirrors the C `BusLine` struct (`char name[21]`, `int distance`,
        `int duration`, `int frequency`) and `SortType` enum (`IntEnum`) without
        reimplementing sorting logic in Python.
      - Enforces input/safety guards (`MAX_SAFE_ELEMENTS = 10_000` to prevent C
        recursion stack overflow, plus `SortType` validation).
  * Python CLI Application (`bus_app.py`):
      - Mirrors `main.c`'s CLI modes (`distance`, `duration`, `frequency`,
        `name`, `test`) and strict ASCII validation (`'0'-'9'`, `'a'-'z'`),
        delegating all sorting operations to `sort_bus_lines.dll`.
  * Unit Test Suite (`test_binding.py`):
      - Comprehensive `unittest` suite covering DLL loading, struct/enum
        layout, all 4 sort modes, edge cases, data integrity, Unicode bypass
        prevention, and recursion-guard limits.
  * Sorting & Pointer Visualizers (`visualize.c`, `visualize.py`, `Sort/gui/`):
      - Terminal visualizers (`visualize.c` and `visualize.py`) illustrating
        contiguous `BusLine` memory addresses and pointer arithmetic step by
        step.
      - Tkinter animated Sort Visualizer GUI (`Sort/gui/main.py`, `app.py`,
        `stepper.py`, `c_bridge.py`) with 60 FPS swap animations, a contiguous
        memory strip with pointer arrows, playback controls (Play/Pause, step
        forward/back, speed control), and live C library validation via
        `c_bridge.py`.


--------------------------------------------------------------------------------
2. Extension: Music Manager (`music_player/`)
--------------------------------------------------------------------------------

As our project extension, we built a Spotify-inspired dark-themed desktop
Music Manager designed to organize local audio libraries, curate ordered
playlists, and export tracks cleanly to sequential MP3 players / USB headphones
that do not support `.m3u` playlist files.

Key Technical Components & Features:

  * Three-Panel CustomTkinter GUI (`gui.py`)
      - Left Sidebar: Create, select, and delete playlists while tracking live
        track counts and total playlist durations.
      - Center Library Panel: Built with lightweight `tk.Frame` and `tk.Label`
        rows (instead of `ttk.Treeview` or heavy canvas widgets) for smooth
        rendering and consistent dark styling across large libraries.
      - Right Playlist Panel: Displays the selected playlist's tracks in exact
        playback/export order with individual remove buttons, total duration,
        and one-click USB export.
      - Bottom Status Bar & Themed Modal Dialogs (`ThemedDialog`): Non-intrusive
        feedback bar and unified dark-mode dialogs for confirmations, text
        prompts, and metadata editing (`EditMetadataDialog`).

  * Custom Quicksort & Live Library Search (`gui.py`)
      - Interactive column sorting (`Title`, `Artist`, `Genre`, `Time`) powered
        by a custom recursive Quicksort (`_quicksort` / `sort_songs`) using a
        median-of-three pivot strategy to avoid O(n^2) behavior on nearly-sorted
        libraries.
      - Empty metadata fields are consistently pushed to the bottom in both
        ascending and descending order, with case-insensitive `Title` sorting as
        a deterministic tie-breaker.
      - Instant key-release filtering across `title`, `artist`, and `genre`.

  * File-Manager Style Multi-Selection & Keyboard Navigation (`gui.py`)
      - Supports checkbox ticking, `Shift+Click` range selection
        (`range_selection`), `Select All` / `Clear`, `Up`/`Down` cursor
        movement, `Shift+Up`/`Shift+Down` range extension, `Space` to toggle
        the focused row, and double-click (or `Edit`) to modify track metadata.

  * Recursive Audio Scanning & Duration Extraction (`audio_processor.py`)
      - Recursively walks any selected folder (`Path.rglob("*")`) for `.mp3`,
        `.flac`, and `.wav` files (`SUPPORTED_EXTENSIONS`).
      - Uses `mutagen.File()` to auto-detect formats and extract whole-second
        durations, logging and skipping unreadable/corrupted files without
        interrupting the library scan.

  * Extensible Filename Metadata Parser (`metadata_parser.py`)
      - `parse_filename_basic()` cleans file extensions and OS duplicate
        suffixes (e.g., ` (1)`), then splits on common separator patterns
        (` - `, en/em dashes, or `/`).
      - Includes an extensible `parse_filename_ai()` skeleton intended for
        future LLM (Google Gemini) integration on delimiter-less or mixed
        Hebrew/English filenames, with automatic fallback to the basic parser.

  * Relational SQLite Persistence (`db_manager.py`)
      - Automatically initializes `music_player/data/music_manager.db` with
        foreign keys enabled (`PRAGMA foreign_keys = ON`).
      - Three normalized tables: `songs` (unique `file_path`), `playlists`
        (unique `name`), and `playlist_songs` (many-to-many junction table with
        a `position` column and `ON DELETE CASCADE`).
      - Prevents duplicate entries in playlists and calculates total playlist
        duration in real time via SQL `SUM()`.

  * Sequential USB / Device Exporter (`exporter.py`)
      - Copies playlist tracks directly into the target destination root (no
        sub-folder created, no `.m3u` file generated) in exact `position` order.
      - Uses `shutil.copy2()` to preserve original filenames and file metadata
        timestamps in copy order, guards against case-insensitive filename
        collisions, reports progress to the GUI status bar via a callback, and
        collects per-file errors without aborting the export.


--------------------------------------------------------------------------------
3. Code Structure
--------------------------------------------------------------------------------

  C---Bonus/
  |-- README.txt                     Project overview, guide, and links
  |-- .vscode/
  |   `-- tasks.json                 VS Code C/C++ build task configuration
  |
  |-- FIB/                           Part 1: Fibonacci C-Python bridge
  |   |-- fib.h / fib.c              C header and recursive CFib implementation
  |   |-- fib.dll                    Compiled Windows shared library
  |   |-- fib_module.py              ctypes wrapper exposing fib(n)
  |   |-- main.py                    Simple demo script calling fib(10)
  |   `-- test_edge_cases.py         Edge-case & overflow boundary tests
  |
  |-- Sort/                          Part 2: BusLine sorting bridge & visualizers
  |   |-- sort_bus_lines.h           BusLine struct, SortType enum, prototypes
  |   |-- sort_bus_lines.c           bus_bubble_sort, partition, bus_quick_sort
  |   |-- main.c                     Original C CLI application & test runner
  |   |-- sort_bus_lines.dll / .lib  Compiled Windows shared library & import lib
  |   |-- sort_bus_lines_binding.py  ctypes binding with BusLine & safety guards
  |   |-- bus_app.py                 Python CLI mirroring main.c via C DLL
  |   |-- test_binding.py            unittest suite for binding & validation
  |   |-- visualize.c                C terminal visualizer for pointers & layout
  |   |-- visualize.py               Python terminal visualizer for pointers
  |   `-- gui/                       Animated BusLine Sort Visualizer GUI
  |       |-- main.py                GUI launcher
  |       |-- app.py                 Tkinter canvas, animations, memory strip
  |       |-- stepper.py             Step-by-step algorithm state generator
  |       |-- c_bridge.py            gcc auto-compiler & ctypes verifier
  |       `-- libsort.so             Shared library for Unix/gcc C bridge
  |
  `-- music_player/                  Extension: Desktop Music Manager
      |-- main.py                    App entry point (DB init + GUI launch)
      |-- gui.py                     CustomTkinter 3-panel UI, sorting & dialogs
      |-- db_manager.py              SQLite schema, CRUD, ordered playlists
      |-- audio_processor.py         Recursive folder scanner & mutagen durations
      |-- metadata_parser.py         Regex filename parser + AI parser skeleton
      |-- exporter.py                Ordered USB/folder track exporter
      |-- test_run.py                Quick manual DB/scan/export test script
      `-- data/                      Created at runtime for music_manager.db


--------------------------------------------------------------------------------
4. Setup & Running Instructions
--------------------------------------------------------------------------------

  Prerequisites
  -------------
  * Python 3.10+ (tested on Windows; `FIB` and `Sort` use only the Python
    standard library).
  * For the Music Manager (`music_player/`), install the two third-party
    packages:
      pip install customtkinter mutagen
  * Optional: `gcc` (MinGW on Windows / GCC or Clang on macOS/Linux) if you
    want to recompile the C shared libraries.

  ------------------------------------------------------------------------------
  A. Running the Music Manager (`music_player/`)
  ------------------------------------------------------------------------------
  1. Launch the application:
       cd music_player
       python main.py

  2. Using the Core Features:
     - Import Music: Click "Scan folder" in the center panel and select a
       folder containing `.mp3`, `.flac`, or `.wav` files (subfolders are
       scanned automatically).
     - Browse, Search & Sort: Type in the search bar to filter by title,
       artist, or genre. Click any column header (`Title`, `Artist`, `Genre`,
       `Time`) to sort via Quicksort; click again to toggle ascending/descending.
     - Select Songs: Click checkboxes to select tracks, use `Shift+Click` or
       `Shift+Up/Down` for range selection, `Up/Down` + `Space` for keyboard
       selection, or the header checkbox to select/deselect all visible tracks.
     - Edit Metadata: Double-click any song (or tick one song and click "Edit")
       to update its Title, Artist, and Genre.
     - Manage Playlists: Click "+ New playlist" in the left sidebar, select a
       playlist, tick songs in the library, and click "+ Add to playlist". Use
       the "X" button next to any track in the right panel to remove it.
     - Export to USB / Headphones: Select a playlist, click "Export to USB" in
       the right panel, and choose your destination drive/folder. Tracks are
       copied directly to that folder in exact playlist order without renaming.

  ------------------------------------------------------------------------------
  B. Running the Bus Line Sorter & Visualizers (`Sort/`)
  ------------------------------------------------------------------------------
  1. Run the Python CLI (backed by `sort_bus_lines.dll`):
       cd Sort
       python bus_app.py <mode>
     Available modes: `distance`, `duration`, `frequency`, `name`, `test`.
     Input prompts follow the C spec: first enter the number of lines, then
     enter each line as `name,distance,duration,frequency`
     (e.g., `line1,150,30,10`).

     (To rebuild the Windows DLL from C if needed:
       gcc -shared -o sort_bus_lines.dll sort_bus_lines.c)

  2. Run the Unit Tests:
       cd Sort
       python test_binding.py

  3. Run the Animated Sort Visualizer GUI:
       python Sort/gui/main.py
     Add/edit/randomize bus lines, choose Bubble Sort (Recursion) or Quick Sort
     (Partition), pick a sort attribute, and press "START SORTING" to step
     through swaps and pointer movements.

  4. Run the Terminal Pointer Visualizer:
       cd Sort
       python visualize.py

  ------------------------------------------------------------------------------
  C. Running the Fibonacci Bridge (`FIB/`)
  ------------------------------------------------------------------------------
    cd FIB
    python main.py
    python test_edge_cases.py


--------------------------------------------------------------------------------
5. Git Repository
--------------------------------------------------------------------------------

Repository URL:
  https://github.com/ofekrubin143/C---Bonus


--------------------------------------------------------------------------------
6. Video Demonstration
--------------------------------------------------------------------------------

YouTube Video URL:
  https://youtu.be/lvB2QQOAiVQ

================================================================================
