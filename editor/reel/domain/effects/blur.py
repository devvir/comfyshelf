from . import EffectKind, Param

KIND = EffectKind(
    name="blur",
    label="Blur",
    tip="Softens the whole picture.",
    applies_to="video",
    params=(
        Param("radius", "number", "Radius", "How far each point spreads, in pixels of the exported video.", 5.0, 0.0, 100.0, 0.5),
    ),
)
