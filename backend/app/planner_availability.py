"""Shared availability and approved extra intervals for the operational planner."""
from collections import defaultdict
from app.vacation_entitlement import is_vacation, parse_date


def pending_leaves(state):
    result = [{**v, "estado":"Aprobada","auto_pendiente":True}
              for v in state.get("vacations",[]) if v.get("estado")=="Pendiente"]
    for r in state.get("employee_requests",[]):
        start=r.get("fecha_inicio") or r.get("fecha")
        if r.get("estado")=="Pendiente" and start and (is_vacation(r.get("tipo")) or r.get("tipo")=="Solicitud de Feriado"):
            result.append({"employee_id":r.get("employee_id"),"inicio":start,"fin":r.get("fecha_fin") or start,
                           "estado":"Aprobada","tipo":r.get("tipo"),"auto_pendiente":True,"portal":True,
                           "periodo_vacacional":r.get("periodo_vacacional")})
    return result


def leave_by_worker(state, include_pending=True):
    # Pending is a reserved scenario, never a persistent approval. Real approvals take priority.
    leaves = [v for v in state.get("vacations",[]) if v.get("estado")=="Aprobada" and not v.get("auto_pendiente")]
    # Approved requests for a holiday are stored as legacy replacements; a
    # dated ordinary assignment must not silently override that approved leave.
    for r in state.get("employee_requests",[]):
        if r.get("estado")=="Aprobada" and r.get("tipo")=="Solicitud de Feriado":
            start=r.get("fecha_inicio") or r.get("fecha")
            leaves.append({"employee_id":r.get("employee_id"),"inicio":start,"fin":r.get("fecha_fin") or start,
                           "estado":"Aprobada","tipo":r.get("tipo")})
    if include_pending:
        leaves += pending_leaves(state)
    by_worker = defaultdict(list)
    for v in leaves:
        a,b=parse_date(v.get("inicio")),parse_date(v.get("fin"))
        if a and b and a<=b and v.get("employee_id"):
            by_worker[v["employee_id"]].append((a,b,v))
    return by_worker


def overtime_for_shifts(shifts, rows, dates):
    """Include approved exact intervals only, without touching the ledger or ordinary shift."""
    by_key = {(s["employee_id"],s["fecha"]):s for s in shifts}
    conflicts = []
    horizon = {d.isoformat() for d in dates}
    for r in rows:
        if r.get("estado")!="Aprobada" or r.get("fecha") not in horizon:
            continue
        s=by_key.get((r.get("employee_id"),r["fecha"]))
        a,b=r.get("inicio"),r.get("fin")
        reason=None
        if type(a) is not int or type(b) is not int or not 0<=a<b<=1440:
            reason="Sin intervalo horario válido; no se puede imputar cobertura"
        elif not s or not s["identificado"]:
            reason="Trabajador ausente del padrón habilitado"
        elif s["tipo"]!="laboral" or s.get("ausencia") or not s["confirmado"]:
            reason="Jornada no disponible o no confirmada (vacaciones, licencia, ausencia, franco o cierre)"
        elif (r.get("local"),r.get("razon_social"),r.get("unidad_negocio")) != (s["local"],s["razon_social"],s["area"]):
            reason="Cambió sucursal, razón social o área de la solicitud"
        elif any(a<y and x<b for x,y in s["intervalos"]):
            reason="Se superpone con la jornada habitual vigente"
        elif any(a<y and x<b for x,y in s["intervalos_extra_aprobados"]):
            reason="Se superpone con otra extra aprobada; revisar duplicado"
        else:
            s["intervalos_extra_aprobados"].append([a,b])
            s["intervalos_extra_aprobados"].sort()
            s["horas_extra_ids"].append(r["id"])
        if reason:
            conflicts.append({"id":r.get("id"),"employee_id":r.get("employee_id"),"nombre":(s or {}).get("nombre") or r.get("nombre") or r.get("employee_id"),
                              "local":r.get("local"),"razon_social":r.get("razon_social"),"area":r.get("unidad_negocio"),"fecha":r["fecha"],"motivo":reason})
    return conflicts


def covers(ranges,a,b):
    return any(x<=a and b<=y for x,y in ranges)


def work_ranges(shift):
    return sorted([*shift["intervalos"],*shift.get("intervalos_extra_aprobados",[])])
