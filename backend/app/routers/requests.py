from datetime import date, datetime
from pathlib import Path
from typing import Any, Optional
import uuid
import yaml
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.config import BASE_DIR, DIAS_SEMANA, DOTACION_MINIMA_DEFECTO
from app.lct import ahora_ar_str, feriados_argentina, norm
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
    tipo: str = Field(..., description="Solicitud de Feriado | Cambio de Horario | Vacaciones LCT")
    fecha: str = Field(..., description="YYYY-MM-DD")
    horario_solicitado: Optional[str] = None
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
        "motivo": payload.motivo,
        "estado": "Pendiente",
        "notificado_a": emails,
        "creado_en": ahora_ar_str(),
        "resuelto_por": None,
        "observacion_resolucion": "",
    }
    rrhh.store.data.setdefault("employee_requests", []).insert(0, req_item)
    rrhh.store.add_audit(
        usuario=emp["nombre"],
        rol="Empleado (Formulario Público)",
        accion="NUEVA_SOLICITUD_PUBLICA",
        entidad=req_item["id"],
        detalle=f"{payload.tipo} para el {payload.fecha} ({emp['local']}). Destino correo: {', '.join(emails)}",
    )
    return {
        "status": "ok",
        "ticket": req_item["id"],
        "empleado": emp["nombre"],
        "notificado_a": emails,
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

    rrhh.store.add_audit(
        usuario=payload.usuario,
        rol=payload.rol,
        accion=f"SOLICITUD_{payload.estado.upper()}",
        entidad=req_id,
        detalle=f"Solicitud de {target['nombre']} ({target['tipo']} - {target['fecha']}) marcada como {payload.estado}.",
    )
    return target
