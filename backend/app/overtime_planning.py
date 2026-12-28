"""Local planned overtime on the existing hours_extra ledger.

Intervals are separate from ordinary shifts. The side table adds planning and
decision metadata without rewriting pre-existing payroll rows or their schema.
"""
from contextlib import contextmanager
from datetime import date, datetime, timedelta
from pathlib import Path
import re
import sqlite3
import uuid

TABLE = "rrhh_horas_extra_plan"
SCHEMA = f"""CREATE TABLE IF NOT EXISTS {TABLE} (
    overtime_id INTEGER PRIMARY KEY REFERENCES horas_extra(id),
    request_id TEXT NOT NULL UNIQUE,
    inicio INTEGER NOT NULL,
    fin INTEGER NOT NULL,
    solicitante TEXT NOT NULL,
    revisor TEXT,
    decision_en TEXT,
    motivo_decision TEXT
)"""
REST_MINUTES = 12 * 60


def parse_interval(start, end):
    def parse(value):
        if not isinstance(value,str) or not re.fullmatch(r"\d{2}:\d{2}",value):
            raise ValueError("Usa horas HH:MM.")
        h,m=map(int,value.split(":"))
        if m>59 or h>24 or (h==24 and m):
            raise ValueError("Hora fuera de rango.")
        return h*60+m
    a,b=parse(start),parse(end)
    if not 0<=a<b<=1440:
        raise ValueError("El fin debe ser posterior al inicio, en la misma fecha. Si cruza medianoche, separa las fechas.")
    return a,b


def hhmm(n):
    return f"{n//60:02d}:{n%60:02d}"


def total_minutes(ranges):
    """Union, not sum of overlapping intervals."""
    merged=[]
    for a,b in sorted(ranges):
        if a>=b: continue
        if merged and a<=merged[-1][1]:
            merged[-1][1]=max(merged[-1][1],b)
        else:
            merged.append([a,b])
    return sum(b-a for a,b in merged)


def overlaps(a,b,x,y):
    return a<y and x<b


