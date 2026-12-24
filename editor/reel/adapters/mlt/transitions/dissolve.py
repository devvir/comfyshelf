from ..parts import Service

KIND = "dissolve"


def build(length: int, lumas) -> tuple[list[Service], list[Service]]:
    return [Service("luma", {})], []
