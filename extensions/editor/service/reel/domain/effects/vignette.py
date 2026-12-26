from . import EffectKind, Param

KIND = EffectKind(
    name="vignette",
    label="Vignette",
    tip="Darkens the corners, drawing the eye to the middle.",
    applies_to="video",
    params=(
        Param("strength", "number", "Strength", "How dark the corners get. 0 is none.", 0.5, 0.0, 1.0, 0.05),
    ),
)