def evaluate(employee, day, a, b, shifts, existing, weekly_hours=48, exclude_id=None):
    """Validate a proposed block against the current, adjacent and weekly schedule.
    Operational daily/weekly and monthly/annual references warn; a known rest
    violation, an unavailable/unknown base or overlapping block prevents approval.
    """
    iso=day.isoformat()
    week=day-timedelta(days=day.weekday())
    by_day={s["fecha"]:s for s in shifts}
    base=by_day.get(iso)
    issues=[]
    def issue(code, message, blocking=False, prevents_request=False):
        issues.append({"codigo":code,"mensaje":message,"bloquea_aprobacion":blocking,"bloquea_solicitud":prevents_request})
    if employee.get("estado_laboral") in ("Desvinculado","Licencia") or employee.get("planner_provisional") or employee.get("estado_validacion") in ("Sin identificar","Posible duplicado"):
        issue("no_disponible","Trabajador no disponible o identidad pendiente.",True,True)
    if str(employee.get("disponible_horas_extra") or "").strip().lower()=="no":
        issue("no_disponible_extra","El legajo indica que no está disponible para horas extra.",True,True)
    regular=list((base or {}).get("intervalos") or [])
    if not base or base.get("tipo")!="laboral" or not regular or base.get("ausencia"):
        issue("sin_jornada","No hay jornada laboral disponible ese día. Revisa los turnos y ausencias.",True,True)
    elif not base.get("confirmado") or not base.get("identificado"):
        issue("jornada_no_confirmada","Confirma la jornada habitual antes de aprobar horas extra.",True)
    if any(overlaps(a,b,x,y) for x,y in regular):
        issue("solapa_jornada","Las horas extra se superponen con la jornada habitual.",True,True)

    approved={}
    legacy={}
    records=[r for r in existing if r.get("id")!=exclude_id and r.get("estado") in ("Pendiente","Aprobada")]
    for r in records:
        d=r["fecha"]; x,y=r.get("inicio"),r.get("fin")
        if x is None or y is None:
            if r["estado"]=="Aprobada":
                legacy[d]=legacy.get(d,0)+float(r.get("horas") or 0)*60
            if d==iso:
                issue("extra_sin_intervalo","Hay un registro de horas extra de ese día sin intervalo. Revísalo antes de añadir otro.",True,True)
            continue
        if d==iso and overlaps(a,b,x,y):
            issue("solapa_extra","Se superpone con otra solicitud pendiente o aprobada.",True,True)
        if r["estado"]=="Aprobada":
            approved.setdefault(d,[]).append([x,y])
    combined=regular+approved.get(iso,[])+[[a,b]]
    first=min(x for x,y in combined)
    last=max(y for x,y in combined)

    def neighboring(delta):
        other=day+timedelta(days=delta)
        k=other.isoformat()
        s=by_day.get(k)
        if not s or (s.get("tipo") in ("laboral","descanso","pendiente") and not s.get("confirmado")):
            issue("descanso_no_validado_"+str(delta),f"Horario del {k} sin confirmar: no se puede garantizar el descanso.",True)
        if legacy.get(k):
            issue("extra_vecina_sin_intervalo_"+str(delta),f"El {k} tiene horas extra aprobadas sin intervalo: descanso no verificable.",True)
        ranges=list((s or {}).get("intervalos") or [])+approved.get(k,[])
        if not ranges:return None
        return (1440+first-max(y for x,y in ranges)) if delta<0 else (1440+min(x for x,y in ranges)-last)
    before,after=neighboring(-1),neighboring(1)
    for gap,label,code in ((before,"anterior","descanso_anterior"),(after,"siguiente","descanso_siguiente")):
        if gap is not None and gap<REST_MINUTES:
            issue(code,f"Descanso con la jornada {label}: {max(0,gap)//60} h {max(0,gap)%60} min; mínimo de referencia 12 h.",True)

    normal=total_minutes(regular)
    daily=total_minutes(combined)+legacy.get(iso,0)
    weekly=0
    for offset in range(7):
        k=(week+timedelta(days=offset)).isoformat()
        ranges=list((by_day.get(k) or {}).get("intervalos") or [])+approved.get(k,[])
        if k==iso:ranges=ranges+[[a,b]]
        weekly+=total_minutes(ranges)+legacy.get(k,0)
    def accumulated(prefix):
        return round(sum(float(r.get("horas") or 0) for r in records if r["estado"]=="Aprobada" and r["fecha"].startswith(prefix))+(b-a)/60,2)
    monthly,yearly=accumulated(iso[:7]),accumulated(iso[:4])
    if daily>8*60:issue("referencia_diaria",f"La jornada total prevista supera 8 h ({daily/60:.2f} h). Revisar régimen aplicable.")
    if weekly>weekly_hours*60:issue("referencia_semanal",f"La semana prevista supera {weekly_hours:g} h ({weekly/60:.2f} h). Revisar régimen aplicable.")
    if monthly>30:issue("referencia_mensual",f"Horas extra previstas del mes: {monthly:g} h; supera referencia de 30 h.")
    if yearly>200:issue("referencia_anual",f"Horas extra previstas del año: {yearly:g} h; supera referencia de 200 h.")
    return {"fecha":iso,"jornada":(base or {}).get("turno"),"jornada_confirmada":bool(base and base.get("confirmado")),
            "intervalos_habituales":[[hhmm(x),hhmm(y)] for x,y in regular],
            "local":(base or {}).get("local") or employee.get("local"),
            "horas_habituales":round(normal/60,2),"horas_extra":round((b-a)/60,2),
            "horas_totales_dia":round(daily/60,2),"horas_totales_semana":round(weekly/60,2),
            "horas_extra_mes":monthly,"horas_extra_anio":yearly,
            "descanso_anterior_min":before,"descanso_siguiente_min":after,
            "alertas":issues,"puede_solicitar":not any(i["bloquea_solicitud"] for i in issues),
            "puede_aprobar":not any(i["bloquea_aprobacion"] for i in issues)}


