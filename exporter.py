"""
exporter.py
------------
Copies the songs of a playlist to a destination folder (typically a USB
drive / the MP3 headphones' storage), in the exact order the user arranged
them in the app.

Key constraints (from the project spec):
    - The target device plays files sequentially and does NOT support
      .m3u playlist files - so there is no "playlist file" to write, only
      the actual audio files themselves.
    - Files must be copied WITHOUT renaming them (shutil.copy2 preserves
      the original filename, exactly as required).
    - The songs are copied DIRECTLY into the chosen destination (no
      sub-folder is created), so they end up at the top level of the drive.
"""

import shutil
from pathlib import Path
from typing import Callable, Optional

import db_manager


def export_playlist(
    playlist_id: int,
    destination_root: Path,
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
) -> dict:
    """
    Copies every song in the given playlist (in playlist order) directly into
    destination_root - no playlist sub-folder is created.

    Args:
        playlist_id: id of the playlist to export.
        destination_root: Path to the root of the destination drive/folder
                           (e.g. the mount point of the USB drive).
        progress_callback: optional function(current_index, total, filename),
                            called after each file is processed, so the GUI
                            can drive a progress bar in Stage 3.

    Returns a summary dict:
        {
            "destination_folder": Path,
            "copied_count": int,
            "failed": [{"filename": str, "error": str}, ...]
        }

    Design notes:
        - Playlist name and songs both come from db_manager, so this module
          never talks to SQLite directly - it only deals with Path/shutil,
          keeping a clean separation between "data" and "file operations".
        - Songs are copied with shutil.copy2() rather than shutil.copy():
          copy2 also preserves file metadata (like modification time).
          Since we iterate the songs in playlist order and copy them one
          by one, this means the copy order (= playlist order) ends up
          reflected in the files' timestamps on the destination drive -
          useful for simple players that sort tracks by file date rather
          than by name.
        - Filenames are NEVER changed: dest_path is built from
          source_path.name as-is, per the project requirement.
    """
    playlist = db_manager.get_playlist_by_id(playlist_id)
    if playlist is None:
        raise ValueError(f"No playlist found with id {playlist_id}")

    songs = db_manager.get_playlist_songs(playlist_id)  # already ordered by position
    # Songs go straight into the chosen destination - no playlist sub-folder.
    destination_folder = destination_root

    # parents=True / exist_ok=True: create the destination if it does not exist
    # yet, and don't fail when it already does.
    destination_folder.mkdir(parents=True, exist_ok=True)

    copied_count = 0
    failed = []
    used_names = set()  # lower-cased file names already written during this export
    total = len(songs)

    for index, song in enumerate(songs, start=1):
        source_path: Path = song["file_path"]
        dest_path = destination_folder / source_path.name  # name kept as-is, never renamed

        try:
            if not source_path.exists():
                raise FileNotFoundError("Source file no longer exists on disk.")
            # Everything now lands in ONE folder, so two different songs that share
            # a file name would overwrite each other - report that instead.
            if dest_path.name.casefold() in used_names:
                raise FileExistsError("Another song in this playlist has the same file name.")
            shutil.copy2(source_path, dest_path)
            used_names.add(dest_path.name.casefold())
            copied_count += 1
        except Exception as error:
            # One missing/locked file should not abort the whole export -
            # we record the failure and keep going with the rest of the playlist.
            failed.append({"filename": source_path.name, "error": str(error)})

        if progress_callback:
            progress_callback(index, total, source_path.name)

    return {
        "destination_folder": destination_folder,
        "copied_count": copied_count,
        "failed": failed,
    }


# Quick manual test when running this file directly:
#   python exporter.py <playlist_id> <destination_path>
if __name__ == "__main__":
    import sys

    if len(sys.argv) != 3:
        print("Usage: python exporter.py <playlist_id> <destination_path>")
    else:
        pid = int(sys.argv[1])
        dest = Path(sys.argv[2])

        def print_progress(current, total, filename):
            print(f"[{current}/{total}] Copied: {filename}")

        summary = export_playlist(pid, dest, progress_callback=print_progress)
        print(f"\nDone. Copied {summary['copied_count']} file(s) to {summary['destination_folder']}")
        if summary["failed"]:
            print("Failed:")
            for item in summary["failed"]:
                print(f"  - {item['filename']}: {item['error']}")
