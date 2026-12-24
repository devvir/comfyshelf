from ..parts import Service

KIND = "dip_to_black"


def build(length: int, lumas) -> tuple[list[Service], list[Service]]:
    mid = max(1, length // 2)
    return [Service("luma", {})], [Service("brightness", {"level": f"0=1;{mid}=0;{max(mid, length - 1)}=1"})]
