import sys
from fractions import Fraction
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from reel.domain.media import SourceFacts  # noqa: E402
from reel.domain.model import Project, Track  # noqa: E402

TEN_SECONDS = SourceFacts(kind="video", duration=Fraction(10), rate=Fraction(30), width=640, height=360, has_audio=True)
SILENT = SourceFacts(kind="video", duration=Fraction(10), rate=Fraction(30), width=640, height=360, has_audio=False)
MUSIC = SourceFacts(kind="audio", duration=Fraction(60), rate=None, has_audio=True)
STILL = SourceFacts(kind="image", duration=None, rate=None, width=640, height=360)


class Counter:
    """Ids in the order they are asked for: clip1, clip2, ..."""

    def __init__(self):
        self.n = 0

    def new(self, prefix: str) -> str:
        self.n += 1
        return f"{prefix}{self.n}"


@pytest.fixture
def ids():
    return Counter()


@pytest.fixture
def empty():
    return Project(id="p", name="Test", width=640, height=360, rate=Fraction(30), tracks=(Track("v1", "video"), Track("a1", "audio")))
