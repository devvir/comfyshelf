"""Image attributes (app/attributes): what an image can have, of which type, and where each shows."""
from __future__ import annotations

from fastapi import APIRouter

from .. import attributes
from .. import schemas as S

router = APIRouter()


@router.get("/api/attributes", response_model=S.Attributes)
def overview():
    """Every attribute (in module order), every type, and the modules that define them."""
    return {"attributes": [a.to_json() for a in attributes.all()],
            "types": [{"id": t.id, "label": t.label, "value": t.value, "ranged": t.ranged, "needs": list(t.needs)} for t in attributes.all_types().values()],
            "modules": [{"id": m.id, "label": m.label, "builtin": m.builtin, "attributes": [a.id for a in m.attributes]} for m in attributes.all_modules()]}
