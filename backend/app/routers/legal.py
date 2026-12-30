"""Confidential case management. Local-only until authenticated server access is designed."""
import json
import os
import re
import uuid
from pathlib import Path
from threading import RLock
from urllib.parse import quote, urlsplit
from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field
from app.config import BASE_DIR, RAZONES_SOCIALES, SUCURSALES_INFO
from app.database import DATABASE_URL, SessionLocal, engine
from app.lct import hoy_ar
from app.legal_registry import (LegalBase, LegalCaseSQL, LegalEventSQL, LegalAttachmentSQL,
    LegalTaskSQL, LegalMovementSQL, STAGES, EVENT_TYPES, MOVEMENTS, timestamp,
    cents, ars, parse_iso, reserve, movement_dict, case_payload)

MAX_BYTES = 10 * 1024 * 1024
PRIVATE_DIR = BASE_DIR / "data" / "legal_uploads"
LOCK = RLock()


def local_guard(request: Request, response: Response):
    """Reject network/cloud access and cross-origin browser pages.

    Existing RRHH auth is not a verified backend legal-data permission boundary.
    No cloud access is offered by this local patch, even if it is later deployed.
    """
    response.headers["Cache-Control"]="no-store"
    origin = request.headers.get("origin")
    local_hosts = {"127.0.0.1", "::1", "localhost"}
    if (not DATABASE_URL.startswith("sqlite:") or os.getenv("WEBSITE_SITE_NAME")
            or os.getenv("RRHH_LEGAL_DISABLED") == "1"
            or not request.client or request.client.host not in local_hosts
            or request.url.hostname not in local_hosts
            or request.headers.get("sec-fetch-site")=="cross-site"):
        raise HTTPException(403, "Gestión legal está habilitada únicamente en el entorno local privado.")
    if origin:
        try: parsed = urlsplit(origin)
        except ValueError: raise HTTPException(403,"Origen no autorizado.") from None
        if parsed.scheme not in ("http","https") or parsed.hostname not in local_hosts:
            raise HTTPException(403, "Origen no autorizado.")

router=APIRouter(prefix="/api/v1/legal",tags=["Gestión legal local"],dependencies=[Depends(local_guard)])


def tables():
    # Additive, no seed, no modifications to existing payroll/employee rows.
    LegalBase.metadata.create_all(bind=engine,tables=[m.__table__ for m in
        (LegalCaseSQL,LegalEventSQL,LegalAttachmentSQL,LegalTaskSQL,LegalMovementSQL)])


def uid(prefix):
    return prefix+"-"+uuid.uuid4().hex


def require_case(db, case_id):
    row=db.get(LegalCaseSQL,case_id)
    if not row: raise HTTPException(404,"Expediente no encontrado.")
    return row


def require_open(row):
    if row.fase=="Cerrado":
        raise HTTPException(409,"El expediente está cerrado. Reabrilo para registrar nuevos movimientos.")


def event(db,row,tipo,fecha,detalle):
    e=LegalEventSQL(id=uid("EV"),caso_id=row.id,tipo=tipo,fecha=fecha,detalle=detalle,creado_en=timestamp())
    db.add(e)
    return e


def fields(obj,keys):
    return {k:getattr(obj,k) for k in keys}


def movements(db,case_id):
    return [movement_dict(m) for m in db.query(LegalMovementSQL).filter_by(caso_id=case_id)
            .order_by(LegalMovementSQL.creado_en,LegalMovementSQL.id).all()]


def present(db,row,detail=False):
    payload=case_payload(row)
    ms=movements(db,row.id)
    tasks=db.query(LegalTaskSQL).filter_by(caso_id=row.id).order_by(LegalTaskSQL.creado_en).all()
    data={**payload,**fields(row,("id","version","razon_social","local","fase","creado_en","actualizado_en")),
          "reserva":reserve(payload,ms,hoy_ar()),
          "tareas_pendientes":sum(not t.completada for t in tasks),
          "tareas_vencidas":sum(bool(not t.completada and t.fecha_limite and t.fecha_limite<hoy_ar().isoformat()) for t in tasks)}
    if detail:
        docs=db.query(LegalAttachmentSQL).filter_by(caso_id=row.id).order_by(LegalAttachmentSQL.creado_en).all()
        data.update(eventos=[{**fields(e,("id","tipo","fecha","detalle","creado_en")),
                         "adjuntos":[fields(d,("id","nombre","tipo","bytes","creado_en")) for d in docs if d.evento_id==e.id]}
                 for e in db.query(LegalEventSQL).filter_by(caso_id=row.id).order_by(LegalEventSQL.fecha.desc(),LegalEventSQL.creado_en.desc()).all()],
                    tareas=[{**fields(t,("id","tarea","fecha_limite","completada_en","creado_en")),"completada":bool(t.completada)} for t in tasks],
                    movimientos=ms)
    return data


