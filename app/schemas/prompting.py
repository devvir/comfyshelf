"""The prompt helper (routes/prompting.py)."""
from __future__ import annotations

from pydantic import BaseModel, Field

from ._base import Out


class PromptStyle(Out):
    id: str
    label: str
    about: str        # which models it is for
    families: list[str]


class PromptModel(Out):
    name: str
    here: bool        # the engine has the file
    url: str          # where to download it
    folder: str       # into the models folder's


class PromptWriter(Out):
    file: str         # what a rewrite names to be written by it
    label: str
    cloud: bool = False  # a service on the internet: what is written from leaves ComfyShelf


class PromptHelper(Out):
    styles: list[PromptStyle]
    model: PromptModel
    writers: list[PromptWriter] = []  # others that can write in the model's place: a language model server's, and a cloud service's when root offers one
    vision: PromptModel  # the language model that describes a picture: the first the engine has, else the one to download
    learned: int      # corrected or accepted rewrites kept, all styles


class PromptRewrite(Out):
    id: int
    style: str
    source: str
    state: str        # waiting | done | failed
    result: str | None = None
    final: str | None = None
    error: str | None = None
    examples: int = 0  # how many past rewrites it was given as examples
    told: str | None = None  # the instructions the language model was given
    job: str | None = None  # the engine job that writes it (cancelled when the window is closed before it answers)


class PromptWritten(Out):
    """What a language model has written of something until now."""
    tokens: int
    text: str


class RewriteBody(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    style: str | None = None     # a style's id; else the family's
    family: str | None = None
    parts: int | None = Field(default=None, ge=1, le=50)  # split the text into this many numbered parts instead (app/prompt_parts)
    writer: str = Field("", max_length=300)  # one of the helper's writers (its file), in place of the engine's model


class DescribeBody(BaseModel):
    image_id: int
    video: bool = False          # for a model that makes videos (else pictures): what the description is written for


class RewritesBody(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=200)
    style: str | None = None
    family: str | None = None


class UseBody(BaseModel):
    final: str = Field(max_length=8000)
