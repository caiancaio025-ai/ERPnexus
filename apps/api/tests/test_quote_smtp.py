import smtplib
import socketserver
import ssl
import tempfile
import threading
import unittest
from datetime import UTC, datetime, timedelta
from email import policy
from email.parser import BytesParser
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from reportlab.pdfgen.canvas import Canvas

from app.core.quote_smtp import DEFAULT_BODY, FOLLOW_UP_BODY, compose, email_template, mailbox, message_body, transmit
from app.core.quote_delivery_history import delivery_record, follow_up_due, mail_panel, save_record


class Receiver(socketserver.StreamRequestHandler):
    def handle(self):
        self.wfile.write(b"220 localhost SMTP\r\n")
        while line := self.rfile.readline():
            cmd = line.split(b" ", 1)[0].strip().upper()
            if cmd == b"EHLO":
                self.wfile.write(b"250-localhost\r\n250 SIZE 5000000\r\n")
            elif cmd == b"RCPT" and b"refused@" in line:
                self.wfile.write(b"550 Unknown recipient\r\n")
            elif cmd == b"DATA":
                self.wfile.write(b"354 Send message\r\n")
                data = bytearray()
                while (line := self.rfile.readline()) not in (b".\r\n", b""):
                    data.extend(line[1:] if line.startswith(b"..") else line)
                self.server.received.append(bytes(data))
                self.wfile.write(b"250 Accepted\r\n")
            elif cmd == b"QUIT":
                self.wfile.write(b"221 Bye\r\n")
                return
            else:
                self.wfile.write(b"250 OK\r\n")


