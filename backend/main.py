from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.database import db_backend_name, init_sql_database
from app.routers import rrhh, agents, requests as employee_requests, monitor, legajos, productivity, planner, legal

app = FastAPI(
    title="El Luchador — API de Recursos Humanos & Agentes IA",
    description=(
        "Backend FastAPI para la plataforma web de RRHH de El Luchador (Etapa 1). "
        "Opera localmente sobre sueldos.xlsx con abstracción lista para Microsoft Fabric "
        "y expone endpoints dedicados para la integración de futuros Agentes IA."
    ),
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:4173",
        "http://127.0.0.1:4173",
        "*",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(rrhh.router)
app.include_router(agents.router)
app.include_router(employee_requests.router)
app.include_router(monitor.router)
app.include_router(legajos.router)
app.include_router(productivity.router)
app.include_router(planner.router)
app.include_router(legal.router)


@app.on_event("startup")
def startup_db():
    init_sql_database(rrhh.repo.load_employees())
    from app.notifier import notifications_blocked
    if not notifications_blocked():
        _start_weekly_schedule_watcher()


def _start_weekly_schedule_watcher():
    """Hilo ligero en segundo plano que revisa cada 60s si es el día y hora exacta (AR) para enviar los Excel."""
    import threading
    import time
    from datetime import datetime, timedelta, timezone
    from app.schedule_exporter import next_monday

    def _loop():
        day_names = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
        tz_ar = timezone(timedelta(hours=-3))
        while True:
            try:
                now_ar = datetime.now(tz_ar)
                today_name = day_names[now_ar.weekday()]
                now_hhmm = now_ar.strftime("%H:%M")
                cfg = rrhh.get_schedule_dispatch_settings()
                target_hhmm = str(cfg.get("hour_ar", "16:00")).strip()[:5]
                target_week = next_monday(now_ar.date()).isoformat()
                if (
                    cfg.get("enabled")
                    and cfg.get("day_of_week") == today_name
                    and now_hhmm == target_hhmm
                    and cfg.get("last_sent_week") != target_week
                ):
                    rrhh.dispatch_weekly_schedules({"usuario": "Envío Automático Programado"})

                # Recordatorio automático de carga/ahorro en Mercado Pago (Correo + WhatsApp)
                mp_cfg = rrhh.get_mp_reminder_settings()
                mp_days = mp_cfg.get("days_of_week") or [mp_cfg.get("day_of_week") or "friday"]
                mp_hhmm = str(mp_cfg.get("hour_ar", "18:00")).strip()[:5]
                today_iso = now_ar.date().isoformat()
                if (
                    mp_cfg.get("enabled")
                    and today_name in mp_days
                    and now_hhmm == mp_hhmm
                    and mp_cfg.get("last_dispatched_date") != today_iso
                ):
                    rrhh.dispatch_mp_reminder_now(
                        {"usuario": "Sistema (Alerta Automática MP)", "rol": "Motor de Notificaciones"}
                    )
            except Exception:
                pass
            time.sleep(60)

    t = threading.Thread(target=_loop, daemon=True)
    t.start()


@app.get("/health", tags=["Sistema"])
def health_check():
    return {
        "status": "ok",
        "service": "el-luchador-rrhh-api",
        "data_source": rrhh.repo.source_name,
        "db_backend": db_backend_name(),
        "fabric_ready": True,
        "agents_ready": True,
    }
