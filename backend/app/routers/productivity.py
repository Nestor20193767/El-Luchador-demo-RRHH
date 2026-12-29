from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.database import (
    AusentismoEventoSQL,
    Base,
    HoraExtraSQL,
    SessionLocal,
    engine,
)
from app.lct import feriados_argentina, hoy_ar
from app.routers.rrhh import filter_employees, get_all_employees, store

router = APIRouter(prefix="/api/v1/productivity", tags=["Productividad, Ausentismo y Horas Extra"])
from app.routers.overtime_planning import router as planned_overtime_router, protect_legacy_status, protect_legacy_direct
router.include_router(planned_overtime_router)

HORAS_MENSUALES_BASE = 200.0  # Referencia LCT Argentina (48h semanales ~ 200h/mes)


class AbsenceCreate(BaseModel):
    employee_id: str
    fecha: str  # YYYY-MM-DD
    tipo: str = "Inasistencia"  # Inasistencia | Enfermedad | ART | Licencia
    horas: Optional[float] = None  # Si es None: 6.5h domingo (hasta 13:30), 8.0h lun-sab
    motivo: str = ""
    jornada_completa: bool = False
    certificado_estado: Optional[str] = None


class AbsenceReview(BaseModel):
    certificado_estado: str
    regreso: Optional[str] = None
    tipo_final: Optional[str] = None
    observacion: str = ""


def certificate_deadline(return_at):
    if not return_at:
        return None
    try:
        value = datetime.fromisoformat(return_at)
        if value.tzinfo is not None:
            raise ValueError()
        return (value + timedelta(hours=48)).isoformat(timespec="minutes")
    except (ValueError, TypeError):
        raise HTTPException(400, "Indica fecha y hora de regreso en horario argentino.")


class OvertimeCreate(BaseModel):
    employee_id: str
    fecha: str  # YYYY-MM-DD
    horas: float = Field(..., gt=0, le=24)
    recargo_pct: Optional[int] = None  # 50 o 100 (auto-detectado por LCT Art. 201 si es None)
    justificacion: str = ""
    aprobar_directo: bool = False


class OvertimeAction(BaseModel):
    estado: str  # Aprobada | Rechazada


_TABLES_READY = False


def _ensure_tables() -> None:
    global _TABLES_READY
    if not _TABLES_READY:
        Base.metadata.create_all(bind=engine)
        _TABLES_READY = True


def _valor_hora_empleado(emp: dict[str, Any]) -> float:
    sueldo = float(emp.get("mensual_ars") or 0.0)
    if sueldo <= 0:
        return 0.0
    return round(sueldo / HORAS_MENSUALES_BASE, 2)


def _horas_jornada_por_fecha(fecha_iso: str, local: str = "") -> float:
    """Lunes a sábado: 8.0h; domingos Colectora hasta 13:00 (5.5h); resto hasta 13:30 (6.0-6.5h)."""
    try:
        d = date.fromisoformat(fecha_iso)
        if d.weekday() == 6:
            return 5.5 if "colectora" in (local or "").lower() else 6.0
        return 8.0
    except Exception:
        return 8.0


def _recargo_legal_ar(fecha_iso: str) -> int:
    """LCT Art. 201 Argentina: +100% en domingos y feriados nacionales; +50% en días hábiles."""
    try:
        d = date.fromisoformat(fecha_iso)
        feriados = feriados_argentina(d.year)
        if d.weekday() == 6 or fecha_iso in feriados:
            return 100
        return 50
    except Exception:
        return 50