@contextmanager
def connect(path, write=False):
    path=Path(path).resolve()
    if not path.is_file():
        raise ValueError("No se encontró la base SQLite local. Inicia el backend.")
    db=sqlite3.connect(path.as_uri()+"?mode=rw",uri=True,timeout=10)
    db.row_factory=sqlite3.Row
    try:
        db.execute("PRAGMA foreign_keys=ON")
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='horas_extra'").fetchone():
            raise ValueError("Falta la tabla de horas extra existente. Inicia el backend.")
        if write:db.execute(SCHEMA)
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:db.close()


def has_metadata(db):
    return bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(TABLE,)).fetchone())


def entries(db, employee_id=None, start=None, end=None):
    if has_metadata(db):
        sql=f"SELECT h.*,p.inicio,p.fin,p.request_id,p.solicitante,p.revisor,p.decision_en,p.motivo_decision FROM horas_extra h LEFT JOIN {TABLE} p ON p.overtime_id=h.id"
    else:
        sql="SELECT h.*,NULL AS inicio,NULL AS fin,NULL AS request_id,NULL AS solicitante,NULL AS revisor,NULL AS decision_en,NULL AS motivo_decision FROM horas_extra h"
    options=[];values=[]
    for field,op,value in (("employee_id","=",employee_id),("fecha",">=",start),("fecha","<=",end)):
        if value is not None:options.append(f"h.{field}{op}?");values.append(value)
    if options:sql+=" WHERE "+" AND ".join(options)
    return [dict(r) for r in db.execute(sql+" ORDER BY h.fecha,h.id",values)]


def planned_id(db,item_id):
    return has_metadata(db) and bool(db.execute(f"SELECT 1 FROM {TABLE} WHERE overtime_id=?",(item_id,)).fetchone())


def insert_request(db, request_id, employee, day, a, b, note, requester, review, recargo, base):
    request_id=str(uuid.UUID(request_id))
    prior=db.execute(f"SELECT overtime_id FROM {TABLE} WHERE request_id=?",(request_id,)).fetchone()
    if prior:
        r=next((r for r in entries(db,employee["id"]) if r["id"]==prior[0]),None)
        if r and (r["fecha"],r["inicio"],r["fin"],r["justificacion"],r["solicitante"])==(day.isoformat(),a,b,note,requester):
            return r["id"]
        raise ValueError("El identificador ya corresponde a otra solicitud.")
    if not review["puede_solicitar"]:raise ValueError("La solicitud tiene conflictos. Revisa la previsualización.")
    hours=round((b-a)/60,2)
    vh=round(base*(1.5 if recargo==50 else 2),2)
    now=datetime.now().isoformat(timespec="seconds")
    cursor=db.execute("""INSERT INTO horas_extra
      (employee_id,nombre,razon_social,local,unidad_negocio,fecha,mes,horas,recargo_pct,valor_hora_base,valor_hora_extra,costo_total_ars,justificacion,estado,creado_en)
      VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,'Pendiente',?)""",
      (employee["id"],employee.get("nombre") or employee["id"],employee.get("razon_social",""),review["local"],employee.get("unidad_negocio",""),day.isoformat(),day.strftime("%Y-%m"),hours,recargo,base,vh,round(vh*(b-a)/60,2),note,now))
    item=cursor.lastrowid
    db.execute(f"INSERT INTO {TABLE}(overtime_id,request_id,inicio,fin,solicitante) VALUES(?,?,?,?,?)",(item,request_id,a,b,requester))
    return item


