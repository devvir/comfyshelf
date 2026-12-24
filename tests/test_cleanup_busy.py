"""Clean up while the queue works: Inspect's jobs write to the database every moment."""
import sqlite3
import threading

from app import cleanup, db


def test_clean_up_deletes_while_another_writer_is_at_work(tmp_path, monkeypatch):
    """Clean up first reads what is used, then deletes. Another writer committing in between (a job ending: all the
    time, with the queue at work) made the delete fail at once, "database is locked", whatever the wait allowed: an
    Internal Server Error for every Delete pressed. It now takes its turn to write before it reads."""
    monkeypatch.setattr(db, "_path", None, raising=False)
    db.init(tmp_path / "t.db")
    c = db.connect()
    gone = "f" * 64
    c.execute("INSERT INTO prompts (profile, hash, text, first_seen) VALUES (0, ?, 'a lighthouse', 1)", (gone,))
    c.execute("INSERT INTO attribute_values (profile, attr, kind, target, value, at) VALUES (0, 'collection', 'prompt', ?, 'seaside', 1)", (gone,))
    c.commit()
    used = cleanup._used
    wrote: list = []

    def used_then_a_job_ends(con, P):
        used(con, P)

        def other():  # another thread's connection, as the queue's worker has
            o = sqlite3.connect(tmp_path / "t.db", timeout=0.2)
            try:
                o.execute("INSERT INTO settings (key, value) VALUES ('job-ended', '1')")
                o.commit()
                wrote.append("at once")
            except sqlite3.OperationalError:
                wrote.append("waited")  # Clean up has the turn to write: this one waits for it, as any two writers do
            finally:
                o.close()
        t = threading.Thread(target=other)
        t.start()
        t.join()
    monkeypatch.setattr(cleanup, "_used", used_then_a_job_ends)
    out = cleanup.clean(c, 0, ["collections", "prompts"])
    assert out == {"collections": 1, "prompts": 1} and wrote == ["waited"]
    assert not c.execute("SELECT 1 FROM prompts WHERE hash = ?", (gone,)).fetchone()
