"""Regenera les dues capes de la plantilla original a doble resolució."""
from PIL import Image, ImageDraw, ImageFont
from post import ASSETS, SIZE, NAME_CENTER, place

SCALE = 2
PAPER = "#fffdf9"


def scaled(*values):
    return tuple(value * SCALE for value in values)


def card(size, title=None):
    image = Image.new("RGBA", scaled(*size))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((0, 0, image.width - 1, image.height - 1), 46 * SCALE, fill=PAPER)
    if title:
        font = ImageFont.truetype(ASSETS / "Shrikhand.ttf", 50 * SCALE)
        opts = dict(font=font, spacing=0, align="center")
        x, y, r, b = draw.multiline_textbbox((0, 0), title, **opts)
        draw.multiline_text(((image.width - r - x) / 2, (image.height - b - y) / 2),
                            title, fill="#191312", **opts)
    return image


def build():
    frame = Image.new("RGBA", scaled(*SIZE), "#c7af91")
    draw = ImageDraw.Draw(frame)
    for bounds, color in [
        ((-245, 70, 177, 1085), "#f6dfb6"), ((769, 70, 1355, 1075), "#f6dfb6"),
        ((29, 22, 678, 863), PAPER), ((-355, 642, 339, 1388), "#ffc15f"),
        ((721, 639, 1532, 1393), "#ffc15f"), ((120, 753, 799, 1400), "#ff9773"),
        ((500, 741, 1001, 1295), "#ff9773")
    ]:
        draw.ellipse(scaled(*bounds), fill=color)
    for box, radius in [((21, 157, 1003, 500), 165), ((49, 483, 1010, 836), 145),
                        ((23, 818, 1016, 1177), 162)]:
        draw.rounded_rectangle(scaled(*box), radius * SCALE, fill=(0, 0, 0, 0))
    overlay = Image.new("RGBA", frame.size)
    place(overlay, card((640, 210)), scaled(*NAME_CENTER))
    place(overlay, card((640, 166), "Els nostres\npatrocinadors!"), scaled(682, 148))
    with Image.open(ASSETS / "caganer.png") as original:
        mascot = original.convert("RGBA")
        mascot = mascot.crop(mascot.getbbox())
        mascot = mascot.resize(scaled(362, 441), Image.Resampling.LANCZOS)
        overlay.alpha_composite(mascot, scaled(684, 967))
    for image, file in [(frame, "fons.png"), (overlay, "superposicio.png")]:
        image.resize(SIZE, Image.Resampling.LANCZOS).save(ASSETS / file)


if __name__ == "__main__":
    build()
