import re
import uuid
from typing import Optional
from fastapi import APIRouter, File, Form, HTTPException, Response, UploadFile
from pydantic import BaseModel, Field

from app.database import (
    Base,
    LegajoDocumentoSQL,
    LegajoEventoSQL,
    LegajoUniformeSQL,
    LibretaSanitariaSQL,
    SessionLocal,
    engine,
)
from app.lct import hoy_ar
from app.routers import rrhh
from app.storage import (
    delete_document_bytes,
    generate_download_url,
    is_azure_blob_enabled,
    read_document_bytes,
    upload_document_bytes,
)

router = APIRouter(prefix="/api/v1/employees", tags=["Legajo Digital & Documentos"])

ALLOWED_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".webp"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

_legajo_tables_ready = False


def _ensure_legajo_tables() -> None:
    global _legajo_tables_ready
    if _legajo_tables_ready:
        return
    try:
        Base.metadata.create_all(bind=engine)
        _legajo_tables_ready = True
    except Exception:
        pass


class UniformeCreate(BaseModel):
    fecha: str
    tipo_epp: str = Field(..., min_length=2)
    cantidad: int = Field(default=1, ge=1, le=50)
    usuario: str = "Administrador"
    rol: str = "Gerente de Recursos Humanos"


class EventoHistorialCreate(BaseModel):
    clase_evento: str = Field(..., min_length=2)
    fecha: str
    detalle: str = ""
    es_sancion: bool = False
    usuario: str = "Administrador"
    rol: str = "Gerente de Recursos Humanos"


@router.get("/{emp_id}/documents")
def list_employee_documents(emp_id: str):
    _ensure_legajo_tables()
    db = SessionLocal()
    try:
        docs = (
            db.query(LegajoDocumentoSQL)
            .filter_by(employee_id=emp_id)
            .order_by(LegajoDocumentoSQL.fecha_subida.desc())
            .all()
        )
        libreta = db.query(LibretaSanitariaSQL).filter_by(employee_id=emp_id).first()
        return {
            "storage_backend": "azure_blob" if is_azure_blob_enabled() else "local_disk",
            "libreta_sanitaria": (
                {
                    "fecha_emision": libreta.fecha_emision,
                    "fecha_vencimiento": libreta.fecha_vencimiento,
                }
                if libreta
                else None
            ),
            "items": [
                {
                    "id": d.id,
                    "categoria": d.categoria,
                    "nombre_archivo": d.nombre_archivo,
                    "content_type": d.content_type,
                    "tamano_bytes": d.tamano_bytes,
                    "fecha_vencimiento": d.fecha_vencimiento,
                    "subido_por": d.subido_por,
                    "fecha_subida": d.fecha_subida.isoformat(timespec="seconds") if d.fecha_subida else "",
                    "download_url": generate_download_url(d.blob_path, d.id, emp_id),
                }
                for d in docs
            ],
        }
    finally:
        db.close()


