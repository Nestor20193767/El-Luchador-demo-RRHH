import os
from typing import Any

ACS_CONNECTION_STRING = os.getenv("ACS_CONNECTION_STRING", "").strip()
ACS_SENDER_EMAIL = os.getenv("ACS_SENDER_EMAIL", "").strip()


def send_email_acs(
    to_emails: list[str],
    subject: str,
    plain_text: str,
    html_body: str | None = None,
) -> dict[str, Any]:
    """Envía correo real vía Azure Communication Services Email."""
    clean_to = [e.strip() for e in to_emails if e and "@" in e]
    if not clean_to:
        return {"sent": False, "reason": "Sin destinatarios de correo válidos."}
    if not ACS_CONNECTION_STRING or not ACS_SENDER_EMAIL:
        return {"sent": False, "reason": "ACS no configurado en variables de entorno."}

    try:
        from azure.communication.email import EmailClient

        client = EmailClient.from_connection_string(ACS_CONNECTION_STRING)
        message = {
            "senderAddress": ACS_SENDER_EMAIL,
            "recipients": {"to": [{"address": addr} for addr in clean_to]},
            "content": {
                "subject": subject,
                "plainText": plain_text,
                "html": html_body or f"<pre style='font-family:sans-serif'>{plain_text}</pre>",
            },
        }
        poller = client.begin_send(message)
        result = poller.result()
        return {
            "sent": True,
            "status": str(result.get("status", "Succeeded")) if isinstance(result, dict) else "Succeeded",
            "recipients": clean_to,
        }
    except Exception as exc:
        return {"sent": False, "reason": str(exc)}
