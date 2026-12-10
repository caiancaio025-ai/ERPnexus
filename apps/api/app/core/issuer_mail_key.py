"""Chave da instalação para as credenciais de envio das empresas."""
import os
import tempfile
from pathlib import Path

from cryptography.fernet import Fernet


def issuer_cipher(storage_root, *, create=False):
    folder = Path(storage_root) / ".issuer-mail"
    key = folder / "credentials.key"
    if create and not key.exists():
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
        # Publica uma chave completa mesmo com cadastros simultâneos em workers distintos.
        with tempfile.NamedTemporaryFile(dir=folder, delete=False) as temp:
            name = temp.name
            try:
                temp.write(Fernet.generate_key())
                temp.flush()
                os.fsync(temp.fileno())
            except BaseException:
                temp.close()
                os.unlink(name)
                raise
        try:
            os.link(name, key)
        except FileExistsError:
            pass
        finally:
            os.unlink(name)
    return Fernet(key.read_bytes())