def decide(db,item_id,status,reviewer,reason,ack,review=None):
    row=next((r for r in entries(db) if r["id"]==item_id),None)
    if not row:raise ValueError("Solicitud no encontrada.")
    if status not in ("Aprobada","Rechazada"):raise ValueError("Estado inválido.")
    if row["estado"]!="Pendiente":raise ValueError("La solicitud ya fue resuelta.")
    if not row.get("request_id"):
        if status=="Aprobada":raise ValueError("Registro antiguo sin intervalo; recházalo y crea una solicitud con horario exacto.")
        # Keep history; no fabricated interval. Store only a rejection note on legacy.
        db.execute("UPDATE horas_extra SET estado=?,justificacion=? WHERE id=?",(status,(row.get("justificacion") or "")+f" | Rechazo registrado por {reviewer}: {reason}",item_id))
        return
    if status=="Aprobada":
        if not review or not review["puede_aprobar"]:raise ValueError("No se puede aprobar: hay conflictos de jornada o descanso. Revisa el horario vigente.")
        if review["alertas"] and not ack:raise ValueError("Confirma la revisión de las advertencias antes de aprobar.")
        if row["local"]!=review["local"]:raise ValueError("Cambió la sucursal programada. Rechaza y vuelve a solicitar.")
    if status=="Aprobada" and "valor_hora_base" in review:
        base=review["valor_hora_base"];rate=review["recargo_pct"]
        db.execute("UPDATE horas_extra SET recargo_pct=?,valor_hora_base=?,valor_hora_extra=?,costo_total_ars=? WHERE id=?",
                   (rate,base,round(base*(1.5 if rate==50 else 2),2),review["costo_estimado_ars"] or 0,item_id))
    db.execute("UPDATE horas_extra SET estado=? WHERE id=?",(status,item_id))
    db.execute(f"UPDATE {TABLE} SET revisor=?,decision_en=?,motivo_decision=? WHERE overtime_id=?",
               (reviewer,datetime.now().isoformat(timespec="seconds"),reason,item_id))


# --- Equivalentes SQLAlchemy para Azure SQL (y cualquier motor configurado en DATABASE_URL) ---

def _ensure_sql_tables():
    from app.database import Base, engine
    Base.metadata.create_all(bind=engine)


def entries_sql(employee_id=None, start=None, end=None):
    from app.database import HoraExtraPlanSQL, HoraExtraSQL, SessionLocal

    _ensure_sql_tables()
    db = SessionLocal()
    try:
        q = db.query(HoraExtraSQL, HoraExtraPlanSQL).outerjoin(
            HoraExtraPlanSQL, HoraExtraPlanSQL.overtime_id == HoraExtraSQL.id
        )
        if employee_id is not None:
            q = q.filter(HoraExtraSQL.employee_id == employee_id)
        if start is not None:
            q = q.filter(HoraExtraSQL.fecha >= start)
        if end is not None:
            q = q.filter(HoraExtraSQL.fecha <= end)
        q = q.order_by(HoraExtraSQL.fecha.asc(), HoraExtraSQL.id.asc())
        out = []
        for h, p in q.all():
            out.append(
                {
                    "id": h.id,
                    "employee_id": h.employee_id,
                    "nombre": h.nombre,
                    "razon_social": h.razon_social,
                    "local": h.local,
                    "unidad_negocio": h.unidad_negocio,
                    "fecha": h.fecha,
                    "mes": h.mes,
                    "horas": h.horas,
                    "recargo_pct": h.recargo_pct,
                    "valor_hora_base": h.valor_hora_base,
                    "valor_hora_extra": h.valor_hora_extra,
                    "costo_total_ars": h.costo_total_ars,
                    "justificacion": h.justificacion,
                    "estado": h.estado,
                    "creado_en": h.creado_en.isoformat() if hasattr(h.creado_en, "isoformat") and h.creado_en else str(h.creado_en or ""),
                    "inicio": p.inicio if p else None,
                    "fin": p.fin if p else None,
                    "request_id": p.request_id if p else None,
                    "solicitante": p.solicitante if p else None,
                    "revisor": p.revisor if p else None,
                    "decision_en": p.decision_en if p else None,
                    "motivo_decision": p.motivo_decision if p else None,
                }
            )
        return out
    finally:
        db.close()


