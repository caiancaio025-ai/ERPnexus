"""Assinatura pessoal por usuário e empresa, no volume persistente da API."""
from base64 import b64decode
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Literal

from PIL import Image
from pydantic import BaseModel, Field, field_validator


class MailSignature(BaseModel):
    mode: Literal["default", "text", "image"] = "default"
    name: str = Field(default="", max_length=120)
    role: str = Field(default="", max_length=120)
    company: str = Field(default="", max_length=180)
    phone: str = Field(default="", max_length=60)
    image: str = Field(default="", max_length=1400000)

    @field_validator("image")
    @classmethod
    def validate_image(cls, value):
        if not value:
            return value
        prefix, _, content = value.partition(",")
        formats = {"data:image/png;base64": "PNG", "data:image/jpeg;base64": "JPEG"}
        if prefix not in formats:
            raise ValueError("Use PNG ou JPG.")
        try:
            raw = b64decode(content, validate=True)
            with Image.open(BytesIO(raw), formats=[formats[prefix]]) as image:
                if image.width > 2400 or image.height > 1600 or len(raw) > 1024 * 1024:
                    raise ValueError("Use uma imagem de até 2400 × 1600 pixels e 1 MB.")
                image.load()
        except (OSError, Image.DecompressionBombError, SyntaxError) as exc:
            raise ValueError("Não foi possível abrir a imagem.") from exc
        return value

    def lines(self, fallback):
        return [field.strip() for field in (self.name.strip() or fallback, self.role, self.company, self.phone)
                if field.strip()]


def signature_path(root, user_id, code):
    company = sha256(code.encode()).hexdigest()
    return Path(root) / ".mail-signatures" / str(user_id) / f"{company}.json"


def read_signature(root, user_id, code):
    try:
        return MailSignature.model_validate_json(signature_path(root, user_id, code).read_bytes())
    except FileNotFoundError:
        return MailSignature()


def save_signature(root, user_id, code, signature):
    path = signature_path(root, user_id, code)
    path.parent.mkdir(exist_ok=True, parents=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as temp:
        pending = Path(temp.name)
        try:
            temp.write(signature.model_dump_json().encode())
            temp.close()
            pending.replace(path)
        finally:
            pending.unlink(missing_ok=True)
