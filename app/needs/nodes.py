"""Nodes of the engine, by their type. The pack that has each is what is offered."""
from .. import context, nodes_needed


def missing(types: list[str], need: dict) -> list[dict]:
    have = context.comfy_client.object_info()
    return nodes_needed.needs(sorted(t for t in types if t not in have))