@router.post("/{emp_id}/documents")
async def upload_employee_document(
    emp_id: str,
    file: UploadFile = File(...),
    categoria: str = Form("Otro"),
    fecha_vencimiento: Optional[str] = Form(None),
    usuario: str = Form("Administrador"),
    rol: str = Form("Gerente de Recursos Humanos"),
):
    _ensure_legajo_tables()
    emp = next((e for e in rrhh.get_all_employees() if e["id"] == emp_id), None)
    if not emp:
        raise HTTPException(status_code=404, detail="Empleado no encontrado.")

    orig_name = file.filename or "documento.pdf"
    ext = "." + orig_name.rsplit(".", 1)[-1].lower() if "." in orig_name else ""
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Solo se permiten archivos PDF, PNG, JPG o WEBP.")

    content = await file.read()
    if len(content) > MAX_FILE_SIZE:
        raise HTTPException(status_code=400, detail="El archivo supera el límite de 10 MB.")

    doc_id = f"DOC-{str(uuid.uuid4())[:6].upper()}"
    safe_name = re.sub(r"[^a-zA-Z0-9._-]", "_", orig_name)
    safe_cat = re.sub(r"[^a-zA-Z0-9_-]", "_", categoria)
    blob_path = f"{emp_id}/{safe_cat}_{doc_id}_{safe_name}"

    upload_document_bytes(blob_path, content, content_type=file.content_type or "application/octet-stream")

    db = SessionLocal()
    try:
        rec = LegajoDocumentoSQL(
            id=doc_id,
            employee_id=emp_id,
            categoria=categoria,
            nombre_archivo=orig_name,
            blob_path=blob_path,
            content_type=file.content_type or "application/octet-stream",
            tamano_bytes=len(content),
            fecha_vencimiento=fecha_vencimiento or None,
            subido_por=usuario,
        )
        db.add(rec)

        # Conexión transversal: si sube Libreta Sanitaria con fecha_vencimiento, actualiza LibretaSanitariaSQL
        if categoria == "Libreta Sanitaria" and fecha_vencimiento:
            lib = db.query(LibretaSanitariaSQL).filter_by(employee_id=emp_id).first()
            if lib:
                lib.fecha_vencimiento = fecha_vencimiento
                lib.fecha_emision = hoy_ar().isoformat()
                lib.es_simulacion = 0
            else:
                db.add(
                    LibretaSanitariaSQL(
                        employee_id=emp_id,
                        nombre=emp["nombre"],
                        razon_social=emp["razon_social"],
                        local=emp["local"],
                        unidad_negocio=emp["unidad_negocio"],
                        fecha_emision=hoy_ar().isoformat(),
                        fecha_vencimiento=fecha_vencimiento,
                        es_simulacion=0,
                    )
                )

        db.commit()
    finally:
        db.close()

    rrhh.store.add_audit(
        usuario=usuario,
        rol=rol,
        accion="SUBIR_DOCUMENTO_LEGAJO",
        entidad=emp_id,
        detalle=f"[{categoria}] {orig_name} ({len(content)} bytes)"
        + (f" · Vence: {fecha_vencimiento}" if fecha_vencimiento else ""),
    )

    return {
        "id": doc_id,
        "categoria": categoria,
        "nombre_archivo": orig_name,
        "fecha_vencimiento": fecha_vencimiento,
        "download_url": generate_download_url(blob_path, doc_id, emp_id),
    }


@router.get("/{emp_id}/documents/{doc_id}/download")
def download_employee_document(emp_id: str, doc_id: str):
    _ensure_legajo_tables()
    db = SessionLocal()
    try:
        d = db.query(LegajoDocumentoSQL).filter_by(id=doc_id, employee_id=emp_id).first()
        if not d:
            raise HTTPException(status_code=404, detail="Documento no encontrado.")
        data = read_document_bytes(d.blob_path)
        if data is None:
            raise HTTPException(status_code=404, detail="Archivo no disponible en almacenamiento.")
        return Response(
            content=data,
            media_type=d.content_type or "application/octet-stream",
            headers={"Content-Disposition": f'inline; filename="{d.nombre_archivo}"'},
        )
    finally:
        db.close()


@router.delete("/{emp_id}/documents/{doc_id}")
def delete_employee_document(emp_id: str, doc_id: str, usuario: str = "Administrador", rol: str = "Gerente de Recursos Humanos"):
    _ensure_legajo_tables()
    db = SessionLocal()
    try:
        d = db.query(LegajoDocumentoSQL).filter_by(id=doc_id, employee_id=emp_id).first()
        if not d:
            raise HTTPException(status_code=404, detail="Documento no encontrado.")
        blob_path = d.blob_path
        nombre = d.nombre_archivo
        db.delete(d)
        db.commit()
    finally:
        db.close()

    delete_document_bytes(blob_path)
    rrhh.store.add_audit(
        usuario=usuario,
        rol=rol,
        accion="ELIMINAR_DOCUMENTO_LEGAJO",
        entidad=emp_id,
        detalle=f"Documento eliminado: {nombre} ({doc_id})",
    )
    return {"deleted": True, "id": doc_id}


