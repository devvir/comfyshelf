"""The API description the frontend's types are generated from is the server's of now."""
from pathlib import Path

SPEC = Path(__file__).resolve().parent.parent / "web" / "src" / "api" / "openapi.json"


def test_frontend_types_are_current():
    from app import openapi
    assert SPEC.read_text() == openapi.text(), "the API changed: run npm run api in web/ (then fix what tsc finds)"
