from datetime import date, timedelta
from calendar import monthrange
from collections import defaultdict
from io import BytesIO
from typing import Any
import hashlib
import json
from threading import RLock
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel, Field
from app.lct import hoy_ar
from app.planner_engine import build_plan, monday, intervals, hhmm, transfer_impact, minimums_for_day, operating_window
from app.planner_day_config import saved_configs, merge_configs, with_configs, day_config, holiday_events, SOURCE, VERIFIED_THROUGH
from app.auto_planner import weekly_proposal, aggregate
from app.planner_roster import roster_snapshot
from app.planner_areas import available_area_labels, branch_defaults, label_for, family
from app.planner_availability import leave_by_worker
from app.schedule_templates import lookup_worker_template
from app.routers import rrhh

router = APIRouter(prefix="/api/v1/planner", tags=["Planificador operativo"])


def parse_date(s: str) -> date:
    try:
        return date.fromisoformat(s)
    except (TypeError, ValueError):
        raise HTTPException(400, "Fecha inválida (AAAA-MM-DD).")


def with_approved_overtime(state, dates):
    """Read approved overtime ledger (SQLite local or Azure SQL) once per planning scenario."""
    from app.routers.overtime_planning import local_path
    from app.overtime_planning import connect, entries, entries_sql
    import sqlite3
    scenario={**state,"_planner_approved_overtime":[],"_planner_overtime_error":None}
    start_iso, end_iso = min(dates).isoformat(), max(dates).isoformat()
    path=local_path(False)
    try:
        if path is not None:
            with connect(path) as db:
                rows = entries(db,start=start_iso,end=end_iso)
        else:
            rows = entries_sql(start=start_iso,end=end_iso)
        scenario["_planner_approved_overtime"]=[r for r in rows if r.get("estado")=="Aprobada"]
    except (ValueError,sqlite3.Error,Exception):
        scenario["_planner_overtime_error"]="No se pudo leer el registro de horas extra. La cobertura no incluye ese refuerzo; revisa la base."
    return scenario


def plan(dates: list[date], *, extra_transfer=None, state=None, include_pending=True):
    scenario=rrhh.store.data if state is None else state
    if "_planner_approved_overtime" not in scenario:
        scenario=with_approved_overtime(scenario,dates)
    return build_plan(rrhh.get_all_employees(), dates, rrhh.get_branch_rules_settings(),
                      scenario, rrhh._turno_base, rrhh._match_area_rule,
                      extra_transfer=extra_transfer,include_pending=include_pending)


def week_dates(start: str | None) -> list[date]:
    d = monday(parse_date(start) if start else hoy_ar())
    return [d + timedelta(days=i) for i in range(7)]


@router.get("/week")
def get_week(start: str | None = None):
    return plan(week_dates(start))


_AUTO_LOCK = RLock()


def _available_areas(branch, rules, employees=None):
    """Only explicitly configured branch areas and actual local roster units."""
    employees=rrhh.get_all_employees() if employees is None else employees
    rule=rules[branch]
    areas=available_area_labels(rule)
    from app.planner_roster import norm
    from app.planner_engine import coverage_area
    for e in employees:
        if e.get("local")!=branch or e.get("estado_laboral")=="Desvinculado" or e.get("planner_provisional"):
            continue
        unit=str(e.get("unidad_negocio") or "").strip()
        if not unit or any(x in norm(unit) for x in ("sin registrar","sin asignar","por confirmar","sin definir","pendiente")):
            continue
        if not any(family(unit)==family(a) for a in areas) and not coverage_area(unit,e.get("rol",""),{a:1 for a in areas},rrhh._match_area_rule):
            areas.add(label_for(unit, areas))
    return sorted(areas)


def _auto_config(start, local, state=None, rules=None, employees=None):
    state=rrhh.store.data if state is None else state
    rules=rrhh.get_branch_rules_settings() if rules is None else rules
    employees=rrhh.get_all_employees() if employees is None else employees
    if local not in rules:
        raise HTTPException(400,"Selecciona una sucursal válida.")
    dates=week_dates(start)
    allowed=_available_areas(local,rules,employees)
    existing=(state.get("planner_week_requirements") or {}).get(f"{dates[0].isoformat()}|{local}",{})
    # Keep deliberately configured nonzero requirements, but never bring back
    # legacy zero rows from the global area catalog of another branch.
    # Old nonzero aliases are folded into the local area. Do not resurrect
    # areas imported from another branch unless configured or in its roster.
    allowed=sorted(set(allowed))
    habitual=branch_defaults(rules[local])
    roster=[r for r in roster_snapshot(employees,rules,state).values() if r["local"]==local]
    return {"roster":roster,"start":dates[0].isoformat(),"dates":[d.isoformat() for d in dates],"local":local,
            "razon_social":rules[local].get("razon_social"),"areas":allowed,
            "minimos":{a:[minimums_for_day(rules,state,local,d).get(a,0) for d in dates] for a in allowed},
            "habituales":{a:[habitual.get(a,0)]*7 for a in allowed},
            "personal":sum(r["estado"]=="habilitado" for r in roster),
            "semanal_guardado":bool(existing),
            "day_configs":saved_configs(state,local,dates),
            "feriados":{d.isoformat():holiday_events(d) for d in dates},
            "hoy":hoy_ar().isoformat(),"feriados_fuente":SOURCE,"feriados_revisados_hasta":VERIFIED_THROUGH}


@router.get("/auto/config")
def auto_config(start:str, local:str):
    return _auto_config(start,local)


class RosterReview(BaseModel):
    local: str
    employee_ids: list[str] = Field(min_length=1,max_length=500)
    action: str
    motivo: str = Field(min_length=1,max_length=500)
    usuario: str = "Administrador"
    fingerprints: dict[str,str]


@router.post("/auto/roster")
def review_roster(payload:RosterReview):
    from app.database import save_sql_state
    if payload.action not in ("confirmar","excluir","restablecer") or not payload.motivo.strip():
        raise HTTPException(400,"Indica una decisión y motivo.")
    with _AUTO_LOCK:
        roster=roster_snapshot(rrhh.get_all_employees(),rrhh.get_branch_rules_settings(),rrhh.store.data)
        selected=set(payload.employee_ids)
        if any(eid not in roster or roster[eid]["local"]!=payload.local or
               roster[eid]["fingerprint"]!=payload.fingerprints.get(eid) for eid in selected):
            raise HTTPException(409,"El padrón cambió. Recarga y revisa los registros.")
        if payload.action=="confirmar" and any(roster[eid]["estado"]=="bloqueado" for eid in selected):
            raise HTTPException(400,"Corrige los registros bloqueados en Legajos Digitales antes de confirmarlos.")
        decisions=dict(rrhh.store.data.get("planner_roster_decisions",{}))
        for eid in selected:
            if payload.action=="restablecer":
                decisions.pop(eid,None)
            else:
                decisions[eid]={"action":payload.action,"motivo":payload.motivo.strip(),"fingerprint":roster[eid]["fingerprint"],"usuario":payload.usuario}
        candidate={**rrhh.store.data,"planner_roster_decisions":decisions}
        try: save_sql_state(candidate,strict=True)
        except Exception as exc:
            raise HTTPException(503,"No se pudo guardar la revisión del padrón.") from exc
        rrhh.store.data.update(candidate)
        rrhh.store.add_audit(
            usuario=payload.usuario,
            rol="Administrador General",
            accion="REVISION_PADRON_OPERATIVO",
            entidad=payload.local,
            detalle=f"{payload.local} · {payload.action} · {len(selected)} registros · {payload.motivo.strip()}",
        )
        rrhh.store.save()
        return {"ok":True,"cantidad":len(selected)}


class BulkRosterEnable(BaseModel):
    locales: list[str] = Field(min_length=1,max_length=100)
    fingerprints: dict[str,str]
    usuario: str = "Administrador"


