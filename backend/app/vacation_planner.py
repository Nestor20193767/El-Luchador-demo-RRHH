"""Offline vacation proposal using the operational planner's exact time slots.

The algorithm is a conservative greedy search, not a global optimizer or leave
authorization. A proposal removes availability only; it never creates work shifts.
"""
from collections import defaultdict, Counter
from datetime import date, timedelta
import hashlib
import json
import re

from app.auto_planner import workdays, pending_leaves
from app.planner_engine import build_plan, intervals
from app.planner_roster import roster_snapshot
from app.planner_availability import covers, work_ranges
from app.vacation_entitlement import entitlement, legal_balance, is_vacation, parse_date

DAY = timedelta(days=1)


def dates_between(start, end):
    return [start + i * DAY for i in range(max(0, (end - start).days + 1))]


def span(record):
    return parse_date(record.get("inicio")), parse_date(record.get("fin"))


def active_records(state):
    """Include portal requests not yet represented by an approved vacation."""
    records = [dict(v) for v in state.get("vacations", []) if v.get("estado") in ("Aprobada", "Pendiente")]
    records.extend({**r, "estado": "Pendiente"} for r in pending_leaves(state) if r.get("portal"))
    return records


def in_relevant_year(record, year):
    lo, hi = span(record)
    return not lo or not hi or (lo <= date(year + 1, 12, 31) and hi >= date(year, 1, 1))


def right_balance(emp, records, year, allow_split):
    own = [v for v in records if v.get("employee_id") == emp["id"] and is_vacation(v.get("tipo"))]
    right = entitlement(emp, year)
    approved, pending = legal_balance(own, year)
    total = right["dias_lct"]
    remaining = None if total is None else max(0, total - approved - pending)
    result = {"derecho": total, "aprobados": approved, "pendientes": pending, "saldo": remaining,
              "criterio": right["criterio"], "motivo": None}
    if emp.get("estado_laboral") == "Licencia":
        result["motivo"] = "Legajo en licencia: confirmar retorno."
    elif emp.get("planner_provisional") or emp.get("estado_validacion") in ("Sin identificar", "Posible duplicado"):
        result["motivo"] = "Identidad sin validar."
    elif any(type(v.get("periodo_vacacional")) is not int and in_relevant_year(v, year) for v in own):
        result["motivo"] = "Vacaciones o solicitud sin año de derecho: conciliar antes de asignar más días."
        result["saldo"] = None
    elif any(v.get("periodo_vacacional") == year and (not span(v)[0] or not span(v)[1] or span(v)[1] < span(v)[0]) for v in own):
        result["motivo"] = "Período imputado con fechas inválidas: revisar."
        result["saldo"] = None
    elif total is None:
        result["motivo"] = right["criterio"]
    elif approved + pending > total:
        result["motivo"] = "Días registrados exceden el derecho estimado."
    elif remaining == 0:
        result["motivo"] = "Sin saldo adicional por programar."
    elif approved + pending > 0 and not allow_split:
        result["motivo"] = "Ya tiene tramos imputados: requiere acuerdo de fraccionamiento para distribuir el saldo."
    elif approved + pending > 0 and remaining < 7:
        result["motivo"] = "Saldo inferior a 7 días tras tramos previos: revisar individualmente."
    elif approved + pending > 0 and any(
        v.get("periodo_vacacional") == year and (span(v)[1] - span(v)[0]).days + 1 < 7 for v in own
    ):
        result["motivo"] = "Hay tramos imputados menores de 7 días; conciliar antes de fraccionar."
    # Overlapping attributed records are a data issue even if legal_balance deduplicates.
    elif own:
        ranges = sorted((span(v) for v in own if v.get("periodo_vacacional") == year), key=lambda p: p[0])
        if any(a[1] >= b[0] for a,b in zip(ranges,ranges[1:])):
            result["motivo"] = "Períodos del mismo año superpuestos: conciliar."
    return result


