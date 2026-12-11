"""A chave da instalação permanece no volume persistente, separada do banco."""
from cryptography.fernet import InvalidToken

from app.core.issuer_mail_key import issuer_cipher


def encrypt_token(token, storage_root):
    return issuer_cipher(storage_root, create=True).encrypt(token.encode()).decode()


def read_token(config, settings):
    if config.encrypted_token:
        try:
            return issuer_cipher(settings.storage_root).decrypt(config.encrypted_token.encode()).decode()
        except (InvalidToken, ValueError, OSError):
            raise ValueError("Não foi possível ler a credencial do bot. Cadastre o token novamente.") from None
    return settings.telegram_bot_token.get_secret_value() if settings.telegram_bot_token else None