@router.post("/auto/roster/enable-all")
def enable_all_roster(payload:BulkRosterEnable):
    """Confirm all pending identities in the explicitly selected branches.
    Blocked, previously excluded and already confirmed workers are untouched.
    """
    from app.database import save_sql_state
    with _AUTO_LOCK:
        state=rrhh.store.data
        rules=rrhh.get_branch_rules_settings()
        locales=set(payload.locales)
        if len(locales)!=len(payload.locales) or not locales.issubset(rules):
            raise HTTPException(400,"Selecciona sucursales válidas, sin repetir.")
        employees=rrhh.get_all_employees()
        roster=roster_snapshot(employees,rules,state)
        pending={eid:r["fingerprint"] for eid,r in roster.items()
                 if r["local"] in locales and r["estado"]=="pendiente"}
        # The confirmation must cover precisely the pending people displayed.
        # Never silently include a new identity or overwrite an exclusion.
        if pending!=payload.fingerprints:
            raise HTTPException(409,"Cambió el padrón. Recarga la página y revisa los trabajadores antes de habilitar.")
        if pending:
            decisions=dict(state.get("planner_roster_decisions") or {})
            motivo="Habilitación masiva de trabajadores pendientes desde el planificador"
            for eid,fp in pending.items():
                decisions[eid]={"action":"confirmar","motivo":motivo,"fingerprint":fp,"usuario":payload.usuario}
            candidate={**state,"planner_roster_decisions":decisions}
            try:save_sql_state(candidate,strict=True)
            except Exception as exc:raise HTTPException(503,"No se habilitó ningún trabajador: error al guardar el padrón.") from exc
            state.update(candidate)
            rrhh.store.add_audit(usuario=payload.usuario,rol="Administrador General",
                accion="Habilitó trabajadores del padrón operativo",
                entidad="Planificación horaria",
                detalle=f"{', '.join(sorted(locales))} · {len(pending)} trabajadores habilitados")
        updated=roster_snapshot(employees,rules,state)
        return {"ok":True,"cantidad":len(pending),"sucursales":{
            local:{"roster":[r for r in updated.values() if r["local"]==local],
                   "personal":sum(r["local"]==local and r["estado"]=="habilitado" for r in updated.values())}
            for local in sorted(locales)}}


class AutoRequest(BaseModel):
    start: str
    local: str
    minimos: dict[str, list[int]]
    incluir_pendientes: bool = True
    day_configs: dict[str, dict[str, Any]] | None = None


class AutoApply(AutoRequest):
    token: str
    confirmar: bool = False
    solo_configuracion: bool = False
    revisar_riesgos: bool = False
    usuario: str = "Administrador"


def _validated_minima(payload, config):
    if any(len(v)!=7 or any(type(n) is not int or n<0 or n>100 for n in v) for v in payload.minimos.values()):
        raise HTTPException(400,"Cada área debe tener siete mínimos enteros entre 0 y 100.")
    grouped={}
    for area,values in payload.minimos.items():
        label=label_for(area,config["areas"])
        if label not in config["areas"]:
            raise HTTPException(400,"Hay áreas no reconocidas en los mínimos.")
        grouped[label]=[max(a,b) for a,b in zip(grouped.get(label,[0]*7),values)]
    return {a:grouped.get(a,list(config["minimos"][a])) for a in config["areas"]}


def _prepare_auto_config(payload,state,rules,employees):
    config=_auto_config(payload.start,payload.local,state,rules,employees)
    minima=_validated_minima(payload,config)
    dates=week_dates(payload.start)
    try:
        day_configs=merge_configs(state,payload.local,dates,payload.day_configs,not_before=hoy_ar())
    except ValueError as exc:
        raise HTTPException(400,str(exc)) from exc
    scenario=with_configs(state,payload.local,day_configs)
    for i,d in enumerate(dates):
        if d<hoy_ar():
            for area,vals in minima.items():
                vals[i]=config["minimos"][area][i]
        if day_config(scenario,payload.local,d)["mode"]=="cerrado":
            for vals in minima.values():vals[i]=0
    return config,minima,day_configs,dates,scenario


def _overtime_history(dates):
    from app.routers.overtime_planning import local_path
    from app.overtime_planning import connect, entries, entries_sql
    first,last=dates[0]-timedelta(days=1),dates[-1]+timedelta(days=1)
    start,end=f"{first.year}-01-01",f"{last.year}-12-31"
    try:
        path=local_path(False)
        if path is not None:
            with connect(path) as db:
                return entries(db,start=start,end=end)
        return entries_sql(start=start,end=end)
    except Exception:
        return None


def _reinforcement(plan_view, employees, rules, scenario, dates, local, history):
    from app.planner_overtime_estimate import estimate, monthly_divisor
    from app.routers.overtime_planning import rate_for
    if not any(c["deficit_proyectado"] for c in plan_view["coverage"] if c["local"]==local):
        return None
    params=rrhh.get_labor_params_settings()
    try:weekly=float(params.get("horas_semanales_ref",48))
    except (TypeError,ValueError):weekly=48
    if not 0<weekly<=48:weekly=48
    # Always respect pending leaves in the reinforcement estimate, even in a what-if proposal.
    horizon=build_plan(employees,[dates[0]-timedelta(days=1),*dates,dates[-1]+timedelta(days=1)],rules,scenario,
                       rrhh._turno_base,rrhh._match_area_rule,include_pending=True)
    return estimate(plan_view,horizon,employees,local,history if not plan_view.get("extras_error") else None,
                    hoy_ar(),rate_for,weekly=weekly,divisor=monthly_divisor(params))


def _prepare_auto(payload,state=None,rules=None,employees=None,estimate_extras=True):
    state=rrhh.store.data if state is None else state
    rules=rrhh.get_branch_rules_settings() if rules is None else rules
    employees=rrhh.get_all_employees() if employees is None else employees
    config,minima,day_configs,dates,scenario=_prepare_auto_config(payload,state,rules,employees)
    raw_hours=rrhh.get_labor_params_settings().get("horas_semanales_ref",48)
    try: hours=float(raw_hours)
    except (TypeError,ValueError): hours=48
    if not 0<hours<=48: hours=48
    if "_planner_approved_overtime" not in scenario:
        scenario=with_approved_overtime(scenario,[dates[0]-timedelta(days=1),*dates,dates[-1]+timedelta(days=1)])
    proposal=weekly_proposal(employees,dates,rules,scenario,payload.local,minima,
                             rrhh._turno_base,rrhh._match_area_rule,
                             template_lookup=lambda e:lookup_worker_template(e.get("nombre","")),
                             include_pending=payload.incluir_pendientes,weekly_hours=hours,not_before=hoy_ar())
    for d in dates:
        if d>=hoy_ar() and holiday_events(d) and not day_config(scenario,payload.local,d)["configurado"]:
            proposal["advertencias"].append(f"{d.isoformat()}: fecha oficial especial sin modalidad guardada. Se mantiene horario habitual; verifica si la sucursal abre o cierra.")
    for sh in proposal["plan"]["shifts"]:
        if sh["local"]==payload.local and sh.get("conflicto_operativo"):
            proposal["advertencias"].append(f"{sh['nombre']} · {sh['fecha']}: {sh['conflicto_operativo']}")
    proposal["advertencias"]=sorted(set(proposal["advertencias"]))
    # Only selected local is shown, including already existing inbound transfers.
    p=proposal["plan"]
    view={**p,"shifts":[s for s in p["shifts"] if s["identificado"] and (s["local"]==payload.local or s["origen"]==payload.local)],
          "roster":[r for r in p["roster"] if r["local"]==payload.local],
          "extras_conflictos":[r for r in p["extras_conflictos"] if r["local"]==payload.local],
          "coverage":[c for c in p["coverage"] if c["local"]==payload.local],
          "pending":[s for s in p["pending"] if s["local"]==payload.local],
          "transfers":[s for s in p["transfers"] if s["local"]==payload.local or s["origen"]==payload.local]}
    reinforcement=None
    if estimate_extras and any(c["deficit_proyectado"] for c in view["coverage"]):
        final_scenario={**scenario,"planner_week_requirements":{**scenario.get("planner_week_requirements",{}),f"{config['start']}|{payload.local}":minima},
                        "planner_assignments":{**scenario.get("planner_assignments",{}),**proposal["assignments"]}}
        reinforcement=_reinforcement(view,employees,rules,final_scenario,dates,payload.local,_overtime_history(dates))
    # Recompute before save/PDF, reject stale previews if roster or availability changes.
    evidence={"local":payload.local,"start":config["start"],"minimos":minima,"day_configs":day_configs,"calendario_dias":p["calendario_dias"],"pendientes":payload.incluir_pendientes,
              "assignments":proposal["assignments"],"shifts":view["shifts"],"roster":view["roster"],"extras_conflictos":view["extras_conflictos"],"extras_error":view["extras_error"],"antes":proposal["antes"],
              "despues":proposal["despues"],"advertencias":proposal["advertencias"],"limites":proposal["limites"],"horas_extra_estimadas":reinforcement}
    token=hashlib.sha256(json.dumps(evidence,ensure_ascii=False,sort_keys=True,default=str).encode()).hexdigest()
    return {"local":payload.local,"start":config["start"],"minimos":minima,"day_configs":day_configs,"plan":view,
            "antes":proposal["antes"],"despues":proposal["despues"],"advertencias":proposal["advertencias"],
            "limites":proposal["limites"],"assignments":proposal["assignments"],"token":token,"horas_extra_estimadas":reinforcement}


