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
):
    """Monitor Gerencial de Ausentismo (Top 10 por razón social, tendencia mensual y ETC)."""
    _ensure_tables()
    db = SessionLocal()
    try:
        q = db.query(AusentismoEventoSQL)
        if razon_social and razon_social != "Todas":
            q = q.filter(AusentismoEventoSQL.razon_social == razon_social)
        if local and local != "Todas":
            q = q.filter(AusentismoEventoSQL.local == local)
        rows = q.all()

        # Top 10 estrictamente por Inasistencia (sin mezclar Enfermedad ni ART)
        by_emp: dict[str, dict[str, Any]] = {}
        by_month: dict[str, dict[str, Any]] = {}
        tot_inas = 0
        tot_enf = 0
        tot_art = 0
        tot_horas = 0.0

        for r in rows:
            m_entry = by_month.setdefault(
                r.mes,
                {"mes": r.mes, "Inasistencia": 0, "Enfermedad": 0, "ART": 0},
            )
            if r.tipo in m_entry:
                m_entry[r.tipo] += r.dias

            if r.tipo == "Inasistencia":
                tot_inas += r.dias
                tot_horas += r.horas_estimadas or 0.0
                e_entry = by_emp.setdefault(
                    r.employee_id,
                    {
                        "employee_id": r.employee_id,
                        "nombre": _mask_name(r.employee_id, r.nombre, anonymize),
                        "razon_social": r.razon_social,
                        "local": r.local,
                        "unidad_negocio": r.unidad_negocio,
                        "dias": 0,
                        "horas_estimadas": 0.0,
                    },
                )
                e_entry["dias"] += r.dias
                e_entry["horas_estimadas"] = round(e_entry["horas_estimadas"] + (r.horas_estimadas or 0.0), 1)
            elif r.tipo == "Enfermedad":
                tot_enf += r.dias
            elif r.tipo == "ART":
                tot_art += r.dias

        top10 = sorted(by_emp.values(), key=lambda x: x["dias"], reverse=True)[:10]
        tendencia = sorted(by_month.values(), key=lambda x: x["mes"])
        etc_anual = round(tot_horas / 2000.0, 2)  # Equivalente tiempo completo anual orientativo

        return {
            "es_simulacion": True,
            "aviso": "Distribución analítica V4 basada en la plantilla real. Los eventos de ausentismo son ilustrativos y no deben usarse para sancionar.",
            "resumen": {
                "dias_inasistencia": tot_inas,
                "dias_enfermedad": tot_enf,
                "dias_art": tot_art,
                "horas_estimadas": round(tot_horas, 1),
                "etc_equivalente": etc_anual,
            },
            "top10": top10,
            "tendencia_mensual": tendencia,
        }
    finally:
        db.close()


@router.get("/sanitary")
def get_sanitary_certificates(
    razon_social: Optional[str] = None,
    local: Optional[str] = None,
    anonymize: bool = False,
):
    """Control de Libretas Sanitarias (vencidas, próximas a vencer en 30 días y vigentes)."""
    _ensure_tables()
    db = SessionLocal()
    try:
        q = db.query(LibretaSanitariaSQL)
        if razon_social and razon_social != "Todas":
            q = q.filter(LibretaSanitariaSQL.razon_social == razon_social)
        if local and local != "Todas":
            q = q.filter(LibretaSanitariaSQL.local == local)
        rows = q.all()

        hoy = hoy_ar()
        vencidas = 0
        proximas = 0
        vigentes = 0
        items = []

        for r in rows:
            venc = date.fromisoformat(r.fecha_vencimiento)
            dias_restantes = (venc - hoy).days
            if dias_restantes < 0:
                estado = "Vencida"
                vencidas += 1
            elif dias_restantes <= 30:
                estado = "Próxima (≤30d)"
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
                    "fecha_vencimiento": r.fecha_vencimiento,
                    "dias_restantes": dias_restantes,
                    "estado": estado,
                }
            )

        items.sort(key=lambda x: x["dias_restantes"])
        return {
            "es_simulacion": True,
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
