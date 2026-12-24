"""A prompt written in parts, for a video made a part at a time from one prompt box (MiniMax H3's long video): each
part starts on its own line with its number, "#1", "#2" and so on, and holds what happens in that stretch.

    #1 She looks up and smiles.
    #2 She stands and walks to the window.

The whole story stays in one text that is read and edited as one. The workflow takes each part out of it (PATTERN),
and queueing checks it first (problem), so a job never starts with a part missing."""
from __future__ import annotations

import re

MARK = re.compile(r"^[ \t]*#(\d+)\b[ \t:.)\-]*", re.M)


def pattern(k: int) -> str:
    """The regular expression that takes part k's words out of the text (the workflow's RegexExtract, dot matching
    new lines): from its mark to the next part's, or the end."""
    return rf"(?:\A|\n)[ \t]*#{k}\b[ \t:.)\-]*(.*?)(?=\n[ \t]*#\d+\b|\Z)"


def parts(text: str) -> list[tuple[int, str]]:
    """(number, words) of every part marked in the text, in the order written."""
    marks = list(MARK.finditer(text or ""))
    return [(int(m.group(1)), text[m.end():(marks[i + 1].start() if i + 1 < len(marks) else len(text))].strip())
            for i, m in enumerate(marks)]


def write(told: list[str]) -> str:
    """Parts as one text in this format."""
    return "\n\n".join(f"#{k} {t.strip()}" for k, t in enumerate(told, 1))


def problem(text: str, n: int) -> str | None:
    """What is wrong with the text as a prompt of n parts, said for the person who wrote it. None: nothing."""
    found = parts(text)
    each = f"Start each of the {n} parts on its own line with its number: #1, #2 and so on."
    if not found:
        return f"The prompt is not written in parts. {each}"
    marks = list(MARK.finditer(text))
    if text[:marks[0].start()].strip():
        return "The prompt has text before #1. Every sentence belongs to a part."
    numbers = [k for k, _ in found]
    twice = next((k for k in numbers if numbers.count(k) > 1), None)
    if twice is not None:
        return f"The prompt has part #{twice} twice."
    missing = next((k for k in range(1, max(numbers) + 1) if k not in numbers), None)
    if missing is not None:
        return f"The prompt has no part #{missing}."
    if len(found) != n:
        return f"The prompt has {len(found)} {'part' if len(found) == 1 else 'parts'} and the video has {n}. Write {n} parts, or change Parts to {len(found)}."
    if numbers != sorted(numbers):
        return "The parts of the prompt are not in order. Write them from #1 on."
    empty = next((k for k, t in found if not t), None)
    if empty is not None:
        return f"Part #{empty} of the prompt is empty."
    return None
