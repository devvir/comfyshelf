from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Artifacts found by their content: a job that loads an earlier version of a video names it by its hash
    (inpaint.upload_name), and New task hands that file in with the job (generate.library_inputs)."""
    c.execute("CREATE INDEX IF NOT EXISTS ix_artifacts_sha ON artifacts(sha256)")
