from __future__ import annotations

import sqlite3


def up(c: sqlite3.Connection) -> None:
    """Your stars belong to a space, like the rest of what people give: each rating goes to every space that has an
    image with that content (root's when none has). The ratings table stays, unused, for one release."""
    c.execute("""INSERT OR IGNORE INTO attribute_values (profile, attr, kind, target, value, at)
                 SELECT s.profile, 'stars', 'image', r.sha256, r.stars, r.at FROM ratings r
                 JOIN (SELECT DISTINCT profile, sha256 FROM images UNION SELECT 0, sha256 FROM ratings
                       WHERE sha256 NOT IN (SELECT sha256 FROM images)) s ON s.sha256 = r.sha256""")
