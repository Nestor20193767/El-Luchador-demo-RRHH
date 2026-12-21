from datetime import date, timedelta
from calendar import monthrange
from collections import defaultdict
from io import BytesIO
from typing import Any
from fastapi import APIRouter, HTTPException
from fastapi.responses import Response
from pydantic import BaseModel
from app.lct import hoy_ar
from app.planner_engine import build_plan, monday, intervals, hhmm, transfer_impact
from app.routers import rrhh

router = APIRouter(prefix="/api/v1/planner", tags=["Planificador operativo"])


def parse_date(s: str) -> date:
    try:
        return date.fromisoformat(s)
    except (TypeError, ValueError):
        raise HTTPException(400, "Fecha inválida (AAAA-MM-DD).")


def plan(dates: list[date], *, extra_transfer=None, state=None):
    return build_plan(rrhh.get_all_employees(), dates, rrhh.get_branch_rules_settings(),
                      rrhh.store.data if state is None else state, rrhh._turno_base,
                      rrhh._match_area_rule, extra_transfer=extra_transfer)


def week_dates(start: str | None) -> list[date]:
    d = monday(parse_date(start) if start else hoy_ar())
    return [d + timedelta(days=i) for i in range(7)]


@router.get("/week")
def get_week(start: str | None = None):
    return plan(week_dates(start))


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
    before = plan([d])
    current = next((s for s in before["shifts"] if s["employee_id"]==emp["id"]),None)
    if not current or current["tipo"]!="laboral" or not current["intervalos"] or not current["identificado"]:
        raise HTTPException(400,"El trabajador no tiene un turno laboral válido para trasladar ese día.")
    source = current["local"]
    if source==payload.destino:
        raise HTTPException(400,"El destino ya es la sucursal asignada.")
    after=plan([d],extra_transfer=payload.model_dump())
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


@router.get("/vacations")
def vacation_calendar(month: str):
    try:
        first=date.fromisoformat(month+"-01")
    except ValueError:
        raise HTTPException(400,"Mes inválido (AAAA-MM).")
    dates=[first+timedelta(days=i) for i in range(monthrange(first.year,first.month)[1])]
    data=plan(dates)
    # Include pending requests from BOTH vacations and public /solicitar employee_requests as a hypothetical scenario.
    state = dict(rrhh.store.data)
    pending_vac = [dict(v) for v in state.get("vacations", []) if v.get("estado") == "Pendiente" and "vacacion" in str(v.get("tipo", "")).lower()]
    pending_req = [
        {
            "employee_id": r.get("employee_id"),
            "inicio": r.get("fecha_inicio", ""),
            "fin": r.get("fecha_fin") or r.get("fecha_inicio", ""),
            "estado": "Aprobada",
            "tipo": r.get("tipo", "Vacaciones LCT"),
        }
        for r in state.get("employee_requests", [])
        if r.get("estado") == "Pendiente" and "vacacion" in str(r.get("tipo", "")).lower() and r.get("fecha_inicio")
    ]
    state["vacations"] = [
        {**v, "estado": "Aprobada"} if v in pending_vac else dict(v)
        for v in state.get("vacations", [])
    ] + pending_req
    projected = plan(dates, state=state) if (pending_vac or pending_req) else data
    approved=[s for s in data["shifts"] if s["tipo"]=="vacaciones"]
    proposed=[s for s in projected["shifts"] if s["tipo"]=="vacaciones" and not any(a["employee_id"]==s["employee_id"] and a["fecha"]==s["fecha"] for a in approved)]
    baseline_state=dict(rrhh.store.data)
    baseline_state["vacations"]=[v for v in baseline_state.get("vacations",[]) if "vacacion" not in str(v.get("tipo","")).lower()]
    baseline=plan(dates,state=baseline_state)
    k=lambda x:(x["fecha"],x["local"],x["area"],x["inicio"],x["fin"])
    by_key={k(x):x for x in baseline["coverage"]}
    conflicts=[]
    for c in projected["coverage"]:
        prior=by_key.get(k(c))
        if prior and (c["deficit_proyectado"]>prior["deficit_proyectado"] or c["deficit_confirmado"]>prior["deficit_confirmado"]):
            if any(v["fecha"]==c["fecha"] and v["local"]==c["local"] and rrhh._match_area_rule(v["area"],v["rol"],c["area"]) for v in approved+proposed):
                conflicts.append({**c,"antes_confirmados":prior["confirmados"],"antes_proyectados":prior["proyectados"]})

    return {"dates":[d.isoformat() for d in dates],"aprobadas":approved,"pendientes":proposed,"conflictos":conflicts}


