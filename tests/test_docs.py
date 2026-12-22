"""The documentation stays in step with the app."""
import pathlib
import re

from tools import docs_settings

DOCS = pathlib.Path(__file__).resolve().parent.parent / "docs"


def test_the_settings_page_lists_every_setting_as_the_app_has_it():
    assert docs_settings.PAGE.read_text() == docs_settings.written(), "run python -m tools.docs_settings"


def test_every_page_has_its_front_matter_and_is_in_the_contents():
    contents = (DOCS / "README.md").read_text()
    for p in DOCS.rglob("*.md"):
        if p.name == "README.md":
            continue
        head = re.match(r"---\n(.*?)\n---\n", p.read_text(), re.S)
        assert head, f"{p} has no front matter"
        keys = {line.split(":", 1)[0] for line in head.group(1).splitlines()}
        assert {"title", "group", "order"} <= keys, p
        assert f"({p.relative_to(DOCS)})" in contents, f"{p} is not listed in docs/README.md"
