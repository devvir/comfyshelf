"""app/segments.py: a long video worked on in pieces, each a job of its own, joined when the last one is done."""
import time

import av
from fastapi.testclient import TestClient

from app import context, db, owned, segments, users
from app.states import IMG


def test_a_video_is_cut_into_pieces_alike_in_length_that_reach_a_little_past_what_is_kept():
    assert segments.pieces(100, 120, 8) == [(0, 100, 0, 100)]   # short: whole
    assert segments.pieces(150, 120, 8) == [(0, 150, 0, 150)]   # a little longer than a piece: still whole, not a piece and a stub
    got = segments.pieces(480, 120, 8)
    assert got == [(0, 128, 0, 120), (112, 136, 8, 120), (232, 136, 8, 120), (352, 128, 8, 120)]
    assert sum(kept for *_, kept in got) == 480                 # every frame kept once
    assert all(first + head == sum(k for *_, k in got[:i]) for i, (first, _n, head, _k) in enumerate(got))  # each where the one before ends
    odd = segments.pieces(487, 120, 8)
    assert len(odd) == 5 and sum(k for *_, k in odd) == 487 and max(n for _, n, *_ in odd) <= 120 + 16
    assert segments.pieces(480, 0, 8) == [(0, 480, 0, 480)]


def test_a_piece_s_job_reads_only_its_part_of_the_video():
    job = {"1": {"class_type": "LoadVideo", "inputs": {"file": "a.mp4"}}, "2": {"class_type": "GetVideoComponents", "inputs": {"video": ["1", 0]}},
           "3": {"class_type": "SaveVideo", "inputs": {"video": ["2", 0], "other": ["1", 0]}}}
    got = segments.sliced(job, "1", 7.0, 8.5)
    assert got["segment"]["class_type"] == "Video Slice" and got["segment"]["inputs"] == {"video": ["1", 0], "start_time": 7.0, "duration": 8.5, "strict_duration": False}
    assert got["2"]["inputs"]["video"] == ["segment", 0] and got["3"]["inputs"]["other"] == ["segment", 0]
    assert job["2"]["inputs"]["video"] == ["1", 0]  # the job given is left as it was


def _numbered(path, frames: int, first: int = 0, rate: int = 8):
    """A video whose frame k is the plain grey k * 5: what is where can be read back."""
    import numpy as np
    path.parent.mkdir(parents=True, exist_ok=True)
    out = av.open(str(path), mode="w", options={"movflags": "use_metadata_tags"})
    out.metadata["prompt"] = '{"1": {"class_type": "X", "inputs": {}}}'
    s = out.add_stream("libx264", rate=rate)
    s.codec_context.width, s.codec_context.height, s.codec_context.pix_fmt = 64, 48, "yuv420p"
    s.codec_context.options = {"crf": "1"}
    for k in range(first, first + frames):
        for p in s.encode(av.VideoFrame.from_ndarray(np.full((48, 64, 3), (k * 5) % 256, np.uint8), format="rgb24")):
            out.mux(p)
    for p in s.encode():
        out.mux(p)
    out.close()
    return path


def _greys(path) -> list[int]:
    with av.open(str(path)) as f:
        return [round(float(fr.to_ndarray(format="gray").mean()) / 5) for fr in f.decode(video=0)]


