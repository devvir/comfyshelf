"""The engine's pack installer (engine/install_nodes.sh): each pack at its commit, its repository kept in the cache
between builds and only fetched again for a commit it lacks."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GIT = ["git", "-c", "user.email=a@b", "-c", "user.name=a"]


def commit(repo: Path, name: str) -> str:
    (repo / name).write_text(name)
    subprocess.run([*GIT, "-C", str(repo), "add", name], check=True)
    subprocess.run([*GIT, "-C", str(repo), "commit", "-qm", name], check=True)
    return subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()


def install(tmp: Path, url: str, sha: str):
    (tmp / "list").write_text(f"# a pack\n{url} {sha}\n")
    into = tmp / "into"
    subprocess.run(["rm", "-rf", str(into)], check=True)
    into.mkdir()
    subprocess.run(["sh", str(ROOT / "engine/install_nodes.sh"), str(tmp / "list"), str(into), str(tmp / "cache")], check=True, capture_output=True)
    return into / "Pack"


def test_packs_at_their_commit_from_the_cache(tmp_path):
    repo = tmp_path / "Pack"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    first = commit(repo, "one.py")
    (tmp_path / "cache").mkdir()
    pack = install(tmp_path, f"file://{repo}", first)
    assert (pack / "one.py").exists() and not (pack / ".git").exists()  # no requirements.txt: fine
    second = commit(repo, "two.py")
    assert (install(tmp_path, f"file://{repo}", second) / "two.py").exists()  # a newer commit: fetched into the cache
    assert not (install(tmp_path, f"file://{repo}", first) / "two.py").exists()  # an older one: from the cache
