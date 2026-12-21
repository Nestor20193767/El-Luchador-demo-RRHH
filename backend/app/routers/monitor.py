from datetime import date
from typing import Any, Optional
from fastapi import APIRouter

from app.database import AusentismoEventoSQL, LibretaSanitariaSQL, SessionLocal, init_sql_database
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
):
    _ensure_tables()
    db = SessionLocal()
    try:
        q = db.query(AusentismoEventoSQL)
        has_real = q.filter(AusentismoEventoSQL.es_simulacion == 0).count() > 0
        if not include_simulated and has_real:
            q = q.filter(AusentismoEventoSQL.es_simulacion == 0)
        if razon_social and razon_social!="Todas":q=q.filter(AusentismoEventoSQL.razon_social==razon_social)
        if local and local!="Todas":q=q.filter(AusentismoEventoSQL.local==local)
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


@router.get("/sanitary")
def get_sanitary_certificates(
    razon_social: Optional[str] = None,
    local: Optional[str] = None,
    anonymize: bool = False,
):
    """Control de Libretas Sanitarias (vencidas, próximas a vencer y vigentes), contrastado con documentos subidos."""
    _ensure_tables()
    from app.database import LegajoDocumentoSQL
    from app.lct import norm

    db = SessionLocal()
    try:
        active_ids = {
            e["id"]
            for e in rrhh.get_all_employees()
            if (e.get("estado_laboral") or "Activo") != "Desvinculado"
        }
        alerta_dias = int(rrhh.get_labor_params_settings().get("alerta_vencimiento_dias") or 30)
        docs_libreta_venc: dict[str, str] = {}
        for doc in db.query(LegajoDocumentoSQL).all():
            if doc.employee_id in active_ids and "libreta" in norm(doc.categoria or "") and doc.fecha_vencimiento:
                prev = docs_libreta_venc.get(doc.employee_id)
                if not prev or doc.fecha_vencimiento > prev:
                    docs_libreta_venc[doc.employee_id] = doc.fecha_vencimiento

        q = db.query(LibretaSanitariaSQL)
        has_real_lib = q.filter(LibretaSanitariaSQL.es_simulacion == 0).count() > 0
        if has_real_lib:
            q = q.filter(LibretaSanitariaSQL.es_simulacion == 0)
        if razon_social and razon_social != "Todas":
            q = q.filter(LibretaSanitariaSQL.razon_social == razon_social)
        if local and local != "Todas":
            q = q.filter(LibretaSanitariaSQL.local == local)
        rows = [r for r in q.all() if r.employee_id in active_ids]

        hoy = hoy_ar()
        vencidas = 0
        proximas = 0
        vigentes = 0
        items = []

        for r in rows:
            venc_iso = r.fecha_vencimiento
            doc_venc = docs_libreta_venc.get(r.employee_id)
            if doc_venc and (not venc_iso or doc_venc > venc_iso):
                venc_iso = doc_venc
            venc = date.fromisoformat(venc_iso)
            dias_restantes = (venc - hoy).days
            if dias_restantes < 0:
                estado = "Vencida"
                vencidas += 1
            elif dias_restantes <= alerta_dias:
                estado = f"Próxima (≤{alerta_dias}d)"
                proximas += 1
            else:
                estado = "Vigente"
                vigentes += 1

            items.append(
                {
                    "employee_id": r.employee_id,
                    "nombre": _mask_name(r.employee_id, r.nombre, anonymize),
                    "razon_social": r.razon_social,
                    "local": r.local,
                    "unidad_negocio": r.unidad_negocio,
                    "fecha_emision": r.fecha_emision,
                    "fecha_vencimiento": venc_iso,
                    "dias_restantes": dias_restantes,
                    "estado": estado,
                }
            )

        items.sort(key=lambda x: x["dias_restantes"])
        return {
            "es_simulacion": False,
            "resumen": {
                "vencidas": vencidas,
                "proximas_30d": proximas,
                "vigentes": vigentes,
                "total": len(items),
            },
            "items": items,
        }
    finally:
        db.close()
