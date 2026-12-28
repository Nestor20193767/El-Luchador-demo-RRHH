"""Deterministic, reviewable weekly staffing proposals. No SQL writes or external calls."""
from collections import defaultdict
from datetime import date, timedelta
import re
import unicodedata

from app.planner_engine import build_plan, intervals, hhmm, opening_window, monday, minimums_for_day, coverage_area, operating_window
from app.planner_availability import pending_leaves, work_ranges
from app.planner_day_config import day_config, clip_ranges

DAY_NAMES = ("lunes", "martes", "miercoles", "jueves", "viernes", "sabado", "domingo")
DAY_MINUTES = 480
REST_MINUTES = 720
WEEK_MINUTES = 2880


def normalized(value):
    return unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode().lower().strip()


def duration(ranges):
    return sum(b-a for a,b in ranges)


def workdays(value):
    """Recognize explicit days and ranges; unknown text is not a closed roster."""
    txt = normalized(value)
    names = {n: i for i,n in enumerate(DAY_NAMES)}
    names.update({n[:3]:i for i,n in enumerate(DAY_NAMES)})
    tokens = [(m.group(), names[m.group()], m.start(), m.end())
              for m in re.finditer(r"[a-z]+", txt) if m.group() in names]
    if not tokens:
        return None
    result = {t[1] for t in tokens}
    for left,right in zip(tokens,tokens[1:]):
        if re.fullmatch(r"\s*(?:a|al|hasta|[-–])\s*",txt[left[3]:right[2]]):
            i=left[1]
            while i!=right[1]:
                result.add(i)
                i=(i+1)%7
            result.add(i)
    return result


def valid_ranges(ranges):
    return bool(ranges) and duration(ranges)<=DAY_MINUTES and all(
        0<=a<b<=1440 for a,b in ranges
    ) and all(ranges[i][1]<=ranges[i+1][0] for i in range(len(ranges)-1))


