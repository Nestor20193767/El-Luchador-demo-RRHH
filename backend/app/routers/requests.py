from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional
import uuid
import yaml
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.config import BASE_DIR, DIAS_SEMANA, DOTACION_MINIMA_DEFECTO
from app.lct import ahora_ar_str, feriados_argentina, norm
from app.notifier import send_email_acs
from app.routers import rrhh

router = APIRouter(prefix="/api/v1/requests", tags=["Solicitudes & Job"])

NOTIFICATIONS_YAML_PATH = BASE_DIR / "config" / "notifications.yaml"


def load_notifications_config() -> dict[str, Any]:
    if NOTIFICATIONS_YAML_PATH.exists():
        try:
            return yaml.safe_load(NOTIFICATIONS_YAML_PATH.read_text(encoding="utf-8")) or {}
        except Exception:
            pass
    return {
        "notifications": {
            "email": {"enabled": True, "recipients": ["nestor.allende@outlook.com"]},
            "whatsapp": {"enabled": False, "recipients": []},
        },
        "job": {"name": "job-rrhh-solicitudes", "sla_hours_warning": 24, "check_minimum_coverage": True},
    }


class PublicRequestCreate(BaseModel):
    identificador: str = Field(..., min_length=2, description="DNI o ID de empleado (ej. S1-E01)")
    tipo: str = Field(..., description="Solicitud de Feriado | Cambio de Horario | Vacaciones LCT | Anticipo de Sueldo")
    fecha: str = Field(..., description="YYYY-MM-DD")
    horario_solicitado: Optional[str] = None
    monto_solicitado: Optional[float] = Field(default=None, gt=0)
    motivo: str = ""


class RequestResolution(BaseModel):
    estado: str = Field(..., description="Aprobada | Rechazada")
    observacion: str = ""
    usuario: str = "Administrador"
    rol: str = "Gerente de Recursos Humanos"


def _build_executive_summary(req: dict[str, Any], all_emps: list[dict[str, Any]]) -> dict[str, Any]:
    emp = next((e for e in all_emps if e["id"] == req["employee_id"]), None)
    if not emp:
        return {
            "es_feriado": False,
            "feriado_nombre": None,
            "companeros_dia": [],
            "activos_unidad": 0,
            "minimo_unidad": 1,
            "riesgo_cobertura": False,
            "recomendacion": "Revisar legajo",
            "resumen_ejecutivo": "No se encontró el legajo del empleado.",
        }

    d = date.fromisoformat(req["fecha"])
    feriados = feriados_argentina(d.year)
    es_feriado = req["fecha"] in feriados
    feriado_nombre = feriados.get(req["fecha"])

    companeros = []
    activos_otros_unidad = 0
    for other in all_emps:
        if other["local"] != emp["local"] or other["id"] == emp["id"]:
            continue
        eff = rrhh._turno_efectivo(other, d)
        if eff["tipo"] in ("laboral", "reemplazo"):
            if other["unidad_negocio"] == emp["unidad_negocio"]:
                activos_otros_unidad += 1
            companeros.append(
                {
                    "employee_id": other["id"],
                    "nombre": other["nombre"],
                    "rol": other["rol"],
                    "unidad_negocio": other["unidad_negocio"],
                    "turno": eff["turno"],
                }
            )

    minimo_unidad = DOTACION_MINIMA_DEFECTO.get(emp["unidad_negocio"], 1)

    if req["tipo"] == "Anticipo de Sueldo":
        monto = req.get("monto_solicitado") or 0
        mensual = emp.get("mensual_ars") or 0
        pct = round((monto / mensual) * 100, 1) if mensual > 0 else None
        riesgo = bool(pct is not None and pct > 30.0)
        if riesgo:
            recomendacion = "Supera tope 30%"
            resumen = f"El anticipo de ARS {monto:,.0f} representa el {pct}% del sueldo mensual (supera el tope sugerido del 30%)."
        else:
            recomendacion = "Adecuado aprobar"
            resumen = (
                f"El anticipo de ARS {monto:,.0f} representa el {pct}% del sueldo mensual (dentro del tope del 30%)."
                if pct is not None
                else f"Anticipo solicitado por ARS {monto:,.0f} (sin sueldo mensual de referencia cargado)."
            )
        return {
            "dia_semana": DIAS_SEMANA[d.weekday()],
            "es_feriado": es_feriado,
            "feriado_nombre": feriado_nombre,
            "companeros_dia": [],
            "activos_unidad": activos_otros_unidad + 1,
            "minimo_unidad": minimo_unidad,
            "riesgo_cobertura": riesgo,
            "recomendacion": recomendacion,
            "resumen_ejecutivo": resumen,
        }

    # Si pide ausentarse (feriado o vacaciones), quedan activos_otros_unidad; si pide cambio de horario, sigue activo
    es_ausencia = req["tipo"] in ("Solicitud de Feriado", "Vacaciones LCT")
    activos_resultantes = activos_otros_unidad if es_ausencia else activos_otros_unidad + 1
    riesgo = activos_resultantes < minimo_unidad

    if riesgo:
        recomendacion = "Riesgo operativo"
        resumen = (
            f"Si se aprueba, {emp['unidad_negocio']} en {emp['local']} quedaría con "
            f"{activos_resultantes}/{minimo_unidad} activos (por debajo del mínimo). Se recomienda asignar reemplazo."
        )
    else:
        recomendacion = "Adecuado aprobar"
        resumen = (
            f"Con esta aprobación, {emp['unidad_negocio']} en {emp['local']} mantiene "
            f"{activos_resultantes}/{minimo_unidad} activos (cumple dotación mínima)."
        )

    return {
        "dia_semana": DIAS_SEMANA[d.weekday()],
        "es_feriado": es_feriado,
        "feriado_nombre": feriado_nombre,
        "companeros_dia": companeros,
        "activos_unidad": activos_resultantes,
        "minimo_unidad": minimo_unidad,
        "riesgo_cobertura": riesgo,
        "recomendacion": recomendacion,
        "resumen_ejecutivo": resumen,
    }


