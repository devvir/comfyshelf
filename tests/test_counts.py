"""The kept counts (counts.py) stay what counting everything again gives, whatever happens to images and scores."""
import random
from collections import Counter

from app import counts, db, scores


def _all(c):
    return sorted(tuple(r) for r in c.execute("SELECT key, value, n, last FROM counts"))


def test_counts_follow_every_change(tmp_path):
    from app.attributes.modules import core_stars  # imports the app's settings: not before test_web.py sets its own
    from app.query import stars_sql

    db._local.__dict__.clear()
    db.init(tmp_path / "t.sqlite")
    c = db.connect()
    rnd = random.Random(7)
    pick = lambda *xs: rnd.choice(xs)
    shas = [f"sha{i}" for i in range(12)]  # copies share content, so a score counts for each

    def row():
        meta = pick(0, 1, 1)
        return dict(sha256=pick(*shas), missing=pick(0, 0, 0, 1), made_at=rnd.random() * 1000, has_meta=meta,
                    model=pick("a", "b", None) if meta else None, steps=pick(4, 8) if meta else None, cfg=pick(1.0, 7.5) if meta else None,
                    seed=rnd.randrange(5) if meta else None, sampler=pick("euler", "lcm") if meta else None, scheduler=pick("karras", None) if meta else None,
                    lora_names=pick("", "|dmd2|", "|dmd2|x|") if meta else None, prompt_hash=pick("p1", "p2", "p3", None))

    for step in range(1500):
        ids = [r[0] for r in c.execute("SELECT id FROM images")]
        what = rnd.random()
        if what < 0.4 or not ids:
            r = row()
            c.execute(f"INSERT INTO images (size, mtime_ns, path, {', '.join(r)}) VALUES (0, 0, ?, {', '.join('?' * len(r))})",
                      [f"/{step}.png", *r.values()])
        elif what < 0.65:
            r = row()
            k = rnd.sample(list(r), rnd.randint(1, 4))
            c.execute(f"UPDATE images SET {', '.join(x + ' = ?' for x in k)} WHERE id = ?", [r[x] for x in k] + [rnd.choice(ids)])
        elif what < 0.75:
            c.execute("DELETE FROM images WHERE id = ?", (rnd.choice(ids),))
        elif what < 0.8:
            sha = pick(*shas)  # your stars (in the space of these images), and now and then another attribute's value beside them
            c.execute("DELETE FROM attribute_values WHERE profile = 0 AND attr = 'stars' AND kind = 'image' AND target = ?", (sha,))
            c.execute("INSERT INTO attribute_values (profile, attr, kind, target, value) VALUES (0, 'stars', 'image', ?, ?)", (sha, rnd.randint(1, 5)))
            c.execute("INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value) VALUES (0, 'tags', 'image', ?, 'x')", (pick(*shas),))
        elif what < 0.83:
            c.execute("DELETE FROM attribute_values WHERE profile = 0 AND attr = ? AND kind = 'image' AND target = ?", (pick("stars", "tags"), pick(*shas)))
        elif what < 0.88:
            c.execute("""INSERT INTO auto (image_id, state) VALUES (?, ?) ON CONFLICT (image_id) DO UPDATE SET state = excluded.state""",
                      (rnd.choice(ids), pick("waiting", "passed", "queued")))
        elif what < 0.9:
            c.execute("DELETE FROM auto WHERE image_id = ?", (rnd.choice(ids),))
        elif what < 0.97:
            c.execute("""INSERT INTO scores (sha256, model, aesthetic) VALUES (?, ?, ?) ON CONFLICT (sha256) DO UPDATE
                         SET model = excluded.model, aesthetic = excluded.aesthetic""",
                      (pick(*shas), pick(scores.MODEL, scores.MODEL, "old"), pick(None, round(rnd.uniform(3, 8), 3))))
        else:
            c.execute("DELETE FROM scores WHERE sha256 = ?", (pick(*shas),))
        if step % 100 == 99:
            kept = _all(c)
            counts.rebuild(c)
            assert _all(c) == kept, step
            for by in ("", "me", "auto"):  # the sidebar's stars: what the filters find
                direct = Counter(dict(c.execute(f"SELECT {stars_sql(by)} v, COUNT(*) FROM images WHERE missing = 0 AND has_meta = 1 GROUP BY v").fetchall()))
                assert +core_stars._counts_by_stars(c, by) == direct, (step, by)