def options(emp, day, rule, area, base, entry, registered_template, window=None, special=False):
    """Use personal hours when declared; otherwise suggest ordinary area shifts."""
    raw = str(emp.get("jornada_horaria") or "")
    declared = intervals(raw)
    exact = bool(declared and not re.search(r"rotativ|variable|altern|pendiente", normalized(raw)))
    start,end = window if window is not None else opening_window(rule,day,area)
    if exact:
        if special:
            declared=clip_ranges(declared,(start,end))
            raw="Horario especial ("+" / ".join(f"{hhmm(a)}-{hhmm(b)}" for a,b in declared)+")"
        return [(raw, declared, 0)] if valid_ranges(declared) else []
    if end<=start:
        return []
    prior = intervals(base.get("turno",""))
    target = min(DAY_MINUTES, duration(prior) or DAY_MINUTES, end-start)
    out = {}
    def add(label, ranges, rank):
        if valid_ranges(ranges):
            key=tuple(tuple(r) for r in ranges)
            if key not in out or rank<out[key][2]:
                out[key]=(label,[list(r) for r in ranges],rank)
    # Do not create additional hours for workers with shorter existing shifts.
    if prior and valid_ranges(prior) and duration(prior)<=target and (not special or all(start<=a<b<=end for a,b in prior)):
        add(base["turno"],prior,0)
    if target<=0:
        return list(out.values())
    positions = [start,max(start,end-target),max(start,(start+end-target)//2//30*30)]
    for i,a in enumerate(dict.fromkeys(positions)):
        b=min(end,a+target)
        add(f"{'Mañana' if a==start else 'Tarde' if b==end else 'Intermedio'} ({hhmm(a)}-{hhmm(b)})",[[a,b]],1+i)
    # Cristian confirmed these cashier patterns; use the split only as a proposal,
    # within the configured window and the worker's existing daily duration.
    if "caja" in normalized(area) and day.weekday()!=6 and start<=450 and end>=1230 and target>=480:
        add("Cortado (07:30-12:00 / 17:00-20:30)",[[450,720],[1020,1230]],4)
    # Unverified double shifts are never synthesized.
    return list(out.values())


def aggregate(plan, branch):
    """Deficit measured in person-minutes, not just employees per day."""
    grouped=defaultdict(lambda:{"requerido_minutos":0,"cubierto_minutos":0,"deficit_minutos":0,"pico_deficit":0,"minutos_franja":0,"minutos_franja_completa":0,"franjas_criticas":[]})
    for c in plan["coverage"]:
        if c["local"]!=branch:
            continue
        row=grouped[(c["fecha"],c["area"])]
        length=c["fin"]-c["inicio"]
        row["requerido_minutos"]+=length*c["minimo"]
        row["cubierto_minutos"]+=length*min(c["minimo"],c["proyectados"])
        deficit=c["deficit_proyectado"]
        row["minutos_franja"]+=length
        if deficit==0: row["minutos_franja_completa"]+=length
        row["deficit_minutos"]+=length*deficit
        row["pico_deficit"]=max(row["pico_deficit"],deficit)
        if deficit:
            spans=row["franjas_criticas"]
            if spans and spans[-1]["fin"]==c["inicio"] and spans[-1]["faltan"]==deficit:
                spans[-1]["fin"]=c["fin"]
            else:
                spans.append({"inicio":c["inicio"],"fin":c["fin"],"faltan":deficit})
    return [{"fecha":d,"area":a,**row} for (d,a),row in sorted(grouped.items())]


def weekly_proposal(employees, dates, rules, state, branch, minima, base_shift, area_matches,
                    template_lookup=lambda emp:None, include_pending=True, weekly_hours=48, not_before=None):
    """Construct a feasible heuristic proposal, preserving fixed/confirmed/manual cells.
    Only unconfirmed flexible cells in the selected branch are candidates.
    """
    if len(dates)!=7 or dates[0].weekday()!=0:
        raise ValueError("Se requiere una semana de lunes a domingo.")
    cap=min(WEEK_MINUTES,max(60,int(weekly_hours*60)))
    scenario={**state,"planner_week_requirements":{**state.get("planner_week_requirements",{}),
                 f"{dates[0].isoformat()}|{branch}":minima}}
    # Adjacent days are consulted for rest between shifts.
    horizon=[dates[0]-timedelta(days=1),*dates,dates[-1]+timedelta(days=1)]
    reference=build_plan(employees,horizon,rules,scenario,base_shift,area_matches,include_pending=include_pending)
    base=build_plan(employees,dates,rules,scenario,base_shift,area_matches,include_pending=include_pending)
    by_key={(s["employee_id"],s["fecha"]):s for s in reference["shifts"]}
    emap={e["id"]:e for e in employees if e.get("id")}
    iso_dates=[d.isoformat() for d in dates]
    known_assign=state.get("planner_assignments",{})
    week_templates=state.get("planner_templates",{})
    warnings=[f"{r['nombre']} ({r['employee_id']}): {r['motivo']}." for r in base["roster"]
              if r["local"]==branch and r["estado"]!="habilitado"]
    warnings += [f"{r['nombre']} · {r['fecha']}: extra aprobada no incluida: {r['motivo']}." for r in base["extras_conflictos"] if r["local"]==branch]
    if base.get("extras_error"): warnings.append(base["extras_error"])
    fixed=defaultdict(dict)
    flexible={}
    blocked={}
    preferred={}
    # collect all potential work intervals for coverage scoring (exact boundaries)
    for emp in sorted(employees,key=lambda e:str(e.get("id") or "")):
        eid=emp.get("id")
        if emp.get("estado_laboral")=="Desvinculado":
            continue
        own=emp.get("local")==branch
        tpl=template_lookup(emp) or []
        declared_days=workdays(emp.get("dias_laborables"))
        fixed_days=workdays(emp.get("franco_fijo")) or set()
        for i,d in enumerate(horizon):
            iso=d.isoformat()
            s=by_key.get((eid,iso))
            if not s or not s["identificado"]:
                continue
            # preserve existing schedules outside the proposed week and all transfers;
            # only known adjacent shifts are hard constraints.
            key=f"{iso}|{eid}"
            manual=known_assign.get(key)
            recorded=bool(manual and (manual.get("confirmado") or not manual.get("auto_generado")))
            old_replacement=key in state.get("replacements",{})
            raw_entries=week_templates.get(eid) or []
            entry=raw_entries[d.weekday()] if len(raw_entries)==7 else None
            known_rest=bool((entry and re.search(r"descanso|franco",str(entry.get("turno","")),re.I))
                            or (len(tpl)==7 and re.search(r"descanso|franco",tpl[d.weekday()],re.I))
                            or d.weekday() in fixed_days or (declared_days is not None and d.weekday() not in declared_days))
            adjacent=i in (0,len(horizon)-1)
            protected=(not_before is not None and d<not_before) or recorded or old_replacement or s["confirmado"] or (entry and entry.get("confirmado")) or s["traslado"]
            unavailable=s["tipo"] in ("vacaciones","licencia","ausencia") or bool(s.get("ausencia")) or s.get("no_disponible")
            area=coverage_area(s["area"],s["rol"],minimums_for_day(rules,scenario,branch,d),area_matches)
            dc=day_config(scenario,branch,d)
            if own and not adjacent and s["local"]==branch and s.get("conflicto_operativo"):
                warnings.append(f"{s['nombre']} · {iso}: {s['conflicto_operativo']}")
                continue
            if own and not adjacent and s["local"]==branch and (dc["mode"]=="cerrado" or (s.get("ajuste_operativo") and s["tipo"]=="descanso")):
                continue
            if own and not adjacent and known_rest and not protected and not unavailable:
                if s["tipo"]=="laboral" or manual and manual.get("auto_generado"):
                    blocked[(eid,iso)]="Descanso (franco fijo)"
                continue
            if adjacent or not own or s["local"]!=branch or protected or unavailable or known_rest or not s["identificado"] or not area or emp.get("razon_social")!=rules[branch].get("razon_social"):
                if s["tipo"]=="laboral" and (not adjacent or protected):
                    fixed[eid][iso]=work_ranges(s)
                if own and not adjacent:
                    if known_rest and s["tipo"]=="laboral":
                        warnings.append(f"{s['nombre']} · {iso}: turno previo en día de franco registrado; revisar, no se modifica.")
                    if s.get("ausencia") and s["tipo"]=="laboral":
                        warnings.append(f"{s['nombre']} · {iso}: ausencia parcial sin tramo horario; no cuenta como cobertura.")
                    if s.get("no_disponible") and emp.get("estado_laboral")=="Licencia" and not s.get("vacacion"):
                        warnings.append(f"{s['nombre']}: legajo en licencia sin fecha de retorno; no se asigna.")
                    if not area and not unavailable and s["identificado"]:
                        warnings.append(f"{s['nombre']}: área/puesto sin coincidencia inequívoca; revisar.")
                    if not s["identificado"]:
                        warnings.append(f"{s['nombre']}: identidad pendiente; excluido de asignación automática.")
                continue
            # A branch can set a minimum of zero; no automatic reassignment for an
            # area without a positive requirement on any day, but retain normal roster.
            opts=options(emp,d,rules[branch],area,s,entry,tpl,window=operating_window(rules,scenario,branch,d,area),special=dc["mode"]=="medio_dia")
            if not opts:
                blocked[(eid,iso)]="Sin asignar"
                warnings.append(f"{s['nombre']} · {iso}: no hay horario ordinario viable; revisar.")
                continue
            flexible[(eid,iso)]=(area,opts,s)
            preferred[(eid,iso)] = bool(s["tipo"]=="laboral")
    # All candidate and fixed boundaries, so split shifts are scored exactly.
    points={0,1440}
    points.update(range(0,1441,30))
    for r in reference["shifts"]:
        for a,b in work_ranges(r):
            points.update((a,b))
    for _,opts,_ in flexible.values():
        for _,rs,_ in opts:
            for a,b in rs: points.update((a,b))
    for d in dates:
        for a in minimums_for_day(rules,scenario,branch,d):
            points.update(operating_window(rules,scenario,branch,d,a))
    pts=sorted(points)
    slots=list(zip(pts,pts[1:]))
    demand={}
    counts={}
    for d in dates:
        iso=d.isoformat()
        for area,n in minimums_for_day(rules,scenario,branch,d).items():
            lo,hi=operating_window(rules,scenario,branch,d,area)
            k=(iso,area)
            demand[k]=[int(n) if lo<=a and b<=hi else 0 for a,b in slots]
            counts[k]=[0]*len(slots)
    def covered(rs):
        return [i for i,(a,b) in enumerate(slots) if any(x<=a and b<=y for x,y in rs)]
    def adjust(iso,area,rs,delta):
        arr=counts.get((iso,area))
        if arr is not None:
            for i in covered(rs): arr[i]+=delta
    for s in base["shifts"]:
        k=(s["employee_id"],s["fecha"])
        if k in flexible or k in blocked or s["local"]!=branch or s["tipo"]!="laboral" or not s["identificado"] or s.get("ausencia") or s["razon_social"]!=rules[branch].get("razon_social"):
            continue
        area=coverage_area(s["area"],s["rol"],minimums_for_day(rules,scenario,branch,date.fromisoformat(s["fecha"])),area_matches)
        if area: adjust(s["fecha"],area,work_ranges(s),1)
    selected={}
    def get_week_work(eid):
        work={k:rs for k,rs in fixed[eid].items() if rs}
        for (e,iso),(_,rs,_) in selected.items():
            if e==eid: work[iso]=rs
        return work
    def feasible(eid,iso,rs):
        work=get_week_work(eid)
        work.pop(iso,None)
        used=[r for when,r in work.items() if when in iso_dates]
        if len(used)>=6 or sum(duration(r) for r in used)+duration(rs)>cap:
            return False
        d=date.fromisoformat(iso)
        prev=work.get((d-timedelta(days=1)).isoformat())
        nxt=work.get((d+timedelta(days=1)).isoformat())
        return (not prev or 1440+rs[0][0]-prev[-1][1]>=REST_MINUTES) and (not nxt or 1440+nxt[0][0]-rs[-1][1]>=REST_MINUTES)
    # Precompute slot membership once for each candidate.
    options_by_key={}
    for key,(area,opts,s) in flexible.items():
        options_by_key[key]=[(label,rs,rank,covered(rs)) for label,rs,rank in opts]
    def benefit(key,opt):
        _,_,_,indices=opt
        k=(key[1],flexible[key][0])
        return sum(slots[i][1]-slots[i][0] for i in indices if counts[k][i]<demand[k][i])
    # Greedy global coverage: each selected shift reduces the largest available
    # unmet person-minutes; ties preserve the original shift and existing workdays.
    remaining=set(flexible)
    while remaining:
        winner=None
        best=None
        for key in sorted(remaining):
            eid,iso=key
            area=flexible[key][0]
            for opt in options_by_key[key]:
                label,rs,rank,_=opt
                if not feasible(eid,iso,rs): continue
                value=(benefit(key,opt),int(preferred[key]),-rank,-len(get_week_work(eid)))
                if best is None or value>best:
                    best=value; winner=(key,opt)
        if winner is None: break
        key,opt=winner
        label,rs,rank,_=opt
        selected[key]=(label,rs,rank);remaining.remove(key)
        adjust(key[1],flexible[key][0],rs,1)
    # Local single-shift improvement, after full construction.
    for _ in range(2):
        for key in sorted(selected):
            current=selected.pop(key)
            area=flexible[key][0]
            adjust(key[1],area,current[1],-1)
            eligible=[o for o in options_by_key[key] if feasible(key[0],key[1],o[1])]
            best=max(eligible,key=lambda o:(benefit(key,o),-o[2]),default=None)
            choice=(best[0],best[1],best[2]) if best else current
            selected[key]=choice;adjust(key[1],area,choice[1],1)
    assignments={}
    for key,(area,opts,s) in flexible.items():
        eid,iso=key
        emp=emap[eid]
        if key in selected:
            label=selected[key][0]
        else:
            # Fixed working days cannot be silently declared holidays.
            days=workdays(emp.get("dias_laborables"))
            label="Sin asignar" if (days is not None and date.fromisoformat(iso).weekday() in days) else "Descanso (propuesto)"
            if label=="Sin asignar":
                warnings.append(f"{s['nombre']} · {iso}: jornada declarada sin turno viable por límites/descansos.")
        assignments[f"{iso}|{eid}"]={"employee_id":eid,"fecha":iso,"turno":label,"confirmado":False,"auto_generado":True}
    for (eid,iso),reason in blocked.items():
        assignments[f"{iso}|{eid}"]={"employee_id":eid,"fecha":iso,"turno":reason,"confirmado":False,"auto_generado":True}
    # No mutation: overlay only, preserving manual/confirmed/other branch cells.
    proposed_state={**scenario,"planner_assignments":{**known_assign,**assignments}}
    result=build_plan(employees,dates,rules,proposed_state,base_shift,area_matches,include_pending=include_pending)
    # Expose pre-existing violations without modifying those shifts.
    for eid,work in fixed.items():
        if emap[eid].get("local")!=branch: continue
        actual=[(iso,rs) for iso,rs in sorted(get_week_work(eid).items()) if iso in iso_dates and rs]
        if len(actual)>6 or sum(duration(rs) for _,rs in actual)>cap or any(duration(rs)>DAY_MINUTES for _,rs in actual):
            warnings.append(f"{emap[eid].get('nombre',eid)}: horarios conservados exceden el límite operativo diario/semanal o no dejan franco; revisar.")
        all_work=get_week_work(eid)
        for iso,rs in actual:
            prev=all_work.get((date.fromisoformat(iso)-timedelta(days=1)).isoformat())
            if prev and 1440+rs[0][0]-prev[-1][1]<REST_MINUTES:
                warnings.append(f"{emap[eid].get('nombre',eid)} · {iso}: descanso previo insuficiente en horarios conservados.")
    return {"plan":result,"base":base,"assignments":assignments,"antes":aggregate(base,branch),
            "despues":aggregate(result,branch),"advertencias":sorted(set(warnings)),"limites":{"diario_horas":8,"semanal_horas":cap/60,"descanso_horas":12,"max_dias":6}}