class CaseInput(BaseModel):
    razon_social: str
    local: str | None = None
    reclamante: str = Field(min_length=1,max_length=200)
    asunto: str = Field(min_length=1,max_length=200)
    reclamo: str = Field(min_length=1,max_length=10000)
    fecha_apertura: str
    fase: str = "Negociación"
    abogado: str = Field(default="",max_length=200)
    demandados: str = Field(default="",max_length=1200)
    juzgado: str = Field(default="",max_length=300)
    expediente: str = Field(default="",max_length=200)
    estimado_ars: str | None = None
    minimo_ars: str | None = None
    maximo_ars: str | None = None
    fecha_estimacion: str | None = None
    nota_estimacion: str = Field(default="",max_length=2000)
    fecha_objetivo: str | None = None
    version: int | None = None


def clean_case(payload):
    if payload.razon_social not in RAZONES_SOCIALES or payload.fase not in STAGES:
        raise HTTPException(400,"Razón social o etapa inválida.")
    local=payload.local or None
    if local and SUCURSALES_INFO.get(local,{}).get("razon_social")!=payload.razon_social:
        raise HTTPException(400,"La sucursal no corresponde a la razón social.")
    text={k:getattr(payload,k).strip() for k in ("reclamante","asunto","reclamo","abogado","demandados","juzgado","expediente","nota_estimacion")}
    if not all(text[k] for k in ("reclamante","asunto","reclamo")):
        raise HTTPException(400,"Completa reclamante, asunto y reclamo.")
    try:
        a,b,c=cents(payload.minimo_ars),cents(payload.estimado_ars),cents(payload.maximo_ars)
        if (a is not None and b is not None and a>b) or (c is not None and b is not None and b>c) or (a is not None and c is not None and a>c):
            raise ValueError("El estimado debe estar dentro del rango informado.")
        text.update(fecha_apertura=parse_iso(payload.fecha_apertura,required=True),
                    fecha_estimacion=parse_iso(payload.fecha_estimacion),fecha_objetivo=parse_iso(payload.fecha_objetivo),
                    minimo_centavos=a,estimado_centavos=b,maximo_centavos=c)
    except ValueError as exc:
        raise HTTPException(400,str(exc)) from exc
    if text["fecha_apertura"]>hoy_ar().isoformat():
        raise HTTPException(400,"La fecha de apertura no puede ser futura.")
    if text["fecha_estimacion"] and text["fecha_estimacion"]>hoy_ar().isoformat():
        raise HTTPException(400,"La fecha de estimación no puede ser futura.")
    return local,text


@router.get("/cases")
def list_cases(razon_social: str | None = None, local: str | None = None):
    tables()
    with SessionLocal() as db:
        query=db.query(LegalCaseSQL)
        if razon_social and razon_social!="Todas":query=query.filter_by(razon_social=razon_social)
        if local and local!="Todas":query=query.filter_by(local=local)
        return {"items":[present(db,row) for row in query.order_by(LegalCaseSQL.actualizado_en.desc()).all()]}


@router.get("/cases/{case_id}")
def get_case(case_id: str):
    tables()
    with SessionLocal() as db:return present(db,require_case(db,case_id),True)


@router.post("/cases")
def create_case(payload: CaseInput):
    tables()
    local,data=clean_case(payload)
    with LOCK,SessionLocal() as db:
        ts=timestamp()
        row=LegalCaseSQL(id=uid("LEG"),version=1,razon_social=payload.razon_social,local=local,
                         fase=payload.fase,payload_json=json.dumps(data,ensure_ascii=False),creado_en=ts,actualizado_en=ts)
        db.add(row);db.flush()
        event(db,row,"Apertura del expediente",data["fecha_apertura"],"Expediente registrado · "+payload.fase)
        db.commit()
        return present(db,row,True)


