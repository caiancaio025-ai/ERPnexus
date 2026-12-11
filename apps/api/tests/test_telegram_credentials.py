import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import Mock

from app.notifications.telegram_credentials import encrypt_token, read_token


class CredentialTest(unittest.TestCase):
    def test_database_secret_and_server_fallback(self):
        with tempfile.TemporaryDirectory() as root:
            settings = SimpleNamespace(storage_root=root, telegram_bot_token=Mock())
            settings.telegram_bot_token.get_secret_value.return_value = "from-server"
            config = SimpleNamespace(encrypted_token=None)
            self.assertEqual(read_token(config, settings), "from-server")
            config.encrypted_token = encrypt_token("from-form", root)
            self.assertNotIn("from-form", config.encrypted_token)
            self.assertEqual(read_token(config, settings), "from-form")
            config.encrypted_token = "invalid-ciphertext"
            with self.assertRaisesRegex(ValueError, "Cadastre o token novamente"):
                read_token(config, settings)