@router.get("/config")
def get_requests_config():
    return load_notifications_config()


@router.post("/public")
def create_public_request(payload: PublicRequestCreate):
    """Endpoint público para el formulario /solicitar compartido con empleados."""
    all_emps = rrhh.get_all_employees()
    q = norm(payload.identificador).replace(".", "").replace("-", "")
    emp = next(
        (
            e
            for e in all_emps
            if norm(e["id"]) == norm(payload.identificador)
            or (e["dni"] and norm(e["dni"]).replace(".", "") == q)
        ),
        None,
    )
    if not emp:
        raise HTTPException(
            status_code=404,
            detail="No encontramos un trabajador con ese DNI o código de empleado. Verifica el dato e intenta nuevamente.",
        )

    cfg = load_notifications_config()
    emails = (
        cfg.get("notifications", {})
        .get("email", {})
        .get("by_branch", {})
        .get(emp["local"])
        or cfg.get("notifications", {}).get("email", {}).get("recipients", ["nestor.allende@outlook.com"])
    )

    req_item = {
        "id": f"SOL-{str(uuid.uuid4())[:6].upper()}",
        "employee_id": emp["id"],
        "nombre": emp["nombre"],
        "local": emp["local"],
        "unidad_negocio": emp["unidad_negocio"],
        "rol": emp["rol"],
        "tipo": payload.tipo,
        "fecha": payload.fecha,
        "horario_solicitado": payload.horario_solicitado or "",
        "monto_solicitado": payload.monto_solicitado,
        "motivo": payload.motivo,
        "estado": "Pendiente",
        "notificado_a": emails,
        "creado_en": ahora_ar_str(),
        "resuelto_por": None,
        "observacion_resolucion": "",
    }
    rrhh.store.data.setdefault("employee_requests", []).insert(0, req_item)

    # Envío real de correo vía Azure Communication Services
    extra_txt = (
        f"Monto solicitado: ARS {payload.monto_solicitado:,.0f}\n"
        if payload.monto_solicitado
        else (f"Horario solicitado: {payload.horario_solicitado}\n" if payload.horario_solicitado else "")
    )
    email_res = send_email_acs(
        to_emails=emails,
        subject=f"[El Luchador RRHH] Nueva solicitud {req_item['id']} — {payload.tipo} ({emp['nombre']})",
        plain_text=(
            f"Se registró una nueva solicitud en la plataforma de RRHH:\n\n"
            f"Ticket: {req_item['id']}\n"
            f"Empleado: {emp['nombre']} ({emp['id']})\n"
            f"Sucursal / Unidad: {emp['local']} — {emp['unidad_negocio']}\n"
            f"Tipo: {payload.tipo}\n"
            f"Fecha solicitada: {payload.fecha}\n"
            f"{extra_txt}"
            f"Motivo: {payload.motivo or 'Sin motivo especificado'}\n\n"
            f"Revisar y aprobar/rechazar en: https://witty-island-0859de90f.4.azurestaticapps.net"
        ),
    )

    rrhh.store.add_audit(
        usuario=emp["nombre"],
        rol="Empleado (Formulario Público)",
        accion="NUEVA_SOLICITUD_PUBLICA",
        entidad=req_item["id"],
        detalle=f"{payload.tipo} para el {payload.fecha} ({emp['local']}). Correo: {', '.join(emails)} (enviado={email_res.get('sent')})",
    )
    return {
        "status": "ok",
        "ticket": req_item["id"],
        "empleado": emp["nombre"],
        "notificado_a": emails,
        "email_enviado": email_res.get("sent", False),
        "item": req_item,
    }