@router.put("/cases/{case_id}")
def update_case(case_id: str,payload: CaseInput):
    tables()
    local,data=clean_case(payload)
    with LOCK,SessionLocal() as db:
        row=require_case(db,case_id)
        if payload.version!=row.version:raise HTTPException(409,"El expediente cambió. Volvé a cargarlo.")
        old=case_payload(row)
        changed=[k for k in data if data[k]!=old.get(k)]
        if row.razon_social!=payload.razon_social:changed.append("razón social")
        if row.local!=local:changed.append("sucursal")
        if row.fase!=payload.fase:
            event(db,row,"Cambio de etapa",hoy_ar().isoformat(),row.fase+" → "+payload.fase)
        if changed:
            event(db,row,"Actualización de ficha",hoy_ar().isoformat(),"Campos actualizados: "+", ".join(changed))
        if any(k in changed for k in ("estimado_centavos","minimo_centavos","maximo_centavos","fecha_objetivo")):
            event(db,row,"Cambio de previsión",hoy_ar().isoformat(),
                f"Estimación anterior: {ars(old.get('estimado_centavos')) or 'Sin estimar'} ARS; nueva: {ars(data['estimado_centavos']) or 'Sin estimar'} ARS. Objetivo: {data['fecha_objetivo'] or 'Sin fecha'}.")
        row.razon_social=payload.razon_social;row.local=local;row.fase=payload.fase
        row.payload_json=json.dumps(data,ensure_ascii=False);row.version+=1;row.actualizado_en=timestamp()
        db.commit()
        return present(db,row,True)


class EventInput(BaseModel):
    tipo: str
    fecha: str
    detalle: str = Field(min_length=1,max_length=10000)


@router.post("/cases/{case_id}/events")
def add_event(case_id:str,payload:EventInput):
    tables()
    try:fecha=parse_iso(payload.fecha,required=True)
    except ValueError as exc:raise HTTPException(400,str(exc)) from exc
    if payload.tipo not in EVENT_TYPES or not payload.detalle.strip():
        raise HTTPException(400,"Tipo o detalle inválido.")
    with LOCK,SessionLocal() as db:
        row=require_case(db,case_id);require_open(row)
        e=event(db,row,payload.tipo,fecha,payload.detalle.strip());row.actualizado_en=timestamp()
        db.commit()
        return {"id":e.id}


def file_kind(name,content):
    ext=Path(name).suffix.lower()
    signatures={
        ".pdf":("application/pdf",content.startswith(b"%PDF-")),
        ".png":("image/png",content.startswith(b"\x89PNG\r\n\x1a\n")),
        ".jpg":("image/jpeg",content.startswith(b"\xff\xd8\xff")),
        ".jpeg":("image/jpeg",content.startswith(b"\xff\xd8\xff")),
        ".webp":("image/webp",content.startswith(b"RIFF") and content[8:12]==b"WEBP"),
    }
    kind=signatures.get(ext)
    if not kind or not kind[1]:raise HTTPException(400,"Usa PDF, PNG, JPG o WEBP con formato válido.")
    return kind[0]


@router.post("/cases/{case_id}/events/{event_id}/attachments")
async def upload_attachment(case_id:str,event_id:str,file:UploadFile=File(...)):
    tables()
    content=await file.read(MAX_BYTES+1)
    await file.close()
    if not content or len(content)>MAX_BYTES:raise HTTPException(400,"Archivo vacío o mayor a 10 MB.")
    name=re.split(r"[/\\]",file.filename or "documento.pdf")[-1][:255]
    name="".join(c for c in name if c.isprintable())
    mime=file_kind(name,content)
    with LOCK,SessionLocal() as db:
        row=require_case(db,case_id);require_open(row)
        if not db.query(LegalEventSQL).filter_by(caso_id=case_id,id=event_id).first():
            raise HTTPException(404,"El evento no pertenece a este expediente.")
        doc_id=uid("DOC")
        # Generated path, never derive path from user input or upload name.
        PRIVATE_DIR.mkdir(parents=True,exist_ok=True)
        path=PRIVATE_DIR/doc_id
        try:
            with path.open("xb") as fh:fh.write(content)
            os.chmod(path,0o600)
            db.add(LegalAttachmentSQL(id=doc_id,caso_id=case_id,evento_id=event_id,
                nombre=name,tipo=mime,bytes=len(content),creado_en=timestamp()))
            row.actualizado_en=timestamp()
            db.commit()
        except Exception:
            path.unlink(missing_ok=True)
            raise
        return {"id":doc_id,"nombre":name}


