import os
import smtplib
from email.message import EmailMessage

from platform_storage.letters import Letter


def send(letter: Letter) -> None:
    """Формирует письмо со ссылкой на кабинет и отправляет его через SMTP."""
    msg = EmailMessage()
    msg["From"] = "talks@conference.test"
    msg["To"] = letter.recipient + "@conference.test"
    msg["Subject"] = letter.subject
    msg["Message-ID"] = f"<{letter.id}@conference.test>"
    msg.set_content(f"{letter.subject}. Подробности в кабинете {os.environ['WEB_URL']}")
    with smtplib.SMTP(
        os.environ["SMTP_HOST"], int(os.getenv("SMTP_PORT", "1025")), timeout=2
    ) as smtp:
        smtp.send_message(msg)
