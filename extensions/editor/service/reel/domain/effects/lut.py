from . import EffectKind, Param

KIND = EffectKind(
    name="lut",
    label="Colour look (LUT)",
    tip="Applies a colour look from a .cube file, as colourists and cameras share them.",
    applies_to="video",
    params=(
        Param("file", "media", "Look file", "The .cube file with the look.", "", accepts="look"),
    ),
)
