from . import EffectKind, Param


def _shift(name: str, label: str, tone: str) -> Param:
    return Param(name, "number", label, f"Pushes the {tone} toward this colour, or away from it below 0.", 0.0, -1.0, 1.0, 0.01)


KIND = EffectKind(
    name="color_balance",
    label="Colour balance",
    tip="Tints shadows, mid tones and highlights separately, to warm a scene or correct a colour cast.",
    applies_to="video",
    params=tuple(
        _shift(f"{tone[0]}{c[0]}", f"{tone.capitalize()} {c}", tone)
        for tone in ("shadows", "midtones", "highlights") for c in ("red", "green", "blue")
    ),
)
