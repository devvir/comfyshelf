from . import EffectKind, Param

KIND = EffectKind(
    name="stabilise",
    label="Stabilise",
    tip="Steadies a shaky camera. The clip's motion is measured once first, which takes a moment.",
    applies_to="video",
    params=(
        Param("shakiness", "number", "Shakiness", "How shaky the video is. Raise it for quick, large shakes; it is measured again.", 5.0, 1.0, 10.0, 1.0),
        Param("smoothing", "number", "Smoothness", "Seconds of movement averaged together. Higher is steadier but follows a deliberate pan more slowly.", 0.5, 0.1, 5.0, 0.1),
        Param("edges", "choice", "Edges", "Steadying moves the picture, which uncovers its edges. Zoom hides them with one zoom for the whole clip; "
              "Adaptive zooms only as much as each moment needs; Black leaves them black.", "Zoom", choices=("Zoom", "Adaptive", "Black")),
        Param("tripod", "bool", "Tripod", "Holds the view still on the clip's first frame, as if the camera were on a tripod; it is measured again.", False),
    ),
)
