"""
db_manager.py
--------------
This module is responsible for all interactions with the local SQLite database.
It handles:
    1. Creating the database schema (songs, playlists, playlist_songs tables).
    2. CRUD (Create/Read/Update/Delete) operations for songs and playlists.
    3. Calculating playlist duration in real-time using SQL aggregation.

Design notes:
    - We use pathlib.Path everywhere for filesystem paths, but SQLite itself
      only stores TEXT, so paths are converted to strings (str(path)) right
      before they touch the database, and converted back to Path objects
      when read out. This keeps the "pathlib only" rule intact at the
      application level.
    - sqlite3.Row is used as the row_factory so query results behave like
      dictionaries (row["column_name"]), which is much easier to work with
      in the GUI layer later on.
"""

import sqlite3
from pathlib import Path
from typing import Optional


# The database file lives next to this script, inside a "data" folder.
# Using Path(__file__).parent guarantees this works regardless of the
# current working directory the app is launched from (cross-platform safe).
DB_DIR = Path(__file__).parent / "data"
DB_PATH = DB_DIR / "music_manager.db"


def get_connection() -> sqlite3.Connection:
    """
    Opens (and if necessary creates) the SQLite database file and returns
    a connection object.

    - DB_DIR.mkdir(parents=True, exist_ok=True) makes sure the "data" folder
      exists before SQLite tries to create the .db file inside it.
    - row_factory = sqlite3.Row lets us access columns by name (row["title"])
      instead of only by numeric index (row[2]), which makes the rest of the
      codebase far more readable.
    - PRAGMA foreign_keys = ON is required because SQLite disables foreign
      key enforcement by default. We need it ON so that deleting a song or
      playlist correctly cascades into the junction table.
    """
    DB_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def init_db() -> None:
    """
    Creates all required tables if they do not already exist.
    Safe to call every time the app starts (CREATE TABLE IF NOT EXISTS).
    """
    conn = get_connection()
    cursor = conn.cursor()

    # 'songs' table: one row per unique audio file discovered on disk.
    # file_path is UNIQUE so re-scanning a folder won't create duplicates.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS songs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            file_path TEXT UNIQUE NOT NULL,
            filename TEXT NOT NULL,
            title TEXT,
            artist TEXT,
            genre TEXT,
            duration_seconds INTEGER NOT NULL DEFAULT 0
        );
    """)

    # 'playlists' table: simple named containers.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS playlists (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        );
    """)

    # 'playlist_songs' junction table: many-to-many link between playlists
    # and songs. The 'position' column preserves the exact track order,
    # which matters because the target MP3 headphones play files
    # sequentially (no shuffle, no .m3u support).
    # ON DELETE CASCADE means: if a playlist or song is deleted, its
    # link rows disappear automatically - no orphaned references left behind.
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS playlist_songs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            playlist_id INTEGER NOT NULL,
            song_id INTEGER NOT NULL,
            position INTEGER NOT NULL,
            FOREIGN KEY (playlist_id) REFERENCES playlists(id) ON DELETE CASCADE,
            FOREIGN KEY (song_id) REFERENCES songs(id) ON DELETE CASCADE
        );
    """)

    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# SONGS
# ---------------------------------------------------------------------------

def add_song(file_path: Path, filename: str, title: str = "", artist: str = "",
             genre: str = "", duration_seconds: int = 0) -> int:
    """
    Inserts a new song into the database.
    Returns the song's id - whether it was just inserted, or already existed
    (INSERT OR IGNORE prevents a crash on duplicate file_path, since
    file_path has a UNIQUE constraint).
    """
    conn = get_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT OR IGNORE INTO songs (file_path, filename, title, artist, genre, duration_seconds)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (str(file_path), filename, title, artist, genre, duration_seconds))
    conn.commit()

    # Whether the row was just inserted or already existed, fetch its id.
    cursor.execute("SELECT id FROM songs WHERE file_path = ?", (str(file_path),))
    song_id = cursor.fetchone()["id"]
    conn.close()
    return song_id


def update_song_metadata(song_id: int, title: str, artist: str, genre: str) -> None:
    """Updates the editable metadata fields of a song (used by the GUI's manual-edit feature)."""
    conn = get_connection()
    conn.execute("""
        UPDATE songs SET title = ?, artist = ?, genre = ? WHERE id = ?
    """, (title, artist, genre, song_id))
    conn.commit()
    conn.close()


def get_all_songs() -> list[dict]:
    """
    Returns every song in the library as a list of plain dictionaries
    (converted from sqlite3.Row so the GUI layer doesn't need to import sqlite3).
    file_path is converted back into a Path object here, so callers always
    work with Path objects, never raw strings.
    """
    conn = get_connection()
    rows = conn.execute("SELECT * FROM songs ORDER BY artist, title").fetchall()
    conn.close()

    songs = []
    for row in rows:
        song = dict(row)
        song["file_path"] = Path(song["file_path"])
        songs.append(song)
    return songs


def get_song_by_id(song_id: int) -> Optional[dict]:
    """
    Returns a single song as a dict (file_path already converted to a Path
    object), or None if no song with that id exists. Added for the GUI's
    "edit metadata" dialog, so it can fetch one song directly instead of
    loading the entire library just to find it.
    """
    conn = get_connection()
    row = conn.execute("SELECT * FROM songs WHERE id = ?", (song_id,)).fetchone()
    conn.close()
    if row is None:
        return None
    song = dict(row)
    song["file_path"] = Path(song["file_path"])
    return song


def delete_song(song_id: int) -> None:
    """Deletes a song entirely from the library (cascades to playlist_songs)."""
    conn = get_connection()
    conn.execute("DELETE FROM songs WHERE id = ?", (song_id,))
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# PLAYLISTS
# ---------------------------------------------------------------------------

def create_playlist(name: str) -> Optional[int]:
    """
    Creates a new playlist. Returns its id, or None if a playlist with the
    same name already exists (name has a UNIQUE constraint, caught here as
    sqlite3.IntegrityError instead of crashing the app).
    """
    conn = get_connection()
    try:
        cursor = conn.execute("INSERT INTO playlists (name) VALUES (?)", (name,))
        conn.commit()
        return cursor.lastrowid
    except sqlite3.IntegrityError:
        return None
    finally:
        conn.close()


def get_all_playlists() -> list[dict]:
    """Returns all playlists as a list of dicts: {id, name}."""
    conn = get_connection()
    rows = conn.execute("SELECT * FROM playlists ORDER BY name").fetchall()
    conn.close()
    return [dict(row) for row in rows]


def get_playlist_by_id(playlist_id: int) -> Optional[dict]:
    """
    Returns a single playlist as a dict {id, name}, or None if no playlist
    with that id exists. Added for exporter.py, which needs the playlist's
    name (to create the destination folder) given only its id.
    """
    conn = get_connection()
    row = conn.execute("SELECT * FROM playlists WHERE id = ?", (playlist_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def delete_playlist(playlist_id: int) -> None:
    """Deletes a playlist (cascades to remove its playlist_songs links, songs stay in the library)."""
    conn = get_connection()
    conn.execute("DELETE FROM playlists WHERE id = ?", (playlist_id,))
    conn.commit()
    conn.close()


# ---------------------------------------------------------------------------
# PLAYLIST <-> SONGS LINKING
# ---------------------------------------------------------------------------

def add_song_to_playlist(playlist_id: int, song_id: int) -> None:
    """
    Appends a song to the END of a playlist.
    The new position is calculated as (current max position + 1), so tracks
    keep a clear sequential order - critical since the target headphones
    play files one after another with no shuffle.
    """
    conn = get_connection()
    max_pos_row = conn.execute("""
        SELECT COALESCE(MAX(position), 0) AS max_pos
        FROM playlist_songs WHERE playlist_id = ?
    """, (playlist_id,)).fetchone()
    next_position = max_pos_row["max_pos"] + 1

    conn.execute("""
        INSERT INTO playlist_songs (playlist_id, song_id, position)
        VALUES (?, ?, ?)
    """, (playlist_id, song_id, next_position))
    conn.commit()
    conn.close()


def add_songs_to_playlist(playlist_id: int, song_ids: list[int]) -> tuple[int, int]:
    """
    Appends several songs to the END of a playlist in ONE database
    transaction, keeping the order of 'song_ids' (the GUI passes them in the
    order they are displayed, so the playlist follows the on-screen order).

    Songs that are already in the playlist are skipped, so pressing "Add"
    twice with the same selection can never create duplicate entries.

    Returns (added_count, skipped_count).
    """
    conn = get_connection()

    # Songs already linked to this playlist (a set gives fast membership checks).
    existing = {
        row["song_id"]
        for row in conn.execute(
            "SELECT song_id FROM playlist_songs WHERE playlist_id = ?", (playlist_id,)
        )
    }
    # Current last position; new songs continue counting from here.
    next_position = conn.execute("""
        SELECT COALESCE(MAX(position), 0) AS max_pos
        FROM playlist_songs WHERE playlist_id = ?
    """, (playlist_id,)).fetchone()["max_pos"]

    added = 0
    for song_id in song_ids:
        if song_id in existing:
            continue  # already in the playlist - skip instead of duplicating
        next_position += 1
        conn.execute("""
            INSERT INTO playlist_songs (playlist_id, song_id, position)
            VALUES (?, ?, ?)
        """, (playlist_id, song_id, next_position))
        existing.add(song_id)  # protects against the same id appearing twice in the input
        added += 1

    conn.commit()
    conn.close()
    return added, len(song_ids) - added


def remove_song_from_playlist(playlist_id: int, song_id: int) -> None:
    """Removes a single song from a playlist (does not delete the song from the library)."""
    conn = get_connection()
    conn.execute("""
        DELETE FROM playlist_songs WHERE playlist_id = ? AND song_id = ?
    """, (playlist_id, song_id))
    conn.commit()
    conn.close()


def get_playlist_songs(playlist_id: int) -> list[dict]:
    """
    Returns the songs belonging to a playlist, IN ORDER (by position).
    A JOIN combines playlist_songs (for ordering) with songs (for details),
    so the caller gets full song info plus its position in one query.
    """
    conn = get_connection()
    rows = conn.execute("""
        SELECT songs.*, playlist_songs.position
        FROM playlist_songs
        JOIN songs ON songs.id = playlist_songs.song_id
        WHERE playlist_songs.playlist_id = ?
        ORDER BY playlist_songs.position ASC
    """, (playlist_id,)).fetchall()
    conn.close()

    songs = []
    for row in rows:
        song = dict(row)
        song["file_path"] = Path(song["file_path"])
        songs.append(song)
    return songs


def get_playlist_duration(playlist_id: int) -> int:
    """
    Calculates the total duration (seconds) of a playlist in real-time
    directly via SQL SUM(), rather than storing a cached value that could
    go stale whenever songs are added/removed. Returns 0 for an empty playlist.
    """
    conn = get_connection()
    row = conn.execute("""
        SELECT COALESCE(SUM(songs.duration_seconds), 0) AS total_duration
        FROM playlist_songs
        JOIN songs ON songs.id = playlist_songs.song_id
        WHERE playlist_songs.playlist_id = ?
    """, (playlist_id,)).fetchone()
    conn.close()
    return row["total_duration"]


# Allows running this file directly to initialize/inspect the schema for testing.
if __name__ == "__main__":
    init_db()
    print(f"Database ready at: {DB_PATH}")
