"""How an image was made, read from its file: fixed, never set by people. Shown or hidden, never redefined."""
from .. import Attribute, Module, Show

G = "generation"
MODULE = Module("core_generation", "Generation", builtin=True, attributes=(
    Attribute("prompt", "Prompt", "prompt", G, show=Show(axis=True)),
    Attribute("model", "Model", "text", G, show=Show(sidebar=50, panel=True, axis=True)),
    Attribute("lora", "LoRA", "text", G, many=True, show=Show(sidebar=60, panel=True, axis=True)),
    Attribute("lora_strength", "LoRA strength", "text", G, many=True, show=Show(axis=True)),
    Attribute("sampler", "Sampler", "text", G, show=Show(sidebar=70, panel=True, axis=True)),
    Attribute("scheduler", "Scheduler", "text", G, show=Show(sidebar=80, panel=True, axis=True)),
    Attribute("steps", "Steps", "number", G, show=Show(sidebar=90, panel=True, axis=True)),
    Attribute("cfg", "CFG", "number", G, show=Show(sidebar=100, panel=True, axis=True)),
    Attribute("seed", "Seed", "number", G, show=Show(sidebar=110, panel=True, axis=True)),
    Attribute("dims", "Dimensions", "text", G, show=Show(panel=True, axis=True)),
))