def test_the_pieces_are_joined_into_one_video_that_takes_its_source_s_place_and_are_gone(tmp_path):
    """Three pieces as their jobs would make them, each a few frames longer than what is kept of it: kept aside as they
    arrive, never listed in the gallery, and joined frame for frame when the last one is there. The video they were
    made from becomes the new one's artifact."""
    from app import jobs as jobs_mod
    from app import web
    lib = context.settings.scan_dirs[0]
    with TestClient(web.app) as c:
        P, con = users.profile_id(), db.connect()
        for r in owned.of(con, P, segments.OWNER):  # (what an earlier run that stopped half way left)
            owned.drop(con, P, segments.OWNER, r["id"])
        src = _numbered(lib / "long video.mp4", 40)
        pcs = segments.pieces(40, 14, 2)
        assert [(a, n) for a, n, *_ in pcs] == [(0, 15), (11, 18), (25, 15)]
        made = [_numbered(lib / f"cs-9~{k}a{k}b{k}c{k}d_00001_.mp4", n, first=a) for k, (a, n, *_ ) in enumerate(pcs, 1)]
        jobs_mod.run_now("scan", context.settings)
        by_path = {r["path"]: r["id"] for r in con.execute(f"SELECT id, path FROM images WHERE missing = {IMG.PRESENT}")}
        source, before = by_path[str(src)], c.get("/api/images", params={"meta": "all", "kind": "videos"}).json()["total"]
        try:
            asked = segments.Asked(con, P, source, str(src), "Upscale 2×, more detail", False, len(pcs))
            jobs = [f"{k}a{k}b{k}c{k}d-0000-4000-8000-00000000000{k}" for k in range(1, 4)]
            for k, (job, (_a, _n, head, kept)) in enumerate(zip(jobs, pcs)):
                asked.piece(k, head, kept, 8.0)(job)
                con.execute("UPDATE images SET job = ? WHERE id = ?", (job, by_path[str(made[k])]))
            con.commit()
            for k, job in enumerate(jobs):  # each arrives: its own job's picture, taken out of the gallery
                assert owned.arrived(con, context.settings, P, by_path[str(made[k])], job)
            t0 = time.time()
            while con.execute("SELECT state FROM segmented WHERE id = ?", (asked.id,)).fetchone()[0] != segments.JOINED or owned.of(con, P, segments.OWNER):
                assert time.time() - t0 < 30
                time.sleep(0.05)
            new = con.execute(f"SELECT id, path, job FROM images WHERE path LIKE ? AND missing = {IMG.PRESENT}", ("%long video upscale 2 more detail.mp4",)).fetchone()
            assert new is not None and new["job"] == jobs[0]
            assert _greys(new["path"]) == list(range(40))  # every frame once, in order: nothing doubled or lost where the pieces meet
            assert not owned.of(con, P, segments.OWNER) and not any(p.exists() for p in made)  # the pieces: gone
            shown = [i["id"] for i in c.get("/api/images", params={"meta": "all", "kind": "videos", "limit": 500}).json()["items"]]
            assert new["id"] in shown and source not in shown  # in its source's place, which is its artifact now
            assert c.get("/api/images", params={"meta": "all", "kind": "videos"}).json()["total"] == before - 3
            kept = c.get(f"/api/images/{new['id']}/artifacts").json()
            assert any("upscale" in (a.get("label") or "").lower() for a in (kept if isinstance(kept, list) else kept.get("artifacts", []))), kept
            assert segments.join(con, asked.id) is None  # joined once
        finally:
            for f in lib.glob("long video*"):
                f.unlink()
            for f in made:
                f.unlink(missing_ok=True)
            jobs_mod.run_now("scan", context.settings)


def test_a_piece_that_fails_ends_the_others_and_nothing_is_joined():
    from app import web
    with TestClient(web.app):
        P, con = users.profile_id(), db.connect()
        asked = segments.Asked(con, P, 0, "/nowhere/a.mp4", "Upscale", False, 3)
        jobs = [f"f{k}f{k}f{k}f{k}-0000-4000-8000-00000000000{k}" for k in range(1, 4)]
        for k, job in enumerate(jobs):
            asked.piece(k, 0, 10, 8.0)(job)
            con.execute("INSERT INTO queue (id, position, state, graph, created_at) VALUES (?, ?, ?, '{}', ?)", (job, 900 + k, "done" if k == 0 else "waiting", time.time()))
        con.commit()
        assert segments.ended(con, jobs[0], "done") == []  # one that ended well: the others go on
        assert sorted(segments.ended(con, jobs[1], "failed")) == sorted(jobs[1:])  # those still to run: the caller cancels them
        assert con.execute("SELECT state FROM segmented WHERE id = ?", (asked.id,)).fetchone()[0] == segments.ENDED
        assert segments.ended(con, jobs[2], "cancelled") == []  # said once
        con.execute("DELETE FROM queue WHERE id IN (?,?,?)", jobs)
        con.commit()


