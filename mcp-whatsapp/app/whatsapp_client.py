from __future__ import annotations

import re
import uuid
from collections import deque
from datetime import datetime, timezone
from typing import Any

import httpx

from .config import WhatsAppSettings, get_settings

# Historial ligero en memoria para auditoría desde MCP
_RECENT_LOGS: deque[dict[str, Any]] = deque(maxlen=100)


def normalize_phone(raw_phone: str, default_country_code: str = "54") -> str:
    """Normaliza un número de teléfono a formato numérico E.164 sin '+' (requerido por Meta Cloud API)."""
    digits = re.sub(r"\D", "", raw_phone or "")
    if not digits:
        raise ValueError("El número de teléfono está vacío o no contiene dígitos válidos.")
    if digits.startswith("00"):
        digits = digits[2:]
    # Si el número parece local (<=10 dígitos) y no comienza con el código de país, lo anteponemos
    if len(digits) <= 10 and default_country_code and not digits.startswith(default_country_code):
        digits = f"{default_country_code}{digits}"
    if len(digits) < 10 or len(digits) > 15:
        raise ValueError(
            f"Número '{raw_phone}' normalizado a '{digits}' fuera de rango E.164 (10-15 dígitos)."
        )
    return digits


def _record_log(entry: dict[str, Any]) -> dict[str, Any]:
    _RECENT_LOGS.appendleft(entry)
    return entry


def get_recent_logs(limit: int = 20) -> list[dict[str, Any]]:
    safe_limit = max(1, min(limit, 100))
    return list(_RECENT_LOGS)[:safe_limit]


class WhatsAppCloudClient:
    """Cliente asíncrono para Meta WhatsApp Business Cloud API con soporte de modo simulación."""

    def __init__(self, settings: WhatsAppSettings | None = None) -> None:
        self.settings = settings or get_settings()

    def status(self) -> dict[str, Any]:
        return {
            "provider": "meta_whatsapp_cloud_api",
            "api_version": self.settings.api_version,
            "configured": self.settings.is_configured,
            "mode": "dry_run" if self.settings.dry_run else "live",
            "phone_number_id": (
                f"***{self.settings.phone_number_id[-4:]}"
                if len(self.settings.phone_number_id) >= 4
                else ("configurado" if self.settings.phone_number_id else None)
            ),
            "default_country_code": self.settings.default_country_code,
            "recent_messages_count": len(_RECENT_LOGS),
        }

    async def _post_message(self, payload: dict[str, Any]) -> dict[str, Any]:
        now = datetime.now(timezone.utc).isoformat()
        to_phone = payload.get("to", "")
        msg_type = payload.get("type", "unknown")

        if self.settings.dry_run:
            fake_id = f"wamid.dryrun.{uuid.uuid4().hex[:16]}"
            result = {
                "sent": True,
                "mode": "dry_run",
                "message_id": fake_id,
                "to": to_phone,
                "type": msg_type,
                "timestamp": now,
                "payload": payload,
                "note": (
                    "Modo simulación activo (faltan WHATSAPP_ACCESS_TOKEN o WHATSAPP_PHONE_NUMBER_ID, "
                    "o WHATSAPP_DRY_RUN=true). No se envió a Meta."
                ),
            }
            return _record_log(result)

        headers = {
            "Authorization": f"Bearer {self.settings.access_token}",
            "Content-Type": "application/json",
        }
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                response = await client.post(
                    self.settings.messages_url,
                    headers=headers,
                    json=payload,
                )
            data = response.json() if response.content else {}
            if response.is_success:
                messages = data.get("messages") or []
                message_id = messages[0].get("id") if messages else None
                result = {
                    "sent": True,
                    "mode": "live",
                    "status_code": response.status_code,
                    "message_id": message_id,
                    "to": to_phone,
                    "type": msg_type,
                    "timestamp": now,
                    "meta_response": data,
                }
            else:
                error_info = data.get("error", {})
                result = {
                    "sent": False,
                    "mode": "live",
                    "status_code": response.status_code,
                    "to": to_phone,
                    "type": msg_type,
                    "timestamp": now,
                    "error": error_info.get("message") or str(data),
                    "error_code": error_info.get("code"),
                    "meta_response": data,
                }
            return _record_log(result)
        except Exception as exc:
            result = {
                "sent": False,
                "mode": "live",
                "to": to_phone,
                "type": msg_type,
                "timestamp": now,
                "error": str(exc),
            }
            return _record_log(result)

    async def send_text(
        self,
        to_phone: str,
        message: str,
        preview_url: bool = False,
    ) -> dict[str, Any]:
        if not message or not message.strip():
            raise ValueError("El mensaje de texto no puede estar vacío.")
        normalized = normalize_phone(to_phone, self.settings.default_country_code)
        payload = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "to": normalized,
            "type": "text",
            "text": {
                "preview_url": preview_url,
                "body": message.strip(),
            },
        }
        return await self._post_message(payload)

    async def send_template(
        self,
        to_phone: str,
        template_name: str,
        language_code: str = "es_AR",
        body_params: list[str] | None = None,
    ) -> dict[str, Any]:
        if not template_name or not template_name.strip():
            raise ValueError("El nombre de la plantilla no puede estar vacío.")
        normalized = normalize_phone(to_phone, self.settings.default_country_code)
        template_obj: dict[str, Any] = {
            "name": template_name.strip(),
            "language": {"code": language_code.strip() or "es_AR"},
        }
        if body_params:
            template_obj["components"] = [
                {
                    "type": "body",
                    "parameters": [{"type": "text", "text": str(p)} for p in body_params],
                }
            ]
        payload = {
            "messaging_product": "whatsapp",
            "to": normalized,
            "type": "template",
            "template": template_obj,
        }
        return await self._post_message(payload)
