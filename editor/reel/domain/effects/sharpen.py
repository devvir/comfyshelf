from . import EffectKind, Param

KIND = EffectKind(
    name="sharpen",
    label="Sharpen",
    tip="Makes edges and fine detail crisper.",
    applies_to="video",
    params=(
        Param("amount", "number", "Amount", "How much crisper. Too much shows halos around edges.", 1.0, 0.0, 3.0, 0.05),
    ),
)
