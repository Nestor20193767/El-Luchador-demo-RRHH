"""Generate weekly cleaning duties from SQL-backed planner shifts, without changing shifts."""
from collections import Counter
from datetime import date
from hashlib import sha256

from app.planner_engine import opening_window
from app.lct import feriados_argentina, norm

TASKS=[
    {"key":"camara_carne","nombre":"Cámara de carnicería","area":"Carnicería"},
    {"key":"camara_verdura","nombre":"Cámara de verdulería","area":"Verdulería"},
    {"key":"bano","nombre":"Servicios higiénicos","area":None},
    {"key":"salon","nombre":"Salón","area":None},
]
# In a small crew, common hygiene has priority over other tasks; restricted
# tasks can only be matched to their own departments.
PRIORITY=("bano","camara_carne","camara_verdura","salon")


def _matches(area, unit):
    return norm(area)==norm(unit) or norm(area) in norm(unit)


def _area_exists(task, rule, roster):
    if not task["area"]:
        return True
    area=task["area"]
    # Respect both branch configuration and real personnel (including staff
    # temporarily absent). An empty shift at a particular hour is not proof
    # that a department does not exist.
    return (any(_matches(area,a) and n>0 for a,n in (rule.get("minimos_area") or {}).items()
                if isinstance(n,(int,float)))
            or any(_matches(area,s.get("area")) for s in roster))


def _assign(candidates):
    """Priority-aware maximum-cardinality matching, with ordered candidates.

    Reassign a higher-priority task only if it can keep a different worker.
    One employee can never receive two simultaneous duties.
    """
    selected={}
    worker_task={}
    def match(key,seen):
        options=candidates.get(key,[])
        # Prefer a free worker before moving an existing duty.
        for e in options:
            eid=e["employee_id"]
            if eid in seen or eid in worker_task:continue
            seen.add(eid)
            selected[key]=e;worker_task[eid]=key
            return True
        for e in options:
            eid=e["employee_id"]
            if eid in seen:continue
            seen.add(eid)
            old=worker_task.get(eid)
            if old is None or match(old,seen):
                selected[key]=e;worker_task[eid]=key
                return True
        return False
    for key in PRIORITY:
        match(key,set())
    return selected


def cleaning_week(weekly:dict, *, allow_simulated=False, close_holidays=True, morning=480, afternoon=840):
    result=[]
    holidays={}
    for iso in weekly["dates"]:
        holidays.update(feriados_argentina(date.fromisoformat(iso).year))
    for branch,rule in weekly["rules"].items():
        counts=Counter()
        task_counts=Counter()
        branch_shifts=[s for s in weekly["shifts"] if s.get("local")==branch]
        # Shifts also include vacations, rest and transfers out; use the base
        # roster to detect departments even if none is working that day.
        roster=[s for s in weekly["shifts"] if (s.get("origen")==branch or s.get("local")==branch)
                and s.get("identificado") and s.get("razon_social")==rule.get("razon_social")]
        by_task={}
        for task in TASKS:
            exists=_area_exists(task,rule,roster)
            eligible={s["employee_id"] for s in roster
                      if not task["area"] or _matches(task["area"],s.get("area"))}
            message=None if exists else f"La sucursal {branch} no cuenta con {task['area'].lower()} según el padrón y configuración actuales."
            by_task[task["key"]]={**task,"local":branch,"razon_social":rule.get("razon_social",""),
                                    "aplica":exists,"mensaje":message,"personal_elegible":len(eligible),"rows":[]}
        for iso in weekly["dates"]:
            d=date.fromisoformat(iso)
            records={t["key"]:{"fecha":iso,"manana":None,"tarde":None} for t in TASKS}
            day_shifts=[s for s in branch_shifts if s["fecha"]==iso and s["tipo"]=="laboral"
                        and s.get("identificado") and not s.get("ausencia") and not s.get("no_disponible")
                        and s.get("razon_social")==rule.get("razon_social")]
            for shift,instant in (("manana",morning),("tarde",afternoon)):
                statuses={}
                candidates={}
                for task in TASKS:
                    key=task["key"]
                    status=reason=None
                    if not by_task[key]["aplica"]:
                        status,reason="No aplica",by_task[key]["mensaje"]
                    elif close_holidays and iso in holidays:
                        status,reason="Feriado","Feriado configurado como cerrado."
                    else:
                        a,b=opening_window(rule,d,task["area"] or "")
                        if not a<=instant<b:
                            status,reason="Cerrado","Fuera del horario de apertura."
                    if not status:
                        all_possible=[e for e in day_shifts if (not task["area"] or _matches(task["area"],e.get("area")))
                                      and any(x<=instant<y for x,y in e["intervalos"])]
                        possible=[e for e in all_possible if e["confirmado"] or allow_simulated]
                        possible.sort(key=lambda e:(not e["confirmado"],task_counts[(key,e["employee_id"])],counts[e["employee_id"]],
                                      sha256(f"{weekly['dates'][0]}|{e['employee_id']}".encode()).hexdigest()))
                        candidates[key]=possible
                        if not possible:
                            reason=("Solo hay turnos sin confirmar; habilitá propuestas para ver responsables posibles."
                                    if all_possible else "No hay personal disponible del área a esta hora." if task["area"]
                                    else "No hay personal disponible en la sucursal a esta hora.")
                    statuses[key]=(status,reason)
                assigned=_assign(candidates)
                for task in TASKS:
                    key=task["key"]; status,reason=statuses[key]; e=assigned.get(key)
                    if e:
                        counts[e["employee_id"]]+=1
                        task_counts[(key,e["employee_id"])]+=1
                        cell={"hora":instant,"nombre":e["nombre"],"employee_id":e["employee_id"],
                              "simulado":not e["confirmado"],"estado":"Asignado" if e["confirmado"] else "Propuesto",
                              "area":e["area"],"motivo":None if e["confirmado"] else "Turno sin confirmar; validar presencia."}
                    else:
                        cell={"hora":instant,"nombre":"","employee_id":None,"simulado":False,
                              "estado":status or "Pendiente","area":task["area"],
                              "motivo":reason or "Personal disponible asignado a otra limpieza simultánea."}
                    records[key][shift]=cell
            for t in TASKS:
                by_task[t["key"]]["rows"].append(records[t["key"]])
        result.extend(by_task.values())
    return result
