"""The app's icons (web/public/icons): a shelf with three pictures, amber and sky on the app's near-black.
Run again after changing the drawing: python3 tools/icons.py. Drawn large and scaled down, so edges stay smooth."""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "web" / "public" / "icons"
BG, AMBER, SKY, DIM = (14, 16, 20), (255, 178, 36), (92, 203, 255), (217, 132, 0)
S = 1024


def draw(safe: float, round_bg: bool) -> Image.Image:
    """The picture on a square of S; safe: the share of the square the drawing keeps to (maskable icons: 0.8)."""
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if round_bg:
        d.rounded_rectangle((0, 0, S - 1, S - 1), radius=int(S * 0.22), fill=BG)
    else:
        d.rectangle((0, 0, S, S), fill=BG)
    k = S * safe / 1024          # drawing units: a 1024 box, centred
    o = (S - 1024 * k) / 2
    box = lambda x0, y0, x1, y1: (o + x0 * k, o + y0 * k, o + x1 * k, o + y1 * k)  # noqa: E731
    w = 34 * k
    d.rounded_rectangle(box(250, 300, 470, 700), radius=28 * k, outline=AMBER, width=int(w))   # a tall picture
    d.polygon([(o + x * k, o + y * k) for x, y in ((285, 650), (355, 525), (405, 605), (435, 565), (435, 650))], fill=AMBER)
    d.rounded_rectangle(box(500, 400, 680, 700), radius=24 * k, fill=SKY)                      # a filled one
    d.rounded_rectangle(box(710, 480, 820, 700), radius=20 * k, outline=DIM, width=int(w * 0.9))  # a small one
    d.rounded_rectangle(box(200, 712, 870, 770), radius=29 * k, fill=AMBER)                    # the shelf
    return im


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    plain, mask = draw(1.0, True), draw(0.8, False)
    for n in (192, 512):
        plain.resize((n, n), Image.LANCZOS).save(OUT / f"icon-{n}.png")
        mask.resize((n, n), Image.LANCZOS).save(OUT / f"maskable-{n}.png")
    draw(0.9, False).convert("RGB").resize((180, 180), Image.LANCZOS).save(OUT / "apple-touch-icon.png")  # iOS rounds it
    plain.resize((48, 48), Image.LANCZOS).save(OUT / "favicon.png")
    draw(1.05, False).convert("RGB").resize((96, 96), Image.LANCZOS).save(OUT / "badge.png")


if __name__ == "__main__":
    main()
