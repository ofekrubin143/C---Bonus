"""
main.py
--------
Entry point for the Music Manager application.

This file intentionally contains almost no logic of its own - its only job
is to make sure the database exists, then create and run the GUI. All the
actual behavior lives in db_manager.py, audio_processor.py,
metadata_parser.py, exporter.py and gui.py.
"""

import db_manager
from gui import MusicManagerApp


def main():
    # Ensure the SQLite schema is in place before the GUI tries to query it.
    # (gui.py's __init__ also calls this - this is a harmless safety net in
    # case main.py is ever changed to do something before creating the GUI.)
    db_manager.init_db()

    app = MusicManagerApp()
    app.mainloop()


if __name__ == "__main__":
    main()