def _known_label(emp, d, state, base_shift, template_lookup):
    """Distinguish roster data from the generic seeded fallback in _turno_base."""
    key = f"{d.isoformat()}|{emp['id']}"
    assigned = state.get("planner_assignments", {}).get(key)
    replacement = state.get("replacements", {}).get(key)
    weekly = state.get("planner_templates", {}).get(emp["id"]) or []
    explicit = (assigned or replacement or (weekly[d.weekday()] if len(weekly) == 7 else None))
    fixed = workdays(emp.get("franco_fijo")) or set()
    tpl = template_lookup(emp) or []
    declared = workdays(emp.get("dias_laborables"))
    if explicit:
        label = str(explicit.get("turno") or "")
    elif d.weekday() in fixed:
        label = "Descanso"
    elif len(tpl) == 7:
        label = str(tpl[d.weekday()])
    elif declared is not None:
        label = str(base_shift(emp, d))
    else:
        return None
    rest = bool(re.search(r"descanso|franco", label, re.I))
    if d.weekday() in fixed and not rest:
        return None
    return "descanso" if rest else "laboral" if intervals(label) else None


def _start_allowed(eid, d, roster, holidays):
    """Monday / next working day; Sunday workers start after their weekly rest."""
    if d.isoformat() in holidays or roster.get((eid, d)) != "laboral":
        return False
    sunday = d + (6-d.weekday())*DAY
    sunday_kind = roster.get((eid, sunday))
    if sunday_kind is None:
        return False
    prior = d - DAY
    if sunday_kind == "descanso":
        mon = d - d.weekday()*DAY
        # Ordinary rule, move past holidays and any regular nonworking days.
        return all(x.isoformat() in holidays or roster.get((eid,x)) == "descanso" for x in dates_between(mon, prior))
    # Workers normally serving on Sundays: the first working day following a
    # documented weekly rest, excluding holidays, with a bounded lookback.
    while prior >= d-7*DAY and prior.isoformat() in holidays:
        prior -= DAY
    return roster.get((eid, prior)) == "descanso"


def coverage_index(employees, dates, rules, state, base_shift, area_matches, template_lookup):
    """Build actual slot geometry once in small weekly chunks and index contributions."""
    emap = {e["id"]: e for e in employees}
    scenario = state
    groups, contributions, roster, unavailable, mapped = defaultdict(list), defaultdict(list), {}, set(), {}
    occupancy = Counter()
    for offset in range(0, len(dates), 7):
        chunk = dates[offset:offset+7]
        plan = build_plan(employees, chunk, rules, scenario, base_shift, area_matches)
        slot_groups = defaultdict(list)
        for c in plan["coverage"]:
            day = date.fromisoformat(c["fecha"])
            slot = {"fecha": c["fecha"], "local": c["local"], "area": c["area"], "inicio": c["inicio"], "fin": c["fin"],
                    "minimo": c["minimo"], "confirmados": 0, "proyectados": 0}
            groups[(c["local"], day)].append(slot)
            slot_groups[(c["local"], day, c["area"])].append(slot)
        for s in plan["shifts"]:
            eid, d = s["employee_id"], date.fromisoformat(s["fecha"])
            emp = emap[eid]
            known = _known_label(emp,d,state,base_shift,template_lookup)
            roster[(eid,d)] = known
            area = s.get("area_cobertura")
            mapped[(eid,d)] = area
            if s["tipo"] in ("vacaciones","licencia","ausencia") or s.get("ausencia") or s.get("no_disponible"):
                unavailable.add((eid,d))
                occupancy[(emp.get("local"),d)] += 1
                continue
            if s.get("intervalos_extra_aprobados"):
                unavailable.add((eid,d))  # Do not propose leave across an accepted extra.
            if s.get("traslado") or f"{d.isoformat()}|{eid}" in state.get("planner_transfers",{}):
                unavailable.add((eid,d))  # Preserve already planned transfers for that worker.
            if (known != "laboral" or s["tipo"] != "laboral" or not s["identificado"] or
                s["razon_social"] != rules.get(s["local"], {}).get("razon_social") or not area):
                continue
            for slot in slot_groups[(s["local"],d,area)]:
                if covers(work_ranges(s),slot["inicio"],slot["fin"]):
                    slot["proyectados"] += 1
                    slot["confirmados"] += int(s["confirmado"])
                    contributions[(eid,d)].append((slot, int(s["confirmado"])))
    for slots in groups.values():
        for slot in slots:
            slot["antes_proyectados"] = slot["proyectados"]
            slot["antes_confirmados"] = slot["confirmados"]
    return groups, contributions, roster, unavailable, mapped, occupancy


def _deficit(slot, field, before=False):
    return max(0, slot["minimo"] - slot[("antes_" if before else "")+field])


