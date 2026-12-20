"""Regenera les dues capes de la campanya vermella a doble resolució."""
from PIL import Image, ImageDraw, ImageFont
from post import ASSETS, SIZE, NAME_CENTER

SCALE = 2
PAPER = "#fffdfb"
RED = "#bf161b"


def scaled(*values):
    return tuple(round(value * SCALE) for value in values)


def sparkle(draw, x, y, radius, color):
    # Estel de quatre puntes amb els costats còncaus.
    points = []
    for side in range(4):
        for step in range(25):
            t = step / 25
            dx, dy = radius * t**2, -radius * (1 - t)**2
            for _ in range(side):
                dx, dy = -dy, dx
            points.append(scaled(x + dx, y + dy))
    draw.polygon(points, fill=color)


def build():
    frame = Image.new("RGBA", scaled(*SIZE), "#8f100e")
    draw = ImageDraw.Draw(frame)
    for bounds, color in [
        ((-360, 155, 425, 1095), "#ff996e"),
        ((427, 120, 1390, 1300), "#ac2920"),
        ((149, -115, 1014, 786), "#ffca92"),
        ((135, 480, 1150, 1374), "#cc3028"),
        ((-142, 827, 552, 1556), RED),
        ((-510, 1015, 283, 1742), "#8f100e"),
    ]:
        draw.ellipse(scaled(*bounds), fill=color)

    # La vora clara emmarca la finestra transparent de la foto.
    draw.rounded_rectangle(scaled(55, 188, 1025, 1205), 132 * SCALE, fill=PAPER)
    draw.rounded_rectangle(scaled(67, 200, 1013, 1193), 120 * SCALE, fill=(0, 0, 0, 0))

    overlay = Image.new("RGBA", frame.size)
    draw = ImageDraw.Draw(overlay)
    draw.rounded_rectangle(scaled(110, 42, 970, 268), 32 * SCALE, fill=PAPER)
    for text, y, size, color in [
        ("Els nostres", 107, 62, "#423e40"),
        ("patrocinadors!", 192, 78, RED),
    ]:
        font = ImageFont.truetype(ASSETS / "Shrikhand.ttf", size * SCALE)
        x0, y0, x1, y1 = font.getbbox(text)
        draw.text(((frame.width - x0 - x1) / 2, y * SCALE - (y0 + y1) / 2),
                  text, font=font, fill=color)
    for x, y, radius, color in [
        (210, 108, 36, RED), (256, 91, 13, "#ff986e"),
        (870, 108, 36, RED), (824, 91, 13, "#ff986e"),
        (53, 105, 26, "#ffca92"), (1020, 158, 19, PAPER),
        (36, 1249, 18, "#ffca92"), (635, 1380, 27, "#ffca92"),
        (677, 1361, 11, PAPER),
    ]:
        sparkle(draw, x, y, radius, color)

    x, y = NAME_CENTER
    draw.rounded_rectangle(scaled(x-319, y-109, x+319, y+109), 35*SCALE, fill=PAPER)
    draw.ellipse(scaled(680, 1025, 1070, 1415), fill="#ffca92")
    with Image.open(ASSETS / "caganer.png") as original:
        mascot = original.convert("RGBA")
        mascot = mascot.crop(mascot.getbbox())
        mascot = mascot.resize(scaled(348, 348 * mascot.height / mascot.width), Image.Resampling.LANCZOS)
        overlay.alpha_composite(mascot, scaled(701, 962))
    for image, file in [(frame, "fons.png"), (overlay, "superposicio.png")]:
        image.resize(SIZE, Image.Resampling.LANCZOS).save(ASSETS / file)


if __name__ == "__main__":
    build()
