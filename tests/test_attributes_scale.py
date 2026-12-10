"""Attributes people give at the size of a real library: 10,000 images, a third with tags of their own, the rest
their prompt's. Filtering, listing and reading cards must stay fast (each query well under a second)."""
from __future__ import annotations

import random
import time


def test_ten_thousand_images_stay_fast(tmp_path):
    from app import counts, db
    from app.attributes import storage
    db._local.__dict__.clear()
    db.init(tmp_path / "big.sqlite")
    c = db.connect()
    rnd = random.Random(3)
    words = [f"tag{i}" for i in range(60)]
    prompts = [f"p{i:04d}" for i in range(800)]
    c.executemany("INSERT INTO images (sha256, size, mtime_ns, path, made_at, has_meta, prompt_hash, profile) VALUES (?, 0, 0, ?, ?, 1, ?, 0)",
                  [(f"s{i:05d}", f"/{i}.png", i, rnd.choice(prompts)) for i in range(10_000)])
    rows = [(0, "tags", "prompt", p, w, 0) for p in prompts for w in rnd.sample(words, 3)]
    rows += [(0, "tags", "image", f"s{i:05d}", w, 0) for i in rnd.sample(range(10_000), 3_300) for w in rnd.sample(words, 2)]
    c.executemany("INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at) VALUES (?, ?, ?, ?, ?, ?)", rows)
    c.commit()

    def timed(sql, args=()):
        best = 9.0
        for _ in range(3):  # the best of three: a busy machine must not fail the test
            t = time.perf_counter()
            got = c.execute(sql, args).fetchall()
            best = min(best, time.perf_counter() - t)
        return best, got

    w, a = storage.where_any("tags", True, ["tag1", "tag2"], all_of=False)
    took, n = timed(f"SELECT COUNT(*) FROM images WHERE profile = 0 AND missing = 0 AND {w}", a)
    assert took < 0.5 and n[0][0] > 0, took
    w, a = storage.where_any("tags", True, ["tag1", "tag2"], all_of=True)
    took, _ = timed(f"SELECT COUNT(*) FROM images WHERE profile = 0 AND missing = 0 AND {w}", a)
    assert took < 0.5, took
    took = 9.0
    for _ in range(3):
        counts._kept.clear()  # the count itself, not the answer kept from the last one
        t = time.perf_counter()
        listed = storage.listing(c, "tags", True, 0)
        took = min(took, time.perf_counter() - t)
    assert took < 0.5 and len(listed) == 60, took
    took, page = timed(f"SELECT id, {storage.as_json('tags', True)} AS t, {storage.own('tags')} AS o FROM images WHERE profile = 0 ORDER BY made_at DESC LIMIT 200")
    assert took < 0.25 and len(page) == 200, took  # about 0.05 s alone: room for a busy machine
    took, _ = timed(f"SELECT COUNT(DISTINCT {storage.as_json('tags', True)}) FROM images WHERE profile = 0")  # an axis over everything
    assert took < 1.0, took
