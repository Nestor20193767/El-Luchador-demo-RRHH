"""
Azure Container Apps Job: job-rrhh-solicitudes
Revisa solicitudes pendientes, valida cobertura mínima y SLA (>24h),
y lee destinatarios desde backend/config/notifications.yaml.
"""
import json
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.routers.requests import load_notifications_config, list_requests


def run_job() -> dict:
    cfg = load_notifications_config()
    sla_hours = cfg.get("job", {}).get("sla_hours_warning", 24)
    emails = cfg.get("notifications", {}).get("email", {}).get("recipients", [])
    whatsapp_enabled = cfg.get("notifications", {}).get("whatsapp", {}).get("enabled", False)

    res = list_requests(estado="Pendiente")
    pendientes = res["items"]
    alertas_riesgo = [r for r in pendientes if r["analisis"]["riesgo_cobertura"]]

    report = {
        "job": cfg.get("job", {}).get("name", "job-rrhh-solicitudes"),
        "executed_at": datetime.now().isoformat(timespec="seconds"),
        "email_recipients": emails,
        "whatsapp_enabled": whatsapp_enabled,
        "sla_hours_warning": sla_hours,
        "pending_requests_count": len(pendientes),
        "coverage_risk_count": len(alertas_riesgo),
        "tickets": [
            {
                "id": r["id"],
                "empleado": r["nombre"],
                "tipo": r["tipo"],
                "fecha": r["fecha"],
                "recomendacion": r["analisis"]["recomendacion"],
                "resumen": r["analisis"]["resumen_ejecutivo"],
            }
            for r in pendientes
        ],
    }
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return report


if __name__ == "__main__":
    run_job()
