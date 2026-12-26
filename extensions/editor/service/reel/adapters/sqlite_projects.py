"""Projects kept in SQLite. Each history step is a row written once: an edit adds one row and an undo moves one, so
saving never rewrites a long history. Documents read are kept in memory, since every request reads its project."""
import json
import sqlite3
import threading
import time
from collections import OrderedDict

from ..domain import codec
from ..domain.history import Document, Step

SCHEMA = """
CREATE TABLE IF NOT EXISTS projects (id TEXT PRIMARY KEY, revision INTEGER NOT NULL, project TEXT NOT NULL,
                                     name TEXT NOT NULL, changed REAL NOT NULL, space TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS steps (project TEXT NOT NULL, n INTEGER NOT NULL, side TEXT NOT NULL, label TEXT NOT NULL,
                                  data TEXT NOT NULL, PRIMARY KEY (project, side, n));
CREATE INDEX IF NOT EXISTS projects_changed ON projects (space, changed DESC);
"""


class SqliteProjects:
    def __init__(self, path: str, keep: int = 32):
        self.db = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.executescript(SCHEMA)
        self.lock = threading.Lock()  # one connection for every request's thread: each use of it is made alone
        self.docs: OrderedDict[str, Document] = OrderedDict()
        self.keep = keep

    def load(self, project_id: str) -> Document | None:
        with self.lock:
            if project_id in self.docs:
                self.docs.move_to_end(project_id)
                return self.docs[project_id]
            row = self.db.execute("SELECT revision, project FROM projects WHERE id = ?", (project_id,)).fetchone()
            if row is None:
                return None
            steps = self.db.execute("SELECT n, side, label, data FROM steps WHERE project = ? ORDER BY n", (project_id,)).fetchall()
            doc = Document(codec.project_from_data(json.loads(row[1])),
                           past=tuple(Step(lb, codec.project_from_data(json.loads(d)), n) for n, side, lb, d in steps if side == "past"),
                           future=tuple(Step(lb, codec.project_from_data(json.loads(d)), n) for n, side, lb, d in steps if side == "future"),
                           revision=row[0])
            self._keep(doc)
            return doc

    def space_of(self, project_id: str) -> str | None:
        with self.lock:
            row = self.db.execute("SELECT space FROM projects WHERE id = ?", (project_id,)).fetchone()
        return row[0] if row else None

    def save(self, doc: Document, space: str | None = None) -> None:
        pid = doc.project.id
        want = {(s.n, "past"): s for s in doc.past} | {(s.n, "future"): s for s in doc.future}
        with self.lock:
            have = {(n, side) for n, side in self.db.execute("SELECT n, side FROM steps WHERE project = ?", (pid,))}
            self.db.execute("BEGIN")
            try:
                self.db.execute("INSERT INTO projects (id, revision, project, name, changed, space) VALUES (?, ?, ?, ?, ?, ?) "
                                "ON CONFLICT (id) DO UPDATE SET revision = excluded.revision, project = excluded.project, "
                                "name = excluded.name, changed = excluded.changed",  # a project keeps its space
                                (pid, doc.revision, json.dumps(codec.project_to_data(doc.project)), doc.project.name, time.time(), space or ""))
                self.db.executemany("DELETE FROM steps WHERE project = ? AND n = ? AND side = ?", [(pid, n, side) for n, side in have - want.keys()])
                self.db.executemany("INSERT INTO steps (project, n, side, label, data) VALUES (?, ?, ?, ?, ?)",
                                    [(pid, n, side, want[n, side].label, json.dumps(codec.project_to_data(want[n, side].project)))
                                     for n, side in want.keys() - have])
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise
            self._keep(doc)

    def delete(self, project_id: str) -> None:
        with self.lock:
            self.db.execute("DELETE FROM steps WHERE project = ?", (project_id,))
            self.db.execute("DELETE FROM projects WHERE id = ?", (project_id,))
            self.docs.pop(project_id, None)

    def all(self, space: str) -> list[Document]:
        with self.lock:
            ids = [r[0] for r in self.db.execute("SELECT id FROM projects WHERE space = ? ORDER BY changed DESC", (space,))]
        return [d for d in (self.load(i) for i in ids) if d]

    def _keep(self, doc: Document) -> None:
        self.docs[doc.project.id] = doc
        self.docs.move_to_end(doc.project.id)
        while len(self.docs) > self.keep:
            self.docs.popitem(last=False)
