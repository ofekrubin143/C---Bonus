from pathlib import Path
import db_manager, audio_processor, exporter

db_manager.init_db()
songs = audio_processor.process_folder(Path("/Users/ofekrubin/dev/PyCharm/music_maneger/songs"))
for s in songs:
    db_manager.add_song(**s)

pid = db_manager.create_playlist("Test Export")
for s in db_manager.get_all_songs()[:3]:
    db_manager.add_song_to_playlist(pid, s["id"])

summary = exporter.export_playlist(pid, Path("/Users/ofekrubin/dev/PyCharm/music_maneger/test_folder"))
print(summary)