@router.post("/auto/preview")
def preview_auto(payload:AutoRequest):
    result=_prepare_auto(payload)
    return {**{k:v for k,v in result.items() if k!="assignments"},"cantidad_propuestas":len(result["assignments"])}


@router.post("/auto/apply")
def apply_auto(payload:AutoApply):
    with _AUTO_LOCK:
        result=_prepare_auto(payload)
        if result["token"]!=payload.token:
            raise HTTPException(409,"La disponibilidad, los mínimos o los horarios cambiaron. Genera otra propuesta.")
        risks=bool(result["advertencias"] or any(r["deficit_minutos"] for r in result["despues"]))
        if risks and not payload.revisar_riesgos:
            raise HTTPException(400,"Hay déficits o advertencias. Confirma que revisaste los riesgos.")
        assignments=dict(rrhh.store.data.get("planner_assignments",{}))
        changes={} if payload.solo_configuracion else result["assignments"]
        if changes and result["plan"].get("extras_error"):
            raise HTTPException(503,result["plan"]["extras_error"])
        # Ignoring pending leave is a simulation only. Do not save work across
        # an existing pending request, even as an unconfirmed proposal.
        leaves=leave_by_worker(rrhh.store.data,True)
        for key,record in changes.items():
            day=date.fromisoformat(record["fecha"])
            if intervals(record["turno"]) and any(a<=day<=b for a,b,v in leaves.get(record["employee_id"],[])):
                raise HTTPException(409,"La propuesta cruza vacaciones o licencias reservadas. Genera con las solicitudes pendientes incluidas.")
            assignments[key]={**record,"turno":record["turno"].replace(" (propuesto)","") if payload.confirmar else record["turno"],"confirmado":bool(payload.confirmar and record["turno"]!="Sin asignar"),
                              "usuario":payload.usuario}
        requirements={**rrhh.store.data.get("planner_week_requirements",{}),
                      f"{result['start']}|{payload.local}":result["minimos"]}
        candidate={**with_configs(rrhh.store.data,payload.local,result["day_configs"]),"planner_assignments":assignments,"planner_week_requirements":requirements}
        from app.database import save_sql_state
        try:
            save_sql_state(candidate,strict=True)
        except Exception as exc:
            raise HTTPException(503,"No se pudo guardar la planificación en SQL. No se aplicaron cambios en memoria.") from exc
        rrhh.store.data.update(candidate)
        rrhh.store.log_audit(usuario=payload.usuario,modulo="Turnos & Feriados",
                             accion="Guardó solo calendario operativo y mínimos" if payload.solo_configuracion else "Guardó planificación semanal automática",
                             detalle=f"{payload.local} · {result['start']} · {len(changes)} propuestas · {'Solo configuración' if payload.solo_configuracion else 'Confirmadas' if payload.confirmar else 'Pendientes de validar'}.")
        rrhh.store.save()
        return {"ok":True,"cantidad":len(changes),"confirmado":bool(payload.confirmar and not payload.solo_configuracion),"start":result["start"]}


class AutoBatchRequest(BaseModel):
    items: list[AutoRequest] = Field(min_length=1,max_length=20)


class AutoBatchApply(AutoBatchRequest):
    token: str
    confirmar: bool = False
    solo_configuracion: bool = False
    revisar_riesgos: bool = False
    usuario: str = "Administrador"


def _batch_preview(payload):
    items=payload.items
    if len({x.local for x in items})!=len(items) or len({week_dates(x.start)[0] for x in items})!=1:
        raise HTTPException(400,"Selecciona sucursales únicas de la misma semana.")
    if len({x.incluir_pendientes for x in items})!=1:
        raise HTTPException(400,"Usa el mismo criterio de disponibilidad en todas las sucursales.")
    state=rrhh.store.data
    rules=rrhh.get_branch_rules_settings()
    employees=rrhh.get_all_employees()
    dates=week_dates(items[0].start)
    scenario=with_approved_overtime(state,[dates[0]-timedelta(days=1),*dates,dates[-1]+timedelta(days=1)])
    normalized=[]
    # Every branch sees the same operational calendar, including fixed transfers.
    for item in sorted(items,key=lambda x:x.local):
        _,mins,configs,_,_=_prepare_auto_config(item,state,rules,employees)
        scenario=with_configs(scenario,item.local,configs)
        scenario={**scenario,"planner_week_requirements":{**scenario.get("planner_week_requirements",{}),f"{dates[0].isoformat()}|{item.local}":mins}}
        normalized.append(AutoRequest(start=item.start,local=item.local,minimos=mins,day_configs=configs,incluir_pendientes=item.incluir_pendientes))
    results=[]
    assignments={}
    for item in normalized:
        r=_prepare_auto(item,scenario,rules,employees,estimate_extras=False)
        if assignments.keys() & r["assignments"].keys():
            raise HTTPException(409,"Un trabajador/día aparece en dos propuestas. Revisa el padrón antes de guardar.")
        assignments.update(r["assignments"])
        results.append(r)
    combined={**scenario,"planner_assignments":{**scenario.get("planner_assignments",{}),**assignments}}
    final=build_plan(employees,dates,rules,combined,rrhh._turno_base,rrhh._match_area_rule,include_pending=items[0].incluir_pendientes)
    history=_overtime_history(dates) if any(c["deficit_proyectado"] for c in final["coverage"] if c["local"] in {i.local for i in items}) else None
    for r in results:
        local=r["local"]
        r["despues"]=aggregate(final,local)
        r["plan"]={**final,"shifts":[s for s in final["shifts"] if s["identificado"] and (s["local"]==local or s["origen"]==local)],
                 "roster":[s for s in final["roster"] if s["local"]==local],
                 "coverage":[s for s in final["coverage"] if s["local"]==local],
                 "pending":[s for s in final["pending"] if s["local"]==local],
                 "extras_conflictos":[s for s in final["extras_conflictos"] if s["local"]==local],
                 "transfers":[s for s in final["transfers"] if s["local"]==local or s["origen"]==local]}
        r["horas_extra_estimadas"]=_reinforcement(r["plan"],employees,rules,combined,dates,local,history)
        r["advertencias"]=sorted(set(r["advertencias"]+[f"{s['nombre']} · {s['fecha']}: {s['conflicto_operativo']}" for s in r["plan"]["shifts"] if s.get("conflicto_operativo")]))
    token=hashlib.sha256(json.dumps(results,ensure_ascii=False,sort_keys=True,default=str).encode()).hexdigest()
    return {"start":dates[0].isoformat(),"results":results,"assignments":assignments,"token":token}


