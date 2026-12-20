import unittest
from io import BytesIO
from unittest.mock import patch

from PIL import Image
import bot
from post import SIZE, name_label, render


def photo():
    stream = BytesIO()
    image = Image.new("RGB", (400, 200), "#234567")
    image.save(stream, "JPEG")
    return stream.getvalue()


class TestPost(unittest.TestCase):
    def test_layers(self):
        source = photo()
        with Image.open(BytesIO(source)) as decoded:
            color = decoded.getpixel((200, 100))
        with Image.open(BytesIO(render("Floristeria Violeta", source))) as post:
            self.assertEqual(post.size, SIZE)
            self.assertEqual(post.format, "PNG")
            self.assertEqual(post.getpixel((0, 0)), (199, 175, 145))
            self.assertEqual(post.getpixel((540, 700)), color)
            self.assertNotEqual(post.getpixel((830, 1020)), color)

    def test_labels(self):
        for name in ["Ànima", "Floristeria Violeta", "W" * 90, "L’Obrador de l’Àngela i els fills"]:
            left, top, right, bottom = name_label(name).getbbox()
            self.assertTrue(0 < left < right < 550 and 0 < top < bottom < 170)
        for name in ["  ", "x" * 91]:
            with self.assertRaises(ValueError):
                name_label(name)

    @patch("bot.model")
    @patch("bot.telegram")
    @patch("bot.send_post")
    @patch("bot.download_photo", return_value=photo())
    def test_telegram(self, download, send, telegram, model):
        message = {"chat": {"type": "private", "id": 7}, "from": {"id": 7}}
        image = {"photo": [{"file_id": "small"}, {"file_id": "large"}]}
        for updates in [
            [dict(image, caption="Floristeria Violeta")],
            [image, {"text": "Floristeria Violeta"}],
            [{"text": "/post Floristeria Violeta"}, image],
        ]:
            sessions = {}
            send.reset_mock()
            for fields in updates:
                bot.handle({"message": message | fields}, {7}, sessions)
            download.assert_called_with("large")
            send.assert_called_once()
            self.assertEqual(send.call_args.args[1], render("Floristeria Violeta", photo()))
            self.assertIsNone(sessions[7].photo_id)
        model.assert_not_called()
