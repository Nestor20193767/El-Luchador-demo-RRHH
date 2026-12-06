from datetime import datetime
import re
import unicodedata
from typing import Any
import pandas as pd
from sqlalchemy import Column, DateTime, Float, Integer, String, Text, create_engine, text
from sqlalchemy.orm import declarative_base, sessionmaker

from .config import DATABASE_URL, SEED_EXCEL_PATH

Base = declarative_base()


class EmpleadoDB(Base):
    __tablename__ = "empleados"

    id = Column(String(40), primary_key=True)
    nombre = Column(String(160), nullable=False)
    dni = Column(String(30))
    razon_social = Column(String(80))
    local = Column(String(80))
    unidad_negocio = Column(String(100))
    rol = Column(String(120))
    fecha_ingreso = Column(String(20))
    jornada_horaria = Column(String(120))
    dias_laborables = Column(String(120))
    mensual_ars = Column(Float)
    estado_laboral = Column(String(40), default="Activo")


class AgentSessionDB(Base):
    __tablename__ = "agent_sessions"

    session_id = Column(String(64), primary_key=True)
    usuario = Column(String(120), default="Administrador")
    rol = Column(String(80), default="Gerente de Recursos Humanos")
    creado_en = Column(DateTime, default=datetime.utcnow)


class AgentMessageDB(Base):
    __tablename__ = "agent_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(64), index=True, nullable=False)
    role = Column(String(20), nullable=False)  # user | assistant
    content = Column(Text, nullable=False)
    sql_ejecutado = Column(Text, nullable=True)
    timestamp = Column(DateTime, default=datetime.utcnow)


connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def _norm(v: Any) -> str:
    if v is None or pd.isna(v):
        return ""
    return unicodedata.normalize("NFKD", str(v).strip().lower()).encode("ASCII", "ignore").decode("utf-8")


def _area(rol: str) -> str:
    r = _norm(rol)
    if any(k in r for k in ["cortador", "carnic"]):
        return "Carnicería"
    if any(k in r for k in ["verdulero", "verdul"]):
        return "Verdulería"
    if any(k in r for k in ["cajer", "factur"]):
        return "Cajas / Facturación"
    if any(k in r for k in ["fiambr"]):
        return "Fiambrería"
    if any(k in r for k in ["produccion", "avicol"]):
        return "Producción / Avícola"
    if any(k in r for k in ["almacen"]):
        return "Almacén"
    if any(k in r for k in ["gerente", "admin", "direccion"]):
        return "Administración y Dirección"
    return "Operaciones Generales"


def init_db_and_seed() -> int:
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        count = db.query(EmpleadoDB).count()
        if count > 0 or not SEED_EXCEL_PATH.exists():
            return count

        raw = pd.read_excel(SEED_EXCEL_PATH, sheet_name="Hoja1", header=None, engine="openpyxl", dtype=object)
        df = raw.iloc[2:, :26].copy()
        df.columns = [
            "Razon", "Sucursal", "Local", "Empleados", "Publico", "Rol", "Nombre", "Apellido",
            "FechaNac", "DNI", "FechaIng", "R1", "R2", "Calle", "Nro", "Depto", "Loc",
            "Cel", "Tel", "HD", "HS", "Jornada", "Dias", "Recibo", "Semanal", "Mensual",
        ]
        df = df.loc[df["Empleados"].notna() & df["Sucursal"].notna() & df["Local"].notna()].copy()
        df = df.loc[~df["Empleados"].map(_norm).isin(["compras verduleria", "compras", "verduleria", "encargado", "natalia"])].copy()

        seen: set[str] = set()
        inserted = 0
        for idx, r in df.iterrows():
            suc = str(r["Sucursal"]).strip()
            emp_col = str(r["Empleados"]).strip()
            rol = "" if pd.isna(r["Rol"]) else str(r["Rol"]).strip()
            m_s = re.search(r"(\d+)", suc)
            m_e = re.match(r"(?i)^empleado\s+(\d+)$", emp_col)
            emp_id = f"S{m_s.group(1) if m_s else 'X'}-E{int(m_e.group(1)):02d}" if m_e else f"S{m_s.group(1) if m_s else 'X'}-{_norm(rol).replace(' ', '-')}"
            if emp_id in seen:
                emp_id = f"{emp_id}-{idx}"
            seen.add(emp_id)

            nom = "" if pd.isna(r["Nombre"]) else str(r["Nombre"]).strip()
            ape = "" if pd.isna(r["Apellido"]) else str(r["Apellido"]).strip()
            nombre_vis = " ".join(p for p in (nom, ape) if p) or f"{rol or emp_col} (sin nombre)"
            razon = "Misión" if "mision" in _norm(r["Razon"]) else ("Il Comendatori" if "comendatori" in _norm(r["Razon"]) else str(r["Razon"]).strip())
            local = str(r["Local"]).strip()
            mensual = pd.to_numeric(r["Mensual"], errors="coerce")
            fecha_ing = pd.to_datetime(r["FechaIng"], errors="coerce", dayfirst=True)

            db.add(
                EmpleadoDB(
                    id=emp_id,
                    nombre=nombre_vis,
                    dni="" if pd.isna(r["DNI"]) else str(r["DNI"]).strip(),
                    razon_social=razon,
                    local=local,
                    unidad_negocio=_area(rol),
                    rol=rol,
                    fecha_ingreso=fecha_ing.date().isoformat() if pd.notna(fecha_ing) else None,
                    jornada_horaria="" if pd.isna(r["Jornada"]) else str(r["Jornada"]).strip(),
                    dias_laborables="" if pd.isna(r["Dias"]) else str(r["Dias"]).strip(),
                    mensual_ars=float(mensual) if pd.notna(mensual) and float(mensual) >= 0 else None,
                    estado_laboral="Activo",
                )
            )
            inserted += 1
        db.commit()
        return inserted
    finally:
        db.close()


def ensure_session(session_id: str, usuario: str, rol: str) -> None:
    db = SessionLocal()
    try:
        if not db.query(AgentSessionDB).filter_by(session_id=session_id).first():
            db.add(AgentSessionDB(session_id=session_id, usuario=usuario, rol=rol))
            db.commit()
    finally:
        db.close()


def save_message(session_id: str, role: str, content: str, sql_ejecutado: str | None = None) -> None:
    db = SessionLocal()
    try:
        db.add(
            AgentMessageDB(
                session_id=session_id,
                role=role,
                content=content,
                sql_ejecutado=sql_ejecutado,
            )
        )
        db.commit()
    finally:
        db.close()


def get_session_messages(session_id: str, limit: int = 20) -> list[dict[str, Any]]:
    db = SessionLocal()
    try:
        rows = (
            db.query(AgentMessageDB)
            .filter_by(session_id=session_id)
            .order_by(AgentMessageDB.id.desc())
            .limit(limit)
            .all()
        )
        rows.reverse()
        return [
            {
                "role": r.role,
                "content": r.content,
                "sql_ejecutado": r.sql_ejecutado,
                "timestamp": r.timestamp.isoformat(timespec="seconds"),
            }
            for r in rows
        ]
    finally:
        db.close()
