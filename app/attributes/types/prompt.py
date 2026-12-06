"""A prompt: its hash, a name several prompts share, or a category of names."""
from .. import Type


def named_first(items: list[dict]) -> list[dict]:
    """Prompts with a name first, by name; then the others by their text."""
    from ...comfymeta import natural
    return sorted(items, key=lambda o: (not o.get("alias"), natural(o.get("alias") or o.get("text") or o["value"])))


TYPE = Type("prompt", "Prompt", "text", sort=named_first)
