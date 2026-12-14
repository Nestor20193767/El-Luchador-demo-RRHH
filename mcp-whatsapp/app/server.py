from __future__ import annotations

from typing import Any

from mcp.server.fastmcp import FastMCP

from .config import get_settings
from .whatsapp_client import WhatsAppCloudClient, get_recent_logs

mcp = FastMCP(
    name="el-luchador-whatsapp",
    instructions=(
        "Servidor MCP de WhatsApp para El Luchador RRHH. "
        "Permite enviar mensajes de texto, plantillas aprobadas de Meta WhatsApp Cloud API "
        "y alertas operativas de RRHH (libretas sanitarias, ART, turnos, solicitudes). "
        "Si no hay credenciales configuradas, opera automáticamente en modo simulación (dry_run)."
    ),
)


def _client() -> WhatsAppCloudClient:
    return WhatsAppCloudClient(get_settings())


@mcp.tool()
async def whatsapp_status() -> dict[str, Any]:
    """Devuelve el estado de conexión del MCP de WhatsApp (live o dry_run) sin exponer credenciales."""
    return _client().status()


@mcp.tool()
async def send_whatsapp_text(
    to_phone: str,
    message: str,
    preview_url: bool = False,
) -> dict[str, Any]:
    """Envía un mensaje de texto libre por WhatsApp usando Meta Cloud API.

    Args:
        to_phone: Número de destino en formato internacional (ej. '+5491112345678' o '5491112345678').
        message: Contenido del mensaje a enviar.
        preview_url: Si es True y el mensaje incluye un enlace, habilita vista previa.
    """
    return await _client().send_text(
        to_phone=to_phone,
        message=message,
        preview_url=preview_url,
    )


@mcp.tool()
async def send_whatsapp_template(
    to_phone: str,
    template_name: str = "hello_world",
    language_code: str = "en_US",
    body_params: list[str] | None = None,
) -> dict[str, Any]:
    """Envía una plantilla aprobada de Meta WhatsApp Business (útil fuera de la ventana de 24h o para pruebas con 'hello_world').

    Args:
        to_phone: Número de destino en formato internacional.
        template_name: Nombre exacto de la plantilla aprobada en Meta Business Manager.
        language_code: Código de idioma de la plantilla (ej. 'es_AR', 'es', 'en_US').
        body_params: Lista opcional de parámetros posicionales para el cuerpo de la plantilla.
    """
    return await _client().send_template(
        to_phone=to_phone,
        template_name=template_name,
        language_code=language_code,
        body_params=body_params,
    )


@mcp.tool()
async def send_rrhh_alert_whatsapp(
    to_phone: str,
    employee_name: str,
    alert_type: str,
    detail: str,
    branch: str = "",
) -> dict[str, Any]:
    """Formatea y envía una alerta estructurada de RRHH de El Luchador por WhatsApp.

    Args:
        to_phone: Número del destinatario (empleado o supervisor).
        employee_name: Nombre del trabajador relacionado.
        alert_type: Tipo de alerta (ej. 'Libreta Sanitaria', 'Póliza ART', 'Solicitud Aprobada', 'Turno').
        detail: Detalle claro de la novedad o acción requerida.
        branch: Sucursal opcional (Entrada, Ruta 26, Colectora, Savio).
    """
    branch_line = f"Sucursal: {branch}\n" if branch.strip() else ""
    text = (
        f"*El Luchador · RRHH*\n"
        f"Alerta: *{alert_type}*\n"
        f"Trabajador: {employee_name}\n"
        f"{branch_line}"
        f"Detalle: {detail}"
    )
    return await _client().send_text(to_phone=to_phone, message=text)


@mcp.tool()
async def send_bulk_whatsapp_text(
    phones: list[str],
    message: str,
) -> dict[str, Any]:
    """Envía un mismo mensaje de texto a múltiples números de WhatsApp y devuelve el resumen."""
    client = _client()
    results: list[dict[str, Any]] = []
    sent_count = 0
    for phone in phones:
        try:
            res = await client.send_text(to_phone=phone, message=message)
            if res.get("sent"):
                sent_count += 1
            results.append(res)
        except Exception as exc:
            results.append({"sent": False, "to": phone, "error": str(exc)})
    return {
        "total": len(phones),
        "sent_count": sent_count,
        "failed_count": len(phones) - sent_count,
        "mode": client.status()["mode"],
        "results": results,
    }


@mcp.tool()
async def list_recent_whatsapp_logs(limit: int = 20) -> list[dict[str, Any]]:
    """Lista los últimos mensajes enviados o simulados por este servidor MCP."""
    return get_recent_logs(limit=limit)
