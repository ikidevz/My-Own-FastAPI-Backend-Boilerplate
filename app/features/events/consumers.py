"""In-process integrations (email, SMS, third-party APIs). name -> (event type, function)."""
from app.core import mail


def welcome_email(payload: dict) -> None:
    mail.send(payload["email"], "Welcome", "Your account was added to a team.")

CONSUMERS = {"welcome_email": ("member.added", welcome_email)}
