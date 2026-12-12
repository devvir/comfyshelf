"""The API's answers: the sidebar."""
from __future__ import annotations

from ._base import Out


class PromptItem(Out):
    value: str
    alias: str | None = None
    label: str | None
    count: int
    members: int | None = None
    hashes: list[str] | None = None
    text: str | None = None
    negative: str | None = None
    category: bool | None = None
    children: list[PromptItem] | None = None
    exact: bool | None = None


class FacetItem(Out):
    value: str | int | float
    count: int
    label: str | None = None
    queued: int = 0  # jobs waiting in the queue that will have it (collections, tags)


class Facet(Out):
    items: list[FacetItem]
    total: int


class PromptFacet(Out):
    items: list[PromptItem]
    total: int


class SearchFacet(Out):
    """A filter's "show all" list: prompts, or plain values."""
    items: list[PromptItem | FacetItem]
    total: int


class Counts(Out):
    total: int
    with_meta: int
    queued: int = 0  # jobs queued for images (placeholders.py)
    missing: int
    trash: int = 0


class ScoreCounts(Out):
    done: int
    of: int
    status: str


class Facets(Out):
    values: dict[str, SearchFacet]  # per attribute with values (its key): the few the sidebar shows, and the picked ones
    unnamed: int
    aliases: list[str]
    counts: Counts
    scores: ScoreCounts


class NavPrompt(Out):
    hash: str
    count: int
    span: int
    alias: str | None