@router.post("/auto/batch/preview")
def preview_auto_batch(payload:AutoBatchRequest):
    batch=_batch_preview(payload)
    return {"start":batch["start"],"token":batch["token"],
            "cantidad_propuestas":len(batch["assignments"]),
            "sucursales":[{**{k:v for k,v in r.items() if k!="assignments"},"cantidad_propuestas":len(r["assignments"])} for r in batch["results"]]}


@router.post("/auto/batch/apply")
def apply_auto_batch(payload:AutoBatchApply):
    with _AUTO_LOCK:
        batch=_batch_preview(payload)
        if batch["token"]!=payload.token:
            raise HTTPException(409,"Cambió el padrón o los horarios. Genera nuevamente todas las sucursales.")
        if not payload.revisar_riesgos and any(r["advertencias"] or any(x["deficit_minutos"] for x in r["despues"]) for r in batch["results"]):
            raise HTTPException(400,"Revisa advertencias y déficits de todas las sucursales.")
        changes={} if payload.solo_configuracion else batch["assignments"]
        if changes and any(r["plan"].get("extras_error") for r in batch["results"]):
            raise HTTPException(503,"No se pudo validar el registro de horas extra.")
        state=rrhh.store.data
        assignments=dict(state.get("planner_assignments",{}))
        leaves=leave_by_worker(state,True)
        for key,record in changes.items():
            day=date.fromisoformat(record["fecha"])
            if intervals(record["turno"]) and any(a<=day<=b for a,b,_ in leaves.get(record["employee_id"],[])):
                raise HTTPException(409,"Una propuesta cruza vacaciones o licencias. No se guardó ninguna sucursal.")
            assignments[key]={**record,"turno":record["turno"].replace(" (propuesto)","") if payload.confirmar else record["turno"],
                              "confirmado":bool(payload.confirmar and record["turno"]!="Sin asignar"),"usuario":payload.usuario}
        candidate={**state,"planner_assignments":assignments,"planner_week_requirements":dict(state.get("planner_week_requirements",{}))}
        for r in batch["results"]:
            candidate=with_configs(candidate,r["local"],r["day_configs"])
            candidate["planner_week_requirements"][f"{r['start']}|{r['local']}"]=r["minimos"]
        from app.database import save_sql_state
        try:save_sql_state(candidate,strict=True)
        except Exception as exc:raise HTTPException(503,"No se guardó ninguna sucursal: error SQL.") from exc
        state.update(candidate)
        rrhh.store.log_audit(usuario=payload.usuario,modulo="Turnos & Feriados",accion="Guardó planificación multisucursal",
            detalle=f"{batch['start']} · {len(batch['results'])} sucursales · {len(changes)} propuestas · {'solo configuración' if payload.solo_configuracion else 'confirmadas' if payload.confirmar else 'pendientes'}")
        rrhh.store.save()
        return {"ok":True,"cantidad":len(changes),"sucursales":len(batch["results"]),"start":batch["start"]}


class Assignment(BaseModel):
    employee_id: str
    fecha: str
    turno: str
    confirmado: bool = True
    usuario: str = "Administrador"


@router.put("/assignment")
def update_assignment(payload: Assignment):
    d = parse_date(payload.fecha)
    emp = next((e for e in rrhh.get_all_employees() if e["id"] == payload.employee_id and e.get("estado_laboral")!="Desvinculado"), None)
    if not emp:
        raise HTTPException(404, "Trabajador no encontrado.")
    if not intervals(payload.turno) and payload.turno.strip().lower() not in ("descanso","franco"):
        raise HTTPException(400, "Indica el rango HH:MM-HH:MM, dos rangos para cortado/doble, o Descanso.")
    proposed_ranges=intervals(payload.turno)
    if proposed_ranges:
        rules=rrhh.get_branch_rules_settings()
        current=next((s for s in plan([d])["shifts"] if s["employee_id"]==payload.employee_id),None)
        if not current or not current["identificado"]:
            raise HTTPException(409,"Confirma el padrón del trabajador antes de asignar turnos.")
        if current["tipo"] in ("vacaciones","licencia","ausencia") or current.get("ausencia") or current.get("no_disponible"):
            raise HTTPException(409,"El trabajador no está disponible por vacaciones, licencia, ausencia o alta futura.")
        branch=current["local"]
        dc=day_config(rrhh.store.data,branch,d)
        if dc["mode"] in ("cerrado","medio_dia"):
            lo,hi=operating_window(rules,rrhh.store.data,branch,d,emp.get("unidad_negocio",""))
            if any(not lo<=a<b<=hi for a,b in proposed_ranges):
                raise HTTPException(400,"El horario está fuera de la apertura configurada. Corrige el día o registra Descanso.")
    overtime=with_approved_overtime(rrhh.store.data,[d])
    if overtime.get("_planner_overtime_error"):
        raise HTTPException(503,overtime["_planner_overtime_error"])
    for r in overtime["_planner_approved_overtime"]:
        if r.get("employee_id")==payload.employee_id and type(r.get("inicio")) is int and type(r.get("fin")) is int:
            if not proposed_ranges or not payload.confirmado or any(a<r["fin"] and r["inicio"]<b for a,b in proposed_ranges):
                raise HTTPException(409,"El cambio entra en conflicto con horas extra aprobadas. Revisa la solicitud antes de editar la jornada.")
    key = f"{d.isoformat()}|{payload.employee_id}"
    rrhh.store.data.setdefault("planner_assignments", {})[key] = payload.model_dump()
    rrhh.store.log_audit(usuario=payload.usuario, modulo="Turnos & Feriados", accion="Asignó horario", detalle=f"{payload.employee_id} · {d.isoformat()} · {payload.turno}")
    rrhh.store.save()
    return {"ok":True}


class Transfer(BaseModel):
    employee_id: str
    fecha: str
    destino: str
    seguro_revisado: bool = False
    riesgo_revisado: bool = False
    usuario: str = "Administrador"


def preview_transfer(payload: Transfer):
    d = parse_date(payload.fecha)
    emp = next((e for e in rrhh.get_all_employees() if e["id"]==payload.employee_id and e.get("estado_laboral")!="Desvinculado"),None)
    rules = rrhh.get_branch_rules_settings()
    if not emp:
        raise HTTPException(404,"Trabajador no encontrado.")
    dest = rules.get(payload.destino)
    if not dest or dest.get("razon_social") != emp.get("razon_social"):
        raise HTTPException(400,"Solo se permite traslado a una sucursal de la misma razón social.")
    scenario=with_approved_overtime(rrhh.store.data,[d])
    before = plan([d],state=scenario)
    current = next((s for s in before["shifts"] if s["employee_id"]==emp["id"]),None)
    if not current or current["tipo"]!="laboral" or not current["intervalos"] or not current["identificado"]:
        raise HTTPException(400,"El trabajador no tiene un turno laboral válido para trasladar ese día.")
    source = current["local"]
    if source==payload.destino:
        raise HTTPException(400,"El destino ya es la sucursal asignada.")
    if current.get("intervalos_extra_aprobados"):
        raise HTTPException(409,"Hay horas extra aprobadas para esta sucursal y fecha. Revisa la solicitud antes de trasladar al trabajador.")
    after=plan([d],state=scenario,extra_transfer=payload.model_dump())
    destination_shift=next((s for s in after["shifts"] if s["employee_id"]==emp["id"]),None)
    if not destination_shift or destination_shift.get("conflicto_operativo") or destination_shift["tipo"]!="laboral":
        raise HTTPException(400,"El destino no admite este turno en su calendario operativo. Revisa apertura y horario.")
    impact=transfer_impact(before,after,emp["id"],d.isoformat(),source,payload.destino)
    return {"employee":current,"origen":source,"destino":payload.destino,"impacto":impact,
            "empeora":any(r["empeora"] for r in impact),
            "seguro":"Revisar la cobertura ART/seguro de la sucursal de destino y registrar la confirmación administrativa."}


