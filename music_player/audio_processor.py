"""
audio_processor.py
-------------------
This module is responsible for:
    1. Scanning a folder (recursively) for supported audio files.
    2. Extracting the duration (in whole seconds) of each audio file using
       the 'mutagen' library, which supports MP3, FLAC and WAV metadata.

It does NOT touch the database directly - it just returns plain Python
data structures (Path objects + dicts). main.py / gui.py will pass that
data on to db_manager.py. This separation keeps each module focused on a
single responsibility (single-responsibility principle).
"""

from pathlib import Path
import mutagen


# Only these extensions are considered "audio files" for this app.
# Stored as a set for O(1) membership checks (path.suffix.lower() in SUPPORTED_EXTENSIONS)
# instead of a list, which would need a linear scan every time.
SUPPORTED_EXTENSIONS = {".mp3", ".flac", ".wav"}


def scan_folder(folder_path: Path) -> list[Path]:
    """
    Recursively scans 'folder_path' and returns a list of Path objects
    for every file whose extension matches SUPPORTED_EXTENSIONS.

    Path.rglob("*") walks through the folder and ALL its subfolders
    (recursive glob), which is exactly what we want for a music library
    that might be organized as Artist/Album/song.mp3 rather than one flat
    folder.
    """
    if not folder_path.is_dir():
        raise NotADirectoryError(f"'{folder_path}' is not a valid folder.")

    audio_files = [
        path for path in folder_path.rglob("*")
        if path.is_file() and path.suffix.lower() in SUPPORTED_EXTENSIONS
    ]
    return audio_files


def get_duration(file_path: Path) -> int:
    """
    Returns the duration of a single audio file, in whole seconds (int).

    mutagen.File() is a "smart" loader: it auto-detects the file format
    (MP3 / FLAC / WAV / etc.) based on the file's content and headers, so we
    don't need a separate code path per format. Every mutagen format object
    exposes '.info.length' as a float number of seconds, which we round
    down to an int for simplicity (the GUI will format it as MM:SS later).

    We pass str(file_path) rather than the Path object itself, since
    mutagen's internal file handling is most reliably tested against plain
    strings across its supported Python versions.

    If the file is corrupted or unreadable, mutagen.File() returns None
    instead of raising - we treat that case as duration 0 and let the
    calling code (process_folder) decide whether to warn the user.
    """
    audio = mutagen.File(str(file_path))
    if audio is None or audio.info is None:
        return 0
    return int(audio.info.length)


def process_folder(folder_path: Path) -> list[dict]:
    """
    High-level convenience function that combines scan_folder() + get_duration().

    Returns a list of dictionaries, one per audio file found, shaped like:
        {
            "file_path": Path(...),
            "filename": "Ravid Plotnik - Coffee and Cigarettes.mp3",
            "duration_seconds": 214
        }

    This is the exact shape db_manager.add_song() expects (minus the title/
    artist/genre metadata fields, which metadata_parser.py will add in Stage 2).

    Files that fail to load (corrupted/unsupported content) are skipped with
    a printed warning rather than crashing the entire folder scan - a single
    bad file should never block the whole library import.
    """
    results = []
    for file_path in scan_folder(folder_path):
        try:
            duration = get_duration(file_path)
        except Exception as error:
            # A broad except is intentional here: any failure while reading
            # one file's metadata should be logged and skipped, not bubble
            # up and abort the scan of the entire folder.
            print(f"Warning: could not read '{file_path.name}' ({error}). Skipping.")
            continue

        results.append({
            "file_path": file_path,
            "filename": file_path.name,
            "duration_seconds": duration,
        })
    return results


# Quick manual test when running this file directly:
#   python audio_processor.py "/path/to/music/folder"
if __name__ == "__main__":
    import sys
    if len(sys.argv) != 2:
        print("Usage: python audio_processor.py <folder_path>")
    else:
        folder = Path(sys.argv[1])
        songs = process_folder(folder)
        for song in songs:
            mins, secs = divmod(song["duration_seconds"], 60)
            print(f"{song['filename']} - {mins}:{secs:02d}")
        print(f"\nTotal files found: {len(songs)}")