@router.get("/absences")
def list_absences(
    razon_social: Optional[str] = None,
    local: Optional[str] = None,
    mes: Optional[str] = None,
    horas_semanales_ref: float = Query(default=48.0, ge=20.0, le=60.0),
):
    _ensure_tables()
    emps = get_all_employees()
    emp_map = {e["id"]: e for e in emps}
    filtered_ids = {e["id"] for e in filter_employees(emps, razon_social, local)}

    db = SessionLocal()
    try:
        q = db.query(AusentismoEventoSQL)
        if q.filter(AusentismoEventoSQL.es_simulacion == 0).count() > 0:
            q = q.filter(AusentismoEventoSQL.es_simulacion == 0)
        if mes:
            q = q.filter(AusentismoEventoSQL.mes == mes)
        rows = q.order_by(AusentismoEventoSQL.id.desc()).all()

        items: list[dict[str, Any]] = []
        by_emp: dict[str, dict[str, Any]] = {}
        total_horas = 0.0
        total_costo_ars = 0.0

        details={v.get("evento_sql_id"):v for v in store.data.get("planner_absences",{}).values() if isinstance(v,dict)}
        for r in rows:
            if r.employee_id not in filtered_ids:
                continue
            emp = emp_map.get(r.employee_id, {})
            vh = _valor_hora_empleado(emp)
            horas = float(r.horas_estimadas or (r.dias * 8.0))
            costo = round(horas * vh, 2)
            total_horas += horas
            total_costo_ars += costo

            items.append(
                {
                    "id": r.id,
                    "fecha": details.get(r.id,{}).get("fecha"),
                    "certificado_estado":details.get(r.id,{}).get("certificado_estado"),
                    "regreso":details.get(r.id,{}).get("regreso"),
                    "certificado_limite":details.get(r.id,{}).get("certificado_limite"),
                    "motivo":details.get(r.id,{}).get("motivo",""),
                    "employee_id": r.employee_id,
                    "nombre": r.nombre,
                    "razon_social": r.razon_social,
                    "local": r.local,
                    "unidad_negocio": r.unidad_negocio,
                    "tipo": r.tipo,
                    "mes": r.mes,
                    "dias": r.dias,
                    "horas_perdidas": round(horas, 2),
                    "valor_hora_ars": vh,
                    "costo_perdido_ars": costo,
                    "es_simulacion": bool(r.es_simulacion),
                }
            )

            agg = by_emp.setdefault(
                r.employee_id,
                {
                    "employee_id": r.employee_id,
                    "nombre": r.nombre,
                    "razon_social": r.razon_social,
                    "local": r.local,
                    "unidad_negocio": r.unidad_negocio,
                    "valor_hora_ars": vh,
                    "eventos": 0,
                    "horas_perdidas": 0.0,
                    "costo_perdido_ars": 0.0,
                },
            )
            agg["eventos"] += 1
            agg["horas_perdidas"] = round(agg["horas_perdidas"] + horas, 2)
            agg["costo_perdido_ars"] = round(agg["costo_perdido_ars"] + costo, 2)

        ranking = sorted(by_emp.values(), key=lambda x: x["costo_perdido_ars"], reverse=True)
        return {
            "total_eventos": len(items),
            "total_horas_perdidas": round(total_horas, 2),
            "total_costo_perdido_ars": round(total_costo_ars, 2),
            "semanas_equivalentes": round(total_horas / horas_semanales_ref, 2),
            "items": items[:150],
            "ranking": ranking,
        }
    finally:
        db.close()