def _day_ok(e, day, groups, contributions, roster, unavailable, mapped, field, complete):
    eid, local = e["id"],e["local"]
    if (eid,day) in unavailable:
        return False, "Cruce con licencia, ausencia, traslado u horas extra aprobadas"
    if roster.get((eid,day)) is None:
        return False, "Horario o franco sin confirmar"
    if not mapped.get((eid,day)):
        return False, "Área sin mínimo inequívoco"
    slots = groups.get((local,day), [])
    if complete and any(_deficit(s,field)>0 for s in slots):
        return False, "Déficit preexistente en la sucursal"
    for s, confirmed in contributions.get((eid,day), []):
        loss = confirmed if field=="confirmados" else 1
        if loss and s[field]-loss < s["minimo"]:
            return False, "El turno dejaría cobertura por debajo del mínimo"
        # Even in confirmed mode, do not worsen projected gaps.
        if s["proyectados"]-1 < s["minimo"]:
            return False, "El turno agravaría una brecha proyectada"
    return True, None


def _ranges_for(emp, days, length, groups, contributions, roster, unavailable, mapped, occupancy,
                holidays, field, complete, excluded=frozenset(), prefer_summer=True):
    good = {}
    reasons = Counter()
    for d in days:
        valid, why = _day_ok(emp,d,groups,contributions,roster,unavailable,mapped,field,complete)
        good[d] = valid and d not in excluded
        if not valid:
            reasons[why] += 1
    options = []
    for start in days:
        end = start+(length-1)*DAY
        if end > days[-1] or not _start_allowed(emp["id"],start,roster,holidays):
            continue
        dates = dates_between(start,end)
        if not all(good[d] for d in dates):
            continue
        # Prevent an entire leave with no validated work/minimum contribution.
        if not any(contributions.get((emp["id"],d)) for d in dates):
            continue
        crowd = [occupancy[(emp["local"],d)] for d in dates]
        summer = sum(d.month in (12,1,2) for d in dates)
        score = (-summer if prefer_summer else 0, max(crowd,default=0),sum(crowd),start)
        options.append((score,start,end))
    options.sort()
    return options, reasons


def _history_summer(records, eid, year):
    # Calendar-month preference only; not proof of statutory summer rotation.
    for v in records:
        if v.get("employee_id") != eid or v.get("estado") != "Aprobada" or not is_vacation(v.get("tipo")):
            continue
        if v.get("periodo_vacacional") not in (year-2,year-1):
            continue
        lo,hi=span(v)
        if lo and hi and any(d.month in (12,1,2) for d in dates_between(lo,hi)):
            return True
    return False


def _summary(groups, days, locals_):
    summary = {}
    for (branch,day), slots in groups.items():
        if day not in days or branch not in locals_:
            continue
        for s in slots:
            key=(branch,s["area"])
            row=summary.setdefault(key,{"local":branch,"area":s["area"],"requerido_minutos":0,
                                       "deficit_confirmado_antes":0,"deficit_confirmado_despues":0,
                                       "deficit_proyectado_antes":0,"deficit_proyectado_despues":0,
                                       "pico_deficit":0,"dias_con_brecha":set()})
            dur=s["fin"]-s["inicio"]
            row["requerido_minutos"] += dur*s["minimo"]
            for field,label in (("confirmados","confirmado"),("proyectados","proyectado")):
                row[f"deficit_{label}_antes"] += dur*_deficit(s,field,True)
                row[f"deficit_{label}_despues"] += dur*_deficit(s,field)
            row["pico_deficit"]=max(row["pico_deficit"],_deficit(s,"proyectados"))
            if _deficit(s,"proyectados"):
                row["dias_con_brecha"].add(day)
    return [{**v,"dias_con_brecha":len(v["dias_con_brecha"])} for _,v in sorted(summary.items())]