@router.get("/{emp_id}/uniforms")
def list_employee_uniforms(emp_id: str):
    _ensure_legajo_tables()
    db = SessionLocal()
    try:
        rows = (
            db.query(LegajoUniformeSQL)
            .filter_by(employee_id=emp_id)
            .order_by(LegajoUniformeSQL.id.desc())
            .all()
        )
        return {
            "items": [
                {
                    "id": r.id,
                    "fecha": r.fecha,
                    "tipo_epp": r.tipo_epp,
                    "cantidad": r.cantidad,
                    "registrado_por": r.registrado_por,
                }
                for r in rows
            ]
        }
    finally:
        db.close()


@router.post("/{emp_id}/uniforms")
def create_employee_uniform(emp_id: str, payload: UniformeCreate):
    _ensure_legajo_tables()
    db = SessionLocal()
    try:
        rec = LegajoUniformeSQL(
            employee_id=emp_id,
            fecha=payload.fecha,
            tipo_epp=payload.tipo_epp,
            cantidad=payload.cantidad,
            registrado_por=payload.usuario,
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        res = {
            "id": rec.id,
            "fecha": rec.fecha,
            "tipo_epp": rec.tipo_epp,
            "cantidad": rec.cantidad,
            "registrado_por": rec.registrado_por,
        }
    finally:
        db.close()

    rrhh.store.add_audit(
        usuario=payload.usuario,
        rol=payload.rol,
        accion="ENTREGA_UNIFORME",
        entidad=emp_id,
        detalle=f"{payload.cantidad}x {payload.tipo_epp} ({payload.fecha})",
    )
    return res


@router.get("/{emp_id}/history")
def list_employee_history(emp_id: str):
    _ensure_legajo_tables()
    db = SessionLocal()
    try:
        rows = (
            db.query(LegajoEventoSQL)
            .filter_by(employee_id=emp_id)
            .order_by(LegajoEventoSQL.id.desc())
            .all()
        )
        eventos = [
            {
                "id": r.id,
                "clase_evento": r.clase_evento,
                "fecha": r.fecha,
                "detalle": r.detalle,
                "es_sancion": bool(r.es_sancion),
                "registrado_por": r.registrado_por,
                "origen": "Legajo",
            }
            for r in rows
        ]
    finally:
        db.close()

    # Unificar también solicitudes/vacaciones aprobadas de este empleado
    for req in rrhh.store.data.get("employee_requests", []):
        if req["employee_id"] == emp_id:
            eventos.append(
                {
                    "id": req["id"],
                    "clase_evento": f"{req['tipo']} ({req['estado']})",
                    "fecha": req["fecha"],
                    "detalle": req.get("motivo") or req.get("horario_solicitado") or "",
                    "es_sancion": False,
                    "registrado_por": req.get("resuelto_por") or "Portal /solicitar",
                    "origen": "Solicitudes",
                }
            )

    eventos.sort(key=lambda x: str(x["fecha"]), reverse=True)
    return {"items": eventos}


@router.post("/{emp_id}/history")
def create_employee_history(emp_id: str, payload: EventoHistorialCreate):
    _ensure_legajo_tables()
    db = SessionLocal()
    try:
        rec = LegajoEventoSQL(
            employee_id=emp_id,
            clase_evento=payload.clase_evento,
            fecha=payload.fecha,
            detalle=payload.detalle,
            es_sancion=1 if payload.es_sancion else 0,
            registrado_por=payload.usuario,
        )
        db.add(rec)
        db.commit()
        db.refresh(rec)
        res = {
            "id": rec.id,
            "clase_evento": rec.clase_evento,
            "fecha": rec.fecha,
            "detalle": rec.detalle,
            "es_sancion": bool(rec.es_sancion),
            "registrado_por": rec.registrado_por,
        }
    finally:
        db.close()

    rrhh.store.add_audit(
        usuario=payload.usuario,
        rol=payload.rol,
        accion="SANCION_DISCIPLINARIA" if payload.es_sancion else "EVENTO_HISTORIAL_LABORAL",
        entidad=emp_id,
        detalle=f"[{payload.clase_evento}] {payload.fecha}: {payload.detalle[:80]}",
    )
    return res
