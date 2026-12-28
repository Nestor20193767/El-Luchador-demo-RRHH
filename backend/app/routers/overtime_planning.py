"""Overtime planning routes, compatible with both SQLite local and Azure SQL."""
from datetime import date, timedelta
from pathlib import Path
from math import isfinite
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from app.overtime_planning import (
    connect,
    entries,
    entries_sql,
    evaluate,
    parse_interval,
    hhmm,
    insert_request,
    insert_request_sql,
    decide,
    decide_sql,
    planned_id,
    planned_id_sql,
)
from app.planner_engine import build_plan
from app.lct import feriados_argentina
from app.routers import rrhh

router=APIRouter(prefix="/planned-overtime")


def local_path(required=False):
    from app.database import engine
    if engine.url.get_backend_name()!="sqlite" or not engine.url.database or engine.url.database==":memory:":
        return None
    p = Path(engine.url.database)
    return p if p.is_file() else None


def protect_legacy_status(item_id,status):
    path=local_path(False)
    if path is not None:
        with connect(path) as db:
            if planned_id(db,item_id) or status=="Aprobada":
                raise HTTPException(409,"Usa Planificación horaria > Horas extra para validar intervalos y registrar la decisión.")
    else:
        if planned_id_sql(item_id) or status=="Aprobada":
            raise HTTPException(409,"Usa Planificación horaria > Horas extra para validar intervalos y registrar la decisión.")


def protect_legacy_direct(approve):
    if approve:
        raise HTTPException(409,"Las horas extra deben solicitarse y revisarse en Planificación horaria.")


class Preview(BaseModel):
    employee_id:str
    fecha:str
    inicio:str
    fin:str


class Create(Preview):
    request_id:str
    justificacion:str=Field(min_length=1,max_length=500)
    solicitante:str=Field(min_length=2,max_length=120)


class Decision(BaseModel):
    estado:str
    revisor:str=Field(min_length=2,max_length=120)
    motivo:str=Field(min_length=1,max_length=500)
    revisar_alertas:bool=False


def day_value(value):
    try:return date.fromisoformat(value)
    except (ValueError,TypeError):raise HTTPException(400,"Fecha inválida.")


def employee_by_id(eid):
    from app.planner_roster import roster_snapshot
    employees=rrhh.get_all_employees()
    emp=next((e for e in employees if e["id"]==eid),None)
    if not emp:raise HTTPException(404,"Trabajador no encontrado.")
    if roster_snapshot(employees,rrhh.get_branch_rules_settings(),rrhh.store.data).get(eid,{}).get("estado")!="habilitado":
        raise HTTPException(409,"Confirma primero el padrón operativo del trabajador.")
    return emp


def rate_for(day,a,b):
    if day.weekday()==6 or day.isoformat() in feriados_argentina(day.year):return 100
    if day.weekday()==5:
        if a<780<b:raise ValueError("El sábado a las 13:00 cambia el recargo de referencia. Registra dos franjas separadas.")
        if a>=780:return 100
    return 50


def assess(db,emp,day,a,b,exclude_id=None):
    week=day-timedelta(days=day.weekday())
    dates=[week+timedelta(days=i) for i in range(-1,8)]
    schedule=build_plan(rrhh.get_all_employees(),dates,rrhh.get_branch_rules_settings(),rrhh.store.data,rrhh._turno_base,rrhh._match_area_rule)
    try:weekly=float(rrhh.get_labor_params_settings().get("horas_semanales_ref",48))
    except (TypeError,ValueError):weekly=48
    if not 0<weekly<=60:weekly=48
    existing_rows = entries(db,emp["id"]) if db is not None else entries_sql(emp["id"])
    result=evaluate(emp,day,a,b,[s for s in schedule["shifts"] if s["employee_id"]==emp["id"]],existing_rows,weekly,exclude_id)
    rate=rate_for(day,a,b)
    # Preserve the existing hourly salary reference until payroll integration.
    try:base=max(0,round(float(emp.get("mensual_ars") or 0)/200,2))
    except (ValueError,TypeError):base=0
    if not isfinite(base):base=0
    if not base:
        result["alertas"].append({"codigo":"sin_salario","mensaje":"Falta un sueldo positivo; costo pendiente de validar.","bloquea_aprobacion":False,"bloquea_solicitud":False})
    result.update(recargo_pct=rate,valor_hora_base=base,
                  costo_estimado_ars=round(round(base*(1.5 if rate==50 else 2),2)*(b-a)/60,2) if base else None)
    return result


