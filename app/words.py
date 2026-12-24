"""How sentences the server writes count things, as the page's lib/format.ts does: one way, so none says "1 jobs"."""


def counted(n: int, word: str, many: str | None = None) -> str:
    """The word as a count calls it: "job" for 1, "jobs" for any other (0 too)."""
    return word if n == 1 else (many or word + "s")


def plural(n: int, word: str, many: str | None = None) -> str:
    """With the count: "3 jobs"."""
    return f"{n} {counted(n, word, many)}"
