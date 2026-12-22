"""Shared weekly scheduling and concurrent staffing calculations.

All intervals are half-open [start,end), in minutes in Argentina local time.
Proposed schedules and unidentified personnel never count as confirmed coverage.
"""
import re
import unicodedata
from datetime import date, timedelta
from collections import defaultdict
from typing import Any
from app.vacation_entitlement import is_vacation, parse_date

RANGE = re.compile(r"(\d{1,2}):(\d{2})\s*[-–—]\s*(\d{1,2}):(\d{2})")


def mins(h: str) -> int:
    a, b = map(int, h.split(":"))
    if a < 0 or a > 24 or b < 0 or b > 59 or (a == 24 and b):
        raise ValueError("Hora inválida")
    return a * 60 + b


def hhmm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def intervals(label: str) -> list[list[int]]:
    result = []
    for ah, am, bh, bm in RANGE.findall(label or ""):
        try:
            a, b = mins(f"{ah}:{am}"), mins(f"{bh}:{bm}")
        except ValueError:
            continue
        if a < b:
            result.append([a, b])
    result.sort()
    return result


def monday(d: date) -> date:
    return d - timedelta(days=d.weekday())


def shift_kind(label: str, ranges: list[list[int]]) -> str:
    low = label.lower()
    if "doble" in low:
        return "Doble"
    if "cortado" in low or len(ranges) > 1:
        return "Cortado"
    return "Completo"


def opening_window(rule: dict, day: date, area: str) -> tuple[int, int]:
    """Configured minimum applies during operating hours, not closed hours."""
    area_rule = (rule.get("horarios_area") or {}).get(area) or {}
    if day.weekday() == 6:
        a = area_rule.get("domingo_inicio", rule.get("domingo_inicio", "07:30"))
        b = area_rule.get("domingo_fin", rule.get("domingo_fin", "13:30"))
    else:
        a = area_rule.get("apertura_lun_sab", rule.get("apertura_lun_sab", "07:30"))
        b = area_rule.get("cierre_lun_sab", rule.get("cierre_lun_sab", "20:30"))
        if "producci" in area.lower() and not area_rule:
            a, b = "05:00", "13:00"
    try:
        return mins(a), mins(b)
    except (TypeError, ValueError):
        return 450, 1230


def minimums_for_day(rules, state, branch, day):
    defaults = dict((rules.get(branch) or {}).get("minimos_area") or {})
    weekly = (state.get("planner_week_requirements") or {}).get(f"{monday(day).isoformat()}|{branch}", {})
    for area, values in weekly.items():
        if isinstance(values, list) and len(values) == 7:
            defaults[area] = int(values[day.weekday()])
    return defaults


def _normalized(value):
    return unicodedata.normalize("NFKD", str(value or "")).encode("ascii","ignore").decode().lower().strip()


def coverage_area(unit, role, requirements, area_matches):
    """Choose exactly one requirement area. Specific role overrides broad unit."""
    u,r = _normalized(unit),_normalized(role)
    if not u or any(x in u for x in ("sin registrar","sin asignar","por confirmar","sin definir","pendiente")):
        return None
    aliases = {
        "carniceros": ("carnicero","carnicera"), "cortadores": ("cortador","cortadora"),
        "ayudantes": ("ayudante",), "cajeros": ("cajero","cajera"),
    }
    specific = []
    exact = []
    other = []
    for area in requirements:
        a = _normalized(area)
        if a == r or any(re.search(r"\b"+re.escape(x)+r"\b",r) for x in aliases.get(a,())):
            specific.append(area)
        elif a == u:
            exact.append(area)
        elif area_matches(unit,role,area):
            other.append(area)
    # No double counting even when a broad area and a specialized role match.
    for positive_only in (True,False):
        for group in (specific,exact,other):
            candidates=[a for a in group if not positive_only or requirements[a]>0]
            if len(candidates)==1:return candidates[0]
            if len(candidates)>1:return None
    return None


def fallback_label(emp: dict, day: date, rule: dict, base: str) -> str:
    from app.lct import semilla
    if "descanso" in base.lower() or "franco" in base.lower():
        return base
    if day.weekday() == 6:
        a, b = opening_window(rule, day, emp.get("unidad_negocio", ""))
        return f"Domingo ({hhmm(a)}-{hhmm(b)})"
    start, end = opening_window(rule, day, emp.get("unidad_negocio", ""))
    if "doble" in base.lower():
        middle = min(start + 270, end)
        second = max(middle, end - 240)
        if middle < second < end:
            return f"Doble ({hhmm(start)}-{hhmm(middle)} / {hhmm(second)}-{hhmm(end)})"
    # Missing schedules are hypothetical, with one rotating day off when no fixed roster exists.
    if "tarde" in base.lower() and "mañana" not in base.lower():
        start = max(start, end - 480)
    elif "mañana" not in base.lower() and "tarde" not in base.lower() and semilla(emp["id"]) % 2:
        start = max(start, end - 480)
    else:
        end = min(end, start + 480)
    return f"Turno ({hhmm(start)}-{hhmm(end)})"