@router.post("/absences")
def create_absence(payload: AbsenceCreate):
    _ensure_tables()
    emps = get_all_employees()
    emp = next((e for e in emps if e["id"] == payload.employee_id), None)
    if not emp:
        raise HTTPException(status_code=404, detail="Trabajador no encontrado.")

    try:
        date.fromisoformat(payload.fecha)
    except ValueError:
        raise HTTPException(400, "Fecha inválida.")
    key=f"{payload.fecha}|{payload.employee_id}"
    if key in store.data.get("planner_absences",{}):
        raise HTTPException(409,"Ya existe una ausencia del trabajador para ese día.")
    if any(v.get("employee_id") == payload.employee_id and v.get("estado") == "Aprobada"
           and v.get("inicio", "") <= payload.fecha <= v.get("fin", "") for v in store.data.get("vacations", [])):
        raise HTTPException(409, "El trabajador ya tiene vacaciones o licencia aprobadas ese día. Revisar antes de registrar ausentismo.")
    if payload.horas is not None and not 0 < payload.horas <= 24:
        raise HTTPException(400, "Las horas deben estar entre 0 y 24.")
    if payload.tipo not in ("Inasistencia", "Enfermedad", "ART", "Licencia"):
        raise HTTPException(400, "Tipo de ausencia inválido.")
    if payload.certificado_estado not in (None,"Pendiente","Presentado","No presentado"):
        raise HTTPException(400,"Estado de certificado inválido.")
    horas = (
        payload.horas
        if payload.horas is not None and payload.horas > 0
        else _horas_jornada_por_fecha(payload.fecha, emp.get("local", ""))
    )
    mes = payload.fecha[:7]
    vh = _valor_hora_empleado(emp)
    costo = round(horas * vh, 2)

    db = SessionLocal()
    try:
        row = AusentismoEventoSQL(
            employee_id=emp["id"],
            nombre=emp["nombre"],
            razon_social=emp.get("razon_social", ""),
            local=emp.get("local", ""),
            unidad_negocio=emp.get("unidad_negocio", ""),
            tipo=payload.tipo,
            mes=mes,
            dias=1,
            horas_estimadas=round(horas, 2),
            es_simulacion=0,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        store.data.setdefault("planner_absences",{})[key]={"employee_id":payload.employee_id,"fecha":payload.fecha,"tipo":payload.tipo,"horas":horas,"jornada_completa":payload.jornada_completa,"motivo":payload.motivo,"evento_sql_id":row.id,"certificado_estado":(payload.certificado_estado or "Pendiente") if payload.tipo=="Enfermedad" else None}
        store.save()
        return {
            "ok": True,
            "id": row.id,
            "employee_id": row.employee_id,
            "nombre": row.nombre,
            "horas_perdidas": row.horas_estimadas,
            "valor_hora_ars": vh,
            "costo_perdido_ars": costo,
            "mes": mes,
        }
    finally:
        db.close()


@router.patch("/absences/{event_id}/review")
def review_absence(event_id:int, payload:AbsenceReview):
    _ensure_tables()
    if payload.certificado_estado not in ("Pendiente","Presentado","No presentado"):
        raise HTTPException(400,"Estado inválido.")
    if payload.tipo_final not in (None,"Enfermedad","Inasistencia"):
        raise HTTPException(400,"Clasificación inválida.")
    if payload.tipo_final=="Inasistencia" and payload.certificado_estado!="No presentado":
        raise HTTPException(400,"La reclasificación requiere una revisión expresa de la falta de certificado.")
    if payload.tipo_final=="Enfermedad" and payload.certificado_estado!="Presentado":
        raise HTTPException(400,"Para confirmar enfermedad registra el certificado presentado.")
    if payload.tipo_final and not payload.observacion.strip():
        raise HTTPException(400,"Indica el motivo de la clasificación.")
    records=store.data.get("planner_absences",{})
    key=next((k for k,v in records.items() if v.get("evento_sql_id")==event_id),None)
    if key is None:
        raise HTTPException(404,"Solo se pueden revisar registros fechados del planificador.")
    old=records[key]
    if old.get("tipo") not in ("Inasistencia","Enfermedad"):
        raise HTTPException(400,"El registro no corresponde a una ausencia por enfermedad o inasistencia.")
    limite=certificate_deadline(payload.regreso)
    if payload.regreso and payload.regreso[:10]<old["fecha"]:
        raise HTTPException(400,"El regreso no puede ser anterior a la ausencia.")
    if payload.tipo_final=="Inasistencia":
        if not limite:
            raise HTTPException(400,"Registra primero el regreso a trabajar.")
        if datetime.fromisoformat(limite)>datetime.now(timezone(timedelta(hours=-3))).replace(tzinfo=None):
            raise HTTPException(400,"Aún no vence el plazo operativo de 48 horas desde el regreso.")
    db=SessionLocal()
    try:
        row=db.get(AusentismoEventoSQL,event_id)
        if not row or row.employee_id!=old["employee_id"]:
            raise HTTPException(404,"No se encontró el evento vinculado.")
        updated={**old,"certificado_estado":payload.certificado_estado,"regreso":payload.regreso,
                 "certificado_limite":limite,"revision_observacion":payload.observacion.strip()}
        if payload.tipo_final:
            row.tipo=payload.tipo_final
            updated["tipo"]=payload.tipo_final
        db.commit()
        records[key]=updated
        store.save()
        return {"ok":True,"id":event_id,"tipo":row.tipo,"certificado_estado":payload.certificado_estado,"certificado_limite":limite}
    finally:
        db.close()


@router.get("/overtime")
def list_overtime(
    razon_social: Optional[str] = None,
    local: Optional[str] = None,
    mes: Optional[str] = None,
    horas_semanales_ref: float = Query(default=48.0, ge=20.0, le=60.0),
):
    _ensure_tables()
    emps = get_all_employees()
    filtered_ids = {e["id"] for e in filter_employees(emps, razon_social, local)}

    db = SessionLocal()
    try:
        q = db.query(HoraExtraSQL)
        if mes:
            q = q.filter(HoraExtraSQL.mes == mes)
        rows = q.order_by(HoraExtraSQL.id.desc()).all()

        items = []
        horas_aprobadas = 0.0
        solicitudes_aprobadas = 0
        costo_aprobado_ars = 0.0
        pendientes = 0

        for r in rows:
            if r.employee_id not in filtered_ids:
                continue
            if r.estado == "Aprobada":
                horas_aprobadas += float(r.horas or 0.0)
                solicitudes_aprobadas += 1
                costo_aprobado_ars += float(r.costo_total_ars or 0.0)
            elif r.estado == "Pendiente":
                pendientes += 1
            items.append(
                {
                    "id": r.id,
                    "employee_id": r.employee_id,
                    "nombre": r.nombre,
                    "razon_social": r.razon_social,
                    "local": r.local,
                    "unidad_negocio": r.unidad_negocio,
                    "fecha": r.fecha,
                    "mes": r.mes,
                    "horas": r.horas,
                    "recargo_pct": r.recargo_pct,
                    "valor_hora_base": r.valor_hora_base,
                    "valor_hora_extra": r.valor_hora_extra,
                    "costo_total_ars": r.costo_total_ars,
                    "justificacion": r.justificacion,
                    "estado": r.estado,
                }
            )

        return {
            "horas_aprobadas": round(horas_aprobadas, 2),
            "solicitudes_aprobadas": solicitudes_aprobadas,
            "pendientes": pendientes,
            "costo_aprobado_ars": round(costo_aprobado_ars, 2),
            "semanas_equivalentes": round(horas_aprobadas / horas_semanales_ref, 2),
            "items": items,
        }
    finally:
        db.close()


@router.post("/overtime")
def create_overtime(payload: OvertimeCreate):
    _ensure_tables()
    protect_legacy_direct(payload.aprobar_directo)
    emps = get_all_employees()
    emp = next((e for e in emps if e["id"] == payload.employee_id), None)
    if not emp:
        raise HTTPException(status_code=404, detail="Trabajador no encontrado.")

    recargo = payload.recargo_pct if payload.recargo_pct in (50, 100) else _recargo_legal_ar(payload.fecha)
    vh_base = _valor_hora_empleado(emp)
    factor = 1.5 if recargo == 50 else 2.0
    vh_extra = round(vh_base * factor, 2)
    costo_total = round(vh_extra * payload.horas, 2)
    estado = "Aprobada" if payload.aprobar_directo else "Pendiente"

    db = SessionLocal()
    try:
        row = HoraExtraSQL(
            employee_id=emp["id"],
            nombre=emp["nombre"],
            razon_social=emp.get("razon_social", ""),
            local=emp.get("local", ""),
            unidad_negocio=emp.get("unidad_negocio", ""),
            fecha=payload.fecha,
            mes=payload.fecha[:7],
            horas=round(payload.horas, 2),
            recargo_pct=recargo,
            valor_hora_base=vh_base,
            valor_hora_extra=vh_extra,
            costo_total_ars=costo_total,
            justificacion=payload.justificacion.strip(),
            estado=estado,
            creado_en=datetime.utcnow(),
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return {
            "ok": True,
            "id": row.id,
            "recargo_pct": row.recargo_pct,
            "valor_hora_base": row.valor_hora_base,
            "valor_hora_extra": row.valor_hora_extra,
            "costo_total_ars": row.costo_total_ars,
            "estado": row.estado,
        }
    finally:
        db.close()


@router.patch("/overtime/{item_id}")
def update_overtime_status(item_id: int, payload: OvertimeAction):
    _ensure_tables()
    protect_legacy_status(item_id,payload.estado)
    if payload.estado not in ("Aprobada", "Rechazada", "Pendiente"):
        raise HTTPException(status_code=400, detail="Estado inválido.")
    db = SessionLocal()
    try:
        row = db.query(HoraExtraSQL).filter(HoraExtraSQL.id == item_id).first()
        if not row:
            raise HTTPException(status_code=404, detail="Registro de horas extra no encontrado.")
        row.estado = payload.estado
        db.commit()
        return {"ok": True, "id": row.id, "estado": row.estado}
    finally:
        db.close()


@router.get("/summary")
def productivity_summary(
    razon_social: Optional[str] = None,
    local: Optional[str] = None,
    unidad: Optional[str] = None,
    solo_reales: bool = False,
):
    """Resumen Macro + Micro de Productividad Laboral (Horas Extra LCT + Ausentismo en ARS) y tendencia mensual."""
    _ensure_tables()
    emps = filter_employees(get_all_employees(), razon_social, local, unidad)
    emp_map = {e["id"]: e for e in emps}
    filtered_ids = set(emp_map.keys())
    masa_mensual = round(sum(float(e.get("mensual_ars") or 0.0) for e in emps), 2)

    db = SessionLocal()
    try:
        q_abs = db.query(AusentismoEventoSQL)
        abs_rows = (
            q_abs.filter(AusentismoEventoSQL.es_simulacion == 0).all()
            if solo_reales or q_abs.filter(AusentismoEventoSQL.es_simulacion == 0).count() > 0
            else q_abs.all()
        )
        ot_rows = db.query(HoraExtraSQL).all()

        trend: dict[str, dict[str, Any]] = {}
        micro_emp: dict[str, dict[str, Any]] = {}
        micro_branch: dict[str, dict[str, Any]] = {}

        total_abs_hours = 0.0
        total_abs_cost = 0.0
        total_ot_hours = 0.0
        total_ot_cost = 0.0

        def _ensure_month(m: str) -> dict[str, Any]:
            return trend.setdefault(
                m,
                {
                    "mes": m,
                    "horas_extra": 0.0,
                    "costo_horas_extra_ars": 0.0,
                    "horas_ausentismo": 0.0,
                    "costo_ausentismo_ars": 0.0,
                },
            )

        def _ensure_emp(eid: str) -> dict[str, Any]:
            e = emp_map[eid]
            return micro_emp.setdefault(
                eid,
                {
                    "employee_id": eid,
                    "nombre": e["nombre"],
                    "razon_social": e.get("razon_social", ""),
                    "local": e.get("local", ""),
                    "unidad_negocio": e.get("unidad_negocio", ""),
                    "valor_hora_ars": _valor_hora_empleado(e),
                    "horas_ausentismo": 0.0,
                    "costo_ausentismo_ars": 0.0,
                    "horas_extra": 0.0,
                    "costo_horas_extra_ars": 0.0,
                    "impacto_total_ars": 0.0,
                },
            )

        def _ensure_branch(loc: str, rs: str) -> dict[str, Any]:
            return micro_branch.setdefault(
                loc,
                {
                    "local": loc,
                    "razon_social": rs,
                    "horas_ausentismo": 0.0,
                    "costo_ausentismo_ars": 0.0,
                    "horas_extra": 0.0,
                    "costo_horas_extra_ars": 0.0,
                },
            )

        for r in abs_rows:
            if r.employee_id not in filtered_ids:
                continue
            emp = emp_map[r.employee_id]
            vh = _valor_hora_empleado(emp)
            h = float(r.horas_estimadas or (r.dias * 8.0))
            c = round(h * vh, 2)
            total_abs_hours += h
            total_abs_cost += c

            m_agg = _ensure_month(r.mes)
            m_agg["horas_ausentismo"] = round(m_agg["horas_ausentismo"] + h, 2)
            m_agg["costo_ausentismo_ars"] = round(m_agg["costo_ausentismo_ars"] + c, 2)

            e_agg = _ensure_emp(r.employee_id)
            e_agg["horas_ausentismo"] = round(e_agg["horas_ausentismo"] + h, 2)
            e_agg["costo_ausentismo_ars"] = round(e_agg["costo_ausentismo_ars"] + c, 2)
            e_agg["impacto_total_ars"] = round(e_agg["costo_ausentismo_ars"] + e_agg["costo_horas_extra_ars"], 2)

            b_agg = _ensure_branch(emp.get("local", ""), emp.get("razon_social", ""))
            b_agg["horas_ausentismo"] = round(b_agg["horas_ausentismo"] + h, 2)
            b_agg["costo_ausentismo_ars"] = round(b_agg["costo_ausentismo_ars"] + c, 2)

        for r in ot_rows:
            if r.employee_id not in filtered_ids or r.estado != "Aprobada":
                continue
            emp = emp_map[r.employee_id]
            h = float(r.horas or 0.0)
            c = float(r.costo_total_ars or 0.0)
            total_ot_hours += h
            total_ot_cost += c

            m_agg = _ensure_month(r.mes)
            m_agg["horas_extra"] = round(m_agg["horas_extra"] + h, 2)
            m_agg["costo_horas_extra_ars"] = round(m_agg["costo_horas_extra_ars"] + c, 2)

            e_agg = _ensure_emp(r.employee_id)
            e_agg["horas_extra"] = round(e_agg["horas_extra"] + h, 2)
            e_agg["costo_horas_extra_ars"] = round(e_agg["costo_horas_extra_ars"] + c, 2)
            e_agg["impacto_total_ars"] = round(e_agg["costo_ausentismo_ars"] + e_agg["costo_horas_extra_ars"], 2)

            b_agg = _ensure_branch(emp.get("local", ""), emp.get("razon_social", ""))
            b_agg["horas_extra"] = round(b_agg["horas_extra"] + h, 2)
            b_agg["costo_horas_extra_ars"] = round(b_agg["costo_horas_extra_ars"] + c, 2)

        # Garantizar que al menos aparezca el mes actual en la tendencia
        mes_actual = hoy_ar().strftime("%Y-%m")
        _ensure_month(mes_actual)

        tendencia_mensual = sorted(trend.values(), key=lambda x: x["mes"])[-6:]
        por_trabajador = sorted(micro_emp.values(), key=lambda x: x["impacto_total_ars"], reverse=True)
        por_sucursal = sorted(
            micro_branch.values(),
            key=lambda x: x["costo_ausentismo_ars"] + x["costo_horas_extra_ars"],
            reverse=True,
        )

        pct_ot_masa = round((total_ot_cost / masa_mensual) * 100, 2) if masa_mensual > 0 else 0.0
        pct_abs_masa = round((total_abs_cost / masa_mensual) * 100, 2) if masa_mensual > 0 else 0.0
        ratio_compensacion = round(total_ot_hours / total_abs_hours, 2) if total_abs_hours > 0 else 0.0
        costo_prom_he = round(total_ot_cost / total_ot_hours, 2) if total_ot_hours > 0 else 0.0

        return {
            "registros_ausentismo": sum(1 for r in abs_rows if r.employee_id in filtered_ids),
            "registros_horas_extra": sum(1 for r in ot_rows if r.employee_id in filtered_ids and r.estado == "Aprobada"),
            "macro": {
                "masa_salarial_mensual": masa_mensual,
                "horas_ausentismo_total": round(total_abs_hours, 2),
                "costo_ausentismo_total_ars": round(total_abs_cost, 2),
                "pct_ausentismo_sobre_masa": pct_abs_masa,
                "horas_extra_aprobadas": round(total_ot_hours, 2),
                "costo_horas_extra_total_ars": round(total_ot_cost, 2),
                "pct_horas_extra_sobre_masa": pct_ot_masa,
                "impacto_combinado_ars": round(total_abs_cost + total_ot_cost, 2),
                "ratio_horas_extra_vs_ausencias": ratio_compensacion,
                "costo_promedio_hora_extra_ars": costo_prom_he,
                "semanas_perdidas_eq": round(total_abs_hours / 48.0, 2),
            },
            "tendencia_mensual": tendencia_mensual,
            "por_sucursal": por_sucursal,
            "por_trabajador": por_trabajador[:30],
        }
    finally:
        db.close()
