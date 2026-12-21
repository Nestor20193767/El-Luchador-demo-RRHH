"""Weekly hygiene duty roster, generated from actual planner assignments."""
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


def cleaning_week(weekly:dict, *, allow_simulated=False, close_holidays=True, morning=480, afternoon=840):
    result=[]
    holidays={}
    for iso in weekly["dates"]:holidays.update(feriados_argentina(date.fromisoformat(iso).year))
    for branch,rule in weekly["rules"].items():
        counts=Counter()
        by_task={t["key"]:{**t,"local":branch,"razon_social":rule.get("razon_social",""),"rows":[]} for t in TASKS}
        for iso in weekly["dates"]:
            d=date.fromisoformat(iso)
            a,b=opening_window(rule,d,"")
            records={t["key"]:{"fecha":iso,"manana":None,"tarde":None} for t in TASKS}
            for shift,instant in (("manana",morning),("tarde",afternoon)):
                used=set()
                for task in TASKS:
                    status=None
                    if close_holidays and iso in holidays:
                        status="Feriado"
                    elif not a<=instant<b:
                        status="Cerrado"
                    possible=[]
                    if not status:
                        for e in weekly["shifts"]:
                            if e["local"]!=branch or e["fecha"]!=iso or e["tipo"]!="laboral" or not e["identificado"] or e["employee_id"] in used:continue
                            if task["area"] and norm(task["area"])!=norm(e["area"]):continue
                            if not any(x<=instant<y for x,y in e["intervalos"]):continue
                            if not e["confirmado"] and not allow_simulated:continue
                            possible.append(e)
                    possible.sort(key=lambda e:(not e["confirmado"],counts[e["employee_id"]],sha256(f"{weekly['dates'][0]}|{e['employee_id']}".encode()).hexdigest()))
                    if possible:
                        e=possible[0]; used.add(e["employee_id"]);counts[e["employee_id"]]+=1
                        cell={"hora":instant,"nombre":e["nombre"],"employee_id":e["employee_id"],"simulado":not e["confirmado"],"estado":"Asignado","area":e["area"]}
                    else:
                        cell={"hora":instant,"nombre":"","employee_id":None,"simulado":False,"estado":status or "Pendiente","area":task["area"]}
                    records[task["key"]][shift]=cell
            for t in TASKS:by_task[t["key"]]["rows"].append(records[t["key"]])
        result.extend(by_task.values())
    return result