@router.get("")
def list_planned(start:str,end:str,local:str|None=None,razon_social:str|None=None,unidad:str|None=None):
    a,b=day_value(start),day_value(end)
    if not 0<=(b-a).days<=31:raise HTTPException(400,"Rango máximo de 32 días.")
    try:
        path=local_path(False)
        if path is not None:
            with connect(path) as db:
                rows=entries(db,start=a.isoformat(),end=b.isoformat())
        else:
            rows=entries_sql(start=a.isoformat(),end=b.isoformat())
        rows=[r for r in rows if all(not val or val in ("Todas","Todos") or r.get(field)==val for field,val in (("local",local),("razon_social",razon_social),("unidad_negocio",unidad)))]
        for r in rows:
            r["inicio_hhmm"]=hhmm(r["inicio"]) if r["inicio"] is not None else None
            r["fin_hhmm"]=hhmm(r["fin"]) if r["fin"] is not None else None
        return {"items":rows}
    except ValueError as exc:raise HTTPException(400,str(exc))


@router.post("/preview")
def preview(payload:Preview):
    try:
        day=day_value(payload.fecha);a,b=parse_interval(payload.inicio,payload.fin)
        path=local_path(False)
        if path is not None:
            with connect(path) as db:
                return assess(db,employee_by_id(payload.employee_id),day,a,b)
        return assess(None,employee_by_id(payload.employee_id),day,a,b)
    except ValueError as exc:raise HTTPException(400,str(exc))


@router.post("")
def create(payload:Create):
    try:
        day=day_value(payload.fecha);a,b=parse_interval(payload.inicio,payload.fin)
        emp=employee_by_id(payload.employee_id)
        note=payload.justificacion.strip();requester=payload.solicitante.strip()
        if not note or len(requester)<2:raise ValueError("Indica motivo y solicitante.")
        path=local_path(False)
        if path is not None:
            with connect(path,write=True) as db:
                result=assess(db,emp,day,a,b)
                item_id=insert_request(db,payload.request_id,emp,day,a,b,note,requester,result,result["recargo_pct"],result["valor_hora_base"])
        else:
            result=assess(None,emp,day,a,b)
            item_id=insert_request_sql(payload.request_id,emp,day,a,b,note,requester,result,result["recargo_pct"],result["valor_hora_base"])
        return {"ok":True,"id":item_id}
    except ValueError as exc:raise HTTPException(409,str(exc))


@router.get("/{item_id}/review")
def review(item_id:int):
    try:
        path=local_path(False)
        if path is not None:
            with connect(path) as db:
                row=next((r for r in entries(db) if r["id"]==item_id),None)
                if not row or row["inicio"] is None:raise ValueError("La solicitud no tiene intervalo registrado.")
                return assess(db,employee_by_id(row["employee_id"]),day_value(row["fecha"]),row["inicio"],row["fin"],item_id)
        row=next((r for r in entries_sql() if r["id"]==item_id),None)
        if not row or row["inicio"] is None:raise ValueError("La solicitud no tiene intervalo registrado.")
        return assess(None,employee_by_id(row["employee_id"]),day_value(row["fecha"]),row["inicio"],row["fin"],item_id)
    except ValueError as exc:raise HTTPException(409,str(exc))


@router.post("/{item_id}/decision")
def resolve(item_id:int,payload:Decision):
    try:
        reviewer=payload.revisor.strip();reason=payload.motivo.strip()
        if len(reviewer)<2 or not reason:raise ValueError("Indica quién revisó y el motivo de la decisión.")
        path=local_path(False)
        if path is not None:
            with connect(path,write=True) as db:
                result=None
                row=next((r for r in entries(db) if r["id"]==item_id),None)
                if payload.estado=="Aprobada" and row and row["inicio"] is not None:
                    result=assess(db,employee_by_id(row["employee_id"]),day_value(row["fecha"]),row["inicio"],row["fin"],item_id)
                decide(db,item_id,payload.estado,reviewer,reason,payload.revisar_alertas,result)
        else:
            result=None
            row=next((r for r in entries_sql() if r["id"]==item_id),None)
            if payload.estado=="Aprobada" and row and row["inicio"] is not None:
                result=assess(None,employee_by_id(row["employee_id"]),day_value(row["fecha"]),row["inicio"],row["fin"],item_id)
            decide_sql(item_id,payload.estado,reviewer,reason,payload.revisar_alertas,result)
        return {"ok":True,"id":item_id,"estado":payload.estado}
    except ValueError as exc:raise HTTPException(409,str(exc))
