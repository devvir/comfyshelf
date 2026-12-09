import os

os.environ.setdefault("SHELF_HOSTS", "testserver")  # TestClient's address (app/access.known_host)
os.environ["COMFYSHELF_STRICT_API"] = "1"  # a route answering what it doesn't declare fails (app/schemas.py)
