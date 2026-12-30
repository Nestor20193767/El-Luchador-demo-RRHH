"""Confidential legal case management — supports private local mode and verified cloud production (Azure SQL + Blob Storage)."""
import base64
import hmac
import json
import os
import re
import uuid
from pathlib import Path
from threading import RLock
from urllib.parse import quote, urlsplit
from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile
from pydantic import BaseModel, Field
from app import storage
from app.config import BASE_DIR, RAZONES_SOCIALES, SUCURSALES_INFO
from app.database import DATABASE_URL, SessionLocal, engine
from app.lct import hoy_ar
from app.legal_registry import (LegalBase, LegalCaseSQL, LegalEventSQL, LegalAttachmentSQL,
    LegalTaskSQL, LegalMovementSQL, STAGES, EVENT_TYPES, MOVEMENTS, timestamp,
    cents, ars, parse_iso, reserve, movement_dict, case_payload)

MAX_BYTES = 10 * 1024 * 1024
PRIVATE_DIR = BASE_DIR / "data" / "legal_uploads"
LOCK = RLock()
DEFAULT_ALLOWED_ORIGINS = (
    "https://witty-island-0859de90f.4.azurestaticapps.net",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
    "http://localhost:4173",
)


def _allowed_cloud_origins() -> set[str]:
    raw = os.getenv("RRHH_LEGAL_ALLOWED_ORIGINS", "").strip()
    if raw:
        return {o.strip().rstrip("/") for o in raw.split(",") if o.strip()}
    return set(DEFAULT_ALLOWED_ORIGINS)


def _is_swa_auth_enabled() -> bool:
    return os.getenv("RRHH_LEGAL_SWA_AUTH", "").strip().lower() in ("1", "true", "yes", "on")


def _configured_access_key() -> str:
    return os.getenv("RRHH_LEGAL_ACCESS_KEY", "").strip()


def _parse_swa_principal(request: Request) -> tuple[bool, str]:
    raw = request.headers.get("x-ms-client-principal", "").strip()
    if not raw:
        return False, ""
    try:
        decoded = json.loads(base64.b64decode(raw).decode("utf-8"))
        roles = decoded.get("userRoles") or []
        user = str(decoded.get("userDetails") or "").strip()
        return ("rrhh_admin" in roles), user
    except Exception:
        return False, ""


def _is_local_request(request: Request) -> bool:
    local_hosts = {"127.0.0.1", "::1", "localhost"}
    if not DATABASE_URL.startswith("sqlite:") or os.getenv("WEBSITE_SITE_NAME"):
        return False
    if not request.client or request.client.host not in local_hosts:
        return False
    if request.url.hostname not in local_hosts:
        return False
    if request.headers.get("sec-fetch-site") == "cross-site":
        return False
    origin = request.headers.get("origin")
    if origin:
        try:
            parsed = urlsplit(origin)
        except ValueError:
            return False
        if parsed.scheme not in ("http", "https") or parsed.hostname not in local_hosts:
            return False
    return True


def _legal_actor(request: Request) -> str:
    ok_swa, swa_user = _parse_swa_principal(request)
    if ok_swa and swa_user:
        return swa_user
    hdr = str(request.headers.get("x-legal-user") or "").strip()
    return hdr[:120] if hdr else "Administrador"


def _audit_legal(request: Request, accion: str, detalle: str) -> None:
    try:
        from app.routers import rrhh
        rrhh.store.log_audit(
            usuario=_legal_actor(request),
            rol="Administrador General",
            modulo="Gestión legal",
            accion=accion,
            detalle=detalle,
        )
    except Exception:
        pass