@router.post("/transfer/preview")
def check_transfer(payload: Transfer):
    return preview_transfer(payload)


@router.post("/transfer")
def apply_transfer(payload: Transfer):
    check = preview_transfer(payload)
    if not check["employee"]["confirmado"]:
        raise HTTPException(400,"Primero confirma el turno simulado antes de registrar el traslado.")
    if not payload.seguro_revisado:
        raise HTTPException(400,"Confirma la revisión administrativa del seguro antes de registrar el traslado.")
    if check["empeora"] and not payload.riesgo_revisado:
        raise HTTPException(400,"El traslado genera o agrava un déficit. Debes revisar y confirmar el riesgo.")
    key=f"{payload.fecha}|{payload.employee_id}"
    rrhh.store.data.setdefault("planner_transfers",{})[key]=payload.model_dump()
    rrhh.store.log_audit(usuario=payload.usuario,modulo="Turnos & Feriados",accion="Registró traslado temporal",detalle=f"{payload.employee_id} · {payload.fecha}: {check['origen']} → {payload.destino}")
    rrhh.store.save()
    return {"ok":True,**check}


@router.delete("/transfer/{employee_id}/{fecha}")
def remove_transfer(employee_id:str,fecha:str):
    parse_date(fecha)
    if rrhh.store.data.setdefault("planner_transfers",{}).pop(f"{fecha}|{employee_id}",None) is None:
        raise HTTPException(404,"Traslado no encontrado.")
    rrhh.store.log_audit(modulo="Turnos & Feriados",accion="Retiró traslado",detalle=f"{employee_id} · {fecha}")
    rrhh.store.save()
    return {"ok":True}


# Automatic vacations are separate from weekly shift proposals, but use the same
# operational rules, SQL state, lock and availability calculations.
class VacationPlanInput(BaseModel):
    periodo_vacacional: int = Field(ge=1900, le=2099)
    inicio: str
    fin: str
    local: str = "Todas"
    razon_social: str = "Todas"
    unidad: str = "Todas"
    cobertura: str = "proyectada"
    completa: bool = True
    acuerdo_fraccionamiento: bool = False
    acuerdo_fuera_periodo: bool = False


class VacationPlanApply(VacationPlanInput):
    token: str
    employee_ids: list[str] = Field(min_length=1, max_length=500)
    revisar: bool = False
    usuario: str = "Administrador"
    rol: str = "Gerente de Recursos Humanos"


class VacationPlanPDF(VacationPlanInput):
    token: str
    anonymize: bool = False


def _vacation_holidays(a, b):
    from app.lct import feriados_argentina
    result = {}
    for year in range((a-timedelta(days=7)).year,(b+timedelta(days=7)).year+1):
        result.update(feriados_argentina(year))
    return result


def _prepare_vacation_plan(payload, state=None):
    from app.vacation_planner import plan_vacations
    a,b=parse_date(payload.inicio),parse_date(payload.fin)
    today=hoy_ar()
    year=payload.periodo_vacacional
    if a>b or (b-a).days>365:
        raise HTTPException(422,"El intervalo debe tener entre 1 y 366 días.")
    if a<today+timedelta(days=30):
        raise HTTPException(422,"El inicio debe permitir al menos 30 días de preaviso desde hoy.")
    if a<date(year,1,1) or b>date(year+1,12,31):
        raise HTTPException(422,"El intervalo debe corresponder al año de derecho o al siguiente.")
    if (a<date(year,10,1) or b>date(year+1,4,30)) and not payload.acuerdo_fuera_periodo:
        raise HTTPException(422,"Fuera de octubre–abril: requiere acuerdo mutuo o autorización verificada.")
    if payload.cobertura not in ("confirmada","proyectada"):
        raise HTTPException(422,"Selecciona cobertura confirmada o proyectada.")
    rules=rrhh.get_branch_rules_settings()
    if payload.local!="Todas" and payload.local not in rules:
        raise HTTPException(422,"Sucursal inválida.")
    if payload.razon_social!="Todas" and payload.razon_social not in {r.get("razon_social") for r in rules.values()}:
        raise HTTPException(422,"Razón social inválida.")
    scenario=with_approved_overtime(rrhh.store.data if state is None else state,[a-timedelta(days=7),b+timedelta(days=7)])
    if scenario.get("_planner_overtime_error"):
        raise HTTPException(503,scenario["_planner_overtime_error"])
    return plan_vacations(rrhh.get_all_employees(),rules,scenario,
        year=year,start=a,end=b,today=today,local=payload.local,razon_social=payload.razon_social,unidad=payload.unidad,
        coverage=payload.cobertura,complete=payload.completa,allow_split=payload.acuerdo_fraccionamiento,
        holidays=_vacation_holidays(a,b),base_shift=rrhh._turno_base,area_matches=rrhh._match_area_rule,
        template_lookup=lambda e:lookup_worker_template(e.get("nombre","")))


@router.post("/vacation-plan/preview")
def preview_vacation_plan(payload:VacationPlanInput):
    from copy import deepcopy
    return _prepare_vacation_plan(payload,deepcopy(rrhh.store.data))


@router.post("/vacation-plan/apply")
def apply_vacation_plan(payload:VacationPlanApply):
    from app.database import save_sql_state
    from app.lct import ahora_ar_str
    from copy import deepcopy
    from uuid import uuid4
    if not payload.revisar:
        raise HTTPException(422,"Confirma la revisión de los saldos, cobertura y acuerdos antes de guardar.")
    with _AUTO_LOCK:
        original=deepcopy(rrhh.store.data)
        result=_prepare_vacation_plan(payload,original)
        if result["token"]!=payload.token:
            raise HTTPException(409,"Cambió la disponibilidad, el saldo o los mínimos. Genera otra propuesta.")
        from app.vacation_planner import build_pending_batch
        batch=f"VP-{uuid4().hex[:12].upper()}"
        try:
            new=build_pending_batch(result,payload.employee_ids,batch,ahora_ar_str(),
                                    lambda:f"VAC-{uuid4().hex[:14].upper()}",
                                    split=payload.acuerdo_fraccionamiento,outside=payload.acuerdo_fuera_periodo,
                                    complete=payload.completa,coverage=payload.cobertura)
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc
        # A subset can only free additional capacity. Save all chosen tramos together,
        # with one SQL transaction; never approve automatically or alter older requests.
        candidate={**original,"vacations":new+original.get("vacations",[])}
        if rrhh.store.data!=original:
            raise HTTPException(409,"Otro cambio modificó el estado; vuelve a generar.")
        try:save_sql_state(candidate,strict=True)
        except Exception as exc:
            raise HTTPException(503,"No se pudo persistir el lote en SQL; no se aplicó en memoria.") from exc
        rrhh.store.data.update(candidate)
        rrhh.store.add_audit(usuario=payload.usuario,rol=payload.rol,accion="PROPUESTA_AUTOMATICA_VACACIONES",
                             entidad=batch,detalle=f"{len(new)} tramos pendientes · {sum(r['dias'] for r in new)} días · derecho {payload.periodo_vacacional}.")
        return {"ok":True,"lote":batch,"cantidad":len(new),"dias":sum(r["dias"] for r in new),"estado":"Pendiente"}


