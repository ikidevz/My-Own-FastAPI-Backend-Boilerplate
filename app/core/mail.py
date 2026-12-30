import logging
import shlex
import subprocess
import sys
from email.message import EmailMessage

from app.core.config import get_settings

log = logging.getLogger("mail")

def send(to: str, subject: str, body: str) -> None:
    """Pipe an RFC 5322 message into MAIL_COMMAND (e.g. `msmtp -t`)."""
    s = get_settings()
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = s.mail_from, to, subject
    msg.set_content(body)
    if s.mail_command:
        subprocess.run(shlex.split(s.mail_command), input=msg.as_bytes(), check=True, timeout=30)
    elif s.debug:
        print(msg, file=sys.stderr)
    else:
        raise RuntimeError("MAIL_COMMAND is not set")

def send_logged(to: str, subject: str, body: str) -> None:
    """For fire-and-forget callers. The outbox calls send(), so that failures retry."""
    try:
        send(to, subject, body)
    except (RuntimeError, OSError, subprocess.SubprocessError):
        log.exception("message not sent")
