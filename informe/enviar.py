"""Envío del informe por mail (opcional).

Con Gmail: activá la verificación en dos pasos y creá una "contraseña de aplicación".
Esa contraseña (no la de tu cuenta) va en SMTP_PASS.
"""

import os
import smtplib
from email.message import EmailMessage


def configurado() -> bool:
    return all(os.environ.get(v) for v in ("SMTP_USER", "SMTP_PASS", "MAIL_TO"))


def enviar(asunto: str, html: str) -> None:
    usuario = os.environ["SMTP_USER"]
    msg = EmailMessage()
    msg["Subject"] = asunto
    msg["From"] = usuario
    msg["To"] = os.environ["MAIL_TO"]
    msg.set_content("Tu cliente de correo no muestra HTML. Abrí el adjunto del workflow.")
    msg.add_alternative(html, subtype="html")

    servidor = os.environ.get("SMTP_HOST", "smtp.gmail.com")
    puerto = int(os.environ.get("SMTP_PORT", "465"))
    with smtplib.SMTP_SSL(servidor, puerto, timeout=30) as smtp:
        smtp.login(usuario, os.environ["SMTP_PASS"])
        smtp.send_message(msg)
