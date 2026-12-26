from . import EffectKind, Param

KIND = EffectKind(
    name="bass_treble",
    label="Bass and treble",
    tip="Raises or lowers the low and the high sounds.",
    applies_to="audio",
    params=(
        Param("bass", "number", "Bass", "The low sounds, in decibels. Above 0 is fuller, below is thinner.", 0.0, -20.0, 20.0, 0.5),
        Param("treble", "number", "Treble", "The high sounds, in decibels. Above 0 is brighter, below is duller.", 0.0, -20.0, 20.0, 0.5),
    ),
)