@router.get("/pdf")
def export_pdf(start: str, razon_social: str|None=None, local:str|None=None, areas:str|None=None, employee_id:str|None=None, incluir_vacaciones:bool=False):
    from fpdf import FPDF
    p=plan(week_dates(start))
    selected=set(areas.split("|")) if areas else set()
    rows=defaultdict(dict)
    for s in p["shifts"]:
        if razon_social and razon_social!="Todas" and s["razon_social"]!=razon_social:continue
        if not employee_id and local and local!="Todas" and s["local"]!=local:continue
        if employee_id and s["employee_id"]!=employee_id:continue
        if not employee_id and selected and s["area"] not in selected:continue
        rows[(s["employee_id"],s["nombre"],s["origen"],s["area"])][s["fecha"]]=s
    if not rows:
        raise HTTPException(404,"No hay horarios para los filtros seleccionados.")
    pdf=FPDF(orientation="L",format="A4")
    pdf.set_auto_page_break(True,margin=12)
    pdf.set_margins(10,10,10)
    clean=lambda x:str(x).replace("–","-").replace("—","-").replace("→",">").encode("latin-1","replace").decode("latin-1")
    def header():
        pdf.add_page()
        pdf.set_font("Helvetica","B",17)
        pdf.set_text_color(23,49,74)
        pdf.cell(0,10,"EL LUCHADOR | Horario semanal",new_x="LMARGIN",new_y="NEXT")
        pdf.set_font("Helvetica","",10)
        pdf.cell(0,7,clean(f"{p['dates'][0]} al {p['dates'][-1]} | {razon_social or 'Todas'} / {local or 'Todas'}"),new_x="LMARGIN",new_y="NEXT")
        pdf.multi_cell(0,5,"Simulado = turno pendiente de validar; no representa cobertura confirmada.",new_x="LMARGIN",new_y="NEXT")
        pdf.set_fill_color(23,49,74);pdf.set_text_color(255);pdf.set_font("Helvetica","B",9)
        pdf.cell(53,9,"Trabajador / Area",border=1,fill=True)
        for d in p["dates"]:
            pdf.cell(32,9,clean(date.fromisoformat(d).strftime("%d/%m")),border=1,fill=True)
        pdf.ln();pdf.set_text_color(30,41,59)
    header()
    for (_,name,branch,area), rec in sorted(rows.items(),key=lambda x:(x[0][2],x[0][3],x[0][1])):
        if pdf.get_y()+29>pdf.h-12:header()
        y=pdf.get_y(); x=10
        pdf.set_font("Helvetica","B",8)
        pdf.rect(x,y,53,29)
        pdf.set_xy(x+1,y+2);pdf.multi_cell(51,4,clean(f"{name}\n{branch}\n{area}"))
        x+=53
        for d in p["dates"]:
            s=rec.get(d)
            pdf.set_draw_color(180,190,200);pdf.rect(x,y,32,29)
            label="—"
            if s:
                if s["tipo"]=="laboral":
                    label="\n".join([*(f"{hhmm(a)}-{hhmm(b)}" for a,b in s["intervalos"]),s["clase"],"Simulado" if not s["confirmado"] else "",s["local"] if s["traslado"] else ""]).strip()
                elif s["tipo"] in ("vacaciones","licencia"):
                    label="Vacaciones" if incluir_vacaciones else "No asignado"
                else:label=s["tipo"].capitalize()
            pdf.set_font("Helvetica","",8)
            pdf.set_xy(x+1,y+2);pdf.multi_cell(30,4,clean(label))
            x+=32
        pdf.set_xy(10,y+29)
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


@router.post("/confirm-branch")
def confirm_branch_week(payload: ConfirmBranchPayload):
    """Confirma en lote todos los turnos simulados de una sucursal para la semana indicada."""
    dates = week_dates(payload.start)
    p = plan(dates)
    assignments = rrhh.store.data.setdefault("planner_assignments", {})
    confirmed_count = 0
    for s in p["shifts"]:
        if s["local"] != payload.local or not s["identificado"] or s["tipo"] != "laboral" or s["confirmado"]:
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
def get_cleaning(start:str, incluir_simulados:bool=False, feriados_cerrados:bool=True, manana:str="08:00", tarde:str="14:00"):
    from app.cleaning import cleaning_week
    from app.planner_engine import mins
    try:a,b=mins(manana),mins(tarde)
    except (TypeError,ValueError):raise HTTPException(400,"Horario de limpieza inválido.")
    if a>=b or b>=1440:raise HTTPException(400,"El turno de mañana debe ser anterior al de tarde.")
    p=plan(week_dates(start))
    return {"dates":p["dates"],"sheets":cleaning_week(p,allow_simulated=incluir_simulados,close_holidays=feriados_cerrados,morning=a,afternoon=b)}


@router.get("/cleaning/pdf")
def export_cleaning(start:str, local:str|None=None, razon_social:str|None=None, tipo:str|None=None, incluir_simulados:bool=False, feriados_cerrados:bool=True, manana:str="08:00", tarde:str="14:00"):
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
                    pdf.multi_cell(46,4,clean((c["nombre"] or "Pendiente")+("\nSIMULADO" if c["simulado"] else "")))
                    pdf.set_xy(x+48,y);pdf.cell(46,h,"",border=1)
            pdf.set_xy(10,y+h)
        pdf.ln(4);pdf.set_font("Helvetica","",9)
        pdf.multi_cell(277,4,"Firmar una vez realizada la limpieza. Pendiente: falta responsable confirmado. Simulado: requiere validación antes de imprimir para uso operativo.")
    if not added:raise HTTPException(404,"No hay planillas para esa selección.")
    return Response(bytes(pdf.output()),media_type="application/pdf",headers={"Content-Disposition":f'attachment; filename="Limpieza_{result["dates"][0]}.pdf"'})