def recheck_auto_vacation(item):
    from app.vacation_planner import validate_saved_vacation
    a,b=parse_date(item["inicio"]),parse_date(item["fin"])
    try:
        scenario=with_approved_overtime(rrhh.store.data,[a-timedelta(days=7),b+timedelta(days=7)])
        if scenario.get("_planner_overtime_error"): raise ValueError(scenario["_planner_overtime_error"])
        validate_saved_vacation(rrhh.get_all_employees(),rrhh.get_branch_rules_settings(),scenario,item,hoy_ar(),
            _vacation_holidays(a,b),rrhh._turno_base,rrhh._match_area_rule,
            lambda e:lookup_worker_template(e.get("nombre","")))
    except ValueError as exc:
        raise HTTPException(409,str(exc)) from exc


@router.post("/vacation-plan/pdf")
def export_vacation_plan(payload:VacationPlanPDF):
    from fpdf import FPDF
    from copy import deepcopy
    result=_prepare_vacation_plan(payload,deepcopy(rrhh.store.data))
    if result["token"]!=payload.token:
        raise HTTPException(409,"La propuesta cambió. Vuelve a generar antes de exportar.")
    pdf=FPDF(orientation="L",unit="mm",format="A4")
    pdf.set_auto_page_break(True,margin=10)
    pdf.add_page()
    def clean(v):return str(v or "").encode("latin-1","replace").decode("latin-1")
    def line(txt,size=10,bold=False):
        pdf.set_font("Helvetica","B" if bold else "",size)
        pdf.multi_cell(0,5,clean(txt),new_x="LMARGIN",new_y="NEXT")
    line("EL LUCHADOR | Propuesta de vacaciones (NO APROBADA)",15,True)
    line(f"Derecho {result['periodo_vacacional']} · {result['inicio']} al {result['fin']} · cobertura {result['cobertura']}")
    line("Mínimos completos" if payload.completa else "No agrava déficits existentes; revisar brechas antes de otorgar.")
    line(f"{len(result['propuestas'])} tramos · {result['dias_propuestos']} días · {len(result['sin_programar'])} trabajadores pendientes de revisión")
    for branch in sorted({r["local"] for r in result["propuestas"]}):
        pdf.ln(2);line(branch,12,True)
        for r in result["propuestas"]:
            name=r["employee_id"] if payload.anonymize else r["nombre"]
            line(f"{name} | {r['area']} | {r['inicio']} a {r['fin']} | {r['dias']} días"+(" | fraccionado" if r["fraccionado"] else ""))
    pdf.ln(3);line("Sin programar / requiere revisión",12,True)
    for r in result["sin_programar"]:
        name=r["employee_id"] if payload.anonymize else r["nombre"]
        line(f"{name} | {r['local']} | {r['motivo']}",9)
    pdf.ln(2);line("Brechas proyectadas (horas-persona faltantes, antes / después)",12,True)
    for r in result["cobertura_areas"]:
        line(f"{r['local']} | {r['area']} | {r['deficit_proyectado_antes']/60:.1f} / {r['deficit_proyectado_despues']/60:.1f} h",9)
    line("No notifica al trabajador, no certifica cumplimiento legal ni autoriza vacaciones.",9)
    return Response(bytes(pdf.output()),media_type="application/pdf",headers={"Content-Disposition":f'attachment; filename="Vacaciones_propuesta_{payload.periodo_vacacional}.pdf"'})


@router.get("/vacations")
def vacation_calendar(month: str):
    try:
        first=date.fromisoformat(month+"-01")
    except ValueError:
        raise HTTPException(400,"Mes inválido (AAAA-MM).")
    dates=[first+timedelta(days=i) for i in range(monthrange(first.year,first.month)[1])]
    state=with_approved_overtime(rrhh.store.data,dates)
    data=plan(dates,state=state,include_pending=False)
    projected=plan(dates,state=state)
    approved=[s for s in data["shifts"] if s["tipo"]=="vacaciones"]
    proposed=[s for s in projected["shifts"] if s.get("solicitud_pendiente")]
    baseline_state={**state,"vacations":[],"planner_absences":{},"employee_requests":[r for r in state.get("employee_requests",[]) if r.get("tipo")!="Solicitud de Feriado"]}
    baseline=plan(dates,state=baseline_state,include_pending=False)
    k=lambda x:(x["fecha"],x["local"],x["area"],x["inicio"],x["fin"])
    by_key={k(x):x for x in baseline["coverage"]}
    # Dated absence/leave records already participate in build_plan; never synthesize dates
    # from monthly historical aggregates. Vacation wins if an old duplicate exists.
    absences = [s for s in data["shifts"] if s["tipo"] in ("ausencia", "licencia") or
                (s.get("ausencia") and s["tipo"] != "vacaciones")]
    conflicts=[]
    for c in projected["coverage"]:
        prior=by_key.get(k(c))
        if prior and (c["deficit_proyectado"]>prior["deficit_proyectado"] or c["deficit_confirmado"]>prior["deficit_confirmado"]):
            if any(v["fecha"]==c["fecha"] and v["local"]==c["local"] and v.get("area_cobertura")==c["area"] for v in approved+proposed+absences):
                conflicts.append({**c,"antes_confirmados":prior["confirmados"],"antes_proyectados":prior["proyectados"]})

    return {"dates":[d.isoformat() for d in dates],"aprobadas":approved,"pendientes":proposed,"ausencias":absences,"conflictos":conflicts,"extras_error":state.get("_planner_overtime_error")}


@router.get("/pdf")
def export_pdf(start: str, razon_social: str|None=None, local:str|None=None, areas:str|None=None, employee_id:str|None=None, incluir_vacaciones:bool=False):
    p=plan(week_dates(start))
    return render_week_pdf(p,razon_social,local,areas,employee_id,incluir_vacaciones)


@router.post("/auto/pdf")
def export_auto_pdf(payload:AutoApply):
    result=_prepare_auto(payload)
    if result["token"]!=payload.token:
        raise HTTPException(409,"La propuesta cambió. Genera nuevamente antes de exportar.")
    return render_week_pdf(result["plan"],local=payload.local,incluir_vacaciones=True,
                           preview=True,summary=result["despues"],warnings=result["advertencias"])


