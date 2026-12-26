"""A model file, in a folder under the models folders. Here under another precision's name counts (families.present), and
so does one in the archive: the jobs read it there."""
from .. import archive, db, families


def missing(file: str, need: dict) -> list[dict]:
    folder = str(need.get("folder") or "").strip("/")
    names = [rel.split("/", folder.count("/") + 1)[-1] for rel in {*archive.on_disk(), *archive.archived(db.connect())} if rel.startswith(folder + "/")]
    return [] if families.present(file, names) else [{"name": file.rsplit("/", 1)[-1], "url": str(need.get("url") or ""), "where": f"models/{folder}"}]
