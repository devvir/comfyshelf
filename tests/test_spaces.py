"""Moving creations to another space of yours (app/spaces.py): where to, what goes with one, what is left where it was."""
from types import SimpleNamespace

import pytest

from app import db, mover, prefs, spaces, users
from app.attributes import storage


@pytest.fixture
def lib(tmp_path, monkeypatch):
    db.release()
    db.init(tmp_path / "t.sqlite")
    c, out = db.connect(), tmp_path / "out"
    c.execute("DELETE FROM users"); c.execute("DELETE FROM profiles"); c.execute("DELETE FROM user_profiles")  # noqa: E702
    c.execute("INSERT INTO users (id, name, role, key) VALUES (1, 'root', 'root', 'root'), (2, 'Bea', 'user', 'bea'), (3, 'Cy', 'user', 'cy')")
    c.execute("""INSERT INTO profiles (id, name, slug, owner) VALUES (0, 'root', ':root:', 1), (2, 'Bea', ':bea:', 2), (3, 'Cy', ':cy:', 3),
                 (10, 'Family', 'family', NULL), (11, 'Work', 'work', NULL)""")
    c.execute("INSERT INTO user_profiles (user_id, profile_id) VALUES (2, 10)")
    c.commit()
    monkeypatch.setattr(prefs, "sorted_dir", lambda settings: out)
    who = lambda uid, pid: users.Who(dict(c.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()),  # noqa: E731
                                     dict(c.execute("SELECT * FROM profiles WHERE id = ?", (pid,)).fetchone()))

    def image(name, profile, slug, job=None, prompt=None):
        p = out / slug / "images" / "default" / f"{name}.png"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(name.encode())
        sha = name.ljust(16, "0") + "0" * 48
        return c.execute("INSERT INTO images (sha256, size, mtime_ns, path, profile, job, prompt_hash, made_at) VALUES (?, 1, 1, ?, ?, ?, ?, 1)",
                         (sha, str(p), profile, job, prompt)).lastrowid, sha
    return SimpleNamespace(c=c, out=out, who=who, image=image, settings=SimpleNamespace(move_dirs=[out]))


def test_where_to_is_every_other_space_you_may_add_to_whoever_you_are(lib):
    names = lambda uid, pid: [p["name"] for p in spaces.targets(lib.c, lib.who(uid, pid))]  # noqa: E731
    assert names(2, 2) == ["Family"] and names(2, 10) == ["Bea"]   # her own and the one shared with her
    assert names(3, 3) == []                                       # one space: nowhere to move to
    assert sorted(names(1, 0)) == ["Family", "Work"]               # root has every space, and adds to its own and the shared ones
    assert sorted(names(1, 10)) == ["Work", "root"]
    with pytest.raises(spaces.Refused):
        spaces.move(lib.c, lib.settings, lib.who(2, 2), [1], 11)   # a space that is not hers
    with pytest.raises(spaces.Refused):
        spaces.move(lib.c, lib.settings, lib.who(2, 2), [1], 2)    # the one she is in


def test_a_creation_moves_whole_and_what_cannot_move_is_said(lib):
    c = lib.c
    a, sha = lib.image("aaaa", 2, ":bea:", job="j1", prompt="ph")
    b, _ = lib.image("bbbb", 2, ":bea:", job="j1")
    twin, _ = lib.image("cccc", 2, ":bea:")
    lib.image("cccc", 10, "family")                                 # Family has this one already
    used, _ = lib.image("dddd", 2, ":bea:")
    c.execute("INSERT INTO queue (id, position, state, graph) VALUES ('q1', 0, 'waiting', '{}')")
    c.execute("INSERT INTO submissions (prompt_id, gen_sig, source_id, kind) VALUES ('q1', 's', ?, 'extend')", (used,))
    storage.put(c, "collection", 2, "prompt", ["ph"], ["trips"])    # its prompt's collection: it has none of its own
    storage.put(c, "tags", 2, "image", [sha], ["sunny", "rome"])
    c.execute("INSERT INTO prompts (profile, hash, text) VALUES (2, 'ph', 'a street')")
    c.execute("INSERT INTO artifacts (job, kind, label, ord, path, sha256, profile) VALUES ('j1', 'step', 'Before', 0, '/x/a.png', 'x', 2)")
    c.commit()
    bea = lib.who(2, 2)
    got = spaces.move(c, lib.settings, bea, [a, twin, used, 999], 10)
    assert got == {"moved": 1, "skipped": {spaces.THERE: 1, spaces.IN_USE: 1}}
    row = c.execute("SELECT profile, path FROM images WHERE id = ?", (a,)).fetchone()
    assert row["profile"] == 10 and row["path"].startswith(str(lib.out / "family" / "images" / "trips")) and (lib.out / row["path"]).is_file()
    assert storage.image_values(c, "collection", 10, sha) == ["trips"] and sorted(storage.image_values(c, "tags", 10, sha)) == ["rome", "sunny"]
    assert storage.image_values(c, "tags", 2, sha) is None and storage.prompt_values(c, "collection", 2, "ph") == ["trips"]  # the prompt keeps its own here
    assert c.execute("SELECT text FROM prompts WHERE profile = 10 AND hash = 'ph'").fetchone()[0] == "a street"
    assert c.execute("SELECT profile FROM artifacts WHERE job = 'j1'").fetchone()[0] == 2   # b, of the same job, stays: so do the artifacts
    assert [r["profile"] for r in c.execute("SELECT profile FROM images WHERE id IN (?, ?) ORDER BY id", (twin, used))] == [2, 2]
    assert spaces.move(c, lib.settings, bea, [b], 10)["moved"] == 1
    assert c.execute("SELECT profile FROM artifacts WHERE job = 'j1'").fetchone()[0] == 10  # the last of the job: its artifacts follow


def test_a_file_that_cannot_be_moved_stays_in_its_space_with_what_it_had(lib, monkeypatch):
    c = lib.c
    a, sha = lib.image("aaaa", 2, ":bea:")
    storage.put(c, "tags", 2, "image", [sha], ["sunny"])
    c.commit()
    monkeypatch.setattr(mover, "move", lambda *a, **k: {})  # (a disk that refuses)
    assert spaces.move(c, lib.settings, lib.who(2, 2), [a], 10) == {"moved": 0, "skipped": {spaces.FAILED: 1}}
    assert c.execute("SELECT profile FROM images WHERE id = ?", (a,)).fetchone()[0] == 2
    assert storage.image_values(c, "tags", 2, sha) == ["sunny"] and storage.image_values(c, "tags", 10, sha) is None
