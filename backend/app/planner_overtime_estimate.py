"""Read-only reinforcement estimate. Never creates/approves overtime or edits shifts."""
from datetime import date
from math import isfinite
from collections import defaultdict
from app.overtime_planning import evaluate, overlaps


def hourly_reference(employee, divisor=200):
    try:
        base=round(float(employee.get("mensual_ars") or 0)/float(divisor),2)
        return base if isfinite(base) and base>0 else 0
    except (ValueError,TypeError,ZeroDivisionError):
        return 0


def monthly_divisor(params):
    try:
        divisor=float(params.get("horas_mensuales_base") or 200)
        return divisor if isfinite(divisor) and divisor>0 else 200
    except (ValueError,TypeError):
        return 200


def estimate(plan, horizon, employees, local, history, today, rate_for, *, weekly=48, divisor=200):
    slots=[c for c in plan["coverage"] if c["local"]==local and c["deficit_proyectado"]>0]
    total=sum((c["fin"]-c["inicio"])*c["deficit_proyectado"] for c in slots)
    if not total:
        return None
    result={"estado":"estimado" if history is not None else "no_verificado","faltante_minutos_original":total,
            "minutos_cubiertos_estimados":0,"faltante_minutos_restante":total,"propuestas":[],"total_conocido_ars":0,
            "costos_pendientes":0,"horas_base_mes":divisor,"tope_simulacion_dia_horas":2}
    if history is None:
        return result
    gaps={(c["fecha"],c["area"],c["inicio"],c["fin"]):c["deficit_proyectado"] for c in slots if c["fecha"]>=today.isoformat()}
    by_worker=defaultdict(list)
    for s in horizon["shifts"]:
        by_worker[s["employee_id"]].append(s)
    ledger=defaultdict(list)
    for row in history:
        if row.get("estado") in ("Pendiente","Aprobada"):
            # Reserve pending requests too, for a conservative simulation only.
            ledger[row["employee_id"]].append({**row,"estado":"Aprobada"})
    emap={e["id"]:e for e in employees}
    denied={"descanso_anterior","descanso_siguiente","referencia_mensual","referencia_anual"}
    for s in sorted(horizon["shifts"],key=lambda x:(x["fecha"],x["employee_id"])):
        iso,eid=s["fecha"],s["employee_id"]
        if iso<today.isoformat() or s["local"]!=local or s.get("origen")!=local or not s.get("identificado"):
            continue
        if (s["tipo"]!="laboral" or not s.get("intervalos") or s.get("ausencia") or s.get("solicitud_pendiente")
            or s.get("no_disponible") or s.get("conflicto_operativo") or not (s.get("confirmado") or s.get("auto_generado"))):
            continue
        area=s.get("area_cobertura")
        emp=emap.get(eid)
        if not area or not emp:
            continue
        relevant=sorted(k for k,n in gaps.items() if n>0 and k[:2]==(iso,area))
        if not relevant:
            continue
        regular=s["intervalos"]
        date_obj=date.fromisoformat(iso)
        candidates=[]
        # One continuous block next to first/last ordinary interval; no double shifts or internal break filling.
        for backwards,bound in ((True,min(x for x,_ in regular)),(False,max(y for _,y in regular))):
            selected=[]; cursor=bound
            for k in (reversed(relevant) if backwards else relevant):
                _,_,a,b=k
                if (b if backwards else a)!=cursor:
                    continue
                after=a if backwards else b
                if abs(after-bound)>120:
                    break
                start,end=sorted((bound,after))
                if any(overlaps(start,end,x,y) for x,y in regular):
                    break
                try:rate=rate_for(date_obj,start,end)
                except ValueError:break # one recargo per estimate, no straddling a rate boundary
                selected.append(k);cursor=after
                review=evaluate(emp,date_obj,start,end,by_worker[eid],ledger[eid],weekly)
                if review["puede_solicitar"] and not any(
                    i["codigo"] in denied or i["codigo"].startswith("extra_vecina_sin_intervalo") for i in review["alertas"]
                ):
                    candidates.append((start,end,rate,list(selected),review))
        if not candidates:
            continue
        a,b,rate,selected,review=max(candidates,key=lambda x:(x[1]-x[0],-x[0]))
        base=hourly_reference(emp,divisor)
        vh=round(base*(1+rate/100),2) if base else None
        cost=round(vh*(b-a)/60,2) if vh is not None else None
        result["propuestas"].append({"employee_id":eid,"nombre":s["nombre"],"fecha":iso,"area":area,"inicio":a,"fin":b,
            "horas":round((b-a)/60,2),"recargo_pct":rate,"sueldo_mensual_ars":emp.get("mensual_ars") if base else None,
            "valor_hora_base":base or None,"valor_hora_extra":vh,"costo_ars":cost,"alertas":[i["mensaje"] for i in review["alertas"]],
            "jornada_confirmada":review["jornada_confirmada"]})
        for k in selected:
            gaps[k]-=1
        result["minutos_cubiertos_estimados"]+=b-a
        result["costos_pendientes"]+=int(cost is None)
        result["total_conocido_ars"]+=cost or 0
        # Only synthetic history for later simulation days, not a persisted request.
        ledger[eid].append({"id":-(len(result["propuestas"])),"fecha":iso,"inicio":a,"fin":b,"horas":(b-a)/60,"estado":"Aprobada"})
    result["total_conocido_ars"]=round(result["total_conocido_ars"],2)
    result["faltante_minutos_restante"]=total-result["minutos_cubiertos_estimados"]
    return result
