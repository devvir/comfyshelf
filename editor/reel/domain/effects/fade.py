from . import EffectKind, Param

KIND = EffectKind(
    name="fade",
    label="Fade",
    tip="Fades the clip in from black and silence, or out to them.",
    applies_to="any",
    params=(
        Param("fade_in", "number", "Fade in", "Seconds from black at the clip's start. 0 for none.", 0.0, 0.0, 60.0, 0.1),
        Param("fade_out", "number", "Fade out", "Seconds to black at the clip's end. 0 for none.", 0.0, 0.0, 60.0, 0.1),
        Param("picture", "bool", "Picture", "Fades the picture.", True),
        Param("sound", "bool", "Sound", "Fades the sound.", True),
    ),
    split=lambda p, at: ({**p, "fade_out": 0.0}, {**p, "fade_in": 0.0}),  # the fade in stays at the start, the fade out at the end
    # two parts join when the fades are at the outer ends only; one where they meet would be lost
    join=lambda a, b, at: {**a, "fade_out": b["fade_out"]}
    if (a["picture"], a["sound"]) == (b["picture"], b["sound"]) and not a["fade_out"] and not b["fade_in"] else None,
)
