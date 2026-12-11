import json
import unittest
from io import BytesIO
from unittest.mock import MagicMock, patch
from urllib.error import HTTPError

from app.notifications.telegram_bot import TelegramFailure, call_bot, group_message, topic_address


class TelegramBotTest(unittest.TestCase):
    def test_links_are_normalized_to_the_same_forum_destination(self):
        expected = (-1001234567890, 35)
        for suffix in ("35", "35/", "35/148"):
            self.assertEqual(topic_address("https://t.me/c/1234567890/" + suffix), expected)
        for link in ("https://t.me/bot", "https://other.test/c/123/35", "https://t.me/c/123/1",
                     "https://t.me/c/123/0", "https://t.me/c/123/35?x=1"):
            with self.subTest(link=link), self.assertRaises(ValueError):
                topic_address(link)

    def test_summary_shows_os_status_and_excludes_private_details(self):
        self.assertEqual(group_message("laboratorio","os_status_changed","OS 123 · Liberado","OS-123"),
                         "OS 123 · Liberado")
        self.assertEqual(group_message("orcamentos","quote_issued","Cliente confidencial","OS-123"),
                         "OS 123 · Orçamento emitido")
        self.assertNotIn("1.000",group_message("financeiro","billing","Conta de R$ 1.000"))
        self.assertNotIn("Ana",group_message("colaboradores","employee_created","Admitida Ana"))

    @patch("app.notifications.telegram_bot.build_opener")
    def test_send_targets_topic(self, opener):
        response = opener.return_value.open.return_value.__enter__.return_value
        response.read.return_value = b'{"ok": true, "result": {"message_id": 99}}'
        data = {"chat_id":-100123, "message_thread_id":35, "text":"OS 123 · Liberado"}
        self.assertEqual(call_bot("mock", "sendMessage", data), {"message_id":99})
        request = opener.return_value.open.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.telegram.org/botmock/sendMessage")
        self.assertEqual(json.loads(request.data),data)

    @patch("app.notifications.telegram_bot.build_opener")
    def test_rate_limit_preserves_retry_seconds_without_token(self, opener):
        opener.return_value.open.side_effect = HTTPError("https://invalid/botsecret",429,"limit",{},
            BytesIO(b'{"parameters":{"retry_after":57}}'))
        with self.assertRaises(TelegramFailure) as caught:
            call_bot("secret","sendMessage",{})
        self.assertEqual((caught.exception.status,caught.exception.delay),(429,57))
        self.assertNotIn("secret",str(caught.exception))
