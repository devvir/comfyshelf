"""Portraits: who an image shows, by age and sex. Two choices, kept like any attribute people give."""
from app.attributes import Module, Show
from app.attributes.kit import attribute

SHOWN = Show(sidebar=150, menu=150, panel=True, create=True)

MODULE = Module("portrait", "Portraits", attributes=(
    attribute("age", "Age", "choice", options={"choices": {"child": "child", "young": "young", "adult": "adult", "old": "old"}}, show=SHOWN),
    attribute("sex", "Sex", "choice", options={"choices": {"female": "female", "male": "male"}}, show=SHOWN),
))