def planned_id_sql(item_id):
    from app.database import HoraExtraPlanSQL, SessionLocal

    _ensure_sql_tables()
    db = SessionLocal()
    try:
        return db.query(HoraExtraPlanSQL).filter_by(overtime_id=item_id).first() is not None
    finally:
        db.close()


def insert_request_sql(request_id, employee, day, a, b, note, requester, review, recargo, base):
    from app.database import HoraExtraPlanSQL, HoraExtraSQL, SessionLocal

    _ensure_sql_tables()
    request_id = str(uuid.UUID(request_id))
    db = SessionLocal()
    try:
        prior = db.query(HoraExtraPlanSQL).filter_by(request_id=request_id).first()
        if prior:
            h = db.query(HoraExtraSQL).filter_by(id=prior.overtime_id).first()
            if h and (h.fecha, prior.inicio, prior.fin, h.justificacion, prior.solicitante) == (
                day.isoformat(),
                a,
                b,
                note,
                requester,
            ):
                return h.id
            raise ValueError("El identificador ya corresponde a otra solicitud.")
        if not review["puede_solicitar"]:
            raise ValueError("La solicitud tiene conflictos. Revisa la previsualización.")
        hours = round((b - a) / 60, 2)
        vh = round(base * (1.5 if recargo == 50 else 2), 2)
        rec = HoraExtraSQL(
            employee_id=employee["id"],
            nombre=employee.get("nombre") or employee["id"],
            razon_social=employee.get("razon_social", ""),
            local=review["local"],
            unidad_negocio=employee.get("unidad_negocio", ""),
            fecha=day.isoformat(),
            mes=day.strftime("%Y-%m"),
            horas=hours,
            recargo_pct=recargo,
            valor_hora_base=base,
            valor_hora_extra=vh,
            costo_total_ars=round(vh * (b - a) / 60, 2),
            justificacion=note,
            estado="Pendiente",
        )
        db.add(rec)
        db.flush()
        db.add(
            HoraExtraPlanSQL(
                overtime_id=rec.id,
                request_id=request_id,
                inicio=a,
                fin=b,
                solicitante=requester,
            )
        )
        db.commit()
        return rec.id
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def decide_sql(item_id, status, reviewer, reason, ack, review=None):
    from app.database import HoraExtraPlanSQL, HoraExtraSQL, SessionLocal

    _ensure_sql_tables()
    db = SessionLocal()
    try:
        h = db.query(HoraExtraSQL).filter_by(id=item_id).first()
        if not h:
            raise ValueError("Solicitud no encontrada.")
        if status not in ("Aprobada", "Rechazada"):
            raise ValueError("Estado inválido.")
        if h.estado != "Pendiente":
            raise ValueError("La solicitud ya fue resuelta.")
        p = db.query(HoraExtraPlanSQL).filter_by(overtime_id=item_id).first()
        if not p:
            if status == "Aprobada":
                raise ValueError("Registro antiguo sin intervalo; recházalo y crea una solicitud con horario exacto.")
            h.estado = status
            h.justificacion = (h.justificacion or "") + f" | Rechazo registrado por {reviewer}: {reason}"
            db.commit()
            return
        if status == "Aprobada":
            if not review or not review["puede_aprobar"]:
                raise ValueError("No se puede aprobar: hay conflictos de jornada o descanso. Revisa el horario vigente.")
            if review["alertas"] and not ack:
                raise ValueError("Confirma la revisión de las advertencias antes de aprobar.")
            if h.local != review["local"]:
                raise ValueError("Cambió la sucursal programada. Rechaza y vuelve a solicitar.")
            if "valor_hora_base" in review:
                base = review["valor_hora_base"]
                rate = review["recargo_pct"]
                h.recargo_pct = rate
                h.valor_hora_base = base
                h.valor_hora_extra = round(base * (1.5 if rate == 50 else 2), 2)
                h.costo_total_ars = review["costo_estimado_ars"] or 0
        h.estado = status
        p.revisor = reviewer
        p.decision_en = datetime.now().isoformat(timespec="seconds")
        p.motivo_decision = reason
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
