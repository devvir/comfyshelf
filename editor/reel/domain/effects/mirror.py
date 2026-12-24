from . import EffectKind, Param

KIND = EffectKind(
    name="mirror",
    label="Mirror and flip",
    tip="Turns the picture left to right, or upside down.",
    applies_to="video",
    params=(
        Param("horizontal", "bool", "Mirror", "Left becomes right, as in a mirror.", True),
        Param("vertical", "bool", "Flip", "Top becomes bottom.", False),
    ),
)
