import base64
import os
from typing import Any

ACS_CONNECTION_STRING = os.getenv("ACS_CONNECTION_STRING", "").strip()
ACS_SENDER_EMAIL = os.getenv("ACS_SENDER_EMAIL", "").strip()


def notifications_blocked():
    return os.getenv("RRHH_BLOCK_NOTIFICATIONS","").strip().lower() in ("1","true","yes","on")


def send_email_acs(
    to_emails: list[str],
    subject: str,
    plain_text: str,
    html_body: str | None = None,
    attachments: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Envía correo real vía Azure Communication Services Email (soporta adjuntos en Base64)."""
    if notifications_blocked():
        return {"sent":False,"mode":"blocked","reason":"Envíos bloqueados en entorno de prueba."}
    clean_to = [e.strip() for e in to_emails if e and "@" in e]
    if not clean_to:
        return {"sent": False, "reason": "Sin destinatarios de correo válidos."}
    if not ACS_CONNECTION_STRING or not ACS_SENDER_EMAIL:
        return {"sent": False, "reason": "ACS no configurado en variables de entorno."}

    try:
        from azure.communication.email import EmailClient

        client = EmailClient.from_connection_string(ACS_CONNECTION_STRING)
        message: dict[str, Any] = {
            "senderAddress": ACS_SENDER_EMAIL,
            "recipients": {"to": [{"address": addr} for addr in clean_to]},
            "content": {
                "subject": subject,
                "plainText": plain_text,
                "html": html_body or f"<pre style='font-family:sans-serif'>{plain_text}</pre>",
            },
        }
        if attachments:
            acs_attachments = []
            for att in attachments:
                raw_bytes = att.get("content_bytes")
                if not raw_bytes:
                    continue
                acs_attachments.append(
                    {
                        "name": str(att.get("name") or "archivo.bin"),
                        "contentType": str(att.get("content_type") or "application/octet-stream"),
                        "contentInBase64": base64.b64encode(raw_bytes).decode("ascii"),
                    }
                )
            if acs_attachments:
                message["attachments"] = acs_attachments
        poller = client.begin_send(message)
        result = poller.result()
        return {
            "sent": True,
            "status": str(result.get("status", "Succeeded")) if isinstance(result, dict) else "Succeeded",
            "recipients": clean_to,
        }
    except Exception as exc:
        return {"sent": False, "reason": str(exc)}


def send_whatsapp_meta(
    to_phones: list[str],
    message: str,
) -> dict[str, Any]:
    """Envía mensajes vía Meta WhatsApp Cloud API (o simula si faltan credenciales)."""
    import re
    import urllib.request
    import json

    if notifications_blocked():
        return {"sent":False,"mode":"blocked","reason":"Envíos bloqueados en entorno de prueba."}
    token = os.getenv("WHATSAPP_ACCESS_TOKEN", "").strip()
    phone_id = os.getenv("WHATSAPP_PHONE_NUMBER_ID", "").strip()
    api_version = os.getenv("WHATSAPP_API_VERSION", "v21.0").strip() or "v21.0"
    default_cc = os.getenv("WHATSAPP_DEFAULT_COUNTRY_CODE", "54").strip()

    clean_phones: list[str] = []
    for raw in to_phones:
        digits = re.sub(r"\D", "", raw or "")
        if not digits:
            continue
        if len(digits) <= 10 and default_cc and not digits.startswith(default_cc):
            digits = f"{default_cc}{digits}"
        if 10 <= len(digits) <= 15:
            clean_phones.append(digits)

    if not clean_phones:
        return {"sent": False, "mode": "dry_run", "reason": "Sin números de WhatsApp válidos."}

    if not token or not phone_id:
        return {
            "sent": True,
            "mode": "dry_run",
            "recipients": clean_phones,
            "reason": "Meta WhatsApp Cloud API no configurado aún (modo simulación).",
        }

    url = f"https://graph.facebook.com/{api_version}/{phone_id}/messages"
    results: list[dict[str, Any]] = []
    sent_count = 0
    for phone in clean_phones:
        payload = json.dumps(
            {
                "messaging_product": "whatsapp",
                "recipient_type": "individual",
                "to": phone,
                "type": "text",
                "text": {"preview_url": False, "body": message.strip()},
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=payload,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                body = json.loads(resp.read().decode("utf-8"))
                sent_count += 1
                results.append({"to": phone, "sent": True, "response": body})
        except Exception as exc:
            results.append({"to": phone, "sent": False, "error": str(exc)})

    return {
        "sent": sent_count > 0,
        "mode": "live",
        "sent_count": sent_count,
        "total": len(clean_phones),
        "results": results,
    }
