"""Compon un post a partir de dues capes PNG, una foto i el nom de la botiga."""
from io import BytesIO
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

ASSETS = Path(__file__).parent / "assets"
SIZE = (1080, 1440)
NAME_CENTER = (353, 1235)
ANGLE = -5
MAX_BYTES = 20_000_000


def place(layer, image, center):
    rotated = image.rotate(ANGLE, expand=True, resample=Image.Resampling.BICUBIC)
    layer.alpha_composite(rotated, (center[0] - rotated.width // 2, center[1] - rotated.height // 2))


def name_label(name):
    name = " ".join(name.split())
    if not 1 <= len(name) <= 90:
        raise ValueError("El nom ha de tenir entre 1 i 90 caràcters.")
    label = Image.new("RGBA", (550, 170))
    draw = ImageDraw.Draw(label)
    for size in range(64, 13, -2):
        font = ImageFont.truetype(ASSETS / "Outfit.ttf", size)
        font.set_variation_by_axes([800])
        if size > 22 and any(font.getlength(word) > 540 for word in name.split()):
            continue
        lines = []
        line = ""
        for word in name.split():
            candidate = (line + " " + word).strip()
            if line and font.getlength(candidate) > 540:
                lines.append(line)
                line = ""
            # També admet noms comercials llargs sense espais.
            while font.getlength(word) > 540:
                cut = len(word) - 1
                while font.getlength(word[:cut]) > 540:
                    cut -= 1
                lines.append(word[:cut])
                word = word[cut:]
            line = (line + " " + word).strip()
        lines.append(line)
        if len(lines) > 3:
            continue
        text = "\n".join(lines)
        options = dict(font=font, align="center", spacing=4)
        x, y, right, bottom = draw.multiline_textbbox((0, 0), text, **options)
        if right - x <= 550 and bottom - y <= 164:
            draw.multiline_text(((550 - right - x) / 2, (170 - bottom - y) / 2),
                                text, fill="#191312", **options)
            return label
    raise ValueError("Escurça el nom de la botiga.")


def render(name, photo):
    label = name_label(name)
    if len(photo) > MAX_BYTES:
        raise ValueError("La foto supera els 20 MB.")
    with Image.open(ASSETS / "fons.png") as frame, Image.open(ASSETS / "superposicio.png") as overlay:
        if frame.size != SIZE or overlay.size != SIZE or frame.mode != "RGBA":
            raise ValueError("Calen dues capes PNG de 1080 × 1440 amb transparència.")
        box = ImageOps.invert(frame.getchannel("A")).getbbox()
        if not box:
            raise ValueError("Falta la finestra transparent del fons.")
        left, top, right, bottom = box
        with Image.open(BytesIO(photo), formats=("JPEG", "PNG", "WEBP")) as source:
            if source.width * source.height > 32_000_000:
                raise ValueError("La foto supera els 32 megapíxels. Envia-la com a foto.")
            source.draft("RGB", (right - left, bottom - top))
            ImageOps.exif_transpose(source, in_place=True)
            crop = ImageOps.fit(source.convert("RGBA"), (right - left, bottom - top),
                                method=Image.Resampling.LANCZOS)
        post = Image.new("RGBA", SIZE, "#fffaf4")
        post.alpha_composite(crop, (left, top))
        post.alpha_composite(frame)
        post.alpha_composite(overlay.convert("RGBA"))
        place(post, label, NAME_CENTER)
    output = BytesIO()
    post.convert("RGB").save(output, "PNG")
    return output.getvalue()


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name")
    parser.add_argument("photo", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_bytes(render(args.name, args.photo.read_bytes()))
