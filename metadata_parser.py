"""
metadata_parser.py
--------------------
Extracts title / artist / genre metadata from a song's filename.

Two strategies are provided:
    1. parse_filename_ai() - a SKELETON for calling an external AI model
       (e.g. Google Gemini) to intelligently split messy, delimiter-less
       filenames - including mixed Hebrew/English text - into artist,
       title and genre. This is NOT implemented yet (no API key wired in);
       it currently just raises NotImplementedError, so the caller always
       falls back to the local logic below. Fill in the TODO section once
       you have an API key.
    2. parse_filename_basic() - a simple, dependency-free fallback that
       looks for common separators (" - ", "/") between artist and title.
       Real-world files (especially Hebrew ones with no fixed naming
       convention, like the ones you tested with) often have NO separator
       at all - in that case the whole cleaned name is used as the title,
       and artist/genre are left empty for the AI step (once implemented)
       or for the user to fill in manually via the GUI.

parse_filename() is the single entry point the rest of the app should
call - it tries the AI path first (if enabled) and transparently falls
back to the basic parser on any failure, so the app never crashes just
because the AI step isn't configured yet.
"""

import re
from pathlib import Path
from typing import Optional


# Common separators found between "Artist" and "Title" in well-formatted
# filenames, tried in this order. A regex (rather than str.split) lets us
# match variants of the dash character (-, en dash, em dash) and "/" at once.
SEPARATOR_PATTERN = re.compile(r"\s+[-\u2013\u2014/]\s+")

# Matches a trailing duplicate-file marker like " (1)" or " (2)" that
# operating systems add when a file with that name already exists,
# e.g. "Song (1).mp3" -> "Song.mp3".
DUPLICATE_SUFFIX_PATTERN = re.compile(r"\s*\(\d+\)$")


def _clean_stem(filename: str) -> str:
    """
    Strips the file extension and a trailing "(N)" duplicate marker, and
    trims surrounding whitespace. Returns the "clean" name the rest of
    this module works with.

    Path(filename).stem removes only the LAST extension, which is exactly
    what we want (it won't mangle a title that happens to contain a dot,
    e.g. "Mr. Robot Theme.mp3" -> stem "Mr. Robot Theme").
    """
    stem = Path(filename).stem
    stem = DUPLICATE_SUFFIX_PATTERN.sub("", stem)
    return stem.strip()


def parse_filename_basic(filename: str) -> dict:
    """
    Dependency-free fallback parser.

    Logic:
        1. Clean the filename (remove extension + duplicate marker).
        2. Look for a " - " / " / " style separator.
           - If found: assume the convention "Artist - Title" and split on
             the FIRST match (so a title that itself contains a dash, e.g.
             "Artist - Song - Remix", still keeps "Song - Remix" together
             as the title, instead of being cut into three pieces).
           - If NOT found: there is no reliable rule-based way to separate
             artist from title (this is the common case in your library -
             e.g. "הדג נחש מספרים.mp3", where the band name and song title
             just run together with a space, no punctuation at all). In
             that case the whole cleaned name becomes the title, and
             artist/genre are left as empty strings, to be filled in later
             by the AI step or manually in the GUI.

    Returns a dict: {"title": str, "artist": str, "genre": str}
    """
    clean_name = _clean_stem(filename)

    match = SEPARATOR_PATTERN.search(clean_name)
    if match:
        title = clean_name[:match.start()].strip()
        artist = clean_name[match.end():].strip()
    else:
        artist = ""
        title = clean_name

    return {"title": title, "artist": artist, "genre": ""}


def parse_filename_ai(filename: str, api_key: Optional[str] = None) -> dict:
    """
    SKELETON for AI-based parsing (e.g. Google Gemini).

    Intent: send the raw filename to a language model with a prompt asking
    it to identify artist, title and genre - including guessing genre from
    the artist's known style, and correctly splitting filenames that have
    no separator or that mix Hebrew and English, e.g.:
        "עידו בי וצוקי אביעדוס בא קליל Ido B Zooki Ft.Aviados Ba Kalil.mp3"
        -> artist: "עידו בי, צוקי, אביעדוס", title: "בא קליל", genre: "..."

    This function intentionally does nothing yet - it raises
    NotImplementedError so that parse_filename() below always falls back
    to parse_filename_basic() until real API access is wired in.

    TODO (when ready to implement):
        1. pip install google-generativeai
        2. import google.generativeai as genai
        3. genai.configure(api_key=api_key)
        4. model = genai.GenerativeModel("gemini-1.5-flash")
        5. Build a prompt, e.g.:
               f'''Extract artist, title and genre from this music file name.
               The name may be in Hebrew, English, or both, and may have no
               separator between artist and title.
               Respond ONLY as JSON: {{"artist": "...", "title": "...", "genre": "..."}}
               Filename: {filename}'''
        6. response = model.generate_content(prompt)
        7. Parse response.text as JSON (wrap in try/except - models don't
           always return perfectly valid JSON) and return
           {"title": ..., "artist": ..., "genre": ...}
    """
    raise NotImplementedError("AI-based parsing is not configured yet (see TODO above).")


def parse_filename(filename: str, use_ai: bool = False, api_key: Optional[str] = None) -> dict:
    """
    Main entry point the rest of the app should call.

    If use_ai=True, attempts parse_filename_ai() first; on ANY exception
    (including the NotImplementedError above, or a real network/API
    failure once implemented) it silently falls back to
    parse_filename_basic(), so a missing/failed AI call never crashes
    the app - the user just gets the basic, editable result instead.
    """
    if use_ai:
        try:
            return parse_filename_ai(filename, api_key=api_key)
        except Exception as error:
            print(f"AI parsing unavailable for '{filename}' ({error}). Using basic parser.")

    return parse_filename_basic(filename)


# Quick manual test when running this file directly - includes the exact
# real-world filenames from your library to show how the basic parser
# currently handles them.
if __name__ == "__main__":
    test_filenames = [
        "עידו בי וצוקי אביעדוס בא קליל Ido B Zooki Ft.Aviados Ba Kalil.mp3",
        "הדורבנים X תיק קטן מעין ברגמן דיסקו מאשאפ.mp3",
        "הדג נחש מספרים.mp3",
        "Ravid Plotnik Samurai ft.Jimbo J.mp3",
        "הדג נחש לא פראיירים.mp3",
        "מועדון הקצב של אביהו פנחסוב VS השמחות הילטון.mp3",
        "Hadag Nahash Move.mp3",
        "הדג נחש חליפות עם ליאורה יצחק.mp3",
        "Hadag Nahash Whatever Happens Happens (1).mp3",
        "Daft Punk - One More Time.mp3",  # well-formatted example, for contrast
    ]
    for name in test_filenames:
        result = parse_filename(name)
        print(f"{name}\n  -> {result}\n")
