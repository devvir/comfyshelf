from ..parts import Service

KIND = "wipe"


def build(length: int, lumas) -> tuple[list[Service], list[Service]]:
    return [Service("luma", {"resource": lumas.horizontal(), "softness": 0.05})], []
