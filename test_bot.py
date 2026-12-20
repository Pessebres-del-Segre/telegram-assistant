import json
import unittest
from time import monotonic
from unittest.mock import Mock, patch

import bot
from agent import Session, confirm, propose, react

SHOPS = {"year": 2026, "shops": [
    {"id": "abc", "nom": "Forn", "adreca": "Plaça", "lat": 41, "lon": 1, "revision": 2}
]}


def call(name, **args):
    return {"role": "assistant", "tool_calls": [
        {"id": "a", "type": "function", "function": {"name": name, "arguments": json.dumps(args)}}
    ]}


class TestAgent(unittest.TestCase):
    def test_react_and_confirmation(self):
        session = Session(expires=monotonic() + 60)
        model = Mock(side_effect=[call("botigues"), call("edita", id="abc", nom="Forn Nou")])
        api = Mock(return_value=SHOPS)
        react(session, "Canvia el nom del Forn a Forn Nou", model, api)
        self.assertEqual(model.call_args.args[0][3]["role"], "tool")
        self.assertTrue(all(c.args[0] == "GET" for c in api.call_args_list))
        nonce = session.proposal.nonce
        confirm(session, "ok", nonce, api)
        api.assert_called_with("PUT", "admin/2026/abc", {
            "nom": "Forn Nou", "adreca": "Plaça", "lat": 41, "lon": 1, "revision": 2})
        api.reset_mock()
        confirm(session, "ok", nonce, api)
        api.assert_not_called()

    @patch("bot.telegram")
    @patch("bot.api", return_value=SHOPS)
    @patch("bot.model", side_effect=[{"content": "Quina botiga?"},
                                    call("alta", nom="Nou", ubicacio="telegram")])
    def test_shared_location(self, model, api, telegram):
        sessions = {}
        msg = {"chat": {"type": "private", "id": 7}, "from": {"id": 7}}
        point = {"latitude": 41.9, "longitude": 0}
        bot.handle({"message": dict(msg, location=point)}, {7}, sessions)
        bot.handle({"message": dict(msg, text="Afegeix Nou aquí")}, {7}, sessions)
        button = telegram.call_args.kwargs["reply_markup"]["inline_keyboard"][0][0]
        callback = {"from": msg["from"], "message": msg, "data": button["callback_data"], "id": "q"}
        bot.handle({"callback_query": callback}, {7}, sessions)
        api.assert_called_with("POST", "admin/2026", {"nom": "Nou", "adreca": "", "lat": 41.9, "lon": 0})

    @patch("bot.telegram")
    @patch("bot.model")
    def test_private_allowlist(self, model, telegram):
        for kind, uid in [("private", 8), ("group", 7)]:
            bot.handle({"message": {"chat": {"type": kind, "id": uid},
                                    "from": {"id": uid}, "text": "hola"}}, {7}, {})
        model.assert_not_called()
        telegram.assert_not_called()

    def test_publication(self):
        api = Mock(return_value=[{"id": 9, "text": "Per Nadal..."}])
        session = Session(expires=monotonic() + 60)
        react(session, "Publica el 9", Mock(return_value=call("valida", id=9)), api)
        self.assertIn("Per Nadal", session.proposal.label)
        nonce = session.proposal.nonce
        confirm(session, "ok", "incorrecte", api)
        api.assert_called_once_with("GET", "admin/reviews")
        confirm(session, "ok", nonce, api)
        api.assert_called_with("POST", "admin/reviews/9/publish", None)

    def test_expiry_and_coordinates(self):
        with self.assertRaises(ValueError):
            propose("alta", {"nom": "A", "lat": 91, "lon": 2}, SHOPS, None)
        entry = propose("alta", {"nom": "A"}, SHOPS, None)
        api = Mock()
        confirm(Session(proposal=entry), "ok", entry.nonce, api)
        api.assert_not_called()
