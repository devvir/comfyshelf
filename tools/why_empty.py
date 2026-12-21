"""Lists each collection with no image to show, and why it is still kept: images in the trash, images whose file is
missing, a prompt whose images were all filed elsewhere, or jobs waiting in the queue.

Run inside the API container: docker exec -i -w /srv comfyshelf-api python3 - < tools/why_empty.py"""
from app import config, db, waiting
db.init(config.load().db_path)
c = db.connect()
W = waiting.table(c)
q = f"""
WITH v AS (SELECT profile, lower(value) k, MIN(value) name, kind, target FROM attribute_values WHERE attr = 'collection' AND value IS NOT NULL GROUP BY profile, lower(value), kind, target),
own AS (SELECT v.profile, v.k, v.name, i.missing FROM v JOIN images i ON i.profile = v.profile AND i.sha256 = v.target WHERE v.kind = 'image'),
via AS (SELECT v.profile, v.k, v.name, i.missing,
               EXISTS (SELECT 1 FROM attribute_values o WHERE o.profile = i.profile AND o.attr = 'collection' AND o.kind = 'image' AND o.target = i.sha256) shadowed
        FROM v JOIN images i ON i.profile = v.profile AND i.prompt_hash = v.target WHERE v.kind = 'prompt'),
jobs AS (SELECT v.profile, v.k, COUNT(*) n FROM v JOIN {W} q ON q.profile = v.profile AND q.prompt_hash = v.target WHERE v.kind = 'prompt' GROUP BY 1, 2)
SELECT v.profile, MIN(v.name) name,
  (SELECT COUNT(*) FROM own o WHERE o.profile = v.profile AND o.k = v.k AND o.missing = 0) + (SELECT COUNT(*) FROM via o WHERE o.profile = v.profile AND o.k = v.k AND o.missing = 0 AND NOT o.shadowed) shown,
  (SELECT COUNT(*) FROM own o WHERE o.profile = v.profile AND o.k = v.k AND o.missing = 2) + (SELECT COUNT(*) FROM via o WHERE o.profile = v.profile AND o.k = v.k AND o.missing = 2 AND NOT o.shadowed) trashed,
  (SELECT COUNT(*) FROM own o WHERE o.profile = v.profile AND o.k = v.k AND o.missing = 1) + (SELECT COUNT(*) FROM via o WHERE o.profile = v.profile AND o.k = v.k AND o.missing = 1 AND NOT o.shadowed) missing,
  (SELECT COUNT(*) FROM via o WHERE o.profile = v.profile AND o.k = v.k AND o.shadowed) moved_out,
  coalesce((SELECT n FROM jobs j WHERE j.profile = v.profile AND j.k = v.k), 0) waiting
FROM v GROUP BY v.profile, v.k HAVING shown = 0 ORDER BY 1, 2"""
print("space | collection | in trash | file missing | images of its prompts filed elsewhere | jobs waiting")
for r in c.execute(q):
    print(r["profile"], "|", r["name"], "|", r["trashed"], "|", r["missing"], "|", r["moved_out"], "|", r["waiting"])
