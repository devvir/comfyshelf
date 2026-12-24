from . import EffectKind, Param

KIND = EffectKind(
    name="denoise",
    label="Denoise",
    tip="Smooths away grain and noise, within each frame and from one frame to the next.",
    applies_to="video",
    params=(
        Param("strength", "number", "Strength", "How much noise is smoothed away. Too much makes the picture waxy.", 4.0, 0.0, 20.0, 0.5),
    ),
)