def render_week_pdf(p,razon_social=None,local=None,areas=None,employee_id=None,incluir_vacaciones=False,
                    preview=False,summary=None,warnings=None):
    from fpdf import FPDF
    selected=set(areas.split("|")) if areas else set()
    rows=defaultdict(dict)
    for s in p["shifts"]:
        if razon_social and razon_social!="Todas" and s["razon_social"]!=razon_social:continue
        if not employee_id and local and local!="Todas" and s["local"]!=local:continue
        if employee_id and s["employee_id"]!=employee_id:continue
        if not employee_id and selected and s["area"] not in selected:continue
        rows[(s["employee_id"],s["nombre"],s["origen"],s["area"])][s["fecha"]]=s
    if not rows and not preview:
        raise HTTPException(404,"No hay horarios para los filtros seleccionados.")
    pdf=FPDF(orientation="L",format="A4")
    pdf.set_auto_page_break(True,margin=12)
    pdf.set_margins(10,10,10)
    clean=lambda x:str(x).replace("–","-").replace("—","-").replace("→",">").encode("latin-1","replace").decode("latin-1")
    def header():
        pdf.add_page()
        pdf.set_font("Helvetica","B",17)
        pdf.set_text_color(23,49,74)
        pdf.cell(0,10,"EL LUCHADOR | "+("Propuesta semanal (NO CONFIRMADA)" if preview else "Horario semanal"),new_x="LMARGIN",new_y="NEXT")
        pdf.set_font("Helvetica","",10)
        pdf.cell(0,7,clean(f"{p['dates'][0]} al {p['dates'][-1]} | {razon_social or 'Todas'} / {local or 'Todas'}"),new_x="LMARGIN",new_y="NEXT")
        pdf.multi_cell(0,5,"Simulado = turno pendiente de validar; no representa cobertura confirmada. Vacaciones pendientes: escenario de disponibilidad.",new_x="LMARGIN",new_y="NEXT")
        # Resumen explícito de Feriados y Personal en Vacaciones/Licencias de la semana
        week_holidays=[]
        for d in p["dates"]:
            for ev in p.get("calendario_dias",{}).get(d,{}).get("feriados",[]):
                week_holidays.append(f"{date.fromisoformat(d).strftime('%d/%m')}: {ev.get('nombre','Feriado')} ({ev.get('tipo','feriado')})")
        week_vacs=defaultdict(list)
        for (_,v_name,v_branch,_),v_rec in rows.items():
            for d in p["dates"]:
                s_item=v_rec.get(d)
                if s_item and s_item.get("tipo") in ("vacaciones","licencia"):
                    week_vacs[f"{v_name} ({v_branch})"].append(date.fromisoformat(d).strftime("%d/%m"))
        pdf.set_font("Helvetica","",8.5)
        pdf.set_text_color(71,85,105)
        hol_txt=" | ".join(week_holidays) if week_holidays else "Sin feriados nacionales en esta semana."
        vac_txt=" | ".join(f"{k}: {', '.join(v)}" for k,v in sorted(week_vacs.items())) if week_vacs else "Sin personal en vacaciones o licencias en el filtro seleccionado."
        pdf.multi_cell(0,4.5,clean(f"Feriados de la semana: {hol_txt}"),new_x="LMARGIN",new_y="NEXT")
        pdf.multi_cell(0,4.5,clean(f"Vacaciones / Licencias: {vac_txt}"),new_x="LMARGIN",new_y="NEXT")
        pdf.ln(1)
        pdf.set_fill_color(23,49,74);pdf.set_text_color(255);pdf.set_font("Helvetica","B",9)
        pdf.cell(53,9,"Trabajador / Area",border=1,fill=True)
        for d in p["dates"]:
            events=p.get("calendario_dias",{}).get(d,{}).get("feriados",[])
            marker=" Feriado" if any(e["tipo"]=="feriado" for e in events) else " No lab." if events else ""
            pdf.cell(32,9,clean(date.fromisoformat(d).strftime("%d/%m")+marker),border=1,fill=True)
        pdf.ln();pdf.set_text_color(30,41,59)
    header()
    for (_,name,branch,area), rec in sorted(rows.items(),key=lambda x:(x[0][2],x[0][3],x[0][1])):
        height=max(29, 28+8*max((len(s.get("intervalos_extra_aprobados",[])) for s in rec.values()),default=0))
        if pdf.get_y()+height>pdf.h-12:header()
        y=pdf.get_y(); x=10
        pdf.set_font("Helvetica","B",8)
        pdf.rect(x,y,53,height)
        pdf.set_xy(x+1,y+2);pdf.multi_cell(51,4,clean(f"{name}\n{branch}\n{area}"))
        x+=53
        for d in p["dates"]:
            s=rec.get(d)
            pdf.set_draw_color(180,190,200);pdf.rect(x,y,32,height)
            label="—"
            if s:
                if s["tipo"]=="laboral":
                    label="\n".join([*(f"{hhmm(a)}-{hhmm(b)}" for a,b in s["intervalos"]),s["clase"],"Simulado" if not s["confirmado"] else "",s["local"] if s["traslado"] else "",*[f"HE {hhmm(a)}-{hhmm(b)}" for a,b in s.get("intervalos_extra_aprobados",[])] ]).strip()
                elif s["tipo"] in ("vacaciones","licencia"):
                    label=(("Solicitud pendiente" if s.get("solicitud_pendiente") else (s.get("vacacion") or "Licencia")) if incluir_vacaciones else "No asignado")
                else:label=s["turno"] if s["tipo"] in ("descanso","pendiente") else (s.get("ausencia") or s["tipo"].capitalize())
                if s.get("conflicto_operativo"):label="Revisar turno / apertura"
                elif s.get("dia_modo")=="cerrado" and s["tipo"]=="descanso":label="Sucursal cerrada"
            pdf.set_font("Helvetica","",8)
            pdf.set_xy(x+1,y+2);pdf.multi_cell(30,4,clean(label))
            x+=32
        pdf.set_xy(10,y+height)
    if preview and summary is not None:
        pdf.add_page()
        pdf.set_font("Helvetica","B",14)
        pdf.cell(0,10,"Cobertura proyectada por area y dia",new_x="LMARGIN",new_y="NEXT")
        pdf.set_font("Helvetica","",9)
        pdf.multi_cell(0,6,"Horas-persona faltantes; el pico indica cuantas personas adicionales se necesitan simultaneamente.",new_x="LMARGIN",new_y="NEXT")
        for row in summary:
            if not row["deficit_minutos"]:continue
            spans=", ".join(f"{hhmm(x['inicio'])}-{hhmm(x['fin'])}: {x['faltan']}" for x in row["franjas_criticas"])
            pdf.multi_cell(0,5,clean(f"{row['fecha']} | {row['area']} | {row['deficit_minutos']/60:.1f} h-persona | Pico {row['pico_deficit']} | {spans}"),new_x="LMARGIN",new_y="NEXT")
        if not any(r["deficit_minutos"] for r in summary):
            pdf.cell(0,6,"Sin deficit proyectado frente a los minimos indicados.",new_x="LMARGIN",new_y="NEXT")
        for warning in warnings or []:
            pdf.multi_cell(0,5,clean(warning),new_x="LMARGIN",new_y="NEXT")
    return Response(bytes(pdf.output()),media_type="application/pdf",headers={"Content-Disposition":f'attachment; filename="Horario_{p["dates"][0]}.pdf"'})


class SiteExpirationPayload(BaseModel):
    local: str
    control: str
    fecha_vencimiento: str  # YYYY-MM-DD o YYYY-MM
    observacion: str = ""
    usuario: str = "Administrador"


@router.get("/site-expirations")
def site_expirations():
    return {"items": rrhh.store.data.get("site_expirations", [])}


@router.post("/site-expirations")
def create_site_expiration(payload: SiteExpirationPayload):
    import uuid

    items = rrhh.store.data.setdefault("site_expirations", [])
    item = {
        "id": f"SEDE-{str(uuid.uuid4())[:6].upper()}",
        "local": payload.local.strip(),
        "control": payload.control.strip(),
        "fecha_vencimiento": payload.fecha_vencimiento.strip(),
        "observacion": payload.observacion.strip(),
    }
    items.append(item)
    rrhh.store.log_audit(
        usuario=payload.usuario,
        modulo="Monitor Gerencial",
        accion="Registró vencimiento de sede",
        detalle=f"{item['control']} · {item['local']} · vence {item['fecha_vencimiento']}",
    )
    rrhh.store.save()
    return {"ok": True, "item": item}


@router.delete("/site-expirations/{item_id}")
def delete_site_expiration(item_id: str, usuario: str = "Administrador"):
    items = rrhh.store.data.setdefault("site_expirations", [])
    before = len(items)
    rrhh.store.data["site_expirations"] = [x for x in items if x.get("id") != item_id]
    if len(rrhh.store.data["site_expirations"]) == before:
        raise HTTPException(404, "Vencimiento de sede no encontrado.")
    rrhh.store.log_audit(
        usuario=usuario,
        modulo="Monitor Gerencial",
        accion="Eliminó vencimiento de sede",
        detalle=f"ID {item_id}",
    )
    rrhh.store.save()
    return {"ok": True}


class ConfirmBranchPayload(BaseModel):
    local: str
    start: str
    usuario: str = "Administrador"


class OvertimeTicketItem(BaseModel):
    employee_id: str
    fecha: str
    horas: float
    recargo_pct: int = 50
    justificacion: str = "Refuerzo de planificación semanal (feriado / alta demanda)"


class OvertimeTicketBatch(BaseModel):
    items: list[OvertimeTicketItem]
    usuario: str = "Administrador"