class TestQuoteSMTP(unittest.TestCase):
    def setUp(self):
        self.settings = SimpleNamespace(smtp_host="localhost", smtp_port=465, smtp_security="ssl",
            smtp_username="", smtp_password="", smtp_from="erp@example.test",
            smtp_timezone="America/Sao_Paulo", smtp_logo_directory="")
        self.user = SimpleNamespace(name="Ana Silva", email="ana@example.test")
        self.to = ["compra@example.test", "refused@example.test"]
        buf = BytesIO()
        pdf = Canvas(buf)
        pdf.drawString(10, 60, "OS-135")
        pdf.save()
        self.pdf = buf.getvalue()
        self.message = compose(self.settings, self.user, "OS-135 R01", "empresa", self.to, self.pdf)

    def test_greetings_and_mailboxes(self):
        for hour, greeting in [(4,"boa noite"), (5,"bom dia"), (11,"bom dia"),
                               (12,"boa tarde"), (17,"boa tarde"), (18,"boa noite")]:
            self.assertTrue(message_body("123", "Ana", hour).startswith("Prezado, " + greeting + "."))
        for invalid in ["a@example.test\r\nBcc: b@example.test", "x", "a@b.test,b@c.test", ""]:
            self.assertIsNone(mailbox(invalid))

    def test_company_template_and_signature(self):
        template = "{saudacao}, compras & serviços!\nProposta {orcamento}."
        self.assertIn("boa tarde, compras & serviços!", message_body("A12", "Ana", 15, template))
        msg = compose(self.settings, self.user, "A12", "empresa", self.to, self.pdf, template)
        self.assertIn("Proposta A12.", msg.get_body(preferencelist=("plain",)).get_content())
        self.assertIn("Ana Silva", msg.get_body(preferencelist=("plain",)).get_content())
        self.assertIn("compras &amp; serviços", msg.get_body(preferencelist=("html",)).get_content())

    def test_follow_up_deadline_and_independent_history(self):
        now = datetime(2026, 12, 10, 12, tzinfo=UTC)
        address = self.to[0]
        options = [{"email": address}, {"email": self.to[1]}]
        original = {"status": "accepted", "time": (now - timedelta(days=3)).isoformat()}
        history = {address: original.copy(), self.to[1]: {"status": "refused"}}
        self.assertEqual(follow_up_due(original), now)
        self.assertIsNone(follow_up_due(history[self.to[1]]))
        with patch("app.core.quote_delivery_history.datetime", wraps=datetime) as clock:
            clock.now.return_value = now - timedelta(microseconds=1)
            self.assertEqual(mail_panel(options, history, True)["contacts"], [])
            clock.now.return_value = now
            self.assertEqual(mail_panel(options, history, True)["contacts"], [options[0]])
            reminder = {"status": "accepted", "time": now.isoformat()}
            save_record(history, address, reminder, True)
            self.assertEqual(delivery_record(history[address], True), reminder)
            self.assertEqual(mail_panel(options, history)["history"][0]["time"], original["time"])
            self.assertEqual(mail_panel(options, history, True)["history"][0]["time"], reminder["time"])
        msg = compose(self.settings, self.user, "OS-135 R01", "empresa", [address], self.pdf, FOLLOW_UP_BODY)
        plain = msg.get_body(preferencelist=("plain",)).get_content()
        self.assertIn("podemos prosseguir", plain)
        self.assertIn("OS-135 R01", plain)
        self.assertIn(self.user.name, plain)
        self.assertEqual(next(msg.iter_attachments()).get_payload(decode=True), self.pdf)

    def test_issuer_templates_are_independent(self):
        legacy = SimpleNamespace(body_template="Texto existente", follow_up_template=None)
        self.assertEqual(email_template(None, False), DEFAULT_BODY)
        self.assertEqual(email_template(legacy, False), "Texto existente")
        self.assertEqual(email_template(legacy, True), FOLLOW_UP_BODY)
        for issuer in ("Eletrônica", "Automação", "Soluções"):
            profile = SimpleNamespace(body_template=f"Orçamento {issuer}", follow_up_template=f"Retorno {issuer}")
            for follow_up, expected in [(False, profile.body_template), (True, profile.follow_up_template)]:
                template = email_template(profile, follow_up)
                msg = compose(self.settings, self.user, "123", "empresa", self.to, self.pdf, template)
                self.assertIn(expected, msg.get_body(preferencelist=("plain",)).get_content())
        self.assertEqual(email_template(legacy, True), FOLLOW_UP_BODY)

    def test_local_tls_delivery(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "localhost")])
            now = datetime.now(UTC)
            cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
                    .public_key(key.public_key()).serial_number(x509.random_serial_number())
                    .not_valid_before(now - timedelta(minutes=1)).not_valid_after(now + timedelta(days=1))
                    .add_extension(x509.SubjectAlternativeName([x509.DNSName("localhost")]), False)
                    .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), False)
                    .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(key.public_key()), False)
                    .add_extension(x509.KeyUsage(True, False, True, False, False, True, True, False, False), True)
                    .add_extension(x509.BasicConstraints(ca=True, path_length=None), True).sign(key, hashes.SHA256()))
            (folder/"cert.pem").write_bytes(cert.public_bytes(serialization.Encoding.PEM))
            (folder/"key.pem").write_bytes(key.private_bytes(serialization.Encoding.PEM,
                serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(folder/"cert.pem", folder/"key.pem")
            with socketserver.TCPServer(("127.0.0.1", 0), Receiver) as server:
                server.received = []
                server.socket = ctx.wrap_socket(server.socket, server_side=True)
                self.settings.smtp_port = server.server_address[1]
                thread = threading.Thread(target=server.handle_request, daemon=True)
                thread.start()
                client_tls = ssl.create_default_context(cafile=str(folder/"cert.pem"))
                with patch("app.core.quote_smtp.ssl.create_default_context", return_value=client_tls):
                    result = transmit(self.settings, self.message, self.to)
                thread.join(3)
            self.assertEqual(result, {self.to[0]: "accepted", self.to[1]: "refused"})
            self.assertIn("recusou este destinatário", result.notice)
            msg = BytesParser(policy=policy.default).parsebytes(server.received[0])
            self.assertEqual(msg["Subject"], "Orçamento nº OS-135 R01")
            self.assertEqual(str(msg["Reply-To"]), self.user.email)
            self.assertIn("Atenciosamente.", msg.get_body(preferencelist=("plain",)).get_content())
            self.assertIn("Ana Silva", msg.get_body(preferencelist=("plain",)).get_content())
            self.assertEqual(next(msg.iter_attachments()).get_payload(decode=True), self.pdf)
            image = next(p for p in msg.walk() if p.get_content_type() == "image/png")
            self.assertIn(str(image["Content-ID"])[1:-1], msg.get_body(preferencelist=("html",)).get_content())

    def test_failure_states(self):
        with patch("app.core.quote_smtp.smtplib.SMTP") as client:
            self.settings.smtp_security = "starttls"
            self.settings.smtp_username, self.settings.smtp_password = "test", "example"
            smtp = client.return_value
            smtp.login.side_effect = smtplib.SMTPAuthenticationError(535, b"Denied")
            self.assertEqual(set(transmit(self.settings, self.message, self.to).values()), {"refused"})
            smtp.send_message.assert_not_called()
            smtp.login.side_effect = None
            smtp.send_message.side_effect = smtplib.SMTPServerDisconnected("Lost DATA response")
            self.assertEqual(set(transmit(self.settings, self.message, self.to).values()), {"unknown"})
            smtp.send_message.side_effect = None
            smtp.send_message.return_value = {}
            smtp.quit.side_effect = TimeoutError()
            self.assertEqual(set(transmit(self.settings, self.message, self.to).values()), {"accepted"})
            self.assertTrue(smtp.starttls.called)