def plan_vacations(employees, rules, state, *, year, start, end, today, local, razon_social, unidad,
                   coverage, complete, allow_split, holidays, base_shift, area_matches, template_lookup):
    if start>end or (end-start).days>365:
        raise ValueError("El intervalo debe tener entre 1 y 366 días.")
    days=dates_between(start,end)
    # Additional days are used only to infer the regular weekly rest/start day.
    groups, contributions, roster, unavailable, mapped, occupancy=coverage_index(
        employees,dates_between(start-7*DAY,end+7*DAY),rules,state,base_shift,area_matches,template_lookup)
    field = "confirmados" if coverage=="confirmada" else "proyectados"
    records=active_records(state)
    selected=[e for e in employees if e.get("estado_laboral")!="Desvinculado"
              and (local=="Todas" or e.get("local")==local)
              and (razon_social=="Todas" or e.get("razon_social")==razon_social)
              and (unidad=="Todas" or e.get("unidad_negocio")==unidad)]
    identities=roster_snapshot(employees,rules,state)
    balances, blocked, ready = [], [], []
    for e in selected:
        row={"employee_id":e["id"],"nombre":e.get("nombre") or e["id"],
             "local":e.get("local"),"razon_social":e.get("razon_social"),"area":e.get("unidad_negocio"),
             **right_balance(e,records,year,allow_split)}
        balances.append(row)
        if identities.get(e["id"],{}).get("estado")!="habilitado":
            row["motivo"]="Identidad / padrón operativo pendiente de confirmar o bloqueado."
            blocked.append(row)
            continue
        if not row["motivo"] and (e.get("local") not in rules or e.get("razon_social")!=rules[e["local"]].get("razon_social")):
            row["motivo"]="Sucursal o razón social no coincide con la configuración."
        if row["motivo"]:
            if row["saldo"] != 0 or "exceden" in row["motivo"]:
                blocked.append({**row,"motivo":row["motivo"]})
            continue
        preference=not _history_summer(records,e["id"],year)
        options, reasons=_ranges_for(e,days,row["saldo"],groups,contributions,roster,unavailable,mapped,occupancy,
                                   holidays,field,complete,prefer_summer=preference)
        ready.append((len(options),-row["saldo"],e["id"],e,row,preference))
    # Most constrained and larger balances first, deterministic tie by ID.
    proposals=[]
    for _,_,_,e,row,preference in sorted(ready,key=lambda x:x[:3]):
        length=row["saldo"]
        def opts(n, excluded=frozenset()):
            return _ranges_for(e,days,n,groups,contributions,roster,unavailable,mapped,occupancy,holidays,
                               field,complete,excluded,preference)
        options,reasons=opts(length)
        chosen=[]
        if options:
            _,a,b=options[0]
            chosen=[(a,b)]
        elif allow_split and length>=14:
            # Try all two-part sizes, then week-sized pieces; never save a partial balance.
            partitions=[(a,length-a) for a in range(length-7,6,-1) if a>=length-a]
            if length>=21:
                partitions.extend(tuple([7]*n+[length-7*n]) for n in range(2,length//7) if length-7*n>=7)
            for partition in partitions:
                provisional=[];excluded=set()
                for size in partition:
                    candidates,_=opts(size,excluded)
                    if not candidates:break
                    _,a,b=candidates[0]
                    provisional.append((a,b))
                    excluded.update(dates_between(a-DAY,b+DAY))
                if len(provisional)==len(partition):
                    chosen=sorted(provisional)
                    break
        if not chosen:
            reason = reasons.most_common(2)
            blocked.append({**row,"motivo":"No hay un intervalo seguro. "+("; ".join(f"{r} ({n} días)" for r,n in reason) if reason else "Revisa fechas de inicio, francos y saldo corrido.")})
            continue
        for a,b in chosen:
            dates=dates_between(a,b)
            for d in dates:
                for s,confirmed in contributions.get((e["id"],d),[]):
                    s["proyectados"]-=1;s["confirmados"]-=confirmed
                occupancy[(e["local"],d)]+=1
            proposals.append({"employee_id":e["id"],"nombre":row["nombre"],"local":row["local"],
                              "razon_social":row["razon_social"],"area":row["area"],"inicio":a.isoformat(),"fin":b.isoformat(),
                              "dias":len(dates),"periodo_vacacional":year,"fraccionado":len(chosen)>1 or row["aprobados"]+row["pendientes"]>0,
                              "prioridad_verano":preference,"derecho":row["derecho"],"saldo_previo":length})
    locals_={e["local"] for e in selected}|({local} if local!="Todas" else {b for b,r in rules.items() if razon_social=="Todas" or r.get("razon_social")==razon_social})
    summary=_summary(groups,set(days),locals_)
    proposals.sort(key=lambda r:(r["local"],r["inicio"],r["employee_id"]))
    result={"inicio":start.isoformat(),"fin":end.isoformat(),"periodo_vacacional":year,"cobertura":coverage,"completa":complete,
            "propuestas":proposals,"sin_programar":blocked,"saldos":balances,"cobertura_areas":summary,
            "trabajadores":len(selected),"dias_propuestos":sum(p["dias"] for p in proposals)}
    # A repeatable token includes actual slot staffing/requirements, not just the output dates.
    days_set=set(days)
    evidence={"resultado":result,"slots":[s for (branch,d),ss in sorted(groups.items()) if d in days_set and branch in locals_ for s in ss],
              "records":records,"today":today.isoformat(),"split":allow_split}
    result["token"]=hashlib.sha256(json.dumps(evidence,sort_keys=True,ensure_ascii=False,default=str).encode()).hexdigest()
    return result


def validate_saved_vacation(employees,rules,state,item,today,holidays,base_shift,area_matches,template_lookup):
    """Recheck current, confirmed coverage when a pending automatic proposal is approved."""
    e=next((e for e in employees if e["id"]==item["employee_id"] and e.get("estado_laboral")!="Desvinculado"),None)
    a,b=span(item)
    year=item.get("periodo_vacacional")
    if not e or not a or not b or b<a or (b-a).days>34 or type(year) is not int:
        raise ValueError("Datos de la propuesta incompletos.")
    if roster_snapshot(employees,rules,state).get(e["id"],{}).get("estado")!="habilitado":
        raise ValueError("El padrón operativo del empleado no está confirmado.")
    if e.get("local")!=item.get("local") or e.get("razon_social")!=item.get("razon_social"):
        raise ValueError("Cambió la sucursal o razón social: vuelve a planificar.")
    if a<today+30*DAY:
        raise ValueError("No quedan 30 días de preaviso. RRHH debe revisar el caso antes de otorgar el período.")
    if (a<date(year,10,1) or b>date(year+1,4,30)) and not item.get("acuerdo_fuera_periodo"):
        raise ValueError("Período fuera de la ventana ordinaria sin acuerdo registrado.")
    candidate={**state,"vacations":[v for v in state.get("vacations",[]) if v.get("id")!=item.get("id")]}
    balance=right_balance(e,active_records(candidate),year,bool(item.get("acuerdo_fraccionamiento")))
    if balance["motivo"] or balance["saldo"] is None or balance["saldo"]<(b-a).days+1:
        raise ValueError(balance["motivo"] or "Saldo insuficiente.")
    groups,contrib,roster,unavailable,mapped,occupancy=coverage_index(employees,dates_between(a-7*DAY,b+7*DAY),rules,candidate,base_shift,area_matches,template_lookup)
    if not _start_allowed(e["id"],a,roster,holidays):
        raise ValueError("El inicio ya no coincide con el descanso semanal y los feriados.")
    for d in dates_between(a,b):
        ok,reason=_day_ok(e,d,groups,contrib,roster,unavailable,mapped,"confirmados",bool(item.get("cobertura_completa",True)))
        if not ok:
            raise ValueError(f"{d.isoformat()}: {reason}. Confirma los horarios o revisa los mínimos antes de aprobar.")
    if not any(contrib.get((e["id"],d)) for d in dates_between(a,b)):
        raise ValueError("No hay turnos documentados para verificar el impacto.")


def build_pending_batch(result, employee_ids, batch, now, id_factory, *, split, outside, complete, coverage):
    """Materialize pending records only. The caller persists this whole list atomically."""
    selected=set(employee_ids)
    rows=[r for r in result["propuestas"] if r["employee_id"] in selected]
    if not selected or selected!={r["employee_id"] for r in rows}:
        raise ValueError("La selección contiene trabajadores sin propuesta.")
    return [{
        **{k:r[k] for k in ("employee_id","nombre","local","razon_social","inicio","fin","dias","periodo_vacacional")},
        "id":id_factory(),"unidad_negocio":r["area"],"tipo":"Vacaciones LCT",
        "estado":"Pendiente","observacion":"Propuesta automática de vacaciones; revisar antes de aprobar.",
        "creado_en":now,"resuelto_por":None,"pago_confirmado":False,"disfrute_confirmado":False,
        "auto_vacaciones":True,"lote_planificacion":batch,"solo_local":True,
        "acuerdo_fraccionamiento":split,"acuerdo_fuera_periodo":outside,
        "cobertura_completa":complete,"cobertura_propuesta":coverage,
    } for r in rows]