@router.get("")
def list_requests(local: Optional[str] = None, estado: Optional[str] = None):
    all_emps = rrhh.get_all_employees()
    items = rrhh.store.data.get("employee_requests", [])
    if local and local != "Todas":
        items = [i for i in items if i["local"] == local]
    if estado and estado != "Todos":
        items = [i for i in items if i["estado"] == estado]

    enriched = []
    for item in items:
        summary = _build_executive_summary(item, all_emps)
        enriched.append({**item, "analisis": summary})

    pendientes = sum(1 for i in enriched if i["estado"] == "Pendiente")
    return {"total": len(enriched), "pendientes": pendientes, "items": enriched}


@router.patch("/{req_id}")
def resolve_request(req_id: str, payload: RequestResolution):
    items = rrhh.store.data.get("employee_requests", [])
    target = next((i for i in items if i["id"] == req_id), None)
    if not target:
        raise HTTPException(status_code=404, detail="Solicitud no encontrada.")

    target["estado"] = payload.estado
    target["resuelto_por"] = payload.usuario
    target["resuelto_en"] = ahora_ar_str()
    target["observacion_resolucion"] = payload.observacion

    if payload.estado == "Aprobada":
        if target["tipo"] == "Cambio de Horario" and target.get("horario_solicitado"):
            rrhh.store.set_replacement(
                fecha=target["fecha"],
                employee_id=target["employee_id"],
                turno=target["horario_solicitado"],
                reemplazo_por=f"Aprobado vía {req_id}",
                usuario=payload.usuario,
                rol=payload.rol,
            )
        elif target["tipo"] == "Solicitud de Feriado":
            rrhh.store.set_replacement(
                fecha=target["fecha"],
                employee_id=target["employee_id"],
                turno="Descanso (Feriado aprobado)",
                reemplazo_por=f"Aprobado vía {req_id}",
                usuario=payload.usuario,
                rol=payload.rol,
            )
        elif target["tipo"] == "Anticipo de Sueldo" and target.get("monto_solicitado"):
            emp = next((e for e in rrhh.get_all_employees() if e["id"] == target["employee_id"]), None)
            if emp:
                adv = rrhh.store.create_advance(
                    employee=emp,
                    monto=float(target["monto_solicitado"]),
                    fecha_pago_prevista=target["fecha"],
                    motivo=target.get("motivo") or f"Aprobado vía {req_id}",
                    usuario=payload.usuario,
                    rol=payload.rol,
                )
                rrhh.store.update_advance_status(adv["id"], "Aprobado", payload.usuario, payload.rol)
        elif target["tipo"] == "Vacaciones LCT":
            emp = next((e for e in rrhh.get_all_employees() if e["id"] == target["employee_id"]), None)
            if emp:
                vac = rrhh.store.create_vacation(
                    employee=emp,
                    tipo="Vacaciones LCT",
                    inicio=target["fecha"],
                    fin=target["fecha"],
                    observacion=target.get("motivo") or f"Aprobado vía {req_id}",
                    usuario=payload.usuario,
                    rol=payload.rol,
                )
                rrhh.store.update_vacation_status(vac["id"], "Aprobada", "", payload.usuario, payload.rol)
    elif payload.estado == "Rechazada" and target["tipo"] == "Anticipo de Sueldo" and target.get("monto_solicitado"):
        emp = next((e for e in rrhh.get_all_employees() if e["id"] == target["employee_id"]), None)
        if emp:
            adv = rrhh.store.create_advance(
                employee=emp,
                monto=float(target["monto_solicitado"]),
                fecha_pago_prevista=target["fecha"],
                motivo=target.get("motivo") or f"Rechazado vía {req_id}",
                usuario=payload.usuario,
                rol=payload.rol,
            )
            rrhh.store.update_advance_status(adv["id"], "Rechazado", payload.usuario, payload.rol)

    rrhh.store.add_audit(
        usuario=payload.usuario,
        rol=payload.rol,
        accion=f"SOLICITUD_{payload.estado.upper()}",
        entidad=req_id,
        detalle=f"Solicitud de {target['nombre']} ({target['tipo']} - {target['fecha']}) marcada como {payload.estado}.",
    )
    return target
