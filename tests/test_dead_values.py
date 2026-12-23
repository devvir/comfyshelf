"""Collections and tags nothing has any more (their images gone, no job to make one) are not listed: lists never fill
up with dead values. A value given to a prompt whose jobs wait, or just given, is listed at once."""
import time


def test_a_value_whose_images_are_all_gone_is_not_listed(tmp_path):
    from app import db, labels
    from app.attributes import storage
    db._local.__dict__.clear()
    db.init(tmp_path / "v.sqlite")
    c = db.connect()
    c.execute("INSERT INTO images (sha256, size, mtime_ns, path, made_at, has_meta, prompt_hash, profile) VALUES ('s1', 0, 0, '/1.png', 1, 1, 'alive', 0)")
    old = time.time() - 2 * storage.FRESH
    rows = [(0, "collection", "prompt", "alive", "Lighthouses", old),     # its image is there
            (0, "collection", "prompt", "gone", "Old shoot", old),        # its images are gone, long ago
            (0, "collection", "prompt", "queued", "Next shoot", old),     # no image yet: its job waits
            (0, "collection", "prompt", "new", "Just named", time.time()),  # named a moment ago: its jobs may not be read yet
            (0, "tags", "prompt", "gone", "dead tag", old), (0, "tags", "prompt", "alive", "live tag", old)]
    c.executemany("INSERT INTO attribute_values (profile, attr, kind, target, value, at) VALUES (?, ?, ?, ?, ?, ?)", rows)
    c.execute("INSERT INTO queue (id, position, state, graph, profile) VALUES ('j1', 1, 'waiting', '{}', 0)")
    c.execute("INSERT INTO job_info (id, summary, d_hash) VALUES ('j1', '{}', 'queued')")
    c.commit()
    names = {r["name"] for r in storage.listing(c, "collection", True, 0)}
    assert names == {"Lighthouses", "Next shoot", "Just named"}
    assert {r["name"] for r in storage.listing(c, "tags", True, 0)} == {"live tag"}
    assert set(labels.live_prompt_names(c, 0)) == {"Lighthouses", "Next shoot", "Just named"}  # the sidebar's names too
