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
    from datetime import timedelta, timezone
    from app.routers.rrhh import (
        dispatch_mp_reminder_now,
        dispatch_weekly_schedules,
        get_mp_reminder_settings,
        get_schedule_dispatch_settings,
    )
    from app.schedule_exporter import next_monday

    # Verificar si corresponde disparar el envío automático de horarios semanales (hora Argentina UTC-3)
    tz_ar = timezone(timedelta(hours=-3))
    now_ar = datetime.now(tz_ar)
    day_names = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
    today_name = day_names[now_ar.weekday()]
    sched_cfg = get_schedule_dispatch_settings()
    target_hour = int(str(sched_cfg.get("hour_ar", "16:00")).split(":")[0])
    target_week = next_monday(now_ar.date()).isoformat()

    weekly_dispatch = {"triggered": False}
    if (
        sched_cfg.get("enabled")
        and sched_cfg.get("day_of_week") == today_name
        and now_ar.hour == target_hour
        and sched_cfg.get("last_sent_week") != target_week
    ):
        weekly_dispatch = {"triggered": True, "result": dispatch_weekly_schedules({"usuario": "Job Automático"})}

    # Verificar si corresponde disparar el recordatorio de carga/ahorro Mercado Pago
    mp_cfg = get_mp_reminder_settings()
    mp_days = mp_cfg.get("days_of_week") or [mp_cfg.get("day_of_week") or "friday"]
    mp_hour = int(str(mp_cfg.get("hour_ar", "18:00")).split(":")[0])
    today_iso = now_ar.date().isoformat()
    mp_dispatch = {"triggered": False}
    if (
        mp_cfg.get("enabled")
        and today_name in mp_days
        and now_ar.hour == mp_hour
        and mp_cfg.get("last_dispatched_date") != today_iso
    ):
        mp_dispatch = {
            "triggered": True,
            "result": dispatch_mp_reminder_now({"usuario": "Job Automático (Alerta MP)", "rol": "Motor de Notificaciones"}),
        }

    report["weekly_schedule_dispatch"] = weekly_dispatch
    report["mp_reminder_dispatch"] = mp_dispatch
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return report


if __name__ == "__main__":
    run_job()