def test_a_template_that_says_so_is_given_a_long_video_in_pieces_and_a_short_one_whole():
    """Upscale 2×, more detail says how many frames it takes at a time: a video longer than that is cut, each piece a
    job with no card of its own, known as one from the first job on."""
    import json

    from app import jobs as jobs_mod
    from app import sending, templates, web
    from app.routes import applying
    lib = context.settings.scan_dirs[0]
    shelf = json.loads(templates.file("local:shelf/Video/seedvr2_upscale_video.json").read_text())["extra"]["shelf"]
    assert shelf["segments"] == {"frames": 120, "overlap": 8}
    with TestClient(web.app):
        P, con = users.profile_id(), db.connect()
        long, short = _numbered(lib / "pieces long.mp4", 300), _numbered(lib / "pieces short.mp4", 100)
        jobs_mod.run_now("scan", context.settings)
        ids = {r["path"]: r["id"] for r in con.execute(f"SELECT id, path FROM images WHERE missing = {IMG.PRESENT}")}
        try:
            job = {"4": {"class_type": "LoadVideo", "inputs": {"file": "x.mp4"}}, "5": {"class_type": "GetVideoComponents", "inputs": {"video": ["4", 0]}}}
            body = applying.ApplyIn(path="local:shelf/Video/seedvr2_upscale_video.json", image_ids=[ids[str(long)]])
            assert applying._in_pieces(con, shelf, "videos", job, ids[str(short)], body) is None
            assert applying._in_pieces(con, shelf, "images", job, ids[str(long)], body) is None
            assert applying._in_pieces(con, {}, "videos", job, ids[str(long)], body) is None  # a template that does not say so
            pcs, rate, loader, path = applying._in_pieces(con, shelf, "videos", job, ids[str(long)], body)
            assert (len(pcs), rate, loader, path) == (3, 8.0, "4", long) and sum(k for *_, k in pcs) == 300
            # queued: three jobs that make no card, and the queue knows them as pieces of one video
            asked = segments.Asked(con, P, ids[str(long)], str(long), "Upscale 2×, more detail", False, len(pcs))
            made = [sending.Job(segments.sliced(job, loader, a / rate, n / rate), f"sig-{k}", "task", None, f"Upscale: piece {k + 1} of 3", twice=True, card=False,
                                also=asked.piece(k, head, kept, rate)) for k, (a, n, head, kept) in enumerate(pcs)]
            from app import jobqueue
            jobqueue.set_paused(con, True)
            sent, _late = sending.queue(con, made)
            rows = con.execute(f"SELECT id, source, task FROM queue WHERE id IN ({','.join('?' * 3)}) ORDER BY position", list(sent.values())).fetchall()
            assert [r["source"] for r in rows] == [jobqueue.PIECE] * 3 and [r["task"] for r in rows] == [f"Upscale: piece {k} of 3" for k in (1, 2, 3)]
            assert con.execute("SELECT count(*) FROM segmented_parts WHERE of = ?", (asked.id,)).fetchone()[0] == 3
            assert con.execute(f"SELECT count(*) FROM owned_jobs WHERE owner = ? AND job IN ({','.join('?' * 3)})", (segments.OWNER, *sent.values())).fetchone()[0] == 3
            assert not con.execute(f"SELECT 1 FROM queue WHERE id IN ({','.join('?' * 3)}) AND {jobqueue.MAKES_CARD}", list(sent.values())).fetchone()
            assert not con.execute(f"SELECT 1 FROM queue WHERE id IN ({','.join('?' * 3)}) AND {jobqueue.WAITED_FOR}", list(sent.values())).fetchone()  # they wait while the queue is paused
            # one cancelled: the others go with it
            jobqueue.cancel(con, context.comfy_client, [rows[0]["id"]], wait=False)
            t0 = time.time()
            while con.execute(f"SELECT count(*) FROM queue WHERE id IN ({','.join('?' * 3)}) AND state = 'waiting'", list(sent.values())).fetchone()[0]:
                assert time.time() - t0 < 10
                time.sleep(0.05)
            jobqueue.set_paused(con, False)
        finally:
            for f in (long, short):
                f.unlink()
            jobs_mod.run_now("scan", context.settings)
