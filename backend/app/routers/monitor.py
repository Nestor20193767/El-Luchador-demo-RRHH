from typing import Any, Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from app.database import AusentismoEventoSQL, SessionLocal, init_sql_database
from app.lct import hoy_ar
from app.routers import rrhh

router = APIRouter(prefix="/api/v1/monitor", tags=["Monitor Gerencial V4"])

_tables_ready = False


def _ensure_tables() -> None:
    global _tables_ready
    if _tables_ready:
        return
    res = init_sql_database(rrhh.repo.load_employees())
    if res.get("ok"):
        _tables_ready = True


def _mask_name(emp_id: str, nombre: str, anonymize: bool) -> str:
    if not anonymize:
        return nombre
    return f"Trabajador {emp_id}"


@router.get("/absenteeism")
def get_absenteeism_monitor(
    razon_social: Optional[str] = None,
    local: Optional[str] = None,
    anonymize: bool = False,
    mes: Optional[str] = None,
    include_simulated: bool = False,
    unidad: Optional[str] = None,
):
    _ensure_tables()
    db = SessionLocal()
    try:
        q = db.query(AusentismoEventoSQL)
        if not include_simulated:
            q = q.filter(AusentismoEventoSQL.es_simulacion == 0)
        if razon_social and razon_social!="Todas":q=q.filter(AusentismoEventoSQL.razon_social==razon_social)
        if local and local!="Todas":q=q.filter(AusentismoEventoSQL.local==local)
        if unidad and unidad!="Todas":q=q.filter(AusentismoEventoSQL.unidad_negocio==unidad)
        if mes:q=q.filter(AusentismoEventoSQL.mes==mes)
        rows=q.all()
        kinds=["Inasistencia","Enfermedad","ART","Licencia"]
        totals={k:0 for k in kinds}
        by_month={};by_emp={};by_site={};hours=0.0
        for r in rows:
            kind=r.tipo if r.tipo in kinds else "Licencia"
            totals[kind]+=r.dias
            hours+=r.horas_estimadas or 0
            m=by_month.setdefault(r.mes,{"mes":r.mes,**{k:0 for k in kinds}});m[kind]+=r.dias
            site=by_site.setdefault(r.local,{"local":r.local,"razon_social":r.razon_social,**{k:0 for k in kinds}});site[kind]+=r.dias
            e=by_emp.setdefault(r.employee_id,{"employee_id":r.employee_id,"nombre":_mask_name(r.employee_id,r.nombre,anonymize),"razon_social":r.razon_social,"local":r.local,"unidad_negocio":r.unidad_negocio,"dias":0,"horas_estimadas":0,**{k:0 for k in kinds}})
            e[kind]+=r.dias
            # Keep the inasistencia ranking independent of medical/ART leave.
            if kind=="Inasistencia":e["dias"]+=r.dias;e["horas_estimadas"]+=r.horas_estimadas or 0
        rank=sorted([e for e in by_emp.values() if e["dias"]>0],key=lambda x:x["dias"],reverse=True)
        return {"es_simulacion":any(r.es_simulacion for r in rows),"aviso":"Datos reales registrados; no incluye simulaciones." if not include_simulated else "Incluye datos de demostración.","resumen":{"dias_inasistencia":totals["Inasistencia"],"dias_enfermedad":totals["Enfermedad"],"dias_art":totals["ART"],"dias_licencia":totals["Licencia"],"horas_estimadas":round(hours,1),"etc_equivalente":round(hours/2000,2)},"top10":rank[:10],"top100":rank[:100],"por_sucursal":list(by_site.values()),"tendencia_mensual":sorted(by_month.values(),key=lambda x:x["mes"])}
    finally:db.close()


class DocumentControlPayload(BaseModel):
    categoria: str = Field(min_length=1, max_length=80)
    requerida: bool = True
    fecha_emision: Optional[str] = None
    fecha_vencimiento: Optional[str] = None
    clases: str = Field(default="", max_length=100)
    usuario: str = "Administrador"
    rol: str = "Gerente de Recursos Humanos"


@router.get("/documentation")
def get_documentation(razon_social: Optional[str] = None, local: Optional[str] = None,
                      unidad: Optional[str] = None, anonymize: bool = False):
    from app.document_registry import document_snapshot

    _ensure_tables()
    employees = [e for e in rrhh.filter_employees(rrhh.get_all_employees(), razon_social, local, unidad)
                 if (e.get("estado_laboral") or "Activo") != "Desvinculado"]
    warning = int(rrhh.get_labor_params_settings().get("alerta_vencimiento_dias") or 30)
    items = document_snapshot(employees, hoy_ar(), warning, anonymize)
    return {"items": items, "alerta_dias": warning, "hoy": hoy_ar().isoformat(),
            "empleados": [{"id": e["id"], "nombre": _mask_name(e["id"], e.get("nombre_oficial") or e["nombre"], anonymize),
                          "local": e["local"], "razon_social": e["razon_social"], "rol": e.get("rol", "")}
                         for e in employees]}


@router.put("/documentation/{emp_id}")
def put_documentation(emp_id: str, payload: DocumentControlPayload):
    from app.document_controls import category, validate_dates
    from app.document_registry import write_control

    parsed = category(payload.categoria)
    if not parsed:
        raise HTTPException(422, "Tipo de documento no válido.")
    try:
        validate_dates(payload.fecha_emision, payload.fecha_vencimiento, hoy_ar())
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    emp = next((e for e in rrhh.get_all_employees() if e["id"] == emp_id and
                (e.get("estado_laboral") or "Activo") != "Desvinculado"), None)
    if not emp:
        raise HTTPException(404, "Trabajador activo no encontrado.")
    _ensure_tables()
    db = SessionLocal()
    try:
        write_control(db, emp, *parsed, payload.requerida, payload.fecha_emision or None,
                      payload.fecha_vencimiento or None, payload.clases.strip())
        db.commit()
    finally:
        db.close()
    rrhh.store.add_audit(usuario=payload.usuario, rol=payload.rol, accion="ACTUALIZAR_CONTROL_DOCUMENTAL",
                         entidad=emp_id, detalle=f"{parsed[1]} · requerido: {payload.requerida}")
    return {"ok": True}


@router.get("/sanitary")
def get_sanitary_certificates(razon_social: Optional[str] = None, local: Optional[str] = None,
                              anonymize: bool = False, unidad: Optional[str] = None):
    """Compatibility endpoint, using the same real-data control as the new monitor."""
    result = get_documentation(razon_social, local, unidad, anonymize)
    items = [dict(r) for r in result["items"] if r["categoria_key"] == "sanitaria"]
    for item in items:
        if item["estado"] == "Próxima":
            item["estado"] = f"Próxima (≤{result['alerta_dias']}d)"
    return {"es_simulacion": False, "alerta_dias": result["alerta_dias"], "resumen": {
        "vencidas": sum(r["estado"] == "Vencida" for r in items),
        "proximas_30d": sum(r["estado"].startswith("Próxima") for r in items),
        "vigentes": sum(r["estado"] == "Vigente" for r in items),
        "total": len(items)
    }, "items": items}