@router.get("/cases/{case_id}/attachments/{doc_id}")
def download_attachment(case_id:str,doc_id:str):
    tables()
    with SessionLocal() as db:
        rec=db.query(LegalAttachmentSQL).filter_by(caso_id=case_id,id=doc_id).first()
        if not rec or not re.fullmatch(r"DOC-[a-f0-9]{32}",rec.id):
            raise HTTPException(404,"Adjunto no encontrado.")
        path=PRIVATE_DIR/rec.id
        if not path.is_file():raise HTTPException(404,"Archivo no disponible en esta computadora.")
        return Response(path.read_bytes(),media_type=rec.tipo,
            headers={"Content-Disposition":"attachment; filename*=UTF-8''"+quote(rec.nombre),
                     "Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})


class TaskInput(BaseModel):
    tarea:str=Field(min_length=1,max_length=500)
    fecha_limite:str|None=None

@router.post("/cases/{case_id}/tasks")
def add_task(case_id:str,payload:TaskInput):
    tables()
    try:deadline=parse_iso(payload.fecha_limite)
    except ValueError as exc:raise HTTPException(400,str(exc)) from exc
    if not payload.tarea.strip():raise HTTPException(400,"Indica una tarea.")
    with LOCK,SessionLocal() as db:
        row=require_case(db,case_id);require_open(row)
        db.add(LegalTaskSQL(id=uid("TSK"),caso_id=row.id,tarea=payload.tarea.strip(),fecha_limite=deadline,completada=0,creado_en=timestamp()))
        row.actualizado_en=timestamp();db.commit()
        return {"ok":True}


class TaskUpdate(BaseModel):
    completada:bool

@router.put("/cases/{case_id}/tasks/{task_id}")
def update_task(case_id:str,task_id:str,payload:TaskUpdate):
    tables()
    with LOCK,SessionLocal() as db:
        row=require_case(db,case_id);require_open(row)
        task=db.query(LegalTaskSQL).filter_by(caso_id=case_id,id=task_id).first()
        if not task:raise HTTPException(404,"Tarea no encontrada.")
        if bool(task.completada)!=payload.completada:
            task.completada=int(payload.completada);task.completada_en=timestamp() if payload.completada else None
            event(db,row,"Tarea completada" if payload.completada else "Tarea reabierta",hoy_ar().isoformat(),task.tarea)
            row.actualizado_en=timestamp();db.commit()
        return {"ok":True}


class MovementInput(BaseModel):
    tipo:str
    fecha:str
    importe_ars:str
    nota:str=Field(min_length=1,max_length=500)

@router.post("/cases/{case_id}/movements")
def add_movement(case_id:str,payload:MovementInput):
    tables()
    try:amount=cents(payload.importe_ars,required=True);fecha=parse_iso(payload.fecha,required=True)
    except ValueError as exc:raise HTTPException(400,str(exc)) from exc
    if payload.tipo not in MOVEMENTS or not payload.nota.strip() or fecha>hoy_ar().isoformat():
        raise HTTPException(400,"Movimiento inválido o con fecha futura.")
    with LOCK,SessionLocal() as db:
        row=require_case(db,case_id);require_open(row)
        if fecha<case_payload(row)["fecha_apertura"]:raise HTTPException(400,"El movimiento es anterior al expediente.")
        balance=reserve(case_payload(row),movements(db,row.id),hoy_ar())["saldo_centavos"]
        if payload.tipo in ("pago_reserva","retiro") and amount>balance:
            raise HTTPException(400,"El importe supera el saldo disponible registrado.")
        db.add(LegalMovementSQL(id=uid("MV"),caso_id=row.id,tipo=payload.tipo,fecha=fecha,centavos=amount,
                               nota=payload.nota.strip(),creado_en=timestamp()))
        row.actualizado_en=timestamp();db.commit()
        return {"ok":True}


class ReverseInput(BaseModel):
    motivo:str=Field(min_length=1,max_length=500)

@router.post("/cases/{case_id}/movements/{movement_id}/reverse")
def reverse_movement(case_id:str,movement_id:str,payload:ReverseInput):
    tables()
    if not payload.motivo.strip():raise HTTPException(400,"Indica el motivo de la reversión.")
    with LOCK,SessionLocal() as db:
        row=require_case(db,case_id);require_open(row)
        ms=movements(db,row.id)
        old=next((m for m in ms if m["id"]==movement_id and m["tipo"] in MOVEMENTS),None)
        if not old:raise HTTPException(404,"Movimiento no encontrado.")
        if any(m["reversa_de"]==movement_id for m in ms):raise HTTPException(409,"El movimiento ya se revirtió.")
        rev={"id":uid("MV"),"tipo":"reversion","fecha":hoy_ar().isoformat(),"centavos":old["centavos"],
             "nota":payload.motivo.strip(),"creado_en":timestamp(),"reversa_de":movement_id}
        if reserve(case_payload(row),ms+[rev],hoy_ar())["saldo_centavos"]<0:
            raise HTTPException(400,"La reversión dejaría saldo negativo; revisá los pagos registrados.")
        db.add(LegalMovementSQL(caso_id=row.id,**rev));row.actualizado_en=timestamp();db.commit()
        return {"ok":True}