def local_guard(request: Request, response: Response):
    """Fail-closed guard for confidential legal routes.

    - Local private dev (sqlite + localhost): permitted as before.
    - Cloud production (Azure SQL + Container Apps): requires strict Origin match AND either
      (a) Azure SWA Linked Backend principal with 'rrhh_admin' (when RRHH_LEGAL_SWA_AUTH=1), or
      (b) constant-time verified server secret header X-Legal-Access-Key (RRHH_LEGAL_ACCESS_KEY).
      If neither is configured in Azure, remains strictly blocked (HTTP 403).
    """
    response.headers["Cache-Control"] = "no-store"
    if os.getenv("RRHH_LEGAL_DISABLED") == "1":
        raise HTTPException(403, "Gestión legal está deshabilitada por configuración.")

    if _is_local_request(request):
        return

    # Cloud production verification (fail-closed)
    origin = (request.headers.get("origin") or "").strip().rstrip("/")
    if origin and origin not in _allowed_cloud_origins():
        raise HTTPException(403, "Origen no autorizado para Gestión legal.")

    swa_enabled = _is_swa_auth_enabled()
    configured_key = _configured_access_key()
    if not swa_enabled and not configured_key:
        raise HTTPException(
            403,
            "Gestión legal está bloqueada en producción hasta configurar RRHH_LEGAL_ACCESS_KEY (o SWA Linked Backend) en Azure Container Apps.",
        )

    if swa_enabled:
        ok_swa, _ = _parse_swa_principal(request)
        if ok_swa:
            return

    if configured_key:
        provided = (request.headers.get("x-legal-access-key") or "").strip()
        if provided and hmac.compare_digest(provided, configured_key):
            return
        raise HTTPException(403, "Clave de acceso confidencial inválida o ausente para Gestión legal.")

    raise HTTPException(403, "Acceso no autorizado a Gestión legal.")


router = APIRouter(prefix="/api/v1/legal", tags=["Gestión legal"])


@router.get("/status")
def legal_status(request: Request, response: Response):
    """Expone solo estado de habilitación (sin datos de casos) para que la UI muestre el flujo correcto."""
    response.headers["Cache-Control"] = "no-store"
    disabled = os.getenv("RRHH_LEGAL_DISABLED") == "1"
    is_local = _is_local_request(request)
    swa_enabled = _is_swa_auth_enabled()
    key_configured = bool(_configured_access_key())
    return {
        "mode": "local" if is_local else "cloud",
        "disabled": disabled,
        "configured": (not disabled) and (is_local or swa_enabled or key_configured),
        "requires_key": (not is_local) and (not swa_enabled) and key_configured,
        "swa_auth": swa_enabled,
        "blob_storage": storage.is_azure_blob_enabled(),
    }


protected = APIRouter(dependencies=[Depends(local_guard)])


def _legal_blob_path(case_id: str, doc_id: str) -> str:
    return f"legal_cases/{case_id}/{doc_id}"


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


@protected.get("/cases")
def list_cases(razon_social: str | None = None, local: str | None = None):
    tables()
    with SessionLocal() as db:
        query=db.query(LegalCaseSQL)
        if razon_social and razon_social!="Todas":query=query.filter_by(razon_social=razon_social)
        if local and local!="Todas":query=query.filter_by(local=local)
        return {"items":[present(db,row) for row in query.order_by(LegalCaseSQL.actualizado_en.desc()).all()]}


@protected.get("/cases/{case_id}")
def get_case(case_id: str):
    tables()
    with SessionLocal() as db:return present(db,require_case(db,case_id),True)


@protected.post("/cases")
def create_case(payload: CaseInput, request: Request):
    tables()
    local,data=clean_case(payload)
    with LOCK,SessionLocal() as db:
        ts=timestamp()
        row=LegalCaseSQL(id=uid("LEG"),version=1,razon_social=payload.razon_social,local=local,
                         fase=payload.fase,payload_json=json.dumps(data,ensure_ascii=False),creado_en=ts,actualizado_en=ts)
        db.add(row);db.flush()
        event(db,row,"Apertura del expediente",data["fecha_apertura"],"Expediente registrado · "+payload.fase)
        db.commit()
        _audit_legal(request, "Creó expediente legal", f"{row.id} · {payload.razon_social} · {data['asunto']}")
        return present(db,row,True)


@protected.put("/cases/{case_id}")
def update_case(case_id: str,payload: CaseInput, request: Request):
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
        _audit_legal(request, "Actualizó expediente legal", f"{row.id} · etapa {payload.fase}")
        return present(db,row,True)


class EventInput(BaseModel):
    tipo: str
    fecha: str
    detalle: str = Field(min_length=1,max_length=10000)


