from . import EffectKind, Param

KIND = EffectKind(
    name="volume",
    label="Volume",
    tip="Makes the clip's sound louder or quieter.",
    applies_to="audio",
    params=(
        Param("gain_db", "number", "Gain", "In decibels. 0 leaves the sound as it is, -6 is about half as loud.", 0.0, -60.0, 24.0, 0.5),
    ),
)