@router.post("/overtime-tickets")
def create_overtime_tickets_from_planner(payload: OvertimeTicketBatch):
    """Genera tickets de Horas Extra en estado Pendiente directamente desde la planificación semanal."""
    from app.database import Base, HoraExtraSQL, SessionLocal, engine

    Base.metadata.create_all(bind=engine)
    emps_by_id = {e["id"]: e for e in rrhh.get_all_employees()}
    horas_base = float(rrhh.get_labor_params_settings().get("horas_mensuales_base") or 200.0)
    created: list[dict[str, Any]] = []
    db = SessionLocal()
    try:
        for it in payload.items:
            emp = emps_by_id.get(it.employee_id)
            if not emp or it.horas <= 0:
                continue
            mensual = float(emp.get("mensual_ars") or 0.0)
            vh = round(mensual / horas_base, 2) if mensual > 0 else 0.0
            vhe = round(vh * (1.0 + it.recargo_pct / 100.0), 2)
            costo = round(vhe * it.horas, 2)
            row = HoraExtraSQL(
                employee_id=emp["id"],
                nombre=emp["nombre"],
                razon_social=emp.get("razon_social", ""),
                local=emp.get("local", ""),
                unidad_negocio=emp.get("unidad_negocio", ""),
                fecha=it.fecha,
                mes=it.fecha[:7],
                horas=it.horas,
                recargo_pct=it.recargo_pct,
                valor_hora_base=vh,
                valor_hora_extra=vhe,
                costo_total_ars=costo,
                justificacion=it.justificacion,
                estado="Pendiente",
            )
            db.add(row)
            db.flush()
            created.append({"id": row.id, "employee_id": emp["id"], "nombre": emp["nombre"], "fecha": it.fecha, "horas": it.horas, "costo_total_ars": costo})
        db.commit()
    finally:
        db.close()

    if created:
        rrhh.store.log_audit(
            usuario=payload.usuario,
            modulo="Turnos & Feriados",
            accion="Generó tickets de Horas Extra desde planificación",
            detalle=f"{len(created)} ticket(s) creados en estado Pendiente.",
        )
        rrhh.store.save()
    return {"ok": True, "created_count": len(created), "items": created}


@router.post("/confirm-branch")
def confirm_branch_week(payload: ConfirmBranchPayload):
    """Confirma en lote todos los turnos simulados de una sucursal para la semana indicada."""
    dates = week_dates(payload.start)
    p = plan(dates)
    assignments = rrhh.store.data.setdefault("planner_assignments", {})
    confirmed_count = 0
    for s in p["shifts"]:
        if s["local"] != payload.local or not s["identificado"] or s["tipo"] != "laboral" or s["confirmado"] or s.get("auto_generado") or s.get("ausencia"):
            continue
        key = f"{s['fecha']}|{s['employee_id']}"
        assignments[key] = {
            "employee_id": s["employee_id"],
            "fecha": s["fecha"],
            "turno": s["turno"],
            "confirmado": True,
            "usuario": payload.usuario,
        }
        confirmed_count += 1
    rrhh.store.log_audit(
        usuario=payload.usuario,
        modulo="Turnos & Feriados",
        accion="Confirmó horarios semanales en lote",
        detalle=f"Sucursal {payload.local} · semana {dates[0].isoformat()} · {confirmed_count} turnos confirmados.",
    )
    rrhh.store.save()
    return {"ok": True, "confirmed_count": confirmed_count}


@router.get("/cleaning")
def get_cleaning(start:str, incluir_simulados:bool=True, feriados_cerrados:bool=True, manana:str="08:00", tarde:str="14:00"):
    from app.cleaning import cleaning_week
    from app.planner_engine import mins
    try:a,b=mins(manana),mins(tarde)
    except (TypeError,ValueError):raise HTTPException(400,"Horario de limpieza inválido.")
    if a>=b or b>=1440:raise HTTPException(400,"El turno de mañana debe ser anterior al de tarde.")
    p=plan(week_dates(start))
    return {"dates":p["dates"],"sheets":cleaning_week(p,allow_simulated=incluir_simulados,close_holidays=feriados_cerrados,morning=a,afternoon=b)}


@router.get("/cleaning/pdf")
def export_cleaning(start:str, local:str|None=None, razon_social:str|None=None, tipo:str|None=None, incluir_simulados:bool=True, feriados_cerrados:bool=True, manana:str="08:00", tarde:str="14:00"):
    from fpdf import FPDF
    result=get_cleaning(start,incluir_simulados,feriados_cerrados,manana,tarde)
    pdf=FPDF(orientation="L",format="A4");pdf.set_margins(10,10,10);pdf.set_auto_page_break(False)
    clean=lambda x:str(x).encode("latin-1","replace").decode("latin-1")
    names=["Lunes","Martes","Miércoles","Jueves","Viernes","Sábado","Domingo"]
    added=0
    for sheet in result["sheets"]:
        if local and local!="Todas" and sheet["local"]!=local:continue
        if razon_social and razon_social!="Todas" and sheet["razon_social"]!=razon_social:continue
        if tipo and tipo!="Todas" and sheet["key"]!=tipo:continue
        pdf.add_page();added+=1
        pdf.set_font("Helvetica","B",20);pdf.set_fill_color(18,38,60);pdf.set_text_color(255)
        pdf.cell(277,14,clean("EL LUCHADOR | "+sheet["nombre"].upper()),fill=True,new_x="LMARGIN",new_y="NEXT")
        pdf.set_text_color(30,41,59);pdf.set_font("Helvetica","B",13)
        pdf.cell(277,10,clean(f"{sheet['local']}  |  {sheet['razon_social']}"),new_x="LMARGIN",new_y="NEXT")
        pdf.set_font("Helvetica","",11)
        pdf.cell(277,8,clean(f"Semana: {result['dates'][0]} al {result['dates'][-1]}"),new_x="LMARGIN",new_y="NEXT")
        if not sheet.get("aplica",True):
            pdf.set_font("Helvetica","B",13)
            pdf.multi_cell(277,8,clean(sheet.get("mensaje") or "Área no registrada en esta sucursal."))
            continue
        pdf.set_fill_color(225,232,239);pdf.set_draw_color(75,85,99);pdf.set_font("Helvetica","B",10)
        widths=[16,29,22,48,46,22,48,46]
        for w,head in zip(widths,["Fecha","Día","Mañana","Empleado","Firma","Tarde","Empleado","Firma"]):
            pdf.cell(w,11,clean(head),border=1,align="C",fill=True)
        pdf.ln()
        for i,row in enumerate(sheet["rows"]):
            y=pdf.get_y();h=17;pdf.set_font("Helvetica","",10)
            pdf.cell(widths[0],h,row["fecha"][8:]+"/"+row["fecha"][5:7],border=1,align="C")
            pdf.cell(widths[1],h,clean(names[i]),border=1)
            for slot in ("manana","tarde"):
                c=row[slot]
                if c["estado"] in ("Feriado","Cerrado"):
                    pdf.set_fill_color(235,235,235);pdf.cell(116,h,c["estado"].upper(),border=1,align="C",fill=True)
                else:
                    pdf.cell(22,h,hhmm(c["hora"]),border=1,align="C")
                    x=pdf.get_x();pdf.rect(x,y,48,h);pdf.set_xy(x+1,y+2)
                    pdf.multi_cell(46,4,clean((c["nombre"] or "Pendiente")+("\nPROPUESTA" if c["simulado"] else "")))
                    pdf.set_xy(x+48,y);pdf.cell(46,h,"",border=1)
            pdf.set_xy(10,y+h)
        pdf.ln(4);pdf.set_font("Helvetica","",9)
        pdf.multi_cell(277,4,"Firmar una vez realizada la limpieza. Pendiente: no hay responsable disponible. PROPUESTA: turno sin confirmar; validar presencia antes de usar.")
    if not added:raise HTTPException(404,"No hay planillas para esa selección.")
    return Response(bytes(pdf.output()),media_type="application/pdf",headers={"Content-Disposition":f'attachment; filename="Limpieza_{result["dates"][0]}.pdf"'})