def build_plan(employees: list[dict], dates: list[date], rules: dict, state: dict, base_shift, area_matches, *, extra_transfer: dict | None = None) -> dict:
    shifts, pending, transfers = [], [], []
    shifts_by_key = state.get("planner_assignments", {})
    weekly = state.get("planner_templates", {})
    applied_transfers = dict(state.get("planner_transfers", {}))
    if extra_transfer:
        applied_transfers[f"{extra_transfer['fecha']}|{extra_transfer['employee_id']}"] = extra_transfer
    leaves = state.get("vacations", [])
    absence = state.get("planner_absences", {})
    for emp in employees:
        if emp.get("estado_laboral") == "Desvinculado":
            continue
        eid, branch = emp["id"], emp.get("local", "")
        valid = emp.get("estado_validacion") not in ("Sin identificar", "Posible duplicado") and not emp.get("planner_provisional")
        emp_name = emp.get("nombre_oficial") or emp.get("nombre", eid)
        for d in dates:
            iso, key = d.isoformat(), f"{d.isoformat()}|{eid}"
            saved = shifts_by_key.get(key)
            manual = state.get("replacements", {}).get(key)
            entry = (weekly.get(eid) or [None]*7)[d.weekday()]
            raw = str(base_shift(emp, d) or "")
            label, confirmed, source = raw, False, "Simulado"
            if entry:
                label = str(entry.get("turno", raw))
                confirmed = bool(entry.get("confirmado"))
                source = "PDF / Cristian" if confirmed else "Pendiente"
            elif raw and "*" not in raw and re.search(r"\d:\d\d", raw):
                # Only explicit schedule from personnel records or existing validated template.
                from app.schedule_templates import lookup_worker_template
                tpl = lookup_worker_template(str(emp.get("nombre", "")))
                if (tpl and raw in tpl) or (emp.get("jornada_horaria") == raw and emp.get("dias_laborables")):
                    confirmed, source = True, "Registro previo"
            if saved:
                label = str(saved["turno"])
                confirmed, source = bool(saved.get("confirmado", True)), ("Planificación aprobada" if saved.get("confirmado") else "Propuesta automática") if saved.get("auto_generado") else "Asignación manual"
            elif manual:
                label, confirmed, source = str(manual.get("turno", "")), True, "Asignación previa"
            vacation = next((v for v in leaves if v.get("employee_id")==eid and v.get("estado")=="Aprobada" and v.get("inicio","")<=iso<=v.get("fin","")), None)
            aus = absence.get(key)
            tr = applied_transfers.get(key)
            target = tr.get("destino", branch) if tr else branch
            # Only a validated transfer within the same legal entity may change working branch.
            if rules.get(target, {}).get("razon_social") != emp.get("razon_social") or target not in rules:
                target = branch
            ranges = intervals(label)
            resting = bool(re.search(r"descanso|franco", label, re.I))
            unassigned = bool(saved and str(saved.get("turno","")).strip().lower()=="sin asignar")
            missing = not ranges and not resting and not unassigned
            if missing:
                pending.append({"employee_id":eid,"nombre":emp_name,"local":branch,"area":emp.get("unidad_negocio",""),"razon_social":emp.get("razon_social",""),"fecha":iso,"motivo":"Horario sin confirmar"})
                label = fallback_label(emp,d,rules.get(branch,{}),label)
                ranges = intervals(label)
                confirmed = False
            if not valid or (emp.get("razon_social") != rules.get(branch,{}).get("razon_social")):
                confirmed = False
            planned_ranges = [r[:] for r in ranges]
            typ = "pendiente" if unassigned else "descanso" if resting else "laboral"
            if unassigned:
                confirmed = False
                pending.append({"employee_id":eid,"nombre":emp_name,"local":branch,"area":emp.get("unidad_negocio",""),"razon_social":emp.get("razon_social",""),"fecha":iso,"motivo":"Sin turno asignable: revisar"})
            if vacation:
                typ = "vacaciones" if is_vacation(vacation.get("tipo")) else "licencia"
                ranges = []
            elif aus:
                # Do not infer which hours a partial absence overlaps; flag it, exclude full-day absences only.
                if aus.get("jornada_completa"):
                    typ, ranges = "ausencia", []
                else:
                    confirmed = False
                    pending.append({"employee_id":eid,"nombre":emp_name,"local":branch,"area":emp.get("unidad_negocio",""),"razon_social":emp.get("razon_social",""),"fecha":iso,"motivo":"Ausencia parcial: intervalo pendiente"})
            elif emp.get("estado_laboral")=="Licencia":
                typ,ranges,confirmed="licencia",[],False
                pending.append({"employee_id":eid,"nombre":emp_name,"local":branch,"area":emp.get("unidad_negocio",""),"razon_social":emp.get("razon_social",""),"fecha":iso,"motivo":"Legajo en licencia sin período fechado: validar retorno"})
            elif parse_date(emp.get("fecha_ingreso")) and parse_date(emp.get("fecha_ingreso"))>d:
                typ,ranges,confirmed="pendiente",[],False
            elif resting:
                ranges = []
            if not confirmed and typ=="laboral" and not missing:
                pending.append({"employee_id":eid,"nombre":emp_name,"local":branch,"area":emp.get("unidad_negocio",""),"razon_social":emp.get("razon_social",""),"fecha":iso,"motivo":"Turno simulado"})
            rec = {"employee_id":eid,"nombre":emp_name,"fecha":iso,"local":target,"origen":branch,"razon_social":emp.get("razon_social",""),"area":emp.get("unidad_negocio",""),"rol":emp.get("rol",""),"turno":label.replace("*","").strip(),"tipo":typ,"clase":shift_kind(label,ranges),"intervalos":ranges,"intervalos_programados":planned_ranges,"confirmado":bool(confirmed and valid),"identificado":bool(valid),"fuente":source if confirmed or (saved and saved.get("auto_generado")) else "Simulado","traslado":bool(tr and target!=branch),"vacacion":vacation.get("tipo") if vacation else None,"ausencia":aus.get("tipo") if aus else None,"solicitud_pendiente":bool(vacation and vacation.get("auto_pendiente")),"no_disponible":bool(emp.get("estado_laboral")=="Licencia" or (parse_date(emp.get("fecha_ingreso")) and parse_date(emp.get("fecha_ingreso"))>d)),"auto_generado":bool(saved and saved.get("auto_generado"))}
            shifts.append(rec)
            if tr and target!=branch:
                transfers.append({**rec,"seguro_revisado":bool(tr.get("seguro_revisado"))})
    for n, pos in enumerate(state.get("planner_unfilled_positions", [])):
        for d in dates:
            pending.append({**pos,"employee_id":f"UNFILLED-{n}","fecha":d.isoformat()})
    boundaries = set(range(0,1441,30))
    for s in shifts:
        for a,b in s["intervalos_programados"]:
            boundaries.update((a,b))
    for branch, rule in rules.items():
        for d in dates:
            for area in minimums_for_day(rules,state,branch,d):
                boundaries.update(opening_window(rule,d,area))
    points=sorted(boundaries)
    slots = [[a,b] for a,b in zip(points,points[1:])]
    coverage = []
    by_location_day=defaultdict(list)
    for s in shifts:
        by_location_day[(s["local"],s["fecha"])].append(s)
    for branch, rule in rules.items():
        for d in dates:
            iso=d.isoformat()
            minima=minimums_for_day(rules,state,branch,d)
            workers=by_location_day[(branch,iso)]
            by_area=defaultdict(list)
            for s in workers:
                area=coverage_area(s["area"],s["rol"],minima,area_matches)
                s["area_cobertura"]=area
                if area:
                    by_area[area].append(s)
            for area, minimum in minima.items():
                minimum=int(minimum)
                if minimum<=0: continue
                a0,b0=opening_window(rule,d,area)
                available=by_area[area]
                for a,b in slots:
                    if not (a>=a0 and b<=b0):
                        continue
                    active=[s for s in available if s["tipo"]=="laboral" and s["identificado"]
                            and not s.get("ausencia") and s["razon_social"]==rule.get("razon_social")
                            and any(x<=a and y>=b for x,y in s["intervalos"])]
                    real=[s for s in active if s["confirmado"]]
                    sim=[s for s in active if not s["confirmado"]]
                    coverage.append({"fecha":iso,"local":branch,"razon_social":rule.get("razon_social",""),"area":area,"inicio":a,"fin":b,"minimo":minimum,"confirmados":len(real),"proyectados":len(active),"deficit_confirmado":max(0,minimum-len(real)),"deficit_proyectado":max(0,minimum-len(active)),"nombres":[s["nombre"] for s in real],"simulados":[s["nombre"] for s in sim],"ausentes":[s["nombre"] for s in available if s["tipo"] in ("vacaciones","licencia","ausencia") or s.get("ausencia")]})
    return {"dates":[d.isoformat() for d in dates],"slots":slots,"shifts":shifts,"coverage":coverage,"pending":pending,"transfers":transfers,"rules":rules}


def transfer_impact(before:dict, after:dict, employee_id:str, iso:str, source:str, target:str) -> list[dict]:
    # Compare identical time intervals, not daily headcount.
    key=lambda x:(x["fecha"],x["local"],x["area"],x["inicio"],x["fin"])
    baseline={key(x):x for x in before["coverage"]}
    result=[]
    for item in after["coverage"]:
        if item["fecha"]!=iso or item["local"] not in (source,target):
            continue
        old=baseline.get(key(item))
        if not old or (old["confirmados"],old["proyectados"]) == (item["confirmados"],item["proyectados"]):
            continue
        result.append({**item,"antes_confirmados":old["confirmados"],"antes_proyectados":old["proyectados"],"antes_deficit":old["deficit_confirmado"],"empeora":item["deficit_confirmado"]>old["deficit_confirmado"] or item["deficit_proyectado"]>old["deficit_proyectado"]})
    return result