@protected.post("/cases/{case_id}/events")
def add_event(case_id:str,payload:EventInput, request: Request):
    tables()
    try:fecha=parse_iso(payload.fecha,required=True)
    except ValueError as exc:raise HTTPException(400,str(exc)) from exc
    if payload.tipo not in EVENT_TYPES or not payload.detalle.strip():
        raise HTTPException(400,"Tipo o detalle inválido.")
    with LOCK,SessionLocal() as db:
        row=require_case(db,case_id);require_open(row)
        e=event(db,row,payload.tipo,fecha,payload.detalle.strip());row.actualizado_en=timestamp()
        db.commit()
        _audit_legal(request, "Registró evento en expediente legal", f"{row.id} · {payload.tipo} ({fecha})")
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


@protected.post("/cases/{case_id}/events/{event_id}/attachments")
async def upload_attachment(case_id:str,event_id:str,request: Request,file:UploadFile=File(...)):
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
        use_blob = storage.is_azure_blob_enabled()
        blob_path = _legal_blob_path(case_id, doc_id)
        path = PRIVATE_DIR / doc_id
        try:
            if use_blob:
                storage.upload_document_bytes(blob_path, content, content_type=mime)
            else:
                PRIVATE_DIR.mkdir(parents=True,exist_ok=True)
                with path.open("xb") as fh:fh.write(content)
                os.chmod(path,0o600)
            db.add(LegalAttachmentSQL(id=doc_id,caso_id=case_id,evento_id=event_id,
                nombre=name,tipo=mime,bytes=len(content),creado_en=timestamp()))
            row.actualizado_en=timestamp()
            db.commit()
        except Exception:
            if use_blob:
                storage.delete_document_bytes(blob_path)
            else:
                path.unlink(missing_ok=True)
            raise
        _audit_legal(request, "Subió adjunto a expediente legal", f"{case_id} · {name} ({'Azure Blob' if use_blob else 'local'})")
        return {"id":doc_id,"nombre":name}


@protected.get("/cases/{case_id}/attachments/{doc_id}")
def download_attachment(case_id:str,doc_id:str, request: Request):
    tables()
    with SessionLocal() as db:
        rec=db.query(LegalAttachmentSQL).filter_by(caso_id=case_id,id=doc_id).first()
        if not rec or not re.fullmatch(r"DOC-[a-f0-9]{32}",rec.id):
            raise HTTPException(404,"Adjunto no encontrado.")
        raw = None
        if storage.is_azure_blob_enabled():
            try:
                raw = storage.read_document_bytes(_legal_blob_path(case_id, rec.id))
            except Exception:
                raw = None
        if raw is None:
            path = PRIVATE_DIR / rec.id
            if path.is_file():
                raw = path.read_bytes()
        if raw is None:
            raise HTTPException(404,"Archivo no disponible en almacenamiento privado.")
        _audit_legal(request, "Descargó adjunto legal", f"{case_id} · {rec.nombre}")
        return Response(raw,media_type=rec.tipo,
            headers={"Content-Disposition":"attachment; filename*=UTF-8''"+quote(rec.nombre),
                     "Cache-Control":"no-store","X-Content-Type-Options":"nosniff"})


class TaskInput(BaseModel):
    tarea:str=Field(min_length=1,max_length=500)
    fecha_limite:str|None=None

@protected.post("/cases/{case_id}/tasks")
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

@protected.put("/cases/{case_id}/tasks/{task_id}")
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

@protected.post("/cases/{case_id}/movements")
def add_movement(case_id:str,payload:MovementInput, request: Request):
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
        _audit_legal(request, "Registró movimiento en reserva legal", f"{case_id} · {payload.tipo} · ARS {payload.importe_ars}")
        return {"ok":True}


class ReverseInput(BaseModel):
    motivo:str=Field(min_length=1,max_length=500)

@protected.post("/cases/{case_id}/movements/{movement_id}/reverse")
def reverse_movement(case_id:str,movement_id:str,payload:ReverseInput, request: Request):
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
        _audit_legal(request, "Revirtió movimiento en reserva legal", f"{case_id} · {movement_id} · {payload.motivo.strip()}")
        return {"ok":True}


router.include_router(protected)
